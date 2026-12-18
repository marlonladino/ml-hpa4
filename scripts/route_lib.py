"""ML-HPA4 scripted router library (venv Python: numpy, scipy). Used by scripts/route_plan.py.

The board geometry comes from scripts/pcb_geom.py (KiCad's Python). Copper on the two routing layers F (L1) and
B (L4) is rasterised on a 0.05 mm grid as a net-label map plus a "this cell is track/via copper" flag. For each
route the cells closer than (clearance + width/2 + margin) to foreign copper are blocked (exact Euclidean distance
transform), with the clearance taken per foreign item from the ADR-009 net-class table and the custom rules in
hw/hpa4.kicad_dru (USB_90 tracks 0.45, AUDIO tracks 0.3, PWR_IN tracks 0.25). The result therefore respects the
rules by construction; KiCad DRC checks it afterwards.

Frame: interface.yaml board frame (X right, Y to the rear, mm). Grid cell (ix, iy) centre = (ix*res, iy*res).
"""
import ctypes
import json
import math
import os
import subprocess

import numpy as np
from scipy import ndimage

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "out", "pcb", "route")
LAYERS = ["F", "B"]
BOARD_W, BOARD_D, CORNER_R = 150.0, 94.0, 2.0
EDGE_CLR = 0.35         # JLC copper-to-edge 0.3 (+ margin); also used for holes and keep-outs
VIA_D, VIA_DRILL = 0.6, 0.3
# Gate 4 (G4-01): no via in or touching an ordinary SMD pad. A via centre keeps VIA_D/2 + 0.1 (solder-mask web)
# from every SMD pad's copper; only the exposed pads below take thermal via arrays (tented + plugged from the
# bottom, paste split into windowpanes around the drills, route_pcb.py).
VIA_PAD_WEB = 0.1
EP_PADS = {"U16.25", "U5.9", "U15.7", "U20.7"} | {f"U{k}01.11" for k in range(5, 9)}

# ADR-009 class clearances and widths (hw/hpa4.kicad_pro) and the custom track rules (hw/hpa4.kicad_dru)
CLS_CLR = {"Default": 0.2, "USB_90": 0.15, "PWR_IN": 0.2, "PWR_RAIL": 0.2, "AUDIO_OUT": 0.2, "AUDIO": 0.2}
CLS_W = {"Default": 0.2, "USB_90": 0.145, "PWR_IN": 1.0, "PWR_RAIL": 0.5, "AUDIO_OUT": 0.5, "AUDIO": 0.25}


def special(a, b):
    """Extra clearance of a track of class a against an item of class b (kicad_dru rules)."""
    if a == "USB_90" and b != "USB_90":
        return 0.45
    if a in ("AUDIO", "AUDIO_OUT") and b != a:
        return 0.3
    if a == "PWR_IN" and b != "PWR_IN":
        return 0.25
    return 0.0


def _lib():
    src = os.path.join(ROOT, "scripts", "route_astar.c")
    so = os.path.join(OUT, "libastar.dylib")
    os.makedirs(OUT, exist_ok=True)
    if not os.path.exists(so) or os.path.getmtime(so) < os.path.getmtime(src):
        subprocess.check_call(["cc", "-O2", "-shared", "-fPIC", "-o", so, src])
    lib = ctypes.CDLL(so)
    f = lib.astar
    P = np.ctypeslib.ndpointer
    f.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, P(np.float32, flags="C"), P(np.uint8, flags="C"),
                  P(np.uint8, flags="C"), P(np.uint8, flags="C"), ctypes.c_float, ctypes.c_float,
                  P(np.float32, flags="C"), P(np.int32, flags="C"), ctypes.c_int]
    f.restype = ctypes.c_int
    return f


ASTAR = None


def pip(px, py, poly):
    """Vectorised even-odd point-in-polygon."""
    inside = np.zeros(np.shape(px), bool)
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if y1 == y2:
            continue
        c = ((y1 > py) != (y2 > py)) & (px < (x2 - x1) * (py - y1) / (y2 - y1) + x1)
        inside ^= c
    return inside


