"""Tiny software renderer for the enclosure PNG views (no VTK in this environment).

Orthographic projection, z-buffer rasteriser in numpy, flat Lambert shading, plus feature lines
from depth/normal discontinuities (so holes, labels and part seams are visible). 2x supersampled.
"""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def tess(shape, tol=0.08, ang=0.3):
    verts, tris = shape.tessellate(tol, ang)
    if not tris:
        return np.zeros((0, 3, 3))
    v = np.array([[p.X, p.Y, p.Z] for p in verts], dtype=float)
    t = np.array(tris, dtype=int)
    return v[t]


def render(items, view, up, out_path, size=(1600, 1100), title=None, margin=0.04, bg=(250, 250, 252), extent=None,
           ss=2):
    d = np.asarray(view, float)
    d /= np.linalg.norm(d)
    u = np.asarray(up, float)
    right = np.cross(d, u)
    right /= np.linalg.norm(right)
    tup = np.cross(right, d)
    L = -d * 0.7 + tup * 0.55 - right * 0.45
    L /= np.linalg.norm(L)
    T = np.concatenate([t for t, _ in items if len(t)])
    C = np.concatenate([np.tile(np.asarray(c, float), (len(t), 1)) for t, c in items if len(t)])
    sx, sy, sz = T @ right, T @ tup, T @ d
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    nn = np.linalg.norm(n, axis=1)
    keep = nn > 1e-12
    T, C, sx, sy, sz, n, nn = T[keep], C[keep], sx[keep], sy[keep], sz[keep], n[keep], nn[keep]
    n /= nn[:, None]
    n[(n @ d) > 0] *= -1
    inten = 0.36 + 0.64 * np.clip(n @ L, 0, 1)
    shade = np.clip(C * inten[:, None], 0, 255)
    if extent is None:
        x0, x1, y0, y1 = sx.min(), sx.max(), sy.min(), sy.max()
    else:
        x0, x1, y0, y1 = extent
    W, H = size[0] * ss, size[1] * ss
    top = (56 * ss) if title else 0
    scale = min(W * (1 - 2 * margin) / (x1 - x0), (H - top) * (1 - 2 * margin) / (y1 - y0))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    px = (sx - cx) * scale + W / 2
    py = (H + top) / 2 - (sy - cy) * scale
    zb = np.full((H, W), np.inf)
    cb = np.zeros((H, W, 3))
    nb = np.zeros((H, W, 3))
    idb = np.full((H, W), -1, dtype=np.int64)
    xmin = np.floor(px.min(1)).astype(int)
    xmax = np.ceil(px.max(1)).astype(int)
    ymin = np.floor(py.min(1)).astype(int)
    ymax = np.ceil(py.max(1)).astype(int)
    vis = (xmax >= 0) & (xmin < W) & (ymax >= 0) & (ymin < H)
    # tiny triangles (<= 2 px): splat the centroid, vectorised (keeps the python loop for the big ones)
    small = vis & ((xmax - xmin) <= 2) & ((ymax - ymin) <= 2)
    si = np.nonzero(small)[0]
    if len(si):
        cxp = np.clip(px[si].mean(1).astype(int), 0, W - 1)
        cyp = np.clip(py[si].mean(1).astype(int), 0, H - 1)
        zc = sz[si].mean(1)
        o = np.lexsort((zc, cyp * W + cxp))
        lin = (cyp * W + cxp)[o]
        first = np.ones(len(o), bool)
        first[1:] = lin[1:] != lin[:-1]
        sel = si[o[first]]
        yy, xx = cyp[o[first]], cxp[o[first]]
        zsel = zc[o[first]]
        better = zsel < zb[yy, xx]
        yy, xx, sel, zsel = yy[better], xx[better], sel[better], zsel[better]
        zb[yy, xx] = zsel
        cb[yy, xx] = shade[sel]
        nb[yy, xx] = n[sel]
    for i in np.nonzero(vis & ~small)[0]:
        a0, a1 = max(xmin[i], 0), min(xmax[i], W - 1)
        b0, b1 = max(ymin[i], 0), min(ymax[i], H - 1)
        if a1 < a0 or b1 < b0:
            continue
        X, Y = np.meshgrid(np.arange(a0, a1 + 1) + 0.5, np.arange(b0, b1 + 1) + 0.5)
        x_0, x_1, x_2 = px[i]
        y_0, y_1, y_2 = py[i]
        den = (y_1 - y_2) * (x_0 - x_2) + (x_2 - x_1) * (y_0 - y_2)
        if abs(den) < 1e-12:
            continue
        w0 = ((y_1 - y_2) * (X - x_2) + (x_2 - x_1) * (Y - y_2)) / den
        w1 = ((y_2 - y_0) * (X - x_2) + (x_0 - x_2) * (Y - y_2)) / den
        w2 = 1 - w0 - w1
        e = -1e-3
        m = (w0 >= e) & (w1 >= e) & (w2 >= e)
        if not m.any():
            continue
        z = w0 * sz[i, 0] + w1 * sz[i, 1] + w2 * sz[i, 2]
        sub = zb[b0:b1 + 1, a0:a1 + 1]
        upd = m & (z < sub)
        if not upd.any():
            continue
        sub[upd] = z[upd]
        cb[b0:b1 + 1, a0:a1 + 1][upd] = shade[i]
        nb[b0:b1 + 1, a0:a1 + 1][upd] = n[i]
        idb[b0:b1 + 1, a0:a1 + 1][upd] = i
    # feature lines: depth jump or normal change between neighbours
    filled = np.isfinite(zb)
    zz = np.where(filled, zb, 1e6)
    edge = np.zeros((H, W), bool)
    thr = 0.6  # mm depth jump
    for dy, dx in ((0, 1), (1, 0)):
        a = zz[: H - dy, : W - dx]
        b = zz[dy:, dx:]
        na = nb[: H - dy, : W - dx]
        nbb = nb[dy:, dx:]
        jump = (np.abs(a - b) > thr) | ((na * nbb).sum(-1) < 0.85)
        jump &= filled[: H - dy, : W - dx] | filled[dy:, dx:]
        edge[: H - dy, : W - dx] |= jump
    img = np.empty((H, W, 3))
    img[:] = bg
    img[filled] = cb[filled]
    img[edge] = img[edge] * 0.35
    im = Image.fromarray(img.astype(np.uint8)).resize((size[0], size[1]), Image.LANCZOS)
    if title:
        dr = ImageDraw.Draw(im)
        try:
            font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 22)
        except OSError:
            font = ImageFont.load_default()
        dr.text((16, 12), title, fill=(20, 20, 20), font=font)
    im.save(out_path)
    return scale / ss
