# Phase 4 — routing notes (rev B board)

_pcb-layout, 2026-12-14; Gate 4 round 1 and round 2 fixes 2026-12-15. Board `hw/hpa4.kicad_pcb`. Not committed (the orchestrator commits)._

## 1. Result (after Gate 4 round 1 fixes, 2026-12-15)
| Check | Result |
|---|---|
| `kicad-cli pcb drc --exit-code-violations --schematic-parity hw/hpa4.kicad_pcb` (the literal gate command, all severities) | **exit 0**: 0 violations, 0 unconnected, 0 footprint errors |
| `check_placement.py` | PASS, 0 failing |
| `scripts/check_routing.py` (new, Gate 4 rules) | PASS |
| `scripts/impedance.py` | PASS |
| `route_metrics.py` L4 rule | only `S{k}_I2S_LRCK_SRC` allowed among the critical nets: PASS |
| Copper | 2839 tracks, 1311 vias (round 2 build) |

**One command rebuilds everything:** `sh scripts/build_pcb.sh` (≈ 4 min). It runs schematic netlist → `gen_pcb.py` + `pcb_place.py` → scripted routing → leftover rounds → power widening + GND stitching → zones → silkscreen → GND fragment pass → DRC → `check_placement.py` → metrics → `check_routing.py` → the literal gate command → renders. It exits non-zero if any check fails. `PLACEMENT_ONLY=1` gives the old placement-only build.

**How the literal gate command exits 0 (G4-06).** The 18 former `lib_footprint_mismatch` warnings were intentional board-level edits (silk removed, 3D-model overrides). kicad-cli 10.0.9 ignores project `drc_exclusions` for this check (tested in several key formats, including the exact format pcbnew saves). It does honour project `rule_severities`. So `gen_pcb.py write_project` sets `lib_footprint_mismatch` to `ignore`. `check_routing.py` replaces it with a pad-by-pad compare against the library (350 footprints: pad numbers, shapes, sizes, positions, drills, layers). Any real pad difference fails the build.

**DRU units bug (found while fixing G4-04).** KiCad 10 rejects the whole `.kicad_dru` file if one value has no unit. All custom rules had been silently ignored before. All values now carry `mm`. The zone-to-USB rule, the pad-escape rules and the PWR_IN rule are therefore in force now. The 0-error DRC above is with them active.

## Gate 4 round 1 fixes
All numbers come from scripts (`out/pcb/route/check_routing.txt/.json`, `metrics.txt`, the build log). Nothing was edited by hand.

