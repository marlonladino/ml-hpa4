#!/usr/bin/env python3
"""Phase 5 stock re-check of every parts/bom_master.csv line at LCSC and JLCPCB (parts-sourcing brief).

Sources (live, read-only GET/POST of public product data):
  LCSC     https://wmsc.lcsc.com/ftps/wm/product/detail?productCode=<C#>   (stockNumber, price ladder; the data of
           the product page https://www.lcsc.com/product-detail/<C#>.html)
  JLCPCB   https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList  (assembly stock,
           library type base/expand, assembly price ladder; the same data as jlcpcb.com/parts)
  jlcsearch https://jlcsearch.tscircuit.com/api/search?q=<C#>&limit=5&full=true  (cross-check only: its stock field
           is a cached copy, 'stock_checked_at' shows its age)

  .venv/bin/python scripts/stock_check.py            -> parts/stock_check.json, out/fab/stock_check.md
  .venv/bin/python scripts/stock_check.py --apply    -> also writes stock / unit_price_usd / CHECKED_UTC into the
                                                        ITEMS table of scripts/make_bom.py (then run make_bom.py)
Procurement source per line: the JLC-assembled (SMD) lines are drawn from JLCPCB's parts stock, so their rule
uses the JLC stock; the hand-assembled THT lines (package "THT": jacks, toggles, pots) are bought at LCSC, so
theirs uses the LCSC stock. bom_master 'stock' / 'unit_price_usd' (with --apply) = that source's stock and its
1-piece price.
Flags: source stock < 5 x need for 5 units (FAIL, exit 1), < 5 x need for 20 units (WARN), the other source
below the 5-unit rule (WARN, e.g. LCSC shows 0 while JLC holds stock), MPN mismatch (FAIL).
No part is changed by this script.
"""
import csv
import datetime as dt
import json
import pathlib
import re
import sys
import time

import requests

ROOT = pathlib.Path(__file__).resolve().parent.parent
UA = {"User-Agent": "Mozilla/5.0 (hpa4 bom check)", "Accept": "application/json"}


def lcsc(code):
    r = requests.get("https://wmsc.lcsc.com/ftps/wm/product/detail", params={"productCode": code}, headers=UA, timeout=30)
    r.raise_for_status()
    res = r.json()["result"]
    ladder = [(p["ladder"], p["usdPrice"]) for p in res.get("productPriceList") or []]
    return {"mpn": res["productModel"], "stock": int(res["stockNumber"]), "ladder": ladder,
            "package": res.get("encapStandard")}


def jlc(code):
    r = requests.post("https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList",
                      json={"keyword": code, "currentPage": 1, "pageSize": 5}, headers=UA, timeout=30)
    r.raise_for_status()
    for c in r.json()["data"]["componentPageInfo"]["list"] or []:
        if c.get("componentCode") == code or code in (c.get("lcscGoodsUrl") or ""):
            return {"stock": int(c.get("stockCount") or 0), "type": {"base": "Basic", "expand": "Extended"}.get(
                c.get("componentLibraryType"), c.get("componentLibraryType")),
                "preferred": bool(c.get("preferredComponentFlag")),
                "ladder": [(p["startNumber"], p["productPrice"]) for p in c.get("componentPrices") or []]}
    return None


def jlcsearch(code):
    try:
        r = requests.get("https://jlcsearch.tscircuit.com/api/search",
                         params={"q": code, "limit": 5, "full": "true"}, timeout=30)
        for c in r.json().get("components", []):
            if f"C{c['lcsc']}" == code:
                return {"stock": c.get("stock"), "price": c.get("price"), "checked": c.get("stock_checked_at"),
                        "basic": c.get("is_basic")}
    except Exception as e:  # noqa: BLE001  (cross-check only)
        return {"error": str(e)}
    return None


def price_at(ladder, n):
    p = None
    for q, v in sorted(ladder):
        if n >= q:
            p = v
    return p if p is not None else (sorted(ladder)[0][1] if ladder else None)


