"""Generate hw/hpa4.kicad_pcb from the schematic netlist + scripts/pcb_place.py (Phase 4 placement).

Run with KiCad's own Python (pcbnew), see scripts/build_pcb.sh:
    $KICAD_PY scripts/gen_pcb.py out/pcb/hpa4.net
What it does (reproducible, the PCB is never edited by hand at this stage):
  * every footprint of the netlist, with reference, value, fields, symbol path (KIID path), sheet name/file,
    exclude-from-BOM attribute and pad nets exactly as in the netlist (so DRC --schematic-parity passes);
  * board outline 150 x 94, R2 corners, in the mech/interface.yaml frame (x_kicad = 100 + X, y_kicad = 200 - Y),
    aux/drill + grid origin at (100, 200);
  * 4 copper layers, stackup JLC04161H-3313 (ADR-009) patched into (setup (stackup ...));
  * net classes + board rules written into hw/hpa4.kicad_pro, custom rules into hw/hpa4.kicad_dru;
  * mounting-hole keep-out rule areas (top/inner Ø7, bottom Ø10, interface.yaml);
  * zone outlines + labels on Cmts.User for the placement plot.
"""
import json
import math
import os
import re
import shutil
import sys

import pcbnew

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from kisexpr import parse  # noqa: E402
import pcb_place as PL  # noqa: E402

HW = os.path.join(ROOT, "hw")
PCB = os.path.join(HW, "hpa4.kicad_pcb")
PRO = os.path.join(HW, "hpa4.kicad_pro")
DRU = os.path.join(HW, "hpa4.kicad_dru")
TMP = os.path.join(ROOT, "out", "pcb", "tmp")
STOCK = os.path.expanduser("~/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints")
LIBS = {"lcsc": os.path.join(HW, "libs", "lcsc", "lcsc.pretty")}

mm = pcbnew.FromMM


def kpt(X, Y):
    return pcbnew.VECTOR2I(mm(100.0 + X), mm(200.0 - Y))


def find(n, k):
    return [c for c in n if isinstance(c, list) and c and c[0] == k]


def first(n, k, default=None):
    f = find(n, k)
    return f[0][1] if f and len(f[0]) > 1 else default


# ------------------------------------------------------------------ netlist
def read_netlist(path):
    t = parse(open(path).read())
    comps = {}
    for c in find(find(t, "components")[0], "comp"):
        ref = first(c, "ref")
        fields = {}
        for f in find(find(c, "fields")[0], "field") if find(c, "fields") else []:
            fields[first(f, "name")] = f[2] if len(f) > 2 else ""
        props = {first(p, "name"): first(p, "value", "") for p in find(c, "property")}
        sp = find(c, "sheetpath")[0]
        comps[ref] = dict(value=first(c, "value"), footprint=first(c, "footprint"), fields=fields, props=props,
                          sheet_names=first(sp, "names"), sheet_tstamps=first(sp, "tstamps"), tstamp=first(c, "tstamps"))
    nets = {}
    pins = {}
    for n in find(find(t, "nets")[0], "net"):
        name = first(n, "name")
        nets[name] = []
        for nd in find(n, "node"):
            r, p = first(nd, "ref"), first(nd, "pin")
            nets[name].append((r, p))
            pins[(r, p)] = name
    return comps, nets, pins


def load_fp(fpid):
    lib, name = fpid.split(":")
    path = LIBS.get(lib, os.path.join(STOCK, f"{lib}.pretty"))
    fp = pcbnew.FootprintLoad(path, name)
    if fp is None:
        raise SystemExit(f"footprint not found: {fpid}")
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp


def pad_xy(pad):
    p = pad.GetPosition()
    return pcbnew.ToMM(p.x) - 100.0, 200.0 - pcbnew.ToMM(p.y)


