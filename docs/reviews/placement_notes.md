# Phase 4 — placement notes (🧑 placement checkpoint)

_2026-12-14, pcb-layout. Status: placement draft, **not routed**. The 🧑 placement-checkpoint decisions are applied (§9); all placement checks pass._

Rebuild everything with `sh scripts/build_pcb.sh`. It exports the netlist, then runs `scripts/pcb_inputs.py` and `scripts/gen_pcb.py` (all positions are in `scripts/pcb_place.py`), DRC with schematic parity, `scripts/drc_summary.py`, `scripts/check_placement.py` and `scripts/render_pcb.sh`.
Coordinates below are in the interface.yaml frame: X right, Y from the front edge (Y 0) to the rear edge (Y 94). KiCad x = 100 + X and y = 200 − Y; the aux origin is at (100, 200).

## 1. Board set-up (step 1)
| Item | Value | Reason |
|---|---|---|
| Footprints | 350, with schematic nets and KIID paths | DRC `--schematic-parity`: **0 issues** |
| Outline | 150 × 94, R2 corners, Edge.Cuts | interface.yaml `board`, decision D2 |
| Stackup | JLC04161H-3313: mask / Cu 35 µm / 3313 prepreg 0.0994 (Dk 4.1) / In1 15 µm / core 1.265 (Dk 4.6) / In2 / 3313 / Cu; ENIG | ADR-009 |
| Net classes | USB_90 0.145 / gap 0.15 (0.45 to others in .kicad_dru); PWR_IN 1.0; PWR_RAIL 0.5; AUDIO_OUT 0.5; AUDIO 0.25 (0.3 to others); Default 0.2 / 0.2 | ADR-009 table |
| JLC minimums | clearance and track 0.1 (floor); via 0.45 / 0.2; hole-to-hole 0.25; copper-to-edge 0.3 | JLC 4-layer capability. Class defaults are ≥ 0.15–0.2 so the floor is only used for neck-downs |
| H1–H4 | M3 NPTH at (4.5, 28), (145.5, 28), (4.5, 89.5), (145.5, 89.5). Rule areas block tracks, vias and pours: Ø7 on F.Cu/In1/In2 and Ø10 on B.Cu | interface.yaml `mounting` |

## 2. Mechanical parts (exact interface.yaml positions; check 1 = all ok)
- **Jacks** J501–J801 at X 12 / 49.5 / 87 / 124.5, rot 270, top side. Pads T/R/S are at Y 16.20 / 9.85 / 3.50.
- **Toggles** SW601–SW801 at X 35 / 72.5 / 110, top side. Pins are at Y 8.60 / 11.14.
- **Pots** RV501–RV801 at X 25.75 / 63.25 / 100.75 / 138.25, **bottom side** (B.Cu, orientation 180), each on a **1.0 mm FR4 spacer** (§9.1; 3D model z offset 1.0 + spacer box model, spacer outline on B.Fab). Pads: A at X − 2.5, W at X, B at X + 2.5. Gang 1 is at Y 4.49, gang 2 at Y 7.00, and the switch holes at Y 13.25.
  - Pin map: turning the part over rotates it about an axis parallel to the shaft, so CW/CCW is unchanged. A = pin 3 is still the CW end ([DS-ALPS], parts/datasheets/NOTES.md). The angled render shows the pots under the board with their shafts pointing forward.
- **USB-C** J1 at X 75 and J2 at X 135, both rot 180 with the origin at Y 90.85 and the mating face at Y 94.5. **D3** is at (90, 92.75).
- **3D:** KiCad 10 ships no STEP model for the NMJ6HCD2 footprint. `gen_pcb.py` uses the easyeda2kicad WRL instead, with offset (6.4, −8.115, 0) measured from the model's pin and face geometry, so its front face lies on the footprint's F.Fab face.

## 3. Zones and what is where (step 2)
Zones are labelled on Cmts.User in the 2D plot.
- **F, analog out / front panel (Y 0–31):** jacks, toggles and pots. Output stage n sits at jack X + 15: OPA1622 U b01 rot 180 at Y 19.6, its 0603/0805 caps on the right, and the gain/output resistors at Y 16.6 / 22.6. That puts the output 4–6 mm from the jack T/R pads. For lanes 2–4, the toggle network R b03 / R b04 sits in front of its toggle.
- **M, DAC + analog (Y 31–56.5), per lane k at jack X:**
  - PCM5102A Uk02 rot 90 at Y 45.8, with its digital pins facing back towards the buffer.
  - The 22 R series row sits directly behind the DAC.
  - The attenuator Rk10–Rk15 / Ck19–Ck20 is in front of the DAC (Y 33–36).
  - The OPA1612 Uk03 is at Y 28, so its outputs go straight down to the pot pads.
  - The I²S TPs (4 per lane) are at the lane's left at X − 10.3, on a 2.8 mm pitch, where a probe can reach them.
