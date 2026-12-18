"""ML-HPA4 enclosure, Phase 6 (build123d). Parametric; run:  .venv/bin/python mech/enclosure.py

Concept (user decision D4: bottom tray + separate front and rear panel plates + U-shaped lid):
  * TRAY   = 2.5 mm floor (full 160 W footprint) with 4 printed standoff bosses (18 mm, M3 heat-set
             insert from the top, board screwed with M3x6 pan head), 4 low side blocks and 2 rear
             blocks with horizontal M3 heat-set inserts (lid and rear-plate screws), 2 countersunk
             rubber-foot recesses, floor vents.
  * FRONT PLATE = full-face 160 x 65 x 2.5, outer face flush with the case. It is bolted to the board
             by the jack ferrules and the pot/toggle nuts BEFORE the board goes in, so it may have
             features over the board footprint: a rim (bottom, top, sides). It is NOT fixed to the tray
             (Gate 6 G6-02): its bottom rim floats PLATE_FLOAT = 0.3 above the floor and the board on
             its 4 standoffs is the only datum of the board + plate unit. The rev-1 tabs with
             countersunk screws into the floor made a second, self-centring datum that fought the
             board screws through the panel parts; they were removed, not loosened, because the 11
             clamped bushings + ferrules already carry the plate (as on any panel-mount product), the
             lid V-key holds its top in Y, and no tab means no insert end cap to get wrong.
  * REAR PLATE = same face, fitted AFTER the board. Anything on it inside the board footprint
             (X 0..150, Y < 94) would have to pass through the board while it is lowered, so it has
             no bottom rim and no tabs: it is screwed at the bottom with 2 M3x8 button heads from the
             rear into the tray rear blocks (which sit under the board), and its top rim (Z 38..40,
             far above every part) is keyed by the lid.
  * LID    = U-shape (top + two sides), dropped on last. A 90° V-rib under the lid top drops into a
             V-groove in the top rim of each plate (locks the plate tops in Y), the side walls pass
             outside the plate side rims (locate in X), and 4 M3x8 button heads through the side walls
             go into the tray side blocks.
  Rejected: lid bosses screwed from below (hidden screws) - any boss on the inside of the lid wall
  needs ~7 mm but only 2.5 mm separates the wall from the board edge, so the boss would hit the
  board while the lid is lowered (found in the first iteration; fit_check.py now sweeps every
  insertion path).
  Why plates are separate (D4): the pot bushings (7 mm) and jack noses pass through the front plate
  while the board is 0.5 mm from the panels, so the board must be bolted to the front plate first and
  lowered in as one unit; a fixed front wall would need the board to slide 7 mm forward.
  Why inserts + screws, not snaps: PETG snaps creep and the lid is opened for service; heat-set
  inserts are the R7.3 requirement and survive repeated assembly.
  Assembly order (checked by fit_check.py, section 6): feet on the tray -> board + front plate
  (panel nuts finger-tight) lowered, board screwed down, then panel nuts tightened -> rear plate
  (down) -> lid (down). Also: 4 printed jack spacer rings (JACK_RING, interface.yaml rev 4).

Frames: geometry is built in the BOARD frame of mech/interface.yaml; exports use the enclosure frame
(board + enclosure_frame offset) for the assembly and the print orientation for each part.
All numbers below are either read from interface.yaml (IF[...]) or are named parameters with a reason.
"""
from __future__ import annotations

import copy
import math
import sys
from pathlib import Path

from build123d import (Align, Axis, Box, Compound, Cylinder, Location, Plane, Polygon, Pos, Rot,
                       SlotCenterToCenter, Text, chamfer, export_step, export_stl, extrude, Mesher,
                       RectangleRounded, fillet, Vector)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import board_model as bm  # noqa: E402

IF = bm.iface()
OUT = Path(__file__).resolve().parent / "out"

# ============================================================================ parameters
EXT = IF["enclosure"]["external"]                 # W 160, D 100, H 65   [REQ R7.3, user 2026-12-15]
WALL = IF["enclosure"]["wall"]                    # 2.5 everywhere      (>= 2.4 rule)
PP = IF["enclosure"]["panel_planes_board_frame"]
FRAME = IF["coordinate_system"]["enclosure_frame"]["rule"]
OFFSET = Vector(5.0, 3.0, 22.1)                   # enclosure = board + OFFSET (interface.yaml enclosure_frame)
assert "(5.0, 3.0, 22.1)" in FRAME, "interface.yaml enclosure_frame changed - update OFFSET"