# ------------------------------------------------------------------ board building
# 3D models referenced as STEP with explicit offset/rotation (Gate 6 G6-05). The easyeda2kicad .wrl and .step of a part do
# NOT share an origin, and kicad-cli `pcb export step --subst-models` swaps a .wrl for the same-named .step without
# changing the offset, so the old .wrl entries put the jacks/pots/toggles in the wrong place in the board STEP. Each STEP's
# own frame was measured (pin centres, seating-plane faces, nose/bushing cylinder axes; G6-05 note in docs/STATUS.md):
#   NMJ6HCD2 STEP: pins x -6.2 / +0.15 / +6.5, rows y +-8.115, front face x +10.5, standoff (seating) faces z -8.14,
#     nose axis z 0 -> offset (6.2, -8.115, 8.14): pin T on pad T, face at fp x 16.7, axis 8.14 above the board [DS-NTK].
#   RK097 pot (Gate 6 N14): NOT the EasyEDA model any more (generic RK0971221XXX: shaft 14 mm instead of L1 = 20, and an
#     M7 nut + washer drawn inside the front-panel plane). hw/libs/hpa4_3d/RK09712200HA_hpa4.step is built from the Alps
#     drawing No.2 by scripts/make_pot_step.py, directly in this footprint's model frame: mounting surface at model
#     y -9.37, seating plane z 0, axis z 6.5, terminals to z -3.5 -> offset (0, 0, spacer + POT_STEP_SEAT).
#     POT_STEP_SEAT = -0.064 [MEAS] corrects KiCad's STEP board frame, not the pot: kicad-cli 10 exports the PCB body as
#     Z 0..1.4942 (the dielectric + inner copper of the stackup) and seats top-side models 0.085 above it (STEP Z 1.5792)
#     and bottom-side models 0.085 below it, so bottom models sit 1.664 below the top reference instead of the 1.6 board
#     (interface.yaml; stackup total 1.5946). With 0 the axis measured Z -9.164 (as did the EasyEDA model with 0.5);
#     with -0.064 the seating plane is board Z -2.600 and the axis -9.100 as in interface.yaml [DS-ALPS].
#   2MD3 STEP: support pins y +1.66, terminal rows y +6.74 / +9.28 (pads at model y -3.81 / +1.27 / +3.81), case standoff
#     z ~0, bushing axis z 5.07 [DS-DW p.27 derived 5.08] -> offset (0, -5.47, 0); case face then at fp y 7.82 (F.Fab 7.83).
#   HRO TYPE-C-31-M-12 (EasyEDA C165948 STEP; KiCad 10 ships none): opening toward model +y, pegs (+-2.89, -3.65)
#     -> rotate 180, offset (0, -1.05, 0): pegs on the NPTH (+-2.89, fp -2.6), shell legs on the slots, face at fp +3.65.
#   Texas VQFN-HR-12 (EasyEDA C485916 STEP; KiCad 10 ships none): pads match the footprint exactly at 0 or 180; the
#     top-face pin-1 mark is at the pin 6/7 corner at 0 deg -> rotate 180 puts it at pin 1/12.
#   Texas DRC0010J / DSG0008A: KiCad 10 lists Texas_*.step that it does not ship; the generic KiCad models of the same
#     package (VSON-10 3x3 P0.5 EP1.65x2.4, WSON-8 2x2 P0.5 EP0.9x1.6; same pad grid) are used.
LCSC3D = "${KIPRJMOD}/libs/lcsc/lcsc.3dshapes/"
KC3D = "${KICAD10_3DMODEL_DIR}/"
POT_STEP_SEAT = -0.064       # model seating plane is its z 0; -0.064 = KiCad STEP bottom-reference correction (see above)
MODEL_BY_FP = {   # footprint name -> (file, offset, rotation)
    "Jack_6.35mm_Neutrik_NMJ6HCD2_Horizontal": (LCSC3D + "AUDIO-TH_NMJ6HCD2.step", (6.2, -8.115, 8.14), (0, 0, 0)),
    "SW-TH_2MD3T2B1M6RES": (LCSC3D + "SW-TH_2MD3T2B1M6RES-L23.2-W8.1-H9.6-P2.54.step", (0, -5.47, 0), (0, 0, 0)),
    "USB_C_Receptacle_HRO_TYPE-C-31-M-12": (LCSC3D + "USB-C_SMD-TYPE-C-31-M-12_1.step", (0, -1.05, 0), (0, 0, 180)),
    "Texas_VQFN-HR-12_2x2.5mm_P0.5mm": (LCSC3D + "VQFN-HR-12_L2.5-W2.0-H1.0-P0.50-BL.step", (0, 0, 0), (0, 0, 180)),
    "Texas_DRC0010J": (KC3D + "Package_SON.3dshapes/VSON-10-1EP_3x3mm_P0.5mm_EP1.65x2.4mm.step", (0, 0, 0), (0, 0, 0)),
    "Texas_DSG0008A_WSON-8-1EP_2x2mm_P0.5mm_EP0.9x1.6mm":
        (KC3D + "Package_SON.3dshapes/WSON-8-1EP_2x2mm_P0.5mm_EP0.9x1.6mm.step", (0, 0, 0), (0, 0, 0)),
}


