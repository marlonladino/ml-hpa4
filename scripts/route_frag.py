"""Gate 4 (G4-10): L1 / L4 GND pour pieces must be tied to L2 at two points at least.
Runs in KiCad's Python on a filled board (called from route_pcb.py finish):
  * anchors of a piece = GND vias + GND through-hole pads inside it;
  * a piece with < 2 anchors gets GND vias at the points farthest from its anchors where a via fits: inside the
    piece and inside the GND fill of the other copper layers (L3 power band allowed) by >= via radius + 0.05,
    >= 0.4 mm from any SMD pad edge (no via in a pad, G4-01), drill-to-drill >= 0.55 mm;
  * a piece where no via fits is removed by a fill keep-out of its own outline (rule area on that layer: no zone
    fill, tracks/vias/pads allowed) when nothing but the pour joins it to the net (no SMD GND pad, no GND track
    end inside); otherwise it stays and is reported (it is then the pad's own connection, not a shield).
"""
import math

import pcbnew

MM = pcbnew.FromMM
VIA_R, DRILL = 0.3, 0.3
STEP = 0.2



def _cands(sp, bb, ero, step, fills, other, drills, smd):
    spe = _erode(sp, ero)
    cands = []
    x = bb.GetX() + MM(step / 2)
    while x < bb.GetRight():
        y = bb.GetY() + MM(step / 2)
        while y < bb.GetBottom():
            q = pcbnew.VECTOR2I(int(x), int(y))
            y += MM(step)
            if not spe.Contains(q):
                continue
            if not all(any(f.Contains(q) for f in fills[L]) for L in other):
                continue
            if any(math.hypot(d[0].x - q.x, d[0].y - q.y) < d[1] + MM(DRILL / 2 + 0.4) for d in drills):
                continue
            if any(p.GetBoundingBox().Inflate(MM(VIA_R + 0.1)).Contains(q) for p in smd):
                continue
            cands.append(q)
        x += MM(step)
    return cands

def _pieces(board, layer):
    out = []
    for z in board.Zones():
        if z.GetIsRuleArea() or z.GetNetname() != "GND" or not z.IsOnLayer(layer):
            continue
        fp = z.GetFilledPolysList(layer)
        for i in range(fp.OutlineCount()):
            sp = pcbnew.SHAPE_POLY_SET()
            sp.AddOutline(fp.Outline(i))
            for h in range(fp.HoleCount(i)):
                sp.AddHole(fp.Hole(i, h))
            out.append(sp)
    return out


def _layer_fills(board, layer):
    """All filled copper of zones on a layer, as (net, SHAPE_POLY_SET)."""
    res = []
    for z in board.Zones():
        if z.GetIsRuleArea() or not z.IsOnLayer(layer):
            continue
        res.append((z.GetNetname(), z.GetFilledPolysList(layer)))
    return res


def _erode(sp, margin):
    e = sp.CloneDropTriangulation()
    e.Deflate(MM(margin), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.01))
    return e


