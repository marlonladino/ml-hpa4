"""ML-HPA4 Phase 6 fit check -> mech/fit_check.md.   Run: .venv/bin/python mech/fit_check.py
Exit code 0 = all checks PASS, 1 = at least one FAIL.

Checks
  1. Interference: every enclosure part vs every board-assembly solid (board STEP children + the
     datasheet envelopes from board_model.py + panel hardware + knobs + light pipe) and the enclosure
     parts against each other: intersection volume must be 0 (< 1e-3 mm^3).
  2. Clearance >= 2.0 mm from every enclosure part to every component, except intended contacts
     (listed with their measured gap): panel plate <-> jack/pot/toggle/USB-C mounting faces and their
     bushings in the holes, tray bosses <-> PCB, plates <-> PCB edge (0.5 by interface.yaml),
     rear plate <-> light pipe.
  3. Opening alignment: each opening centre (measured on a mid-thickness slice of the printed plate)
     within 0.2 mm of its connector/shaft axis from interface.yaml, from the footprint origins in
     hw/hpa4.kicad_pcb and, where the STEP model is trustworthy, from the board STEP.
  4. Knob clearances: knob <-> panel/nut, knob <-> knob, knob <-> plug (Ø20 handle, ASSUME),
     knob <-> jack ferrule, knob <-> toggle lever (both end positions) and nut, knob <-> table.
  6. Assembly paths: each part lowered straight down into place in the assembly order, no collision.
  5. Print checks per part in print orientation: bed fit (220 x 220) and overhang > 45° (with a short
     allow-list of bridges, each named).
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import board_model as bm  # noqa: E402
import enclosure as enc  # noqa: E402
import knob as kn  # noqa: E402
from build123d import Axis, GeomType  # noqa: E402

VOL_TOL = 1e-3
CLEAR_MIN = 2.0
ALIGN_TOL = 0.2
BED = (220.0, 220.0)
BED_MARGIN = 5.0                 # keep 5 mm for skirt/brim
MAX_PRINT_H = 250.0
OVERHANG_DEG = 45.0
PLUG_D = 20.0                    # [ASSUME interface.yaml] plug handle Ø20
PLUG_L = 45.0
FEET_H = 3.0                     # [ASSUME] bumper height

results = []   # (section, item, value, limit, status, note)


def rec(section, item, value, limit, ok, note=""):
    results.append((section, item, value, limit, "PASS" if ok else "FAIL", note))
    return ok


def bbox_gap(a, b):
    A, B = a.bounding_box(), b.bounding_box()
    dx = max(0.0, max(A.min.X - B.max.X, B.min.X - A.max.X))
    dy = max(0.0, max(A.min.Y - B.max.Y, B.min.Y - A.max.Y))
    dz = max(0.0, max(A.min.Z - B.max.Z, B.min.Z - A.max.Z))
    return math.sqrt(dx * dx + dy * dy + dz * dz)


def inter_vol(a, b):
    if bbox_gap(a, b) > 0:
        return 0.0
    try:
        r = a & b
        return r.volume if r is not None else 0.0
    except Exception:
        return float("nan")


def dist(a, b):
    return a.distance_to(b)


# intended contacts: (enclosure part, component category) -> reason
INTENDED = {
    ("front_plate", "jack"): f"jack front face on the panel inner face; nose in the Ø{enc.JACK_HOLE_D} hole",
    ("front_plate", "pot"): f"pot mounting face on the panel; M7 bushing in the Ø{enc.POT_HOLE_D} hole",
    ("front_plate", "toggle"): f"toggle case face on the panel; 10-48 bushing in the Ø{enc.TOG_HOLE_D} hole",
    ("front_plate", "hardware"): "printed spacer ring + ferrule and the nuts clamp the panel outer face",
    ("front_plate", "pcb"): "board front edge 0.5 behind the panel (interface.yaml board.outline_why)",
    ("rear_plate", "usb"): "USB-C mating face in the panel inner plane, inside the 13 x 7 overmold opening (gap = opening edge to shell)",
    ("rear_plate", "pcb"): "board rear edge 0.5 in front of the panel",
    ("rear_plate", "lightpipe"): "Ø3 light pipe (flat 1.15) in the keyed Ø3.3 D-hole (flat 1.25)",
    ("tray", "pcb"): "standoff bosses carry the board (18 mm)",
    ("tray", "topside"): "top-side part above a standoff: the 1.6 mm PCB is between them (top keep-out Ø7 is for the screw head)",
    ("front_plate", "spacer"): "1.0 mm FR4 pot spacer, outline Y 1.0 fixed by interface.yaml (pot.spacer.outline); clamped under the board",
    ("rear_plate", "led"): "D3 (0.6 tall) at Y 92.75 by interface.yaml (led.position) so the light pipe reaches it",
}


def main():
    t0 = time.time()
    parts = enc.build_all()
    asm = bm.board_assembly(enc.FRONT_OUT, enc.REAR_OUT)
    knobs = kn.knobs_in_board_frame()
    for i, k in enumerate(knobs):
        asm[f"KNOB{i + 1}"] = (k, "knob")
    print(f"built in {time.time() - t0:.0f} s; {len(asm)} assembly solids")

    # ---------------------------------------------------------------- 1. interference
    worst = {}
    for pn, ps in parts.items():
        tot, hits = 0.0, []
        for an, (as_, cat) in asm.items():
            v = inter_vol(ps, as_)
            if v != v or v > VOL_TOL:
                hits.append(f"{an} {v:.3f}")
                tot += v if v == v else 0
        rec("1 Interference", f"{pn} vs board assembly ({len(asm)} solids)", f"{tot:.4f} mm³", "0", not hits,
            "; ".join(hits[:8]))
    names = list(parts)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            v = inter_vol(parts[names[i]], parts[names[j]])
            rec("1 Interference", f"{names[i]} vs {names[j]}", f"{v:.4f} mm³", "0", v == v and v <= VOL_TOL)
    print(f"interference done {time.time() - t0:.0f} s")

    # ---------------------------------------------------------------- 2. clearance
    for pn, ps in parts.items():
        minfree = (1e9, "")
        intended = {}
        fails = []
        for an, (as_, cat) in asm.items():
            if cat == "knob":
                continue
            if bbox_gap(ps, as_) >= CLEAR_MIN:
                continue
            d = dist(ps, as_)
            key = (pn, cat)
            if pn == "tray" and cat == "smd" and as_.bounding_box().min.Z >= -0.2:
                key, cat = ("tray", "topside"), "topside"
            if key in INTENDED:
                if cat not in intended or d < intended[cat][0]:
                    intended[cat] = (d, an)
                continue
            if d < minfree[0]:
                minfree = (d, an)
            if d < CLEAR_MIN:
                fails.append(f"{an} ({cat}) {d:.2f}")
        mf = minfree[0] if minfree[0] < 1e8 else float("inf")
        rec("2 Clearance", f"{pn}: nearest non-mating component", "≥ 2 (bbox)" if mf == float("inf") else f"{mf:.2f} mm ({minfree[1]})",
            f"≥ {CLEAR_MIN}", not fails, "; ".join(fails[:6]))
        for cat, (d, an) in sorted(intended.items()):
            rec("2 Clearance", f"{pn} ↔ {cat} (intended contact)", f"{d:.2f} mm ({an})", "contact", True, INTENDED[(pn, cat)])
    # tallest components to the lid / floor (explicit numbers)
    lid = parts["lid"]
    top_parts = sorted(((s.bounding_box().max.Z, n) for n, (s, c) in asm.items() if c not in ("knob", "hardware", "lever")), reverse=True)[:3]
    for z, n in top_parts:
        rec("2 Clearance", f"tallest top part {n} (Z {z:.2f}) to lid inner top", f"{enc.LID_IN_Z - z:.2f} mm", f"≥ {CLEAR_MIN}",
            enc.LID_IN_Z - z >= CLEAR_MIN)
    low = min(((s.bounding_box().min.Z, n) for n, (s, c) in asm.items() if c in ("pot", "spacer", "jack", "smd", "pcb")))
    rec("2 Clearance", f"lowest bottom part {low[1]} (Z {low[0]:.2f}) to floor top", f"{low[0] - enc.FLOOR_TOP:.2f} mm",
        f"≥ {CLEAR_MIN}", low[0] - enc.FLOOR_TOP >= CLEAR_MIN)
    print(f"clearance done {time.time() - t0:.0f} s")

    # ---------------------------------------------------------------- 3. alignment
    fp, rp = parts["front_plate"], parts["rear_plate"]
    holes_f = slice_holes(fp, (enc.FRONT_IN + enc.FRONT_OUT) / 2)
    holes_r = slice_holes(rp, (enc.REAR_IN + enc.REAR_OUT) / 2)
    F = bm.iface()["front_panel"]["parts"]
    pcb = bm.pcb_positions()
    stepax = bm.inspect_step_front_parts()
    step_by_x = {}
    for lab, lst in stepax.items():
        for e in lst:
            step_by_x[(lab, round(e["X"], 0))] = e
    exp = []
    for ref, x in zip(F["jack"]["refs"], F["jack"]["X_axis"]):
        fx = pcb[ref]["X"] - 8.115   # footprint origin = pad T at X_axis + 8.115 (interface.yaml)
        exp.append((ref, "jack", x, F["jack"]["Z_axis"], enc.JACK_HOLE_D, fx, "AUDIO-TH_NMJ6HCD2", False))
    for ref, x in zip(F["pot"]["refs"], F["pot"]["X_axis"]):
        # Gate 6 N14: datasheet model (scripts/make_pot_step.py), seated so its axis is at Z_axis -> its Z is checked too
        exp.append((ref, "pot", x, F["pot"]["Z_axis"], enc.POT_HOLE_D, pcb[ref]["X"], "RK09712200HA_hpa4", True))
    for ref, x in zip(F["toggle"]["refs"], F["toggle"]["X_axis"]):
        exp.append((ref, "toggle", x, F["toggle"]["Z_axis"], enc.TOG_HOLE_D, pcb[ref]["X"], "SW-TH_2MD3T2B1M6RES-L23.2-W8.1-H9.6-P2.54", True))
    for ref, x, z, dia, src_step, trust_z in [(e[0], e[2], e[3], e[4], e[6], e[7]) for e in exp]:
        pass
    for ref, cat, x, z, dia, fx, steplab, trust_z in exp:
        h = nearest(holes_f, x, z)
        dx, dz = h[0] - x, h[1] - z
        d = math.hypot(dx, dz)
        rec("3 Alignment", f"front {ref} ({cat}) vs interface.yaml ({x}, {z})", f"Δ {d:.3f} mm (hole Ø{h[2]:.2f})", f"≤ {ALIGN_TOL}",
            d <= ALIGN_TOL and abs(h[2] - dia) < 0.05, f"hole spec Ø{dia}")
        rec("3 Alignment", f"front {ref} vs PCB footprint X {fx:.3f}", f"ΔX {h[0] - fx:.3f} mm", f"≤ {ALIGN_TOL}", abs(h[0] - fx) <= ALIGN_TOL)
        cands = [e for e in stepax.get(steplab, []) if abs(e["X"] - x) < 1.0]
        se = cands[0] if cands else None
        if se:
            ok_x = abs(h[0] - se["X"]) <= ALIGN_TOL
            if trust_z:
                dz2 = h[1] - se["Z"]
                rec("3 Alignment", f"front {ref} vs board STEP axis ({se['X']:.2f}, {se['Z']:.2f})",
                    f"ΔX {h[0] - se['X']:.3f}, ΔZ {dz2:.3f}", f"≤ {ALIGN_TOL}", ok_x and abs(dz2) <= ALIGN_TOL)
            else:
                rec("3 Alignment", f"front {ref} vs board STEP axis X {se['X']:.2f}", f"ΔX {h[0] - se['X']:.3f} "
                    f"(STEP Z {se['Z']:.2f} not used)", f"≤ {ALIGN_TOL}", ok_x,
                    "STEP model Z is misplaced (see board_model.py docstring); Z checked against the datasheet")
    # hole coverage by the clamping hardware (Gate 6 G6-01): worst case = hole offset from the part axis by the
    # full radial hole clearance; the hardware is centred on the bushing/nose (± its own bore clearance)
    ring = enc.JACK_RING
    cov = [
        ("jack", enc.JACK_HOLE_D, bm.JACK_NOSE_D + 0.3, ring["OD"] / 2, (ring["ID"] - 11.3) / 2,
         f"spacer ring Ø{ring['OD']} (ID {ring['ID']} on the ≈Ø11.3 nose) under the Ø{bm.JACK_FERRULE_D} ferrule"),
        ("pot", enc.POT_HOLE_D, bm.POT_BUSHING_D, bm.POT_NUT_AF / 2, 0.1, f"nut A/F {bm.POT_NUT_AF} (flats) / washer Ø{bm.POT_WASHER_D}"),
        ("toggle", enc.TOG_HOLE_D, bm.TOG_BUSHING_D, bm.TOG_NUT_AF / 2, 0.0, f"nut A/F {bm.TOG_NUT_AF} (flats) + lock washer"),
    ]
    for cat, hole_d, part_d, cover_r, centring, what in cov:
        off = (hole_d - part_d) / 2 + centring
        margin = cover_r - (hole_d / 2 + off)
        rec("3 Alignment", f"{cat} hole Ø{hole_d} covered by its hardware (hole fully offset {off:.2f})", f"margin {margin:.2f} mm",
            "≥ 0.25", margin >= 0.25, what)
    # front labels (user 2026-12-15 "1 OFF n", Gate 6 N1): every glyph box clear of the panel hardware outlines and of
    # each other, and inside the plate face. Hardware as circles: ferrule, toggle nut corner, pot nut corner / knob.
    FPn = enc.FP
    circ = [(x, FPn["jack"]["Z_axis"], bm.JACK_FERRULE_D / 2, "jack ferrule") for x in FPn["jack"]["X_axis"]] + \
           [(x, FPn["toggle"]["Z_axis"], bm.TOG_NUT_AF / math.sqrt(3), "toggle nut") for x in FPn["toggle"]["X_axis"]] + \
           [(x, FPn["pot"]["Z_axis"], max(bm.POT_NUT_AF / math.sqrt(3), 7.5), "pot nut / knob") for x in FPn["pot"]["X_axis"]]
    zj = FPn["jack"]["Z_axis"] + bm.JACK_FERRULE_D / 2 + 1.5 + enc.JACK_NUM_SIZE / 2
    labels = [(str(i + 1), enc.JACK_NUM_SIZE, x, zj) for i, x in enumerate(FPn["jack"]["X_axis"])] + enc.toggle_labels() + \
             [(enc.NAME_TXT, enc.NAME_SIZE, (enc.X0 + enc.X1) / 2, enc.NAME_Z)]
    boxes = []
    for t, sz, x, z in labels:
        w, h = enc.text_size(t, sz)
        boxes.append((t, x - w / 2, x + w / 2, z - h / 2, z + h / 2))
    worst, who = 1e9, ""
    for t, x0, x1, z0, z1 in boxes:
        for cx, cz, r, nm in circ:
            d = math.hypot(max(x0 - cx, 0, cx - x1), max(z0 - cz, 0, cz - z1)) - r
            if d < worst:
                worst, who = d, f"'{t}' ↔ {nm} X {cx:g}"
        d = min(z0 - (enc.Z0 + 3.0), (enc.Z1 - 3.0) - z1)       # 3.0 = chamfer + rim zone of the face
        if d < worst:
            worst, who = d, f"'{t}' ↔ plate edge band"
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b2 = boxes[i], boxes[j]
            d = math.hypot(max(a[1] - b2[2], 0, b2[1] - a[2]), max(a[3] - b2[4], 0, b2[3] - a[4]))
            if d < 0.8 and d < worst:
                worst, who = d, f"'{a[0]}' ↔ '{b2[0]}'"
    rec("3 Alignment", f"front labels ({len(boxes)} glyph boxes): min clearance to hardware / plate edge / each other",
        f"{worst:.2f} mm ({who})", "≥ 1.0 (labels ≥ 0.8)", worst >= 0.8 if "↔ '" in who else worst >= 1.0,
        f"toggle legend '{' '.join(t or 'n' for t in enc.TOGGLE_TXT)}' size {enc.TOGGLE_TXT_SIZE}, arc over the lever")
    U = bm.iface()["rear_panel"]["usb_c"]
    for ref, x in U["X_center"].items():
        fx = pcb[ref]["X"]
        fy = pcb[ref]["Y"]
        h = nearest(holes_r, x, U["Z_axis"])
        d = math.hypot(h[0] - x, h[1] - U["Z_axis"])
        rec("3 Alignment", f"rear {ref} USB-C opening vs interface.yaml ({x}, {U['Z_axis']})",
            f"Δ {d:.3f} mm ({h[3]:.2f} x {h[4]:.2f})", f"≤ {ALIGN_TOL}", d <= ALIGN_TOL,
            "Z axis 1.63 = 3.26/2; HRO drawing (LCSC C165948) scaled opening centre ≈ 1.66")
        rec("3 Alignment", f"rear {ref} vs PCB footprint X {fx:.3f} (origin Y {fy:.2f})", f"ΔX {h[0] - fx:.3f} mm", f"≤ {ALIGN_TOL}",
            abs(h[0] - fx) <= ALIGN_TOL)
        cover_w = h[3] - bm.USB_D["W"]
        rec("3 Alignment", f"rear {ref} opening covers receptacle + overmold", f"{h[3]:.2f} x {h[4]:.2f} mm",
            "≥ 12.35+0.6 x 6.5+0.5", h[3] >= 12.95 - 1e-6 and h[4] >= 7.0 - 1e-6,
            "Type-C plug overmold max 12.35 x 6.5 (spec value from memory, interface.yaml)")
    led = bm.iface()["rear_panel"]["led"]["position"]
    lz = bm.lightpipe_axis_z()
    # D-hole: bbox centre sits (flat - r)/2 below the axis
    zc_exp = lz + (enc.LED_HOLE_FLAT - enc.LED_HOLE_D / 2) / 2
    h = nearest(holes_r, led["X"], zc_exp)
    d = math.hypot(h[0] - led["X"], h[1] - zc_exp)
    rec("3 Alignment", f"rear LED light-pipe D-hole vs D3 X {pcb['D3']['X']:.2f} / pipe axis Z {lz:.2f}",
        f"Δ {d:.3f} mm ({h[3]:.2f} wide x {h[4]:.2f} high)", f"≤ {ALIGN_TOL}",
        d <= ALIGN_TOL and abs(h[0] - pcb["D3"]["X"]) <= ALIGN_TOL and abs(h[4] - (enc.LED_HOLE_D / 2 + enc.LED_HOLE_FLAT)) < 0.02,
        "keyed: flat 1.25 above the axis, rod flat 1.15")
    # mounting holes vs bosses
    for hn, hp in bm.iface()["mounting_holes"]["positions"].items():
        d = math.hypot(pcb[hn]["X"] - hp["X"], pcb[hn]["Y"] - hp["Y"])
        rec("3 Alignment", f"boss {hn} vs PCB hole", f"Δ {d:.3f} mm", f"≤ {ALIGN_TOL}", d <= ALIGN_TOL)
    print(f"alignment done {time.time() - t0:.0f} s")

    # ---------------------------------------------------------------- 4. knobs
    plugs, ferrules = [], []
    for x in F["jack"]["X_axis"]:
        y0 = enc.FRONT_OUT - bm.JACK_SPACER_T - bm.JACK_FERRULE_L
        plugs.append(bm._cyl_y(PLUG_D, y0, y0 - PLUG_L, x, F["jack"]["Z_axis"]))
    levers = [lv for x in F["toggle"]["X_axis"] for lv in bm.toggle_lever_swept(x)]
    dk_panel = min(dist(k, fp) for k in knobs)
    rec("4 Knobs", "knob ↔ front panel", f"{dk_panel:.2f} mm", f"≥ {CLEAR_MIN}", dk_panel >= CLEAR_MIN)
    nuts = [asm[r + "_nut"][0] for r in F["pot"]["refs"]]
    dk_nut = min(dist(k, n) for k, n in zip(knobs, nuts))
    rec("4 Knobs", "knob ↔ own pot nut/washer", f"{dk_nut:.2f} mm", "≥ 1.0", dk_nut >= 1.0, "nut A/F 10 x 2 + washer 0.5 [ASSUME]")
    dkk = min(dist(knobs[i], knobs[i + 1]) for i in range(len(knobs) - 1))
    rec("4 Knobs", "knob ↔ knob (edge to edge)", f"{dkk:.2f} mm", "≥ 15 (finger room)", dkk >= 15.0)
    dkp = min(dist(k, p) for k in knobs for p in plugs)
    rec("4 Knobs", f"knob ↔ plug handle Ø{PLUG_D:.0f} [ASSUME]", f"{dkp:.2f} mm", f"≥ {CLEAR_MIN}", dkp >= CLEAR_MIN)
    dkf = min(dist(k, asm[r + "_ferrule"][0]) for k in knobs for r in F["jack"]["refs"])
    rec("4 Knobs", "knob ↔ jack ferrule + spacer", f"{dkf:.2f} mm", f"≥ {CLEAR_MIN}", dkf >= CLEAR_MIN)
    dkl = min(dist(k, lv) for k in knobs for lv in levers)
    rec("4 Knobs", "knob ↔ toggle lever (±12° end positions)", f"{dkl:.2f} mm", f"≥ {CLEAR_MIN}", dkl >= CLEAR_MIN)
    tnuts = [asm[r + "_nut"][0] for r in F["toggle"]["refs"]]
    dkt = min(dist(k, n) for k in knobs for n in tnuts)
    rec("4 Knobs", "knob ↔ toggle nut", f"{dkt:.2f} mm", f"≥ {CLEAR_MIN}", dkt >= CLEAR_MIN)
    dlp = min(dist(lv, p) for lv in levers for p in plugs)
    rec("4 Knobs", "toggle lever ↔ plug handle", f"{dlp:.2f} mm", "≥ 1.0", dlp >= 1.0, "not a knob check; the lever must not hit a plugged cable")
    kb = min(k.bounding_box().min.Z for k in knobs) - enc.Z0
    rec("4 Knobs", "knob bottom above case bottom / table (with 3 mm feet)", f"{kb:.2f} / {kb + FEET_H:.2f} mm", "≥ 5.0 / ≥ 8.0",
        kb >= 5.0 and kb + FEET_H >= 8.0)
    # engagement
    rec("4 Knobs", "D-bore engagement on the flat", f"{kn.BORE_DEPTH:.2f} mm of {bm.POT_FLAT_LEN}", "≤ flat length, ≥ 8",
        8.0 <= kn.BORE_DEPTH <= bm.POT_FLAT_LEN)
    rec("4 Knobs", "bore fit", f"Ø{kn.BORE_D:.2f} / flat {kn.FLAT_ACROSS:.2f} on Ø6 / 4.5", "+0.1 … +0.2",
        0.1 <= kn.FIT <= 0.2)
    # crush ribs: shaft (Ø6, flat 4.5) pushed onto the bore flat; interference at each rib crest
    sy = kn.FLAT_ACROSS - kn.BORE_D / 2 - (bm.POT_FLAT - bm.POT_SHAFT_D / 2)   # shaft centre shift toward the flat
    crest = kn.BORE_D / 2 - kn.RIB_PROUD
    ints = []
    for a in kn.RIB_ANGLES:
        cx, cy = crest * math.cos(math.radians(a)), crest * math.sin(math.radians(a))
        ints.append(bm.POT_SHAFT_D / 2 - math.hypot(cx, cy - sy))
    rec("4 Knobs", f"crush ribs ({len(kn.RIB_ANGLES)} × Ø{kn.RIB_D} at {', '.join(f'{a:.0f}°' for a in kn.RIB_ANGLES)})",
        f"interference {min(ints):.2f} … {max(ints):.2f} mm (Ø6.00 shaft)", "0.05 … 0.25",
        0.05 <= min(ints) and max(ints) <= 0.25, "ribs push the shaft onto the bore flat; Ø5.95 shaft (−0.05) loses 0.025")
    print(f"knobs done {time.time() - t0:.0f} s")

    # ---------------------------------------------------------------- 4b. floor features
    # floor web: foot recesses and boss roots (r 4.5 + fillet 1.5) vs the vent slots (segments with radius w/2)
    v = enc.FLOOR_VENT
    circles = [("foot", x, y, enc.FOOT_D / 2) for x, y in enc.FOOT_XY] + \
              [("boss", x, y, enc.BOSS_D / 2 + enc.BOSS_FILLET) for x, y in enc.mounting_xy()]
    def seg_d(px, py, x, y0, y1):
        return math.hypot(px - x, py - min(max(py, y0), y1))
    mind, who = 1e9, ""
    for x in enc.frange(v["x_from"], v["x_to"], v["pitch"]):
        y0, y1 = v["y_c"] - v["l"] / 2 + v["w"] / 2, v["y_c"] + v["l"] / 2 - v["w"] / 2
        for nm, cx, cy, r in circles:
            d = seg_d(cx, cy, x, y0, y1) - r - v["w"] / 2
            if d < mind:
                mind, who = d, f"vent X {x:g} ↔ {nm} ({cx:g}, {cy:g})"
    for i in range(len(circles)):
        for j in range(i + 1, len(circles)):
            a, b = circles[i], circles[j]
            if {a[0], b[0]} == {"foot", "boss"}:
                continue   # recess cuts the floor underside, the boss stands on its top: no shared web (a foot under a boss is the best load path)
            d = math.hypot(a[1] - b[1], a[2] - b[2]) - a[3] - b[3]
            if d < mind:
                mind, who = d, f"{a[0]} ↔ {b[0]}"
    rec("4 Knobs", "floor: min web between vents / foot recesses / boss roots", f"{mind:.2f} mm ({who})", "≥ 1.0", mind >= 1.0)

    # ---------------------------------------------------------------- 4c. single datum of the board + front-plate unit (G6-02)
    for other in ("tray", "lid", "rear_plate"):
        d = dist(parts["front_plate"], parts[other])
        rec("4 Knobs", f"front plate ↔ {other}: no contact (board standoffs are the only datum)", f"{d:.2f} mm", "> 0.1",
            d > 0.1, "front plate is carried by the panel parts only (bottom rim floats 0.3 above the floor)")

    # ---------------------------------------------------------------- 6. insertion paths
    # the light pipe and the knobs go in last (pipe pushed in from the rear, knobs pushed on along -Y)
    board_unit = [(n, s_) for n, (s_, c) in asm.items() if c not in ("knob", "lightpipe")] + [("front_plate", parts["front_plate"])]
    tray_l = [("tray", parts["tray"])]
    steps = [0.3] + [float(i) for i in range(1, 91)]
    seq = [
        ("board + front plate lowered into the tray", board_unit, tray_l),
        ("rear plate lowered (board already in)", [("rear_plate", parts["rear_plate"])], tray_l + board_unit),
        ("lid lowered over everything", [("lid", parts["lid"])], tray_l + board_unit + [("rear_plate", parts["rear_plate"])]),
    ]
    for title, moving, stat in seq:
        hits = sweep(moving, stat, steps)
        rec("6 Assembly path", title, f"{len(hits)} collisions over dz 0.3…90 mm", "0", not hits, "; ".join(hits[:5]))
    rec("6 Assembly path", "order", "tray → board+front plate → rear plate → lid", "", True,
        "each part moves straight down (−Z) into place; checked at 91 heights")
    print(f"assembly paths done {time.time() - t0:.0f} s")

    # ---------------------------------------------------------------- 5. print checks
    allparts = dict(parts)
    printed = {n: enc.to_print(n, s) for n, s in allparts.items()}
    printed["knob"] = kn.make_knob()
    printed["jack_spacer"] = enc.make_jack_spacer()
    for n, s in printed.items():
        bb = s.bounding_box()
        okb = bb.size.X <= BED[0] - 2 * BED_MARGIN and bb.size.Y <= BED[1] - 2 * BED_MARGIN and bb.size.Z <= MAX_PRINT_H
        rec("5 Print", f"{n}: size in print orientation", f"{bb.size.X:.1f} x {bb.size.Y:.1f} x {bb.size.Z:.1f} mm",
            f"≤ {BED[0] - 2 * BED_MARGIN:.0f} x {BED[1] - 2 * BED_MARGIN:.0f}", okb)
        nm_edges = mesh_defects(s)
        rec("5 Print", f"{n}: export mesh watertight (edges not shared by exactly 2 triangles)", f"{nm_edges}", "0", nm_edges == 0,
            "same weld as the 3MF writer in enclosure.py")
        bad, allowed = overhangs(n, s)
        rec("5 Print", f"{n}: overhang > {OVERHANG_DEG:.0f}° (not allow-listed)", f"{sum(a for a, _ in bad):.2f} mm²", "0",
            not bad, "; ".join(f"{w} {a:.1f} mm²" for a, w in bad[:6]))
        for why, area in sorted(allowed.items()):
            rec("5 Print", f"{n}: allowed bridge/overhang", f"{area:.1f} mm²", "allow-list", True, why)
    # wall / edge rules from the parameters
    walls = dict(enc.WALL)
    rec("5 Print", "wall thicknesses (interface.yaml enclosure.wall)", ", ".join(f"{k} {v}" for k, v in walls.items()),
        "≥ 2.4", min(walls.values()) >= 2.4)
    rec("5 Print", "edge breaks", f"chamfer/fillet {enc.EDGE_BREAK} (lid top {enc.TOP_EDGE}, knob {kn.BED_CHAMFER}/{kn.FRONT_FILLET})",
        "≥ 1.0", min(enc.EDGE_BREAK, enc.TOP_EDGE, kn.BED_CHAMFER, kn.FRONT_FILLET) >= 1.0,
        "jack spacer ring (1.2 thick) has none: it is hidden under the Ø15.7 ferrule flange")
    rec("5 Print", "lead-in chamfers on tray block top edges (lid / rear-plate sliding faces)", f"{enc.LEAD_IN} × 45°", "≥ 0.5",
        enc.LEAD_IN >= 0.5)
    print(f"print checks done {time.time() - t0:.0f} s")
    write_report(time.time() - t0)
    return all(r[4] == "PASS" for r in results)


def sweep(moving, stationary, steps):
    """Move every 'moving' solid up by dz (i.e. it comes from above) and look for overlaps with the
    stationary solids: first against the stationary solid's bounding box (cheap), then exactly."""
    from build123d import Pos
    def bb(s):
        b = s.bounding_box()
        return np.array([b.min.X, b.min.Y, b.min.Z, b.max.X, b.max.Y, b.max.Z])
    MB = np.array([bb(s) for _, s in moving])
    SB = np.array([bb(s) for _, s in stationary])
    hits, seen = [], set()
    for dz in steps:
        m = MB.copy()
        m[:, 2] += dz
        m[:, 5] += dz
        ov = ((m[:, None, 0] < SB[None, :, 3] - 1e-6) & (m[:, None, 3] > SB[None, :, 0] + 1e-6) &
              (m[:, None, 1] < SB[None, :, 4] - 1e-6) & (m[:, None, 4] > SB[None, :, 1] + 1e-6) &
              (m[:, None, 2] < SB[None, :, 5] - 1e-6) & (m[:, None, 5] > SB[None, :, 2] + 1e-6))
        for i, j in zip(*np.nonzero(ov)):
            key = (moving[i][0], stationary[j][0])
            if key in seen:
                continue
            ms = Pos(0, 0, dz) * moving[i][1]
            sb_ = SB[j]
            proxy = enc.box(*sb_[[0, 3, 1, 4, 2, 5]])
            if inter_vol(ms, proxy) <= VOL_TOL:
                continue
            v = inter_vol(ms, stationary[j][1])
            if v > VOL_TOL:
                seen.add(key)
                hits.append(f"{key[0]} hits {key[1]} at dz {dz:g} ({v:.2f} mm³)")
    return hits


