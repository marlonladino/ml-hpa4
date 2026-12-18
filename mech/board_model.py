"""ML-HPA4 board assembly model for the Phase 6 enclosure work.

Builds the populated board in the BOARD frame of mech/interface.yaml (origin = board front-left
corner, top copper surface; X right, Y to the rear, Z up).

Sources:
  * out/fab/hpa4_revB.step  - PCB + every SMD/THT model KiCad could export.
  * mech/interface.yaml      - datasheet dimensions of the panel parts.

Why the panel parts are NOT taken from the STEP (measured by inspect_step_front_parts()):
  the EasyEDA/LCSC STEP models of the jack, pot and toggle use a different origin than the VRML
  models that KiCad renders, so in the exported STEP they are misplaced:
    - NMJ6HCD2 jack: nose axis at the board surface (Z -0.0) and the body pushed 8.2 mm through
      the board; datasheet axis is 8.14 above the board [DS-NTK].
    - RK097 pot: shaft axis Z -8.69 (datasheet -9.10 with the 1.0 spacer), shaft 15 mm (RK09712200HA
      has L1 = 20 [DS-ALPS drawing 2]). Since Gate 6 N14 the board STEP carries a datasheet model instead
      (RK09712200HA_hpa4, scripts/make_pot_step.py: axis -9.10, L1 = 20, no nut/washer); pot_parts() is
      still used here because it adds the spacer and the same datasheet values.
    - 2MD3 toggle: bushing points INTO the board (+Y); its axis height 5.04 does match the derived
      5.08 [DS-DW p.27].
  X positions of all three agree with interface.yaml to < 0.01 mm. The STEP also has no models for
  J1/J2 (USB-C), U3, U5, U501-U801 and the pot spacers. All of these are replaced by datasheet
  envelopes below; the remaining ~285 STEP children (SMD parts, test points, PCB) are used as is.

STEP -> board frame: Z_board = Z_step - STEP_BOARD_TOP. STEP_BOARD_TOP is measured as the seating
plane of the top SMD parts (1.5792 = KiCad stackup thickness), so it is read, not assumed.
"""
from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path

import yaml
from build123d import (Align, Axis, Box, Compound, Cylinder, GeomType, Location, Pos, Rot,
                       RegularPolygon, Solid, extrude, import_step)

ROOT = Path(__file__).resolve().parent.parent
IFACE_PATH = ROOT / "mech" / "interface.yaml"
BOARD_STEP = ROOT / "out" / "fab" / "hpa4_revB.step"

# STEP children replaced by envelopes (label prefixes)
# Gate 6 N14: the pots now use hw/libs/hpa4_3d/RK09712200HA_hpa4.step (scripts/make_pot_step.py, Alps drawing No.2, no
# nut/washer). The fit check still uses pot_parts() (same datasheet values plus the spacer); the old prefix is kept for
# older STEPs.
REPLACED_PREFIXES = ("AUDIO-TH_NMJ6HCD2", "RES-ADJ-TH_RK0971221XXX", "RK09712200HA_hpa4", "SW-TH_2MD3T2B1M6RES")
# Since Gate 6 G6-05 the board STEP also carries the vendor USB-C model (J1/J2). The fit check keeps using the datasheet
# envelope (usb_parts, category "usb" = mates with the rear-plate opening) so the panel relation is judged on the
# verified HRO drawing, and the vendor model's shell pegs (inside the PCB thickness) are not counted twice.
ENVELOPE_ONLY_PREFIXES = ("USB-C_SMD-TYPE-C-31-M-12",)

