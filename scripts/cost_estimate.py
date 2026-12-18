#!/usr/bin/env python3
"""Order cost estimate for 5 and 20 ML-HPA4 units (Phase 5, N19). -> out/fab/cost_estimate.md / .json

Inputs: parts/stock_check.json (live price ladders from scripts/stock_check.py), out/fab/work/assembly_summary.json
and out/fab/work/board.json (SMT joint count). Fee table: JLCPCB "PCB Assembly Price" help page
(https://jlcpcb.com/help/article/pcb-assembly-price, last updated 2026-10-22, read 2026-12-15).
The bare-board prices are ASSUMPTIONS (JLC's quote tool is interactive; replace them with the cart quote).
"""
import csv
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
FAB = ROOT / "out/fab"

# --- assumptions (USD); change here, the tables follow
PCB_BARE = {5: 55.0, 20: 120.0}     # 4 layers 150 x 94, 1.6 mm, JLC04161H-3313 impedance, ENIG, tented: ASSUMPTION
SPACER_PCB = {5: 6.0, 20: 10.0}     # 7 x 7.5 mm 1.0 mm FR4 bare board, 30 / 100 pcs: ASSUMPTION
SHIPPING = {5: 25.0, 20: 35.0}      # DHL/economy to the user, one parcel: ASSUMPTION
ATTRITION = 0.03                    # extra parts JLC books for loss (it charges them); 3 % ASSUMPTION
FEES = {   # JLC help page above
    "Economic": {"setup": 8.18, "stencil": 1.53, "joint": 0.0016, "feeder_ext": 3.07, "feeder_basic": 0.0, "handling": 0.0},
    "Standard": {"setup": 25.56, "stencil": 8.21, "joint": 0.0016, "feeder_ext": 1.53, "feeder_basic": 1.53, "handling": 14.93},
}
CONFIRM_PLACEMENT = 0.45


def ladder_price(rec, units):
    # stock_check stored the price at the needed quantity for 5 and 20 units
    k = "need5" if units == 5 else "need20"
    if rec["source"].startswith("JLC"):
        return rec[f"jlc_price_{k}"]
    return rec[f"lcsc_price_{k}"]


def main():
    stock = {r["lcsc"]: r for r in json.loads((ROOT / "parts/stock_check.json").read_text())}
    summ = json.loads((FAB / "work/assembly_summary.json").read_text())
    board = json.loads((FAB / "work/board.json").read_text())
    jlc_refs = {r["Designator"] for r in csv.DictReader((FAB / "hpa4_revB_cpl_jlc.csv").open())}
    # numbered pads of the JLC parts: SMD (attr 1) plus the USB-C shell tabs (PTH, attr 0, reflowed); paste-only
    # windows have no number
    joints = sum(1 for f in board["footprints"] if f["ref"] in jlc_refs for p in f["pads"] if p["num"] and p["attr"] in (0, 1))
    n_ext = summ["jlc_extended_lines"]
    n_basic = summ["jlc_basic_lines"]
    out = {"joints_per_board": joints, "extended_lines": n_ext, "basic_lines": n_basic, "units": {}}
    for units in (5, 20):
        parts_jlc = parts_hand = 0.0
        lines = []
        for ln in summ["jlc_lines_detail"]:
            rec = stock[ln["lcsc"]]
            q = ln["qty"] * units
            qb = q + max(1, round(q * ATTRITION)) if q * ATTRITION >= 0.5 else q
            p = ladder_price(rec, units)
            parts_jlc += qb * p
            lines.append((ln["lcsc"], ln["comment"], q, p, qb * p))
        for ln in summ["hand_lines"]:
            rec = stock[ln["lcsc"]]
            q = ln["qty"] * units + (1 if units == 5 else 2)   # one or two spares per line
            p = ladder_price(rec, units)
            parts_hand += q * p
            lines.append((ln["lcsc"], ln["mpn"], q, p, q * p))
        pcba = {}
        for kind, f in FEES.items():
            pcba[kind] = (f["setup"] + f["stencil"] + f["joint"] * joints * units + f["feeder_ext"] * n_ext
                          + f["feeder_basic"] * n_basic + f["handling"] + CONFIRM_PLACEMENT)
        tot_econ = PCB_BARE[units] + pcba["Economic"] + parts_jlc + parts_hand + SPACER_PCB[units] + SHIPPING[units]
        tot_std = PCB_BARE[units] + pcba["Standard"] + parts_jlc + parts_hand + SPACER_PCB[units] + SHIPPING[units]
        out["units"][units] = {"pcb_bare": PCB_BARE[units], "pcba_fees": pcba, "parts_jlc": round(parts_jlc, 2),
                               "parts_hand_lcsc": round(parts_hand, 2), "spacer_pcb": SPACER_PCB[units],
                               "shipping": SHIPPING[units], "total_economic": round(tot_econ, 2),
                               "total_standard": round(tot_std, 2), "per_unit_economic": round(tot_econ / units, 2),
                               "per_unit_standard": round(tot_std / units, 2),
                               "top_lines": sorted(lines, key=lambda t: -t[4])[:8]}
    (FAB / "cost_estimate.json").write_text(json.dumps(out, indent=1))
    u5, u20 = out["units"][5], out["units"][20]
    md = ["# Cost estimate (scripts/cost_estimate.py)", "",
          f"SMT joints per board (JLC parts): {joints}; JLC BOM lines: {n_basic} Basic + {n_ext} Extended.", "",
          "| item | 5 units | 20 units | source |", "|---|---|---|---|",
          f"| bare main PCB (4 L, 150 x 94, JLC04161H-3313, ENIG) | {u5['pcb_bare']:.2f} | {u20['pcb_bare']:.2f} | ASSUMPTION: replace with the JLC cart quote |",
          f"| PCBA fees, Economic (setup, stencil, joints, {n_ext} extended feeders, placement confirm) | {u5['pcba_fees']['Economic']:.2f} | {u20['pcba_fees']['Economic']:.2f} | JLC fee page |",
          f"| PCBA fees, Standard (alternative) | {u5['pcba_fees']['Standard']:.2f} | {u20['pcba_fees']['Standard']:.2f} | JLC fee page |",
          f"| JLC-assembled parts (JLC price ladder at the order quantity, +3 % attrition) | {u5['parts_jlc']:.2f} | {u20['parts_jlc']:.2f} | parts/stock_check.json (live) |",
          f"| hand-assembly parts at LCSC (jacks, toggles, pots, + spares) | {u5['parts_hand_lcsc']:.2f} | {u20['parts_hand_lcsc']:.2f} | parts/stock_check.json (live) |",
          f"| pot spacer bare board (30 / 100 pcs) | {u5['spacer_pcb']:.2f} | {u20['spacer_pcb']:.2f} | ASSUMPTION |",
          f"| shipping | {u5['shipping']:.2f} | {u20['shipping']:.2f} | ASSUMPTION |",
          f"| **total, Economic PCBA** | **{u5['total_economic']:.2f}** | **{u20['total_economic']:.2f}** | |",
          f"| per unit, Economic | {u5['per_unit_economic']:.2f} | {u20['per_unit_economic']:.2f} | |",
          f"| total, Standard PCBA | {u5['total_standard']:.2f} | {u20['total_standard']:.2f} | |", "",
          "Not included: enclosure print, knobs, screws/inserts, customs/VAT, JLC coupons. Largest part costs (5 units):", ""]
    for lc, name, q, p, t in u5["top_lines"]:
        md.append(f"- {lc} {name}: {q} x {p} = {t:.2f}")
    (FAB / "cost_estimate.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
