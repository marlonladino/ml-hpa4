#!/usr/bin/env python3
"""Prepare the KiCad Specctra DSN for Freerouting (leftover low-risk nets only).

Usage: dsn_prep.py in.dsn out.dsn

- L2 (In1) and L3 (In2) become `power` layers: Freerouting puts no traces there, only vias. The L2 GND plane and
  the L3 power bands (ADR-009) stay as planes, so a power pin can be served by a via into its own band.
- The GND pours on F/B and the L3 GND fill are dropped: they are filled around whatever Freerouting routes, and
  as full-outline planes they would block F/B and overlap the L3 bands.
- Clearances: the DSN only carries the net-class clearances (0.2). The custom DRC rules of ADR-009 (AUDIO 0.3 to
  other nets, PWR_IN 0.25, USB 0.45) are approximated by raising those classes' clearance, so new copper keeps
  away from the fixed critical routing.
- Everything already routed by route_plan.py is exported as (type fix) by route_pcb.py and is left alone.
"""
import re
import sys

CLASS_CLR = {"AUDIO": 300, "AUDIO_OUT": 300, "PWR_IN": 250, "USB_90": 450}


def main(src, dst):
    s = open(src).read()
    n0 = len(s)
    # inner layers -> power planes
    for lay in ("In1.Cu", "In2.Cu"):
        s = re.sub(r"(\(layer %s\s*\(type )signal\)" % re.escape(lay), r"\1power)", s)
    # drop GND planes on F, B and In2 (keep In1 = L2 solid GND)
    def drop(m):
        return "" if m.group(2) in ("F.Cu", "B.Cu", "In2.Cu") else m.group(0)
    s, k = re.subn(r"\(plane GND \(polygon ([^ ]+) 0[^)]*\)\)", lambda m: "" if m.group(1) in ("F.Cu", "B.Cu", "In2.Cu")
                   else m.group(0), s)
    # class clearances
    def clr(m):
        name = m.group(1)
        body = m.group(0)
        if name in CLASS_CLR:
            body = re.sub(r"\(clearance \d+\)", f"(clearance {CLASS_CLR[name]})", body, count=1)
        return body
    s = re.sub(r"\(class (\S+) .*?\(rule.*?\)\s*\)", clr, s, flags=re.S)
    open(dst, "w").write(s)
    print(f"dsn_prep: {src} -> {dst}: inner layers power, {k} GND planes examined, "
          f"class clearances {CLASS_CLR}, {n0} -> {len(s)} bytes")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