# ---------------------------------------------------------------- envelope parameters
# Values that interface.yaml does not carry; each with its source.
JACK_NOSE_D = 11.0          # [DS-NTK] nose fits the Ø11.4 panel cut-out; STEP nose Ø10.0 -> Ø11.0 is conservative
JACK_NOSE_L = 3.0           # [DS-NTK] side view "3"
JACK_PIN_D = 1.0            # [DS-NTK] Ø1.4 holes -> pin ≤ 1.0 (envelope)
JACK_FERRULE_D = 15.7       # [DS-NTK] ferrule flange, scaled from the drawing (flange spans the 15.67 body height)
JACK_FERRULE_L = 3.74       # [DS-NTK] "3,74" ferrule head length outside the stack
JACK_SPACER_T = 1.2         # [DS-NTK] spacer washer 1.2 (3 drawn); 1 used: panel 2.5 + 1.2 = 3.7 > nose 3.0 so the ferrule clamps
# printed spacer ring: interface.yaml rev 4 front_panel.parts.jack.spacer_ring (ID 11.7, OD 15.5, T 1.2; Gate 6 G6-03) -> jack_ring()
POT_BUSHING_D = 7.0         # [DS-ALPS] M7 x 0.75
POT_SHAFT_D = 6.0           # [DS-ALPS] Ø6 -0.05
POT_FLAT = 4.5              # [DS-ALPS] 4.5 -0.1 across the flat
POT_FLAT_LEN = 12.0         # [DS-ALPS] l = 12 (flat length from the shaft tip)
POT_SHAFT_L1 = 20.0         # [DS-ALPS] L1 = 20 from the mounting surface
POT_BUSHING_L = 7.0         # [DS-ALPS] LB = 7
POT_NUT_AF = 10.0           # Synth-Parts MM7x075Bl (item 5891): M7x0.75, wrench 10, 2 thick (docs/reviews/n15_pot_nut.md, 2026-12-15)
POT_NUT_T = 2.0
POT_WASHER_D, POT_WASHER_T = 12.0, 0.5   # Alps M7 washer geometry Ø12/Ø7.2 x 0.5 (RK163 "Attached Parts"; n15_pot_nut.md); no orderable part verified
POT_PIN_D = 0.8             # [DS-ALPS] terminals (envelope)
TOG_BUSHING_D = 4.83        # [DS-DW p.26] 10-48 UNS
TOG_BUSHING_L = 5.59        # [DS-DW p.26]
TOG_LEVER_D = 2.6           # [ASSUME] T2 lever envelope Ø2.6 (tip Ø ~2.5 in DS-DW p.26 sketch)
TOG_LEVER_SWING = 12.0      # [ASSUME] lever throw ±12° about the bushing exit (DS-DW, typical 2M series)
TOG_NUT_AF, TOG_NUT_T = 7.0, 1.19        # [DS-DW p.29] hex nut 7.0 A/F x 1.19
TOG_LOCKWASHER_T = 0.46     # [DS-DW p.29]
USB_D = {"W": 8.94, "L": 7.30, "H": 3.26}  # HRO TYPE-C-31-M-12 drawing (LCSC C165948 DS): 8.94 wide, 7.30/7.35 long, 3.26 tall
LED_BODY = (1.6, 1.5, 0.6)  # XL-B1615OGW 1.6 x 1.5 [BOM]; height 0.6 [ASSUME] (1615 top-view LEDs are 0.55-0.6)
# Light pipe: Ø3 acrylic rod, 45° polished end centred over D3, axis LED top + 0.3 gap + radius
LIGHTPIPE_D = 3.0           # interface.yaml rear_panel.led.light_pipe (rev 4)
LIGHTPIPE_FLAT = 1.15       # full-length flat on top, 1.15 from the axis: keys the 45° face in the rear-plate D-hole
LIGHTPIPE_GAP = 0.3         # [interface.yaml rear_panel.led.light_path] 0.3 above the LED
# Missing SMD models (no KiCad 10 model): envelope box (W, D, H) from the package name
MISSING_SMD = {
    "U3": ((2.0, 2.5, 1.0), "Texas VQFN-HR-12 2x2.5, 1.0 max"),
    "U5": ((2.0, 2.0, 0.8), "Texas WSON-8 2x2, 0.8 max"),
    "U501": ((3.0, 3.0, 1.0), "Texas DRC0010J VSON 3x3, 1.0 max"),
    "U601": ((3.0, 3.0, 1.0), "same"),
    "U701": ((3.0, 3.0, 1.0), "same"),
    "U801": ((3.0, 3.0, 1.0), "same"),
}


@lru_cache(maxsize=1)
def iface() -> dict:
    return yaml.safe_load(IFACE_PATH.read_text())


def pcb_positions() -> dict:
    """Read footprint origins of selected refs from hw/hpa4.kicad_pcb (read-only), board frame."""
    import re
    s = (ROOT / "hw" / "hpa4.kicad_pcb").read_text()
    out = {}
    for blk in re.split(r"\n\t\(footprint ", s)[1:]:
        m = re.search(r'\(property "Reference" "([^"]+)"', blk)
        if not m:
            continue
        at = re.search(r"\n\t\t\(at ([-\d. ]+)\)", blk).group(1).split()
        x, y = float(at[0]), float(at[1])
        rot = float(at[2]) if len(at) > 2 else 0.0
        layer = re.search(r'\(layer "([^"]+)"\)', blk).group(1)
        out[m.group(1)] = {"X": x - 100.0, "Y": 200.0 - y, "rot": rot, "layer": layer}
    return out


