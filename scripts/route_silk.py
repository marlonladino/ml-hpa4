"""Silkscreen finishing for the routed ML-HPA4 board (KiCad Python; called by `route_pcb.py finish`).

- Library silk that cannot be printed cleanly is removed:
  * lines of the edge-mounted parts (jacks, toggles, pots, USB-C) that run past the board edge (they describe the
    part body beyond the edge);
  * footprint silk lying on another part's exposed pad (e.g. the PCM5102A pin-1 wedge over its CAPP cap, the pot
    outline over the jack T pad on the bottom). A removed pin-1 marker is replaced by a 0.5 mm dot next to pin 1
    at a free spot.
- Reference designators are re-placed by a search: candidate spots on a ring round the footprint's pads
  (above/below at 0 degrees, left/right at 90 degrees, several distances and offsets along the side), text 1.0 mm / 0.15 mm stroke (JLC minimum; Gate 4 G4-07, else hidden). A spot is taken only if the text
  box keeps clear of every exposed pad on that side (0.15 mm), of all other silk including the part's own
  outline (0.1 mm), of every part body (Fab outline: silk under a mounted body is invisible) and of the board edge (0.3 mm). A reference with no free spot is hidden on silk (the part
  keeps its designator in the BOM/CPL and on the F.Fab drawing); the hidden ones are listed in
  out/pcb/route/silk_hidden.txt and docs/reviews/routing_notes.md.
- Board labels (board frame X right, Y rear; KiCad x = 100 + X, y = 200 - Y), placed first by the same search:
  OUT 1-4 behind the jacks; the toggle function "1 / mute / n" (source 1 / mute / own source; short form
  "1 / M / n" only where the long one does not fit) at each toggle
  (which lever side is which is checked on the sample, parts/datasheets/NOTES.md, so no arrows); "USB" and
  "5V DC" at the rear connectors; on the bottom side the branding block (user, 2026-12-18): open hardware logo, "Marlon Ladino",
  "ML-HPA4 rev B" + silkscreen date. branding() is also what scripts/apply_branding.py runs on the existing routed board.
"""
import math
import os

import pcbnew

MM = pcbnew.FromMM
W, D = 150.0, 94.0
EDGE_CLR = 0.3
PAD_CLR = 0.15
SILK_CLR = 0.1
DATE = "2026-12-18"            # silkscreen issue date (copper of rev B is unchanged since 2026-12-14)
OSHW_FP = "OSHW-Logo_19x20mm_SilkScreen"
KICAD_FP = os.path.expanduser("~/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints")
DEVICE, OWNER = "ML-HPA4", "Marlon Ladino"
LOGO_XY, OWNER_XY, DEVICE_XY = (75.0, 73.0), (75.0, 57.5), (75.0, 50.0)   # board frame, bottom side, centres
JACK_X = [12.0, 49.5, 87.0, 124.5]
TOGGLE_X = {2: 35.0, 3: 72.5, 4: 110.0}
SILK = (pcbnew.F_SilkS, pcbnew.B_SilkS)
CU = {pcbnew.F_SilkS: pcbnew.F_Cu, pcbnew.B_SilkS: pcbnew.B_Cu}
HIDDEN = []
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def kx(x):
    return MM(100.0 + x)


def ky(y):
    return MM(200.0 - y)


def bbox_mm(item):
    bb = item.GetBoundingBox()
    o, e = bb.GetOrigin(), bb.GetEnd()
    xs = sorted([pcbnew.ToMM(o.x), pcbnew.ToMM(e.x)])
    ys = sorted([pcbnew.ToMM(o.y), pcbnew.ToMM(e.y)])
    return [xs[0], ys[0], xs[1], ys[1]]          # KiCad mm (y down)


