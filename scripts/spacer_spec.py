#!/usr/bin/env python3
"""Pot-spacer geometry from mech/interface.yaml (front_panel.parts.pot.spacer), checked against the pot pads of the
routed board (out/fab/work/board.json). Writes out/fab/work/spacer.json for scripts/make_spacer_pcb.py.

Checks (exit 1): every one of the 6 spacer holes sits on a pot pin pad of every RV (0.02 mm), the hole is larger
than the pad drill, and every pot pin pad of every RV has a spacer hole (the 2 unpopulated switch holes SW*
lie outside the spacer outline).
"""
import json
import math
import pathlib
import re
import sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent


def main():
    y = yaml.safe_load((ROOT / "mech/interface.yaml").read_text())
    pot = y["front_panel"]["parts"]["pot"]
    sp = pot["spacer"]
    m = re.match(r"\s*(\d+) x Ø([\d.]+) at X_axis ([-+\d. /]+), Y ([\d.]+) and ([\d.]+)", sp["holes"])
    n, d = int(m[1]), float(m[2])
    xs = [float(v) for v in m[3].replace("+", "").split("/")]
    ys = [float(m[4]), float(m[5])]
    holes = [[x, yy] for yy in ys for x in xs]
    assert len(holes) == n, (holes, n)
    spec = {"x": sp["outline"]["X"], "y": sp["outline"]["Y"], "holes": holes, "hole_d": d,
            "thickness": float(sp["thickness"]), "source": "mech/interface.yaml front_panel.parts.pot.spacer"}
    board = json.loads((ROOT / "out/fab/work/board.json").read_text())
    errs = []
    for ref, ax in zip(pot["refs"], pot["X_axis"]):
        fp = [f for f in board["footprints"] if f["ref"] == ref][0]
        pins = []
        for p in fp["pads"]:
            if not p["num"] or p["drill"][0] <= 0:
                continue
            # footprint frame (unflipped) -> board: mirror x for a bottom part, then rotate
            qx = -p["x"] if fp["side"] == "bottom" else p["x"]
            a = math.radians(fp["rot"])
            bx = fp["x"] + qx * math.cos(a) + p["y"] * math.sin(a)
            by = fp["y"] - qx * math.sin(a) + p["y"] * math.cos(a)
            X, Y = bx - 100 - ax, 200 - by
            inside = spec["x"][0] < X < spec["x"][1] and spec["y"][0] < Y < spec["y"][1]
            pins.append((p["num"], X, Y, p["drill"][0], inside))
        for hx, hy in holes:
            hit = [q for q in pins if math.hypot(q[1] - hx, q[2] - hy) < 0.02]
            if not hit:
                errs.append(f"{ref}: spacer hole ({hx}, {hy}) has no pot pad under it")
            elif hit[0][3] >= d:
                errs.append(f"{ref}: spacer hole d {d} <= pad drill {hit[0][3]}")
        for q in pins:
            if q[4] and not any(math.hypot(q[1] - hx, q[2] - hy) < 0.02 for hx, hy in holes):
                errs.append(f"{ref}: pad {q[0]} at ({q[1]:.2f}, {q[2]:.2f}) inside the spacer outline has no hole")
        spec.setdefault("checked", []).append({"ref": ref, "pins_in_outline": sum(1 for q in pins if q[4]),
                                               "pins_total": len(pins)})
    out = ROOT / "out/fab/work/spacer.json"
    out.write_text(json.dumps(spec, indent=1))
    if errs:
        print("spacer_spec: FAIL\n  " + "\n  ".join(errs))
        return 1
    print(f"spacer_spec: PASS ({n} holes d {d}, outline {spec['x']} x {spec['y']}, matches the pot pads of "
          f"{', '.join(pot['refs'])})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