def _model(fn, off, rot):
    m = pcbnew.FP_3DMODEL()
    m.m_Filename = fn
    m.m_Offset = pcbnew.VECTOR3D(*off)
    m.m_Scale = pcbnew.VECTOR3D(1, 1, 1)
    m.m_Rotation = pcbnew.VECTOR3D(*rot)
    return m


def set_fixed_model(fp):
    """Replace the library 3D model by the MODEL_BY_FP entry (if any) for the footprint."""
    e = MODEL_BY_FP.get(fp.GetFPID().GetLibItemName().wx_str())
    if e is None:
        return
    models = fp.Models()
    models.clear()
    models.push_back(_model(*e))


SPACER_WRL = os.path.join(HW, "libs", "hpa4_3d", "pot_spacer_1mm.wrl")


def write_spacer_wrl():
    """VRML box for the 1.0 mm FR4 pot spacer (interface.yaml rev 3), in the pot footprint's model frame:
    model x = fp x, model y = -fp y, z from the board surface (0) to the pot seating plane (POT_SPACER_T), units 0.1 inch.
    Spacer outline: X_axis + POT_SPACER_X, board Y POT_SPACER_Y -> fp y = POT_FP_Y - Y."""
    u = 1 / 2.54
    x0, x1 = PL.POT_SPACER_X
    y0, y1 = -(PL.POT_FP_Y - PL.POT_SPACER_Y[0]), -(PL.POT_FP_Y - PL.POT_SPACER_Y[1])
    z0, z1 = 0.0, PL.POT_SPACER_T
    v = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    faces = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    pts = ", ".join(f"{x * u:.4f} {y * u:.4f} {z * u:.4f}" for x, y, z in v)
    idx = ", ".join(" ".join(str(i) for i in f) + " -1" for f in faces)
    os.makedirs(os.path.dirname(SPACER_WRL), exist_ok=True)
    open(SPACER_WRL, "w").write(
        "#VRML V2.0 utf8\n# ML-HPA4 pot spacer, FR4 1.0 mm (generated by scripts/gen_pcb.py)\n"
        "Shape { appearance Appearance { material Material { diffuseColor 0.85 0.75 0.25 } }\n"
        f"  geometry IndexedFaceSet {{ solid FALSE coord Coordinate {{ point [ {pts} ] }} coordIndex [ {idx} ] }} }}\n")


POT_STEP = "${KIPRJMOD}/libs/hpa4_3d/RK09712200HA_hpa4.step"   # scripts/make_pot_step.py [DS-ALPS drawing 2]


def set_pot_models(fp):
    """Pot lifted by the spacer: the RK09712200HA datasheet STEP (seating plane POT_STEP_SEAT below its z 0, see MODEL_BY_FP note)
    moves POT_SPACER_T + POT_STEP_SEAT away from the board (positive z offset on a B.Cu footprint points away from the
    board), plus the spacer box (VRML only: no STEP, it is a bare FR4 plate). Gate 6 G6-05."""
    models = fp.Models()
    models.clear()
    models.push_back(_model(POT_STEP, (0.0, 0.0, PL.POT_SPACER_T + POT_STEP_SEAT), (0, 0, 0)))
    sp = pcbnew.FP_3DMODEL()
    sp.m_Filename = "${KIPRJMOD}/libs/hpa4_3d/pot_spacer_1mm.wrl"
    sp.m_Offset = pcbnew.VECTOR3D(0, 0, 0)
    sp.m_Scale = pcbnew.VECTOR3D(1, 1, 1)
    sp.m_Rotation = pcbnew.VECTOR3D(0, 0, 0)
    models.push_back(sp)


