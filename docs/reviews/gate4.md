# Gate 4 review: PCB layout (rev B board, commit 9c49ccb)

_2026-12-14, design-reviewer. I did not create this layout. I reviewed `hw/hpa4.kicad_pcb` against `docs/requirements.md`, ADR-009 (accepted), `docs/architecture.md` §3/§4, `mech/interface.yaml` rev 3, the BOM and the netlist spec. `routing_notes.md` and `placement_notes.md` told me what was claimed; they are not evidence. I re-ran the project checks. I also wrote my own measurement scripts, which share no code with `route_metrics.py` or `impedance.py`. They are in `/private/tmp/claude-502/s/284882086479/scratchpad/gate4/`:_
- _`dump.py`: pcbnew dump of tracks, vias, pads, zone fills and fields._
- _Shapely analyses: `l4.py`, `l4ref.py`, `l4gap.py`, `l4xt.py`, `usb*.py`, `clr.py`, `planes.py`, `l3.py`, `neck*.py`, `conn.py`, `vip*.py`, `dfm.py`, `frag.py`, `l1void.py`._
- _`zsolve.py`: my own 2-D finite-difference field solver._
- _`silk.py` and `fpcmp.py`._
- _`plot.py`: my own per-layer plots, `lane1.png` and `right.png`._

## Verdict: **NOT PASSED. Conditional: 0 BLOCKER, 3 MAJOR, 9 MINOR, 10 NOTE.**

The board is electrically sound. These all hold:
- L2 is truly solid under every L1 route.
- The USB pairs are clean.
- DRC errors, unconnected items and parity are all 0.
- The fields match the BOM.
- Thermal is fine.

I found no defect that would stop the board from working. The 3 MAJORs need either a fix or a recorded user acceptance before Phase 5:
- **G4-01** (via-in-pad): an assembly-yield issue that the notes do not disclose.
- **G4-02**: a requirement R8.3 deviation on the only high-speed pair, which the notes misreport.
- **G4-03**: L4 use that breaks an ADR the user accepted, which the notes misreport.

G4-02 and G4-03 carry low electrical risk; my numbers are below. They are MAJOR because the user accepted the requirement and the ADR, and the routing notes say they are met.

## Checks re-run

| # | Check | Result |
|---|---|---|
| 1 | `kicad-cli pcb drc --schematic-parity --severity-all` (KiCad 10.0.9) | 18 violations, all `lib_footprint_mismatch` warnings; 0 errors, 0 unconnected, 0 parity |
| 2 | **Brief's literal gate command** `kicad-cli pcb drc --exit-code-violations --schematic-parity` | **Exit 5**: the 18 warnings count as violations (G4-06). With `--severity-error`: exit 0 |
| 3 | `check_placement.py` (KiCad python) | PASS, 0 failing |
| 4 | `impedance.py` | PASS |
| 5 | `check_bom.py` | PASS (stock warnings: pots 133, PCM2706C 195) |
| 6 | `compare_netlist.py` | PASS, 233/233 nets |
| 7 | Own field check, board footprint vs `bom_master.csv` | 305 parts: Value, Footprint, LCSC Part #, MPN all equal. No part on the board is missing from the BOM, and none is DNP |
| 8 | Own footprint-vs-library compare, 7 of the 18 mismatches | Pads identical: number, position, size, drill. RV501 differs only by the bottom-side mirror. The differences are silk/graphics item counts and 3D models (jack: lcsc .wrl; pots: + spacer model). **The mismatches are justified** |
| 9 | Own impedance solver (FD Laplace, uniform 15 µm mask) | 0.145/0.15 pair: **89.0 Ω**; author 89.4 Ω. Agrees |

## Findings

### G4-01 MAJOR: 49 open vias sit inside non-EP SMD pads. The routing notes disclose only the EP arrays.
- **Evidence (`vip2.py`):** 49 vias have their 0.3 mm drill centre inside a signal or passive SMD pad. The EP arrays add another 27 (U16 ×5, OPA1622 ×4 each, U5/U15/U20 ×2).
- Board setup is `filling no`, `plugging no`, `capping no`. Tenting does not help, because the via lies inside the pad's mask opening.
- **21 vias are on IC leads:**
  - TQFP-32 GND leads U101/201/301/401 pins 4 and 7 (pad 0.55 wide; 80 % of the drill is in the pad);
  - TSSOP-20 PCM5102A pin 10 ×4;
  - SOIC U403.6 (S4_BUF_R);
  - SOT-23 U1.2, U1.5, U2.5, U7.1 (×2), U18.6, D4.2, D5.3.
- **26 vias are on 0603/0805 passive pads:**
  - R101/201/301/401.2;
  - R103/203/303/403.2;
  - R104/204/304/404 both ends;
  - R22.1, R29.1, R52.1, R53.1, R604.1, R18.2;
  - C20.1, C106.2, C206.2, C303.2, C501.1.
- Also Y2.4 and D2.2.
- Several drills straddle the pad edge (45–73 % inside). Paste then wicks down an open barrel at the edge of a 0603 pad, which is the classic tombstoning case.
- The OPA1622 EP paste windows (1.5 × 1.06) each contain 2 open vias.
- JLC's capabilities page (read 2026-12-14) lists via-in-pad (epoxy/copper fill + cap) as default only for 6 layers and up. For 4 layers it is an option; its cost is not stated.
- **Fix:**
  - Move the 49 signal/passive vias off the pads (dog-bone, ≥ 0.1 mm mask web). The router already does this elsewhere.
  - For the EP arrays, either order via-in-pad fill + cap and set `filling`/`capping` in the board setup so the fab drawing says so, or tent/plug the EP vias from the bottom and window the paste between the vias.
  - Record the choice in the Phase 5 order notes.

### G4-02 MAJOR: The upstream (480 Mbit/s) pair is never routed as a coupled 90 Ω pair (R8.3)
- **Evidence (`usb3.py`, `zsolve.py`):** I sampled USB_DP_J against USB_DN_J every 0.05 mm (228 samples).
  - Edge-to-edge gap: **0 % of the length at 0.15 mm**; median 1.02 mm, min 0.355, max 1.755.
  - Geometry (`USB_DP_J`/`USB_DN_J` segments):
    - D+ and D− approach the USB-C pads separately.
    - Through the USBLC6 they are 1.9 mm apart at centres.
    - From U1 to U16 they run 2.78 mm at a 0.355 mm gap.
  - My solver: 0.145 mm lines at a 0.355 gap give **97.9 Ω**; at 1.755 gap, **101.6 Ω** (≈ +9 to +13 % over 90).
  - The downstream FS pairs, by contrast, hold 0.150 mm over 68–88 % of their length.
- **Electrical judgement:** the run is about 9.45 mm, i.e. 57 ps at 6.0 ps/mm. USB 2.0 HS edges are ≥ 100 ps, typically ~500 ps. A 100 Ω section that short is a small lumped discontinuity, comparable to the receptacle and the ESD package. I expect HS enumeration to work.
- **Why it is still MAJOR:**
  - R8.3 says 90 Ω ±10 % with geometry from the stackup. The routing notes present this pair as "fixed geometry, skew 0.000", which implies compliance.
  - The section between the SOT-23-6 flow-through pins cannot be coupled. J1→U1 (~3 mm) and U1→U16 (~3 mm) could be.
