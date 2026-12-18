"""Placement checks for hw/hpa4.kicad_pcb (run with KiCad's Python, see build_pcb.sh). Exit 1 on any FAIL.

1. mechanical parts at mech/interface.yaml positions (pads, +-0.1 mm), pots on B.Cu with the pin map after the flip
2. crystal pads <= 5 mm from their IC's XTI/XTO pins
3. decoupling: the cap's supply pad <= 3.0 mm from its IC pin (pairs = pcb_place aims; spec `decoupling:` map must agree)
4. I2S Manhattan length bridge -> 74LVC125A -> 22R -> DAC < 30 mm per signal
5. LM27761 U5 >= 50 mm from every pot pad and >= 25 mm from every attenuator / OPA1612 input pad
6. no top-side courtyard within 1 mm of a pot pad; every courtyard inside the outline except the panel parts
7. no SMD pad within 1.0 mm of the front/rear edge (panel grooves), except J1/J2 and D3 (interface.yaml positions)
8. bottom side in 3D (interface.yaml rev 3): each pot sits on its spacer; every other part's THT lead that comes through
   under (or within 0.5 mm of) a pot body must be a trimmed jack pin, and the pot seating plane must clear it by
   >= 0.3 mm worst case; the spacer outline keeps >= 0.5 mm from all other THT pads; pot pins protrude >= 0.5 mm
   above the top copper worst case; the 3D model offset equals the spacer thickness
"""
import json
import math
import os
import sys

import pcbnew

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import pcb_place as PL  # noqa: E402

B = pcbnew.LoadBoard(os.path.join(ROOT, "hw", "hpa4.kicad_pcb"))
INP = json.load(open(os.path.join(ROOT, "out", "pcb", "inputs.json")))
IF = INP["interface"]
res = {"pass": True, "checks": {}}
lines = []


def xy(v):
    return pcbnew.ToMM(v.x) - 100.0, 200.0 - pcbnew.ToMM(v.y)


def fp(ref):
    return B.FindFootprintByReference(ref)


def pad(ref, num):
    ps = [p for p in fp(ref).Pads() if p.GetNumber() == num]
    return xy(ps[0].GetPosition())


def pads(ref, num):
    return [xy(p.GetPosition()) for p in fp(ref).Pads() if p.GetNumber() == num]


def rec(name, ok, detail):
    res["checks"].setdefault(name, []).append({"ok": bool(ok), "detail": detail})
    if not ok:
        res["pass"] = False
    lines.append(f"  [{'ok' if ok else 'FAIL'}] {detail}")


def near(a, b, tol=0.1):
    return abs(a[0] - b[0]) <= tol and abs(a[1] - b[1]) <= tol


# ---------------------------------------------------------------- 1 mechanical
lines.append("1. mechanical positions vs mech/interface.yaml (tol 0.1 mm)")
for h, p in IF["mounting_holes"]["positions"].items():
    got = xy(fp(h).GetPosition())
    rec("mech", near(got, (p["X"], p["Y"])), f"{h} at ({got[0]:.2f},{got[1]:.2f}) want ({p['X']},{p['Y']})")
jk = IF["front_panel"]["parts"]["jack"]
for ref, X in zip(jk["refs"], jk["X_axis"]):
    want = {"T": (X + 8.115, 16.20), "R": (X + 8.115, 9.85), "S": (X + 8.115, 3.50), "TN": (X - 8.115, 16.20),
            "RN": (X - 8.115, 9.85), "SN": (X - 8.115, 3.50)}
    bad = [k for k, w in want.items() if not near(pad(ref, k), w, 0.05)]
    rec("mech", not bad and not fp(ref).IsFlipped(), f"{ref} T/R/S + TN/RN/SN pads at X_axis {X} +-8.115, Y 16.20/9.85/3.50, top side {'' if not bad else 'BAD ' + str(bad)}")