def spacer_outlines(board):
    """Spacer outline on B.Fab (assembly drawing) for each pot."""
    for X in PL.POT_X:
        x0, x1 = X + PL.POT_SPACER_X[0], X + PL.POT_SPACER_X[1]
        y0, y1 = PL.POT_SPACER_Y
        for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(kpt(*a))
            s.SetEnd(kpt(*b))
            s.SetLayer(pcbnew.B_Fab)
            s.SetWidth(mm(0.1))
            board.Add(s)
        t = pcbnew.PCB_TEXT(board)
        t.SetText("SPACER FR4 1.0")
        t.SetLayer(pcbnew.B_Fab)
        t.SetTextSize(pcbnew.VECTOR2I(mm(0.6), mm(0.6)))
        t.SetTextThickness(mm(0.1))
        t.SetMirrored(True)
        t.SetPosition(kpt(X, y0 + 0.6))
        board.Add(t)


def outline(board):
    W, D, r = PL.BOARD_W, PL.BOARD_D, PL.CORNER_R
    segs = [((r, 0), (W - r, 0)), ((W, r), (W, D - r)), ((W - r, D), (r, D)), ((0, D - r), (0, r))]
    for a, b in segs:
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(kpt(*a))
        s.SetEnd(kpt(*b))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(mm(0.05))
        board.Add(s)
    k = r * (1 - 1 / math.sqrt(2))
    arcs = [((0, r), (k, k), (r, 0)), ((W - r, 0), (W - k, k), (W, r)),
            ((W, D - r), (W - k, D - k), (W - r, D)), ((r, D), (k, D - k), (0, D - r))]
    for a, m, b in arcs:
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_ARC)
        s.SetArcGeometry(kpt(*a), kpt(*m), kpt(*b))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(mm(0.05))
        board.Add(s)


def circle_poly(cx, cy, d, n=32):
    return [(cx + d / 2 * math.cos(2 * math.pi * i / n), cy + d / 2 * math.sin(2 * math.pi * i / n)) for i in range(n)]


def rule_area(board, pts, layers, name):
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    z.SetZoneName(name)
    ls = pcbnew.LSET()
    for l in layers:
        ls.AddLayer(l)
    z.SetLayerSet(ls)
    z.SetDoNotAllowTracks(True)
    z.SetDoNotAllowVias(True)
    z.SetDoNotAllowZoneFills(True)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowFootprints(False)
    o = z.Outline()
    o.NewOutline()
    for x, y in pts:
        o.Append(mm(100 + x), mm(200 - y))
    board.Add(z)


def annotate(board):
    for label, x0, y0, x1, y1 in PL.ZONES:
        for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(kpt(*a))
            s.SetEnd(kpt(*b))
            s.SetLayer(pcbnew.Cmts_User)
            s.SetWidth(mm(0.2))
            board.Add(s)
        t = pcbnew.PCB_TEXT(board)
        t.SetText(label)
        t.SetLayer(pcbnew.Cmts_User)
        t.SetTextSize(pcbnew.VECTOR2I(mm(1.5), mm(1.5)))
        t.SetTextThickness(mm(0.2))
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
        t.SetPosition(kpt(x0 + 0.8, y1 - 1.6))
        board.Add(t)
    s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(kpt(0, PL.BOUNDARY_Y))
    s.SetEnd(kpt(132, PL.BOUNDARY_Y))
    s.SetLayer(pcbnew.Cmts_User)
    s.SetWidth(mm(0.4))
    board.Add(s)
    t = pcbnew.PCB_TEXT(board)
    t.SetText("USB | aux boundary (74LVC125A)")
    t.SetLayer(pcbnew.Cmts_User)
    t.SetTextSize(pcbnew.VECTOR2I(mm(1.2), mm(1.2)))
    t.SetTextThickness(mm(0.15))
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    t.SetPosition(kpt(100.5, PL.BOUNDARY_Y + 1.2))
    board.Add(t)
    for n in range(4):
        t = pcbnew.PCB_TEXT(board)
        t.SetText(f"LANE {n + 1}")
        t.SetLayer(pcbnew.Cmts_User)
        t.SetTextSize(pcbnew.VECTOR2I(mm(2), mm(2)))
        t.SetTextThickness(mm(0.3))
        t.SetPosition(kpt(PL.JACK_X[n], 58.2 if n != 1 else 58.2))
        board.Add(t)


