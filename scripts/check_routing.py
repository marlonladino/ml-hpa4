"""ML-HPA4 routed-board checks that KiCad's DRC does not do (Gate 4 round 1 findings G4-01 ... G4-12).
Runs in KiCad's Python (pcbnew) on hw/hpa4.kicad_pcb:

  $KPY scripts/check_routing.py hw/hpa4.kicad_pcb      -> out/pcb/route/check_routing.json, exit 1 on FAIL

FAIL rules
  via_in_pad      a via whose copper touches an SMD pad that is not an exposed pad (G4-01)
  ep_vias         an EP via that is not tented from the bottom, or an EP paste window closer than PASTE_KEEP (route_pcb.py) to a via drill
  l4_forbidden    copper on L4 of a USB_90 net, an I2S net other than the LRCK_SRC hop, a crystal net, a VOL net,
                  or a power-class net (PWR_IN / PWR_RAIL) narrower than its class width (G4-03)
  l4_reference    an L4 segment of an AUDIO / AUDIO_OUT / LRCK_SRC net over an L3 power band other than V_POS / V_NEG
  jump_gnd        a USB (USB_90, USB_CC*) or LRCK_SRC via without a GND via within 1.0 mm (G4-03, G4-05); audio
                  jump vias without one are reported (audio_vias_without_gnd_1mm)
  usb_zone        a USB_90 track closer than 0.45 mm to zone fill of another net on its layer (G4-04)
  silk            visible silk text < 1.0 mm high or < 0.15 mm stroke, silk line < 0.15 mm (G4-07)
  bridge_vdd_cap  C k04 (PCM2706C VDD 1 uF) pad farther than 3.0 mm (centre to centre) from U k01 pin 21 (G4-09)
  cap_gnd_via     a capacitor GND pad farther than 2.0 mm from a GND via (G4-09, C122)
  fragments       an L1/L4 GND pour piece longer than 5 mm tied to the net at fewer than 2 points (vias or
                  through-hole pads) (G4-10)
  footprints      a pad that differs from the library footprint (number, position, size, shape, drill, copper
                  layers); replaces KiCad's whole-footprint lib_footprint_mismatch compare (G4-06)
  pwr_vias        a PWR_IN L4 run end with a via group < 4 (< 1 on the USB side VBUS_J1 / VBUS_F / V_USB,
                  <= 0.5 A), a V_POS one < 2, or the V_AUX L3 band
                  with < 4 vias at FB2.2 / C3.1 (Gate 4 round 2: G4-13, N12)
  l3_section      the V_BR band's copper section (vertical cut) below 2.0 mm anywhere (round 2, G4-11)
  (l4_reference also fails an LRCK_SRC L4 segment over no L3 copper)
Reported only: L4 length of every net, USB coupled fraction per pair, L3 band necks < 0.5 mm, EP paste coverage,
L3 band minimum copper section, L4 audio length over an L3 void (no L3 copper under it), vias per power layer change.
"""
import json
import math
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(__file__))
import route_pcb as RP  # noqa: E402

MM = pcbnew.FromMM
TO = pcbnew.ToMM
ROOT = os.path.join(os.path.dirname(__file__), "..")
STOCK = os.path.expanduser("~/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints")
LIBS = {"lcsc": os.path.join(ROOT, "hw", "libs", "lcsc", "lcsc.pretty")}
SILK = (pcbnew.F_SilkS, pcbnew.B_SilkS)
CLS_W = {"PWR_IN": 1.0, "PWR_RAIL": 0.5, "AUDIO_OUT": 0.5, "AUDIO": 0.25, "USB_90": 0.145, "Default": 0.2}
PITCH = 0.295
QUIET_L3 = {"GND", "V_POS", "V_NEG"}


def xy(p):
    return TO(p.x), TO(p.y)


def seg_pts(t, step=0.1):
    (ax, ay), (bx, by) = xy(t.GetStart()), xy(t.GetEnd())
    n = max(1, int(math.hypot(bx - ax, by - ay) / step))
    return [(ax + (bx - ax) * i / n, ay + (by - ay) * i / n) for i in range(n + 1)]


