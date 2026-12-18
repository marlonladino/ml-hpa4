# ML-HPA4 placement plan (Phase 4, draft 1, 2026-12-14)

Inputs:
- `mech/interface.yaml`, the mechanical source of truth, in its board frame: origin at the front-left corner, X to the right, Y toward the rear, units in mm. Board 150 × 94.
- `docs/decisions/ADR-009-stackup-usb-impedance.md`: stackup, layers, net classes.
- `docs/architecture.md` §3 (clocking), §4 (grounding).

This plan assumes front-panel option **C** of `interface.yaml` (decision D1): jacks and toggles on top, pots on the bottom side. If the user picks A or B, only the front zone (Y < 30) changes.

## 1. Zones (rear → front; architecture §4)

| Zone | Y range | Contents | Domain / supply |
|---|---|---|---|
| **R — USB / digital** | 62 – 94 | J1, J2, USB input protection (U1 ESD, FB1, D1, U2 eFuse), hub U16 + Y2 + U17 + U18, 4 × bridge U101–U401 + crystals Y101–Y401, aux input (FB2, D2, U3), status LED D3 + Q1–Q3 | USB domain (V_USB, V_BR, 3V3_HUB); aux entry at the right |
| **Boundary** | Y ≈ 60 | 4 × 74LVC125A U104–U404, U19 (SSPND_ANY → RAIL_EN), D4/D5 diode-OR | All USB → aux signals cross here and nowhere else (G2B-02) |
| **M — DAC + power** | 30 – 60 | 4 × PCM5102A U102–U402 + RC filter + attenuator; power block at the right (U4, U5, U6, U7, U15, U20) | 3V3_D / 3V3_A / ±rails (aux) |
| **F — analog out** | 0 – 30 | 4 × OPA1612 U103–U403 (buffers, Y ≈ 27–33, straddling F/M), SRC1 bus, toggles, bleed resistors, 4 × OPA1622 U501–U801, pots (bottom), jacks | ±rails, 3V3_A free |

**Four lanes.** Source *n* and output *n* share a vertical lane centred on jack *n*:

| Lane | Jack X | Lane span X | Pot X (bottom) | Toggle X |
|---|---|---|---|---|
| 1 | 12.0 | 0 – 30.75 | 25.75 | — |
| 2 | 49.5 | 30.75 – 68.25 | 63.25 | 35.0 |
| 3 | 87.0 | 68.25 – 105.75 | 100.75 | 72.5 |
| 4 | 124.5 | 105.75 – 132 (rest of the lane width is the power block) | 138.25 | 110.0 |

- **Symmetric, repeated blocks.** Lanes 2–4 are one placement block copied at a 37.5 mm pitch: the same relative coordinates, the same rotation, the same routing. Lane 1 is the same block without the toggle and bleed resistors.
- **L/R symmetry.** Inside each block the L and R paths mirror about the lane's own axis: L on the jack-T side, R next to it, with equal lengths. Do this for the DAC outputs, the attenuators, the OPA1612 halves and the OPA1622 halves.

## 2. Rear zone R (Y 62–94)

- **J1 "USB"** sits at X 75.0 (centre), with its mating face at Y 94.5.
  - The ESD array U1 goes at (75, 85), flow-through, ≤ 5 mm from J1's pads (pads are at Y ≈ 86.8).
  - FB1, D1, C43, U2 and C2/C45 sit to the **left** of J1 (X 58–69, Y 84–93), so the VBUS path is short and wide (PWR_IN 1.0 mm).
- **Hub U16** (QFN-24 4 × 4) goes at (75, 78) with Y2 on the side away from the USB pair.
  - Keep Y2 ≤ 5 mm from U16's XI/XO, with no traces under it.
  - U17 (3V3_HUB) and U18 (TPS2552 → V_BR) sit at X 62–68, Y 74–82.
  - Upstream pair: J1 → U1 → U16 is about 10 mm on L1. It is the only HS pair (0.145/0.15 mm, ADR-009).