def build(netpath):
    comps, nets, pins = read_netlist(netpath)
    missing = sorted(set(comps) - set(PL.P))
    extra = sorted(set(PL.P) - set(comps))
    if missing or extra:
        raise SystemExit(f"placement table mismatch: missing {missing} extra {extra}")

    os.makedirs(TMP, exist_ok=True)
    tmp_pcb = os.path.join(TMP, "hpa4.kicad_pcb")
    board = pcbnew.NewBoard(tmp_pcb)
    board.SetCopperLayerCount(4)
    ds = board.GetDesignSettings()
    ds.SetAuxOrigin(kpt(0, 0))
    ds.SetGridOrigin(kpt(0, 0))
    ds.SetBoardThickness(mm(1.6))

    netinfo = {}
    for name in nets:
        ni = pcbnew.NETINFO_ITEM(board, name)
        board.Add(ni)
        netinfo[name] = ni

    for ref in sorted(comps):
        c = comps[ref]
        fp = load_fp(c["footprint"])
        board.Add(fp)
        fp.SetReference(ref)
        fp.SetValue(c["value"])
        for k, v in c["fields"].items():
            if k in ("Footprint",):
                continue
            fp.SetField(k, v)
        for f in fp.GetFields():
            if f.GetName() not in ("Reference", "Value"):
                f.SetVisible(False)
        fp.SetPath(pcbnew.KIID_PATH(c["sheet_tstamps"] + c["tstamp"]))
        fp.SetSheetname(c["props"].get("Sheetname", ""))
        fp.SetSheetfile(c["props"].get("Sheetfile", ""))
        if "exclude_from_bom" in c["props"]:
            fp.SetExcludedFromBOM(True)
        if "dnp" in c["props"]:
            fp.SetDNP(True)
        for pad in fp.Pads():
            n = pins.get((ref, pad.GetNumber()))
            if n is not None:
                pad.SetNet(netinfo[n])

        set_fixed_model(fp)
        if ref in ("RV501", "RV601", "RV701", "RV801"):
            set_pot_models(fp)
        X, Y, rot, side, aim = PL.P[ref]
        fp.SetPosition(kpt(X, Y))
        if side == "B":
            fp.SetLayerAndFlip(pcbnew.B_Cu)
        fp.SetOrientationDegrees(rot)
    for ref, (X, Y, rot, side, aim) in sorted(PL.P.items()):
        if aim:
            orient_to(board.FindFootprintByReference(ref), aim, board)

    outline(board)
    write_spacer_wrl()
    spacer_outlines(board)
    for h, (x, y) in PL.HOLES.items():
        rule_area(board, circle_poly(x, y, 7.0), [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu], f"{h}_keepout_top_inner")
        rule_area(board, circle_poly(x, y, 10.0), [pcbnew.B_Cu], f"{h}_keepout_bottom")
    annotate(board)
    t = pcbnew.PCB_TEXT(board)
    t.SetText("ML-HPA4 rev B  placement draft")
    t.SetLayer(pcbnew.F_SilkS)
    t.SetTextSize(pcbnew.VECTOR2I(mm(1.2), mm(1.2)))
    t.SetTextThickness(mm(0.18))
    t.SetPosition(kpt(26.0, 91.5))
    board.Add(t)

    pcbnew.SaveBoard(tmp_pcb, board)
    txt = open(tmp_pcb).read()
    txt = patch_stackup(txt)
    open(PCB, "w").write(txt)
    write_project(os.path.join(TMP, "hpa4.kicad_pro"))
    write_dru()
    print(f"wrote {PCB}: {len(comps)} footprints, {len(nets)} nets")