def seg_dist(p, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    u = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L2))
    return math.hypot(p[0] - ax - u * dx, p[1] - ay - u * dy)


def vec(x, y):
    return pcbnew.VECTOR2I(MM(x), MM(y))


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "hw", "hpa4.kicad_pcb")
    b = pcbnew.LoadBoard(path)
    fail = {}
    rep = {}

    def bad(rule, msg):
        fail.setdefault(rule, []).append(msg)

    tracks = [t for t in b.GetTracks() if t.GetClass() == "PCB_TRACK"]
    vias = [t for t in b.GetTracks() if t.GetClass() == "PCB_VIA"]
    pads = [p for fp in b.GetFootprints() for p in fp.Pads()]
    cls = {}
    for n in set(t.GetNetname() for t in b.GetTracks()) | set(p.GetNetname() for p in pads):
        ni = b.FindNet(n)
        cls[n] = ni.GetNetClassName() if ni else "Default"
        if "," in cls[n]:
            cls[n] = cls[n].split(",")[0]
    ep_keys = {(r, n) for r, n in RP.EP_PADS.items()}

    # ---------------------------------------------------------------- G4-01 via in pad, EP vias
    n_vip = 0
    for v in vias:
        c = v.GetPosition()
        r = v.GetWidth(pcbnew.F_Cu) // 2
        for p in pads:
            if p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD or not p.IsOnCopperLayer():
                continue
            if (p.GetParentFootprint().GetReference(), p.GetNumber()) in ep_keys:
                continue
            lay = pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu
            if p.GetEffectiveShape(lay).Collide(c, r):
                n_vip += 1
                bad("via_in_pad", f"{v.GetNetname()} via at {xy(c)} in {p.GetParentFootprint().GetReference()}."
                                  f"{p.GetNumber()}")
    ep = {}
    for fp in b.GetFootprints():
        ref = fp.GetReference()
        if ref not in RP.EP_PADS:
            continue
        epad = [p for p in fp.Pads() if p.GetNumber() == RP.EP_PADS[ref]][0]
        ins = [v for v in vias if epad.HitTest(v.GetPosition())]
        win = [p for p in fp.Pads() if not p.GetNumber() and p.IsOnLayer(pcbnew.F_Paste)]
        area = sum(TO(p.GetSize(pcbnew.F_Cu).x) * TO(p.GetSize(pcbnew.F_Cu).y) for p in win)
        es = epad.GetSize(pcbnew.F_Cu)
        ep[ref] = {"vias": len(ins), "windows": len(win), "paste_cov": round(area / (TO(es.x) * TO(es.y)), 2),
                   "ep_own_paste": epad.IsOnLayer(pcbnew.F_Paste)}
        for v in ins:
            if v.GetBackTentingMode() != pcbnew.TENTING_MODE_TENTED:
                bad("ep_vias", f"{ref} via at {xy(v.GetPosition())} not tented on B.Mask")
            for w in win:
                if w.GetEffectiveShape(pcbnew.F_Paste).Collide(v.GetPosition(), v.GetDrill() // 2 + MM(RP.PASTE_KEEP - 0.005)):
                    bad("ep_vias", f"{ref} paste window over the via at {xy(v.GetPosition())}")
        if epad.IsOnLayer(pcbnew.F_Paste) and ins:
            bad("ep_vias", f"{ref} EP still has its full paste opening over {len(ins)} vias")
    rep["ep"] = ep
    rep["via_in_pad"] = n_vip

    # ---------------------------------------------------------------- G4-03 L4
    l4 = {}
    for t in tracks:
        if t.GetLayer() == pcbnew.B_Cu:
            l4[t.GetNetname()] = l4.get(t.GetNetname(), 0.0) + TO(t.GetLength())
    rep["L4_nets"] = {n: round(v, 2) for n, v in sorted(l4.items())}
    rep["L4_total_mm"] = round(sum(l4.values()), 1)
    rep["L4_net_count"] = len(l4)
    in2 = [z for z in b.Zones() if not z.GetIsRuleArea() and z.IsOnLayer(pcbnew.In2_Cu)
           and z.GetNetname() not in QUIET_L3]
    for t in tracks:
        if t.GetLayer() != pcbnew.B_Cu:
            continue
        n, c = t.GetNetname(), cls.get(t.GetNetname(), "Default")
        if c == "USB_90" or ("_I2S_" in n and not n.endswith("LRCK_SRC")) or "_XT" in n or n.startswith("HUB_X") \
                or n.startswith("VOL"):
            bad("l4_forbidden", f"{n} ({c}) {TO(t.GetLength()):.2f} mm on L4")
        if c in ("PWR_IN", "PWR_RAIL") and TO(t.GetWidth()) < CLS_W[c] - 1e-3:
            bad("l4_forbidden", f"{n} {TO(t.GetWidth()):.2f} mm wide on L4 (class {c} {CLS_W[c]})")
        if c in ("AUDIO", "AUDIO_OUT") or n.endswith("LRCK_SRC"):
            for q in seg_pts(t, 0.2):
                pv = vec(*q)
                hit = [z.GetNetname() for z in in2 if z.Outline().Collide(pv, MM(0.3))]
                if hit:
                    bad("l4_reference", f"{n} L4 at {q} over L3 {hit[0]}")
                    break

    # ---------------------------------------------------------------- G4-03 / G4-05 GND via next to jumps
    gv = [xy(v.GetPosition()) for v in vias if v.GetNetname() == "GND"]
    jumps = 0
    aud = []
    for v in vias:
        n = v.GetNetname()
        c = cls.get(n, "Default")
        hard = c == "USB_90" or n.startswith("USB_CC") or n.endswith("LRCK_SRC")
        if hard or c in ("AUDIO", "AUDIO_OUT"):
            jumps += 1
            p = xy(v.GetPosition())
            d = min(math.hypot(p[0] - g[0], p[1] - g[1]) for g in gv)
            if d > 1.0 + 1e-3:
                if hard:
                    bad("jump_gnd", f"{n} via at {p}: nearest GND via {d:.2f} mm")
                else:
                    aud.append((n, round(d, 2)))
    rep["signal_vias_checked"] = jumps
    # audio jumps (over L3 GND / V_POS / V_NEG): best effort, reported with the distance to the nearest GND via
    rep["audio_vias_without_gnd_1mm"] = aud

    # ---------------------------------------------------------------- G4-02 coupled fraction
    pairs = [("USB_DP_J", "USB_DN_J")] + [(f"S{k}_USB_DP{s}", f"S{k}_USB_DN{s}") for k in range(1, 5)
                                          for s in ("", "_H")]
    cf = {}
    for P, N in pairs:
        tp = [t for t in tracks if t.GetNetname() == P and t.GetLayer() == pcbnew.F_Cu]
        tn = [(xy(t.GetStart()), xy(t.GetEnd())) for t in tracks if t.GetNetname() == N
              and t.GetLayer() == pcbnew.F_Cu]
        if not tp:
            continue
        tot = cpl = 0.0
        step = 0.05
        for t in tp:
            for q in seg_pts(t, step)[:-1]:
                tot += step
                d = min(seg_dist(q, a, c) for a, c in tn)
                if abs(d - PITCH) <= 0.02:
                    cpl += step
        cf[P[:-3] if P.endswith("_DP") else P] = {"len": round(tot, 2), "coupled": round(cpl, 2),
                                                  "fraction": round(cpl / tot, 2) if tot else 0.0}
    rep["usb_coupled"] = cf

    # ---------------------------------------------------------------- G4-04 USB to zone fill
    for t in tracks:
        if cls.get(t.GetNetname()) != "USB_90":
            continue
        s = pcbnew.SEG(t.GetStart(), t.GetEnd())
        for z in b.Zones():
            if z.GetIsRuleArea() or not z.IsOnLayer(t.GetLayer()) or z.GetNetname() == t.GetNetname():
                continue
            f = z.GetFilledPolysList(t.GetLayer())
            if f.Collide(s, t.GetWidth() // 2 + MM(0.45 - 0.005)):
                bad("usb_zone", f"{t.GetNetname()} segment {xy(t.GetStart())} < 0.45 mm to {z.GetNetname()} fill")
                break

    # ---------------------------------------------------------------- G4-07 silk
    n_txt = 0
    for fp in b.GetFootprints():
        items = list(fp.GraphicalItems()) + list(fp.GetFields())
        for g in items:
            if g.GetLayer() not in SILK:
                continue
            if g.GetClass() in ("PCB_TEXT", "PCB_FIELD"):
                if not g.IsVisible():
                    continue
                n_txt += 1
                if TO(g.GetTextHeight()) < 1.0 - 1e-6 or TO(g.GetTextThickness()) < 0.15 - 1e-6:
                    bad("silk", f"{fp.GetReference()} text '{g.GetText()}' {TO(g.GetTextHeight()):.2f}/"
                                f"{TO(g.GetTextThickness()):.2f}")
            elif g.GetClass() == "PCB_SHAPE" and not g.IsAnyFill() and TO(g.GetWidth()) < 0.15 - 1e-6:
                bad("silk", f"{fp.GetReference()} silk line {TO(g.GetWidth()):.2f} mm")
    for d in b.GetDrawings():
        if d.GetLayer() not in SILK:
            continue
        if d.GetClass() == "PCB_TEXT":
            n_txt += 1
            if TO(d.GetTextHeight()) < 1.0 - 1e-6 or TO(d.GetTextThickness()) < 0.15 - 1e-6:
                bad("silk", f"board text '{d.GetText()}' {TO(d.GetTextHeight()):.2f}/{TO(d.GetTextThickness()):.2f}")
        elif d.GetClass() == "PCB_SHAPE" and not d.IsAnyFill() and TO(d.GetWidth()) < 0.15 - 1e-6:
            bad("silk", f"board silk line {TO(d.GetWidth()):.2f} mm at {xy(d.GetStart())}")
    rep["silk_texts"] = n_txt

    # ---------------------------------------------------------------- G4-09 decoupling
    capd = {}
    for k in range(1, 5):
        u = b.FindFootprintByReference(f"U{k}01")
        c = b.FindFootprintByReference(f"C{k}04")
        p21 = [p for p in u.Pads() if p.GetNumber() == "21"][0]
        d = min(math.dist(xy(p21.GetPosition()), xy(p.GetPosition())) for p in c.Pads())
        capd[f"C{k}04"] = round(d, 2)
        if d > 3.0:
            bad("bridge_vdd_cap", f"C{k}04 {d:.2f} mm from U{k}01 pin 21")
    rep["bridge_vdd_cap_mm"] = capd
    worst = []
    for p in pads:
        ref = p.GetParentFootprint().GetReference()
        if not ref.startswith("C") or p.GetNetname() != "GND" or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
            continue
        q = xy(p.GetPosition())
        d = min(math.hypot(q[0] - g[0], q[1] - g[1]) for g in gv)
        worst.append((d, f"{ref}.{p.GetNumber()}"))
        if d > 2.0:
            bad("cap_gnd_via", f"{ref}.{p.GetNumber()} {d:.2f} mm from the nearest GND via")
    worst.sort(reverse=True)
    rep["cap_gnd_via_worst"] = [(n, round(d, 2)) for d, n in worst[:5]]

    # ---------------------------------------------------------------- G4-10 fragments
    gtht = [p.GetPosition() for p in pads if p.GetNetname() == "GND" and p.GetDrillSize().x > 0]
    gvp = [v.GetPosition() for v in vias if v.GetNetname() == "GND"]
    frag = {"L1": [0, 0], "L4": [0, 0]}
    for L, nm in ((pcbnew.F_Cu, "L1"), (pcbnew.B_Cu, "L4")):
        for z in b.Zones():
            if z.GetIsRuleArea() or z.GetNetname() != "GND" or not z.IsOnLayer(L):
                continue
            f = z.GetFilledPolysList(L)
            for i in range(f.OutlineCount()):
                sp = pcbnew.SHAPE_POLY_SET()
                sp.AddOutline(f.Outline(i))
                for h in range(f.HoleCount(i)):
                    sp.AddHole(f.Hole(i, h))
                na = sum(1 for q in gvp + gtht if sp.Contains(q))
                frag[nm][0] += 1
                if na < 2:
                    frag[nm][1] += 1
                    bb = sp.BBox()
                    ln = max(TO(bb.GetWidth()), TO(bb.GetHeight()))
                    if ln > 5.0:
                        bad("fragments", f"{nm} piece at {xy(bb.Centre())} {ln:.1f} mm long, {na} anchor(s)")
    rep["gnd_pieces"] = {k: {"pieces": v[0], "under_2_anchors": v[1]} for k, v in frag.items()}

    # ---------------------------------------------------------------- G4-11 L3 band necks (report)
    necks = {}
    for z in b.Zones():
        if z.GetIsRuleArea() or not z.IsOnLayer(pcbnew.In2_Cu) or z.GetNetname() == "GND":
            continue
        f = z.GetFilledPolysList(pcbnew.In2_Cu)
        e = f.CloneDropTriangulation()
        e.Deflate(MM(0.25), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.01))
        big = sum(1 for i in range(e.OutlineCount()) if e.Outline(i).Area() > MM(1) ** 2)
        if big > f.OutlineCount():
            necks[z.GetZoneName()] = f"{f.OutlineCount()} piece(s) split into {big} by a 0.5 mm erosion"
    rep["l3_necks_under_0.5mm"] = necks

    # ---------------------------------------------------------------- Gate 4 round 2: L4 audio over an L3 void
    # (report) L4 is 0.099 mm from L3; an AUDIO / AUDIO_OUT / LRCK_SRC L4 segment should see L3 copper of a
    # quiet net (GND fill, V_POS / V_NEG band) under it. Length (mm) of each net over no L3 copper at all (merged
    # antipads etc.), not counting 0.65 mm round its own vias (its own antipad). LRCK_SRC over a void: FAIL.
    quiet = [z.GetFilledPolysList(pcbnew.In2_Cu) for z in b.Zones()
             if not z.GetIsRuleArea() and z.IsOnLayer(pcbnew.In2_Cu) and z.GetNetname() in QUIET_L3]
    voids = {}
    for t in tracks:
        n, c = t.GetNetname(), cls.get(t.GetNetname(), "Default")
        if t.GetLayer() != pcbnew.B_Cu or not (c in ("AUDIO", "AUDIO_OUT") or n.endswith("LRCK_SRC")):
            continue
        own = [xy(v.GetPosition()) for v in vias if v.GetNetname() == n]
        pts = seg_pts(t, 0.05)
        step = TO(t.GetLength()) / max(1, len(pts) - 1)
        for q in pts[:-1]:
            if any(math.hypot(q[0] - o[0], q[1] - o[1]) < 0.65 for o in own):
                continue
            if not any(f.Contains(vec(*q)) for f in quiet):
                voids[n] = voids.get(n, 0.0) + step
    rep["l4_audio_over_l3_void_mm"] = {k: round(v, 2) for k, v in sorted(voids.items()) if v >= 0.05}
    for n, v in rep["l4_audio_over_l3_void_mm"].items():
        if n.endswith("LRCK_SRC"):
            bad("l4_reference", f"{n} {v} mm on L4 over no L3 copper")

    # ---------------------------------------------------------------- Gate 4 round 2: vias at power layer changes
    # G4-13 / N12: every place where a PWR_IN net's L4 run (> 2 mm) ends has a via group (vias joined by short
    # tracks) of >= 4 (ADR-009: 2 x 0.3 mm vias per amp, 2 A design current); the USB side (VBUS_J1, VBUS_F,
    # V_USB: eFuse, <= 0.5 A per the ADR-009 table) >= 1, reported; V_POS (OPA1622 V+ band link) >= 2.
    # The V_AUX L3 band: >= 4 V_AUX vias within 2.6 mm of FB2 pad 2 and of C3 pad 1.
    pv = {}
    # via groups: vias of one net joined by a short track (<= 2 mm, both ends on a via) count together
    pos = [(v.GetNetname(), xy(v.GetPosition())) for v in vias]
    par = list(range(len(pos)))

    def root(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    at = {}
    for i, (n, q) in enumerate(pos):
        at[(n, round(q[0], 2), round(q[1], 2))] = i
    for t in tracks:
        if TO(t.GetLength()) > 2.0:
            continue
        a, c = xy(t.GetStart()), xy(t.GetEnd())
        ia = at.get((t.GetNetname(), round(a[0], 2), round(a[1], 2)))
        ic = at.get((t.GetNetname(), round(c[0], 2), round(c[1], 2)))
        if ia is not None and ic is not None:
            par[root(ia)] = root(ic)
    seen = set()
    for i, v in enumerate(vias):
        n = v.GetNetname()
        k = 1 if n in ("VBUS_J1", "VBUS_F", "V_USB") else (2 if n == "V_POS" else (4 if cls.get(n) == "PWR_IN" else 0))
        if not k:
            continue
        p = v.GetPosition()
        if not any(t.GetNetname() == n and t.GetLayer() == pcbnew.B_Cu and TO(t.GetLength()) > 2.0 and
                   ((t.GetStart() - p).EuclideanNorm() < MM(0.01) or (t.GetEnd() - p).EuclideanNorm() < MM(0.01))
                   for t in tracks):
            continue                                  # not the end of an L4 run
        r = root(i)
        if r in seen:
            continue
        seen.add(r)
        cnt = sum(1 for j in range(len(pos)) if root(j) == r)
        pv[f"{n} {xy(p)}"] = cnt
        if cnt < k:
            bad("pwr_vias", f"{n} L4 layer change at {xy(p)}: {cnt} via(s), needs {k}")
    for key in ("FB2.2", "C3.1"):
        ref, num = key.split(".")
        fp = b.FindFootprintByReference(ref)
        if fp is None:
            continue
        pp = [p for p in fp.Pads() if p.GetNumber() == num][0].GetPosition()
        cnt = sum(1 for o in vias if o.GetNetname() == "V_AUX" and (o.GetPosition() - pp).EuclideanNorm() <= MM(2.6))
        pv[f"V_AUX band at {key}"] = cnt
        if cnt < 4:
            bad("pwr_vias", f"V_AUX band at {key}: {cnt} via(s), needs 4")
    rep["power_layer_change_vias"] = pv

    # ---------------------------------------------------------------- G4-11 (round 2): band copper section
    # minimum total copper across each horizontal L3 power band (sum over a vertical cut, every 0.1 mm in X,
    # 1 mm in from the band's ends); V_BR (feeds the 4 bridges) must keep >= 2.0 mm
    sect = {}
    for z in b.Zones():
        if z.GetIsRuleArea() or not z.IsOnLayer(pcbnew.In2_Cu) or z.GetNetname() == "GND":
            continue
        f = z.GetFilledPolysList(pcbnew.In2_Cu)
        bb = z.Outline().BBox()
        if TO(bb.GetWidth()) < 3 * TO(bb.GetHeight()):
            continue                                # only the long horizontal bands
        x0, x1 = TO(bb.GetX()) + 1.0, TO(bb.GetRight()) - 1.0
        y0, y1 = TO(bb.GetY()), TO(bb.GetBottom())
        worst = (1e9, None)
        x = x0
        while x <= x1:
            cut = pcbnew.SHAPE_POLY_SET()
            cut.NewOutline()
            for qx, qy in ((x - 0.025, y0 - 1), (x + 0.025, y0 - 1), (x + 0.025, y1 + 1), (x - 0.025, y1 + 1)):
                cut.Append(MM(qx), MM(qy))
            cut.BooleanIntersection(f)
            a = sum(cut.Outline(i).Area() for i in range(cut.OutlineCount())) / MM(1) ** 2
            if a / 0.05 < worst[0]:
                worst = (a / 0.05, round(x, 2))
            x += 0.1
        sect[z.GetZoneName()] = {"min_mm": round(worst[0], 2), "at_x": worst[1]}
        if z.GetNetname() == "V_BR" and worst[0] < 2.0:
            bad("l3_section", f"{z.GetZoneName()} copper section {worst[0]:.2f} mm at X {worst[1]} (< 2.0)")
    rep["l3_band_min_section"] = sect

    # ---------------------------------------------------------------- G4-06 pad-level footprint compare
    n_fp = 0
    for fp in b.GetFootprints():
        lid = fp.GetFPID()
        lib, name = str(lid.GetLibNickname()), str(lid.GetLibItemName())
        lp = LIBS.get(lib, os.path.join(STOCK, f"{lib}.pretty"))
        ref = pcbnew.FootprintLoad(lp, name)
        if ref is None:
            bad("footprints", f"{fp.GetReference()}: {lib}:{name} not found")
            continue
        n_fp += 1

        def sig(f):
            out = []
            for p in f.Pads():
                if not p.GetNumber() and not p.IsOnCopperLayer():
                    continue                     # paste-only windows (EP windowpanes are a deliberate change)
                q = p.GetFPRelativePosition()
                s = p.GetSize(pcbnew.F_Cu)
                d = p.GetDrillSize()
                cu = tuple(sorted(int(x) for x in p.GetLayerSet().CuStack()))
                if f.IsFlipped():
                    cu = tuple(sorted(int(pcbnew.FlipLayer(x)) for x in cu))
                out.append((p.GetNumber(), round(TO(q.x), 3), round(TO(q.y) * (-1 if f.IsFlipped() else 1), 3),
                            round(TO(s.x), 3), round(TO(s.y), 3), int(p.GetShape(pcbnew.F_Cu)), round(TO(d.x), 3),
                            round(TO(d.y), 3), len(cu)))
            return sorted(out)
        a, c = sig(fp), sig(ref)
        if a != c:
            diff = sorted(set(a) ^ set(c))[:3]
            bad("footprints", f"{fp.GetReference()} ({lib}:{name}) pads differ from the library: {diff}")
    rep["footprints_compared"] = n_fp

    rep["fail"] = fail
    out = os.path.join(ROOT, "out", "pcb", "route", "check_routing.json")
    json.dump(rep, open(out, "w"), indent=1)
    eps = ", ".join("%s %dv/%dw/%.0f%%" % (k, v["vias"], v["windows"], 100 * v["paste_cov"]) for k, v in sorted(ep.items()))
    print(f"check_routing: via-in-pad {n_vip}, EP (vias/paste windows/coverage) {eps}")
    print(f"  L4: {rep['L4_net_count']} nets, {rep['L4_total_mm']} mm (list in {out})")
    print("  USB coupled: " + ", ".join(f"{k} {v['coupled']:.1f}/{v['len']:.1f} mm ({v['fraction']:.0%})"
                                         for k, v in cf.items()))
    print(f"  C k04 to pin 21: {capd}; worst cap GND pad to via: {rep['cap_gnd_via_worst'][:3]}")
    print(f"  GND pieces: {rep['gnd_pieces']}; L3 necks < 0.5 mm: {necks or 'none'}")
    print(f"  L3 band min copper section: {sect}")
    print(f"  L4 audio over an L3 void (mm): {rep['l4_audio_over_l3_void_mm'] or 'none'}")
    print(f"  vias at power layer changes: {pv}")
    print(f"  footprints compared pad by pad: {n_fp}; signal vias checked for a GND via <= 1 mm: {jumps} "
          f"(audio vias without one, reported: {len(aud)}, worst {max([d for _, d in aud], default=0):.2f} mm)")
    if fail:
        for k, v in fail.items():
            print(f"FAIL {k} ({len(v)}): " + "; ".join(v[:6]) + (" ..." if len(v) > 6 else ""))
        return 1
    print("check_routing: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