- **Bridges U101–U401** (TQFP-32 7 × 7) sit at X = lane jack X, Y ≈ 70, i.e. (12, 70), (49.5, 70), (87, 70), (124.5, 70).
  - Bridge 1 at X 12 has its TQFP pins at X ≈ 7.5–16.5, which is enough room from the board edge.
  - **Crystal Y*n*01 within 5 mm of the XTI/XTO pins (architecture §3)**, on the rear side of the bridge (Y ≈ 77). C*n*07/C*n*08 and R*n*05 sit right at the crystal.
  - Keep a GND pour around the crystal on L1, with no signals under it on L4.
- **Downstream FS pairs** run from the hub to the bridges as 90 Ω pairs on L1, about 25 mm (bridges 2/3) to 63 mm (bridge 1), and stay in the rear zone.
  - The 22 Ω series resistors R*n*01/R*n*02 go at the bridge end.
  - The 1.5 k D+ pull-ups go at the bridge.
- **J2 "5V DC"** sits at X 135.0.
  - FB2 and D2 go at J2 (X 141–149, Y 84–93).
  - U3 (TPS2121) goes at about (145, 80), feeding V_SYS down the right edge into the power block.
- **D3** sits at (90.0, 92.75), with a 5 × 5 keep-out for the light pipe (decision D3). Q1–Q3 and R13/R49/R56 go next to it (X 92–100, Y 86–93).
- **Power on L3 in zone R:** V_USB and V_BR pours only. No aux-domain pour extends behind Y 60.

## 3. Domain boundary (Y ≈ 60): isolation buffers

- U104–U404 (74LVC125A, TSSOP-14) go at (lane X, 60), one per lane. Inputs face the rear (bridge side) and outputs face the front (DAC side).
- These parts **are** the USB/aux boundary. Nothing else crosses Y 60 between a USB-powered pin and an aux-powered pin, except:
  - SSPND1–4 → D4/D5 → U19, placed at about (75, 60);
  - V_USB → U20 SENSE (R54/R55) and D3's anode, which go via the power block / rear.
- The 74LVC125A is powered from 3V3_D (aux). Its 100 nF decoupler sits at pin 14.
- **I²S length budget (< 30 mm, architecture §3):**
  - bridge (Y 70) → buffer (Y 60) ≈ 10–12 mm;
  - buffer → DAC (Y 47) ≈ 13–15 mm;
  - total ≈ 25 mm.
  - The 22 Ω series resistors (R*n*06–R*n*09, damping) sit at the **buffer outputs** (the source end of the long segment).
  - Route on L1 only, over solid L2.
  - SCK gets GND guard vias and stays ≥ 3 × w from BCK/LRCK/DATA.

## 4. Middle zone M (Y 30–60)

- **PCM5102A U*n*02** (TSSOP-20) goes at (lane X, 47). Its digital pins face the rear and its analog outputs face the front.
  - Decoupling per DS layout: 0.1 µF + 10 µF on CPVDD/AVDD/DVDD at the pins; 2.2 µF CAPP–CAPM; VNEG; LDOO.
  - AGND/DGND/CPGND go straight to L2 by vias at the pins (architecture §4).
  - The DAC straddles the digital/analog transition. Its own charge pump (CAPP/CAPM) sits on the side facing the lane edge, away from the output pins.
- **Output RC** (470 Ω + 2.2 nF) and **attenuator** (4.7 k / 4.7 k) go at Y 38–42, directly in front of the DAC's OUTL/OUTR. L and R mirror each other.
- **OPA1612 U*n*03** (SOIC-8) goes at (lane X, 31), feeding forward:
  - lane 1 → SRC1 bus;
  - lanes 2–4 → toggle *n* "own source" throws.
  - The 22 Ω isolation resistors R*n*16/R*n*17 go at the op-amp outputs.
