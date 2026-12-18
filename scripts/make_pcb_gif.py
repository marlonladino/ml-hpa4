#!/usr/bin/env python3
"""Rotating 3D view of the board for the README -> docs/images/pcb_3d.gif

kicad-cli renders one full turn about the vertical axis (both sides are visible); Pillow crops and joins the frames.
Run: .venv/bin/python scripts/make_pcb_gif.py
"""
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
KC = Path.home() / "Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
OUT = ROOT / "docs" / "images" / "pcb_3d.gif"
FRAMES, MS, TILT, WIDTH, BG = 72, 100, -25, 800, (244, 245, 247)


def frame(i, d):
    p = Path(d) / f"{i:03d}.png"
    subprocess.run([KC, "pcb", "render", "-o", p, "-w", "2000", "-h", "2000", "--quality", "basic", "--perspective",
                    "--background", "transparent", "--use-board-stackup-colors", "--zoom", "0.8",
                    "--rotate", f"{TILT},{i * 360 / FRAMES:g},0", ROOT / "hw" / "hpa4.kicad_pcb"],
                   check=True, capture_output=True)
    return Image.open(p).convert("RGBA")


def main():
    with tempfile.TemporaryDirectory() as d, ThreadPoolExecutor(4) as ex:
        ims = list(ex.map(lambda i: frame(i, d), range(FRAMES)))
    boxes = [im.getchannel("A").point(lambda a: 255 * (a > 8)).getbbox() for im in ims]
    W, H = ims[0].size
    if any(b[0] < 2 or b[1] < 2 or b[2] > W - 2 or b[3] > H - 2 for b in boxes):
        raise SystemExit("make_pcb_gif: the board leaves the picture, lower --zoom")
    m = 25
    box = (max(0, min(b[0] for b in boxes) - m), max(0, min(b[1] for b in boxes) - m),
           min(W, max(b[2] for b in boxes) + m), min(H, max(b[3] for b in boxes) + m))
    size = (WIDTH, round(WIDTH * (box[3] - box[1]) / (box[2] - box[0])))
    rgb = []
    for im in ims:
        bg = Image.new("RGBA", im.size, BG + (255,))
        rgb.append(Image.alpha_composite(bg, im).convert("RGB").crop(box).resize(size, Image.LANCZOS))
    # one shared palette (no flicker), taken from frames all round the turn
    n = 8
    strip = Image.new("RGB", (size[0], size[1] * n))
    for k in range(n):
        strip.paste(rgb[k * FRAMES // n], (0, k * size[1]))
    pal = strip.quantize(128, method=Image.Quantize.MEDIANCUT)
    q = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in rgb]
    q[0].save(OUT, save_all=True, append_images=q[1:], duration=MS, loop=0, optimize=True)
    print(f"{OUT.relative_to(ROOT)}: {FRAMES} frames, {size[0]} x {size[1]}, {OUT.stat().st_size / 1e6:.1f} MB; "
          f"ink box {min(b[0] for b in boxes)}..{max(b[2] for b in boxes)} of {W}")


if __name__ == "__main__":
    main()