- **R, USB / digital (Y 57.5–94):**
  - Per lane: PCM2706C bridge Uk01 at Y 67, its 12 MHz crystal cluster at the front-left, and the 74LVC125A buffer Uk04 at (X + 4.5, 56.9) directly in front of the bridge's I²S face.
  - Centre: the CH334F hub U16 (75, 76) rot 90 with Y2 in front, the input protection/eFuse U1/U2 behind J1, the 3V3 LDOs U17/U18, the LED drivers Q1–Q3, and the mode/LED logic U19/U20.
- **POWER (aux), X ≥ 136:**
  - TPS2121 U3 and D2/FB2 behind J2.
  - LM27761 U5 at (143.5, 64.5). That is ≥ 50 mm from the pots and ≥ 25 mm from the attenuator/OPA1612 inputs.
  - The LDO column runs U6, U4, U7 down to the supervisor U15 at Y 39.
- All parts are on the top side except the 4 pots (check 6).
- No courtyard overlaps (DRC).

## 4. Check numbers (`scripts/check_placement.py` → `out/pcb/placement_check.json`)
| Check | Rule | Result |
|---|---|---|
| Crystals | ≤ 5 mm, crystal pad to XTI/XTO pin | Y2–U16: 2.75 / 4.40 mm. Yk01–Uk01: 2.96 / 4.49 mm — **ok** |
| Decoupling | ≤ 3.0 mm for ≤ 100 nF; ≤ 4.0 mm for bulk ≥ 1 µF (supply pad to pin). The spec `decoupling:` map must equal the placement aims | all ok. 100 nF: 1.66–2.67 mm. Worst bulk: C113 3.98, C43 3.88, C45 3.81, C118 (VNEG) 3.77 mm |
| I²S Manhattan length, bridge → buffer → 22 R → DAC | < 30 mm | after the gate swap (§9.2): 16.4–23.9 mm — **ok** (was 23.7–27.2) |
| U5 charge pump distance | ≥ 50 mm to pot pads; ≥ 25 mm to attenuator/OPA inputs | 51.3 / 34.1 mm — ok |
| Top courtyards vs pot pads; parts outside the outline; bottom side | — | none / none / pots only — ok |
| SMD ≥ 1 mm from front/rear edge | depaneling | ok. D3 is 0.45 mm from the edge (fixed by interface.yaml; info only) |
| Bottom side 3D (check 8, replaces the 2D overlap) | pot-to-trimmed-joint ≥ 0.3 worst case; spacer ≥ 0.5 from other THT pads; pot pins ≥ 0.5 above L1 worst case; model offset = spacer | Z gap 0.50 nominal / 0.30 worst (J R/S under each pot); spacer clear; pin protrusion 0.90 / 0.64; pot 12.35 below the board (≤ 13) — **ok ×4** |

**DRC (`out/pcb/drc.json`):**
- schematic parity: 0.
- errors other than unconnected: 0 (no courtyard overlaps).
- unconnected_items: 499 (expected, nothing is routed).
- warnings: silk_overlap 199, silk_over_copper 199, silk_edge_clearance 35. These come from refdes text in dense groups and the panel parts overhanging the edge. They will be cleaned up during routing.

## 5. Open risks and items for the user
### 5.1 RESOLVED (§9.1, user chose (c) spacer + jack pin trim) — pot body sits on the jack's R/S solder joints (bottom side)
- The pot body occupies X ± 4.75, Y −0.5…9.05 on the bottom side (interface.yaml `pot.body`). The jack's S pin (Ø3.0 pad at jack X + 8.115, Y 3.5) and R pin (Y 9.85) come through the board under the body's left edge.
- **Overlap: −0.61 mm (S) and −0.31 mm (R)** for all four groups. The pin ends and solder fillets would push the pot off the board, or short against its metal frame.
- interface.yaml only checked pad-to-pad clearance on the top side (0.9 mm). It did not check the body footprint on the bottom.
- A sweep of the pot offset (`check 8` logic):
  - pot X + 1.0 leaves only 0.11 mm on the other side, to the next toggle's pins 3 / 8.
  - No shift gives ≥ 0.5 mm on both sides: the 37.5 mm pitch is too tight (interface.yaml `widths_on_pcb` already noted 38.3 > 37.5).