X0, X1 = -OFFSET.X, -OFFSET.X + EXT["W"]          # -5 .. 155
Y0, Y1 = -OFFSET.Y, -OFFSET.Y + EXT["D"]          # -3 .. 97
Z0, Z1 = -OFFSET.Z, -OFFSET.Z + EXT["H"]          # -22.1 .. 42.9 (H 65, user 2026-12-15)
FRONT_IN, FRONT_OUT = PP["front_panel_inner_face_Y"], PP["front_panel_outer_face_Y"]
REAR_IN, REAR_OUT = PP["rear_panel_inner_face_Y"], PP["rear_panel_outer_face_Y"]
SIDE_IN = PP["side_inner_faces_X"]                # [-2.5, 152.5]
FLOOR_TOP = PP["floor_top_Z"]                     # -19.6
LID_IN_Z = PP["lid_inner_Z"]                      # 40.4
BOARD_T = IF["board"]["thickness"]
STANDOFF_H = IF["mounting_holes"]["standoff"]["height"]  # 18.0
assert abs(FLOOR_TOP + STANDOFF_H + BOARD_T) < 1e-6, "standoff + board must reach Z 0"

FIT = 0.2            # sliding/plug clearance between printed parts (FDM PETG, 0.4 nozzle)
HOLE_TOL = 0.3       # +0.3 mm FDM hole tolerance (brief Phase 6)
EDGE_BREAK = 1.0     # >= 1 mm edge break on all exposed edges (brief); chamfer where the edge is on the bed
TOP_EDGE = 2.0       # lid top-side edges (on the bed when printed) chamfer 2 x 45°

# heat-set inserts: ruthex RX-M3x5.7 (or equivalent), hole Ø4.0, L 5.7, min wall 1.6
# [interface.yaml rev 4 mounting_holes.standoff.insert, source INS]
INSERT_HOLE_D = 4.0
INSERT_L = 5.7
INSERT_HOLE_DEPTH = 6.5          # insert length + 0.8 for melt overflow
M3_CLEAR = 3.4                   # M3 clearance through hole (ISO 273 medium 3.4)
BOSS_D = 9.0                     # interface.yaml keepout_bottom 10.0 = boss 9 + 0.5
BOSS_FILLET = 1.5

# rubber feet: self-adhesive bumper Ø12 x 3 [interface.yaml rubber_feet ASSUME]
FOOT_D, FOOT_RECESS = 12.6, 0.6
FOOT_XY = [(8.0, 7.0), (142.0, 7.0), (8.0, 87.0), (142.0, 87.0)]   # board frame; >= 0.7 mm from the floor edges, clear of screws (checked)

# plate locating rim and tabs
RIM_T = 2.0                      # rim thickness
RIM_D = 3.0                      # rim depth behind the plate (bottom and side rims)
TOP_RIM_D = 5.0                  # top rim is deeper: it carries the V-groove for the lid key
SIDE_RIM_Z0 = 3.0                # side rims start 3 mm above the board top (>= 2 mm from the board edge)
KEY_DEPTH = 1.0                  # 90° V key: lid rib depth into the top rim groove (45° flanks, printable both ways)
PLATE_FLOAT = 0.3                # front-plate bottom rim above the floor top: no second datum (Gate 6 G6-02)
LEAD_IN = 0.5                    # 45° lead-in on the tray block top edges that the lid / rear plate slide past (Gate 6 N7)

# tray blocks for horizontal inserts (all below the board: top Z -11.6, board bottom -1.6)
SCREW_Z = FLOOR_TOP + 4.0        # insert axis height (2.0 mm material below the Ø4 hole)
BLOCK_H = 8.0                    # Z -19.6 .. -11.6
SIDE_BLOCK_Y = [16.0, 66.0]      # lid screws; clear of the H1/H2 boss root fillet (Y 22.0) and the plate rims
SIDE_BLOCK_DX = 7.0              # from the lid inner face inward (insert 5.7 + 0.8 + 0.5)
SIDE_BLOCK_W = 10.0
REAR_BLOCK_X = [30.0, 120.0]     # rear-plate screws; clear of H3/H4, pots (front) and the floor vents
REAR_BLOCK_DY = 8.0
REAR_BLOCK_W = 10.0

# vents (slot widths < 3.5 mm: finger-safe, below the USB-C plug size)
# rev 4 (Gate 6 N4): both fields extended right over the power block (U3-U7 at X ~143.5, Y 45-78).
# Floor stops at X 138: a slot at 144 would cut the H2 boss root (X 145.5, Y 28, r 6.0).
FLOOR_VENT = dict(w=2.5, l=36.0, y_c=47.0, x_from=30.0, x_to=132.0, pitch=6.0)   # x_to 132: a slot at 138 left only 0.58 mm web to the H2 boss fillet (fit_check 4b); the power block gets the lid-top vents (to X 147, Gate 6 N4)
LID_TOP_VENT = dict(w=3.0, l=40.0, y_c=55.0, x_from=27.0, x_to=147.0, pitch=8.0)
LID_SIDE_VENT = dict(w=2.4, z0=13.0, z1=31.0,   # z moved down 15 with the lid top (H 80 -> 65); same 18 mm slots, ends 9.4 below the lid inner top as before
                     y_from=24.0, y_to=72.0, pitch=6.0)

