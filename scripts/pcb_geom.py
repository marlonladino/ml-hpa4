"""Dump board geometry for the scripted router (run with KiCad's Python): pads (polygon per copper layer, net,
ref, number, drill), footprints, existing tracks/vias, rule areas. Frame: interface.yaml (X right, Y to the rear).
Usage: $KPY scripts/pcb_geom.py [board] [out.json]"""
import json
import os
import sys

import pcbnew

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "hw", "hpa4.kicad_pcb")
dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "out", "pcb", "route", "geom.json")
B = pcbnew.LoadBoard(src)
T = pcbnew.ToMM
LAYERS = {pcbnew.F_Cu: "F", pcbnew.In1_Cu: "In1", pcbnew.In2_Cu: "In2", pcbnew.B_Cu: "B"}


def xy(v):
    return [round(T(v.x) - 100.0, 4), round(200.0 - T(v.y), 4)]


def polys(item, layer, inflate=0):
    sp = pcbnew.SHAPE_POLY_SET()
    item.TransformShapeToPolygon(sp, layer, pcbnew.FromMM(inflate), pcbnew.FromMM(0.005), pcbnew.ERROR_INSIDE)
    out = []
    for i in range(sp.OutlineCount()):
        o = sp.Outline(i)
        out.append([xy(o.CPoint(j)) for j in range(o.PointCount())])
    return out


pads = []
fps = {}
for fp in B.GetFootprints():
    ref = fp.GetReference()
    fps[ref] = {"pos": xy(fp.GetPosition()), "rot": fp.GetOrientationDegrees(),
                "side": "B" if fp.IsFlipped() else "F", "value": fp.GetValue(), "fpid": str(fp.GetFPID().GetLibItemName())}
    for p in fp.Pads():
        d = {"ref": ref, "num": p.GetNumber(), "net": p.GetNetname(), "pos": xy(p.GetPosition()),
             "smd": p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD, "drill": round(T(p.GetDrillSize().x), 3),
             "size": [round(T(p.GetSize(pcbnew.F_Cu).x), 3), round(T(p.GetSize(pcbnew.F_Cu).y), 3)], "poly": {}}
        for l, name in LAYERS.items():
            if p.IsOnLayer(l):
                d["poly"][name] = polys(p, l)
        if p.GetDrillSize().x > 0:
            d["hole"] = polys(p, pcbnew.Edge_Cuts) if False else None
        pads.append(d)
tracks = []
for t in B.GetTracks():
    if t.GetClass() == "PCB_VIA":
        tracks.append({"via": True, "pos": xy(t.GetPosition()), "net": t.GetNetname(), "d": T(t.GetWidth(pcbnew.F_Cu)), "drill": T(t.GetDrillValue())})
    else:
        tracks.append({"via": False, "a": xy(t.GetStart()), "b": xy(t.GetEnd()), "net": t.GetNetname(), "w": T(t.GetWidth()), "layer": LAYERS.get(t.GetLayer())})
rules = []
for z in B.Zones():
    if z.GetIsRuleArea():
        o = z.Outline().Outline(0)
        rules.append({"name": z.GetZoneName(), "layers": [LAYERS[l] for l in LAYERS if z.IsOnLayer(l)],
                      "pts": [xy(o.CPoint(j)) for j in range(o.PointCount())]})
nets = {}
for p in pads:
    if p["net"]:
        nets.setdefault(p["net"], []).append(f'{p["ref"]}.{p["num"]}')
cls = {}
for name, ni in B.GetNetsByName().items():
    n = str(name)
    if n:
        cls[n] = ni.GetNetClassName()
json.dump({"pads": pads, "fps": fps, "tracks": tracks, "rules": rules, "nets": nets, "netclass": cls}, open(dst, "w"))
print("wrote", dst, len(pads), "pads", len(nets), "nets")
