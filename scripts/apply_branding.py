#!/usr/bin/env python3
"""Put the bottom-side branding (route_silk.branding: open hardware logo, owner, device name) on the EXISTING routed board.

Replaces the board-level items on B.SilkS only; footprints, copper, mask, paste, drills, zones and the top silk are not
touched (prove it with the Gerbers: only B_Silkscreen may differ). Safe to run again. Run with KiCad's Python:
  ~/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3.9 scripts/apply_branding.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew  # noqa: E402
import route_silk as R  # noqa: E402

BOARD = os.path.join(R.ROOT, "hw", "hpa4.kicad_pcb")
b = pcbnew.LoadBoard(BOARD)
old = [d for d in b.GetDrawings() if d.GetLayer() == pcbnew.B_SilkS]
ob = R.collect(b, R.pad_boxes(b))
for fp in b.GetFootprints():          # visible references on the bottom (RV501...) are obstacles too
    f = fp.Reference()
    if f.IsVisible() and f.GetLayer() == pcbnew.B_SilkS:
        ob.add(pcbnew.B_SilkS, R.bbox_mm(f), R.SILK_CLR)
n = R.branding(b, ob)
if n != 3:
    sys.exit(f"apply_branding: FAILED, {n}/3 items placed; board not saved")
for d in old:                         # Remove() last: SWIG loses item types after a removal
    b.Remove(d)
pcbnew.SaveBoard(BOARD, b)
print(f"apply_branding: 3/3 items placed, {len(old)} old B.SilkS item(s) replaced")