pt = IF["front_panel"]["parts"]["pot"]
for ref, X in zip(pt["refs"], pt["X_axis"]):
    f = fp(ref)
    # bottom mount: physical part turned over about the front-back axis -> pad x mirrored, pin identity kept.
    want = {"A1": (X - 2.5, 4.49), "W1": (X, 4.49), "B1": (X + 2.5, 4.49),
            "A2": (X - 2.5, 7.0), "W2": (X, 7.0), "B2": (X + 2.5, 7.0), "SW1": (X - 2.5, 13.25), "SW2": (X + 2.5, 13.25)}
    bad = [k for k, w in want.items() if not near(pad(ref, k), w, 0.05)]
    rec("mech", f.IsFlipped() and f.GetLayer() == pcbnew.B_Cu and not bad,
        f"{ref} on B.Cu, pads A/W/B at X {X}-2.5/0/+2.5, Y 4.49 (gang 1) / 7.00 (gang 2), SW holes Y 13.25 {'' if not bad else 'BAD ' + str(bad)}")
tg = IF["front_panel"]["parts"]["toggle"]
for ref, X in zip(tg["refs"], tg["X_axis"]):
    want = {"1": (X + 2.54, 8.60), "2": (X, 8.60), "3": (X - 2.54, 8.60), "4": (X + 2.54, 11.14), "5": (X, 11.14),
            "6": (X - 2.54, 11.14), "7": (X + 2.54, 3.52), "8": (X - 2.54, 3.52)}
    bad = [k for k, w in want.items() if not near(pad(ref, k), w, 0.05)]
    rec("mech", not bad, f"{ref} pins 1-2-3 Y 8.60, 4-5-6 Y 11.14, supports Y 3.52 at X_axis {X} {'' if not bad else 'BAD ' + str(bad)}")
usb = IF["rear_panel"]["usb_c"]
for ref, X in usb["X_center"].items():
    o = xy(fp(ref).GetPosition())
    vb = pads(ref, "A4")[0]
    rec("mech", near(o, (X, usb["mating_face_Y"] - 3.65)) and abs(vb[1] - 86.805) < 0.05,
        f"{ref} origin ({o[0]:.2f},{o[1]:.2f}) want ({X},{usb['mating_face_Y'] - 3.65:.2f}); signal pad row Y {vb[1]:.2f}; mating face Y 94.5")
d3 = IF["rear_panel"]["led"]["position"]
got = xy(fp("D3").GetPosition())
rec("mech", near(got, (d3["X"], d3["Y"])), f"D3 at ({got[0]:.2f},{got[1]:.2f}) want ({d3['X']},{d3['Y']})")

# ---------------------------------------------------------------- 2 crystals
lines.append("2. crystal <= 5 mm from its IC (crystal pad centre to XTI/XTO pin centre)")
xtal = {"Y2": ("U16", "4", "3")}
for k in range(1, 5):
    xtal[f"Y{k}01"] = (f"U{k}01", "12", "13")
for y, (ic, xi, xo) in xtal.items():
    d1 = math.dist(pad(y, "1"), pad(ic, xi))
    d3_ = math.dist(pad(y, "3"), pad(ic, xo))
    rec("crystal", max(d1, d3_) <= 5.0, f"{y}-{ic}: XTI {d1:.2f} mm, XTO {d3_:.2f} mm")

# ---------------------------------------------------------------- 3 decoupling
lines.append("3. decoupling cap supply pad to IC pin: <= 3.0 mm for <= 100 nF, <= 4.0 mm for bulk >= 1 uF")
aims = {r: v[4] for r, v in PL.P.items() if v[4] and r.startswith("C")}
for c, tgt in INP["decoupling"].items():
    rec("decoupling_spec", aims.get(c) == tgt, f"spec decoupling {c} -> {tgt}: placement aim {aims.get(c)}")
