# ML-HPA4 enclosure (Phase 6)

Parametric build123d model; every dimension comes from `mech/interface.yaml` (rev 4) or a named
parameter at the top of the script (with its source).

| File | What |
|---|---|
| `enclosure.py` | tray, lid, front plate, rear plate; exports + renders (`.venv/bin/python mech/enclosure.py`, ~2.5 min; `--no-render` ~15 s) |
| `knob.py` | Ø15 D-bore knob for the Alps RK09712200HA |
| `board_model.py` | populated board: `out/fab/hpa4_revB.step` + datasheet envelopes for the front-panel parts (jack, pot, toggle), which the check uses instead of the vendor STEP models |
| `fit_check.py` → `fit_check.md` | interference, clearance, opening alignment, knob, bed-fit and overhang checks (exit 1 on any FAIL) |
| `render.py` | small z-buffer renderer for the PNG views |
| `out/` | per part `*.step` / `*.stl` / `*.3mf` **in print orientation**, `hpa4_enclosure_assembly.step` (enclosure frame, board included), `render_*.png` |

## Concept

* **Tray:** 2.5 mm floor, plus:
  * 4 printed 18 mm standoffs (Ø9) at H1–H4. Each takes an M3 insert from the top; the board is screwed on with M3 × 6 pan heads.
  * 4 low side blocks with horizontal inserts for the lid screws.
  * 2 rear blocks with horizontal inserts for the rear-plate screws.
  * Floor vents and 4 rubber-foot recesses.
  * The blocks end at Z −11.6, well below the board (−1.6), and sit away from the pot strip at the front.
* **Front plate:** full-face 160 × 65 × 2.5. It is bolted to the board first: jack ferrules (over printed spacer rings), toggle nuts, and pot nuts if supplied.
  * Because it moves with the board, it can carry features over the board footprint: a locating rim (bottom, sides, top).
  * It is **not** screwed to the tray (Gate 6 G6-02): its bottom rim floats 0.3 mm above the floor, so the board on its 4 standoffs is the only datum of the board + plate unit. The lid V-key holds its top.
* **Rear plate:** fitted after the board, so nothing on it may lie inside the board footprint below the lid. It therefore has:
  * side rims outside X 0…150;
  * a top rim at Z 38–40;
  * 2 M3 × 8 button heads from the rear into the tray rear blocks.
* **Lid:** U-shaped (top and two sides), dropped on last.
  * A 90° V-rib under the top drops into a V-groove in each plate's top rim. This locks the plate tops front-to-back.
  * The side walls pass outside the plate side rims, which locate the lid side-to-side.
  * 4 M3 × 8 button heads go through the side walls into the tray side blocks.
* **Rejected: lid bosses screwed from below (hidden screws).** A boss needs about 7 mm, but the lid wall is only 2.5 mm from the board edge, so the boss would hit the board while the lid is lowered. `fit_check.py` §6 now sweeps every insertion path.
* **Why heat-set inserts and not snaps:** PETG snaps creep and the box gets opened for service; R7.3 asks for M3 heat-set inserts.

## Print settings (PETG, 0.4 mm nozzle)

| Part | Orientation (as exported) | Layer | Notes |
|---|---|---|---|
| tray | floor on the bed | 0.2 | the foot-recess ceilings are a 0.6 mm bridge; the block insert holes (Ø4) print horizontally |
| lid | top on the bed (upside down) | 0.2 | side vents have pointed ends; the key ribs point up with 45° flanks; the side screw holes (Ø3.4) print horizontally |
| front / rear plate | outer face on the bed | 0.2 (0.16 for crisper text) | labels are debossed 0.6 mm into the bed face; a textured PEI sheet gives the front finish |
| knob ×4 | rear face (bore) on the bed | 0.12–0.16 | the bore ends in a 90° cone, so there is no bridge |

* **Walls:** 4 perimeters (1.6 mm), so the 2.5 mm walls are almost solid.
* **Top/bottom:** 5 layers.
* **Infill:** 30 % gyroid.
* **Temperatures:** nozzle 235–245 °C, bed 75–80 °C.
* **Supports:** none.
* **Fan:** 30–50 %.
* **Fit:** holes are modelled at +0.3 mm and printed-part fits at 0.2 mm clearance. If your printer runs tight, ream the Ø7.8 / Ø5.6 / Ø12.0 holes (pot / toggle / jack; enlarged in rev 4 for plate shrink and THT float, Gate 6 G6-01; the nuts, washers and ferrules cover them). Do not scale the parts.
* **First layer (Gate 6 G6D-N3):** turn on the slicer's elephant-foot compensation (0.1–0.15 mm); the debossed labels have ~0.7 mm strokes, and the 3.6 mm "OFF" legends fill in without it. Check them on the first print.
* **Heat-set inserts:** M3 × 5.7, Ø4.0 hole (e.g. Ruthex-type). Press in at about 230 °C with an insert tip, flush with the surface.

## BOM (per unit)

