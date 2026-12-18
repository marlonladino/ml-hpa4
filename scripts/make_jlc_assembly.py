#!/usr/bin/env python3
"""JLCPCB assembly files from the board (out/fab/work/board.json) and parts/bom_master.csv.

  .venv/bin/python scripts/make_jlc_assembly.py <kicad-cli pos csv>
    -> out/fab/hpa4_revB_bom_jlc.csv      Comment, Designator, Footprint, LCSC Part #   (JLC-assembled parts only)
       out/fab/hpa4_revB_cpl_jlc.csv      Designator, Mid X, Mid Y, Layer, Rotation      (mm, aux origin (100, 200))
       out/fab/hpa4_revB_hand_assembly.csv  THT panel parts soldered by hand after PCBA (front-row order N19)
       out/fab/work/assembly_summary.json   counts for ORDER_NOTES.md
    exit 1 on any cross-check failure.

Split (documented in out/fab/ORDER_NOTES.md):
  JLC PCBA, top side: every top-side SMD footprint with an LCSC number (USB-C J1/J2 and LED D3 included).
  Hand assembly:      every THT footprint with an LCSC number: jacks J501-J801, toggles SW601-SW801 (top),
                      pots RV501-RV801 (bottom, on the 1.0 mm FR4 spacers).
  Not in any list:    test points (TP*, exclude_from_bom) and mounting holes (H1-H4, exclude_from_pos/bom).

CPL: Mid X = x - 100, Mid Y = 200 - y (interface.yaml kicad_mapping: board front-left corner = (0, 0), Y to the rear),
plus the per-footprint centre correction R(rot) q and rotation offset of scripts/jlc_rotations.csv (verified by
scripts/jlc_rotation_verify.py against each part's JLC/EasyEDA footprint).
Cross-checks: board LCSC field == bom_master LCSC for every ref; every bom_master ref is placed exactly once in
JLC or hand lists; footprint == bom_master footprint; CPL designators == BOM designators; the uncorrected CPL
position/rotation == kicad-cli's own position file (drill origin) to 0.001 mm / 0.01 deg.
"""
import csv
import json
import math
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "out/fab"
AUX = (100.0, 200.0)


def natkey(r):
    m = re.match(r"([A-Za-z]+)(\d+)", r)
    return (m[1], int(m[2])) if m else (r, 0)


def rot(p, a):
    r = math.radians(a)
    x, y = p
    return (x * math.cos(r) + y * math.sin(r), -x * math.sin(r) + y * math.cos(r))


