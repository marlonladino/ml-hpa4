"""Debug viewer for the scripted router (venv Python + PIL): draws pads (with ref.num/net labels), routed tracks and
vias of a region of the board into a PNG. Frame: interface.yaml (X right, Y to the rear).
Usage: .venv/bin/python scripts/route_view.py x0 y0 x1 y1 out.png [route.json] [px_per_mm]"""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
COL = {"F": (210, 50, 50), "B": (50, 90, 230), "In1": (60, 160, 60), "In2": (200, 140, 30)}


def draw(region, out, route=None, s=40, geom=None, labels=True, layers=("F", "B")):
    x0, y0, x1, y1 = region
    g = json.load(open(geom or os.path.join(ROOT, "out", "pcb", "route", "geom.json")))
    W, H = int((x1 - x0) * s), int((y1 - y0) * s)
    im = Image.new("RGB", (W, H), (20, 20, 20))
    d = ImageDraw.Draw(im, "RGBA")
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", max(9, int(s * 0.22)))
    except Exception:
        font = ImageFont.load_default()

    def P(p):
        return ((p[0] - x0) * s, (y1 - p[1]) * s)

    for p in g["pads"]:
        for L in layers:
            for poly in p["poly"].get(L, []):
                c = COL[L] + (110 if L == "B" else 150,)
                d.polygon([P(q) for q in poly], fill=c)
        if p["drill"]:
            r = p["drill"] / 2 * s
            cx, cy = P(p["pos"])
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(0, 0, 0))
    if route:
        rt = json.load(open(route)) if isinstance(route, str) else route
        for t in rt.get("tracks", []):
            if t["layer"] not in layers:
                continue
            c = COL[t["layer"]] + (230,)
            d.line([P(t["a"]), P(t["b"])], fill=c, width=max(1, int(t["w"] * s)))
        for v in rt.get("vias", []):
            cx, cy = P(v["pos"])
            r = v.get("d", 0.6) / 2 * s
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(230, 230, 230, 220))
            r2 = v.get("drill", 0.3) / 2 * s
            d.ellipse([cx - r2, cy - r2, cx + r2, cy + r2], fill=(0, 0, 0))
    if labels:
        for p in g["pads"]:
            x, y = p["pos"]
            if x0 <= x <= x1 and y0 <= y <= y1 and p["num"]:
                net = p["net"].split("/")[-1][:12]
                d.text(P(p["pos"]), f'{p["ref"]}.{p["num"]}\n{net}', fill=(255, 255, 255), font=font, anchor="mm")
    im.save(out)


if __name__ == "__main__":
    a = sys.argv
    reg = tuple(float(v) for v in a[1:5])
    draw(reg, a[5], a[6] if len(a) > 6 and a[6] != "-" else None, float(a[7]) if len(a) > 7 else 40)
