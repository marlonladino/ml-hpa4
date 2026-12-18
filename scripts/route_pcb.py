"""ML-HPA4 routing back end (KiCad's Python, pcbnew). Board frame of the JSON files: interface.yaml (X right, Y rear);
KiCad x = 100 + X, y = 200 - Y.

  apply  <route.json> <in.kicad_pcb> <out.kicad_pcb>   replace tracks/vias/copper zones by the scripted ones
                                                        (scripted copper is locked), add the zones, fill them
  dsn    <board> <out.dsn>                              Specctra export for Freerouting
  ses    <board> <in.ses> <out.kicad_pcb>               import the Freerouting session, refill the zones
  fill   <board>                                        refill zones and save in place
  finish <board>                                        silkscreen clean-up + labels, refill, save in place
  frag   <board>                                        L1/L4 GND pour pieces: 2nd via or removal (G4-10), refill

The SES import goes into a scratch copy of the board; only copper that is not already on the board (the scripted,
locked routing) is copied over, so the critical routing is never touched by the round trip.
"""
import json
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(__file__))
import route_zones as RZ  # noqa: E402
import route_frag  # noqa: E402

MM = pcbnew.FromMM
LAYER = {"F": pcbnew.F_Cu, "In1": pcbnew.In1_Cu, "In2": pcbnew.In2_Cu, "B": pcbnew.B_Cu}


def kpt(p):
    return pcbnew.VECTOR2I(MM(100.0 + p[0]), MM(200.0 - p[1]))


def net(board, name):
    n = board.FindNet(name)
    if n is None:
        raise KeyError(name)
    return n


def clear_copper(board):
    # zones first, by index (SWIG loses the item types after a long run of Remove() calls)
    zs = [board.GetArea(i) for i in range(board.GetAreaCount())]
    for z in zs:
        if not z.GetIsRuleArea():
            board.Remove(z)
    for t in list(board.GetTracks()):
        board.Remove(t)


def add_tracks(board, d, lock=True):
    for t in d["tracks"]:
        tr = pcbnew.PCB_TRACK(board)
        tr.SetStart(kpt(t["a"]))
        tr.SetEnd(kpt(t["b"]))
        tr.SetWidth(MM(t["w"]))
        tr.SetLayer(LAYER[t["layer"]])
        tr.SetNet(net(board, t["net"]))
        tr.SetLocked(lock)
        board.Add(tr)
    for v in d["vias"]:
        via = pcbnew.PCB_VIA(board)
        via.SetPosition(kpt(v["pos"]))
        via.SetViaType(pcbnew.VIATYPE_THROUGH)
        via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        via.SetWidth(MM(v.get("d", 0.6)))
        via.SetDrill(MM(v.get("drill", 0.3)))
        via.SetNet(net(board, v["net"]))
        via.SetLocked(lock)
        board.Add(via)


EP_PADS = {"U16": "25", "U5": "9", "U15": "7", "U20": "7", "U501": "11", "U601": "11", "U701": "11", "U801": "11"}
PASTE_KEEP = 0.075       # paste aperture edge to a via drill edge (mm): no paste printed into a hole
PASTE_INSET = 0.05       # aperture inside the EP copper edge
PASTE_WEB = 0.15         # web between two apertures
PASTE_MIN = 0.2          # smallest aperture side (JLC stencil: 0.1 mm foil, area ratio)
PASTE_STEP = 0.025       # raster for the aperture search


def _max_rect(free):
    """Largest all-True axis-aligned rectangle in a list-of-lists bool grid -> (area, r0, c0, r1, c1) inclusive."""
    rows, cols = len(free), len(free[0])
    h = [0] * cols
    best = (0, 0, 0, -1, -1)
    for r in range(rows):
        for c in range(cols):
            h[c] = h[c] + 1 if free[r][c] else 0
        st = []
        for c in range(cols + 1):
            cur = h[c] if c < cols else 0
            start = c
            while st and st[-1][1] >= cur:
                s0, hh = st.pop()
                a = hh * (c - s0)
                if a > best[0]:
                    best = (a, r - hh + 1, s0, r, c - 1)
                start = s0
            st.append((start, cur))
    return best