def run(board, report=True):
    vias = [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]
    pads = [p for fp in board.GetFootprints() for p in fp.Pads()]
    drills = [(p.GetPosition(), max(p.GetDrillSize().x, p.GetDrillSize().y) / 2) for p in pads if p.GetDrillSize().x > 0]
    drills += [(v.GetPosition(), v.GetDrill() / 2) for v in vias]
    smd = [p for p in pads if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and p.IsOnCopperLayer()]
    # GND track ends that may rely on the pour: on that layer, and not sitting on a GND via (a fan-out stub
    # ends on its via, which ties it to L2 whatever happens to the pour piece round it)
    _gv = [v.GetPosition() for v in vias if v.GetNetname() == "GND"]
    all_ends = [(t.GetLayer(), e) for t in board.GetTracks() if t.GetClass() == "PCB_TRACK" and t.GetNetname() == "GND"
                for e in (t.GetStart(), t.GetEnd())]
    gnd_ends = [(t.GetLayer(), e) for t in board.GetTracks() if t.GetClass() == "PCB_TRACK" and t.GetNetname() == "GND"
                for e in (t.GetStart(), t.GetEnd())
                if not any(abs(e.x - g.x) < MM(0.01) and abs(e.y - g.y) < MM(0.01) for g in _gv)
                and not any(p.GetNetname() == "GND" and p.IsOnLayer(t.GetLayer()) and p.HitTest(e) for p in pads)]
    fills = {}
    for L in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu):
        # where a GND via may sit on this layer: GND fill eroded by the via radius (+0.05); on L3 also inside a
        # power band eroded by via radius + band clearance (the band clears around the via, no neck)
        fills[L] = [_erode(f, VIA_R + 0.05) for net, f in _layer_fills(board, L) if net == "GND"]
        if L == pcbnew.In2_Cu:
            fills[L] += [_erode(f, VIA_R + 0.6) for net, f in _layer_fills(board, L) if net != "GND"]
    gnd_vias = [v.GetPosition() for v in vias if v.GetNetname() == "GND"]
    gnd_tht = [p for p in pads if p.GetNetname() == "GND" and p.GetDrillSize().x > 0]
    new_vias, removed, kept = [], [], []
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        other = [L for L in fills if L != layer]
        smd_l = [p for p in smd if p.IsOnLayer(layer)]
        for sp in _pieces(board, layer):
            anchors = [q for q in gnd_vias + [n for n in new_vias] if sp.Contains(q)]
            anchors += [p.GetPosition() for p in gnd_tht if p.IsOnLayer(layer) and sp.Contains(p.GetPosition())]
            if len(anchors) >= 2:
                continue
            bb = sp.BBox()
            # candidate grid: coarse with 0.05 margin first; then fine, with the via edge allowed up to the piece
            # edge - 0.02 (the pour keeps >= 0.3 / 0.45 (USB) from foreign copper, so the via still clears it)
            for ero, step in ((VIA_R + 0.05, STEP), (VIA_R + 0.05, 0.05), (VIA_R + 0.02, 0.05)):
                cands = _cands(sp, bb, ero, step, fills, other, drills, smd)
                if len(cands) + len(anchors) >= 2 and cands:
                    break
            need = 2 - len(anchors)
            got = []
            for _ in range(need):
                ref = anchors + got
                best = None
                for q in cands:
                    if any(math.hypot(g.x - q.x, g.y - q.y) < MM(0.9) for g in got):
                        continue
                    d = min((math.hypot(a.x - q.x, a.y - q.y) for a in ref), default=1e12)
                    if best is None or d > best[0]:
                        best = (d, q)
                if best is None:
                    break
                got.append(best[1])
            if len(anchors) + len(got) >= 2:
                for q in got:
                    v = pcbnew.PCB_VIA(board)
                    v.SetPosition(q)
                    v.SetViaType(pcbnew.VIATYPE_THROUGH)
                    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                    v.SetWidth(MM(2 * VIA_R))
                    v.SetDrill(MM(DRILL))
                    v.SetNet(board.FindNet("GND"))
                    v.SetLocked(True)
                    board.Add(v)
                    new_vias.append(q)
                    drills.append((q, MM(DRILL / 2)))
                continue
            # an SMD GND pad joins the piece only if no GND track leaves it (a pad with its own fan-out track
            # to a via does not need the pour)
            joins = any(sp.Contains(p.GetPosition()) and not any(L_ == layer and p.HitTest(e) for L_, e in all_ends)
                        for p in smd_l if p.GetNetname() == "GND") or \
                any(L_ == layer and sp.Contains(e) for L_, e in gnd_ends)
            area = sp.Area() / 1e12
            if joins:
                kept.append((layer, bb.Centre(), area, len(anchors)))
                continue
            ra = pcbnew.ZONE(board)
            ra.SetIsRuleArea(True)
            ra.SetZoneName("frag_keepout")
            ls = pcbnew.LSET()
            ls.AddLayer(layer)
            ra.SetLayerSet(ls)
            ra.SetDoNotAllowTracks(False)
            ra.SetDoNotAllowVias(False)
            ra.SetDoNotAllowPads(False)
            ra.SetDoNotAllowFootprints(False)
            ra.SetDoNotAllowZoneFills(True)
            o = ra.Outline()
            o.NewOutline()
            ch = sp.Outline(0)
            for k in range(ch.PointCount()):
                o.Append(ch.CPoint(k).x, ch.CPoint(k).y)
            board.Add(ra)
            removed.append((layer, bb.Centre(), area, len(anchors)))
    if report:
        nm = {pcbnew.F_Cu: "L1", pcbnew.B_Cu: "L4"}
        print(f"frag: +{len(new_vias)} GND vias, {len(removed)} pieces removed, {len(kept)} single-anchor pieces kept "
              f"(they carry an SMD GND pad or track end): " + ", ".join(
                  f"{nm[L]} ({pcbnew.ToMM(c.x):.1f},{pcbnew.ToMM(c.y):.1f}) {a:.1f}mm2/{n}" for L, c, a, n in kept))
    return new_vias, removed, kept