| Finding | Change (script) | Measured result |
|---|---|---|
| **G4-01** vias in SMD pads | Via keep-out over every SMD pad except the EPs (`route_lib.py`: via-block disc = pad + via radius + 0.1). EP vias are tented from the bottom only (`PCB_VIA` back tenting). EP paste becomes windowpane apertures that stay ≥ 0.075 mm clear of the drills (`route_pcb.py ep_finish`, maximal-rectangle windows). New check rule `via_in_pad` / `ep_vias`. | via-in-pad **0**. EP paste coverage: U16 53 % (6 windows), U15/U20 42 %, U5 36 %, OPA1622 U501–U801 53 % (pad area, 3 windows each). No window within 0.075 mm of a drill. |
| **G4-02** upstream USB not coupled | `usb_upstream` rewritten. J1→U1 straight; U1 flow-through on its own pins; hub leg a coupled 0.145/0.15 pair centred on U16.15/14. Bridge side (22R → pins 22/23) rewritten as a coupled pair with a 45° split at the pins. | Upstream D+/D− 9.532/9.532 mm, skew 0, 0 vias. Coupled fraction (pitch 0.295 ± 0.02): upstream **1 %** (0.1 of 12.4 mm). Bridge side **42 %** (2.1 of 5.1 mm). Hub side S1 91 %, S2 88 %, S3 83 %, S4 93 %. **Limit:** the upstream path cannot be coupled. J1's D+/D− pins sit 1.9 mm apart on U1's flow-through, and the legs are only 1.7 mm (J1→U1) and 2.5 mm (U1→U16 neck-in) long. Each leg is a separate 0.145 mm trace over L2. That is a sub-mm discontinuity at 12 Mb/s FS. |
| **G4-03** L4 back to ADR-009 | (1) VOL k_R on L1 only. (2) LRCK_SRC hop: `route_hop` allows L4 only over L3 GND, and the 3V3_D band has a notch per lane under the hop. (3) D+ pull-up R k03 on L1 (no L4). (4) Power on L4 only at full class width. The leftover router keeps a necked power route on L1. A small-pad power branch gets a stub and via, then continues at class width. (5) New L3 **V_AUX band** (FB2 → TPS2121 IN1, C3/C46, divider tops R22/R24, TP8), with 2 vias on each end of the current path. (6) U3 V_SYS pins 1↔8 tied by a fixed 0.4 mm L1 link. (7) The V_POS band C ↔ band E link is now one 10.4 mm, 0.5 mm route at the right end. Checked by `l4_forbidden` (USB_90, I²S except LRCK_SRC, crystals, VOL, power below class width) and `l4_reference` (AUDIO/LRCK on L4 must be over L3 GND / V_POS / V_NEG). | `l4_forbidden` 0, `l4_reference` 0. **L4 now has 50 nets, 721.4 mm in total** (full list in section 4). VOL_* 0 mm. USB_90 0 mm. LRCK_SRC 4.17–4.19 mm per lane, with vias at (xj+0.05, 64.1)/(xj+1.0, 60.3) and a GND via ≤ 1 mm at each (log `i2sk_l4`). L3 under it is GND fill (notch). |
| **G4-04** zone clearance to USB | DRU rule "USB_90 to zone fill ≥ 0.45" (works after the units fix). | DRC 0. `usb_zone` check 0 below 0.45. |
| **G4-05** GND via at USB vias | The USB signal paths have no vias left. CC1/CC2 (USB_CC*) vias: `gnd_spot` (radii ≤ 0.95 mm, so the 1 mm rule still holds after nm rounding). CC routes go through `route_hop`, with a final `gnd_next_to` pass. | `jump_gnd` 0 (64 signal vias checked; every USB_CC / LRCK_SRC via has a GND via ≤ 1.0 mm). Audio jumps are only reported: 19 audio vias lack a GND via ≤ 1 mm (worst POT3_R 4.22 mm). Forcing them blocked the pot routes. Their return is L2 GND, 0.1 mm below. |
| **G4-06** literal DRC command | See section 1 (severity `ignore` plus the pad-level compare). | The literal command exits **0**. |
| **G4-07** silk size | Refdes 1.0 mm / 0.15 stroke only (0.8 fallback removed). Silk lines < 0.15 thickened (`silk_minimums`). | `silk` check 0 failing. **118 refdes hidden** (list in `out/pcb/route/silk_hidden.txt`, one line). They stay in the BOM/CPL and on F.Fab. Toggle labels use the short form "1 / M / n" (the long form has no free spot). |
| **G4-08** I²S lengths, 22 Ω | Reported (no change asked). Series R is **22 Ω** at the buffer output (`make_spec.py`: "22R source damping at the buffer"). | Lane 1: bridge → buffer BCK 15.41 / LRCK 12.65 (incl. the L4 hop) / DATA 10.58 / SCK 10.05 mm. Buffer → 22R → DAC incl. TP stub: BCK 24.62, LRCK 20.99, DATA 21.86, **SCK 28.25** mm (lanes 2–4 SCK 27.25). Totals 32.4–40.0 mm. The architecture §3 wording ("≤ 30 mm per driven segment, 22 Ω at the buffer") is for the orchestrator to amend. |
| **G4-09** decoupling | C k04 placed at pin 21 (`pcb_place.py`), fed straight from the pin. C122 moved away from the H1 keep-out. Capacitor GND pads get a fallback fan-out up to 3.2 mm. New check `bridge_vdd_cap` (≤ 3.0) and `cap_gnd_via` (≤ 2.0). | C104/C204/C304/C404 → pin 21: **2.04 mm**. Worst capacitor GND pad → via: 1.43 mm (C121/C221/C321.2). C122 ≤ 1.43. |
| **G4-10** single-via L1 pour pieces | New `route_frag.py` pass (its own process after `finish`). Every L1/L4 GND piece with < 2 anchors (GND vias + THT GND pads) gets GND vias at its far end where one fits. Otherwise it is removed by a fill keep-out, unless the pour is the only connection of an SMD GND pad or track end. Pads and track ends that have their own fan-out track to a via do not count. New check `fragments` (> 5 mm with < 2 anchors). | Final run: **+16 GND vias, 35 pieces removed**. L1: 75 pieces, **1** still single-anchor (5.9 mm², < 5 mm long: the pour joins an SMD GND pad there). L4: 3 pieces, 0 single-anchor. `fragments` 0. |
| **G4-11** L3 sliver and V_BR neck | V_NEG right-edge strip removed (the band is now one rectangle; U5 feeds it by a PWR_RAIL trace). V_BR band plus a tab up to U18 pin 6 as **one** polygon (two same-net zones at one priority are a DRC error). U18.6 gets a fixed via in the tab (placed before the S2 pair routes round it). R51 moved −1.0 Y and rotated; TP6 −0.35 Y. 3V3_HUB lower-left corner cut back. | DRC 0. **Correction (round 2):** the round-1 claim "≥ 2 mm along x 55–100" was wrong. The reviewer measured 1.10 mm of total copper at X ≈ 80, and `check_routing` gave 1.03 mm on the round-1 board. Fixed in round 2: the band now has ≥ 2.75 mm of copper across it everywhere (see the round 2 table). |
| **G4-12** THT thermals + assembly order | L2/L3/L1/L4 GND zones use THT thermal relief (gap 0.3, spoke 0.4). Exception: the USB-C shell pins of J1/J2 stay solid (assembler-soldered; at J1 the L4 VBUS feed left room for only one spoke). Assembly order note in section 7. | DRC 0 (no `starved_thermal`). |