- **Fix:** route J1→U1 and U1→U16 as a 0.145/0.15 coupled pair, necking only at the pins. Alternatively, record a user-accepted R8.3 deviation for the ≈ 2.3 mm ESD flow-through plus pin escapes, with the numbers above. Correct `routing_notes.md` §4 either way.

### G4-03 MAJOR: L4 use departs from the accepted ADR-009, and `routing_notes.md` misreports it
ADR-009 allows these on L4:
- slow control;
- "short audio jumps only where L3 underneath is GND fill or a quiet analog rail".

It also says "USB and I²S must therefore never be routed on L4". The routing notes say "the only L4 copper is deviations A, B and C".

**What is actually on L4** (`l4.py`, `l4ref.py`, `l4gap.py`): 805 mm of copper on 64 nets.

| Item | Measured | ADR-009 |
|---|---|---|
| **AMP_EN**: the "long diagonals in every lane" | 304.3 mm on L4 (+53.8 mm L1, 17 vias). Per lane: a 28.1 mm diagonal, an 18.3 mm diagonal and a 13.2 mm vertical. Over L3: 3V3_A 86.8, V_NEG 70.9, GND 64.9, V_POS 37.8, 3V3_D 11.0, V_BR 4.3 mm; 13.5 mm over band gaps | Allowed (slow control). DC net with a 10 k pull-up; no L4 audio within 1 mm. **Acceptable** |
| **VOL1–4_R** (pot wiper → OPA1622 +IN) | **15.68 mm each: the author's figure is confirmed exactly** (4 segments). Over L3: **V_POS 6.8, GND 3.9, V_NEG 2.3 mm**, 2.7 mm at own antipads. It crosses 2 band gaps (0.80 mm of gap) and changes L3 net 6 times. Its first via is 3.65 mm from the nearest GND via. The L channel stays on L1 over L2, so L and R are not symmetric | **Not "short"**, and mostly over power bands |
| S1–4_I2S_LRCK_SRC | 5.84 mm, 2 vias each. Over L3: **3V3_D 2.8 mm, GND 1.5**, own antipads 1.6. Nearest GND vias 0.95 / 1.53 mm. The notes' "L3 under that hop is GND fill" is **false** | **Forbidden** ("never") |
| S1–4_USB_DP (pull-up branch) | 2.55 mm, 2 vias, over V_BR 1.4 mm. GND via 2.5–2.9 mm away; ADR-009 asks ≤ 1 mm | **Forbidden** ("USB never") |
| Power nets | V_SYS 19.0 mm (0.25–1.0 wide), V_AUX 15.7, V_NEG 14.1, V_POS 8.9 (3.8 mm of it at **0.2 mm**), VBUS_J1 7.9, V_USB 4.8, 3V3_D 4.8, V_BR 4.2, CP_OUT 2.3, 3V3_HUB 1.4, VBUS_F 1.7 | Not in the L4 list |
| Other audio jumps | POT2/3/4, SRC1/2/3/4, S4_BUF_R: 1.3–7.2 mm. 1.25–1.43 mm over band gaps for SRC4_R, POT2_L | Partly over V_POS |

**Electrical judgement (my numbers):**
- The 0.25 mm L4 trace sits 0.0994 mm above L3. From my solver, that gives ≈ 0.16 pF/mm. VOL_R therefore couples ≈ 1.1 pF to V_POS and ≈ 0.37 pF to V_NEG.
- At the worst wiper source impedance (~2.5 kΩ, 10 k pot at mid):
  - Audio band, 20 kHz: coupling = 2π·20k·2.5k·1.1p = 3.5·10⁻⁴ (−69 dB) of the TPS7A20 rail noise. That is nV-level and negligible.
  - At 2 MHz, from the LM27761 residual on V_NEG: ≈ −39 dB. With ~1 mV assumed residual, that is ~12 µV out of band at the OPA1622 input.
- The I²S LRCK hop is a 48 kHz signal with fast edges. Over 2.8 mm of 3V3_D, its return must close through the 3V3_D decoupling. This is a small EMI loop, not a timing risk.
- **Conclusion:** none of these is likely to be audible or measurable. The issue is that an ADR the user accepted is broken in 4 ways, and the notes say otherwise.

**Fix (pick one, and the user decides):**
1. Amend ADR-009, with user acceptance, to list the actual L4 categories and limits: control; power branches ≥ 0.5 mm; audio jumps ≤ 16 mm with the measured coupling; the LRCK and USB-stub exceptions.
2. Reroute:
   - VOL_R on L1 symmetric with VOL_L, or at least over L3 GND only, with a GND via ≤ 1 mm from each signal via;
   - LRCK on L1 (move the crystal-cluster parts by ~0.5 mm);
   - the D+ pull-up branch on L1.

In both cases, correct `routing_notes.md` §3/§4 ("only deviations A/B/C", "L3 under LRCK is GND fill", "a GND via next to each signal via").

### G4-04 MINOR: The L1 GND pour sits 0.30 mm from the USB pairs, not ≥ 0.45 mm (ADR-009)
- **Evidence (`usbpour.py`):** length of each net with pour < 0.45 mm (all at exactly 0.300 mm):

  | Net | Length with pour < 0.45 mm |
  |---|---|
  | S1 D+ | 53.3 of 83.4 mm |
  | S1 D− | 62.1 of 83.4 mm |
  | S2 D+ | 27.2 of 42.1 mm |
  | S2 D− | 14.1 of 42.1 mm |
  | S3 D+ | 5.4 of 25.5 mm |
  | S3 D− | 20.0 of 25.5 mm |
  | S4 D+ | 58.8 of 63.6 mm |
  | S4 D− | 44.1 of 63.6 mm |
  | Upstream D+ | 5.9 mm |
  | Upstream D− | 6.9 mm |
- The DRU rule `A.Type == 'track' && A.NetClass == 'USB_90'` does not govern the zone fill, which uses the 0.3 zone clearance.
- No non-zone copper is < 0.45 mm outside the escape courtyards (`clr.py`: 0 hits).
- **Impact (`zsolve.py`):** a coplanar pour at 0.30 mm gives 87.0 Ω, against 89.0 Ω without it. That is −2 Ω and still within ±10 %.
- **Fix:** add a rule that the zone fill honours, e.g. `(condition "A.NetClass == 'USB_90' && B.Type == 'zone'") (constraint clearance (min 0.45))`, or a USB keep-out. Then refill.

### G4-05 MINOR: The bridge-side D+ branch vias have no GND via within 1 mm (ADR-009)
- S*_USB_DP vias at e.g. (118.40, 130.45) and (120.45, 129.25): the nearest GND via is 2.92 / 2.52 mm away.
- DC branch only, so the electrical impact is nil. Closes with G4-03 option 2, or is listed in the ADR amendment.