def ep_finish(board):
    """Gate 4 (G4-01), exposed-pad thermal vias without paid via-in-pad filling:
    - every via inside an EP is tented from the bottom (B.Mask covers it; front open, it is in the pad), so the
      solder that runs into the barrel stops at the bottom mask and does not reach the bottom side;
    - the EP's own paste opening goes; paste is printed through windowpane apertures (paste-only pads, no copper)
      that keep PASTE_KEEP from every via drill: largest free rectangles first, PASTE_WEB apart, until ~60 % of
      the EP is covered or nothing >= PASTE_MIN fits. Returns {ref: (vias, apertures, paste coverage)}."""
    rep = {}
    vias = [v for v in board.GetTracks() if v.GetClass() == "PCB_VIA"]
    todo = []
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if ref not in EP_PADS:
            continue
        ep = [p for p in fp.Pads() if p.GetNumber() == EP_PADS[ref]][0]
        old = [p for p in fp.Pads() if not p.GetNumber() and not p.IsOnCopperLayer()]
        bb = ep.GetBoundingBox()
        x0, y0 = pcbnew.ToMM(bb.GetX()), pcbnew.ToMM(bb.GetY())
        W, H = pcbnew.ToMM(bb.GetWidth()), pcbnew.ToMM(bb.GetHeight())
        inside = [v for v in vias if ep.HitTest(v.GetPosition())]
        holes = [(pcbnew.ToMM(v.GetPosition().x), pcbnew.ToMM(v.GetPosition().y), pcbnew.ToMM(v.GetDrill()) / 2)
                 for v in inside]
        els = ep.GetLayerSet()
        if els.Contains(pcbnew.F_Paste):
            els.RemoveLayer(pcbnew.F_Paste)
            ep.SetLayerSet(els)
        for v in inside:
            v.SetBackTentingMode(pcbnew.TENTING_MODE_TENTED)
            v.SetFrontTentingMode(pcbnew.TENTING_MODE_NOT_TENTED)
        S = PASTE_STEP
        nc, nr = int(W / S), int(H / S)
        shape = ep.GetEffectiveShape(pcbnew.F_Cu)

        def cell_ok(cx, cy):
            # the cell square (centre cx, cy) must be inside the EP by PASTE_INSET and clear of the holes
            for (hx, hy, hr) in holes:
                dx = max(abs(hx - cx) - S / 2, 0.0)
                dy = max(abs(hy - cy) - S / 2, 0.0)
                if (dx * dx + dy * dy) ** 0.5 < hr + PASTE_KEEP:
                    return False
            for ox in (-1, 1):
                for oy in (-1, 1):
                    q = pcbnew.VECTOR2I(MM(cx + ox * (S / 2 + PASTE_INSET)), MM(cy + oy * (S / 2 + PASTE_INSET)))
                    if not shape.Collide(q, 0):
                        return False
            return True
        free = [[cell_ok(x0 + (c + 0.5) * S, y0 + (r + 0.5) * S) for c in range(nc)] for r in range(nr)]
        ap, area = [], 0.0
        while area < 0.6 * W * H:
            a, r0, c0, r1, c1 = _max_rect(free)
            if a == 0:
                break
            w, h = (c1 - c0 + 1) * S, (r1 - r0 + 1) * S
            if min(w, h) < PASTE_MIN - 1e-6:
                # mark it used so smaller-but-valid ones elsewhere are still found
                for r in range(r0, r1 + 1):
                    for c in range(c0, c1 + 1):
                        free[r][c] = False
                if not any(any(row) for row in free):
                    break
                continue
            ap.append((x0 + c0 * S + w / 2, y0 + r0 * S + h / 2, w, h))
            area += w * h
            m = int(round(PASTE_WEB / S))
            for r in range(max(0, r0 - m), min(nr, r1 + m + 1)):
                for c in range(max(0, c0 - m), min(nc, c1 + m + 1)):
                    free[r][c] = False
        todo.append((fp, ref, old, ap, area / (W * H), len(inside)))
    for fp, ref, old, ap, cov, nv in todo:
        for p in old:
            fp.Remove(p)
        for (cx, cy, aw, ah) in ap:
            pad = pcbnew.PAD(fp)
            pad.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
            ls = pcbnew.LSET()
            ls.AddLayer(pcbnew.F_Paste)
            pad.SetLayerSet(ls)
            pad.SetShape(pcbnew.F_Cu, pcbnew.PAD_SHAPE_RECT)
            pad.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(MM(aw), MM(ah)))
            pad.SetPosition(pcbnew.VECTOR2I(MM(cx), MM(cy)))
            pad.SetNumber("")
            fp.Add(pad)
        rep[ref] = (nv, len(ap), round(cov, 2))
    print("ep: " + ", ".join(f"{r} {v} vias tented (bottom), {n} paste windows {c:.0%}" for r, (v, n, c) in sorted(rep.items())))
    return rep


def make_zone(board, netname, layer, poly, prio, name, thermal=True, clearance=None, min_w=0.25):
    z = pcbnew.ZONE(board)
    z.SetLayer(LAYER[layer])
    z.SetNet(net(board, netname))
    z.SetZoneName(name)
    z.SetAssignedPriority(prio)
    ol = z.Outline()
    ol.NewOutline()
    for p in poly:
        ol.Append(MM(100.0 + p[0]), MM(200.0 - p[1]))
    z.SetLocalClearance(MM(clearance if clearance is not None else RZ.ZONE_CLR))
    z.SetMinThickness(MM(min_w))
    z.SetThermalReliefGap(MM(RZ.THERMAL_GAP))
    z.SetThermalReliefSpokeWidth(MM(RZ.THERMAL_SPOKE))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL if thermal else pcbnew.ZONE_CONNECTION_FULL)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)   # no floating copper on any layer
    board.Add(z)
    return z