- **Power block**, X 132–150, Y 30–82, at the right edge, fed from U3 above it:
  - **U5 LM27761 charge pump (2 MHz)** at about (144, 66). Its flying cap and CIN/CPOUT go on L1 in a tight loop over solid L2 (architecture §4, K5).
    - Distance to the nearest pot (RV801 pins at X 135.75–140.75, Y 4.5–7) ≈ 60 mm.
    - Distance to the nearest analog input (lane 4 attenuator/OPA1612, X ≈ 118–128, Y 30–42) ≥ 25 mm.
    - No analog trace within 15 mm of U5 or of its CP_OUT node.
  - U4 TPS7A2042 (+4V2) at (143, 52), U7 TPS7A2033 (3V3_A) at (143, 44), U6 TPS7A2033 (3V3_D) at (143, 58).
  - U15/U20 TPS3808 and the AMP_EN pull-up at (143, 36). AMP_EN, a slow DC net, goes on L4 to the 4 OPA1622 EN pins and the 4 DAC XSMT pins.
  - The −3V9 output (after the LM27761's internal LDO) and +4V2 run as L3 pours along Y 14–34 to the OPA1612s and OPA1622s.
  - 3V3_A goes as an L3 pour under the DAC row (Y 38–56); 3V3_D as an L3 pour along Y 54–62 (buffers + DAC DVDD).

## 5. Front zone F (Y 0–30)

- **Jacks** J501–J801 at (lane X, axis), T/R/S pad row on the +X side (X + 8.115), per `interface.yaml`.
- **Pots** RV501–RV801 sit on the bottom at X + 13.75. Their pins come up at Y 4.5/7.0 (and the unpopulated switch holes at Y 13.25).
- **Toggles** SW601–SW801 sit on top at jack X − 14.5, with pin rows at Y 8.59 (1-2-3) and 11.13 (4-5-6).
- **OPA1622 U*n*01** (VSON-10, EP to V−) goes in the pocket between the jack T/R/S row and the next toggle: (jack X + 15, Y 18–20).
  - This is behind the pot pins (Y ≤ 7.9), clear of the switch holes at Y 13.25, and in front of the buffer row.
  - Its 4.7 µF/100 nF V+ and 1 µF/100 nF V− decouplers go at the pins. The 1.0 k feedback resistors sit at the inverting inputs.
  - EP thermal vias go to the V− pour on L3 (ADR-003: thermal pad = V−; the vias must not touch L2 GND).
  - Output to the jack T/R pads: ≤ 8 mm, AUDIO_OUT 0.5 mm.
- **Signal path per output n:**
  - toggle COM (pins 2/5) → pot "A" pads (bottom part; the pads are on both sides) → wiper → OPA1622 +IN → OUT → jack T/R;
  - the jack S pad goes straight to L2 with ≥ 3 vias at the pad (sleeve return, architecture §4).
- **SRC1 bus** (SRC1_L/R): from U103 (lane 1, Y ≈ 31) along Y ≈ 24 on L1 over solid L2, to RV501 A pads and to pin 1/4 of SW601, SW701, SW801. About 115 mm long. It is a low-impedance node (22 Ω), so length matters little. Keep it ≥ 1 mm from the OPA1622 outputs.
- **Bleed resistors** R*n*03/R*n*04 (2.2 k) go right at each toggle's COM pins.
- **Toggles 2–4** get "own source" from U*n*03 at Y ≈ 31, about 20 mm straight down the lane on L1.
- **Ground:** no plane cut anywhere. Stitch L2 to the L3 GND fill every ~5 mm along the zone edges and around the mounting holes' keep-out rings.

## 6. Checks to automate at placement time
- A script check (planned for `scripts/check_placement.py`) asserts:
  - every connector, pot, toggle and mounting hole within 0.1 mm of `mech/interface.yaml`;
  - crystal–bridge distance ≤ 5 mm;
  - estimated I²S Manhattan length < 30 mm;
  - U5 ≥ 50 mm from every RV and ≥ 25 mm from every attenuator/OPA1612 input;
  - no top-side part within 1 mm of the pot pads.
- Then run `kicad-cli pcb drc --schematic-parity` and do top/bottom renders for the 🧑 placement checkpoint.

## 7. Open points
- D1 (front arrangement) decides zone F. Option B (a wider board) would instead give 4 lanes of 43 mm.
- Bridge-to-hub FS pairs for bridge 1 are about 63 mm long. That is fine at 12 Mbit/s. Alternatively, mirror the hub nearer lane 1 if routing gets crowded.
- The LM27761 position assumes the power block on the right. If lane 4 gets too narrow (26 mm), move U4/U6/U7 to the bottom side under the power block. U5 stays on top (loop on L1/L2).