| Qty | Item | Use |
|---|---|---|
| 10 | M3 × 5.7 brass heat-set insert (Ø4.0 hole), e.g. ruthex RX-M3x5.7 | 4 tray standoffs, 4 tray side blocks, 2 tray rear blocks |
| 4 | M3 × 6 pan head (ISO 7045) + M3 washer Ø7 (ISO 7089) | board to the standoffs (the Ø7 washer matches the interface.yaml top keep-out) |
| 6 | M3 × 8 button head (ISO 7380) | lid sides (4), rear plate (2) |
| 4 | self-adhesive rubber bumper Ø10–12 × 3 mm | feet, in the Ø12.6 × 0.6 recesses |
| 1 | Ø3 mm clear PMMA rod, 5.8 mm long, inner end cut and polished at 45° | status LED light pipe (D3) |
| 4 | **printed** PETG jack spacer ring, ID 11.7 / OD 15.5 / 1.2 thick (`out/jack_spacer.*`) | **1 per jack** between panel and ferrule: 2.5 + 1.2 = 3.7 > nose 3.0, so the ferrule clamps (Gate 6 G6-03; no Neutrik part number needed) |
| 4 | M7 × 0.75 nut, A/F 10 × 2.0, **optional but recommended**: e.g. Synth-Parts MM7x075Bl (item 5891, verified 2026-12-15; not at LCSC). Washer Ø12 / Ø7.2 × 0.5 (Alps geometry) optional | pots. Without the nuts a push on a knob loads only the pot solder joints (Gate 6 N15). 2.0 mm of thread engages, 2 mm protrudes; details `docs/reviews/n15_pot_nut.md` |
| 3 | 10-48 nut + lock washer (supplied with the Dailywell toggle, DS p.29) | toggles |
| 4 | printed knob | pots |
| 4 | 1.0 mm FR4 pot spacer (`out/fab/hpa4_pot_spacer_gerbers.zip`) | under the pots |

## Assembly order

1. **Board, top side:** pre-cut the jack R and S pins to 2.1 mm below the seating plane, so they stick out 0.5 ± 0.1 mm below the board. Solder the jacks, then check that no joint stands higher than the cut lead. Solder the 3 toggles.
2. **Board, bottom side:** fit the 1.0 mm FR4 spacers onto the pot pins, then the pots (bottom side), and solder them from the top. Check the gap between the pot frame and the jack joints with a 0.3 mm feeler gauge.
3. **Inserts and feet:** press the heat-set inserts into the 4 tray standoffs, the 4 side blocks and the 2 rear blocks, flush with the surface (the board clamps onto the standoff inserts, Gate 6 N12). Stick the 4 feet into their recesses now, so no plate edge bears on the bench.
4. **Front plate onto the board:** push it over the jack noses, pot bushings and toggle bushings.
   * Jacks: fit one printed spacer ring + ferrule on each.
   * Pots (if the nuts are supplied): washer + M7 nut.
   * Toggles: lock washer + nut.
   * **Finger-tight only** at this step (Gate 6 G6-02). The board must seat on its standoffs without the clamped plate pulling it; the plate rim then floats 0.3 mm above the floor (Gate 6 N16).
5. **Board into the tray:** lower the board with the front plate straight down into the tray. The board lands on the standoffs; the plate rim stays 0.3 mm above the floor.
   * Fit the 4 M3 × 6 screws with washers.
   * **Now tighten the panel nuts and ferrules** from the outside, gently: PETG creeps, so snug them, do not crank them. A drop of low-strength threadlocker on the pot nuts helps (Gate 6 N12).
6. **Rear plate:** lower it straight down behind the board, against the rear blocks. Its height is set by the 2 M3 × 8 button heads from the rear (Ø3.4 holes) and, once the lid is on, by the lid V-key: line up its top with the front plate before tightening (Gate 6 N13).
7. **Light pipe:** push it through the Ø3.3 hole from outside until it is flush, with the 45° face down over D3. A drop of UV glue holds it.
8. **Lid:** lower it straight down; the V-ribs drop into the plate top-rim grooves. Fit the 4 side screws.
9. **Knobs:** push the knobs onto the pot shafts, flat to flat. The knob rear face sits 1.5 mm in front of the bushing end.

## Open items / assumptions (see `fit_check.md`)

* **Jack spacer ring:** printed, 1.2 mm, so the ferrule clamps on the 2.5 mm panel. The Neutrik drawing gives no maximum panel thickness; check the clamp on a sample.
* **USB-C height:** 3.26 mm is now verified on the HRO TYPE-C-31-M-12 drawing (LCSC C165948 datasheet).
  * The opening centre is Z 1.63 (drawing scaled ≈ 1.66).
  * The 13 × 7 opening clears the Type-C overmold. The 12.35 × 6.5 maximum is the spec value from memory.
* **Light-pipe axis:** Z 2.4 = LED height 0.6 (assumed) + 0.3 gap + rod radius 1.5. Interface.yaml had "Z ~4" as an assumption.
* **Cables (Gate 6 N5):** the USB-C openings are 13 × 7 mm and the receptacle face is 2.5 mm behind the outer face. Use Type-C-compliant cables (overmold ≤ 12.35 × 6.5 mm); some thick power-adapter plugs will not seat.
* **Other assumptions:** plug handle ≤ Ø20, pot nut A/F 10, toggle lever swing ±12°, feet 3 mm.
* **Toggle labels:** "1" and "n" either side of the lever with "OFF" above it (lever left = source 1, centre = off/mute, right = source n; user 2026-12-15). Which lever side is source 1 must be checked on a sample (`netlist_spec` toggle_positions). If it is reversed, swap the outer entries of `TOGGLE_TXT` in `enclosure.py`.