### G4-06 MINOR: The gate command in the brief exits non-zero
- `kicad-cli pcb drc --exit-code-violations --schematic-parity` returns **5**, because of the 18 `lib_footprint_mismatch` warnings. Gate 4 asks for "0 errors", and that is met.
- I checked 7 of the 18 against the library: the pads are identical, and the warnings are justified (check 8 above).
- CLAUDE.md says a gate passes only when the scripts pass, so the literal command should exit 0.
- **Fix:** either add DRC exclusions with a comment for these 18 items in `hpa4.kicad_pro`, or save the edited footprints into a project library (`hw/libs/hpa4.pretty`) and point the 18 parts at it.

### G4-07 MINOR: Silkscreen is below JLC minimums
- 50 reference designators use the 0.8 mm / 0.12 mm fallback. JLC's minimum text is 1.0 mm height with 0.15 mm stroke (capabilities page).
- 852 footprint silk lines are 0.12 mm (JLC min line 0.15).
- **Fix:** hide the 50 refdes (as was done for the 78), or set them to 1.0/0.15. The 0.12 mm outlines are stock KiCad and usually print; accept them as a NOTE or thicken to 0.15.

### G4-08 MINOR: I²S lengths and series R differ from architecture §3. Not an electrical problem.
- **Measured (lane 1, `l4.py` / own sums):**

  | Segment | Length |
  |---|---|
  | Bridge → 74LVC125A, BCK | 15.4 mm |
  | Bridge → 74LVC125A, SCK | 11.3 mm |
  | Bridge → 74LVC125A, DATA | 11.5 mm |
  | Bridge → 74LVC125A, LRCK | 6.5 mm L1 + 5.8 mm L4 |
  | Buffer → R → DAC (incl. TP stub), BCK | 24.6 mm |
  | Buffer → R → DAC (incl. TP stub), SCK | **28.3 mm** |
  | Buffer → R → DAC (incl. TP stub), DATA | 21.9 mm |
  | Buffer → R → DAC (incl. TP stub), LRCK | 21.0 mm |

- Bridge-to-DAC totals are 32.5–40 mm, against "< 30 mm". The series R is **22 Ω** (BOM), not the "33 Ω at source" of §3.
- **Judgement:**
  - The 0.2 mm trace is 43.4 Ω (my solver), at 6.15 ps/mm.
  - A 74LVC125A edge is ~1 ns. The lumped limit, tr/(6·tpd), is ≈ 27 mm. The longest driven segment (28.3 mm, 174 ps one-way) is at that limit.
  - The source match is good: 22 Ω plus the LVC output (~12–20 Ω) ≈ 34–42 Ω against a 43 Ω line, so ringing is well damped.
  - The bridge→buffer segments are ≤ 15.4 mm and driven by the slower PCM2706C outputs, with no R. That is fine.
  - Every segment runs on L1 over solid L2 (h = 0.1 mm), so radiated EMI at 12.288 MHz SCK and 3.072 MHz BCK is minimal.
- **Fix:** amend architecture §3 to "each driven I²S segment ≤ 30 mm, series 22 Ω at the buffer output", which matches the schematic approved at Gate 3.

### G4-09 MINOR: Decoupling placement
- **C104/C204/C304/C404 (1 µF on PCM2706C pin 21 VDD):** 6.86 mm straight-line from pin 21 in all 4 lanes. The copper path is ≈ 7.6 mm of 0.2 mm trace via pin 16 and R104 (`S1_BR_VDD` segments). This cap belongs at the pin.
- **C122** (U103 V− decoupling, lane 1): its GND pad is 4.69 mm from the nearest GND via, because the H1 keep-out blocks the stitching grid. The other lanes' C222/C322/C422 are ≤ 1.5 mm.
- **Fix:**
  - Place C*04 next to pin 21 with a direct trace, and route the TEST/PSEL tie-highs from there.
  - Add a GND via at C122 pad 2, or move C122 to the U103 side away from H1.

### G4-10 MINOR: L1 GND pour fragments anchored at a single point
- 108 L1 GND pieces, of which 55 are anchored by ≤ 1 via or THT pad (`frag.py`).
- The largest single-via pieces are 8–11 mm long:
  - (161.2, 140.6), 10.9 mm;
  - (234.9, 187.5), 9.0 mm;
  - (123.0, 186.7), 8.8 mm;
  - (159.8, 186.9) and (197.3, 186.9), 8.5 mm;
  - (236.2, 157.1), 7.6 mm.
- Four of these lie in the front analog/jack area next to audio traces.
- L4 has 11 pieces; its 6 zero-via pieces are anchored by the pot B1/B2 and J1 shell THT pads.
- These pieces are harmless at audio frequencies. As single-point stubs they add nothing as a shield.
- **Fix:** give every piece longer than 5 mm a second via at its far end, or remove pieces under ~10 mm² (zone min-area setting).

### G4-11 MINOR: L3 slivers and necks
- **V_NEG right-edge strip** (x ≈ 247.5–249, y 138.8–164.5): 1.4 mm wide, necking to **0.30 mm** at every edge-fence via, every 3 mm (8 necks; `strip.py`).
  - My connectivity test (`conn.py`): removing the strip leaves every V_NEG load connected. The main feed is U5 → L3 top area → C36 → 0.5 mm L1/L4 trace to the band.
  - So the strip is a redundant sliver, not the supply path.
- **V_BR band:** neck < 0.5 mm near x ≈ 180 (erosion test). Bridges 3 and 4 are fed through it. At ≈ 100 mA over a sub-mm length, that is mΩ, so it is acceptable.
- The other bands hold ≥ 1.0 mm necks: 3V3_A, 3V3_D and the main V_NEG band ≥ 2 mm.
- **Fix:** drop the edge strip (or keep the fence vias out of it), and widen the V_BR neck if it is easy.

### G4-12 MINOR: Assembly notes for the front panel parts (Phase 5)
- **Pots and jacks:** check_placement PASS. Bottom-side THT pots on a 1.0 mm spacer sit over the jack leads, which are trimmed to 0.5 ± 0.1 mm with a worst-case Z gap of 0.30 mm. Those leads include J*.R, the live OUT*_R. This needs a fixed assembly order:
  1. solder and trim the jacks;
  2. fit the spacer;
  3. fit the pots.

  The order must go in the JLC order and the build notes. It is not a standard JLC THT flow.
- **THT GND pads:** L2/L3 use a FULL pad connection (`padconn 2`). Jack sleeves, pot B pins and toggle tabs therefore have solid connections to two inner planes, which makes hand-soldering slow.
- **Fix:** add the assembly-order note. Consider thermal reliefs on the inner layers for the THT GND pads; this does not matter for the 0.5 oz inner copper return path.

## NOTEs
- **N1. L2 is solid.**
  - It is one fill polygon. Its voids are the board-edge ring, the 4 mounting holes, and the THT/via antipads. The largest antipad clusters are 9–10 mm² at the jack, pot and toggle pins (e.g. SW601.5/.6 + 3 vias, 5.4 × 2.9 mm).
  - **No L1 track crosses any L2 void** (0.00 mm, `l1void.py`, own vias/pads excluded).
  - Under each USB pair, within ±0.3 mm of the centreline, ≤ 0.11 mm² of plane is missing: antipad bites from the stitching vias.
  - L2 is solid under the 83 mm via-less S1 pair (skew 0.001 mm; FS 12 Mbit/s is insensitive), so the L3 splits under it do not matter.