**Other script changes made on the way** (all reproducible):
- Pre-routes in the ctrl stage for nets that only fit if they go first: MUX_SS, MUX_ILM, BRSW_ILIM, MUX_OV1, HUB_OVCUR_N, HUB_PWREN_N, and the 3V3_HUB pull-up feed.
- `FAN_SIDE`: fan-out vias of C64.1/C64.2/U3.9/U3.12 are kept off the side where those nets pass.
- Bridge-side pair: no parallel pad-entry stubs. KiCad's diff-pair check counted 0.8 mm-pitch stubs as a coupled section.
- J1 VBUS stub bend lowered to 0.85 mm (PWR_IN 0.25 clearance to the A12 GND pad).

## Gate 4 round 2 fixes
All numbers come from `out/pcb/route/check_routing.txt/.json` and the build log of the final `sh scripts/build_pcb.sh` run. Nothing was edited by hand.

| Finding | Change (script) | Measured result |
|---|---|---|
| **G4-13** V_SYS L4 hop on single vias | `route_plan.power_via_arrays` runs in the stitch stage. At every place where a PWR_IN net's L4 run ends, it adds vias round the existing via, 0.9–1.8 mm away, joined to it on L1 **and** L4 at the class width (1.0 mm). Targets: 4 on the aux/system side (ADR-009: 2 × 0.3 mm per amp at the 2 A TPS2121 limit). On the USB side (VBUS_J1/VBUS_F/V_USB, eFuse-limited to ≤ 0.5 A per the ADR-009 table) the rule needs 1, and 2 are tried. New check rule `pwr_vias`: vias joined by short tracks count as one group. | **V_SYS: 4 + 4 vias** at the two ends of the hop. V_SYS on L4: 8.85 mm, all 1.0 mm wide. USB side: VBUS_J1 2/1/1, V_USB 2/1/1/2. That meets the ADR rule; there is no room for a second via at U1's middle column or at J1's east VBUS pad. |
| **G4-13** V_AUX L3 band, 2 + 2 vias | Each end of the band gets up to 4 vias (`stage_fanout`). They are fanned out from FB2.2, from C3.1 or U3.7, or joined on L1 to the end's existing V_AUX copper, with holes ≥ 0.85 mm apart. To make room at the C3 end, the U3 pin-9 GND via goes straight up and C4 moves +0.25 Y, so MUX_ILM still passes between them. | **V_AUX band: 4 vias at FB2.2, 4 at the C3.1 / U3.7 end** (`pwr_vias` PASS). |
| **N12** V_POS band link (all 4 OPA1622 V+) | The same `power_via_arrays` pass with a target of 2 for V_POS. | **Band link: 2 + 2 vias** (ends (134.3, 28.0) / (134.3, 17.55)). The other V_POS L4 run (U4 feed) also has 2 + 2. |
| **G4-11 / N15** V_BR neck, notes said "≥ 2 mm" | (1) The USB-pair GND stitching vias are kept ≥ 0.6 mm outside every L3 power band (their antipads were the neck). (2) The V_BR band grows 1.0 mm to the front (Y 67.6–72.2). (3) New check rule `l3_section`: the minimum copper across each horizontal L3 band, on vertical cuts every 0.1 mm, must be ≥ 2.0 mm for V_BR (the other bands are reported). | **V_BR min copper section 2.75 mm** (at KiCad X 180.4; it was 1.03 mm). Other bands, reported only: V_NEG 5.18, 3V3_D 3.80, 3V3_A 1.80, V_POS_E 0.86 (at the OPA1622 EP via rows), V_POS_C 0.70 (at the OPA1612 pin rows). These V_POS / 3V3_A minima are via-antipad rows under ≤ 170 mA rails; they were not asked about and are not changed. USB-pair stitching vias: 85 (was 109). |
| **N15** "return is L2, 0.1 mm below L4" | Notes corrected: L4's nearest plane is **L3 at 0.099 mm**. | Section 4. |
| **SRC2/3/4_R over an L3 gap** | New report in `check_routing.py`: `l4_audio_over_l3_void_mm` (the L4 length of every AUDIO / AUDIO_OUT / LRCK_SRC net with no L3 copper under it, outside 0.65 mm of its own vias). LRCK_SRC over a void fails `l4_reference`. | **SRC2_R / SRC3_R / SRC4_R: 3.51 mm each** over the merged toggle antipads. Also SRC1_R 1.89, POT2_L / POT3_L 1.39, SRC k_L 1.15, the rest ≤ 0.15 mm. LRCK_SRC 0. Listed with the L4 net list in section 4. This goes into the ADR-009 amendment (G4-03R, user decision); there is no layout change. |

