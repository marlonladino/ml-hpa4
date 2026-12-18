#!/usr/bin/env python3
"""Verify the JLCPCB CPL rotation (and centre) offset of every assembled footprint against the part's own
JLC/EasyEDA footprint (source: JLCEDA/EasyEDA Official Library, https://lceda.cn/ , https://easyeda.com).

JLC places the EasyEDA footprint of the LCSC part at (Mid X, Mid Y) turned by Rotation. So for each
(KiCad footprint, LCSC part) pair on the board:
  K = KiCad pad centres in the footprint frame (from out/fab/work/board.json, the board itself)
  E = EasyEDA pad centres relative to the EasyEDA footprint origin (easyeda2kicad's API client)
Find phi in {0, 90, 180, 270} and d with  E ~= R(phi) K + d, matching pads by NUMBER (so pin 1 and polarity
count, not only the outline). Then
  JLC rotation = KiCad rotation - phi        -> table offset = -phi (mod 360)
  JLC centre   = KiCad origin + R(rot) q,  q = -R(-phi) d   (q = where the EasyEDA origin sits in the KiCad frame)
R(a) is a counter-clockwise rotation as shown on screen, in KiCad's y-down coordinates.

  .venv/bin/python scripts/jlc_rotation_verify.py [--refresh]
    reads  out/fab/work/board.json, scripts/jlc_rotations.csv
    caches out/fab/work/easyeda/<LCSC>.json (pad centres only)
    writes out/fab/rotation_verify.md / .json
    exit 1 if a measured offset differs from scripts/jlc_rotations.csv, a pad-number match is ambiguous
    (residual > RES_MAX or next rotation < MARGIN_MIN worse) or a centre offset > 0.05 mm is not in the table.
"""
import csv
import json
import math
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORK = ROOT / "out/fab/work"
CACHE = WORK / "easyeda"
U = 0.254  # EasyEDA unit = 10 mil
RES_MAX = 0.35     # mm: land patterns differ (toe length), but every pad centre must stay within this
MARGIN_MIN = 0.3   # mm: the next-best rotation must fit at least this much worse (pin 1 is unambiguous)


def rot(p, a):
    r = math.radians(a)
    x, y = p
    return (x * math.cos(r) + y * math.sin(r), -x * math.sin(r) + y * math.cos(r))


def easyeda_pads(lcsc, refresh=False):
    CACHE.mkdir(parents=True, exist_ok=True)
    c = CACHE / f"{lcsc}.json"
    if c.exists() and not refresh:
        return json.loads(c.read_text())
    import time
    from easyeda2kicad.easyeda.easyeda_api import EasyedaApi
    for attempt in range(6):   # the API answers 403 when asked too fast: back off and retry
        d = EasyedaApi().get_cad_data_of_component(lcsc_id=lcsc) or {}
        if "packageDetail" in d:
            break
        time.sleep(5 * (attempt + 1))
    else:
        raise SystemExit(f"EasyEDA API: no footprint for {lcsc}")
    pk = d["packageDetail"]
    hx, hy = float(pk["dataStr"]["head"]["x"]), float(pk["dataStr"]["head"]["y"])
    pads = []
    for s in pk["dataStr"]["shape"]:
        if not s.startswith("PAD~"):
            continue
        f = s.split("~")
        pads.append({"num": f[8], "x": round((float(f[2]) - hx) * U, 4), "y": round((float(f[3]) - hy) * U, 4),
                     "w": round(float(f[4]) * U, 4), "h": round(float(f[5]) * U, 4), "layer": f[6],
                     "hole_r": round(float(f[9] or 0) * U, 4)})
    out = {"lcsc": lcsc, "package": pk["title"], "pads": pads,
           "source": "JLCEDA/EasyEDA Official Library via easyeda2kicad EasyedaApi"}
    c.write_text(json.dumps(out, indent=1))
    return out


# EasyEDA pad names that differ from the KiCad ones (checked by eye against both footprints):
#   USB-C HRO TYPE-C-31-M-12 (C165948): EasyEDA merges the stacked GND/VBUS pads ("A1B12" = KiCad A1 + B12,
#   "A4B9" = A4 + B9, ...) and numbers the 4 shell tabs 1-4 (KiCad: all "SH").
PAD_ALIAS = {"C165948": {"1": ["SH"], "2": ["SH"], "3": ["SH"], "4": ["SH"]}}


def alias(lcsc, num):
    if not num:
        return []
    if num in PAD_ALIAS.get(lcsc, {}):
        return PAD_ALIAS[lcsc][num]
    m = re.fullmatch(r"([AB]\d+)([AB]\d+)", num)
    return [m[1], m[2]] if m else [num]


def fit(K, E):
    """K, E: {num: [(x, y), ...]}. For phi in 0/90/180/270: d = centre of the bounding box of the matched EasyEDA
    pads minus that of the rotated KiCad pads (a mean would be biased by land patterns with different toe
    positions on sides with different pad counts, e.g. SOT-23, SC-70-5); residual = worst distance from an EasyEDA
    pad to the nearest same-number KiCad pad. Return the list sorted by residual: [(res, phi, d, n_common)]."""
    common = sorted(set(K) & set(E))
    res_all = []
    for phi in (0, 90, 180, 270):
        RK = {n: [rot(p, phi) for p in K[n]] for n in common}
        ek = [p for n in common for p in E[n]]
        kk = [p for n in common for p in RK[n]]
        ecx = (min(p[0] for p in ek) + max(p[0] for p in ek)) / 2
        ecy = (min(p[1] for p in ek) + max(p[1] for p in ek)) / 2
        kcx = (min(p[0] for p in kk) + max(p[0] for p in kk)) / 2
        kcy = (min(p[1] for p in kk) + max(p[1] for p in kk)) / 2
        dx, dy = ecx - kcx, ecy - kcy
        res = 0.0
        for n in common:
            for e in E[n]:
                res = max(res, min(math.hypot(e[0] - k[0] - dx, e[1] - k[1] - dy) for k in RK[n]))
        res_all.append((res, phi, (dx, dy), len(common)))
    return sorted(res_all)


