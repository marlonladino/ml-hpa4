#!/usr/bin/env python3
"""Summarise imported footprints so each land pattern can be checked against its datasheet.

Usage: fp_report.py [hw/libs/lcsc/lcsc.pretty] [--json out.json]
For every .kicad_mod: pad count, smallest centre-to-centre pitch between same-size pads,
row span (outer pad-centre distance), pad sizes, exposed-pad size, drill sizes (THT).
"""
import argparse
import itertools
import json
import math
import pathlib
import re

PAD = re.compile(r'\(pad\s+"?([^"\s]*)"?\s+(smd|thru_hole|np_thru_hole)\s+(\w+)\s*\(at\s+([-\d.]+)\s+([-\d.]+)(?:\s+[-\d.]+)?\)'
                 r'\s*\(size\s+([-\d.]+)\s+([-\d.]+)\)(?:\s*\(drill\s+(?:oval\s+)?([-\d.]+)(?:\s+([-\d.]+))?)?')


def summarise(path):
    pads = [dict(num=m[1], kind=m[2], shape=m[3], x=float(m[4]), y=float(m[5]), w=float(m[6]), h=float(m[7]),
                 drill=float(m[8]) if m[8] else None) for m in PAD.finditer(path.read_text())]
    sizes = {}
    for p in pads:
        sizes.setdefault((round(min(p["w"], p["h"]), 3), round(max(p["w"], p["h"]), 3)), []).append(p)
    groups = []
    for (a, b), ps in sorted(sizes.items(), key=lambda kv: -len(kv[1])):
        pitch = min((math.dist((p["x"], p["y"]), (q["x"], q["y"])) for p, q in itertools.combinations(ps, 2)),
                    default=None)
        xs, ys = [p["x"] for p in ps], [p["y"] for p in ps]
        groups.append(dict(size=f"{a:.3f}x{b:.3f}", n=len(ps), pads=",".join(sorted({p['num'] for p in ps})),
                           pitch=round(pitch, 3) if pitch else None,
                           span_x=round(max(xs) - min(xs), 3), span_y=round(max(ys) - min(ys), 3),
                           drill=sorted({p["drill"] for p in ps if p["drill"]})))
    return dict(footprint=path.stem, pads=len(pads), groups=groups)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("lib", nargs="?", default="hw/libs/lcsc/lcsc.pretty")
    ap.add_argument("--json")
    a = ap.parse_args()
    out = [summarise(p) for p in sorted(pathlib.Path(a.lib).glob("*.kicad_mod"))]
    for f in out:
        print(f"\n{f['footprint']}  ({f['pads']} pads)")
        for g in f["groups"]:
            print(f"   {g['n']:>2} x {g['size']} mm  pitch={g['pitch']}  span x={g['span_x']} y={g['span_y']}"
                  f"  drill={g['drill'] or '-'}  pads[{g['pads'][:40]}]")
    if a.json:
        json.dump(out, open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