def slice_holes(plate, y_mid):
    """Holes of a plate: inner wires of its mid-thickness section. Returns [(x, z, d_equiv, w, h)]."""
    slab = enc.box(enc.X0 - 1, enc.X1 + 1, y_mid - 0.01, y_mid + 0.01, enc.Z0 - 1, enc.Z1 + 1)
    s = plate & slab
    faces = [f for f in s.faces() if abs(f.normal_at().Y) > 0.99]
    f = max(faces, key=lambda f: f.center().Y)
    out = []
    for w in f.inner_wires():
        bb = w.bounding_box()
        out.append(((bb.min.X + bb.max.X) / 2, (bb.min.Z + bb.max.Z) / 2, (bb.size.X + bb.size.Z) / 2, bb.size.X, bb.size.Z))
    return out


def nearest(holes, x, z):
    return min(holes, key=lambda h: math.hypot(h[0] - x, h[1] - z))


def overhangs(name, shape):
    """Per BRep face: area of triangles whose downward normal is steeper than 45° (and not on the bed)."""
    lim = -math.sin(math.radians(OVERHANG_DEG)) - 0.01
    bad, allowed = [], {}
    for f in shape.faces():
        tri = render_tess(f)
        if len(tri) == 0:
            continue
        n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        a = np.linalg.norm(n, axis=1) / 2
        nz = n[:, 2] / np.maximum(np.linalg.norm(n, axis=1), 1e-12)
        zmin = tri[:, :, 2].min(axis=1)
        m = (nz < lim) & (zmin > 0.05) & (a > 1e-9)
        area = float(a[m].sum())
        if area < 0.01:
            continue
        bb = f.bounding_box()
        why = classify(name, f, bb)
        if why:
            allowed[why] = allowed.get(why, 0.0) + area
        else:
            bad.append((area, f"{f.geom_type.name} at z {bb.min.Z:.2f}-{bb.max.Z:.2f} x {bb.center().X:.1f} y {bb.center().Y:.1f}"))
    bad.sort(reverse=True)
    return bad, allowed


