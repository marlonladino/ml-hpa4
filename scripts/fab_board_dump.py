"""Dump the facts the Phase 5 fabrication scripts need from the board, in KiCad's Python (pcbnew).

  $KPY scripts/fab_board_dump.py hw/hpa4.kicad_pcb out/fab/work/board.json

Read-only: the board is loaded and never saved. Output (mm, KiCad coordinates, y down):
  aux_origin, edge bbox,
  footprints: ref, fpid, side, x, y, rot (deg CCW as shown), attributes (smd/tht/exclude_from_pos/
              exclude_from_bom/dnp), fields (Value, LCSC Part #, MPN, ...),
              pads: number, footprint-frame position (unrotated, unflipped), size, shape, drill, plated, layers
  vias: x, y, size, drill, net, tenting front/back (resolved: per-via override else board default)
  holes: every drilled hole (pad and via): x, y, drill (round or slot), plated
"""
import json
import math
import sys

import pcbnew

TO = pcbnew.ToMM


def main():
    src, dst = sys.argv[1], sys.argv[2]
    b = pcbnew.LoadBoard(src)
    ds = b.GetDesignSettings()
    org = ds.GetAuxOrigin()
    bb = b.GetBoardEdgesBoundingBox()
    out = {"board": src, "aux_origin": [TO(org.x), TO(org.y)],
           "edge_bbox": [TO(bb.GetLeft()), TO(bb.GetTop()), TO(bb.GetRight()), TO(bb.GetBottom())],
           "footprints": [], "vias": [], "holes": []}
    # board default via tenting (KiCad 10 design settings; the board file says (tenting (front yes) (back yes)))
    dflt = {"front": True, "back": True}
    try:
        dflt = {"front": bool(ds.m_TentViasFront), "back": bool(ds.m_TentViasBack)}
    except AttributeError:
        pass
    out["via_tenting_default"] = dflt
    for f in b.GetFootprints():
        a = f.GetAttributes()
        rot = f.GetOrientationDegrees()
        flipped = f.IsFlipped()
        fx, fy = TO(f.GetPosition().x), TO(f.GetPosition().y)
        pads = []
        for p in f.Pads():
            px, py = TO(p.GetPosition().x) - fx, TO(p.GetPosition().y) - fy
            # back to the footprint frame: undo rotation (KiCad: CCW as shown, y down), then undo the flip (mirror x)
            # board = R(rot) * fp, with R(a): (x, y) -> (x cos a + y sin a, -x sin a + y cos a) in y-down coords
            # inverse: R(-rot)
            a_ = math.radians(-rot)
            qx = px * math.cos(a_) + py * math.sin(a_)
            qy = -px * math.sin(a_) + py * math.cos(a_)
            if flipped:
                qx = -qx
            dr = p.GetDrillSize()
            pads.append({"num": p.GetNumber(), "x": round(qx, 4), "y": round(qy, 4),
                         "w": TO(p.GetSize(pcbnew.F_Cu).x) if hasattr(p, "GetSize") else None,
                         "h": TO(p.GetSize(pcbnew.F_Cu).y) if hasattr(p, "GetSize") else None,
                         "attr": int(p.GetAttribute()), "drill": [TO(dr.x), TO(dr.y)],
                         "net": p.GetNetname()})
            if dr.x > 0:
                out["holes"].append({"x": TO(p.GetPosition().x), "y": TO(p.GetPosition().y),
                                     "dx": TO(dr.x), "dy": TO(dr.y),
                                     "plated": p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH,
                                     "owner": f"{f.GetReference()}.{p.GetNumber()}"})
        out["footprints"].append({
            "ref": f.GetReference(), "fpid": str(f.GetFPID().GetUniStringLibId()),
            "side": "bottom" if flipped else "top", "x": fx, "y": fy, "rot": rot,
            "smd": bool(a & pcbnew.FP_SMD), "tht": bool(a & pcbnew.FP_THROUGH_HOLE),
            "exclude_from_pos": bool(a & pcbnew.FP_EXCLUDE_FROM_POS_FILES),
            "exclude_from_bom": bool(a & pcbnew.FP_EXCLUDE_FROM_BOM), "dnp": bool(f.IsDNP()),
            "fields": {fl.GetName(): fl.GetText() for fl in f.GetFields()}, "pads": pads})
    for t in b.GetTracks():
        if t.GetClass() != "PCB_VIA":
            continue
        ten = dict(dflt)
        for side, getter in (("front", "GetFrontTentingMode"), ("back", "GetBackTentingMode")):
            if hasattr(t, getter):
                m = getattr(t, getter)()
                # TENTING_MODE: FROM_BOARD / TENTED / NOT_TENTED (KiCad 10)
                if m == getattr(pcbnew, "TENTING_MODE_TENTED", -99):
                    ten[side] = True
                elif m == getattr(pcbnew, "TENTING_MODE_NOT_TENTED", -99):
                    ten[side] = False
        v = {"x": TO(t.GetPosition().x), "y": TO(t.GetPosition().y), "size": TO(t.GetWidth(pcbnew.F_Cu)),
             "drill": TO(t.GetDrillValue()), "net": t.GetNetname(), "tent_front": ten["front"],
             "tent_back": ten["back"]}
        out["vias"].append(v)
        out["holes"].append({"x": v["x"], "y": v["y"], "dx": v["drill"], "dy": v["drill"], "plated": True,
                             "owner": "via"})
    with open(dst, "w") as fh:
        json.dump(out, fh, indent=1)
    print(f"fab_board_dump: {len(out['footprints'])} footprints, {len(out['vias'])} vias, "
          f"{len(out['holes'])} holes -> {dst}")


if __name__ == "__main__":
    main()