def seg_dist(px, py, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    if L2 == 0:
        return np.hypot(px - ax, py - ay)
    t = np.clip(((px - ax) * dx + (py - ay) * dy) / L2, 0, 1)
    return np.hypot(px - (ax + t * dx), py - (ay + t * dy))


class NoRoute(RuntimeError):
    pass


class Board:
    def __init__(self, geom_path, res=0.05):
        global ASTAR
        if ASTAR is None:
            ASTAR = _lib()
        g = json.load(open(geom_path))
        self.g = g
        self.res = res
        self.nx = int(round(BOARD_W / res)) + 1
        self.ny = int(round(BOARD_D / res)) + 1
        self.nets = sorted(g["nets"]) + ["__PAIR__"]
        self.nid = {n: i for i, n in enumerate(self.nets)}
        self.netclass = dict(g["netclass"])
        self.netclass["__PAIR__"] = "USB_90"
        self.pads = {f'{p["ref"]}.{p["num"]}': p for p in g["pads"] if p["num"]}
        self.fps = g["fps"]
        self.lab = {L: np.full((self.ny, self.nx), -1, np.int32) for L in LAYERS}
        self.trk = {L: np.zeros((self.ny, self.nx), bool) for L in LAYERS}
        self.center = {L: np.zeros((self.ny, self.nx), bool) for L in LAYERS}   # own-net track centre cells
        self.via_forbid = np.zeros((self.ny, self.nx), np.int32) - 1           # >= 0: only this net may drop a via
        self.via_block = np.zeros((self.ny, self.nx), bool)                    # True: no via at all (crystals, ...)
        self.tracks = []   # dict(net, layer, a, b, w, tag)
        self.vias = []     # dict(net, pos, tag, d, drill)
        self.alias = {}    # pseudo net -> set of real nets it may touch (diff-pair centre line)
        self._raster_static()

    # ---------------------------------------------------------------- raster helpers
    def cells(self, x0, y0, x1, y1):
        r = self.res
        i0 = max(0, int(math.floor(x0 / r)))
        i1 = min(self.nx - 1, int(math.ceil(x1 / r)))
        j0 = max(0, int(math.floor(y0 / r)))
        j1 = min(self.ny - 1, int(math.ceil(y1 / r)))
        if i1 < i0 or j1 < j0:
            return None
        xs = np.arange(i0, i1 + 1) * r
        ys = np.arange(j0, j1 + 1) * r
        PX, PY = np.meshgrid(xs, ys)
        return (slice(j0, j1 + 1), slice(i0, i1 + 1)), PX, PY

    def paint_poly(self, layer, poly, val):
        xs = [p[0] for p in poly]
        ys = [p[1] for p in poly]
        c = self.cells(min(xs), min(ys), max(xs), max(ys))
        if c is None:
            return
        sl, PX, PY = c
        m = pip(PX, PY, poly)
        self.lab[layer][sl][m] = val

    def paint_capsule(self, layer, a, b, w, val, center=False, trk=True):
        h = w / 2
        c = self.cells(min(a[0], b[0]) - h, min(a[1], b[1]) - h, max(a[0], b[0]) + h, max(a[1], b[1]) + h)
        if c is None:
            return
        sl, PX, PY = c
        d = seg_dist(PX, PY, a, b)
        m = d <= h
        self.lab[layer][sl][m] = val
        if trk:
            self.trk[layer][sl][m] = True
        if center:
            self.center[layer][sl][d <= self.res * 0.75] = True

    def _raster_static(self):
        r = self.res
        X = np.arange(self.nx) * r
        Y = np.arange(self.ny) * r
        PX, PY = np.meshgrid(X, Y)
        cx = np.clip(PX, CORNER_R, BOARD_W - CORNER_R)
        cy = np.clip(PY, CORNER_R, BOARD_D - CORNER_R)
        inside = np.hypot(PX - cx, PY - cy) <= CORNER_R
        # strictly inside: the cells on the outline itself count as edge (else the straight edges, which fall on
        # the raster border, would not be seen by the distance transforms)
        inside &= (PX > 0) & (PX < BOARD_W) & (PY > 0) & (PY < BOARD_D)
        for L in LAYERS:
            self.lab[L][~inside] = -2
        for p in self.g["pads"]:
            v = self.nid.get(p["net"], -3) if p["net"] else -3
            for L in LAYERS:
                for poly in p["poly"].get(L, []):
                    self.paint_poly(L, poly, v)
            if p["drill"] > 0 and not any(p["poly"].get(L) for L in LAYERS):   # NPTH
                for L in LAYERS:
                    self.paint_capsule(L, p["pos"], p["pos"], p["drill"], -2, trk=False)
        for ra in self.g["rules"]:
            for L in LAYERS:
                if L in ra["layers"]:
                    self.paint_poly(L, ra["pts"], -2)
            if "In2" in ra["layers"] or "In1" in ra["layers"]:
                xs = [q[0] for q in ra["pts"]]
                ys = [q[1] for q in ra["pts"]]
                c = self.cells(min(xs), min(ys), max(xs), max(ys))
                sl, QX, QY = c
                self.via_block[sl] |= pip(QX, QY, ra["pts"])
        # SMD pads (any net, own included) except the exposed pads: no via centre within VIA_D/2 + web of the copper
        smd = np.zeros((self.ny, self.nx), bool)
        for p in self.g["pads"]:
            if not p["smd"] or f'{p["ref"]}.{p["num"]}' in EP_PADS:
                continue
            for L in LAYERS:
                for poly in p["poly"].get(L, []):
                    xs = [q[0] for q in poly]
                    ys = [q[1] for q in poly]
                    c = self.cells(min(xs), min(ys), max(xs), max(ys))
                    if c is not None:
                        sl, QX, QY = c
                        smd[sl] |= pip(QX, QY, poly)
        if smd.any():
            d = ndimage.distance_transform_edt(~smd) * r
            self.via_block |= d < VIA_D / 2 + VIA_PAD_WEB + r * 0.75
        # drilled holes of pads (PTH and NPTH, any net): no via drill within the board hole-to-hole rule (0.25)
        # + 0.05 margin. Own-net THT pads (jack sleeves, pot GND pins) otherwise do not stop a GND via.
        for p in self.g["pads"]:
            if p["drill"] > 0:
                rad = p["drill"] / 2 + VIA_DRILL / 2 + 0.25 + 0.05
                c = self.cells(p["pos"][0] - rad, p["pos"][1] - rad, p["pos"][0] + rad, p["pos"][1] + rad)
                if c is not None:
                    sl, QX, QY = c
                    self.via_block[sl] |= np.hypot(QX - p["pos"][0], QY - p["pos"][1]) <= rad
        for L in LAYERS:
            self.trk[L][:] = False

    # ---------------------------------------------------------------- geometry access
    def pxy(self, key):
        return tuple(self.pads[key]["pos"])

    def net_pads(self, net):
        return [k for k, p in self.pads.items() if p["net"] == net]

    def cls(self, net):
        return self.netclass.get(net, "Default")

    def width(self, net):
        return CLS_W[self.cls(net)]

    # ---------------------------------------------------------------- adding copper
    def add_track(self, net, layer, a, b, w, tag=""):
        a = (round(a[0], 4), round(a[1], 4))
        b = (round(b[0], 4), round(b[1], 4))
        if a == b:
            return
        self.tracks.append({"net": net, "layer": layer, "a": a, "b": b, "w": w, "tag": tag})
        self.paint_capsule(layer, a, b, w, self.nid[net], center=True)

    def add_path(self, net, layer, pts, w, tag=""):
        for a, b in zip(pts, pts[1:]):
            self.add_track(net, layer, a, b, w, tag)

    def add_via(self, net, pos, tag="", d=VIA_D, drill=VIA_DRILL):
        pos = (round(pos[0], 4), round(pos[1], 4))
        self.vias.append({"net": net, "pos": pos, "tag": tag, "d": d, "drill": drill})
        for L in LAYERS:
            self.paint_capsule(L, pos, pos, d, self.nid[net])
            self.center[L][int(round(pos[1] / self.res)), int(round(pos[0] / self.res))] = True

    def remove_tag(self, tag):
        """Remove all tracks/vias with this tag and re-raster (used to rip up a pseudo route)."""
        self.tracks = [t for t in self.tracks if t["tag"] != tag]
        self.vias = [v for v in self.vias if v["tag"] != tag]
        self.rerender()

    def rerender(self):
        for L in LAYERS:
            self.lab[L][:] = -1
            self.trk[L][:] = False
            self.center[L][:] = False
        self.via_block[:] = False
        self._raster_static()
        tr, vi = self.tracks, self.vias
        self.tracks, self.vias = [], []
        for t in tr:
            self.add_track(t["net"], t["layer"], t["a"], t["b"], t["w"], t["tag"])
        for v in vi:
            self.add_via(v["net"], v["pos"], v["tag"], v["d"], v["drill"])

    # ---------------------------------------------------------------- clearance
    def window(self, pts, margin):
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        r = self.res
        i0 = max(0, int((min(xs) - margin) / r))
        i1 = min(self.nx, int((max(xs) + margin) / r) + 1)
        j0 = max(0, int((min(ys) - margin) / r))
        j1 = min(self.ny, int((max(ys) + margin) / r) + 1)
        return (slice(j0, j1), slice(i0, i1)), i0, j0

    def _clr_vectors(self, net):
        a = self.cls(net)
        n = len(self.nets)
        cp = np.zeros(n, np.float32)
        ct = np.zeros(n, np.float32)
        for i, other in enumerate(self.nets):
            b = self.cls(other)
            base = max(CLS_CLR[a], CLS_CLR[b])
            cp[i] = max(base, special(a, b))
            ct[i] = max(base, special(a, b), special(b, a))
            if net == "__PAIR__" and b == "USB_90":     # pair-to-pair spacing 3 x s as well
                cp[i] = ct[i] = 0.45
        return cp, ct

    def clr_field(self, layer, net, sl, own=None, scale=1.0, kind="track"):
        """Per-cell clearance required by the foreign copper in each cell (0 where free or own)."""
        lab = self.lab[layer][sl]
        trk = self.trk[layer][sl]
        own = own if own is not None else self.own_ids(net)
        cp, ct = self._clr_vectors(net)
        out = np.zeros(lab.shape, np.float32)
        m = lab >= 0
        li = np.where(m, lab, 0)
        val = np.where(trk, ct[li], cp[li])
        if kind == "via":     # custom rules are track-only; a via only needs the class clearance
            base = np.maximum(CLS_CLR[self.cls(net)], np.array([CLS_CLR[self.cls(o)] for o in self.nets], np.float32))
            val = np.where(trk, ct[li], base[li])
        out[m] = val[m] * scale
        out[lab == -2] = EDGE_CLR
        out[lab == -3] = 0.2
        for o in own:
            out[lab == o] = 0
        return out

    def own_ids(self, net):
        ids = {self.nid[net]}
        for n in self.alias.get(net, ()):
            ids.add(self.nid[n])
        return ids

    def ok_mask(self, layer, net, sl, half, own=None, relax=None, scale=1.0, kind="track"):
        """True where a disc of radius `half` centred on the cell clears all foreign copper by its clearance."""
        cf = self.clr_field(layer, net, sl, own, scale, kind)
        r = self.res
        ok = np.ones(cf.shape, bool)
        for c in np.unique(cf[cf > 0]):
            foreign = cf == c
            d = ndimage.distance_transform_edt(~foreign) * r
            need = c + half + r * 1.0 + 0.005
            if relax is not None:
                need = np.where(relax[0], np.minimum(need, relax[1] + half + r * 1.0 + 0.005), need)
            ok &= d >= need
        return ok

    def _relax_field(self, relax, sl, i0, j0, shape):
        if not relax:
            return None
        r = self.res
        ny, nx = shape
        xs = (np.arange(nx) + i0) * r
        ys = (np.arange(ny) + j0) * r
        PX, PY = np.meshgrid(xs, ys)
        m = np.zeros(shape, bool)
        c = np.full(shape, 1e9, np.float32)
        for (x, y, rad, cl) in relax:
            mm = np.hypot(PX - x, PY - y) <= rad
            m |= mm
            c[mm] = np.minimum(c[mm], cl)
        return (m, c)

    # ---------------------------------------------------------------- A*
    def route(self, net, src, dst, w=None, layers=("F",), via_cost=40.0, turn=1.0, margin=6.0, extra=None,
              layer_mult=None, window_pts=None, tag="", relax=None, keep=True, via_kind=None, max_len=None,
              block=None, layer_allow=None):
        """Route one connection of `net` from the src set to the dst set.
        src/dst: list of pad keys, ('pt', (x, y)) or ('pt', (x, y), layers) entries, or the string 'net' for the
        existing copper of the net (tracks, vias and its pads not in dst).
        extra: function(PX, PY) -> additional per-cell cost (per mm), or None.
        relax: list of (x, y, radius, clearance) discs with a reduced clearance (pad escapes at fine-pitch parts).
        layer_allow: {layer: fn(PX, PY) -> bool} cells where that layer may be used at all (e.g. L4 only over L3 GND).
        Returns (runs, vias): runs = [(layer, [points])]."""
        r = self.res
        w = w if w is not None else self.width(net)
        nid = self.nid[net]
        own = self.own_ids(net)
        src_l = [src] if isinstance(src, (str, tuple)) else list(src)
        dst_l = [dst] if isinstance(dst, (str, tuple)) else list(dst)
        pts = []
        dst_keys = {e for e in dst_l if isinstance(e, str) and e != "net"}
        for e in src_l + dst_l:
            if isinstance(e, tuple) and e[0] == "viazone":
                continue
            if isinstance(e, tuple):
                pts.append(e[1])
            elif e in ("net", "copper"):
                for t in self.tracks:
                    if t["net"] == net:
                        pts += [t["a"], t["b"]]
                if e == "net":
                    for k in self.net_pads(net):
                        if k not in dst_keys:
                            pts.append(self.pxy(k))
            else:
                pts.append(self.pxy(e))
        if window_pts:
            pts += list(window_pts)
        sl, i0, j0 = self.window(pts, margin)
        ny, nx = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
        nl = len(layers)
        xs = (np.arange(nx) + i0) * r
        ys = (np.arange(ny) + j0) * r
        PX, PY = np.meshgrid(xs, ys)
        rf = self._relax_field(relax, sl, i0, j0, (ny, nx))
        cost = np.zeros((nl, ny, nx), np.float32)
        ex = extra(PX, PY).astype(np.float32) if extra else None
        for li, L in enumerate(layers):
            ok = self.ok_mask(L, net, sl, w / 2, own, rf)
            c = np.zeros((ny, nx), np.float32)
            c[~ok] = -1
            if ex is not None:
                c[ok] += ex[ok]
            if layer_allow and L in layer_allow:
                c[~layer_allow[L](PX, PY)] = -1
            for blk in (block or ()):
                bx0, by0, bx1, by1 = blk[:4]
                if len(blk) > 4 and L not in blk[4]:
                    continue
                c[(PX >= bx0) & (PX <= bx1) & (PY >= by0) & (PY <= by1)] = -1
            cost[li] = c
        viaok = np.zeros((ny, nx), bool)
        if nl > 1:
            viaok[:] = True
            for L in LAYERS:
                viaok &= self.ok_mask(L, net, sl, VIA_D / 2, own, rf, kind="via")
            vf = self.via_forbid[sl]
            viaok &= ((vf < 0) | (vf == nid)) & ~self.via_block[sl]
            if via_kind is not None:
                viaok &= via_kind(PX, PY)
            # hole-to-hole: no new via within 0.9 mm of any existing via (also the net's own: reuse instead)
            reuse = np.zeros_like(viaok)
            for v in self.vias:
                vx, vy = v["pos"]
                if xs[0] - 1 <= vx <= xs[-1] + 1 and ys[0] - 1 <= vy <= ys[-1] + 1:
                    dv = np.hypot(PX - vx, PY - vy)
                    viaok &= dv >= 0.9
                    if v["net"] == net or v["net"] in self.alias.get(net, ()):
                        reuse |= dv < r * 0.75             # the net's own via: a layer change right there
            viaok |= reuse
        S = np.zeros((nl, ny, nx), np.uint8)
        D = np.zeros((nl, ny, nx), np.uint8)

        zones = []

        def mark(M, entries, is_src):
            for e in entries:
                if isinstance(e, tuple) and e[0] == "viazone":
                    # ('viazone', fn(PX, PY) -> bool): end anywhere a via may go inside the region (a via is added)
                    m = e[1](PX, PY) & viaok
                    for li in range(nl):
                        M[li] |= m.astype(np.uint8)
                    zones.append(e[1])
                elif isinstance(e, tuple):
                    x, y = e[1]
                    ix, iy = int(round(x / r)) - i0, int(round(y / r)) - j0
                    lays = e[2] if len(e) > 2 else layers
                    for li, L in enumerate(layers):
                        if L in lays:
                            M[li, iy, ix] = 1
                            cost[li, iy, ix] = max(cost[li, iy, ix], 0)
                elif e in ("net", "copper"):
                    # 'copper': only the net's tracks/vias; 'net': also all of its pads not in dst
                    for li, L in enumerate(layers):
                        M[li] |= (self.center[L][sl] & (self.lab[L][sl] == nid)).astype(np.uint8)
                    if e == "copper":
                        continue
                    for k in self.net_pads(net):
                        if k not in dst_keys:
                            self._mark_pad(M, cost, k, layers, sl, i0, j0, net, own, w / 2)
                else:
                    self._mark_pad(M, cost, e, layers, sl, i0, j0, net, own, w / 2)
        mark(S, src_l, True)
        mark(D, dst_l, False)
        S &= (cost >= 0)
        D &= (cost >= 0)
        if not S.any() or not D.any():
            raise NoRoute(f"{net} ({tag}): empty source/destination set (S {int(S.sum())}, D {int(D.sum())})")
        lm = np.array(layer_mult if layer_mult else [1.0] * nl, np.float32)
        cap = 600000
        out = np.zeros(3 * cap, np.int32)
        n = ASTAR(nx, ny, nl, np.ascontiguousarray(cost.reshape(-1)), np.ascontiguousarray(viaok.astype(np.uint8).reshape(-1)),
                  np.ascontiguousarray(S.reshape(-1)), np.ascontiguousarray(D.reshape(-1)),
                  float(via_cost), float(turn), lm, out, cap)
        if n < 0:
            raise NoRoute(f"no route for {net} ({tag}) code {n}")
        path = out[:3 * n].reshape(n, 3)
        runs, vias = self._path_to_runs(path, i0, j0, layers)
        runs = self._snap_ends(runs, net, own)
        if zones and runs:
            for q in (runs[0][1][0], runs[-1][1][-1]):
                ix, iy = int(round(q[0] / r)) - i0, int(round(q[1] / r)) - j0
                if 0 <= iy < ny and 0 <= ix < nx and S[:, iy, ix].any():
                    continue                                    # the source end
                qa = (np.array([[float(q[0])]]), np.array([[float(q[1])]]))
                if any(bool(fn(*qa)[0, 0]) for fn in zones) and not any(
                        math.hypot(v[0] - q[0], v[1] - q[1]) < 1e-3 for v in vias):
                    vias.append((round(float(q[0]), 4), round(float(q[1]), 4)))
                    break
        L = sum(plen(ps) for _, ps in runs)
        if max_len is not None and L > max_len:
            raise NoRoute(f"{net} ({tag}): route {L:.1f} mm > {max_len}")
        if keep:
            for L_, ps in runs:
                self.add_path(net, L_, ps, w, tag)
            for v in vias:
                if any(o["net"] == net and math.hypot(o["pos"][0] - v[0], o["pos"][1] - v[1]) < 0.1
                       for o in self.vias):
                    continue                                    # reused existing via
                self.add_via(net, v, tag)
        return runs, vias

    def _mark_pad(self, M, cost, key, layers, sl, i0, j0, net, own, half=0.1):
        """Terminal cells inside a pad: the cells inside the pad polygon. Inside its own pad the track may come
        closer to neighbours than the class clearance, down to the base 0.2/0.15 pad clearance (pad escape)."""
        p = self.pads[key]
        r = self.res
        ny, nx = M.shape[1:]
        for li, L in enumerate(layers):
            for poly in p["poly"].get(L, []):
                xs_ = [q[0] for q in poly]
                ys_ = [q[1] for q in poly]
                cc = self.cells(min(xs_), min(ys_), max(xs_), max(ys_))
                if cc is None:
                    continue
                (sy, sx), QX, QY = cc
                m = pip(QX, QY, poly)
                yy, xx = np.nonzero(m)
                yy = yy + sy.start - j0
                xx = xx + sx.start - i0
                ok = (yy >= 0) & (yy < ny) & (xx >= 0) & (xx < nx)
                yy, xx = yy[ok], xx[ok]
                M[li, yy, xx] = 1
                # pad escape: allow the pad's own cells if the base clearance holds there
                blocked = cost[li, yy, xx] < 0
                if blocked.any():
                    # base: plain class clearance, ignoring the custom track rules (the pad copper is there anyway)
                    cf = self.clr_field(L, net, sl, own, kind="via")
                    rr = self.res
                    okb = np.ones(cf.shape, bool)
                    for c in np.unique(cf[cf > 0]):
                        d = ndimage.distance_transform_edt(~(cf == c)) * rr
                        okb &= d >= c + half + rr * 0.75
                    sel = blocked & okb[yy, xx]
                    cost[li, yy[sel], xx[sel]] = 0

    def _path_to_runs(self, path, i0, j0, layers):
        r = self.res
        runs = []
        vias = []
        cur = []
        curl = None
        for x, y, l in path:
            p = (round((x + i0) * r, 4), round((y + j0) * r, 4))
            if curl is None:
                curl = l
            if l != curl:
                runs.append((layers[curl], cur))
                vias.append(cur[-1])
                cur = [cur[-1]]
                curl = l
            cur.append(p)
        runs.append((layers[curl], cur))
        return [(L, simplify(ps)) for L, ps in runs], vias

    def _snap_ends(self, runs, net, own):
        """If a run end lies inside a pad of the net, extend it to the pad centre when that straight piece stays
        inside the pad (clean joint, no acute stubs)."""
        def pad_at(p, layer):
            for k in self.net_pads(net):
                pd = self.pads[k]
                for poly in pd["poly"].get(layer, []):
                    if pip(np.array([p[0]]), np.array([p[1]]), poly)[0]:
                        return pd
            return None
        out = []
        for i, (L, ps) in enumerate(runs):
            ps = list(ps)
            for end in (0, -1):
                if (end == 0 and i != 0) or (end == -1 and i != len(runs) - 1):
                    continue
                pd = pad_at(ps[end], L)
                if pd is None:
                    continue
                c = tuple(pd["pos"])
                # drop path points that are inside the same pad, then go to its centre
                while len(ps) > 1:
                    q = ps[end + 1] if end == 0 else ps[end - 1]
                    if pad_at(q, L) is pd:
                        ps.pop(end)
                    else:
                        break
                if end == 0:
                    ps.insert(0, c)
                else:
                    ps.append(c)
            out.append((L, simplify(ps)))
        return out

    # ---------------------------------------------------------------- fan-out (pad -> via to an inner plane)
    def fanout(self, key, w=None, rmax=2.0, tag="fanout", allow=None, penalty=None, keep=True, relax=None,
               via_d=VIA_D, via_drill=VIA_DRILL, in_pad=False):
        """Place a via for pad `key` as close as possible, joined by a straight track on the pad's layer.
        allow(PX, PY) -> bool mask of allowed via centres. in_pad: also allow a via inside the pad (EP, big pads).
        Returns the via position or None."""
        p = self.pads[key]
        net = p["net"]
        own = self.own_ids(net)
        L = "F" if "F" in p["poly"] else "B"
        w = w if w is not None else max(0.25, min(0.5, self.width(net)))
        x0, y0 = p["pos"]
        r = self.res
        sl, i0, j0 = self.window([(x0, y0)], rmax + 1.5)
        ny, nx = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
        xs = (np.arange(nx) + i0) * r
        ys = (np.arange(ny) + j0) * r
        PX, PY = np.meshgrid(xs, ys)
        rf = self._relax_field(relax, sl, i0, j0, (ny, nx))
        ok = np.ones((ny, nx), bool)
        for LL in LAYERS:
            ok &= self.ok_mask(LL, net, sl, via_d / 2, own, rf, kind="via")
        vf = self.via_forbid[sl]
        ok &= ((vf < 0) | (vf == self.nid[net])) & ~self.via_block[sl]
        if allow is not None:
            ok &= allow(PX, PY)
        w = min(w, min(p["size"]))                      # never wider than the pad (fine-pitch pins)
        tok = self.ok_mask(L, net, sl, w / 2, own, rf)
        inpad = np.zeros((ny, nx), bool)
        for poly in p["poly"].get(L, []):
            inpad |= pip(PX, PY, poly)
        # min hole-to-hole: keep >= 0.85 mm from every existing via centre
        for v in self.vias:
            if abs(v["pos"][0] - x0) < rmax + 2 and abs(v["pos"][1] - y0) < rmax + 2:
                ok &= np.hypot(PX - v["pos"][0], PY - v["pos"][1]) >= 0.85
        if not in_pad:
            # via copper must not overlap the pad (via-in-pad only where asked): centre >= via_r + 0.05 outside
            dpad = ndimage.distance_transform_edt(~inpad) * r
            ok &= dpad >= via_d / 2 + 0.05
        tok |= inpad & self.ok_mask(L, net, sl, w / 2, own, rf, kind="via")
        dist = np.hypot(PX - x0, PY - y0)
        score = dist.copy()
        if penalty is not None:
            score = score + penalty(PX, PY)
        cand = np.argwhere(ok & (dist <= rmax))
        order = np.argsort(score[cand[:, 0], cand[:, 1]], kind="stable")
        for idx in order[:3000]:
            jy, ix = cand[idx]
            vx, vy = round(float(xs[ix]), 4), round(float(ys[jy]), 4)
            n = max(2, int(dist[jy, ix] / (r * 0.5)) + 1)
            tt = np.linspace(0, 1, n)
            qx = ((x0 + tt * (vx - x0)) / r - i0).round().astype(int)
            qy = ((y0 + tt * (vy - y0)) / r - j0).round().astype(int)
            if np.all(tok[qy, qx]):
                if keep:
                    if dist[jy, ix] > 1e-6 and not (in_pad and inpad[jy, ix]):
                        self.add_track(net, L, (x0, y0), (vx, vy), w, tag)
                    self.add_via(net, (vx, vy), tag, via_d, via_drill)
                return (vx, vy)
        return None

    def via_at(self, net, pos, tag="", relax=None, check=True, min_pitch=0.9):
        """Add a via at pos if it clears everything (and is >= min_pitch from every other via); True if placed."""
        if check:
            for v in self.vias:
                if math.hypot(v["pos"][0] - pos[0], v["pos"][1] - pos[1]) < min_pitch:
                    return False
            sl, i0, j0 = self.window([pos], 1.5)
            r = self.res
            ix, iy = int(round(pos[0] / r)) - i0, int(round(pos[1] / r)) - j0
            for L in LAYERS:
                if not self.ok_mask(L, net, sl, VIA_D / 2, kind="via")[iy, ix]:
                    return False
            if self.via_block[int(round(pos[1] / r)), int(round(pos[0] / r))]:
                return False
            vf = self.via_forbid[int(round(pos[1] / r)), int(round(pos[0] / r))]
            if vf >= 0 and vf != self.nid[net]:
                return False
        self.add_via(net, pos, tag)
        return True

    def seg_ok(self, net, layer, a, b, w, relax=None, also_own=()):
        sl, i0, j0 = self.window([a, b], 1.5)
        r = self.res
        own = self.own_ids(net) | {self.nid[n] for n in also_own}
        ok = self.ok_mask(layer, net, sl, w / 2, own=own, relax=self._relax_field(relax, sl, i0, j0,
                                                                          (sl[0].stop - sl[0].start, sl[1].stop - sl[1].start)))
        n = max(2, int(math.hypot(b[0] - a[0], b[1] - a[1]) / (r * 0.5)) + 1)
        tt = np.linspace(0, 1, n)
        qx = ((a[0] + tt * (b[0] - a[0])) / r - i0).round().astype(int)
        qy = ((a[1] + tt * (b[1] - a[1])) / r - j0).round().astype(int)
        return bool(np.all(ok[qy, qx]))

    # ---------------------------------------------------------------- output
    def save(self, path, extra=None):
        d = {"tracks": self.tracks, "vias": self.vias}
        if extra:
            d.update(extra)
        json.dump(d, open(path, "w"), indent=0)

    def load(self, path):
        d = json.load(open(path))
        for t in d["tracks"]:
            self.add_track(t["net"], t["layer"], tuple(t["a"]), tuple(t["b"]), t["w"], t["tag"])
        for v in d["vias"]:
            self.add_via(v["net"], tuple(v["pos"]), v["tag"], v.get("d", VIA_D), v.get("drill", VIA_DRILL))
        return d


def simplify(ps):
    """Drop duplicate and collinear interior points."""
    q = []
    for p in ps:
        if not q or (abs(p[0] - q[-1][0]) > 1e-9 or abs(p[1] - q[-1][1]) > 1e-9):
            q.append(p)
    if len(q) <= 2:
        return q
    out = [q[0]]
    for i in range(1, len(q) - 1):
        a = out[-1]
        b = q[i]
        c = q[i + 1]
        cross = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        dot = (b[0] - a[0]) * (c[0] - b[0]) + (b[1] - a[1]) * (c[1] - b[1])
        if abs(cross) < 1e-9 and dot >= 0:
            continue
        out.append(b)
    out.append(q[-1])
    return out


def smooth45(ps):
    """Remove grid stair-steps: replace short alternating H/V/diagonal jogs (< 0.2 mm) by straight segments."""
    if len(ps) < 3:
        return ps
    out = [ps[0]]
    i = 1
    while i < len(ps) - 1:
        a, b, c = out[-1], ps[i], ps[i + 1]
        if math.hypot(b[0] - a[0], b[1] - a[1]) < 0.11 or math.hypot(c[0] - b[0], c[1] - b[1]) < 0.11:
            # tiny segment: try to skip b if the result is axis-aligned or 45 degrees
            dx, dy = c[0] - a[0], c[1] - a[1]
            if abs(dx) < 1e-9 or abs(dy) < 1e-9 or abs(abs(dx) - abs(dy)) < 1e-9:
                i += 1
                continue
        out.append(b)
        i += 1
    out.append(ps[-1])
    return simplify(out)


def offset_polyline(ps, d):
    """Offset a polyline by d (left of the direction of travel is +). Miter joints."""
    out = []
    n = len(ps)

    def nrm(a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        return (-dy / L, dx / L)
    for i in range(n):
        if i == 0:
            nx_, ny_ = nrm(ps[0], ps[1])
            out.append((ps[0][0] + d * nx_, ps[0][1] + d * ny_))
        elif i == n - 1:
            nx_, ny_ = nrm(ps[-2], ps[-1])
            out.append((ps[-1][0] + d * nx_, ps[-1][1] + d * ny_))
        else:
            n1 = nrm(ps[i - 1], ps[i])
            n2 = nrm(ps[i], ps[i + 1])
            bx, by = n1[0] + n2[0], n1[1] + n2[1]
            bl = math.hypot(bx, by)
            bx, by = bx / bl, by / bl
            cosh = bx * n1[0] + by * n1[1]
            m = d / cosh
            out.append((ps[i][0] + m * bx, ps[i][1] + m * by))
    return [(round(x, 4), round(y, 4)) for x, y in out]


def plen(ps):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(ps, ps[1:]))
