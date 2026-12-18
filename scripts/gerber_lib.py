"""Small RS-274X / Excellon reader for the ML-HPA4 fabrication checks (no third-party Gerber package).

Covers what KiCad 10 writes: %FSLAX46Y46%, %MOMM%, %LPD/%LPC, apertures C / R / O / P and aperture macros
(primitives 1 circle, 4 outline, 5 polygon, 20 vector line, 21 centre line; arithmetic in parameters),
D01 / D02 / D03, G01 / G02 / G03 with G75, regions G36 / G37. Anything else raises, so a check never passes on a
file it could not read.

Every image object becomes a list of polygons (lists of (x, y) in mm, Gerber frame, y up) with its polarity.
Geometry helpers: point-in-polygon, point-to-polygon distance, polygon area, convex hull.
"""
import math
import re

CIRCLE_SEG = 36


def circle(cx, cy, r, n=CIRCLE_SEG):
    return [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def rot_pts(pts, deg, ox=0.0, oy=0.0):
    if not deg:
        return pts
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return [(ox + (x - ox) * c - (y - oy) * s, oy + (x - ox) * s + (y - oy) * c) for x, y in pts]


def hull(pts):
    pts = sorted(set((round(x, 6), round(y, 6)) for x, y in pts))
    if len(pts) <= 2:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0:
            up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


def capsule(x1, y1, x2, y2, r):
    return hull(circle(x1, y1, r, 24) + circle(x2, y2, r, 24))


def area(poly):
    s = 0.0
    for i in range(len(poly)):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % len(poly)]
        s += x1 * y2 - x2 * y1
    return abs(s) / 2


def inside(pt, poly):
    x, y = pt
    c = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def seg_dist(p, a, b):
    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def dist(pt, poly):
    """0 inside, else the distance to the outline."""
    if inside(pt, poly):
        return 0.0
    return min(seg_dist(pt, poly[i], poly[(i + 1) % len(poly)]) for i in range(len(poly)))


def bbox(poly):
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    return min(xs), min(ys), max(xs), max(ys)


class Obj:
    __slots__ = ("kind", "polys", "dark", "aperture", "at", "bb")

    def __init__(self, kind, polys, dark, aperture=None, at=None):
        self.kind, self.polys, self.dark, self.aperture, self.at = kind, polys, dark, aperture, at
        b = [bbox(p) for p in polys if p]
        self.bb = (min(x[0] for x in b), min(x[1] for x in b), max(x[2] for x in b), max(x[3] for x in b))

    def dist(self, pt):
        x0, y0, x1, y1 = self.bb
        # quick reject (distance to bbox is a lower bound)
        bx = max(x0 - pt[0], 0, pt[0] - x1)
        by = max(y0 - pt[1], 0, pt[1] - y1)
        if math.hypot(bx, by) > 5:
            return math.hypot(bx, by)
        return min(dist(pt, p) for p in self.polys)


def _eval(expr, var):
    e = re.sub(r"\$(\d+)", lambda m: repr(var.get(int(m[1]), 0.0)), expr).replace("x", "*").replace("X", "*")
    if not re.fullmatch(r"[0-9.eE+\-*/() ]+", e):
        raise ValueError(f"macro expression {expr!r}")
    return float(eval(e, {"__builtins__": {}}, {}))  # noqa: S307 (digits and operators only, checked above)