- **N2. Jack sleeve returns (§4):** the S pads are THT, fully connected into L2 and L3-GND, ~17 mm from their own driver. Return paths do not share traces. The V_POS band on L3 runs under the jack T/R pins; this is harmless for low-impedance outputs.
- **N3. Thermal:**
  - OPA1622 EP: 4 vias each to the V_NEG band (EP = V−, ADR-003), at 0.22 W, Tj ≈ 55 °C (power_budget).
  - U16 EP: 5 vias. U5, U15, U20: 2 each.
  - The LDOs are SOT-23-5 on their pours; worst Tj is 78 °C.
  - No thermal concern. The paste-wicking risk is under G4-01.
- **N4. Charge pump U5 loop is compact:**
  - C38 (CP_OUT, 10 µF): 1.6 mm, direct L1.
  - C24 (flying cap): ~1.8 mm.
  - C37 (V_SYS in): 2.1 mm.
  - C36 (V_NEG out): 2.4 mm, via L3.
  - The CP_OUT L4 hop is only the TP12 branch.
  - U5 is ≥ 40 mm from the OPA1622s.
- **N5. Power widths:**
  - PWR_IN trunks are 1.0 mm. The narrow branches (VBUS cross-links at 0.3 mm, V_SYS single-load feeds at 0.25 mm) are as stated in the notes and adequate.
  - AUDIO_OUT is 0.5 mm, with a 3.4 mm neck of 0.25 mm at the OPA1622 (≈ 6.6 mΩ, not shared).
  - V_POS has 3.8 mm at 0.2 mm on L4 (see G4-03).
- **N6. DFM against JLC 4-layer** (capabilities page, read 2026-12-14):

  | Item | Board | JLC |
  |---|---|---|
  | Min track | 0.145 mm | 0.09 |
  | Vias | all 0.3/0.6 | min 0.15/0.25 |
  | Annular ring | 0.15 mm | absolute minimum; 0.2 recommended. Consider 0.3/0.7 for margin if space allows |
  | Inner-layer hole-to-foreign-copper | ≥ 0.20 mm (vias); J1/J2 NPTH pegs 0.20 | via 0.2 / PTH 0.3. The NPTH case is fine |
  | Via to PTH | 0.32 mm at SW601.7 and SW801.8 (same net GND); 0.39 mm at the J1 NPTH | — |
  | PTH min drill | 0.6 mm | — |
  | Copper to edge | 0.3 mm | 0.2 |

  The 0.2 mm pad-escape rules apply only inside the courtyards of the listed fine-pitch parts. I found no USB track < 0.45 mm from foreign non-zone copper outside them.
- **N7. Fields:** all consistent (check 7). The 18 lib mismatches are justified (check 8).
- **N8. Impedance cross-check (`zsolve.py`):**

  | Line | Result |
  |---|---|
  | 0.145/0.15 diff pair | 89.0 Ω |
  | + pour at 0.30 mm | 87.0 Ω |
  | 0.145 single | 50.8 Ω |
  | 0.2 single | 43.4 Ω, εeff 3.40 |

  My model has a uniform mask and no etch trapezoid. It agrees with ADR-009 within ~2 %.
- **N9. Crystals:** Y101 is 3.0 / 4.5 mm from the bridge XTI/XTO pins, and the load caps are 2.7–2.9 mm from the crystal. Meets "within 5 mm".
- **N10. LRCK hop vias:** nearest GND vias are 0.95 and 1.53 mm away. The second exceeds the "next to each signal via" claim.

## Required before Phase 5
1. G4-01 must be fixed. For G4-02 and G4-03, either fix them or get a user-accepted deviation or ADR-009 amendment, and correct `routing_notes.md`.
2. Fix G4-04, G4-06, G4-07 and G4-09 in the same regeneration; they are cheap.
3. Re-run `build_pcb.sh`, then the brief's literal gate command (it must exit 0), then this review's scripts.

---

# Round 2 (board at commit d3f2767), 2026-12-15

_I re-dumped the new board with pcbnew and re-ran every round-1 script on it. I added these scripts:_
- _`fpall.py`: pad-by-pad compare of all 350 footprints against the library._
- _`mut/`: DRU mutation tests._
- _`upprof.py`: impedance profile of the upstream USB pair._
- _`conn2.py`: connectivity with L4 removed._
- _`silk2.py`._

_The round-1 dump is kept in `r1/` for regression comparison. I did not use `check_routing.py` or its output as evidence._

## Verdict: **PASS, conditional on two user decisions. 0 BLOCKER, 0 open technical MAJOR, 2 MINOR open, 11 NOTE.**
- **Every round-1 fix checks out on the board** except G4-11's V_BR neck, which is electrically negligible.
- The literal gate command exits 0, and the custom DRC rules are now really in force (mutation test below).
- **The user must decide:**
  - **G4-02**: an R8.3 deviation for the upstream USB breakout. I recommend accepting it.
  - **G4-03 residual**: an ADR-009 text amendment for what L4 now carries.
- **Fix before Phase 5 (cheap):** G4-13, add vias to the V_SYS hop and the V_AUX band.

## Checks re-run (round 2)

| Check | Result |
|---|---|
| Literal gate command `kicad-cli pcb drc --exit-code-violations --schematic-parity` | **exit 0**: 0 violations, 0 unconnected, 0 parity |
| `--severity-all` JSON | 0 violations |
| `check_bom` / `compare_netlist` / `impedance` / `check_placement` | all PASS |
| Own field check | 305 parts: Value, Footprint, LCSC, MPN 0 mismatches; 350 footprints on the board |
| DRU mutation test (scratch copy of `hw/`, kicad-cli DRC) | <ul><li>baseline: 0;</li><li>AUDIO rule 0.3 → 1.5 mm: **499** clearance;</li><li>USB-zone rule 0.45 → 0.8 mm: **283** clearance;</li><li>USB `track_width` max 0.155 → 0.14 mm: **199** track_width;</li><li>a single value made unit-less again (the old bug): **191** clearance errors.</li></ul> In that last case the PWR_IN 0.25 rule disappears and the default 0.3 zone clearance is enforced: the whole file is dropped. **The custom rules are active now, and the author's claim that the old file was silently ignored is confirmed.** Round 1's "DRC 0 errors" was therefore obtained with no custom rules at all |

## Disposition of the round-1 findings