def _cyl_y(d, y0, y1, x, z):
    """Cylinder along Y from y0 to y1 (any order), axis at (x, z)."""
    lo, hi = min(y0, y1), max(y0, y1)
    return Pos(x, lo, z) * Rot(-90, 0, 0) * Cylinder(d / 2, hi - lo, align=(Align.CENTER, Align.CENTER, Align.MIN))


def _box(x0, x1, y0, y1, z0, z1):
    return Pos(x0, y0, z0) * Box(x1 - x0, y1 - y0, z1 - z0, align=(Align.MIN, Align.MIN, Align.MIN))


def _hex_y(af, y0, y1, x, z):
    lo, hi = min(y0, y1), max(y0, y1)
    h = extrude(RegularPolygon(af / 2, 6, major_radius=False), hi - lo)
    return Pos(x, lo, z) * Rot(-90, 0, 0) * h


# ------------------------------------------------------------------------------- envelopes
def jack_parts(x):
    j = iface()["front_panel"]["parts"]["jack"]
    b = j["body"]
    z = j["Z_axis"]
    body = _box(x - b["width"] / 2, x + b["width"] / 2, b["front_face_Y"], b["rear_Y"], 0, b["height"])
    nose = _cyl_y(JACK_NOSE_D, b["front_face_Y"], b["front_face_Y"] - JACK_NOSE_L, x, z)
    pins = []
    for dx in (+8.115, -8.115):
        for py, trimmed in ((16.20, False), (9.85, True), (3.50, True)):
            bottom = -(iface()["board"]["thickness"] + j["pin_trim"]["protrusion_below_board"]) if trimmed \
                else -j["pin_length_below_seating"]
            pins.append(Pos(x + dx, py, bottom) * Cylinder(JACK_PIN_D / 2, -bottom, align=(Align.CENTER, Align.CENTER, Align.MIN)))
    return {"body": body.fuse(nose, *pins)}


def jack_ring():
    return iface()["front_panel"]["parts"]["jack"]["spacer_ring"]


def jack_spacer_ring(x, panel_outer_y):
    """Printed PETG spacer ring (enclosure part, mech/out/jack_spacer.*) on the panel outer face."""
    r = jack_ring()
    assert abs(r["T"] - JACK_SPACER_T) < 1e-9
    z = iface()["front_panel"]["parts"]["jack"]["Z_axis"]
    return _cyl_y(r["OD"], panel_outer_y, panel_outer_y - r["T"], x, z).cut(
        _cyl_y(r["ID"], panel_outer_y + 0.1, panel_outer_y - r["T"] - 0.1, x, z))


def jack_hardware(x, panel_outer_y):
    """Chrome ferrule (flange + hex head envelope) on the outside of the spacer ring."""
    z = iface()["front_panel"]["parts"]["jack"]["Z_axis"]
    return _cyl_y(JACK_FERRULE_D, panel_outer_y - JACK_SPACER_T, panel_outer_y - JACK_SPACER_T - JACK_FERRULE_L, x, z)


def pot_parts(x):
    p = iface()["front_panel"]["parts"]["pot"]
    b = p["body"]
    z = p["Z_axis"]
    seat = p["seating_plane_Z"]
    sp = p["spacer"]
    body = _box(x - b["width"] / 2, x + b["width"] / 2, b["mount_face_Y"], b["rear_Y"], seat - b["height"], seat)
    mf = b["mount_face_Y"]
    bush = _cyl_y(POT_BUSHING_D, mf, mf - POT_BUSHING_L, x, z)
    shaft = _cyl_y(POT_SHAFT_D, mf - POT_BUSHING_L, mf - POT_SHAFT_L1, x, z)
    pins = []
    for dx in (-2.5, 0, 2.5):
        for py in (4.5, 7.0):
            top = seat + p["pin_length_below_seating"]
            pins.append(Pos(x + dx, py, seat) * Cylinder(POT_PIN_D / 2, top - seat, align=(Align.CENTER, Align.CENTER, Align.MIN)))
    pot = body.fuse(bush, shaft, *pins)
    spacer = _box(x + sp["outline"]["X"][0], x + sp["outline"]["X"][1], sp["outline"]["Y"][0], sp["outline"]["Y"][1],
                  seat, seat + sp["thickness"])
    return {"body": pot, "spacer": spacer}


def pot_hardware(x, panel_outer_y):
    z = iface()["front_panel"]["parts"]["pot"]["Z_axis"]
    w = _cyl_y(POT_WASHER_D, panel_outer_y, panel_outer_y - POT_WASHER_T, x, z)
    n = _hex_y(POT_NUT_AF, panel_outer_y - POT_WASHER_T, panel_outer_y - POT_WASHER_T - POT_NUT_T, x, z)
    return w.fuse(n)