- Options. All of them change `mech/interface.yaml`, so they need enclosure-designer and the user:
  - **(a)** Pot X = jack X + 14.6 (+0.85). This gives about 0.23 mm on each side. It is only acceptable with flush-trimmed THT leads and Kapton tape on the pot frame.
  - **(b)** Move the toggle to the right side of the pot, or reorder the group. Needs a panel redesign.
  - **(c)** Raise each pot on a ~1.5 mm spacer (standoff washer). This shifts the knob axis 1.5 mm down, so the knob clearance to the table and the enclosure Z change.
  - **(d)** Increase the group pitch. That makes the board wider and conflicts with D2 / R7.3.
- **I recommend (c) or (a) + flush-trim. The user should decide.**
- Resolved by §9.1. check 8 is now a 3D check and passes.

### 5.2 Routing conflicts with ADR-009 (layer use)
- **RESOLVED by §9.2 (gate swap, 1 between-pad crossing per lane, no L4).** **74LVC125A pinout interleaves A and Y** (1A, 1Y, 2A, 2Y…). The bridge-to-buffer-to-DAC fan-out therefore needs at least 2 crossings per lane. Options:
  - route one trace between the pads of an 0603 22 R (0.1 mm clearance; fits with 0.15 tracks), or
  - make a short hop on L4. ADR-009 says I²S never goes on L4.
  - **Proposal:** allow ≤ 2 short I²S L4 hops per lane under a GND-filled L3. Otherwise accept the between-pad routing.
- **RESOLVED by §9.3 (port remap, no USB on L4).** **CH334F downstream pin order** is the reverse of the lane order. With the hub at rot 90, the S1/S2 downstream pairs must cross the upstream pair. Options:
  - ≤ 2 vias per pair on **L4**. ADR-009 says USB never goes on L4. This needs an ADR-009 amendment: L4 over a solid L3 GND, 90 Ω re-solved for L4/L3.
  - or reassign the hub ports in the schematic (port-to-lane mapping is free). That is a schematic change.
  - **Recommend: swap the hub port mapping in the schematic (cheap, no impedance compromise).**

### 5.3 Other risks
- **VNEG cap Ck18** is 3.77 mm from PCM5102A pin 5. Pin 5 lies between CAPM and OUTL, so its cap is in a second row. This is within the 4 mm bulk rule.
- **Bottom-side THT pots:** JLC assembles THT on one side. The pots will need hand or selective soldering from the top. Confirm with JLC, or plan to hand-solder them.
- **USB-C height 3.26 mm is UNVERIFIED** (HRO datasheet unavailable). This does not affect the PCB; it affects the rear panel opening.
- **D3 is 0.45 mm from the rear edge.** Use a mouse-bite or V-cut setback; tell JLC "no panel rail" on the rear side, or accept it.
- **Mounting keep-outs** are rule areas (tracks, vias, pours). Part keep-out is enforced by the check script, not by a footprint flag.
- **Lane 1 analog group is shifted +1 mm** to clear H1. Lanes are therefore symmetric to within 1 mm.
- **Unverified 3D:** the jack model is the easyeda one, aligned by geometry. It has not been compared to the Neutrik STEP.

## 6. Deviations from docs/layout_plan.md
| Plan | Now | Why |
|---|---|---|
| Bridge at Y ≈ 70, USB/aux boundary Y 60 | Bridge at Y 67; boundary at ≈ Y 57 (buffer at 56.9) | The I²S < 30 mm limit failed (34–46 mm) with the planned order |
| Buffer between bridge and DAC on the lane axis | Buffer at lane X + 4.5, in front of the bridge's I²S pins | Shortest path. All lengths are now 23.7–27.2 mm |
| DAC at Y 47, rot 0 | Y 45.8, rot 90 (digital pins face the buffer) | Length and a straight row of 22 R resistors |
| Crystal behind the bridge | Crystal front-left of the bridge, rot 270 | ≤ 5 mm to XTI/XTO, given the bridge pin order |
| Hub rot 0 | Hub rot 90, Y2 in front | Upstream toward J1, crystal ≤ 5 mm |
| Decoupling ≤ 2–3 mm | ≤ 3 mm for 100 nF; ≤ 4 mm for bulk | Bulk caps are second-row parts; the HF current is handled by the 100 nF |
| Lane 1 identical | Analog group +1 mm | H1 keep-out |

