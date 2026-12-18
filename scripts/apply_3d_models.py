#!/usr/bin/env python3
"""Apply gen_pcb.py's 3D-model table (MODEL_BY_FP, set_pot_models) to the EXISTING routed board without rebuilding it.

Gate 6 G6-05: the board STEP had the jack, pot and toggle models misplaced, because kicad-cli swaps each .wrl for the
same-named .step without changing the offset. Only footprint 3D-model entries change here; copper, pads, zones and
silk do not (prove it by comparing the Gerbers before and after, ignoring the timestamp lines). Run with KiCad's Python:
  ~/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3.9 scripts/apply_3d_models.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew  # noqa: E402
import gen_pcb as G  # noqa: E402

BOARD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hw", "hpa4.kicad_pcb")
b = pcbnew.LoadBoard(BOARD)
n = 0
for fp in b.GetFootprints():
    ref = fp.GetReference()
    if ref in ("RV501", "RV601", "RV701", "RV801"):
        G.set_pot_models(fp)          # Alps STEP + the spacer box
        n += 1
    elif G.MODEL_BY_FP.get(fp.GetFPID().GetLibItemName().wx_str()):
        G.set_fixed_model(fp)
        n += 1
pcbnew.SaveBoard(BOARD, b)
print(f"apply_3d_models: {n} footprints updated")
