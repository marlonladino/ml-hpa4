"""ML-HPA4 volume knob for the Alps RK09712200HA (run via mech/enclosure.py, or standalone).

Shaft [DS-ALPS catalog Update 2510, drawing No.2]: plain metal shaft Ø6 -0.05, ONE flat ('D') at
4.5 -0.1 across, flat length l = 12 from the tip, L1 = 20 from the mounting surface, M7x0.75 bushing
LB = 7. No knurl, no anti-rotation tab. -> D-bore, set by the flat.
Retention (Gate 6 N3): 3 vertical crush ribs on the round side of the bore push the shaft onto the
bore flat (0.10-0.16 mm interference). Chosen over an M3 grub screw: a 15 mm knob has no room for an
insert boss next to a Ø6 bore, a screw into bare PETG strips, and the ribs also take out the flat's
rotational play. The knob still self-positions by bottoming on the shaft tip.

Local frame: axis = +Z, rear face (bore opening) at z = 0, front face at z = KNOB_L.
Print orientation = local frame (rear face on the bed): the D-bore is vertical, its blind end is a
90° cone (no bridge), flutes and pointer groove are vertical, the bed edge has a 45° chamfer and the
front edge a fillet -> no overhang > 45°, no supports.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

from build123d import (Align, Axis, Circle, Cone, Cylinder, Plane, Polygon, Pos, Rectangle, Rot,
                       chamfer, extrude, fillet)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import board_model as bm  # noqa: E402

IF = bm.iface()
POT = IF["front_panel"]["parts"]["pot"]

KNOB_D = POT["knob"]["diameter"]            # 15.0 [interface.yaml, ASSUME per brief]
FIT = 0.15                                   # bore fit +0.15 on Ø and flat (brief: +0.1..0.2; PETG, 0.4 nozzle)
BORE_D = bm.POT_SHAFT_D + FIT                # 6.15
FLAT_ACROSS = bm.POT_FLAT + FIT              # 4.65 (flat-to-opposite-side)
GAP_TO_BUSHING = 1.5                         # rear face 1.5 beyond the bushing end (clears nut by 3.5)
MOUNT_FACE_Y = POT["body"]["mount_face_Y"]   # -0.5
REAR_FACE_Y = MOUNT_FACE_Y - bm.POT_BUSHING_L - GAP_TO_BUSHING   # -9.0
SHAFT_TIP_Y = MOUNT_FACE_Y - bm.POT_SHAFT_L1                      # -20.5
BORE_DEPTH = REAR_FACE_Y - SHAFT_TIP_Y      # 11.5: shaft fully engaged, all of it inside the 12 mm flat
assert BORE_DEPTH <= bm.POT_FLAT_LEN, "bore must stay on the flat"
CONE_H = BORE_D / 2                          # 90° cone end
CAP = 1.4                                    # material above the cone tip
KNOB_L = BORE_DEPTH + CONE_H + CAP           # ~16.0
BED_CHAMFER = 1.0
FRONT_FILLET = 1.0
BORE_ENTRY_CHAMFER = 0.4
N_FLUTES = 24
FLUTE_R = 0.6
RIB_D = 0.8                                  # crush rib = Ø0.8 cylinder ...
RIB_PROUD = 0.25                             # ... standing 0.25 proud of the Ø6.15 bore (crest Ø5.65)
RIB_ANGLES = (210.0, 270.0, 330.0)           # deg from +X; flat is at +Y -> ribs push the shaft onto it
RIB_Z0 = 1.0                                 # ribs start 1 mm in (past the 0.4 entry chamfer) with a cone lead-in
POINTER_W, POINTER_DEPTH = 1.0, 0.8          # front-face line from r = 2.5 to the edge, and a side groove


def make_knob():
    k = Pos(0, 0, 0) * Cylinder(KNOB_D / 2, KNOB_L, align=(Align.CENTER, Align.CENTER, Align.MIN))
    k = chamfer(k.edges().group_by(Axis.Z)[0], BED_CHAMFER)
    k = fillet(k.edges().group_by(Axis.Z)[-1], FRONT_FILLET)
    # flutes (grip), vertical, open at the top (no ceiling -> no overhang)
    for i in range(N_FLUTES):
        a = 2 * math.pi * (i + 0.5) / N_FLUTES
        x, y = (KNOB_D / 2 + FLUTE_R * 0.35) * math.cos(a), (KNOB_D / 2 + FLUTE_R * 0.35) * math.sin(a)
        k -= Pos(x, y, BED_CHAMFER) * Cylinder(FLUTE_R, KNOB_L - BED_CHAMFER + 0.1,
                                               align=(Align.CENTER, Align.CENTER, Align.MIN))
    # D-bore: circle Ø6.15 cut by the flat at (FLAT_ACROSS - r) from the axis on the +Y side
    r = BORE_D / 2
    flat_off = FLAT_ACROSS - r
    d_prof = Circle(r) - Pos(0, flat_off + 5) * Rectangle(20, 10)
    bore = extrude(Plane.XY.offset(-0.1) * d_prof, amount=BORE_DEPTH + 0.1)
    cone = Pos(0, 0, BORE_DEPTH) * Cone(r, 0.01, CONE_H, align=(Align.CENTER, Align.CENTER, Align.MIN))
    k -= bore
    # bore entry chamfer (45°) along the D outline (a round cone would leave a ceiling over the flat)
    entry = k.edges().filter_by(lambda e: e.bounding_box().max.Z < 1e-6 and e.bounding_box().size.X < BORE_D + 0.1)
    k = chamfer(entry, BORE_ENTRY_CHAMFER)
    k -= cone
    # crush ribs: vertical, lower end a cone (lead-in, ~63° from horizontal -> printable)
    from build123d import Cone as _Cone
    rc = r - RIB_PROUD + RIB_D / 2
    for a in RIB_ANGLES:
        x, y = rc * math.cos(math.radians(a)), rc * math.sin(math.radians(a))
        lead = RIB_D
        k += Pos(x, y, RIB_Z0) * _Cone(0.01, RIB_D / 2, lead, align=(Align.CENTER, Align.CENTER, Align.MIN))
        k += Pos(x, y, RIB_Z0 + lead) * Cylinder(RIB_D / 2, BORE_DEPTH - RIB_Z0 - lead,
                                                 align=(Align.CENTER, Align.CENTER, Align.MIN))
    # pointer: front-face line pointing to the flat side (+Y), and a side groove (vertical) wider than a flute
    k -= Pos(0, 2.5 + (KNOB_D / 2 - 2.5) / 2 + 0.5, KNOB_L - POINTER_DEPTH) * \
        Pos(0, 0, 0) * extrude(Rectangle(POINTER_W, KNOB_D / 2 - 2.5 + 1.0), amount=POINTER_DEPTH + 0.1)
    k -= extrude(Plane.XY.offset(BED_CHAMFER) * Pos(0, KNOB_D / 2) * Rot(0, 0, 45) * Rectangle(1.4, 1.4),
                 amount=KNOB_L - BED_CHAMFER + 0.1)
    return k


def knob_at(x_axis):
    """Knob placed on the pot at x_axis, board frame (local +Z -> board -Y, local +Y -> board +Z)."""
    return Pos(x_axis, REAR_FACE_Y, POT["Z_axis"]) * Rot(90, 0, 0) * make_knob()


def knobs_in_board_frame():
    k = make_knob()
    return [Pos(x, REAR_FACE_Y, POT["Z_axis"]) * Rot(90, 0, 0) * k for x in POT["X_axis"]]


if __name__ == "__main__":
    k = make_knob()
    print("valid", k.is_valid, "volume", round(k.volume, 1), "L", round(KNOB_L, 2), "bbox", k.bounding_box())