## 7. Decisions for the user (🧑 placement checkpoint)
1. **§5.1 pot body vs jack pins:** DECIDED (c): spacer + jack pin trim. Applied in §9.1.
2. **§5.2 hub port order:** DECIDED: remap the ports in the schematic. Applied in §9.3.
3. **§5.2 I²S L4 hops:** DECIDED: 74LVC125A gate swaps are allowed. Applied in §9.2. 1 crossing per lane remains; it is taken between the pads of a 22R, so no L4 hop is needed.
4. Accept the layout_plan deviations in §6.
5. Bottom-side pots: hand or selective solder (an assembly cost item).

## 8. Files
- Scripts: `scripts/pcb_place.py`, `scripts/gen_pcb.py`, `scripts/pcb_inputs.py`, `scripts/check_placement.py`, `scripts/drc_summary.py`, `scripts/render_pcb.sh`, `scripts/build_pcb.sh`.
- Board: `hw/hpa4.kicad_pcb`, `hw/hpa4.kicad_pro` (board and net-class keys merged), `hw/hpa4.kicad_dru`.
- Renders in `out/pcb/placement/`: `top.png`, `bottom.png`, `angled_front.png`, `front_edge.png`, `placement_2d.svg/.png` (top: silk refdes, courtyards, pads, zones), `placement_2d_bottom.svg/.png`.

## 9. Placement-checkpoint decisions applied (user, 2026-12-14)

### 9.1 Pots on a spacer, jack pins trimmed (§5.1 option (c))
Datasheet numbers:
- Alps RK097 catalog (Update 2510), drawing No. 2 (RK09712200HA), side view: terminals **3.5 mm** below the seating plane; shaft axis 6.5 mm and body top 4.85 mm beyond the axis. The frame tabs sit on the seating plane; the body face is ~0.3 mm above it (read from the drawing, not dimensioned).
- Neutrik ST-NMJ6HCD2 (released 26.02.2021), side view "4 [.157]": solder pins **4.0 mm** below the seating plane (= board top). Untrimmed they stand 4.0 − 1.6 = **2.4 mm** below the board bottom.
- Board 1.6 ± 0.16 mm (JLC ±10 %). FR4 spacer tolerance ±0.1 mm (±10 %).

Spacer thickness t (pot seating plane = t below the board bottom), jack lead cut to protrusion p below the board bottom:
| Condition | Formula | Need |
|---|---|---|
| (1) pot clears the trimmed R/S joints | (t − 0.1) − (p + 0.1) ≥ 0.3 | t ≥ p + 0.5 |
| (2) pot pins protrude above L1 | 3.5 − (t + 0.1) − (1.6 + 0.16) ≥ 0.5 | t ≤ 1.14 |
| (3) jack lead end still discernible (IPC-A-610 cl. 2) | p − 0.1 ≥ 0.4 | p ≥ 0.5 |

- **t = 1.0 mm** with **p = 0.5 ± 0.1 mm** satisfies all three:
  - (1): 1.0 − 0.5 = **0.50 mm** nominal, 0.9 − 0.6 = **0.30 mm** worst case.
  - (2): 3.5 − 1.0 − 1.6 = **0.90 mm** nominal, 3.5 − 1.1 − 1.76 = **0.64 mm** worst case.
- t = 1.2 (the next FR4 size) fails (2) in the worst case: 0.42 mm. t = 0.8 fails (1) with p ≥ 0.5.
- The window is narrow: t from 1.0 to 1.14 only. Any FR4 shim of 1.0 ± 0.1 works; nothing thicker.

**Assembly notes (also in `mech/interface.yaml` rev 3):**
- **Spacer:**
  - Bare FR4, 1.0 mm, 7.0 × 7.5 mm (X axis ± 3.5, board Y 1.0–8.5).
  - 6 × Ø1.3 holes on the pot pin grid (X axis −2.5 / 0 / +2.5 at Y 4.49 / 7.00). Ø1.3 > the 1.1 PCB drill.
  - Order as a tiny bare JLC board, 4 + spares.
  - Not printed PETG: it sits on the pins next to the solder joints (Tg ~80 °C).
  - Its edge stays 0.64 mm from the jack S/R pad edge, so the spacer never rests on a joint.
- **Jack pins:**
  - R and S of every jack: **0.5 ± 0.1 mm below the board bottom** (cut 1.9 of the 2.4 mm).
  - Preferred: pre-cut to 2.1 mm below the jack seating plane before insertion.
  - If cut after soldering, reflow and inspect the joint.
  - Do this before the pots are fitted. Check a 0.3 mm feeler gauge fits between the pot frame and the joints on the first board.
