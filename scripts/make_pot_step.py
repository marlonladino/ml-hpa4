#!/usr/bin/env python3
"""Datasheet STEP model of the Alps RK09712200HA pot for the board STEP (Gate 6 N14).

The EasyEDA model RES-ADJ-TH_RK0971221XXX.step is a generic RK097 with a 14 mm shaft. It also draws an M7 nut (A/F 12)
and a washer, which sit inside the front-panel plane in the board STEP. This model is built from the Alps drawing only,
with no hardware:
  [DS-ALPS] Alps Alpine RK097 catalog (Update 2510), drawing No.2 (= RK09712200HA), p.2, URL in mech/interface.yaml.
    body W 9.5, 6.5 below + 4.85 above the shaft axis (11.35), 9.55 behind the mounting surface
    bushing M7 x 0.75, LB = 7; shaft Ø6, L1 = 20 from the mounting surface; flat 4.5 across, l = 12 from the tip
    terminals 0.9 wide, 3.5 below the seating plane; rows 5.0 / 7.5 behind the mounting surface, 3 per row on 2.5 pitch
  [STEP-MEAS] terminal thickness 0.3: not on the drawing, measured on the EasyEDA model (z = -2 section: 0.90 x 0.30).
Simplifications (envelope, not detail): the body is the 9.5 x 11.35 x 9.55 box (frame tabs, rivets and the 0.8 frame ear
are not drawn); the M7 thread and the tip chamfer C1 (no value on the drawing) are not drawn; the flat faces away from the
terminals as in the side view (the real flat angle depends on the shaft position).

Frame = KiCad model frame of footprint lcsc:RES-ADJ-TH_RK0971221XXX (model x = fp x, model y = -fp y, mm):
  mounting surface at y = -9.37 (interface.yaml footprint_origin: fp (0,0) is 9.37 behind it), shaft toward -y,
  z = 0 is the seating plane, z > 0 away from the board, shaft axis at z = 6.5, terminals down to z = -3.5.
So the KiCad offset is (0, 0, spacer thickness) and the seat correction is POT_STEP_SEAT = -0.064 in scripts/gen_pcb.py: it compensates kicad-cli 10 seating bottom models 0.085 outside its 1.494 STEP board body, not the pot.

Run: .venv/bin/python scripts/make_pot_step.py   -> hw/libs/hpa4_3d/RK09712200HA_hpa4.step
"""
from pathlib import Path

from build123d import Align, Box, Color, Compound, Cylinder, Pos, Rot, export_step

OUT = Path(__file__).resolve().parent.parent / "hw" / "libs" / "hpa4_3d" / "RK09712200HA_hpa4.step"

MF = -9.37                    # mounting surface, model y [interface.yaml footprint_origin]
AX = 6.5                      # shaft axis above the seating plane [DS-ALPS]
W, H, D = 9.5, 6.5 + 4.85, 9.55   # body [DS-ALPS]
LB, L1, FLAT_L, FLAT = 7.0, 20.0, 12.0, 4.5   # [DS-ALPS]
BUSH_D, SHAFT_D = 7.0, 6.0    # [DS-ALPS] M7, Ø6
PIN_W, PIN_T, PIN_L = 0.9, 0.3, 3.5   # [DS-ALPS] 0.9, 3.5; [STEP-MEAS] 0.3
PIN_ROWS = (MF + 5.0, MF + 7.5)       # [DS-ALPS] mounting-hole drawing
PIN_X = (-2.5, 0.0, 2.5)


def cyl_y(d, y0, y1):
    """Cylinder on the shaft axis from y0 to y1 (y1 < y0)."""
    return Pos(0, (y0 + y1) / 2, AX) * Rot(90, 0, 0) * Cylinder(d / 2, abs(y0 - y1))


def build():
    body = Pos(0, MF + D / 2, H / 2) * Box(W, D, H)
    bush = cyl_y(BUSH_D, MF, MF - LB)
    shaft = cyl_y(SHAFT_D, MF - LB, MF - L1)
    flat_cut = Pos(0, MF - L1 + FLAT_L / 2, AX + (FLAT - SHAFT_D / 2)) * Box(SHAFT_D + 1, FLAT_L, SHAFT_D,
                                                                               align=(Align.CENTER, Align.CENTER, Align.MIN))
    shaft = shaft - flat_cut
    pins = [Pos(x, y, 0) * Box(PIN_W, PIN_T, PIN_L, align=(Align.CENTER, Align.CENTER, Align.MAX))
            for y in PIN_ROWS for x in PIN_X]
    parts = []
    for name, s, col in (("body", body, (0.25, 0.25, 0.28)), ("bushing", bush, (0.80, 0.80, 0.78)),
                         ("shaft", shaft, (0.85, 0.85, 0.85))):
        s.label, s.color = name, Color(*col)
        parts.append(s)
    for i, p in enumerate(pins):
        p.label, p.color = f"pin{i + 1}", Color(0.85, 0.75, 0.45)
        parts.append(p)
    return Compound(children=parts, label="RK09712200HA_hpa4")


if __name__ == "__main__":
    c = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    export_step(c, str(OUT))
    bb = c.bounding_box()
    print(f"wrote {OUT}\n  bbox x {bb.min.X:.3f}..{bb.max.X:.3f} y {bb.min.Y:.3f}..{bb.max.Y:.3f} z {bb.min.Z:.3f}..{bb.max.Z:.3f}")
    print(f"  solids {len(c.solids())}, volume {sum(s.volume for s in c.solids()):.2f} mm3")
