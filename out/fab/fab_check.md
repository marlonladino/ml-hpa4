# Fabrication file checks (scripts/check_fab.py, parsed from out/fab/gerbers)

Edge.Cuts extent (incl. line width): 150.05 x 94.05 mm

## N18: thermal-pad (EP) vias

- EP vias on the board (front untented, back tented): **27**
- EP vias touching a B.Mask opening in `hpa4-B_Mask.gbs`: **0** (must be 0: tented)
- EP vias inside the top EP pad's own mask opening (expected by design, exposed in the pad): 27
- Other vias touching any mask opening: 24 (each one a via of the same net touching that pad's copper, exposed in the pad's own opening):
  - (158.7, 197.5) GND F.Mask: pad J601.S (GND)
  - (158.7, 197.5) GND B.Mask: pad J601.S (GND)
  - (238.95, 113.2) GND F.Mask: pad J2.SH (GND)
  - (238.95, 113.2) GND B.Mask: pad J2.SH (GND)
  - (178.95, 113.2) GND F.Mask: pad J1.SH (GND)
  - (178.95, 113.2) GND B.Mask: pad J1.SH (GND)
  - (231.0, 113.2) GND F.Mask: pad J2.SH (GND)
  - (231.0, 113.2) GND B.Mask: pad J2.SH (GND)
  - (212.5, 197.5) GND F.Mask: pad SW801.7 (GND)
  - (212.5, 197.5) GND B.Mask: pad SW801.7 (GND)
  - (207.5, 197.5) GND F.Mask: pad SW801.8 (GND)
  - (207.5, 197.5) GND B.Mask: pad SW801.8 (GND)
  - (202.5, 193.7) GND F.Mask: pad RV701.B2 (GND)
  - (202.5, 193.7) GND B.Mask: pad RV701.B2 (GND)
  - (132.5, 197.5) GND F.Mask: pad SW601.8 (GND)
  - (132.5, 197.5) GND B.Mask: pad SW601.8 (GND)
  - (127.5, 193.7) GND F.Mask: pad RV501.B2 (GND)
  - (127.5, 193.7) GND B.Mask: pad RV501.B2 (GND)
  - (137.5, 197.5) GND F.Mask: pad SW601.7 (GND)
  - (137.5, 197.5) GND B.Mask: pad SW601.7 (GND)
  - (171.0, 113.2) GND F.Mask: pad J1.SH (GND)
  - (171.0, 113.2) GND B.Mask: pad J1.SH (GND)
  - (233.7, 197.5) GND F.Mask: pad J801.S (GND)
  - (233.7, 197.5) GND B.Mask: pad J801.S (GND)

| EP part | EP pad | vias | F.Paste windows | paste / pad area | min window-to-drill (mm, >= 0.075) |
|---|---|---|---|---|---|
| U15 | 7 | 2 | 2 | 42.2 % | 0.075 |
| U601 | 11 | 4 | 3 | 52.8 % | 0.075 |
| U16 | 25 | 5 | 6 | 53.1 % | 0.075 |
| U5 | 9 | 2 | 1 | 36.1 % | 0.075 |
| U20 | 7 | 2 | 2 | 42.2 % | 0.075 |
| U501 | 11 | 4 | 3 | 52.8 % | 0.075 |
| U701 | 11 | 4 | 3 | 52.8 % | 0.075 |
| U801 | 11 | 4 | 3 | 52.8 % | 0.075 |

## Drill files vs board

| hole dia (mm) | plated | slot | board | drill files |
|---|---|---|---|---|
| 0.3 | PTH |  | 1331 | 1331 |
| 0.6 | PTH | yes | 8 | 8 |
| 0.65 | NPTH |  | 4 | 4 |
| 1.0 | PTH |  | 2 | 2 |
| 1.1 | PTH |  | 56 | 56 |
| 1.4 | PTH |  | 24 | 24 |
| 3.2 | NPTH |  | 4 | 4 |

Total: board 1429, drill files 1429

Renders (looked at): `out/fab/gerber_png/composite_top.png`, `composite_bottom.png` (bottom seen from below), one PNG per Gerber layer, `n18_ep_detail.png` (per EP part: F.Paste over F.Cu and B.Mask over B.Cu; red = via drill, orange = via copper).

**Result: PASS**
