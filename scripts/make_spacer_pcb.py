"""Pot spacer as its own bare 1.0 mm FR4 board (routing_notes section 7, interface.yaml front_panel.parts.pot.spacer).
KiCad Python:

  $KPY scripts/make_spacer_pcb.py out/fab/work/spacer.json out/fab/work/spacer/hpa4_pot_spacer.kicad_pcb

spacer.json (written by scripts/export_fab.sh from mech/interface.yaml and checked against the RV pads of the
main board there): {"x": [x0, x1], "y": [y0, y1], "holes": [[X, Y], ...], "hole_d": 1.3, "thickness": 1.0}
X relative to the pot axis, Y in the board frame. KiCad frame: x = 100 + X, y = 200 - Y (same mapping as the
main board), aux origin (100, 200). No copper: 6 NPTH holes, outline, a 1-layer-free 2-layer stackup of 1.0 mm.
"""
import json
import sys

import pcbnew

MM = pcbnew.FromMM


def main():
    spec = json.load(open(sys.argv[1]))
    dst = sys.argv[2]
    b = pcbnew.BOARD()
    ds = b.GetDesignSettings()
    ds.SetBoardThickness(MM(spec["thickness"]))
    ds.SetAuxOrigin(pcbnew.VECTOR2I(MM(100), MM(200)))
    x0, x1 = spec["x"]
    y0, y1 = spec["y"]
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    for i in range(4):
        (ax, ay), (bx, by) = corners[i], corners[(i + 1) % 4]
        s = pcbnew.PCB_SHAPE(b)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(MM(0.05))
        s.SetStart(pcbnew.VECTOR2I(MM(100 + ax), MM(200 - ay)))
        s.SetEnd(pcbnew.VECTOR2I(MM(100 + bx), MM(200 - by)))
        b.Add(s)
    fp = pcbnew.FOOTPRINT(b)
    fp.SetReference("SP1")
    fp.SetValue("pot spacer 1.0 mm")
    fp.Reference().SetVisible(False)
    fp.Value().SetVisible(False)
    fp.SetPosition(pcbnew.VECTOR2I(MM(100), MM(200)))
    fp.SetAttributes(pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_EXCLUDE_FROM_BOM)
    for i, (hx, hy) in enumerate(spec["holes"]):
        p = pcbnew.PAD(fp)
        p.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
        p.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
        p.SetSize(pcbnew.VECTOR2I(MM(spec["hole_d"]), MM(spec["hole_d"])))
        p.SetDrillSize(pcbnew.VECTOR2I(MM(spec["hole_d"]), MM(spec["hole_d"])))
        p.SetLayerSet(pcbnew.LSET.AllCuMask())
        p.SetNumber("")
        fp.Add(p)
        p.SetPosition(pcbnew.VECTOR2I(MM(100 + hx), MM(200 - hy)))
    b.Add(fp)
    t = pcbnew.PCB_TEXT(b)
    t.SetText("ML-HPA4 pot spacer 1.0")
    t.SetLayer(pcbnew.Cmts_User)
    t.SetPosition(pcbnew.VECTOR2I(MM(100), MM(200 - y1 - 2)))
    b.Add(t)
    b.Save(dst)
    print(f"make_spacer_pcb: {len(spec['holes'])} x NPTH d {spec['hole_d']} in {x1 - x0:.2f} x {y1 - y0:.2f} mm -> {dst}")


if __name__ == "__main__":
    main()