class Obstacles:
    """Boxes (KiCad mm) with a clearance, per silk layer, in a 2 mm spatial hash."""
    C = 2.0

    def __init__(self):
        self.h = {pcbnew.F_SilkS: {}, pcbnew.B_SilkS: {}}

    def _keys(self, b, c=0.0):
        for i in range(int(math.floor((b[0] - c) / self.C)), int(math.floor((b[2] + c) / self.C)) + 1):
            for j in range(int(math.floor((b[1] - c) / self.C)), int(math.floor((b[3] + c) / self.C)) + 1):
                yield (i, j)

    def add(self, layer, box, clr):
        e = (tuple(box), clr)
        for k in self._keys(box, clr):
            self.h[layer].setdefault(k, []).append(e)

    def free(self, layer, box):
        x0, y0, x1, y1 = box
        if x0 < 100 + EDGE_CLR or x1 > 100 + W - EDGE_CLR or y0 < 200 - D + EDGE_CLR or y1 > 200 - EDGE_CLR:
            return False
        for k in self._keys(box, 0.2):
            for (b, c) in self.h[layer].get(k, ()):
                if x0 < b[2] + c and x1 > b[0] - c and y0 < b[3] + c and y1 > b[1] - c:
                    return False
        return True


def pad_boxes(board):
    out = {pcbnew.F_SilkS: [], pcbnew.B_SilkS: []}
    for pad in board.GetPads():
        box = bbox_mm(pad)
        ref = pad.GetParentFootprint().GetReference()
        for s, cu in CU.items():
            if pad.IsOnLayer(cu) or pad.GetDrillSizeX() > 0:
                out[s].append((box, ref, pad))
    return out


def overlaps(a, b, c=0.0):
    return a[0] < b[2] + c and a[2] > b[0] - c and a[1] < b[3] + c and a[3] > b[1] - c


def clean_library_silk(board, pads):
    """Remove footprint silk that leaves the board or lies on another part's exposed pad. Returns
    (removed count, list of (footprint, pin-1 pad) whose pin-1 marker was removed)."""
    kill = []
    pin1 = []
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        for g in fp.GraphicalItems():
            if g.GetLayer() not in SILK or g.GetClass() != "PCB_SHAPE":
                continue
            x0, y0, x1, y1 = bbox_mm(g)
            if x0 < 100 + EDGE_CLR or x1 > 100 + W - EDGE_CLR or y0 < 200 - D + EDGE_CLR or y1 > 200 - EDGE_CLR:
                kill.append((fp, g))
                continue
            gb = bbox_mm(g)
            for (pb, pref, pad) in pads[g.GetLayer()]:
                if pref == ref or not overlaps(gb, pb):
                    continue
                # exact test: the shape against the pad polygon
                sp = pcbnew.SHAPE_POLY_SET()
                g.TransformShapeToPolygon(sp, g.GetLayer(), 0, MM(0.005), pcbnew.ERROR_INSIDE)
                pp = pcbnew.SHAPE_POLY_SET()
                pad.TransformShapeToPolygon(pp, CU[g.GetLayer()], 0, MM(0.005), pcbnew.ERROR_INSIDE)
                sp.BooleanIntersection(pp)
                if sp.OutlineCount():
                    kill.append((fp, g))
                    if g.GetShape() == pcbnew.SHAPE_T_POLY:
                        p1 = [p for p in fp.Pads() if p.GetNumber() == "1"]
                        if p1:
                            pin1.append((fp, p1[0]))
                    break
    return kill, pin1           # removed by the caller at the very end (SWIG loses item types after Remove())


def silk_minimums(board):
    """Gate 4 (G4-07), JLC minimums: silk line width >= 0.15 mm (library outlines of 0.12 are thickened), silk
    text >= 1.0 mm high / 0.15 mm stroke (footprint texts other than the reference that are smaller are hidden;
    the references are placed at 1.0 / 0.15 by place_refs or hidden)."""
    n_line = n_txt = 0
    for fp in board.GetFootprints():
        for g in fp.GraphicalItems():
            if g.GetLayer() not in SILK:
                continue
            if g.GetClass() == "PCB_SHAPE" and pcbnew.ToMM(g.GetWidth()) < 0.15 - 1e-6 and not g.IsAnyFill():
                g.SetWidth(MM(0.15))
                n_line += 1
            elif g.GetClass() in ("PCB_TEXT", "PCB_FIELD") and g.IsVisible() and (
                    pcbnew.ToMM(g.GetTextHeight()) < 1.0 - 1e-6 or pcbnew.ToMM(g.GetTextThickness()) < 0.15 - 1e-6):
                g.SetVisible(False)
                n_txt += 1
        for f in fp.GetFields():
            if f.GetLayer() in SILK and f.IsVisible() and not f.IsReference() and (
                    pcbnew.ToMM(f.GetTextHeight()) < 1.0 - 1e-6 or pcbnew.ToMM(f.GetTextThickness()) < 0.15 - 1e-6):
                f.SetVisible(False)
                n_txt += 1
    return n_line, n_txt