def orient_to(fp, aim, board):
    """Pick rot or rot+180 so the non-GND pad of a 2-pad part is nearest the aimed IC pin."""
    iref, ipad = aim.split(".")
    ic = board.FindFootprintByReference(iref)
    tgt = [p for p in ic.Pads() if p.GetNumber() == ipad][0]
    tx, ty = pad_xy(tgt)
    best = None
    for r in (fp.GetOrientationDegrees(), fp.GetOrientationDegrees() + 180):
        fp.SetOrientationDegrees(r % 360)
        sig = [p for p in fp.Pads() if p.GetNetname() != "GND"]
        sig = sig or list(fp.Pads())
        d = min(math.hypot(pad_xy(p)[0] - tx, pad_xy(p)[1] - ty) for p in sig)
        if best is None or d < best[0] - 1e-6:
            best = (d, r % 360)
    fp.SetOrientationDegrees(best[1])



# ------------------------------------------------------------------ stackup (JLC04161H-3313, ADR-009)
STACKUP = """\t\t(stackup
\t\t\t(layer "F.SilkS" (type "Top Silk Screen"))
\t\t\t(layer "F.Paste" (type "Top Solder Paste"))
\t\t\t(layer "F.Mask" (type "Top Solder Mask") (thickness 0.0152) (material "LPI") (epsilon_r 3.8) (loss_tangent 0))
\t\t\t(layer "F.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "dielectric 1" (type "prepreg") (thickness 0.0994) (material "3313 x1 (JLC04161H-3313)") (epsilon_r 4.1) (loss_tangent 0.02))
\t\t\t(layer "In1.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 2" (type "core") (thickness 1.265) (material "FR4 core (JLC04161H-3313)") (epsilon_r 4.6) (loss_tangent 0.02))
\t\t\t(layer "In2.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 3" (type "prepreg") (thickness 0.0994) (material "3313 x1 (JLC04161H-3313)") (epsilon_r 4.1) (loss_tangent 0.02))
\t\t\t(layer "B.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.0152) (material "LPI") (epsilon_r 3.8) (loss_tangent 0))
\t\t\t(layer "B.Paste" (type "Bottom Solder Paste"))
\t\t\t(layer "B.SilkS" (type "Bottom Silk Screen"))
\t\t\t(copper_finish "ENIG")
\t\t\t(dielectric_constraints no)
\t\t)
"""


def patch_stackup(txt):
    if "(stackup" in txt:
        raise SystemExit("unexpected existing stackup")
    m = re.search(r"\n\t\(setup\n", txt)
    if not m:
        raise SystemExit("no (setup) block found")
    return txt[:m.end()] + STACKUP + txt[m.end():]


# ------------------------------------------------------------------ project: net classes and rules (ADR-009)
def nc(name, track, clear, prio, dp_w=None, dp_gap=None, via=(0.6, 0.3)):
    return {"bus_width": 12, "clearance": clear, "diff_pair_gap": dp_gap or 0.25, "diff_pair_via_gap": 0.25,
            "diff_pair_width": dp_w or track, "line_style": 0, "microvia_diameter": 0.3, "microvia_drill": 0.1,
            "name": name, "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": prio,
            "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": track, "tuning_profile": "",
            "via_diameter": via[0], "via_drill": via[1], "wire_width": 6}