**Build robustness:** `route_pcb.sh` now stops when the stitch or leftover stage crashes. It used to pipe their output into `grep … || true`, which hid a crash during this round.

**Results (round 2 build):**
- The literal `kicad-cli pcb drc --exit-code-violations --schematic-parity` exits 0: 0 violations, 0 unconnected, 0 footprint errors.
- `check_placement` PASS, `check_routing` PASS, `impedance.py` PASS.
- Renders refreshed.
- Placement move: C4 +0.25 Y.

## 2. Method
- **Scripted router, not hand-drawing.** All critical nets are routed by `scripts/route_plan.py`, using a grid A* router (`scripts/route_lib.py` + `scripts/route_astar.c`).
  - Grid 0.05 mm, 8 directions.
  - Clearances come from per-class distance fields, plus pad-escape relax discs.
  - The stages run in order, and each stage's copper is cached in `out/pcb/route/stage_*.json`:
    1. **usb**: upstream pair as fixed geometry; 4 downstream pairs as an A* centre line with ± offset; bumps for length matching; GND stitching vias along the pairs.
    2. **xtal**
    3. **i2s**
    4. **fanout**: EP via arrays, GND vias, power vias into their own L3 band.
    5. **audio**
    6. **ctrl**
    7. **leftover**: everything still in KiCad's own ratsnest (`unconnected_items` of a DRC run), 4 rounds.
    8. **stitch**: power widening, then GND stitching.