def collect(board, pads, kill=()):
    ob = Obstacles()
    dead_boxes = {tuple(bbox_mm(g)) + (g.GetLayer(),) for _, g in kill}
    for s in SILK:
        for (box, _, _) in pads[s]:
            ob.add(s, box, PAD_CLR)
    for fp in board.GetFootprints():
        for g in fp.GraphicalItems():
            if g.GetLayer() in SILK and tuple(bbox_mm(g)) + (g.GetLayer(),) not in dead_boxes:
                ob.add(g.GetLayer(), bbox_mm(g), SILK_CLR)
        # part bodies (Fab outline): silk under a mounted body cannot be seen (jacks, toggles, ICs)
        fab = pcbnew.B_Fab if fp.IsFlipped() else pcbnew.F_Fab
        crt = pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd
        body = (fab, crt) if fp.GetReference()[:2] in ("SW", "J5", "J6", "J7", "J8", "RV") else (fab,)  # panel parts:
        # their Fab outline does not cover the whole body (toggle housing), the courtyard does
        fb = [bbox_mm(g) for g in fp.GraphicalItems() if g.GetLayer() in body and g.GetClass() == "PCB_SHAPE"]
        if fb:
            box = [min(q[0] for q in fb), min(q[1] for q in fb), max(q[2] for q in fb), max(q[3] for q in fb)]
            ob.add(pcbnew.B_SilkS if fp.IsFlipped() else pcbnew.F_SilkS, box, 0.0)
    return ob


def pin1_dots(board, ob, pin1):
    """0.5 mm silk dot next to pin 1 (outside the pad, on the side away from the body centre where possible)."""
    n = 0
    for fp, pad in pin1:
        layer = pcbnew.B_SilkS if fp.IsFlipped() else pcbnew.F_SilkS
        px, py = pcbnew.ToMM(pad.GetPosition().x), pcbnew.ToMM(pad.GetPosition().y)
        cx, cy = pcbnew.ToMM(fp.GetPosition().x), pcbnew.ToMM(fp.GetPosition().y)
        b = bbox_mm(pad)
        cands = []
        for d in (0.45, 0.7, 1.0):
            cands += [(b[0] - d, py), (b[2] + d, py), (px, b[1] - d), (px, b[3] + d),
                      (b[0] - d, b[1] - d), (b[2] + d, b[1] - d), (b[0] - d, b[3] + d), (b[2] + d, b[3] + d)]
        # prefer spots farther from the body centre (outside the outline)
        order = {q: i for i, q in enumerate(cands)}
        cands.sort(key=lambda q: -math.hypot(q[0] - cx, q[1] - cy) + 3 * order[q] / len(order))
        for (x, y) in cands:
            box = [x - 0.3, y - 0.3, x + 0.3, y + 0.3]
            if ob.free(layer, box):
                s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_CIRCLE)
                s.SetLayer(layer)
                s.SetCenter(pcbnew.VECTOR2I(MM(x), MM(y)))
                s.SetEnd(pcbnew.VECTOR2I(MM(x + 0.1), MM(y)))
                s.SetWidth(MM(0.2))
                s.SetFilled(True)
                board.Add(s)
                ob.add(layer, box, SILK_CLR)
                n += 1
                break
        else:
            print(f"silk: no spot for the pin-1 dot of {fp.GetReference()}")
    return n


def try_place(ob, field, layer, cands, sizes):
    for size in sizes:
        field.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size)))
        field.SetTextThickness(MM(0.15))
        for (x, y, ang) in cands:
            field.SetTextAngle(pcbnew.EDA_ANGLE(ang, pcbnew.DEGREES_T))
            field.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
            box = bbox_mm(field)
            if ob.free(layer, box):
                ob.add(layer, box, SILK_CLR)
                return True
    return False