- **Knob / enclosure** (rev 3; enclosure-designer to pick up):
  - Pot axis Z −9.10. Enclosure Z 13.0 (was 14.0).
  - Knob bottom 5.5 mm above the case bottom (~8.5 above the table with feet).
  - Pot 12.35 below the board; 5.65 to the floor.
  - Knob-to-plug clearance 4.55 mm, knob-to-next-toggle clearance 5.43 mm.
- The 3D render still shows the jack pins at full length (the jack model is untrimmed). In `pot_spacer_front.png` they pass just outside the pot frame, as expected: the pin centre is 0.89 mm outside the body edge, and only the Ø3.0 pad and fillet reach under the body.

### 9.2 74LVC125A gate swap (all 4 gates identical, OE# tied low)
| Signal | Old A/Y | New A/Y |
|---|---|---|
| LRCK | 2 / 3 (gate 1) | 2 / 3 (gate 1, unchanged) |
| BCK | 5 / 6 (gate 2) | **9 / 8 (gate 3)** |
| SCK | 9 / 8 (gate 3) | **12 / 11 (gate 4)** |
| DATA | 12 / 11 (gate 4) | **5 / 6 (gate 2)** |

How the assignment was chosen:
- Inputs arrive from the bridge W→E in the order LRCK, DATA, SCK, BCK. The 22R/DAC order is LRCK, DATA, BCK, SCK.
- A topological sweep covered all 24 gate assignments × the side each pad trace leaves from (outside, or under the body between the pad rows).
- The old assignment needs ≥ 3 crossings. The best possible is **1**, because SCK and BCK swap order between the bridge and the DAC.
- Intended topology:
  - LRCK in/out on the west side.
  - DATA in under the body to pin 5; DATA out from pin 6, west side.
  - SCK in at pin 12 and BCK in at pin 9, both east side.
  - BCK out from pin 8, east side.
  - SCK out from pin 11, under the body, leaving at the south edge.
- The one remaining crossing (SCK_BUF vs the BCK path) passes **between the pads of the BCK 22R** (Rk06, 0603, 0.85 mm pad gap). No L4 hop.
- The 22R row is now rot 270 so pad 1 (_BUF) faces the buffer; it was the other way round.

### 9.3 CH334F port remap (fixed order, K10)
- Source k is now on **downstream port 5 − k**:

  | Source | Old pins (port) | New pins (port) |
  |---|---|---|
  | 1 | 11/12 (DM1/DP1) | **5/6 (DM4/DP4)** |
  | 2 | 9/10 (DM2/DP2) | **7/8 (DM3/DP3)** |
  | 3 | 7/8 (DM3/DP3) | **9/10 (DM2/DP2)** |
  | 4 | 5/6 (DM4/DP4) | **11/12 (DM1/DP1)** |

- With the hub at rot 90:
  - Port 4 leaves the front face; ports 3…1 leave the right face, front to rear. Upstream is pins 14/15 on the rear face.
  - Sources 3/4 (right): ports 2/1 go straight right, S3 inside S4.
  - Sources 1/2 (left): ports 4/3 wrap around the front of the hub, outside crystal Y2, and run left. S1 is the inner pair and S2 the outer one, so S2 peels off first.
  - No pair crosses another pair or the upstream pair. D+/D− polarity works out at each 22R pair without a twist.
- **OS mapping for the manual (K10):** the device on hub port 4 is source 1 (output 1 and the toggles' position "1"); port 3 is source 2, port 2 is source 3, and port 1 is source 4.
  - Also updated: the `docs/architecture.md` K10 row, the schematic sheet notes and the `make_spec.py` reasons.
  - Bench B21 ("each device maps to the expected hub port") must use this table.

### 9.4 Check results after the changes
- `sh scripts/build_schematic.sh`: ERC 0, `compare_netlist` PASS (233 nets). `check_bom.py` PASS (2 stock warnings unchanged).
- `sh scripts/build_pcb.sh`:
  - DRC schematic parity **0**. Errors other than unconnected: 0. Unconnected 499 (unrouted). Warnings unchanged: silk 199 + 199 + 35.
  - `check_placement.py` **PASS (0 failing items)**.
- Renders refreshed in `out/pcb/placement/`, plus the new `pot_spacer_front.png` (close-up of groups 1–2 from the front: spacer band under the board, pot frame below it, jack pins beside the frame).