def mesh_defects(shape):
    from collections import Counter
    verts, tris = shape.tessellate(0.02, 0.1)
    key, idx = {}, []
    for v in verts:
        idx.append(key.setdefault((round(v.X, 4), round(v.Y, 4), round(v.Z, 4)), len(key)))
    ec = Counter()
    for a, b, c in tris:
        a, b, c = idx[a], idx[b], idx[c]
        if len({a, b, c}) < 3:
            continue
        for u, w in ((a, b), (b, c), (c, a)):
            ec[(min(u, w), max(u, w))] += 1
    return sum(1 for v in ec.values() if v != 2)


def render_tess(f):
    import render
    return render.tess(f, 0.02, 0.2)


def classify(name, f, bb):
    """Allow-list. Returns a reason string or None."""
    horiz = abs(bb.max.Z - bb.min.Z) < 1e-3
    if name in ("front_plate", "rear_plate") and horiz and abs(bb.min.Z - enc.TEXT_DEPTH) < 1e-3:
        return f"debossed label floor {enc.TEXT_DEPTH} mm above the bed (bridge ≤ stroke width ~1 mm)"
    if name == "tray" and horiz and abs(bb.min.Z - enc.FOOT_RECESS) < 1e-3:
        return f"rubber-foot recess ceiling {enc.FOOT_RECESS} mm above the bed (Ø{enc.FOOT_D} bridge)"
    if f.geom_type == GeomType.CYLINDER:
        r = f.geom_adaptor().Cylinder().Radius()
        if r <= enc.INSERT_HOLE_D / 2 + 1e-6:
            return f"horizontal Ø{2 * r:.1f} insert hole (self-supporting ≤ Ø5)"
    return None