def main():
    pos_csv = sys.argv[1]
    errs = []
    board = json.loads((OUT / "work/board.json").read_text())
    if [round(v, 3) for v in board["aux_origin"]] != list(AUX):
        errs.append(f"aux origin {board['aux_origin']} != {AUX}")
    bom = list(csv.DictReader((ROOT / "parts/bom_master.csv").open()))
    ref2line = {}
    for ln in bom:
        for r in ln["ref"].split():
            ref2line[r] = ln
    table = {(r["footprint"], r["lcsc"]): r for r in csv.DictReader((ROOT / "scripts/jlc_rotations.csv").open())}
    kpos = {}
    for r in csv.DictReader(open(pos_csv)):
        kpos[r["Ref"]] = (float(r["PosX"]), float(r["PosY"]), float(r["Rot"]), r["Side"])

    jlc, hand, skipped = [], [], []
    for f in board["footprints"]:
        ref, lc = f["ref"], f["fields"].get("LCSC Part #", "")
        if f["dnp"] or f["exclude_from_bom"] or not re.fullmatch(r"C\d+", lc):
            skipped.append(ref)
            continue
        ln = ref2line.get(ref)
        if ln is None:
            errs.append(f"{ref}: on the board with LCSC {lc} but not in bom_master.csv")
            continue
        if ln["lcsc"] != lc:
            errs.append(f"{ref}: board LCSC {lc} != bom_master {ln['lcsc']}")
        if ln["footprint"] != f["fpid"]:
            errs.append(f"{ref}: board footprint {f['fpid']} != bom_master {ln['footprint']}")
        if f["tht"]:
            hand.append((f, ln))
        elif f["smd"] and f["side"] == "top" and not f["exclude_from_pos"]:
            jlc.append((f, ln))
        else:
            errs.append(f"{ref}: neither top SMD nor THT ({f['side']}, smd={f['smd']}, tht={f['tht']})")
    placed = {f["ref"] for f, _ in jlc + hand}
    for r in ref2line:
        if r not in placed:
            errs.append(f"{r}: in bom_master.csv but not assembled by either list")

    # ---- CPL
    cpl, offsets_used = [], {}
    for f, ln in sorted(jlc, key=lambda t: natkey(t[0]["ref"])):
        t = table.get((f["fpid"], ln["lcsc"])) or table.get((f["fpid"], "*"))
        if t is None:
            errs.append(f"{f['ref']}: footprint {f['fpid']} has no row in scripts/jlc_rotations.csv")
            continue
        off, q = float(t["rot_offset"]), (float(t["dx"]), float(t["dy"]))
        offsets_used[(f["fpid"], t["lcsc"])] = offsets_used.get((f["fpid"], t["lcsc"]), 0) + 1
        x0, y0 = f["x"] - AUX[0], AUX[1] - f["y"]
        k = kpos.get(f["ref"])
        if k is None:
            errs.append(f"{f['ref']}: missing from kicad-cli position file")
        else:
            dr = (k[2] - f["rot"] + 180) % 360 - 180
            if abs(k[0] - x0) > 0.001 or abs(k[1] - y0) > 0.001 or abs(dr) > 0.01 or k[3] != "top":
                errs.append(f"{f['ref']}: kicad-cli pos {k} != board ({x0:.4f}, {y0:.4f}, {f['rot']})")
        dq = rot(q, f["rot"])          # y-down board offset of the JLC centre
        mx, my = x0 + dq[0], y0 - dq[1]
        r = (f["rot"] + off) % 360
        cpl.append([f["ref"], f"{mx:.4f}", f"{my:.4f}", "Top", f"{r:g}"])
    with (OUT / "hpa4_revB_cpl_jlc.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        w.writerows(cpl)

    # ---- BOM (grouped per LCSC number)
    groups = {}
    for f, ln in jlc:
        groups.setdefault(ln["lcsc"], {"refs": [], "ln": ln})["refs"].append(f["ref"])
    rows = []
    for lc, g in groups.items():
        ln = g["ln"]
        refs = sorted(g["refs"], key=natkey)
        rows.append([ln["value"], ",".join(refs), ln["package"], lc, ln["jlc_type"], len(refs)])
    rows.sort(key=lambda r: natkey(r[1].split(",")[0]))
    with (OUT / "hpa4_revB_bom_jlc.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for r in rows:
            w.writerow(r[:4])

    # ---- hand assembly list
    hrows = []
    hg = {}
    for f, ln in hand:
        hg.setdefault(ln["lcsc"], {"refs": [], "ln": ln, "side": f["side"]})["refs"].append(f["ref"])
    step = {"C368502": "1 (pre-cut R/S pins to 2.1 mm below the seating plane, then solder: 0.5 +-0.1 mm below the board)", "C545196": "1 (with the jacks)",
            "C470545": "3 (bottom side, after the 1.0 mm FR4 spacer; solder on the top side)"}
    for lc, g in hg.items():
        ln = g["ln"]
        hrows.append([",".join(sorted(g["refs"], key=natkey)), ln["value"], ln["mfr"], ln["mpn"], lc, ln["footprint"],
                      g["side"], len(g["refs"]), step.get(lc, "")])
    hrows.sort(key=lambda r: natkey(r[0].split(",")[0]))
    with (OUT / "hpa4_revB_hand_assembly.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Designator", "Comment", "Manufacturer", "MPN", "LCSC Part #", "Footprint", "Side", "Qty per board",
                    "Assembly step"])
        w.writerows(hrows)

    # ---- BOM <-> CPL cross-check (re-read the written files)
    bom_refs = [d for r in csv.DictReader((OUT / "hpa4_revB_bom_jlc.csv").open()) for d in r["Designator"].split(",")]
    cpl_refs = [r["Designator"] for r in csv.DictReader((OUT / "hpa4_revB_cpl_jlc.csv").open())]
    if len(bom_refs) != len(set(bom_refs)):
        errs.append("duplicate designator in the JLC BOM")
    if len(cpl_refs) != len(set(cpl_refs)):
        errs.append("duplicate designator in the CPL")
    if set(bom_refs) != set(cpl_refs):
        errs.append(f"BOM vs CPL designators differ: only BOM {sorted(set(bom_refs) - set(cpl_refs))}, "
                    f"only CPL {sorted(set(cpl_refs) - set(bom_refs))}")

    ext = [r for r in rows if r[4] == "Extended"]
    summary = {"jlc_parts": len(jlc), "jlc_lines": len(rows), "jlc_extended_lines": len(ext),
               "jlc_basic_lines": len(rows) - len(ext),
               "jlc_lines_detail": [{"lcsc": r[3], "comment": r[0], "type": r[4], "qty": r[5]} for r in rows],
               "hand_parts": len(hand), "hand_lines": [{"refs": r[0], "mpn": r[3], "lcsc": r[4], "qty": r[7]} for r in hrows],
               "not_assembled": sorted(skipped, key=natkey),
               "rotation_rows_used": {f"{k[0]} [{k[1]}]": v for k, v in offsets_used.items()},
               "unique_footprints_jlc": sorted({f["fpid"] for f, _ in jlc})}
    (OUT / "work/assembly_summary.json").write_text(json.dumps(summary, indent=1))
    print(f"make_jlc_assembly: JLC {len(jlc)} parts in {len(rows)} lines ({len(ext)} Extended), "
          f"CPL {len(cpl)} rows, hand {len(hand)} parts, not assembled {len(skipped)} (TP/H)")
    if errs:
        print("make_jlc_assembly: FAIL")
        for e in errs:
            print("  " + e)
        return 1
    print("make_jlc_assembly: PASS (BOM == CPL designators, board == bom_master, kicad-cli pos agrees)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