# Pad-level clearance in the classes is 0.2 (fine-pitch parts: USB-C 0.2 mm pad gaps, TSSOP/QFN 0.25);
# the larger ADR-009 spacings (USB 0.45, AUDIO 0.3, PWR_IN 0.25) are track-only custom rules in hpa4.kicad_dru.
CLASSES = [
    nc("Default", 0.2, 0.2, 2147483647),
    nc("USB_90", 0.145, 0.15, 0, dp_w=0.145, dp_gap=0.15),
    nc("PWR_IN", 1.0, 0.2, 1, via=(0.6, 0.3)),
    nc("PWR_RAIL", 0.5, 0.2, 2),
    nc("AUDIO_OUT", 0.5, 0.2, 3),
    nc("AUDIO", 0.25, 0.2, 4),
]
PATTERNS = {
    "USB_90": ["USB_DP_J", "USB_DN_J", "*S?_USB_D?", "*S?_USB_D?_H"],
    "PWR_IN": ["VBUS_J1", "VBUS_F", "V_USB", "VBUS_J2", "V_AUX", "V_SYS"],
    "PWR_RAIL": ["V_POS", "V_NEG", "CP_OUT", "3V3_A", "3V3_D", "3V3_HUB", "V_BR", "CP_FLY_P", "CP_FLY_N"],
    "AUDIO_OUT": ["OUT?_L", "OUT?_R"],
    "AUDIO": ["*S?_DAC_OUT?", "*S?_DAC_F?", "*S?_ATT_?", "*S?_BUF_?", "SRC?_?", "POT?_?", "VOL?_?", "FB?_?"],
}
RULES = {
    "min_clearance": 0.1, "min_track_width": 0.1, "min_connection": 0.0, "min_copper_edge_clearance": 0.3,
    "min_hole_clearance": 0.2, "min_hole_to_hole": 0.25, "min_through_hole_diameter": 0.2,
    "min_via_annular_width": 0.1, "min_via_diameter": 0.45, "min_microvia_diameter": 0.2, "min_microvia_drill": 0.1,
    "min_silk_clearance": 0.0, "min_text_height": 0.8, "min_text_thickness": 0.08, "min_groove_width": 0.0,
    "max_error": 0.005, "min_resolved_spokes": 2, "solder_mask_to_copper_clearance": 0.0,
    "use_height_for_length_calcs": True,
}


def write_project(tmp_pro):
    gen = json.load(open(tmp_pro))
    pro = json.load(open(PRO))
    board = gen["board"]
    board["design_settings"]["rules"].update(RULES)
    # Gate 4 (G4-06): KiCad 10.0.9's kicad-cli ignores DRC exclusions for lib_footprint_mismatch (tested:
    # the project's drc_exclusions key matches the marker, still reported). The board edits these footprints on
    # purpose (silk past the edge / over pads removed, 3D models, EP paste windowpanes), so the whole-footprint
    # compare is replaced by a pad-level compare against the library in scripts/check_routing.py (fails on any
    # pad number / position / size / shape / drill / layer difference).
    board["design_settings"].setdefault("rule_severities", {})["lib_footprint_mismatch"] = "ignore"
    board["design_settings"]["track_widths"] = [0.0, 0.145, 0.2, 0.25, 0.5, 1.0]
    board["design_settings"]["via_dimensions"] = [{"diameter": 0.0, "drill": 0.0}, {"diameter": 0.6, "drill": 0.3}]
    board["design_settings"]["diff_pair_dimensions"] = [{"gap": 0.0, "via_gap": 0.0, "width": 0.0},
                                                        {"gap": 0.15, "via_gap": 0.25, "width": 0.145}]
    pro["board"] = board
    ns = gen["net_settings"]
    ns["classes"] = CLASSES
    ns["netclass_patterns"] = [{"netclass": k, "pattern": p} for k, v in PATTERNS.items() for p in v]
    pro["net_settings"] = ns
    for k in ("boards", "pcbnew", "libraries"):
        if k in gen and k not in pro:
            pro[k] = gen[k]
    json.dump(pro, open(PRO, "w"), indent=2)
    open(PRO, "a").write("\n")