def write_report(elapsed):
    lines = ["# ML-HPA4 enclosure fit check", "",
             f"Generated by `mech/fit_check.py` ({elapsed:.0f} s). Board: `out/fab/hpa4_revB.step` + datasheet envelopes "
             "(`mech/board_model.py`), enclosure: `mech/enclosure.py`, knob: `mech/knob.py`. Frame: board frame of `mech/interface.yaml` (mm).", ""]
    stamp = bm.content_stamp(bm.STAMP_SOURCES + ["mech/fit_check.py", "mech/out/manifest.json"] + bm.export_files())
    lines += [f"<!-- inputs {json.dumps(stamp, sort_keys=True)} -->", ""]   # content stamp, read by scripts/make_release.py (F-07)
    n_fail = sum(1 for r in results if r[4] == "FAIL")
    lines.append(f"**Result: {'PASS' if n_fail == 0 else 'FAIL'}** — {len(results)} checks, {n_fail} failed.")
    lines.append("")
    sec = None
    for s, item, val, lim, st, note in results:
        if s != sec:
            lines += ["", f"## {s}", "", "| Check | Value | Limit | Result | Note |", "|---|---|---|---|---|"]
            sec = s
        lines.append(f"| {item} | {val} | {lim} | {st} | {note} |")
    lines += ["", "## Notes", "",
              "- Board STEP (G6-05 fixed 2026-12-15): jack axis Z 8.14, toggle 5.07, pot −9.16 (datasheet −9.10; the vendor STEP's seating "
              "plane is estimated), USB-C top 3.25; every footprint has a model. The check still uses datasheet envelopes for the jack, pot, "
              "toggle and USB-C (the vendor pot model has a 15 mm shaft, ours is 20 mm); their X axes are compared above. The pot spacers are VRML only.",
              "- USB-C TYPE-C-31-M-12 height 3.26 is now verified on the HRO drawing (LCSC C165948 datasheet); opening centre 1.63 "
              "(drawing-scaled ≈ 1.66, inside the 0.2 tolerance and inside the 7.0 mm overmold opening).",
              "- Plug handle Ø20, pot nut A/F 10, feet 3 mm, LED height 0.6 and the toggle lever swing ±12° are assumptions (marked ASSUME)."]
    (HERE / "fit_check.md").write_text("\n".join(lines) + "\n")
    print(f"wrote fit_check.md: {len(results)} checks, {n_fail} FAIL")


if __name__ == "__main__":
    ok = main()
    sys.exit(0 if ok else 1)