def main():
    refresh = "--refresh" in sys.argv
    board = json.loads((WORK / "board.json").read_text())
    table = {(r["footprint"], r["lcsc"]): r for r in csv.DictReader((ROOT / "scripts/jlc_rotations.csv").open())}
    pairs = {}
    for f in board["footprints"]:
        lc = f["fields"].get("LCSC Part #", "")
        if f["exclude_from_pos"] or not lc.startswith("C") or f["side"] != "top" or not f["smd"]:
            continue
        pairs.setdefault((f["fpid"], lc), f)
    rows, fails = [], []
    for (fpid, lc), f in sorted(pairs.items()):
        K = {}
        for p in f["pads"]:
            if p["num"]:
                K.setdefault(p["num"], []).append((p["x"], p["y"]))
        e = easyeda_pads(lc, refresh)
        E = {}
        for p in e["pads"]:
            for num in alias(lc, p["num"]):
                E.setdefault(num, []).append((p["x"], p["y"]))
        ranked = fit(K, E)
        res, phi, d, n = ranked[0]
        margin = ranked[1][0] - res
        off = (-phi) % 360
        q = rot((-d[0], -d[1]), -phi)
        q = (round(q[0], 3) + 0.0, round(q[1], 3) + 0.0)
        t = table.get((fpid, lc)) or table.get((fpid, "*"))
        status = "ok"
        if t is None:
            status = "NOT IN TABLE"
        else:
            if int(float(t["rot_offset"])) % 360 != off:
                # 2-pad symmetric parts: 0 and 180 are physically the same only for non-polarised parts
                status = f"MISMATCH table {t['rot_offset']}"
            if abs(float(t["dx"]) - q[0]) > 0.05 or abs(float(t["dy"]) - q[1]) > 0.05:
                status += f"; CENTRE table ({t['dx']}, {t['dy']})"
        if res > RES_MAX or margin < MARGIN_MIN:
            status += f"; ambiguous fit: residual {res:.3f} mm, next rotation only {margin:.3f} mm worse"
        if n < len(K) or n < 2:
            status += f"; only {n} common pad numbers (KiCad {sorted(K)}, EasyEDA {sorted(E)})"
        if status != "ok":
            fails.append(f"{fpid} {lc}: {status}")
        p1k = K.get("1", [[None]])[0] if "1" in K else None
        p1e = E.get("1", [[None]])[0] if "1" in E else None
        rows.append({"footprint": fpid, "lcsc": lc, "easyeda_package": e["package"], "pads_kicad": len(f["pads"]),
                     "common_numbers": n, "phi": phi, "offset": off, "centre_q": q, "residual_mm": round(res, 4),
                     "next_best": [ranked[1][1], round(ranked[1][0], 3)],
                     "pin1_kicad": p1k, "pin1_easyeda": p1e, "status": status})
    (ROOT / "out/fab/rotation_verify.json").write_text(json.dumps(rows, indent=1))
    md = ["# JLC CPL rotation verification (generated by scripts/jlc_rotation_verify.py)", "",
          "Pad centres of the KiCad footprint on the board vs the LCSC part's JLC/EasyEDA footprint",
          "(source: JLCEDA/EasyEDA Official Library, https://lceda.cn/ , https://easyeda.com; fetched with easyeda2kicad).",
          "Pads are matched by pad number, so pin 1 / polarity is part of the fit. offset = JLC rotation - KiCad rotation;",
          "q = EasyEDA origin in the KiCad footprint frame (mm, y down). residual = worst pad-centre error after the fit.", "",
          "| KiCad footprint | LCSC | EasyEDA package | pin 1 KiCad (x, y) | pin 1 EasyEDA (x, y) | offset | q (mm) | residual | next-best rot (residual) | status |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        md.append(f"| {r['footprint']} | {r['lcsc']} | {r['easyeda_package']} | {r['pin1_kicad']} | {r['pin1_easyeda']} | "
                  f"{r['offset']} | {r['centre_q']} | {r['residual_mm']} | {r['next_best'][0]} ({r['next_best'][1]}) | {r['status']} |")
    md += ["", f"Result: {'PASS' if not fails else 'FAIL'} ({len(rows)} footprint/part pairs)"]
    (ROOT / "out/fab/rotation_verify.md").write_text("\n".join(md) + "\n")
    for r in rows:
        print(f"{r['footprint']:62s} {r['lcsc']:10s} phi {r['phi']:3d} off {r['offset']:3d} q {r['centre_q']} "
              f"res {r['residual_mm']:.3f} next {r['next_best']} n {r['common_numbers']} {r['status']}")
    if fails:
        print("jlc_rotation_verify: FAIL")
        for x in fails:
            print("  " + x)
        return 1
    print(f"jlc_rotation_verify: PASS ({len(rows)} pairs)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