for c, tgt in sorted(aims.items()):
    ic, pn = tgt.split(".")
    tp = pad(ic, pn)
    sig = [xy(p.GetPosition()) for p in fp(c).Pads() if p.GetNetname() != "GND"] or [xy(p.GetPosition()) for p in fp(c).Pads()]
    d = min(math.dist(s, tp) for s in sig)
    val = fp(c).GetValue()
    lim = 3.0 if val.endswith(("nF", "pF")) else 4.0   # HF decoupling at the pin; bulk (>= 1 uF) within 4 mm
    rec("decoupling", d <= lim, f"{c} ({val}) -> {tgt}: {d:.2f} mm (limit {lim})")

# ---------------------------------------------------------------- 4 I2S
lines.append("4. I2S Manhattan length bridge -> buffer -> 22R -> DAC (< 30 mm)")
# bridge pin, 22R index, DAC pin; the buffer gate (A/Y pins) is taken from the netlist, so gate swaps need no edit here
SIG = {"BCK": ("19", "06", "13"), "LRCK": ("5", "07", "15"), "DATA": ("17", "08", "14"), "SCK": ("18", "09", "12")}


def manh(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


worst = 0
for k in range(1, 5):
    for s, (bp, rr, dp) in SIG.items():
        bpad = [p for p in fp(f"U{k}04").Pads()]
        ain = [p.GetNumber() for p in bpad if p.GetNetname().endswith(f"S{k}_I2S_{s}_SRC")][0]
        yout = [p.GetNumber() for p in bpad if p.GetNetname().endswith(f"S{k}_I2S_{s}_BUF")][0]
        rref = f"R{k}{rr}"
        rp = {p.GetNetname().split("/")[-1]: xy(p.GetPosition()) for p in fp(rref).Pads()}
        rbuf = [v for n, v in rp.items() if n.endswith("_BUF")][0]
        rdac = [v for n, v in rp.items() if not n.endswith("_BUF")][0]
        L = (manh(pad(f"U{k}01", bp), pad(f"U{k}04", ain)) + manh(pad(f"U{k}04", yout), rbuf)
             + manh(rdac, pad(f"U{k}02", dp)))
        worst = max(worst, L)
        rec("i2s", L < 30.0, f"S{k} {s} (buffer {ain}A/{yout}Y): {L:.1f} mm")

# ---------------------------------------------------------------- 5 charge pump distances
lines.append("5. LM27761 (U5) distances")
u5 = xy(fp("U5").GetPosition())
dpot = min(math.dist(u5, xy(p.GetPosition())) for r in pt["refs"] for p in fp(r).Pads())
rec("u5", dpot >= 50.0, f"U5 to nearest pot pad {dpot:.1f} mm (>= 50)")
ana = []
for k in range(1, 5):
    for r in (f"R{k}12", f"R{k}13", f"R{k}14", f"R{k}15"):
        ana += [xy(p.GetPosition()) for p in fp(r).Pads()]
    ana += [pad(f"U{k}03", "3"), pad(f"U{k}03", "5")]
da = min(math.dist(u5, a) for a in ana)
rec("u5", da >= 25.0, f"U5 to nearest attenuator / OPA1612 input pad {da:.1f} mm (>= 25)")

# ---------------------------------------------------------------- 6 courtyards near pot pads / outside board
lines.append("6. top courtyards vs pot pads (1 mm), courtyards inside the outline")


def bbox(f, layer):
    sh = f.GetCourtyard(layer)
    if sh.OutlineCount() == 0:
        return None
    b = sh.BBox()
    x0, y1 = xy(pcbnew.VECTOR2I(b.GetLeft(), b.GetTop()))
    x1, y0 = xy(pcbnew.VECTOR2I(b.GetRight(), b.GetBottom()))
    return x0, y0, x1, y1


for f in B.GetFootprints():
    f.BuildCourtyardCaches()
potpads = [(xy(p.GetPosition()), pcbnew.ToMM(p.GetSize().x) / 2) for r in pt["refs"] for p in fp(r).Pads()]
viol = []
for f in B.GetFootprints():
    if f.IsFlipped() or f.GetReference().startswith(("RV", "J5", "J6", "J7", "J8", "SW")):
        continue
    bb = bbox(f, pcbnew.F_CrtYd)
    if not bb:
        continue
    for (px, py), r in potpads:
        dx = max(bb[0] - px, 0, px - bb[2])
        dy = max(bb[1] - py, 0, py - bb[3])
        if math.hypot(dx, dy) < r + 1.0:
            viol.append(f.GetReference())
rec("potkeepout", not viol, f"top parts within 1 mm of a pot pad: {sorted(set(viol)) or 'none'}")
panel = {"J1", "J2", "J501", "J601", "J701", "J801", "SW601", "SW701", "SW801", "RV501", "RV601", "RV701", "RV801"}
out = []
for f in B.GetFootprints():
    if f.GetReference() in panel:
        continue
    bb = bbox(f, pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd)
    if bb and (bb[0] < 0 or bb[1] < 0 or bb[2] > PL.BOARD_W or bb[3] > PL.BOARD_D):
        out.append(f.GetReference())
rec("outline", not out, f"courtyards outside the board (excluding panel parts): {out or 'none'}")
bottom = sorted(f.GetReference() for f in B.GetFootprints() if f.IsFlipped())
rec("bottom", bottom == sorted(pt["refs"]), f"parts on the bottom side: {bottom}")

# ---------------------------------------------------------------- 7 panel edges
lines.append("7. SMD pads >= 1.0 mm from the front/rear edges (except J1/J2/D3)")
edge = []
for f in B.GetFootprints():
    if f.GetReference() in ("J1", "J2", "D3"):
        continue
    for p in f.Pads():
        if p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
            continue
        bb = p.GetBoundingBox()
        y_top = 200.0 - pcbnew.ToMM(bb.GetTop())
        y_bot = 200.0 - pcbnew.ToMM(bb.GetBottom())
        if y_bot < 1.0 or y_top > PL.BOARD_D - 1.0:
            edge.append(f.GetReference())
rec("edge", not edge, f"SMD pads within 1 mm of the front/rear edge: {sorted(set(edge)) or 'none'}")
d3pad = max(200.0 - pcbnew.ToMM(p.GetBoundingBox().GetTop()) for p in fp("D3").Pads())
lines.append(f"  [info] D3 pads reach Y {d3pad:.2f} ({PL.BOARD_D - d3pad:.2f} mm from the rear edge; position fixed by interface.yaml)")

# ---------------------------------------------------------------- 8 bottom side in 3D
bd = IF["board"]
sp = pt["spacer"]
trim = jk["pin_trim"]
t, t_tol = sp["thickness"], sp["tolerance"]
p_cut, p_tol = trim["protrusion_below_board"], trim["tolerance"]
L_pin = pt["pin_length_below_seating"]
bt, bt_tol = bd["thickness"], bd["thickness_tolerance"]
CLEAR_MIN, PROTRUDE_MIN, NEAR = 0.3, 0.5, 0.5
lines.append(f"8. bottom side 3D: pot seating plane {t} +-{t_tol} below the board (spacer); trimmed jack {'/'.join(trim['pins'])} pins "
             f"{p_cut} +-{p_tol} below the board; need >= {CLEAR_MIN} pot-to-joint, >= {PROTRUDE_MIN} pot pin protrusion")
# pot pins above the top copper (nominal and worst case: thick spacer + thick board)
prot_nom = L_pin - t - bt
prot_min = L_pin - (t + t_tol) - (bt + bt_tol)
rec("pot_3d", round(prot_min, 3) >= PROTRUDE_MIN,
    f"pot pin protrusion above top copper: {L_pin} - {t} - {bt} = {prot_nom:.2f} nominal, {prot_min:.2f} worst (>= {PROTRUDE_MIN})")
rec("pot_3d", round(t + pt["body"]["height"], 3) <= IF["height_limits"]["bottom_max_component_height"],
    f"pot lowest point {t + pt['body']['height']:.2f} below the board bottom (limit {IF['height_limits']['bottom_max_component_height']})")
bw = pt["body"]["width"] / 2
by0, by1 = pt["body"]["mount_face_Y"], pt["body"]["rear_Y"]
sx0, sx1 = sp["outline"]["X"]
sy0, sy1 = sp["outline"]["Y"]


def rect_gap(px, py, r, x0, x1, y0, y1):
    dx = max(x0 - px, 0, px - x1)
    dy = max(y0 - py, 0, py - y1)
    return math.hypot(dx, dy) - r


for ref, X in zip(pt["refs"], pt["X_axis"]):
    pot_z = [m.m_Offset.z for m in fp(ref).Models() if "spacer" not in m.m_Filename]
    has_sp = any("spacer" in m.m_Filename for m in fp(ref).Models())
    rec("pot_3d", bool(pot_z) and all(abs(z - t) < 1e-6 for z in pot_z) and has_sp,
        f"{ref} 3D: pot model z offset {[round(z, 2) for z in pot_z]} (= spacer {t}), spacer model {'present' if has_sp else 'MISSING'}")
    under, sp_hits = [], []
    for f in B.GetFootprints():
        if f.GetReference() == ref:
            continue
        for p in f.Pads():
            if p.GetAttribute() != pcbnew.PAD_ATTRIB_PTH:
                continue
            (px, py), r = xy(p.GetPosition()), pcbnew.ToMM(p.GetSize().x) / 2
            g_sp = rect_gap(px, py, r, X + sx0, X + sx1, sy0, sy1)
            if g_sp < NEAR:
                sp_hits.append(f"{f.GetReference()}.{p.GetNumber()} {g_sp:+.2f}")
            g = rect_gap(px, py, r, X - bw, X + bw, by0, by1)
            if g >= NEAR:
                continue          # clear in 2D
            name = f"{f.GetReference()}.{p.GetNumber()}"
            if f.GetReference() in jk["refs"] and p.GetNumber() in trim["pins"]:
                c_nom = t - p_cut
                c_min = (t - t_tol) - (p_cut + p_tol)
                ok = round(c_min, 3) >= CLEAR_MIN
                under.append((ok, f"{name} (2D {g:+.2f}) trimmed lead {p_cut}+-{p_tol}: Z gap {c_nom:.2f} nominal, {c_min:.2f} worst"))
            else:
                lead = 4.0 if f.GetReference() in jk["refs"] else None
                under.append((False, f"{name} (2D {g:+.2f}) UNTRIMMED lead under the pot body"
                               + (f": {lead - bt:.1f} below the board vs seating plane {t}" if lead else "")))
    ok = all(o for o, _ in under)
    rec("pot_3d", ok, f"{ref} body X {X - bw:.2f}..{X + bw:.2f}, leads under it: " + ("; ".join(d for _, d in under) or "none"))
    rec("pot_3d", not sp_hits, f"{ref} spacer X {X + sx0:.2f}..{X + sx1:.2f} Y {sy0}..{sy1} vs other THT pads (>= {NEAR}): {', '.join(sp_hits) or 'clear'}")

res["i2s_worst_mm"] = round(worst, 1)
os.makedirs(os.path.join(ROOT, "out", "pcb"), exist_ok=True)
json.dump(res, open(os.path.join(ROOT, "out", "pcb", "placement_check.json"), "w"), indent=1)
print("\n".join(lines))
fails = sum(1 for v in res["checks"].values() for i in v if not i["ok"])
print(f"placement checks: {'PASS' if res['pass'] else 'FAIL'} ({fails} failing items)")
sys.exit(0 if res["pass"] else 1)