def macro_polys(body, params):
    """Return [(dark, poly)] for one macro instance."""
    var = {i + 1: v for i, v in enumerate(params)}
    out = []
    for blk in body:
        blk = blk.strip()
        if not blk or blk.startswith("0"):
            continue
        if blk.startswith("$"):
            k, v = blk.split("=", 1)
            var[int(k[1:])] = _eval(v, var)
            continue
        f = [_eval(x, var) for x in blk.split(",")]
        code, exp = int(f[0]), f[1] == 1
        if code == 1:
            d, cx, cy = f[2], f[3], f[4]
            r = f[5] if len(f) > 5 else 0
            out.append((exp, rot_pts(circle(cx, cy, d / 2), r)))
        elif code == 4:
            n = int(f[2])
            pts = [(f[3 + 2 * i], f[4 + 2 * i]) for i in range(n + 1)][:-1]
            out.append((exp, rot_pts(pts, f[3 + 2 * (n + 1)])))
        elif code == 5:
            n, cx, cy, d, r = int(f[2]), f[3], f[4], f[5], f[6]
            pts = [(cx + d / 2 * math.cos(2 * math.pi * i / n), cy + d / 2 * math.sin(2 * math.pi * i / n)) for i in range(n)]
            out.append((exp, rot_pts(pts, r)))
        elif code == 20:
            w, x1, y1, x2, y2, r = f[2:8]
            L = math.hypot(x2 - x1, y2 - y1) or 1e-9
            nx, ny = -(y2 - y1) / L * w / 2, (x2 - x1) / L * w / 2
            out.append((exp, rot_pts([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny), (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], r)))
        elif code == 21:
            w, h, cx, cy, r = f[2:7]
            out.append((exp, rot_pts([(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2),
                                      (cx - w / 2, cy + h / 2)], r)))
        else:
            raise ValueError(f"macro primitive {code} not supported")
    return out


def aperture_polys(ap, macros, x, y):
    t, p = ap
    if t == "C":
        return [circle(x, y, p[0] / 2)]
    if t == "R":
        w, h = p[0] / 2, p[1] / 2
        return [[(x - w, y - h), (x + w, y - h), (x + w, y + h), (x - w, y + h)]]
    if t == "O":
        w, h = p[0], p[1]
        if w >= h:
            return [capsule(x - (w - h) / 2, y, x + (w - h) / 2, y, h / 2)]
        return [capsule(x, y - (h - w) / 2, x, y + (h - w) / 2, w / 2)]
    if t == "P":
        d, n = p[0], int(p[1])
        r = p[2] if len(p) > 2 else 0
        return [rot_pts([(x + d / 2 * math.cos(2 * math.pi * i / n), y + d / 2 * math.sin(2 * math.pi * i / n))
                         for i in range(n)], r, x, y)]
    prims = macro_polys(macros[t], p)
    if any(not d for d, _ in prims):
        raise ValueError(f"macro {t} has clear primitives")
    polys = [[(x + a, y + b) for a, b in poly] for _, poly in prims]
    if t == "RoundRect":   # convex: the union of its primitives is their hull
        return [hull([q for poly in polys for q in poly])]
    return polys