def toggle_parts(x):
    t = iface()["front_panel"]["parts"]["toggle"]
    b = t["body"]
    z = t["Z_axis"]
    standoff = b["height_above_pcb"] - 9.14     # [DS-DW p.27] 0.51 standoff + 9.14 case
    body = _box(x - b["width"] / 2, x + b["width"] / 2, b["front_face_Y"], b["front_face_Y"] + b["depth"], standoff, b["height_above_pcb"])
    ff = b["front_face_Y"]
    bush = _cyl_y(TOG_BUSHING_D, ff, ff - TOG_BUSHING_L, x, z)
    tip_y = ff - TOG_BUSHING_L - 4.93            # [DS-DW p.26] lever tip 4.93 beyond the bushing
    lever = _cyl_y(TOG_LEVER_D, ff - TOG_BUSHING_L, tip_y, x, z)
    return {"body": body.fuse(bush), "lever": lever, "lever_tip_y": tip_y}


def toggle_lever_swept(x):
    """Lever in both end positions (swing in X about the bushing exit) for clearance checks."""
    t = iface()["front_panel"]["parts"]["toggle"]
    ff = t["body"]["front_face_Y"]
    z = t["Z_axis"]
    pivot_y = ff - TOG_BUSHING_L
    out = []
    for ang in (-TOG_LEVER_SWING, TOG_LEVER_SWING):
        lv = _cyl_y(TOG_LEVER_D, 0, -4.93, 0, 0)
        out.append(Pos(x, pivot_y, z) * Rot(0, 0, ang) * lv)
    return out


def toggle_hardware(x, panel_outer_y):
    z = iface()["front_panel"]["parts"]["toggle"]["Z_axis"]
    lw = _cyl_y(TOG_NUT_AF, panel_outer_y, panel_outer_y - TOG_LOCKWASHER_T, x, z)
    n = _hex_y(TOG_NUT_AF, panel_outer_y - TOG_LOCKWASHER_T, panel_outer_y - TOG_LOCKWASHER_T - TOG_NUT_T, x, z)
    return lw.fuse(n)


def usb_parts():
    u = iface()["rear_panel"]["usb_c"]
    out = {}
    for ref, x in u["X_center"].items():
        mf = u["mating_face_Y"]
        out[ref] = _box(x - USB_D["W"] / 2, x + USB_D["W"] / 2, mf - USB_D["L"], mf, 0, USB_D["H"])
    return out


def led_part():
    l = iface()["rear_panel"]["led"]["position"]
    w, d, h = LED_BODY
    return _box(l["X"] - w / 2, l["X"] + w / 2, l["Y"] - d / 2, l["Y"] + d / 2, 0, h)


def lightpipe_axis_z():
    return LED_BODY[2] + LIGHTPIPE_GAP + LIGHTPIPE_D / 2


def lightpipe(rear_outer_y):
    """Ø3 rod from the 45° end over D3 to the rear panel outer face (enclosure-supplied part)."""
    l = iface()["rear_panel"]["led"]["position"]
    z = lightpipe_axis_z()
    y0 = l["Y"] - LIGHTPIPE_D / 2           # 45° face spans the LED
    rod = _cyl_y(LIGHTPIPE_D, y0, rear_outer_y, l["X"], z)
    return rod.cut(_box(l["X"] - 2, l["X"] + 2, y0 - 1, rear_outer_y + 1, z + LIGHTPIPE_FLAT, z + 3))


def missing_smd():
    pos = pcb_positions()
    out = {}
    for ref, ((w, d, h), _why) in MISSING_SMD.items():
        p = pos[ref]
        rot = p["rot"] % 180
        ww, dd = (w, d) if rot in (0, 180) else (d, w)
        out[ref] = _box(p["X"] - ww / 2, p["X"] + ww / 2, p["Y"] - dd / 2, p["Y"] + dd / 2, 0, h)
    return out


# ------------------------------------------------------------------------------- STEP
@lru_cache(maxsize=1)
def load_step():
    asm = import_step(str(BOARD_STEP))
    kids = list(asm.children)
    smd_z = [c.bounding_box().min.Z for c in kids if c.label.startswith(("R_0603", "C_0603"))]
    top = min(smd_z)
    return kids, top


