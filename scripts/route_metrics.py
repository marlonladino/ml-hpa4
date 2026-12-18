#!/usr/bin/env python3
"""Routing metrics from out/pcb/route/route.json (the copper route_pcb.py applies to hw/hpa4.kicad_pcb).

USB pair lengths/skew, I2S/crystal lengths, via counts, and any layer-4 (B.Cu) copper on the critical nets.
Writes out/pcb/route/metrics.json and prints a summary. Exit status 1 if USB or I2S copper is found on L4
other than the documented exceptions (LRCK_SRC hop per lane, R k03 pull-up stub).
"""
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = os.path.join(ROOT, "out", "pcb", "route")


def main():
    d = json.load(open(os.path.join(R, "route.json")))
    g = json.load(open(os.path.join(R, "geom.json")))
    cls = g["netclass"]
    L = {}
    Lmain = {}   # without the USB-C A/B duplicate-pad cross-link stubs (tag *_stub) and pull-up branches (*_pu)
    L4 = {}
    V = {}
    for t in d["tracks"]:
        n = t["net"]
        ln = math.hypot(t["b"][0] - t["a"][0], t["b"][1] - t["a"][1])
        L[n] = L.get(n, 0.0) + ln
        if not (t.get("tag", "").endswith("_stub") or t.get("tag", "").endswith("_pu")):
            Lmain[n] = Lmain.get(n, 0.0) + ln
        if t["layer"] == "B":
            L4[n] = L4.get(n, 0.0) + ln
    for v in d["vias"]:
        V[v["net"]] = V.get(v["net"], 0) + 1
    m = {"usb": {}, "i2s": {}, "xtal": {}, "vias_total": len(d["vias"]), "tracks_total": len(d["tracks"]),
         "vias_gnd": V.get("GND", 0), "L4_critical": {}}
    pairs = [("upstream", "USB_DP_J", "USB_DN_J")] + \
        [(f"S{k}", f"S{k}_USB_DP_H", f"S{k}_USB_DN_H") for k in range(1, 5)] + \
        [(f"S{k}_bridge", f"S{k}_USB_DP", f"S{k}_USB_DN") for k in range(1, 5)]
    for name, p, n in pairs:
        if p in L:
            m["usb"][name] = {"dp": round(Lmain.get(p, 0), 3), "dn": round(Lmain.get(n, 0), 3),
                              "skew": round(abs(Lmain.get(p, 0) - Lmain.get(n, 0)), 3),
                              "branches_mm": round(L.get(p, 0) + L.get(n, 0) - Lmain.get(p, 0) - Lmain.get(n, 0), 2),
                              "vias": V.get(p, 0) + V.get(n, 0)}
    for k in range(1, 5):
        for s in ("BCK", "LRCK", "DATA", "SCK"):
            tot = sum(L.get(f"S{k}_I2S_{s}{suf}", 0.0) for suf in ("_SRC", "_BUF", ""))
            m["i2s"][f"S{k}_{s}"] = {"src": round(L.get(f"S{k}_I2S_{s}_SRC", 0), 2),
                                     "buf": round(L.get(f"S{k}_I2S_{s}_BUF", 0), 2),
                                     "dac+tp": round(L.get(f"S{k}_I2S_{s}", 0), 2), "total": round(tot, 2),
                                     "vias": sum(V.get(f"S{k}_I2S_{s}{suf}", 0) for suf in ("_SRC", "_BUF", ""))}
        for c in ("XTI", "XTO"):
            m["xtal"][f"S{k}_{c}"] = {"len": round(L.get(f"S{k}_{c}", 0), 2), "vias": V.get(f"S{k}_{c}", 0)}
    for c in ("HUB_XI", "HUB_XO"):
        m["xtal"][c] = {"len": round(L.get(c, 0), 2), "vias": V.get(c, 0)}
    # Gate 4 (G4-03): the only L4 exception left on USB/I2S/crystal nets is the LRCK_SRC hop (over L3 GND fill,
    # GND via <= 1 mm from each hop via; checked by check_routing.py). The USB D+ pull-up branch is on L1 now.
    allowed = {f"S{k}_I2S_LRCK_SRC" for k in range(1, 5)}
    bad = []
    for n, ln in sorted(L4.items()):
        c = cls.get(n, "Default")
        crit = c in ("USB_90", "AUDIO", "AUDIO_OUT") or "_I2S_" in n or "XT" in n or n.startswith("HUB_X")
        if crit:
            m["L4_critical"][n] = round(ln, 2)
            if (c == "USB_90" or "_I2S_" in n or "XT" in n) and n not in allowed:
                bad.append(n)
    json.dump(m, open(os.path.join(R, "metrics.json"), "w"), indent=1)
    print(f"tracks {m['tracks_total']}, vias {m['vias_total']} (GND {m['vias_gnd']})")
    for k, v in m["usb"].items():
        print(f"USB {k:10s} D+ {v['dp']:7.3f}  D- {v['dn']:7.3f}  skew {v['skew']:.3f}  vias {v['vias']}  (stubs/branches {v['branches_mm']} mm)")
    for k, v in m["i2s"].items():
        print(f"I2S {k:9s} src {v['src']:5.2f} buf {v['buf']:5.2f} dac+tp {v['dac+tp']:5.2f} total {v['total']:5.2f}"
              f" vias {v['vias']}")
    for k, v in m["xtal"].items():
        print(f"XTAL {k:7s} {v['len']:6.2f} mm, vias {v['vias']}")
    print("L4 on critical nets:", m["L4_critical"])
    if bad:
        print("FAIL: USB/I2S/crystal copper on L4:", bad)
        return 1
    print("L4 check: only the documented exceptions")
    return 0


if __name__ == "__main__":
    sys.exit(main())