def ring(x0, y0, x1, y1, big):
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    out = []
    for d in (0.7, 1.0, 1.4, 1.9, 2.5):
        for k in (0, -1, 1, -2, 2, -3, 3):
            out += [(cx + 0.7 * k, y0 - d, 0), (cx + 0.7 * k, y1 + d, 0)]
            out += [(x0 - d, cy + 0.7 * k, 90), (x1 + d, cy + 0.7 * k, 90)]
        for k in (0, -1, 1):
            out += [(x0 - d - 1.2, cy + 0.6 * k, 0), (x1 + d + 1.2, cy + 0.6 * k, 0)]
    return out


def place_refs(board, ob):
    placed = 0
    fps = sorted(board.GetFootprints(), key=lambda f: -(bbox_mm(f)[2] - bbox_mm(f)[0]) * (bbox_mm(f)[3] - bbox_mm(f)[1]))
    for fp in fps:
        ref = fp.Reference()
        if not ref.IsVisible() or ref.GetLayer() not in SILK:
            continue
        pb = [bbox_mm(p) for p in fp.Pads()] or [bbox_mm(fp)]
        x0 = min(b[0] for b in pb)
        y0 = min(b[1] for b in pb)
        x1 = max(b[2] for b in pb)
        y1 = max(b[3] for b in pb)
        big = (x1 - x0) > 3.0 and (y1 - y0) > 3.0
        if try_place(ob, ref, ref.GetLayer(), ring(x0, y0, x1, y1, big), (1.0,)):
            placed += 1
        else:
            ref.SetVisible(False)
            HIDDEN.append(fp.GetReference())
    return placed, len(HIDDEN)


def label(board, ob, s, cands, size=1.0, layer=pcbnew.F_SilkS, thick=0.15, bold=False):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s)
    t.SetLayer(layer)
    t.SetBold(bold)
    if layer == pcbnew.B_SilkS:
        t.SetMirrored(True)
    for sz in (size, max(1.0, size * 0.8)):
        t.SetTextSize(pcbnew.VECTOR2I(MM(sz), MM(sz)))
        t.SetTextThickness(MM(max(thick, 0.15)))
        for c in cands:
            X, Y = c[0], c[1]
            t.SetTextAngle(pcbnew.EDA_ANGLE(c[2] if len(c) > 2 else 0, pcbnew.DEGREES_T))
            t.SetPosition(pcbnew.VECTOR2I(kx(X), ky(Y)))
            box = bbox_mm(t)
            if ob.free(layer, box):
                ob.add(layer, box, SILK_CLR)
                board.Add(t)            # added only once placed (no Remove() needed on failure)
                return True
    print(f"silk: no free spot for label {s!r}")
    return False


def near(X, Y, R, step=0.4, ang=0):
    """Board-frame candidates on a grid round (X, Y), nearest first (x distance weighted 0.5: labels may slide
    sideways more readily than away from their part)."""
    k = int(R / step)
    c = [(X + i * step, Y + j * step, ang) for i in range(-k, k + 1) for j in range(-k, k + 1)
         if (i * step) ** 2 + (j * step) ** 2 <= R * R]
    c.sort(key=lambda q: math.hypot(0.5 * (q[0] - X), q[1] - Y))
    return c