# panel openings (Ø = datasheet + HOLE_TOL)
FP = IF["front_panel"]["parts"]
# rev 4 (Gate 6 G6-01): enlarged beyond +0.3 for plate shrink / THT float / pot Z stack; every hole is
# covered by its hardware (coverage checked in fit_check.py section 3)
JACK_HOLE_D = FP["jack"]["panel_hole_diameter"]       # 12.0 (ferrule + Ø15.5 spacer ring cover it)
POT_HOLE_D = FP["pot"]["panel_hole_diameter"]         # 7.8  (washer Ø12 / nut A/F 10); no anti-rotation tab [DS-ALPS drawing 2]
TOG_HOLE_D = FP["toggle"]["panel_hole_diameter"]      # 5.6  (nut A/F 7.0 + lock washer)
JACK_RING = FP["jack"]["spacer_ring"]                 # printed spacer ring ID 11.7 / OD 15.5 / 1.2
USB = IF["rear_panel"]["usb_c"]
USB_OPEN = USB["panel_opening"]["overmold_pocket"]    # 13.0 x 7.0 r1.5, full plate thickness
LP = IF["rear_panel"]["led"]["light_pipe"]
LED_HOLE_D = LP["hole_D"]                            # Ø3 light pipe + 0.3 (decision D3)
LED_HOLE_FLAT = LP["hole_flat_from_axis"]            # D-hole flat 1.25 above the axis keys the rod (Gate 6 N2)
assert abs(LP["flat_from_axis"] - bm.LIGHTPIPE_FLAT) < 1e-9 and abs(LP["D"] - bm.LIGHTPIPE_D) < 1e-9

# labels (debossed into the outer face; the face prints on the bed)
TEXT_DEPTH = 0.6
JACK_NUM_SIZE = 6.0
TOGGLE_TXT_SIZE = 5.0           # font size -> 3.6 mm cap height in Arial Bold (measured); 5.6 (4.0 cap) does not fit beside
                                # the jack-n ferrule, 14.5 from the toggle
TOGGLE_TXT = ("1", "OFF", None) # user 2026-12-15 (Gate 6 N1): lever left = 1, centre = OFF (mute), right = n (None = output no.)
# Arranged as an arc over the lever, not one row: "1 OFF n" in one line (17.7 wide) only fits with 1 mm gaps and then reads
# "1OFF2", level with the jack numbers. Positions are glyph-box centres relative to the toggle axis; fit_check "front labels"
# proves >= 1.0 mm to every ferrule / nut / knob and >= 0.8 mm between labels.
TOGGLE_SIDE_DX = 4.6            # "1" / "n" left and right of the lever
TOGGLE_SIDE_DZ = 7.5            #   above the axis: clears the nut corner (r 4.04) by 2.5
TOGGLE_OFF_DZ = 12.0            # "OFF" centred over the lever, one line higher
REAR_TXT_SIZE = 4.5
NAME_TXT = "ML-HPA4"              # device name (user 2026-12-18; earlier name: HPA-4)
NAME_SIZE = 7.0
NAME_Z = 31.5                   # model name: between the jack numbers (top Z 22.7) and the plate top (42.9)
FONT = "Arial"
FONT_STYLE_BOLD = True


# ============================================================================ helpers
def box(x0, x1, y0, y1, z0, z1):
    return Pos(x0, y0, z0) * Box(x1 - x0, y1 - y0, z1 - z0, align=(Align.MIN, Align.MIN, Align.MIN))


def cyl_z(d, x, y, z0, z1):
    return Pos(x, y, min(z0, z1)) * Cylinder(d / 2, abs(z1 - z0), align=(Align.CENTER, Align.CENTER, Align.MIN))


def cyl_y(d, x, z, y0, y1):
    return bm._cyl_y(d, y0, y1, x, z)


