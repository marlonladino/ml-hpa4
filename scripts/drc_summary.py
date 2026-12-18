"""Summarise a kicad-cli DRC JSON report: counts by type and severity (violations, unconnected, parity)."""
import collections
import json
import sys

d = json.load(open(sys.argv[1]))
for key in ("violations", "unconnected_items", "schematic_parity"):
    items = d.get(key, [])
    c = collections.Counter((i.get("severity"), i.get("type")) for i in items)
    print(f"{key}: {len(items)}")
    for (sev, typ), n in sorted(c.items(), key=lambda x: -x[1]):
        print(f"   {n:5d}  {sev:8s} {typ}")
