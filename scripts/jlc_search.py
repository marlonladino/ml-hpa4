#!/usr/bin/env python3
"""Query the jlcsearch public API (LCSC/JLCPCB parts) and print a compact table.

Usage: jlc_search.py "query 1" ["query 2" ...] [--limit N] [--json out.json]
Data is live from https://jlcsearch.tscircuit.com; always cross-check the LCSC page
(https://www.lcsc.com/product-detail/C<lcsc>.html) before recording a part.
"""
import argparse
import datetime as dt
import json
import sys

import requests

API = "https://jlcsearch.tscircuit.com/api/search"


def search(q, limit=20):
    r = requests.get(API, params={"q": q, "limit": limit, "full": "true"}, timeout=30)
    r.raise_for_status()
    return r.json().get("components", [])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("queries", nargs="+")
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--json", help="write raw results to this file")
    a = ap.parse_args()
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    allres = {}
    for q in a.queries:
        res = search(q, a.limit)
        allres[q] = {"checked_utc": stamp, "components": res}
        print(f"\n## '{q}'  ({len(res)} hits, {stamp})")
        for c in res:
            t = "basic" if c.get("is_basic") else ("preferred" if c.get("is_preferred") else "extended")
            print(f"  C{c['lcsc']:<9} {c.get('mfr',''):<26} {c.get('package',''):<16} {t:<9} "
                  f"stock={c.get('stock',0):<8} ${c.get('price') or 0:<8.4f} {c.get('description','')[:70]}")
    if a.json:
        json.dump(allres, open(a.json, "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