def step_children(include_replaced=False):
    """[(label, shape)] in the board frame. The PCB itself is labelled 'hpa4_PCB'."""
    kids, top = load_step()
    out = []
    for c in kids:
        if not include_replaced and c.label.startswith(REPLACED_PREFIXES + ENVELOPE_ONLY_PREFIXES):
            continue
        s = Pos(0, 0, -top) * c
        out.append((c.label, s))
    return out


def inspect_step_front_parts():
    """Measure the axes of the STEP's jack/pot/toggle models (for the report)."""
    kids, top = load_step()
    res = {}
    for c in kids:
        if not c.label.startswith(REPLACED_PREFIXES):
            continue
        best = None
        for f in c.faces():
            if f.geom_type != GeomType.CYLINDER:
                continue
            cyl = f.geom_adaptor().Cylinder()
            d = cyl.Axis().Direction()
            if abs(d.Y()) < 0.99:
                continue
            r = cyl.Radius()
            loc = cyl.Axis().Location()
            bb = f.bounding_box()
            # largest Y-axis cylinder in front of the mounting face = nose / bushing
            if bb.min.Y > 1.0:
                continue
            if best is None or r > best[0]:
                best = (r, loc.X(), loc.Z() - top, bb.min.Y, bb.max.Y)
        cx = round(c.bounding_box().center().X, 1)
        res.setdefault(c.label, []).append({"X": best[1], "Z": best[2], "r": best[0], "ymin": best[3], "ymax": best[4], "bbox_cx": cx})
    return res


# ------------------------------------------------------------------------------- assembly
def board_assembly(panel_outer_y_front=-3.0, panel_outer_y_rear=97.0, with_hardware=True):
    """Return dict name -> (shape, category). Categories: pcb, smd, jack, pot, spacer, toggle, usb, led,
    lightpipe, hardware. Front panel outer face Y is needed to place nuts/ferrules."""
    f = iface()["front_panel"]["parts"]
    parts = {}
    for lab, s in step_children():
        cat = "pcb" if lab == "hpa4_PCB" else "smd"
        name = lab
        i = 1
        while name in parts:
            i += 1
            name = f"{lab}#{i}"
        parts[name] = (s, cat)
    for ref, x in zip(f["jack"]["refs"], f["jack"]["X_axis"]):
        parts[ref] = (jack_parts(x)["body"], "jack")
        if with_hardware:
            parts[ref + "_ferrule"] = (jack_hardware(x, panel_outer_y_front), "hardware")
            parts[ref + "_spacer_ring"] = (jack_spacer_ring(x, panel_outer_y_front), "hardware")
    for ref, x in zip(f["pot"]["refs"], f["pot"]["X_axis"]):
        pp = pot_parts(x)
        parts[ref] = (pp["body"], "pot")
        parts[ref + "_spacer"] = (pp["spacer"], "spacer")
        if with_hardware:
            parts[ref + "_nut"] = (pot_hardware(x, panel_outer_y_front), "hardware")
    for ref, x in zip(f["toggle"]["refs"], f["toggle"]["X_axis"]):
        tp = toggle_parts(x)
        parts[ref] = (tp["body"], "toggle")
        parts[ref + "_lever"] = (tp["lever"], "lever")
        if with_hardware:
            parts[ref + "_nut"] = (toggle_hardware(x, panel_outer_y_front), "hardware")
    for ref, s in usb_parts().items():
        parts[ref] = (s, "usb")
    parts["D3"] = (led_part(), "led")
    parts["LIGHTPIPE"] = (lightpipe(panel_outer_y_rear), "lightpipe")
    for ref, s in missing_smd().items():
        parts[ref] = (s, "smd")
    return parts


# ---------------------------------------------------------------- content stamps (final audit F-07)
# Freshness is proven by content hashes, not file times (a clone or checkout reorders mtimes): enclosure.py records the
# hashes of its inputs in mech/out/manifest.json, fit_check.py records its inputs (these + the exports) in fit_check.md,
# and scripts/make_release.py recomputes both.
REPO = Path(__file__).resolve().parents[1]
STAMP_SOURCES = ["mech/enclosure.py", "mech/knob.py", "mech/board_model.py", "mech/interface.yaml", "out/fab/hpa4_revB.step"]


def content_stamp(rel_paths):
    """{repo-relative path: first 16 hex of its SHA-256}."""
    import hashlib
    return {p: hashlib.sha256((REPO / p).read_bytes()).hexdigest()[:16] for p in rel_paths}


def export_files():
    """Repo-relative paths of the enclosure exports (mech/out/*.stl|step|3mf)."""
    return sorted(str(p.relative_to(REPO)) for p in (REPO / "mech" / "out").iterdir() if p.suffix in (".stl", ".step", ".3mf"))