| # | Round 1 | Round 2 evidence (own scripts) | Status |
|---|---|---|---|
| **G4-01** via-in-pad | MAJOR | **0** vias in any non-EP SMD pad (`vip2.py`). The 27 EP vias are front-open / back-tented (tenting modes 2/1). EP paste windows: U16 53 %, OPA1622 47 %, U15/U20 42 %, U5 36 %. Every window is ≥ 0.075 mm from the drill edge | **Closed.** NOTE: at Phase 5, check in the Gerbers that B.Mask covers these 27 vias. 36 % paste on U5 is low but acceptable (≈ 0.1 W part) |
| **G4-02** upstream pair | MAJOR | See (1) below | **Open: user decision** (recommend accept) |
| **G4-03** L4 vs ADR-009 | MAJOR | See (3) below. VOL*_R **0 mm on L4** (now L1, 27.1 mm). USB_90 **0 mm** on L4, 0 USB vias. LRCK_SRC 4.17–4.19 mm over **L3 GND 3.0 mm** (the rest is its own antipads; 0 mm over band gaps). GND via 0.90–1.0 mm from each LRCK via | **Technically closed.** Residual → **MINOR G4-03R** (ADR text) |
| **G4-04** pour 0.30 to USB | MINOR | All 10 USB nets: L1 pour ≥ **0.450 mm** over the full length (`usbpour.py`). No foreign non-zone copper < 0.45 outside the escape courtyards | **Closed** |
| **G4-05** GND via at USB vias | MINOR | No USB vias left. Every CC1/CC2/LRCK_SRC via has a GND via ≤ 1.0 mm. Audio vias: (3) below | **Closed** |
| **G4-06** literal gate exit 5 | MINOR | Exit 0. Mechanism judged in (2) below | **Closed** |
| **G4-07** silk | MINOR | 0 texts below 1.0 / 0.15. The 34 remaining 0.12 mm silk items are filled pin-1 polygons, where stroke width does not matter. 118 refdes are hidden; they stay on F.Fab and in the CPL | **Closed** |
| **G4-08** I²S | MINOR | Lengths unchanged (lane 1: BCK 15.4 + 6.6 + 18.0; SCK 10.1 + 6.7 + 21.6 = **28.3 mm** driven segment). Architecture §3 now says "each driven segment ≤ 30 mm, 22 Ω at the buffer" | **Closed** |
| **G4-09** decoupling | MINOR | C104/C204/C304/C404 → pin 21: **2.04 mm** (was 6.86). Worst capacitor GND pad → GND via: 1.43 mm (C122 no longer an outlier) | **Closed** |
| **G4-10** pour fragments | MINOR | L1: 75 pieces, **1** with a single anchor (5.9 mm², 3.6 mm). L4: 3 pieces, 0 with a single anchor | **Closed** |
| **G4-11** L3 slivers | MINOR | V_NEG edge strip gone (V_NEG is 1 polygon, no neck under 1 mm). **V_BR still necks at x ≈ 179.5–180.5:** total copper section 1.10–1.34 mm with sub-0.5 mm necks between 3 GND via antipads (`neck2.py`, plot `vbr.png`). It still feeds bridges 3 and 4 (≈ 100 mA, ≈ 1–2 mΩ → < 0.2 mV). `routing_notes.md` §1 says "≥ 2 mm along x 55–100", which is **not true at X ≈ 80** | **Downgraded to NOTE**. Correct the notes, or move the 3 GND vias out of the band |
| **G4-12** thermals / assembly order | MINOR | All four GND zones `padconn` = THT-thermal (gap 0.3, spoke 0.4). Assembly order is in routing_notes §7. Sleeve return through the 4-layer spokes: ≈ 0.03 mΩ, far below the 10 mΩ budget | **Closed** |

## The coordinator's 5 points

### (1) Upstream pair: profile and decision on G4-02
Own measurement along the D+ main path (J1.B6 → U1.6/1 → U16.15, `upprof.py`). D+ = D− = 9.532 mm, skew 0. Gap and Zdiff from my solver:

| Gap (edge to edge) | Length | Zdiff |
|---|---|---|
| ≥ 1.0 mm (1.36–1.76) | **7.72 mm** | 101.5–101.6 Ω (+13 %) |
| 0.4–1.0 mm | 0.62 mm | ≈ 100 Ω |
| 0.16–0.4 mm | 1.03 mm | 94.6–97.9 Ω |
| ≤ 0.16 mm (coupled) | 0.17 mm | 89 Ω |

- **About 8.3 mm, ≈ 51 ps one-way, sits outside ±10 %.** The author's "1 % coupled" is confirmed.
- **Is it unavoidable?** Mostly, yes. The USBLC6-2SC6 has I/O1 and I/O2 on pins 1/6 and 3/4, 1.9 mm apart. Its flow-through forces ≥ 1.9 mm spacing from the J1 breakout through the package (y 114.3–118.5, ≈ 4.2 mm), plus the fan-in and fan-out.
- **It can still be improved.** Between U1 (y 118.54) and U16 (y 122.06) there is room to converge within ≈ 0.8 mm and run ≈ 2.3 mm coupled. The current route keeps 1.9 mm spacing to y ≈ 120 and couples only the last 0.17 mm. Doing this would cut the out-of-tolerance length to ≈ 5.5 mm, but it can never reach zero with this ESD part.
- **Electrical judgement:** a 51 ps section at +13 % gives a reflection of ≤ 6 %, smeared by HS edges of ≥ 100 ps (typ. ≈ 500 ps). That is on the order of the USB-C receptacle and ESD package discontinuities themselves. Enumeration and the HS eye are not at risk.
- **Decision:** this cannot be closed as compliant. R8.3 is a user requirement ("90 Ω ±10 %"), and ~8 mm of the only HS pair is +13 %. **It needs a user-accepted R8.3 deviation.** Suggested wording: "connector/ESD/hub pin breakouts on the upstream pair, ≤ 10 mm total, ≤ 102 Ω (field solver), are exempt."
- **I recommend acceptance.** The optional U1→U16 convergence is a nice-to-have, not a condition.

### (2) `lib_footprint_mismatch` set to `ignore`: acceptable
- I did not re-test the author's statement that kicad-cli 10.0.9 ignores exclusions.
- **Independent pad-by-pad compare of all 350 footprints** against their library (`fpall.py`): position in the footprint frame with the bottom-side flip, size, drill, shape, attribute, pad angle.
  - All **numbered** (copper) pads are identical on all 350.
  - The only differences are the **unnumbered paste-aperture pads** on the 8 EP parts (U16, U501–U801, U5, U15, U20). These are the intended G4-01 windowpane edits.
- So ignoring the check hides nothing today. **Acceptable**, with one condition: the pad compare in `check_routing.py` must stay in `build_pcb.sh` as a failing step, since it is now the only guard.
- NOTE: since the paste windows are board-level edits, a footprint refresh from the library would silently undo G4-01's paste windows. Do not run "update footprints from library" on this board.

### (3) 19 audio jump vias without a GND via ≤ 1 mm: acceptable (NOTE)
- **Own count:** 52 AUDIO/AUDIO_OUT vias, 19 of them > 1.0 mm from a GND via. Worst: POT3_R 4.22 / 4.12 mm; then SRC2/3/4_R 2.73 mm, POT2_R 2.67 mm, SRC1_L 2.60 mm.
- **Judgement:**
  - These are line-level audio nets: the toggle/pot/source wiring and the 22 Ω source outputs.
  - Below ~100 kHz, return current spreads by resistance, not inductance. L2 and L3-GND are tied by the 5 mm stitching grid. The via-adjacent GND rule only matters at RF, for edges.
  - The ADR-009 "GND via within 1 mm" rule was written for the USB pair vias, and those now meet it (0 USB vias). **No action.**