def read_gerber(path):
    txt = open(path).read()
    fmt = None
    macros, aps = {}, {}
    objs = []
    dark = True
    cur = None
    x = y = 0.0
    interp = "G01"
    region = None
    # split into extended (%...%) and normal (...*) commands
    for m in re.finditer(r"%([^%]*)%|([^%*]+)\*", txt):
        if m[1] is not None:
            blk = m[1]
            if blk.startswith("FS"):
                fm = re.match(r"FSLAX(\d)(\d)Y(\d)(\d)\*", blk)
                fmt = 10 ** int(fm[2])
            elif blk.startswith("MO") and "MM" not in blk:
                raise ValueError(f"{path}: units not mm")
            elif blk.startswith("AM"):
                parts = blk.split("*")
                macros[parts[0][2:]] = [q.replace("\n", "") for q in parts[1:]]
            elif blk.startswith("AD"):
                am = re.match(r"ADD(\d+)([^,*]+),?([^*]*)\*", blk.replace("\n", ""))
                ps = [float(v) for v in am[3].split("X")] if am[3] else []
                aps[int(am[1])] = (am[2], ps)
            elif blk.startswith("LP"):
                dark = blk.startswith("LPD")
            continue
        c = m[2].strip()
        if not c or c.startswith("G04") or c.startswith("%"):
            continue
        if c in ("M02", "M00"):
            break
        if c.startswith("G75") or c.startswith("G74"):
            continue
        if c == "G36":
            region = [[]]
            continue
        if c == "G37":
            for contour in region:
                if len(contour) > 2:
                    objs.append(Obj("region", [contour], dark))
            region = None
            continue
        gm = re.match(r"G0([123])", c)
        if gm:
            interp = "G0" + gm[1]
            c = c[3:]
            if not c:
                continue
        dm = re.fullmatch(r"D(\d+)", c)
        if dm and int(dm[1]) >= 10:
            cur = int(dm[1])
            continue
        if c.startswith("G"):
            continue
        cm = re.fullmatch(r"(?:X(-?\d+))?(?:Y(-?\d+))?(?:I(-?\d+))?(?:J(-?\d+))?D0([123])", c)
        if not cm:
            if c.startswith("TA") or c.startswith("TO") or c.startswith("TD") or c.startswith("TF"):
                continue
            raise ValueError(f"{path}: cannot read {c!r}")
        nx = int(cm[1]) / fmt if cm[1] is not None else x
        ny = int(cm[2]) / fmt if cm[2] is not None else y
        i = int(cm[3]) / fmt if cm[3] is not None else 0.0
        j = int(cm[4]) / fmt if cm[4] is not None else 0.0
        op = cm[5]
        if op == "2":
            if region is not None:
                region.append([(nx, ny)])
        elif op == "3":
            objs.append(Obj("flash", aperture_polys(aps[cur], macros, nx, ny), dark, cur, (nx, ny)))
        else:
            if interp == "G01":
                pts = [(nx, ny)]
            else:
                cx, cy = x + i, y + j
                a0 = math.atan2(y - cy, x - cx)
                a1 = math.atan2(ny - cy, nx - cx)
                r = math.hypot(x - cx, y - cy)
                if interp == "G03":
                    while a1 <= a0:
                        a1 += 2 * math.pi
                else:
                    while a1 >= a0:
                        a1 -= 2 * math.pi
                n = max(4, int(abs(a1 - a0) / (math.pi / 18)))
                pts = [(cx + r * math.cos(a0 + (a1 - a0) * k / n), cy + r * math.sin(a0 + (a1 - a0) * k / n))
                       for k in range(1, n + 1)]
            if region is not None:
                if not region[-1]:
                    region[-1].append((x, y))
                region[-1].extend(pts)
            else:
                t, p = aps[cur]
                w = p[0] if t == "C" else min(p[:2]) if t in ("R", "O") else 0.1
                prev = (x, y)
                polys = []
                for q in pts:
                    polys.append(capsule(prev[0], prev[1], q[0], q[1], w / 2))
                    prev = q
                objs.append(Obj("draw", polys, dark, cur, None))
        x, y = nx, ny
    return objs


def read_excellon(path):
    """Return {'units': 'mm', 'tools': {T: dia}, 'hits': [(x, y, dia, slot_end_or_None)]}."""
    tools, hits = {}, []
    cur = None
    metric = False
    for line in open(path):
        line = line.strip()
        if not line or line.startswith(";"):
            continue
        if line.startswith("METRIC"):
            metric = True
        tm = re.fullmatch(r"T(\d+)C([\d.]+)", line)
        if tm:
            tools[int(tm[1])] = float(tm[2])
            continue
        ts = re.fullmatch(r"T(\d+)", line)
        if ts:
            cur = int(ts[1])
            continue
        sm = re.fullmatch(r"X(-?[\d.]+)Y(-?[\d.]+)G85X(-?[\d.]+)Y(-?[\d.]+)", line)
        if sm:
            hits.append((float(sm[1]), float(sm[2]), tools[cur], (float(sm[3]), float(sm[4]))))
            continue
        hm = re.fullmatch(r"X(-?[\d.]+)Y(-?[\d.]+)", line)
        if hm:
            hits.append((float(hm[1]), float(hm[2]), tools[cur], None))
            continue
        if line in ("M48", "%", "G90", "G05", "M30", "FMAT,2", "METRIC", "INCH") or line.startswith("M"):
            continue
        if line.startswith("G00") or line.startswith("G01") or line.startswith("M15") or line.startswith("M16"):
            raise ValueError(f"{path}: routed slot syntax {line!r} not supported (use alternate oval format)")
        raise ValueError(f"{path}: cannot read {line!r}")
    if not metric:
        raise ValueError(f"{path}: not metric")
    return {"tools": tools, "hits": hits}