# THT GND pads that stay solidly connected (no thermal relief): the USB-C shell pins of J1/J2 are soldered by
# the assembler (not by hand), and the shell wants a low-impedance tie to the planes; at J1 the L4 VBUS feed
# also leaves room for only one spoke (DRC starved_thermal)
SOLID_THT = ("J1", "J2")


def add_zones(board):
    for spec in RZ.zones():
        make_zone(board, spec["net"], spec["layer"], spec["poly"], spec["prio"], spec["name"],
                  thermal=spec.get("thermal", True), clearance=spec.get("clearance"), min_w=spec.get("min_w", 0.25))
    # SMD passives (R*, C*): GND pads get thermal-relief spokes instead of a solid flood, so both ends of an
    # 0603/0805 heat evenly in reflow (tombstoning). IC GND pins and exposed pads stay solid. User decision
    # 2026-12-15 (Phase 5 pre-check).
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if ref[:1] in ("R", "C") and ref[1:2].isdigit():
            for p in fp.Pads():
                if p.GetNetname() == "GND" and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD:
                    p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    for fp in board.GetFootprints():
        if fp.GetReference() in SOLID_THT:
            for p in fp.Pads():
                if p.GetNetname() == "GND" and p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
                    p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)


def fill(board):
    f = pcbnew.ZONE_FILLER(board)
    f.Fill(board.Zones())


def _tkey(t):
    if t.GetClass() == "PCB_VIA":
        p = t.GetPosition()
        return ("V", t.GetNetname(), round(p.x / 1000), round(p.y / 1000))
    a, b = t.GetStart(), t.GetEnd()
    e = sorted([(round(a.x / 1000), round(a.y / 1000)), (round(b.x / 1000), round(b.y / 1000))])
    return ("T", t.GetNetname(), t.GetLayer(), tuple(e))


def ses_merge(path, ses, out):
    a = pcbnew.LoadBoard(path)
    b = pcbnew.LoadBoard(path)
    ok = pcbnew.ImportSpecctraSES(b, ses)
    have = {_tkey(t) for t in a.GetTracks()}
    n_t = n_v = 0
    for t in b.GetTracks():
        if _tkey(t) in have:
            continue
        if t.GetClass() == "PCB_VIA":
            v = pcbnew.PCB_VIA(a)
            v.SetPosition(t.GetPosition())
            v.SetViaType(pcbnew.VIATYPE_THROUGH)
            v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            v.SetWidth(t.GetWidth(pcbnew.F_Cu) if hasattr(t, "GetWidth") else MM(0.6))
            v.SetDrill(t.GetDrill())
            v.SetNet(a.FindNet(t.GetNetname()))
            a.Add(v)
            n_v += 1
        else:
            tr = pcbnew.PCB_TRACK(a)
            tr.SetStart(t.GetStart())
            tr.SetEnd(t.GetEnd())
            tr.SetWidth(t.GetWidth())
            tr.SetLayer(t.GetLayer())
            tr.SetNet(a.FindNet(t.GetNetname()))
            a.Add(tr)
            n_t += 1
    fill(a)
    a.Save(out)
    print(f"ses import {ok}: +{n_t} tracks, +{n_v} vias (autorouted, unlocked)")


def main():
    cmd = sys.argv[1]
    if cmd == "apply":
        d = json.load(open(sys.argv[2]))
        b = pcbnew.LoadBoard(sys.argv[3])
        clear_copper(b)
        add_tracks(b, d, lock=True)
        ep_finish(b)
        add_zones(b)
        fill(b)
        b.Save(sys.argv[4])
        print("apply:", len(d["tracks"]), "tracks,", len(d["vias"]), "vias ->", sys.argv[4])
    elif cmd == "dsn":
        b = pcbnew.LoadBoard(sys.argv[2])
        ok = pcbnew.ExportSpecctraDSN(b, sys.argv[3])
        print("dsn export", ok)
    elif cmd == "ses":
        ses_merge(sys.argv[2], sys.argv[3], sys.argv[4])
    elif cmd == "finish":
        b = pcbnew.LoadBoard(sys.argv[2])
        import route_silk as RS
        RS.finish(b)
        fill(b)
        b.Save(sys.argv[2])
    elif cmd == "frag":
        # separate process: after the silk pass's Remove() calls SWIG has lost the item types for good
        b = pcbnew.LoadBoard(sys.argv[2])
        for _ in range(2):                       # second pass: pieces the new vias' clearances split off
            nv, rm, _k = route_frag.run(b)
            if not nv and not rm:
                break
            fill(b)
        b.Save(sys.argv[2])
    elif cmd == "fill":
        b = pcbnew.LoadBoard(sys.argv[2])
        fill(b)
        b.Save(sys.argv[2])


if __name__ == "__main__":
    main()