- `scripts/route_pcb.py` writes the board. It adds the tracks and vias locked, makes the zones (`scripts/route_zones.py`), fills, runs the silkscreen pass (`scripts/route_silk.py`), and saves.
- **Freerouting was tried and replaced** (the brief's step 3). Freerouting 2.1.0 ran headless on Temurin 21 with `scripts/dsn_prep.py`: inner layers as planes, class clearances, critical nets fixed.
  - It left **207 of 276 connections unrouted** after 14 passes, with no progress after pass 12 (`out/pcb/route/freerouting.log`).
  - The in-house leftover router connects all of them in 3 rounds. It routes on L1/L4 at class width, prefers L4 for slow signals, and steps down in width only where a fine-pitch pin forces it.
  - `USE_FREEROUTING=1 sh scripts/route_pcb.sh` still runs the Freerouting path.
- **Power widening (stitch stage).** The leftover router caps a route at its narrowest landing pad. A pass then brings every PWR_IN / PWR_RAIL segment back up to the class width (1.0 / 0.5) wherever clearance allows. Where a segment ends on a pad, it keeps the neck only over the last (half pad + 0.3 mm). Counts (this build): 183 segments widened, 5 split, 123 kept narrow (all on L1; L4 power is laid at class width from the start).

## 3. Planes and zones (ADR-009)
- **L2 (In1)** is solid GND, clearance 0.2.
  - Render `out/pcb/routed/L2_In1.Cu.png`: the only openings are via antipads and THT holes. No slots, no via fences.
  - Stitching vias are kept ≥ 1.5 mm apart.
  - Holes stay ≥ 0.25 + 0.05 mm from pad drills. A rasterised hole keep-out was added after a first run had 8 hole_to_hole warnings at the jack and pot pins.
- **L3 (In2)** has the power bands, prio 5, with GND fill elsewhere. Bands: V_POS (C and E, tied by one 0.5 mm link at x ≈ 134, 2 vias per end), V_NEG (right-edge strip removed, G4-11), 3V3_A, 3V3_D (notched under each LRCK hop), V_BR (Y 67.6–72.2, with the U18 tab), 3V3_HUB, V_USB, **V_AUX** (new, under the power mux).
  - Render `L3_In2.Cu.png`: bands continuous, GND fill between them.
  - Foreign vias may pass through a band (antipads). The stitching grid only places GND vias where L3 is GND fill.
- **L1/L4** have GND pours, stitched as follows:
  - a 5 mm grid wherever a via fits and L3 is GND fill: 392 vias;
  - an edge fence every 3 mm, 0.9 mm inside the outline: 130 vias;
  - along the USB pairs, 2.5 mm pitch, 0.95 mm off the pair, not within 0.6 mm of an L3 power band: 85 vias;
  - fragment pass (G4-10): 16 vias.
- **Island removal is set to *always*** on every zone. There is no floating copper (the 26 isolated-copper warnings of the first run are gone).
- **EP thermal vias** (27 in total):
  - U16: 5
  - U5/U15/U20: 2 each
  - each OPA1622 EP: 4 to V_NEG, on its band.

  Tented from the bottom, with windowpane paste on top that clears the drills (G4-01). No vias in any other SMD pad.

## 4. Critical nets
**USB** (90 Ω: 0.145 / 0.15 on L1 over L2). Lengths in mm (`metrics.txt`); the match target is ≤ 0.15 mm.

| Pair | D+ | D− | Skew | Vias | Coupled (pitch 0.295 ± 0.02) |
|---|---|---|---|---|---|
| Upstream J1 → U1 → U16 | 9.532 | 9.532 | 0.000 | 0 | 1 % (see G4-02 limit) |
| S1 hub → 22R | 80.170 | 80.169 | 0.001 | 0 | 91 % |
| S2 | 39.738 | 39.738 | 0.000 | 0 | 88 % |
| S3 | 26.144 | 26.144 | 0.000 | 0 | 83 % |
| S4 | 64.307 | 64.307 | 0.000 | 0 | 93 % |
| S1–S4 22R → bridge pins | 3.813 | 3.772 | 0.041 | 0 | 42 % |

- **Upstream:** the USB-C A6/A7 ↔ B6/B7 duplicate-pad links (5.25 mm in total) are not counted in the length.
- **Bridge side:** the 1.5 k D+ pull-up R k03 is fed on L1 from R k01.2 (1.48 mm branch). No L4, no vias (the former Deviation A is gone).
- **No USB signal copper on L4. No vias on any USB signal path.** USB_CC1/CC2 use L4 (3.82 / 2.42 mm). Every CC via has a GND via ≤ 1 mm.

**I²S** (L1, Default 0.2; series 22 Ω at the buffer output). Totals are 32.4–40.0 mm per net (G4-08 row above). There is one crossing per lane, between the 22R pads. LRCK_SRC makes one L4 hop per lane, 4.17–4.19 mm with 2 vias. L3 under the hop is GND fill (3V3_D band notch), and each hop via has a GND via ≤ 1 mm.

**Crystals:** bridges XTI 8.63 / XTO 12.73 mm, hub XI 3.13 / XO 5.79 mm, no vias. Vias are kept out under the crystals.

**Audio** (AUDIO 0.25, AUDIO_OUT 0.5, clearance 0.3):
- Mostly L1, symmetric per lane. The DAC outputs have fixed L/R split lead-outs. 4 sleeve vias per jack.
- **VOL k_L/k_R: L1 only** (0 mm on L4).
- Short L4 jumps remain on POT/SRC/ATT nets (list below). L4 is allowed only where L3 is GND fill or inside the V_POS/V_NEG bands by ≥ 0.6 mm (`quiet_l3`), and L4 costs 4 × L1. `l4_reference` checks this: 0 failures.
- 52 audio jump vias; 33 have a GND via ≤ 1 mm, 19 do not (worst 4.22 mm, POT3_R). L4's nearest plane is **L3, 0.099 mm away** (L2 is ≈ 1.38 mm away). Under these jumps L3 is mostly GND fill or the V_POS/V_NEG band, except the voids listed with the L4 net list. These are low-frequency line-level nets, so the return spreads resistively over L3/L2, which are tied by the 5 mm stitching grid. Forcing a GND via at each blocked the pot routes.

**Power:** trunks at class width. **L4 carries power only at its class width:** VBUS_J1 1.0, V_USB 1.0, V_SYS 1.0, V_POS 0.5, V_NEG 0.5, 3V3_D 0.5. The via groups at the L4 ends are listed in the Gate 4 round 2 table and in `check_routing.json` (`power_layer_change_vias`). Narrow power branches stay on L1: USB-C VBUS cross-links 0.3 mm, V_SYS single-load feeds 0.3 mm, 3V3_HUB pull-up feed 0.25–0.4 mm, fine-pitch pin feeds. Branch currents ≤ 0.3 A (ADR-009 reasoning unchanged).

**L4 net list** (all 50 nets, length on L4 in mm, measured by `check_routing.py` from the board):

| Net | L4 mm | over no L3 copper (mm) |
|---|---|---|
| 3V3_D | 6.91 |  |
| AMP_EN | 303.16 |  |
| EFUSE_FAULT | 2.83 |  |
| HUB_OVCUR_N | 13.29 |  |
| HUB_PWREN_N | 8.02 |  |
| MUX_PR1 | 4.75 |  |
| POT2_L | 4.91 | 1.39 |
| POT2_R | 4.32 | 0.05 |
| POT3_L | 4.91 | 1.39 |
| POT3_R | 4.32 | 0.05 |
| POT4_L | 1.40 | 0.15 |
| POT4_R | 1.34 | 0.05 |
| RAIL_EN | 36.66 |  |
| S1_ATT_R | 1.79 |  |
| S1_BR_VDD | 14.68 |  |
| S1_DAC_VNEG | 7.98 |  |
| S1_I2S_LRCK_SRC | 4.19 |  |
| S1_SSPND | 36.03 |  |
| S2_ATT_R | 1.79 |  |
| S2_BR_VDD | 14.68 |  |
| S2_DAC_VNEG | 7.98 |  |
| S2_I2S_LRCK_SRC | 4.17 |  |
| S2_SSPND | 15.20 |  |
| S3_ATT_R | 1.79 |  |
| S3_BR_VDD | 14.68 |  |
| S3_DAC_VNEG | 7.98 |  |
| S3_I2S_LRCK_SRC | 4.17 |  |
| S3_SSPND | 4.34 |  |
| S4_BR_VDD | 14.68 |  |
| S4_DAC_VNEG | 7.98 |  |
| S4_I2S_LRCK_SRC | 4.17 |  |
| S4_SSPND | 22.70 |  |
| SRC1_L | 1.77 |  |
| SRC1_R | 11.34 | 1.89 |
| SRC2_L | 2.48 | 1.15 |
| SRC2_R | 5.71 | 3.51 |
| SRC3_L | 2.48 | 1.15 |
| SRC3_R | 5.71 | 3.51 |
| SRC4_L | 2.48 | 1.15 |
| SRC4_R | 5.57 | 3.51 |
| SSPND_ANY | 14.65 |  |
| SUP2_SENSE | 1.77 |  |
| SUP_SENSE | 1.27 |  |
| USB_CC1 | 3.82 |  |
| USB_CC2 | 2.42 |  |
| VBUS_J1 | 6.34 |  |
| V_NEG | 4.95 |  |
| V_POS | 18.45 |  |
| V_SYS | 8.85 |  |
| V_USB | 37.70 |  |

Total 725.5 mm (round 2 build). The last column (`check_routing.py`, `l4_audio_over_l3_void_mm`) is the length of an AUDIO / LRCK_SRC L4 run with no L3 copper under it at all, not counting 0.65 mm round its own vias. **SRC2_R, SRC3_R and SRC4_R each run 3.51 mm over an L3 void** at the toggle SW k01 pins 5/6, where the THT antipads merge. The other entries are ≤ 1.9 mm, at pot and toggle pins. LRCK_SRC: 0 (a void under it fails the check). Control nets (AMP_EN 303 mm, RAIL_EN, SSPND, HUB_*, EFUSE_FAULT, SUP*_SENSE, MUX_PR1, S k_BR_VDD, S k_DAC_VNEG) are slow DC/logic. AMP_EN is one L4-preferring chain with 9 vias.

## 5. Placement moves made for routing (`scripts/pcb_place.py`; `check_placement.py` PASS afterwards)
- **USB lanes** (xj = lane X, yb = bridge pin row):
  - R k02 (D− 22R) at (xj + 9.1, yb + 0.85), rot 180; R k01 (D+ 22R) at (xj + 9.1, yb + 2.45), rot 180
  - R k03 (1.5 k pull-up) at (xj + 7.975, yb + 4.7), rot 90: fed on L1, the pair passes east of it
  - C k04 (VDD 1 µF) at (xj + 6.65, yb − 0.7), aimed at pin 21: 2.04 mm (G4-09)
  - R k04 (DT pull-up) at (xj + 3.15, yb − 6.45): room for the LRCK hop and its GND via
  - R k05 rot 270 (short XTO); C k06 X −0.18
- **Lane 1:** C122 at (xd − 1.7, OPA_Y − 3.6), out of the H1 keep-out (G4-09). Output lanes: bleed resistors R b04/R b03 swapped (Y 13.3 / 15.0), so POT_R takes the lower slot.
- **I²S TPs:** Y order 47.0 / 52.6 / 49.8 / 44.2 for BCK / LRCK / DATA / SCK.
- **Test points:**
  - TP1–TP5: Y 81.2
  - TP18 to (53.0, 81.35)
  - TP6 to (65.4, 68.85) (Gate 4: −0.35 Y, R51 courtyard)
- **Hub and power area:**
  - R52 X 70.7 (Gate 4: HUB_OVCUR_N passes east of it); R53 X 70.9
  - R51 at (65.9, 71.6), rot 270 (Gate 4: room for the U18.6 V_BR via; pad 1 faces U18 pin 5)
  - R25 / C4 swapped (R25 at 148.6, 80.0 rot 90; C4 at 145.5, 80.85, +0.25 Y in round 2): MUX_ILM and MUX_SS leave TPS2121 pins 10/11 without crossing
  - C60: Y 77.0; C65: Y 72.6; C24: rot 270
- **Board rules** (`gen_pcb.py` → `hw/hpa4.kicad_dru`, all values with `mm` units):
  - "USB_90 pad escape" and "AUDIO pad escape at fine-pitch parts": a 0.2 clearance inside the courtyards of the listed fine-pitch parts only, because the 0.45 / 0.3 class clearance cannot be met between 0.5 mm-pitch pins. The USB rule also matches items inside the courtyard (`intersectsCourtyard`).
  - "PWR_IN pad escape at the power mux": 0.2 inside U3's courtyard.
  - "USB_90 to zone fill ≥ 0.45" (G4-04).

## 6. Silkscreen (`scripts/route_silk.py`)
- **Labels:**
  - "OUT 1–4" above each jack (OUT 1 turned 90° beside U103 for space).
  - "1 / M / n" beside each toggle's pins, rotated (the long form "1 / mute / n" finds no free spot since the Gate 4 moves; the script tries it first).
  - "USB" and "5V DC" at the rear connectors.
  - Bottom: "HPA-4 rev B  2026-12-14" (the JLC order-number placeholder was removed 2026-12-15: JLC no longer uses order numbers).
- **Reference designators** go to the nearest free spot. That spot must keep clear of exposed pads (0.15), other silk (0.1), part bodies (Fab outline, and the courtyard for panel parts) and the edge (0.3). Text is 1.0 mm high with a 0.15 mm stroke, with no smaller fallback (G4-07). Silk lines under 0.15 mm are thickened to 0.15 (859).
  - 232 are placed.
  - **118 are hidden on silk** (dense 0402/0603 rows; list in `out/pcb/route/silk_hidden.txt`): C103 C107 C117 C118 C122 C20 C205 C217 C218 C222 C23 C24 C3 C301 C305 C317 C318 C322 C36 C38 C4 C404 C405 C407 C417 C418 C422 C43 C45 C46 C48 C501 C60 C601 C61 C62 C65 C66 C701 C801 R103 R106 R107 R108 R110 R111 R113 R115 R116 R15 R16 R2 R201 R203 R206 R207 R208 R21 R210 R211 R213 R215 R24 R25 R26 R27 R30 R303 R305 R306 R307 R308 R310 R311 R313 R315 R402 R403 R404 R406 R407 R408 R410 R411 R413 R415 R47 R501 R51 R52 R54 R55 R601 R603 R604 R701 R703 R704 R801 R803 R804 SW601 SW701 SW801 TP17 TP26 TP3 TP4 TP8 U103 U20 U203 U303 U403 Y101 Y201 Y301 Y401 (all 118). They stay in the BOM/CPL and on the Fab layer. JLC assembly does not need them.
- **Library silk removed (162 items):**
  - silk past the board edge (panel parts);
  - silk on another part's pad. This includes the PCM5102A pin-1 wedge, which lay on its CAPP capacitor. A 0.5 mm pin-1 dot was re-added next to pin 1 for all 4 DACs.
- **Result:** no silk_overlap, silk_over_copper or silk_edge warnings.
- **`lib_footprint_mismatch`:** U102–U402, the jacks, toggles, pots, J1/J2 and D3 differ from the library only by the removed silk above and the 3D-model overrides. The check is set to `ignore` in the project and replaced by `check_routing.py`'s pad-level compare (section 1).

## 7. Assembly order (G4-12) and open risks
**Assembly order for the front row** (hand assembly after JLC SMT):
1. Solder the jacks J501–J801 and trim their R/S pins to 0.5 ± 0.1 mm below the board.
2. Fit the 1.0 mm FR4 pot spacers.
3. Fit and solder the pots RV501–RV801 (bottom side).

The jack and pot GND THT pads have thermal spokes on every layer (G4-12) for hand soldering. The toggles are soldered with the jacks.

**Open risks / not verified:**
- **EP vias are tented from the bottom, not filled.** The paste windows clear the drills, so solder should not wick. JLC POFV (filled vias) stays an option at Phase 5 ordering.
- **Upstream USB coupling is 1 %** (G4-02 limit above). These are sub-mm uncoupled legs at 12 Mb/s FS. No field-solver check was made of the uncoupled 0.145 mm legs near the U1 pins.
- **19 audio L4 jump vias have no GND via ≤ 1 mm** (reported, not forced).
- **Freerouting 2.1.0 has no published checksum.** Size, zip integrity and SHA-256 were recorded (Environment in STATUS). It is not used in the final route.
- **USB impedance** relies on ADR-009's geometry. JLC's own calculator cross-check is still open (from ADR-009).
- **Silk:** the toggle-lever direction of "1 / M / n" must be checked on the sample (parts/datasheets/NOTES.md).
- **V_AUX L3 band:** the 2 A fault current of the aux path flows FB2.2 → 4 vias → L3 → 4 vias at C3.1 / U3.7 → L1 to U3.7. The reviewer's estimate (round 2) for 2 vias at 2 A was ΔT 4.6 °C external / 22 °C internal; with 4 vias each via carries about half of that current.

## 8. Renders (`sh scripts/render_routed.sh`, looked at)
`out/pcb/routed/`:
- 3D: `top.png`, `bottom.png`, `angled_front.png`
- Copper layers: `L1_F.Cu`, `L2_In1.Cu`, `L3_In2.Cu`, `L4_B.Cu` (`.svg` + `.png`)
- Silkscreen: `silk_top`, `silk_bottom` (`.svg` + `.png`)

What the renders show:
- L2 is solid.
- L3 bands are continuous (V_BR with its U18 tab, the new V_AUX band, the 3V3_D notches under the LRCK hops).
- L1/L4 pours have no islands, slivers or acid-trap corners at the routed joints (45° routing throughout).
- L4 (`L4_B.Cu.png`): AMP_EN zig-zag chain, short control and audio jumps; no wide power runs except the class-width feeds.
- Labels are visible above the jacks and beside the toggles.