def oshw_logo(board, ob, X, Y):
    """Open source hardware logo from KiCad's own library (Symbol:OSHW_FP), as bottom-silk polygons, mirrored in X so that
    it reads normally when the bottom is viewed."""
    fp = pcbnew.FootprintLoad(os.path.join(KICAD_FP, "Symbol.pretty"), OSHW_FP)
    chains = []
    for g in fp.GraphicalItems():
        if g.GetClass() != "PCB_SHAPE" or g.GetLayer() != pcbnew.F_SilkS:
            continue
        ps = g.GetPolyShape()
        for i in range(ps.OutlineCount()):
            o = ps.Outline(i)
            chains.append([(o.CPoint(k).x, o.CPoint(k).y) for k in range(o.PointCount())])
    xs, ys = [q[0] for c in chains for q in c], [q[1] for c in chains for q in c]
    cx, cy = (min(xs) + max(xs)) // 2, (min(ys) + max(ys)) // 2
    w, h = pcbnew.ToMM(max(xs) - min(xs)), pcbnew.ToMM(max(ys) - min(ys))
    box = [100 + X - w / 2, 200 - Y - h / 2, 100 + X + w / 2, 200 - Y + h / 2]
    if not ob.free(pcbnew.B_SilkS, box):
        print("silk: open hardware logo area is not free")
        return False
    for c in chains:
        lc = pcbnew.SHAPE_LINE_CHAIN()
        for x, y in c:
            lc.Append(kx(X) - (x - cx), ky(Y) + (y - cy))
        lc.SetClosed(True)
        one = pcbnew.SHAPE_POLY_SET()
        one.AddOutline(lc)
        g = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_POLY)
        g.SetPolyShape(one)
        g.SetFilled(True)
        g.SetWidth(0)
        g.SetLayer(pcbnew.B_SilkS)
        board.Add(g)
    ob.add(pcbnew.B_SilkS, box, SILK_CLR)
    return True


def branding(board, ob):
    """Bottom-side block: open hardware logo, owner name, device name + revision + date. Returns the number placed (3)."""
    b = pcbnew.B_SilkS
    return (oshw_logo(board, ob, *LOGO_XY)
            + label(board, ob, OWNER, near(*OWNER_XY, 3.0, step=1.0), size=2.5, layer=b, thick=0.35)
            + label(board, ob, f"{DEVICE} rev B  {DATE}", near(*DEVICE_XY, 30.0, step=1.0), size=2.0, layer=b, thick=0.3))


def finish(board):
    # the placement-draft title from gen_pcb.py and labels/dots of an earlier finish run (removed at the end)
    old = [d for d in board.GetDrawings() if d.GetClass() in ("PCB_TEXT", "PCB_SHAPE") and d.GetLayer() in SILK]
    thick, hid_txt = silk_minimums(board)
    pads = pad_boxes(board)
    kill, pin1 = clean_library_silk(board, pads)
    ob = collect(board, pads, kill)
    dots = pin1_dots(board, ob, pin1)
    lab_ok = 0
    # each label: the free spot nearest to its anchor (spiral search, 0.4 mm steps, radius R)
    for n, xj in enumerate(JACK_X, start=1):          # behind the jack body, centred on the jack
        lab_ok += label(board, ob, f"OUT {n}", near(xj, 23.0, 10.0) + near(xj, 23.0, 10.0, ang=90), size=1.5,
                        thick=0.25, bold=True) or label(board, ob, f"OUT{n}", near(xj, 23.0, 10.0), size=1.0)
    for n, xt in TOGGLE_X.items():                     # at the toggle (front edge area), else behind it
        c = near(xt, 9.0, 9.0) + near(xt, 9.0, 9.0, ang=90)
        lab_ok += label(board, ob, f"1 / mute / {n}", c, size=1.0) or label(board, ob, f"1 / M / {n}", c, size=1.0)
    lab_ok += label(board, ob, "USB", near(75.0, 89.0, 8.0), size=1.0)
    lab_ok += label(board, ob, "5V DC", near(135.0, 89.0, 8.0), size=1.0)
    lab_ok += branding(board, ob)
    # No "JLCJLCJLCJLC" order-number marker: JLC dropped order numbers (May 2026) and asks not to print it
    # (https://jlcpcb.com/help/article/How-to-mark-on-PCB). Removed 2026-12-15, user decision.
    placed, hidden = place_refs(board, ob)
    for d in old:                  # all Remove() calls last: SWIG loses item types after a removal
        board.Remove(d)
    for fp, g in kill:
        fp.Remove(g)
    removed = len(kill)
    open(os.path.join(ROOT, "out", "pcb", "route", "silk_hidden.txt"), "w").write(" ".join(sorted(HIDDEN)) + "\n")
    print(f"silk: lines thickened to 0.15: {thick}, small footprint texts hidden: {hid_txt}")
    print(f"silk: library silk removed {removed} (pin-1 dots re-added {dots}/{len(pin1)}), labels {lab_ok}/12, "
          f"references placed {placed}, hidden {hidden}")