def main():
    apply = "--apply" in sys.argv
    rows = list(csv.DictReader((ROOT / "parts/bom_master.csv").open()))
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    out, fails, warns = [], [], []
    for r in rows:
        code, qty = r["lcsc"], int(r["qty"])
        for attempt in range(3):
            try:
                L, J = lcsc(code), jlc(code)
                break
            except Exception as e:  # noqa: BLE001
                if attempt == 2:
                    raise SystemExit(f"{code}: {e}")
                time.sleep(3)
        S = jlcsearch(code)
        need5, need20 = qty * 5, qty * 20
        rec = {"ref": r["ref"], "lcsc": code, "mpn_bom": r["mpn"], "mpn_lcsc": L["mpn"], "qty_per_board": qty,
               "lcsc_stock": L["stock"], "lcsc_price_1": price_at(L["ladder"], 1),
               "lcsc_price_need5": price_at(L["ladder"], need5), "lcsc_price_need20": price_at(L["ladder"], need20),
               "jlc_stock": J["stock"] if J else None, "jlc_type": J["type"] if J else None,
               "jlc_preferred": J["preferred"] if J else None,
               "jlc_price_need5": price_at(J["ladder"], need5) if J else None,
               "jlc_price_need20": price_at(J["ladder"], need20) if J else None,
               "bom_type": r["jlc_type"], "prev_stock": int(r["stock"]), "prev_price": float(r["unit_price_usd"]),
               "jlcsearch": S, "checked_utc": stamp, "flags": []}
        if L["mpn"].replace(",118", "") != r["mpn"].replace(",118", ""):
            rec["flags"].append(f"MPN at LCSC is {L['mpn']}")
            fails.append(f"{code}: MPN {L['mpn']} != BOM {r['mpn']}")
        hand = r["package"] == "THT"
        rec["source"] = "LCSC (hand assembly)" if hand else "JLC (PCBA)"
        rec["src_stock"] = L["stock"] if hand else rec["jlc_stock"]
        rec["src_price_1"] = rec["lcsc_price_1"] if hand else (price_at(J["ladder"], 1) if J else None)
        if rec["src_stock"] is None:
            fails.append(f"{code}: not found in the JLC parts library")
        other = ("JLC", rec["jlc_stock"]) if hand else ("LCSC", L["stock"])
        if other[1] is not None and other[1] < 5 * need5:
            rec["flags"].append(f"{other[0]} stock {other[1]} (not the source for this line)")
            warns.append(f"{code} {r['mpn']}: {other[0]} stock {other[1]} < 5 x need {need5} (not the source for this line)")
        for src, st in ((rec["source"], rec["src_stock"]),):
            if st is None:
                continue
            if st < 5 * need5:
                rec["flags"].append(f"{src} stock {st} < 5 x {need5} (5 units)")
                fails.append(f"{code} {r['mpn']}: {src} stock {st} < 5 x need {need5} for 5 units")
            elif st < 5 * need20:
                rec["flags"].append(f"{src} stock {st} < 5 x {need20} (20 units)")
                warns.append(f"{code} {r['mpn']}: {src} stock {st} < 5 x need {need20} for 20 units")
        if J and J["type"] and J["type"] != r["jlc_type"]:
            rec["flags"].append(f"JLC library type now {J['type']} (BOM says {r['jlc_type']})")
            warns.append(f"{code}: JLC type {J['type']} vs BOM {r['jlc_type']}")
        out.append(rec)
        time.sleep(0.4)
    (ROOT / "parts/stock_check.json").write_text(json.dumps(out, indent=1))
    md = [f"# Stock re-check {stamp} (scripts/stock_check.py)", "",
          "LCSC = lcsc.com product data (stock, unit price at 1 pc); JLC = jlcpcb.com parts library (assembly stock, type).",
          "need = qty per board x units. Rule: stock >= 5 x need for 5 units (FAIL below); 20-unit build checked as a warning.", "",
          "| Ref | LCSC | MPN | qty/board | source | LCSC stock | JLC stock | was (BOM) | JLC type | source $ @1 (was) | flags |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for x in out:
        md.append(f"| {x['ref']} | {x['lcsc']} | {x['mpn_bom']} | {x['qty_per_board']} | {x['source']} | {x['lcsc_stock']} | "
                  f"{x['jlc_stock']} | {x['prev_stock']} | {x['jlc_type']} | {x['src_price_1']} ({x['prev_price']}) | {'; '.join(x['flags'])} |")
    md += ["", f"FAIL: {len(fails)}", *[f"- {f}" for f in fails], "", f"WARN: {len(warns)}", *[f"- {w}" for w in warns]]
    (ROOT / "out/fab").mkdir(parents=True, exist_ok=True)
    (ROOT / "out/fab/stock_check.md").write_text("\n".join(md) + "\n")
    print("\n".join(md[-(len(fails) + len(warns) + 4):]))
    if apply:
        p = ROOT / "scripts/make_bom.py"
        s = p.read_text()
        n = 0
        for x in out:
            pat = re.compile(r'("' + x["lcsc"] + r'",[^\n]*?"(?:Basic|Extended)", )(\d+), ([\d.]+)')
            s, k = pat.subn(lambda m: f"{m[1]}{x['src_stock']}, {x['src_price_1']}", s, count=1)
            n += k
        s = re.sub(r'CHECKED_UTC = "[^"]*"', f'CHECKED_UTC = "{stamp}"', s)
        p.write_text(s)
        print(f"make_bom.py: {n}/{len(out)} lines updated, CHECKED_UTC = {stamp}")
        if n != len(out):
            raise SystemExit("not every BOM line was updated in make_bom.py")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