- **Correct the reasoning in `routing_notes.md`:** "their return is L2 GND, 0.1 mm below" is wrong.
  - L4's adjacent plane is **L3**, 0.0994 mm away. L2 is ≈ 1.38 mm away.
  - Under these jumps L3 is mostly GND fill. But SRC2/3/4_R each run **3.35 mm over an L3 copper void**: the merged antipads around toggle SW*01 pins 5/6 (`l4gap.py`, plot `lane2r2.png`).
  - The author's `l4_reference` check does not see this.
  - Harmless for a 22 Ω-driven line signal, but it goes into the ADR amendment (G4-03R).

### (4) New L3 V_AUX band and the 2 A fault current
- **Geometry:** band 10.4 × 15.4 mm (92.8 mm²), 0.5 oz.
  - FB2.2 → 2 vias (239.2/117.2 and 240.15/116.85) → band → 2 vias (247.9/122.05 and 247.05/123.4) → U3.7.
  - The last leg into U3.7 is a 0.4 mm × 0.97 mm trace.
- **Via capacity.** 0.3 mm finished drill, assumed **18 µm** wall copper (my assumption; JLC's plated-hole wall thickness was not re-read this round):
  - Barrel cross-section π·0.3·0.018 = 0.0170 mm² (26.3 mil²). IPC-2221 with k = 0.048 (external) and k = 0.024 (internal, pessimistic):
    - **at 10 °C rise:** 1.41 A per via external, 0.71 A per via internal.
    - **at 1 A per via** (2 A fault split over 2 vias): ΔT ≈ **4.6 °C** external / **22 °C** internal.
  - Resistance 1.62 mΩ per via → 0.81 mΩ per pair → 1.6 mV and 3.2 mW at 2 A.
  - Normal current: 0.44 A (32 Ω case), 0.67 A (16 Ω) → ≤ 0.34 A per via, negligible.
  - The 0.4 mm × 0.97 mm leg at 2 A is a short, pad-heat-sunk neck: acceptable for a fault.
- **The band itself:** ≈ 1.1 mΩ/sq at 0.5 oz × ≈ 1.2 sq ≈ 1.4 mΩ.
- **Conclusion:** the V_AUX band survives the 2 A current-limit case. But **ADR-009 says "2 × 0.3 mm vias per amp of PWR_IN"**, with a 2.0 A design current. That means 4 per transition, and there are 2. See **G4-13**.

### (5) The `.kicad_dru` rules are active
Confirmed by the mutation test in the table above. The DRC engine now reports violations of every rule I mutated: AUDIO clearance, the USB-to-zone rule and the USB track width. A single unit-less value makes the whole file drop out again.

## New findings (round 2)

### G4-13 MINOR: Too few vias on PWR_IN layer changes. V_SYS has one via at each end.
- **Connectivity test with L4 removed (`conn2.py V_SYS B.Cu`):** V_SYS splits into {U3.1/U3.8, C47, C54, TP9} and {U4, U5, U6, U7, C21, C22, C23, C37, R29}.
- So **every aux load passes through one 1.0 mm L4 hop with a single via at each end**: (240.05, 131.45) and (241.85, 133.25). That is all four regulators and the charge pump.
- **Currents:** 0.44 A nominal, 0.67 A at 16 Ω, 2 A at TPS2121 current limit.
  - Per via, normal: ΔT ≈ 1.8–8.8 °C (ext/int k), which is acceptable.
  - Per via, 2 A fault: ΔT ≈ 22 °C (external) to ~100 °C (internal-k, pessimistic), and it is a single point of failure.
- **This was already the case in round 1** (I missed it then): V_SYS crossed by single vias at (241.65, 136.85)/(241.9, 134.7).
- The V_AUX band (point 4) has 2 + 2 vias against the ADR's 4 + 4.
- **Fix:**
  - Put 4 vias at each end of the V_SYS hop (there is room around C37/C54), or route V_SYS on L1 at 1.0 mm.
  - Add 2 more vias at each end of the V_AUX band.
  - Alternatively, amend the ADR-009 rule to "2 vias per amp of *continuous* current, fault current checked for ΔT". Then 2 vias are enough for V_AUX, but V_SYS still needs ≥ 2.

### G4-03R MINOR: ADR-009 text still does not match what L4 carries
The technical L4 problems are fixed. ADR-009 (unchanged in d3f2767) still says the following, and the board departs from each:

| ADR-009 says | The board has |
|---|---|
| L4 = slow control + short audio jumps | **power on L4** at class width: V_USB 36.8 mm, V_POS 14.9, 3V3_D 6.9, VBUS_J1 5.3, V_NEG 5.0, V_SYS 2.6 |
| "I²S must never be routed on L4" | LRCK_SRC hops 4.2 mm on L4 (now over L3 GND with a GND via ≤ 1 mm, electrically fine) |
| Audio jumps "only where L3 underneath is GND fill or a quiet analog rail" | SRC2/3/4_R run 3.35 mm over an L3 void at the toggles |

**Fix:** a short ADR-009 amendment listing these three items, accepted by the user. No layout change is needed.

## NOTEs (round 2)
- **N11. VOL_R is now 27.1 mm on L1; VOL_L is 16.2 mm.**
  - L/R asymmetric, but both run over solid L2.
  - VOL1_R runs 6.2 mm beside POT2_L at 0.46 mm, and 7.6 mm beside SRC2_L at 0.95 mm.
  - My solver gives a mutual capacitance of ≈ 0.0008 pF/mm at 0.46 mm with h = 0.1 mm. That is ≈ 0.005 pF total, so crosstalk into a 2.5 kΩ wiper at 20 kHz is ≈ −114 dB. Negligible.
- **N12. The whole OPA1622 V+ supply** (front V_POS band E, all 4 drivers) hangs on **one 0.5 mm × 10.4 mm L4 link** (234.3, 172.0 → 182.45) with 1 via at each end (`conn` test without that link: 2 groups).
  - About 12 mΩ shared → 2 mV DC at 168 mA. Signal-correlated ripple ≈ 0.5 mV, suppressed by OPA1622 PSRR and local C501/C502.
  - Acceptable. A second via at each end would remove the single point of failure.
- **N13. Via-to-PTH spacing:** RV501.B2/RV701.B2 0.326 mm, SW601/SW801 tabs 0.321 mm. All same-net GND; JLC's 0.45 mm hole-to-hole figure is for pads of different nets. No issue.
- **N14. No regressions:**
  - L2 is still one polygon. **No L1 track crosses any L2 void.**
  - USB pairs: L2 coverage within ±0.3 mm of centre is 0.000 mm² missing on every pair. Hub-side pairs are coupled 81–92 % of their length.
  - No via in any SMD pad.
  - Min track 0.145, vias 0.3/0.6, inner hole-to-copper ≥ 0.20, edge 0.3.
- **N15. `routing_notes.md` corrections still needed:**
  - the V_BR "≥ 2 mm" statement (G4-11);
  - "L2 GND 0.1 mm below L4" (point 3).

## Required before Phase 5
1. **User:** accept or reject the R8.3 deviation for the upstream breakout (G4-02; recommendation: accept, with the optional U1→U16 convergence), and the ADR-009 amendment (G4-03R).
2. **pcb-layout:** G4-13 (V_SYS hop ≥ 4 vias per end, V_AUX band ≥ 4 per end, or the ADR rule amended). Correct `routing_notes.md` (N15). Then re-run the literal gate command.
3. **Phase 5:** verify via tenting on the EP arrays in the Gerbers (G4-01 NOTE). Keep the `check_routing` pad compare as a hard build step (point 2).

---

# Round 3 / final (board at commit c5f85de), 2026-12-15

_I re-dumped the board and re-ran my own scripts (round-2 dump kept in `r2/`). New for this round: `sect.py`/`sect2.py`, the minimum vertical copper section of each L3 band, overall and between the band's outermost feed/load vias; and via-cluster counts per power net. `check_routing.py` was not used as evidence._

## Final verdict: **PASS**
- **0 BLOCKER, 0 MAJOR, 0 open MINOR.**
- **4 NOTEs** carried to Phase 5 (below).
- Both user decisions are recorded:
  - R8.3 deviation (G4-02), in `requirements.md` R8.3 and the change log;
  - ADR-009 Amendment 1 (G4-03R).
- G4-13 is fixed, and the round-2 NOTEs N12 and N15 are fixed.

## Regression checks

| Check | Result |
|---|---|
| Literal gate `kicad-cli pcb drc --exit-code-violations --schematic-parity` | **exit 0**: 0 violations, 0 unconnected, 0 parity |
| `check_bom` / `compare_netlist` / `impedance` / `check_placement` | all PASS |
| Fields vs BOM (own) | 305 parts, 0 mismatches |
| Pad compare vs library (own, `fpall.py`) | all numbered pads identical on 350 footprints; only the 8 EP paste windows differ (intended) |
| Via in SMD pads (own) | 0 outside the EP arrays |
| USB | Hub-side pairs coupled 82–92 % of their length; L1 pour ≥ 0.450 mm from all 10 USB nets; 0 USB vias; L2 under every pair complete (±0.3 mm). Upstream unchanged: 9.532/9.532 mm, the profile that R8.3 now accepts |
| L2 / pours | L2 is 1 polygon; no L1 track crosses an L2 void; L1 has 79 pieces, 1 single-anchor (5.9 mm²); L4 has 3 pieces, 0 single-anchor |
| Silk | 0 text below 1.0 / 0.15 |
| C104 → pin 21 | 2.04 mm |
| DFM | min track 0.145, vias 0.3/0.6, inner hole-to-copper ≥ 0.20; same-net via-PTH spacings as before (N13) |

## Round-2 items

| Item | Own measurement | Status |
|---|---|---|
| **G4-13** V_SYS hop | Via clusters: **4 at (239.9, 131.1) and 4 at (242.5, 133.5)**. Removing L4 still splits V_SYS, so the hop is the path. At the 2 A limit that is 0.5 A per via → ΔT ≈ 4.6 °C even with the pessimistic internal IPC-2221 k (18 µm barrel assumed) | **Closed** |
| **G4-13** V_AUX band | **4 vias at FB2.2 (239.9, 116.9), 4 at the C3/U3.7 end (247.2, 122.8)** | **Closed** |
| **N12** V_POS link | **2 + 2** at (234.7, 171.8)/(234.7, 182.2); the U4 feed is also 2 + 2 | **Closed** |
| **G4-11 / N15** V_BR | Min vertical copper section **2.75 mm at x = 180.3**, matching the author's 2.75 (was 1.03–1.10). Notes corrected; L4's reference is L3 at 0.099 mm | **Closed** |
| SRC2/3/4_R over the L3 gap | Own 3.35 mm each (author 3.51 mm with a different own-via exclusion radius). Accepted in Amendment 1 | **Closed** (accepted) |

## Author's open notes, judged

**VBUS_J1 / V_USB ends with 1 via: acceptable.**
- Removing L4 leaves the main V_USB tree intact (eFuse U2.6 → U17/U18/caps/L3 band). Only R54 and D3 (LED branch, mA) hang on single-via L4 runs.
- For VBUS_J1, removing L4 isolates J1.A4/B9 (the second VBUS contact pair, already tied inside the plug) and U1.5 (the ESD VBUS reference, no current).
- The heaviest single via therefore carries ≤ 0.5 A (eFuse limit; normally only the contact-pair imbalance): ΔT ≤ ≈ 1.5–5 °C. This is consistent with ADR-009's 2 vias per amp.

**Thin L3 band sections: acceptable.** My sections match the author's overall minima: V_POS_E 0.86, V_POS_C 0.70, 3V3_A 1.80 mm. What matters is the section on the current path, between the band's outermost feed and load vias:

| Band | Section on the current path | Judgement |
|---|---|---|
| V_POS_C | **2.00 mm** (the 0.70 mm is at x 104.5 by the H1 keep-out, beyond the last load, so it carries no current) | Fine |
| V_POS_E (all 4 OPA1622 V+) | **0.97 mm** at x 142.2 and 217.2 (jack-pin and EP via antipad rows) | See below |
| 3V3_A | **1.80 mm** at x 241.1, next to the U7 feed, 44 mA | Negligible |

V_POS_E at x 217.2 carries lanes 1–3: ≈ 126 mA at the 32 Ω requirement case, ≈ 210 mA at 16 Ω.
- That is ≈ 8.5–14 A/mm² in 0.5 oz over a pinch about 3 mm long.
- ≈ 3–4 mΩ per pinch, shared by the lanes upstream of it: ≤ 1 mV DC, and signal-correlated ripple in the µV range, suppressed by OPA1622 PSRR and the local C501/C502.
- Thermally trivial; no audible crosstalk mechanism. **NOTE only.** Widening is optional.

## ADR-009 Amendment 1 against my measurements

| Amendment text | Measured | Match |
|---|---|---|
| Power on L4 at class width, via counts V_SYS 4 + 4, V_AUX 4 + 4, V_POS 2 + 2, USB side 1 via | V_USB 37.7, V_POS 18.5, V_SYS 8.9, 3V3_D 6.9, VBUS_J1 6.3, V_NEG 5.0 mm, all at class width; via counts as stated | Yes |
| One LRCK_SRC hop per lane "≈ 5.8 mm", over L3 GND, GND via ≤ 1 mm | **4.17–4.19 mm** (5.84 was round 1); over L3 GND; GND via ≤ 1.00 mm | Within the stated bound; "≈ 5.8" is stale. Text fix (NOTE) |
| Audio jumps POT/SRC/VOL ≤ 7.2 mm | Longest single L4 audio run **5.71 mm** (SRC2/3/4_R). SRC1_R's 11.3 mm is 7 separate jumps ≤ 2.44 mm. VOL 0 mm | Yes |
| SRC2/3/4_R ≈ 3.5 mm over the L3 gap | 3.35 mm (own) | Yes |
| "Estimated coupling ≈ −114 dB" | My −114 dB figure (round-2 N11) is for VOL_R's **L1 parallel run** beside POT2_L/SRC2_L, not for the L4 gap crossing. Over the gap, the trace's reference falls back to L2 (≈ 1.38 mm) for 3.35 mm of a 22 Ω-driven line signal. That is also negligible, but it is a different mechanism | Misattributed. Text fix (NOTE) |
| 19 jump vias without a GND via ≤ 1 mm, worst 4.2 mm | 52 audio vias, **19 > 1 mm, worst 4.22 mm** (POT3_R) | Yes |
| Never on L4: USB D+/D−, crystals, I²S except LRCK | L4 carries 0 USB_D, 0 crystal and 0 other I²S copper; only S1–S4_I2S_LRCK_SRC | Yes |
| R8.3 deviation: ≈ 8.3 mm at 100–101.5 Ω (+13 %), ≈ 51 ps, ≤ 6 % | 7.72 mm ≥ 1.0 mm gap (101.5 Ω) + 0.62 mm (≈ 100 Ω); 9.532 mm each, skew 0 | Yes |

## NOTEs carried forward (no gate impact)
- **N16.** ADR-009 Amendment 1 text: change "≈ 5.8 mm" to "≈ 4.2 mm" for the LRCK hop. Re-attribute "−114 dB" to the VOL_R L1 parallel run, and note that the L4 gap crossing references L2 for 3.35 mm.
- **N17.** V_POS_E has a 0.97 mm section on the current path; widening is optional.
- **N18 (Phase 5, from G4-01):** check in the Gerbers that B.Mask tents the 27 EP vias. Never refresh footprints from the library: it would undo the EP paste windows. Keep the `check_routing.py` pad compare as a hard build step, because `lib_footprint_mismatch` is set to `ignore`.
- **N19 (Phase 5):** state in the JLC order: stackup JLC04161H-3313, impedance control (ADR-009), and the front-row assembly order (routing_notes §7).

**Gate 4: PASS.**

---

# Delta check: passive thermal reliefs (commit 941fac6 vs b0d70b6), 2026-12-15

_Change under review: all SMD R*/C* GND pads get thermal-relief connections (spokes 0.4 mm, gap 0.3 mm); IC GND pins and EPs stay solid. This was a user decision to reduce tombstoning. I re-dumped the board and compared it with my round-3 dump (b0d70b6 has the same `hw/` as c5f85de). Scripts: `spokes.py`, `spokes2.py`, `zc.py`, plus the existing Gate 4 set._

## Verdict: **PASS. No new findings, no regressions.**

| Check | Result |
|---|---|
| Literal gate `kicad-cli pcb drc --exit-code-violations --schematic-parity` | **exit 0** (0 / 0 / 0). `--severity-all`: 0 violations, so no `starved_thermal` |
| `check_bom` / `compare_netlist` / `impedance` / `check_placement` | all PASS |
| `hpa4.kicad_pro` | Only new top-level sections added by KiCad (`schematic`, `component_class_settings`, `tuning_profiles`, `cvpcb`). No change to net classes, rules or severities (`lib_footprint_mismatch` still `ignore`) |
| Pad zone-connection settings (`zc.py`) | **156 pads set to THERMAL: 128 C + 28 R**, exactly the R*/C* SMD GND pads. IC GND pads: 109 inherit, 4 forced FULL. Diodes, crystals, transistors and THT unchanged. The zones are still "thermal on THT only", so IC pins and EPs are solid |
| Footprints | 0 moved. Pad compare: still only the 8 intended EP paste windows differ |

## Copper diff (own, every track and via by net and coordinates)
Tracks go from 2839 to 2835. Vias stay at 1331 (15 replaced). After removing segments that only changed direction, the real changes are:
- **Leftover-stage slow control:**
  - SSPND_ANY rerouted (3 vias → 1);
  - RAIL_EN L4 detour reshaped.
- **3V3_HUB** pull-up feed near U16:
  - the via at (172.45, 122.25) is replaced by 2 vias at (171.55, 121.5)/(172.95, 122.2);
  - widths unchanged (0.5, with the same 0.25 pin necks).
- **GND fan-out tracks and vias** of the DAC-area caps at y ≈ 148 (lanes 1–3) and near (184–186, 125.5): shifted 0.4–1.8 mm.
- **GND stitching vias:** 4 moved by ≤ 3 mm.
- **Neck widths at the U5 flying-cap pins swapped by the widening pass:**
  - CP_FLY_N: 0.25 → 0.4 over 0.35 mm;
  - CP_FLY_P: 0.4 → 0.25 over 1.2 mm;
  - this is ≈ 2 mΩ at 2 MHz pump currents, negligible.
- **Unchanged:** USB pairs, crystals, I²S, the audio and AUDIO_OUT nets, the PWR_IN via arrays (V_SYS 4 + 4, V_AUX 4 + 4) and the V_POS links.
- **Nothing critical changed.**

## Thermal-relief quality (own geometry, L1 GND fill vs each of the 156 pads)
- **Spokes reaching fill anchored by a GND via or a > 5 mm² piece:**
  - 4 spokes: 26 pads;
  - 3 spokes: 62 pads;
  - 2 spokes: 57 pads;
  - 1 spoke: 11 pads (C109/209/309/409, C116/216/316/416, C421, C23, C66).
- Spoke width 0.29–0.40 mm. No pad shows a solid flood: at most 46 % of a 0.1 mm ring around the pad is copper.
- **Every one of the 156 pads also has its own 0.3 mm fan-out track to a GND via** (152 pads with 1 track, 4 with 2; length ≤ 1.57 mm). The 11 one-spoke pads therefore have **2 effective connections**, matching KiCad's 0 `starved_thermal` result.
- **No pad has fewer than 2 connections, and none lacks an anchored spoke.**
- The fan-out track sits on the spoke side that the zone would otherwise use. KiCad counts it as a spoke, which is fine for tombstoning: one 0.3 mm track plus 1–3 spokes of 0.4 mm is still far less copper than a flood.

## Decoupling GND path
- Pad → nearest GND via: median **0.90 mm**, 90th percentile 0.97 mm, max **1.43 mm** (C107/207/307/407, C121/221/321, C421).
- Round 3 was 0.90 / 1.00 / 1.43 mm, so unchanged.
- The low-inductance path was always the direct fan-out track to the via, not the pour, so the spokes do not lengthen the decoupling loop.

## Gate 4 measures, no regressions
- **SMD pads:** 0 vias in non-EP SMD pads.
- **USB:**
  - hub-side pairs coupled 81–92 %;
  - pour ≥ 0.450 mm from all USB nets;
  - upstream pair 9.532/9.532 mm, unchanged.
- **Planes and pours:**
  - L2 is 1 polygon, and no L1 track crosses an L2 void;
  - L1 has 82 pour pieces, 1 single-anchor (the same 5.9 mm² piece); L4 has 3 pieces.
- **L3 sections on the current path:** V_BR 2.76 mm (≥ 2.0), V_POS_E 0.97, V_POS_C 2.00, 3V3_A 1.80, 3V3_D 3.80, V_NEG 5.55 mm.
- **L4:** 733 mm on 50 nets, with the same exception classes as ADR-009 Amendment 1. SRC2/3/4_R are still 3.35 mm over the toggle void.

**Gate 4 remains PASS.**