def text_on_front(txt, size, x, z, y_face):
    """Debossed text on a face whose outward normal is -Y (front); reads correctly from the front."""
    from build123d import FontStyle
    t = Text(txt, size, font=FONT, font_style=FontStyle.BOLD if FONT_STYLE_BOLD else FontStyle.REGULAR,
             align=(Align.CENTER, Align.CENTER))
    pl = Plane(origin=(x, y_face, z), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
    sk = pl * t
    return extrude(sk, amount=TEXT_DEPTH, dir=(0, 1, 0)) + extrude(sk, amount=0.1, dir=(0, -1, 0))


def text_on_rear(txt, size, x, z, y_face):
    from build123d import FontStyle
    t = Text(txt, size, font=FONT, font_style=FontStyle.BOLD if FONT_STYLE_BOLD else FontStyle.REGULAR,
             align=(Align.CENTER, Align.CENTER))
    pl = Plane(origin=(x, y_face, z), x_dir=(-1, 0, 0), z_dir=(0, 1, 0))
    sk = pl * t
    return extrude(sk, amount=TEXT_DEPTH, dir=(0, -1, 0)) + extrude(sk, amount=0.1, dir=(0, 1, 0))


def diamond_slot_x(x_face0, x_face1, y, z0, z1, w):
    """Vertical slot through a side wall (normal X) with 90° pointed ends: no bridge when printed
    with the slot vertical."""
    pts = [(y - w / 2, z0 + w / 2), (y, z0), (y + w / 2, z0 + w / 2),
           (y + w / 2, z1 - w / 2), (y, z1), (y - w / 2, z1 - w / 2)]
    pl = Plane(origin=(x_face0, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
    return extrude(pl * Polygon(*pts, align=None), amount=x_face1 - x_face0, dir=(1, 0, 0))


def slot_z(x, y_c, l, w, z0, z1):
    """Straight slot along Y through a horizontal plate."""
    sk = Plane.XY.offset(z0) * Pos(x, y_c) * Rot(0, 0, 90) * SlotCenterToCenter(l - w, w)
    return extrude(sk, amount=z1 - z0)


def frange(a, b, step):
    n = int(round((b - a) / step))
    return [a + i * step for i in range(n + 1)]


# ============================================================================ parts
FLOOR_Y0, FLOOR_Y1 = FRONT_IN + FIT, REAR_IN - FIT       # floor / lid stop 0.2 short of the plates
LID_Z0 = FLOOR_TOP


def lid_screws():
    """(x_face, y, z, direction) of the 4 lid screws: through the lid side wall into the tray side blocks."""
    out = []
    for y in SIDE_BLOCK_Y:
        out.append((SIDE_IN[0], y, SCREW_Z, +1))
        out.append((SIDE_IN[1], y, SCREW_Z, -1))
    return out


def rear_screws():
    return [(x, REAR_IN, SCREW_Z) for x in REAR_BLOCK_X]


def cyl_x(d, y, z, x0, x1):
    from build123d import Rot as _R
    lo, hi = min(x0, x1), max(x0, x1)
    return Pos(lo, y, z) * _R(0, 90, 0) * Cylinder(d / 2, hi - lo, align=(Align.CENTER, Align.CENTER, Align.MIN))


def mounting_xy():
    return [(h["X"], h["Y"]) for h in IF["mounting_holes"]["positions"].values()]


def make_tray():
    floor = box(X0, X1, FLOOR_Y0, FLOOR_Y1, Z0, FLOOR_TOP)
    # edge break: bottom edges along Y (exposed at the sides); the end edges are hidden by the plates
    bottom_side_edges = floor.edges().filter_by(Axis.Y).group_by(Axis.Z)[0]
    floor = chamfer(bottom_side_edges, EDGE_BREAK)
    bosses = None
    for (x, y) in mounting_xy():
        b = cyl_z(BOSS_D, x, y, FLOOR_TOP - 0.01, FLOOR_TOP + STANDOFF_H)
        bosses = b if bosses is None else bosses + b
    tray = floor + bosses
    # concave fillet at each boss root (stronger, no overhang)
    try:
        root = tray.edges().filter_by(lambda e: abs(e.center().Z - FLOOR_TOP) < 1e-3 and e.geom_type.name == "CIRCLE")
        tray = fillet(root, BOSS_FILLET)
    except Exception as exc:  # fillet is cosmetic; report and continue
        print("warning: boss root fillet skipped:", exc)
    top_z = FLOOR_TOP + STANDOFF_H
    for (x, y) in mounting_xy():
        tray -= cyl_z(INSERT_HOLE_D, x, y, top_z - INSERT_HOLE_DEPTH, top_z + 0.1)
        tray -= cyl_z(2.6, x, y, top_z - INSERT_HOLE_DEPTH - 3.0, top_z - INSERT_HOLE_DEPTH + 0.01)  # screw run-out
    # side blocks (lid screws, insert axis X) and rear blocks (rear-plate screws, insert axis Y)
    for (xf, y, z, s) in lid_screws():
        x0, x1 = (xf, xf + SIDE_BLOCK_DX) if s > 0 else (xf - SIDE_BLOCK_DX, xf)
        b = box(x0, x1, y - SIDE_BLOCK_W / 2, y + SIDE_BLOCK_W / 2, FLOOR_TOP - 0.01, FLOOR_TOP + BLOCK_H)
        b = chamfer(b.edges().filter_by(Axis.Y).filter_by(
            lambda e: abs(e.center().X - xf) < 1e-6 and abs(e.center().Z - (FLOOR_TOP + BLOCK_H)) < 1e-6), LEAD_IN)
        tray += b
    for (x, yf, z) in rear_screws():
        # block face = rear plate inner face (datum for the plate); the floor is extended under it by FIT
        b = box(x - REAR_BLOCK_W / 2, x + REAR_BLOCK_W / 2, yf - REAR_BLOCK_DY, yf, Z0, FLOOR_TOP + BLOCK_H)
        b = chamfer(b.edges().filter_by(Axis.X).filter_by(
            lambda e: abs(e.center().Y - yf) < 1e-6 and abs(e.center().Z - (FLOOR_TOP + BLOCK_H)) < 1e-6), LEAD_IN)
        tray += b
    for (xf, y, z, s) in lid_screws():
        tray -= cyl_x(INSERT_HOLE_D, y, z, xf - s * 0.1, xf + s * INSERT_HOLE_DEPTH)
    for (x, yf, z) in rear_screws():
        tray -= cyl_y(INSERT_HOLE_D, x, z, yf + 0.1, yf - INSERT_HOLE_DEPTH)
    for (x, y) in FOOT_XY:
        tray -= cyl_z(FOOT_D, x, y, Z0 - 0.1, Z0 + FOOT_RECESS)
    v = FLOOR_VENT
    for x in frange(v["x_from"], v["x_to"], v["pitch"]):
        tray -= slot_z(x, v["y_c"], v["l"], v["w"], Z0 - 0.1, FLOOR_TOP + 0.1)
    return tray


def make_lid():
    y0, y1 = FLOOR_Y0, FLOOR_Y1
    outer = box(X0, X1, y0, y1, LID_Z0, Z1)
    top_edges = outer.edges().filter_by(Axis.Y).group_by(Axis.Z)[-1]
    outer = chamfer(top_edges, TOP_EDGE)
    inner = box(SIDE_IN[0], SIDE_IN[1], y0 - 1, y1 + 1, LID_Z0 - 1, LID_IN_Z)
    lid = outer - inner
    # screw holes for the 4 side screws (M3 clearance, horizontal: self-supporting Ø3.4)
    for (xf, y, z, sgn) in lid_screws():
        xo = X0 if sgn > 0 else X1
        lid -= cyl_x(M3_CLEAR, y, z, xo - 0.1 * sgn, xf + 0.1 * sgn)
    # V-key ribs under the top, one per plate, into the V-groove of the plate top rim
    for yk in key_y():
        # apex KEY_DEPTH below the rim top (LID_IN_Z - FIT), widening up into the lid top
        z_apex = LID_IN_Z - FIT - KEY_DEPTH
        lid += v_prism_x(SIDE_IN[0] + FIT + RIM_T + FIT, SIDE_IN[1] - FIT - RIM_T - FIT, yk, z_apex, LID_IN_Z + 0.01 - z_apex, True)
    v = LID_TOP_VENT
    for x in frange(v["x_from"], v["x_to"], v["pitch"]):
        lid -= slot_z(x, v["y_c"], v["l"], v["w"], LID_IN_Z - 0.1, Z1 + 0.1)
    v = LID_SIDE_VENT
    for y in frange(v["y_from"], v["y_to"], v["pitch"]):
        lid -= diamond_slot_x(X0 - 0.1, SIDE_IN[0] + 0.1, y, v["z0"], v["z1"], v["w"])
        lid -= diamond_slot_x(SIDE_IN[1] - 0.1, X1 + 0.1, y, v["z0"], v["z1"], v["w"])
    return lid


def key_y():
    """Y of the V-key centre line for the front and rear plate (middle of the top rim)."""
    return [FRONT_IN + TOP_RIM_D / 2, REAR_IN - TOP_RIM_D / 2]


def v_prism_x(x0, x1, y, z_apex, half_w, opens_up):
    """90° V prism along X, apex at z_apex (bottom), widening upward to half_w at z_apex + half_w.
    Used both as the lid key rib (hanging from the lid top) and as the groove cutter in the rim top."""
    pts = [(y, z_apex), (y - half_w, z_apex + half_w), (y + half_w, z_apex + half_w)]
    pl = Plane(origin=(x0, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
    return extrude(pl * Polygon(*pts, align=None), amount=x1 - x0, dir=(1, 0, 0))


def plate_blank(y_out, y_in, inward, bottom_rim=True):
    """Full-face plate + locating rim. inward = +1 (front) or -1 (rear)."""
    ylo, yhi = min(y_out, y_in), max(y_out, y_in)
    p = box(X0, X1, ylo, yhi, Z0, Z1)
    # corners matching the lid top chamfer and the floor bottom chamfer
    vert_y = p.edges().filter_by(Axis.Y)
    top = vert_y.group_by(Axis.Z)[-1]
    p = chamfer(top, TOP_EDGE)
    vert_y = p.edges().filter_by(Axis.Y)
    p = chamfer(vert_y.group_by(Axis.Z)[0], EDGE_BREAK)
    # outer face perimeter edge break (face on the bed -> 45° chamfer)
    outer_face = p.faces().sort_by(Axis.Y)[0 if inward > 0 else -1]
    p = chamfer(outer_face.edges(), EDGE_BREAK)

    def yr(depth):
        a, b = y_in, y_in + inward * depth
        return min(a, b), max(a, b)
    xi0, xi1 = SIDE_IN[0] + FIT, SIDE_IN[1] - FIT
    zt1 = LID_IN_Z - FIT
    rim = box(xi0, xi1, *yr(TOP_RIM_D), zt1 - RIM_T, zt1)                            # top
    rim += box(xi0, xi0 + RIM_T, *yr(RIM_D), SIDE_RIM_Z0, zt1)                        # left
    rim += box(xi1 - RIM_T, xi1, *yr(RIM_D), SIDE_RIM_Z0, zt1)                        # right
    if bottom_rim:
        rim += box(xi0, xi1, *yr(RIM_D), FLOOR_TOP + PLATE_FLOAT, FLOOR_TOP + PLATE_FLOAT + RIM_T)  # bottom (floats 0.3)
    p += rim
    # V-groove for the lid key (open at the top of the rim; 45° flanks)
    yk = y_in + inward * TOP_RIM_D / 2
    # groove apex FIT*sqrt(2) below the rib apex -> 0.2 mm normal clearance on both 45° flanks
    z_apex = zt1 - KEY_DEPTH - FIT * math.sqrt(2)
    p -= v_prism_x(xi0 + RIM_T, xi1 - RIM_T, yk, z_apex, zt1 + 0.5 - z_apex, True)
    return p


def make_front_plate():
    p = plate_blank(FRONT_OUT, FRONT_IN, +1)
    yo, yi = FRONT_OUT - 0.1, FRONT_IN + 0.1
    for x in FP["jack"]["X_axis"]:
        p -= cyl_y(JACK_HOLE_D, x, FP["jack"]["Z_axis"], yo, yi)
    for x in FP["pot"]["X_axis"]:
        p -= cyl_y(POT_HOLE_D, x, FP["pot"]["Z_axis"], yo, yi)
    for x in FP["toggle"]["X_axis"]:
        p -= cyl_y(TOG_HOLE_D, x, FP["toggle"]["Z_axis"], yo, yi)
    # labels
    zj = FP["jack"]["Z_axis"] + bm.JACK_FERRULE_D / 2 + 1.5 + JACK_NUM_SIZE / 2   # above the ferrule
    for i, x in enumerate(FP["jack"]["X_axis"]):
        p -= text_on_front(str(i + 1), JACK_NUM_SIZE, x, zj, FRONT_OUT)
    for txt, size, x, z in toggle_labels():
        p -= text_on_front(txt, size, x, z, FRONT_OUT)
    p -= text_on_front(NAME_TXT, NAME_SIZE, (X0 + X1) / 2, NAME_Z, FRONT_OUT)
    return p


def text_size(txt, size):
    """(width, height) of the glyph box, measured on the font."""
    from build123d import FontStyle
    b = Text(txt, size, font=FONT, font_style=FontStyle.BOLD if FONT_STYLE_BOLD else FontStyle.REGULAR,
             align=(Align.CENTER, Align.CENTER)).bounding_box()
    return b.max.X - b.min.X, b.max.Y - b.min.Y


def toggle_labels():
    """[(txt, size, x_centre, z_centre)] for the "1 OFF n" legends (arc over each toggle lever)."""
    out = []
    zt = FP["toggle"]["Z_axis"]
    for n, x in zip((2, 3, 4), FP["toggle"]["X_axis"]):
        l, c, r = (t or str(n) for t in TOGGLE_TXT)
        out += [(l, TOGGLE_TXT_SIZE, x - TOGGLE_SIDE_DX, zt + TOGGLE_SIDE_DZ), (c, TOGGLE_TXT_SIZE, x, zt + TOGGLE_OFF_DZ),
                (r, TOGGLE_TXT_SIZE, x + TOGGLE_SIDE_DX, zt + TOGGLE_SIDE_DZ)]
    return out


def usb_opening(x, z, y0, y1):
    w, h, r = USB_OPEN["W"], USB_OPEN["H"], USB_OPEN["corner_radius"]
    pl = Plane(origin=(x, min(y0, y1), z), x_dir=(1, 0, 0), z_dir=(0, 1, 0))
    return extrude(pl * RectangleRounded(w, h, r), amount=abs(y1 - y0))


def make_rear_plate():
    p = plate_blank(REAR_OUT, REAR_IN, -1, bottom_rim=False)
    for (x, yf, z) in rear_screws():
        p -= cyl_y(M3_CLEAR, x, z, REAR_IN - 0.1, REAR_OUT + 0.1)
    yo, yi = REAR_OUT + 0.1, REAR_IN - 0.1
    for ref, x in USB["X_center"].items():
        p -= usb_opening(x, USB["Z_axis"], yi, yo)
    led = IF["rear_panel"]["led"]["position"]
    lz = bm.lightpipe_axis_z()
    p -= cyl_y(LED_HOLE_D, led["X"], lz, yi, yo) - box(led["X"] - 3, led["X"] + 3, yi - 1, yo + 1, lz + LED_HOLE_FLAT, lz + 3)
    ztxt = USB["Z_axis"] + USB_OPEN["H"] / 2 + 1.8 + REAR_TXT_SIZE / 2
    for ref, x in USB["X_center"].items():
        txt = IF["rear_panel"]["usb_c"]["refs"][ref]           # 'USB' / '5V DC'  [REQ R7.2]
        p -= text_on_rear(txt, REAR_TXT_SIZE, x, ztxt, REAR_OUT)
    return p


def make_jack_spacer():
    """Printed PETG jack spacer ring (print 4), Gate 6 G6-03. Built in its print orientation (flat on
    the bed). 1.2 thick, so no edge break: it is hidden under the Ø15.7 ferrule flange."""
    r = JACK_RING
    return cyl_z(r["OD"], 0, 0, 0, r["T"]) - cyl_z(r["ID"], 0, 0, -0.1, r["T"] + 0.1)


# ============================================================================ orientation
def to_enclosure(shape):
    return Pos(OFFSET.X, OFFSET.Y, OFFSET.Z) * shape


PRINT_ROT = {   # rotation that puts each part in its print orientation (then dropped onto the bed)
    "tray": Rot(0, 0, 0),         # floor on the bed, bosses up
    "lid": Rot(180, 0, 0),        # top on the bed, walls up (side vents vertical, bosses with 45° chamfers)
    "front_plate": Rot(90, 0, 0), # outer face on the bed (-Y -> -Z); rim and tabs up
    "rear_plate": Rot(-90, 0, 0), # outer face on the bed (+Y -> -Z)
}


def to_print(name, shape):
    s = PRINT_ROT[name] * shape
    bb = s.bounding_box()
    return Pos(-bb.min.X - bb.size.X / 2, -bb.min.Y - bb.size.Y / 2, -bb.min.Z) * s


def build_all():
    return {
        "tray": make_tray(),
        "lid": make_lid(),
        "front_plate": make_front_plate(),
        "rear_plate": make_rear_plate(),
    }


def export_part(name, shape_print):
    OUT.mkdir(parents=True, exist_ok=True)
    export_step(shape_print, str(OUT / f"{name}.step"))
    export_stl(shape_print, str(OUT / f"{name}.stl"), tolerance=0.02, angular_tolerance=0.1)
    write_3mf(shape_print, OUT / f"{name}.3mf")


def write_3mf(shape, path, tol=0.02, ang=0.1):
    """Minimal 3MF writer (core spec: one mesh object, mm). build123d's Mesher rejects some of these
    meshes ('mesh is invalid') because of near-degenerate triangles, so the mesh is welded here:
    vertices merged on a 1e-4 mm grid and zero-area triangles dropped."""
    import zipfile
    verts, tris = shape.tessellate(tol, ang)
    key, idx, vout = {}, [], []
    for v in verts:
        k = (round(v.X, 4), round(v.Y, 4), round(v.Z, 4))
        if k not in key:
            key[k] = len(vout)
            vout.append(k)
        idx.append(key[k])
    tout = []
    for a, b, c in tris:
        a, b, c = idx[a], idx[b], idx[c]
        if a != b and b != c and a != c:
            tout.append((a, b, c))
    vx = "".join(f'<vertex x="{x}" y="{y}" z="{z}"/>' for x, y, z in vout)
    tx = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in tout)
    model = ('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" '
             'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"><resources><object id="1" type="model">'
             f'<mesh><vertices>{vx}</vertices><triangles>{tx}</triangles></mesh></object></resources>'
             '<build><item objectid="1"/></build></model>')
    ct = ('<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" Id="rel0" '
            'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", model)


def main():
    import time
    t = time.time()
    parts = build_all()
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import knob
    knob_print = knob.make_knob()
    for name, s in parts.items():
        assert s.is_valid, f"{name} is not a valid solid"
        export_part(name, to_print(name, s))
        print(f"{name}: volume {s.volume / 1000:.1f} cm3, built+exported ({time.time() - t:.0f} s)")
    export_part("knob", knob_print)
    export_part("jack_spacer", make_jack_spacer())
    # assembly (enclosure frame): enclosure parts + 4 knobs + board assembly
    asm_children = []
    for name, s in parts.items():
        c = to_enclosure(s)
        c.label = name
        asm_children.append(c)
    for i, k in enumerate(knob.knobs_in_board_frame()):
        c = copy.deepcopy(to_enclosure(k))       # own TShape -> own STEP label (Gate 6 N6)
        c.label = f"knob_{i + 1}"
        asm_children.append(c)
    board = []
    for nm, (s, cat) in bm.board_assembly(FRONT_OUT, REAR_OUT).items():
        c = to_enclosure(s)
        c.label = nm
        board.append(c)
    bc = Compound(children=board)
    bc.label = "hpa4_board_assembly"
    asm_children.append(bc)
    asm = Compound(children=asm_children)
    asm.label = "ML-HPA4_enclosure_assembly"
    export_step(asm, str(OUT / "hpa4_enclosure_assembly.step"))
    print(f"assembly exported ({time.time() - t:.0f} s)")
    import json
    (OUT / "manifest.json").write_text(json.dumps({"sources": bm.content_stamp(bm.STAMP_SOURCES)}, indent=1) + "\n")
    return parts


# ============================================================================ renders
COLORS = {
    "tray": (95, 115, 145), "lid": (150, 160, 178), "front_plate": (72, 84, 102), "rear_plate": (72, 84, 102),
    "knob": (45, 45, 48), "pcb": (30, 115, 65), "smd": (70, 70, 72), "jack": (40, 40, 42), "pot": (175, 175, 185),
    "spacer": (205, 185, 110), "toggle": (205, 60, 55), "lever": (215, 215, 220), "usb": (195, 195, 205),
    "led": (250, 160, 40), "lightpipe": (150, 210, 255), "hardware": (205, 205, 212),
}


def _section(shape, x_cut, keep_below=True):
    bb = shape.bounding_box()
    if keep_below and bb.max.X <= x_cut:
        return shape
    if not keep_below and bb.min.X >= x_cut:
        return shape
    if (keep_below and bb.min.X >= x_cut) or (not keep_below and bb.max.X <= x_cut):
        return None
    big = box(x_cut - 1000, x_cut, -1000, 1000, -1000, 1000) if keep_below else box(x_cut, x_cut + 1000, -1000, 1000, -1000, 1000)
    r = shape & big
    return r if r.volume > 1e-6 else None


def scene_shapes(parts, tol=0.08):
    """[(name, shape, category, tessellation tolerance)] for the whole scene (board frame)."""
    import knob
    out = [(n, s, n, tol) for n, s in parts.items()]
    out += [(f"knob{i}", k, "knob", tol) for i, k in enumerate(knob.knobs_in_board_frame())]
    for nm, (s, cat) in bm.board_assembly(FRONT_OUT, REAR_OUT).items():
        out.append((nm, s, cat, 0.15 if cat in ("smd", "pcb") else tol))
    return out


def render_views(parts):
    import time
    import render
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    shapes = scene_shapes(parts)
    cache = {nm: render.tess(s, t) for nm, s, cat, t in shapes}
    print(f"tessellated {len(shapes)} shapes in {time.time() - t0:.0f} s", flush=True)

    def items(with_lid=True, x_cut=None):
        out = []
        for nm, s, cat, t in shapes:
            if nm == "lid" and not with_lid:
                continue
            tri = cache[nm]
            if x_cut is not None:
                bb = s.bounding_box()
                if bb.min.X >= x_cut:
                    continue
                if bb.max.X > x_cut:
                    cut = _section(s, x_cut)
                    if cut is None:
                        continue
                    tri = render.tess(cut, t)
            out.append((tri, COLORS[cat]))
        return out

    full, open_ = items(True), items(False)
    views = {
        "render_iso.png": (full, (0.55, 0.75, -0.42), (0, 0, 1), "Isometric, front-left (closed, knobs fitted)"),
        "render_iso_rear.png": (full, (-0.5, -0.75, -0.42), (0, 0, 1), "Isometric, rear-right (closed)"),
        "render_iso_open.png": (open_, (0.55, 0.75, -0.55), (0, 0, 1), "Isometric, lid hidden"),
        "render_top.png": (full, (0, 0, -1), (0, 1, 0), "Top view (closed)"),
        "render_front.png": (full, (0, 1, 0), (0, 0, 1), "Front view"),
        "render_rear.png": (full, (0, -1, 0), (0, 0, 1), "Rear view"),
        "render_top_open.png": (open_, (0, 0, -1), (0, 1, 0), "Top view, lid hidden"),
        "render_bottom.png": (full, (0, 0, 1), (0, 1, 0), "Bottom view"),
    }
    for fn, (it, v, u, title) in views.items():
        render.render(it, v, u, OUT / fn, title=title)
        print("render", fn, flush=True)
    jx = FP["jack"]["X_axis"][1]
    px = FP["pot"]["X_axis"][1]
    for fn, xc, title in (("render_section_jack.png", jx, f"Section X = {jx} (jack J601 axis), looking -X"),
                          ("render_section_pot.png", px, f"Section X = {px} (pot RV601 / knob axis), looking -X")):
        it = items(True, x_cut=xc)
        render.render(it, (-1, 0, 0), (0, 0, 1), OUT / fn, title=title)
        render.render(it, (-1, 0, 0), (0, 0, 1), OUT / fn.replace(".png", "_detail.png"), title=title + " (detail)",
                      extent=(-30, 12, -24, 20))
        print("render", fn, flush=True)
    print(f"renders done in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    parts = main()
    if "--no-render" not in sys.argv:
        render_views(parts)