DRU_TEXT = """(version 1)
# ML-HPA4 custom DRC rules (generated by scripts/gen_pcb.py from ADR-009). Track-only so fine-pitch pads keep 0.2.
# Values carry units: KiCad 10 rejects the whole file on a unit-less number (Gate 4 finding: before that fix
# none of these rules was applied by DRC or the zone filler).
(rule "USB_90 to other nets >= 0.45 (3 x s)"
  (condition "A.Type == 'track' && A.NetClass == 'USB_90' && B.NetClass != 'USB_90'")
  (constraint clearance (min 0.45mm)))
# Pad escapes (ADR-009: "gaps for the AC/ESD parts and the 22 ohm series resistors are allowed"): inside the
# courtyard of a fine-pitch part a USB/AUDIO track only needs the class clearance (0.5 mm pitch pins); for USB
# also when the other item is in that courtyard (the hub crystal escape next to the hub's USB pins).
(rule "USB_90 pad escape at fine-pitch parts"
  (condition "A.Type == 'track' && A.NetClass == 'USB_90' && B.NetClass != 'USB_90' && (A.intersectsCourtyard('U16') || B.intersectsCourtyard('U16') || A.intersectsCourtyard('J1') || B.intersectsCourtyard('J1') || A.intersectsCourtyard('U1') || B.intersectsCourtyard('U1') || A.intersectsCourtyard('U101') || B.intersectsCourtyard('U101') || A.intersectsCourtyard('U201') || B.intersectsCourtyard('U201') || A.intersectsCourtyard('U301') || B.intersectsCourtyard('U301') || A.intersectsCourtyard('U401') || B.intersectsCourtyard('U401') || A.intersectsCourtyard('R101') || B.intersectsCourtyard('R101') || A.intersectsCourtyard('R102') || B.intersectsCourtyard('R102') || A.intersectsCourtyard('R103') || B.intersectsCourtyard('R103') || A.intersectsCourtyard('R201') || B.intersectsCourtyard('R201') || A.intersectsCourtyard('R202') || B.intersectsCourtyard('R202') || A.intersectsCourtyard('R203') || B.intersectsCourtyard('R203') || A.intersectsCourtyard('R301') || B.intersectsCourtyard('R301') || A.intersectsCourtyard('R302') || B.intersectsCourtyard('R302') || A.intersectsCourtyard('R303') || B.intersectsCourtyard('R303') || A.intersectsCourtyard('R401') || B.intersectsCourtyard('R401') || A.intersectsCourtyard('R402') || B.intersectsCourtyard('R402') || A.intersectsCourtyard('R403') || B.intersectsCourtyard('R403'))")
  (constraint clearance (min 0.2mm)))
(rule "USB_90 pair geometry"
  (condition "A.NetClass == 'USB_90'")
  (constraint track_width (min 0.135mm) (opt 0.145mm) (max 0.155mm))
  (constraint diff_pair_gap (min 0.14mm) (opt 0.15mm) (max 0.16mm)))
(rule "AUDIO tracks >= 0.3 from other nets"
  (condition "A.Type == 'track' && (A.NetClass == 'AUDIO' || A.NetClass == 'AUDIO_OUT') && B.NetClass != A.NetClass")
  (constraint clearance (min 0.3mm)))
(rule "AUDIO pad escape at fine-pitch parts"
  (condition "A.Type == 'track' && (A.NetClass == 'AUDIO' || A.NetClass == 'AUDIO_OUT') && B.NetClass != A.NetClass && (A.intersectsCourtyard('U501') || A.intersectsCourtyard('U601') || A.intersectsCourtyard('U701') || A.intersectsCourtyard('U801') || A.intersectsCourtyard('U102') || A.intersectsCourtyard('U202') || A.intersectsCourtyard('U302') || A.intersectsCourtyard('U402') || A.intersectsCourtyard('U103') || A.intersectsCourtyard('U203') || A.intersectsCourtyard('U303') || A.intersectsCourtyard('U403'))")
  (constraint clearance (min 0.2mm)))
(rule "USB_90 to zone fill >= 0.45"
  (condition "(A.NetClass == 'USB_90' && B.Type == 'Zone') || (B.NetClass == 'USB_90' && A.Type == 'Zone')")
  (constraint clearance (min 0.45mm)))
(rule "PWR_IN tracks >= 0.25"
  (condition "A.Type == 'track' && A.NetClass == 'PWR_IN' && B.NetClass != 'PWR_IN'")
  (constraint clearance (min 0.25mm)))
# pad escape at the 0.5 mm-pitch power mux (TPS2121 QFN): the class clearance 0.2 next to its own pins
(rule "PWR_IN pad escape at the power mux"
  (condition "A.Type == 'track' && A.NetClass == 'PWR_IN' && B.NetClass != 'PWR_IN' && A.intersectsCourtyard('U3')")
  (constraint clearance (min 0.2mm)))
"""


def write_dru():
    open(DRU, "w").write(DRU_TEXT)


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "out", "pcb", "hpa4.net"))
