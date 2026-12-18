# Gate 3 re-review, rev B (Phase 3 v2): schematic

_2026-12-14, design-reviewer. I did not create this design. I checked the rev B schematic against `design/netlist_spec.yaml` (233 nets), `parts/bom_master.csv` (305 parts), the datasheets and the rev A Gate 3 findings. I re-ran every check myself. I used `gate3_designer_notes.md` only to know what was claimed, not as evidence. I also wrote my own netlist checker that shares no code with the project scripts._

## Verdict: **PASS**

- **No BLOCKER and no MAJOR.**
- **The capture is exact.** My independent checker reads a fresh KiCad XML netlist and compares it with the spec by net name and exact pin set. It agrees with `compare_netlist.py`: 233/233 nets, 53 NC pins, 305 BOM parts with matching fields (Manufacturer included), and symbol pins equal to footprint pads for all 350 components.
- **ERC is genuinely clean:** 0 violations at `--severity-all`, with no rule overrides and no exclusions.
- **`compare_netlist.py` is not vacuous.** It caught all 7 mutations I injected into a scratch copy.
- **New parts:** every new part's pinout, footprint and ERC pin type matches its datasheet.
- **Rev A findings:** G3-01, G3-02, G3-03, G3-04, G3-05, G3-07 and G3-09 are closed. G3-08 is mostly closed. G3-10 stays a Gate 5 item.
- **5 MINOR findings** (G3B-01 to G3B-05): misleading or ambiguous sheet notes, stale symbols for rejected parts left in the project library, and leftover rev A text in `architecture.md`. None affects the netlist. Fix them in the next regeneration, before footprints are assigned in Phase 4 (G3B-03 in particular).

## Checks re-run

| # | Check | How | Result |
|---|---|---|---|
| 1 | Full build | `sh scripts/build_schematic.sh` | Exit 0. `lcsc_pin_types`: 0 changes. `gen_schematic`: 12 sheets, 305 BOM parts, 0 problems, 0 overlaps. ERC "Found 0 violations". compare **PASS**. PDF (13 pages) and 13 SVGs exported |
| 2 | Determinism | `shasum hw/*.kicad_sch` before and after the build | Byte-identical |
| 3 | ERC settings | `hw/hpa4.kicad_pro` | No `erc` block at all, so there is no custom `pin_map`, no `rule_severities` and no exclusions. Every component is `on_board yes` and `dnp no`. Only the 41 TPs and 4 holes are `exclude_from_bom` |
| 4 | `check_bom.py` | `.venv/bin/python` | **PASS**: 50 lines, 305 parts, 26 Extended. Same 2 stock warnings: pot 133, PCM2706C 195 |
| 5 | `power_budget.py` | as above | **PASS**:<br>- USB: 272 mA vs 400 mA.<br>- Suspend: 2.74 mA vs 3.0 mA. The G2B-21 term (R53 vs IPDOC, 40 µA) is now included.<br>- USB-loss mute 0.47 ms, aux-loss mute 0.53 ms.<br>- The 4.326 V DEVIATION is still accepted |
| 6 | `dc_offset.py` | as above | **PASS**: 4.71 mV; 4.75 mV with the toggle off. Over temperature: 5.11 / 5.26 mV |
| 7 | Independent netlist check | My own `indep_check.py` (scratchpad, ElementTree on `kicad-cli … --format kicadxml`). Shares no code with `kisexpr.py` or `compare_netlist.py`. Compares by **net name** (not by pin membership), then by exact pin set. Also checks NC pins, BOM fields, symbol pins vs footprint pads (its own regex) and the TP order | **NO ERRORS**:<br>- 350 components, 233 spec nets matched by name with identical pin sets, no anonymous `Net-(` nets.<br>- Every unconnected pin is a spec NC and carries the NC flag. 4 J*.SN are footprint-only.<br>- Value, Footprint, LCSC Part #, MPN, **Manufacturer** and Datasheet equal the BOM for all 305 parts.<br>- TP1–TP41 lie on the spec `test_points` entries in order |
| 8 | Is `compare_netlist.py` vacuous? | 7 mutations on a scratch copy of the repo (same script, copied tree) | **All caught**:<br>(1) LED_O_K/LED_G_K label text swapped → 2 name diffs.<br>(2) one NC flag deleted (U17.4) → "no no-connect flag".<br>(3) U104 LCSC field C6059→C6058 → field diff.<br>(4) pins 1 and 4 swapped in the embedded XL-B1615OGW symbol → nets merged/missing.<br>(5) TP15/TP16 refs swapped → TP-order diffs.<br>(6) spec U20.6↔U20.4 → nets merged.<br>(7) D3 footprint set to the rejected XL-A footprint → footprint diff.<br>Baseline copy: PASS |
| 9 | Symbol pins vs footprint pads | Checks 1 and 7, plus a manual read of the stock footprints | See §"New parts" |
| 10 | Rendered output | Every PDF page rasterised with pymupdf (60/90/200 dpi). Zoomed on CH334F, PCM2706C + 74LVC125A, PCM5102A + filter, D3/Q1–Q3, D4/D5/U19, toggle + pot, OPA1622 + jack. Also an automated text-overlap and out-of-border test on all PDF text spans | No text overlaps and no text outside the border on any of the 13 pages. Legible at zoom. Note issues in G3B-01/02/04 |

## Critical nets checked by hand (netlist pin functions vs datasheets)

| Net | Netlist (REF.pin:function) | Datasheet / intent | OK? |
|---|---|---|---|
| RAIL_EN | U19.4:Y (output), R48.1 (100k to GND), U4.3:EN, U5.6:EN, U7.3:EN, U15.4:MR, TP15 | SN74LVC1G17 DCK: 4 = Y (TI SCES351 p.1, rendered). One push-pull driver, R48 holds it low when U19 is unpowered | ✓ |
| RAIL_BUF_IN | R47.2 (10k from SSPND_ANY), U19.2:A | DCK 2 = A. U19 VCC 5 = 3V3_D, GND 3, pin 1 NC (flagged) | ✓ |
| AMP_EN | U15.6 + U20.6 (#RESET, open_collector), R18.2 (10k to 3V3_A), Q1.1 G, U102–U402.17 XSMT, U501–U801.8 EN, TP17 | Wired-AND of two open-drain TPS3808 outputs. U20: VDD = 3V3_D, SENSE = SUP2_SENSE (R54 330k from V_USB / R55 39k), CT = R56 100k to VDD, **MR = 3V3_D**, GND and PAD to GND | ✓ |
| SSPND_ANY | D4.3, D5.3 (common K), R17.1 (100k to GND), R47.1, R50.1, TP16 | BAT54C JSMSEMI DS p.1: 1 = A, 2 = A, 3 = common K. Stock `Diode:BAT54C`: pin 1 anode left, pin 2 anode right, pin 3 K centre. S1–S4_SSPND (PCM2706C pin 11, "active low suspend flag", output) → D4.1/.2, D5.1/.2 | ✓ |
| LED | D3.2 on V_USB; LED_O_K = D3.1 + R49 (1.0k) → Q2.D; LED_G_K = D3.4 + R13 (4.7k) → Q1.D; D3.3 NC (flagged); LED_O_G = Q2.G + R50.2 + Q3.D; Q3.G = 3V3_D | XL-B1615OGW common anode on pin 2 (Gate 2 rev B §9.2, DS p.9). Render: anode rail at pin 2 at the top, all three triangles pointing to their cathode pins | ✓ |
| I²S, all 4 sources | PCM2706C 5 FUNC0 → 1A(2) → 1Y(3) → 22R → PCM5102A 15 LRCK; 19 FUNC1 → 2A(5) → 2Y(6) → 22R → 13 BCK; 18 FUNC2 → 3A(9) → 3Y(8) → 22R → 12 SCK; 17 DOUT → 4A(12) → 4Y(11) → 22R → 14 DIN. OE# 1/4/10/13 → GND. VCC 14 = 3V3_D. TPs on the DAC side | PCM2706C DS pin table (FSEL = 0): FUNC0 = LRCK, FUNC1 = BCK, FUNC2 = SYSCK out, DOUT = data. Nexperia 74LVC125A Table 2: OE# 1/4/10/13, A 2/5/9/12, Y 3/6/8/11, GND 7, VCC 14. Dumped and checked pin by pin for U104, U204, U304 and U404 | ✓ |
| POT2–4 / toggles | SW*01.2 = POTn_L, .5 = POTn_R; .1/.4 = SRC1_L/R; .3/.6 = SRCn_L/R; .7/.8 = GND; R*03/R*04 2.2k bleeds on POTn_L/R; POTn → RV*01.A1/A2 | Dailywell 2M M6 DPDT (DS p.4): middle pins are the commons. 7/8 are the frame legs (to GND) | ✓ (lever direction → spec `toggle_positions`, Phase 6) |
| HUB_PWREN_N | U16.24 ~PWREN (output), U18.3 EN (input), R52.2 (100k to 3V3_HUB) | CH334 PWREN# active low; TPS2552 EN active low | ✓ |
| HUB_OVCUR_N | U16.1 ~OVCUR (input), U18.4 FAULT (open_collector), R53.2 (10k to 3V3_HUB), TP18 | G2B-07 pull-up present | ✓ |
| 3V3_HUB | U17.5 OUT, **U16.19 V5, U16.20 VDD33**, C61–C64, R52.1, R53.1, TP5 | CH334 external 3.3 V mode (DS 4.2/6.1) | ✓ |
| CH334F other | 14 DMU / 15 DPU = USB_DN_J / USB_DP_J; DP/DMk → Sk_USB_DP/DN_H; XI 4 / XO 3 → Y2.1 / Y2.3; 18 PSELF → GND; 25 EP → GND; 2, 13, 16, 17, 21, 22, 23 NC-flagged | Matches the Gate 2 rev B pin table | ✓ |
| U18 TPS2552 | 1 IN = V_USB, 2 GND, 3 EN, 4 FAULT, 5 ILIM = R51 82k, 6 OUT = V_BR | TPS2552 DBV pinout (same as TPS2553) | ✓ |

## New parts: symbol, footprint and ERC type vs datasheet

| Part | Symbol pins ↔ footprint pads | Footprint vs DS | ERC types (`lcsc_pin_types.py`) |
|---|---|---|---|
| CH334F (U16) | 1–24 + **25 = EP (GND)**; stock QFN-24 has pad "25" (2.6 × 2.6) plus 4 unnamed paste pads | WCH DS §5.5 QFN24_4x4: EP 2.6 ± 0.2, pitch 0.5, lead 0.25 ✓. Pin 1 is drawn at the corner next to #24, numbered counter-clockwise from the top, the same sense as the KiCad footprint (only rotated) ✓ | OVCUR#/RESET#/PSELF/XI input, XO/PWREN# output, USB and LED pins bidirectional, V5/VDD33/EP power_in, NC passive: matches DS Table 1-3 (types 5I/I/O/USB/P) ✓ |
| 74LVC125APW (U104–U404) | 1–14 = TSSOP-14 pads 1–14 | Stock `TSSOP-14_4.4x5mm_P0.65mm` ✓ | OE#/A input, Y tri_state, GND/VCC power_in ✓ (Nexperia Table 2) |
| SN74LVC1G17DCKR (U19) | 1–5 | Stock `SOT-353_SC-70-5`: pads 1–3 on one side, 4–5 on the other, pad 5 opposite pad 1. This matches the DCK top view (1 NC, 2 A, 3 GND / 4 Y, 5 VCC), rendered from the TI DS p.1 ✓ | NC passive, A input, Y output, power_in ✓ |
| TPS2552DBVR (U18) | 1–6 | Stock SOT-23-6 ✓ | IN/GND power_in, EN input, FAULT open_collector, ILIM passive, OUT power_out ✓ |
| XL-B1615OGW (D3) | 1–4 | Hand-drawn: pad 1 (−0.625, −0.475), 2 (−0.625, +0.475), 4 (+0.625, −0.475), 3 (+0.625, +0.475), each 0.45 × 0.65. This is the DS p.9 recommended pattern (verified at G2B-01/G2B-11) ✓ | all passive ✓ |
| 2MD3T2B1M6RES (SW601–801) | 1–8 | lcsc footprint: 3-2-1 row and 6-5-4 row at 2.54 mm pitch and 2.54 mm row spacing; legs 7/8 at ±2.54, 5.08 below the 1–3 row; drill 1.10. Matches DS p.4 M6 DPDT (pitch .100, legs .200 apart and .200 down, Ø1.09) ✓ | all passive ✓ |
| BAT54C (D4/D5) | stock `Diode:BAT54C` 1/2/3 | Stock SOT-23: pads 1/2 on one side, 3 opposite. Matches the JSMSEMI DS p.1 SOT-23 drawing ✓ | stock passive ✓ |

## Findings

| ID | Severity | File / ref | Finding and evidence | Required action |
|---|---|---|---|---|
| G3B-01 | MINOR | `scripts/layout.py:67` → `usb_power` sheet note | **Misleading location.** The note says V_USB goes to the "usb_hub sheet: hub LDO U17, bridge switch U18, USB-loss supervisor U20, LED anode". U20 and D3 are on the **sequencing_ui** sheet (page 5), not usb_hub (page 3). A reader looking for the USB-loss supervisor on page 3 will not find it | Change the note to "(usb_hub sheet: U17, U18; sequencing_ui sheet: U20 sense divider, LED D3 anode)" |
| G3B-02 | MINOR | `gen_schematic.py:488` (decoupling notes); U102–U402, U16 | **The decoupling notes do not say which cap goes at which pin where two supply pins share a net. That is what G3-08(a) asked for.**<br>- U*02: all four caps C*10–C*13 read "-> pin 1 CPVDD / 8 AVDD".<br>- U16: C62/C63/C64 all read "-> pin 19 V5 / 20 VDD33". The spec's own `3V3_HUB` why-text says **"V5 1 uF, VDD33 0.1 + 10 uF"**, so here the note drops information the spec has | Assign per pin: for example C*10 + C*12 → pin 1 CPVDD and C*11 + C*13 → pin 8 AVDD; C62 → pin 19 V5 and C63 + C64 → pin 20 VDD33. Take the U16 assignment from the spec text (or add an explicit per-cap pin field to the spec) |
| G3B-03 | MINOR | `hw/libs/lcsc/lcsc.kicad_sym`, `lcsc.pretty/` | **The project library still holds symbols and footprints of rejected rev A parts:**<br>- `XL-A1615OGW` symbol and `LED-SMD_4P-L1.6-W1.5_XL-A1615OGW` footprint: the **common-cathode** LED rejected at G2B-01.<br>- `KT-0603R`, `2N7002`, `SMAJ5.0A_C2925443` and `SN74LVC1G17DBVR` (wrong package; it has no `TYPES` entry, so its pins are still `unspecified`).<br>- Footprints `QFN-24_…EP2.8` (EP does not match the CH334 DS 2.6), `LED-SMD_L1.6-W0.8…`.<br>None is used today (`lib_id` census: only the intended symbols are placed). But mutation 7 shows how easily the wrong LED footprint can be picked, and the XL-A has the same pad names, so only the BOM field check would catch it | Delete the unused entries from the project library, or move them to an `obsolete` library outside the lib tables, before Phase 4 footprint work. Have `check_bom.py` or `compare_netlist.py` warn on lcsc library entries that are not used |
| G3B-04 | MINOR | `scripts/layout.py` (root sheet text, source sheet note) | **Small inaccuracies in notes:**<br>(a) The root sheet says "TPS2553 eFuse 500 mA" twice. The trip is 400/446/498 mA (the usb_power sheet has it right, G3-07).<br>(b) The source sheets say "4.7k/4.7k = x0.4762". 4.7k/4.7k is ×0.5; ×0.4762 = 4.7k / (470R + 4.7k + 4.7k), i.e. it includes the 470R filter resistor.<br>(c) The root `sequencing_ui` block lists "in: S1..S4_SSPND, V_SYS, V_USB" but omits 3V3_D and 3V3_A, which it also uses | (a) "eFuse 400–498 mA"; (b) "(470R + 4.7k) / 4.7k divider = ×0.4762"; (c) add 3V3_D, 3V3_A |
| G3B-05 | MINOR (carry-over G2B-19) | `docs/architecture.md:86-87` | **Rev A sequencing text still in architecture §6, steps 1–2:**<br>- "the eFuse soft-starts V_SYS".<br>- "SSPND … 10 k pull-down".<br>- "TPS3808 supervisor (MR = SSPND, SENSE = V_USB …)".<br>The rev B schematic implements U19 push-pull RAIL_EN, U15 SENSE = V_SYS with MR = RAIL_EN, and U20 SENSE = V_USB. The schematic is right and the document is wrong. G2B-19 asked for this rewrite before Phase 3 | Rewrite §6 steps 1–3 to match the sequencing_ui sheet text, which I checked against the spec |
| G3B-06 | NOTE | `scripts/compare_netlist.py` | Remaining gaps, none of which hides an error today:<br>(a) The Manufacturer field is not compared with the BOM. My checker did compare it, and all 305 match.<br>(b) G3-04c still applies: the generator and the checker read the same spec, so the PASS proves capture fidelity, not design correctness. The design correctness rests on the datasheet checks above and at Gate 2.<br>(c) Footprint pads are matched by name only, not by geometry | (a) Add Manufacturer to the field check. (b) Keep stating it in the gate summary |
| G3B-07 | NOTE | U18 symbol `TPS2552DBVR` | Pin 3 is named "EN" and pin 4 "FAULT", with no active-low marking (U2's symbol shows "/FAULT"). On the TPS2552, EN is **active low**. The net name `HUB_PWREN_N` and the sheet note say so, but the symbol does not | Optional: rename the pins to `~{EN}` / `~{FAULT}` in the lcsc symbol |
| G3B-08 | NOTE | `docs/reviews/gate3_designer_notes.md` (rev B, "Spec / BOM observations"); `ADR-008:88` | (a) The designer notes say the BOM U15/U20 and R29/R54 descriptions are stale ("V_SYS sense"). The current BOM already reads "U15 senses V_SYS…, U20 senses V_USB" and "R29 on V_SYS, R54 on V_USB", so the observation is itself stale.<br>(b) ADR-008 l.88 plans the sheets `usb_audio_bridge_x4`, `dac_x4` and `source_select`. The build has `usb_hub`, `source_1..4`, `sequencing_ui` and `headphone_out_1..4` | Update both texts. No design impact |
| G3B-09 | NOTE | Embedded `lib_symbols` | The library default field is `LCSC Part` (the easyeda2kicad name). Every placed instance carries `LCSC Part #` with the BOM value, so JLC tooling reads the right field. Two names for one field is a trap for later scripts | Optional: normalise to `LCSC Part #` in the library |

## Disposition of the rev A Gate 3 findings

| ID | Rev A severity | Rev B status | Evidence (reviewer) |
|---|---|---|---|
| G3-01 | MAJOR | **Closed by design** | RAIL_EN is now driven push-pull by U19 (TI, Ioff) on 3V3_D, with R48 100k to GND.<br>- Aux only: SSPND_ANY is held at 0 by R17 → Y low.<br>- USB only: U19 is unpowered → R48 holds RAIL_EN low, and U19 Ioff blocks the SSPND_ANY → R47 path.<br>- No weak pull-up fights a pull-down any more. Netlist verified above |
| G3-02 | MAJOR | **Closed** | 41 TPs come from the spec `test_points` list. CP_OUT (TP12), S1–S4_BR_VDD (TP20–23), VBUS_J2 (TP7), V_BR, 3V3_HUB, SSPND_ANY, HUB_OVCUR_N and SUP2_SENSE are all present, plus all 16 I²S lines. Every rail in the spec `meta.rails` has a TP. `compare_netlist.py` enforces the list and its order (mutation 5) |
| G3-03 | MINOR | **Closed** | TPs and holes carry "n/a (not assembled)" for LCSC/MPN/Manufacturer and an explicit Datasheet text. `compare_netlist.py` rejects empty fields |
| G3-04 | MINOR | **Closed (a, b); c inherent** | NC pins: the flag is required and the pin must be alone. Unflagged unconnected pins and stray flags are rejected (mutation 2). A footprint-only NC requires the pad to exist. Symbol pins ⊆ pads, and every unused pad must be a spec NC, for all 350 components. Residual in G3B-06 |
| G3-05 | MINOR | **Closed** | D1/D2 "R+O (hongjiacheng)" with an LCSC PDF. Every non-resistor line has a PDF datasheet URL. Resistors keep the LCSC product page (accepted) |
| G3-06 | NOTE | Re-checked | The pin types of the new parts match the datasheets (table above). PWR_FLAGs stay on GND, VBUS_F and V_AUX only |
| G3-07 | NOTE | **Closed** on the usb_power sheet (400/446/498 mA). Root-sheet residual in G3B-04a | |
| G3-08 | MINOR | **Mostly closed** | (a) Decoupling notes added; the residual is G3B-02. (b) The title-block comment fits on all 13 pages. (c) Pot-switch note present. (d) Accepted.<br>Left-to-right flow, rails at the top and GND at the bottom are visible in the renders |
| G3-09 | NOTE | **Closed** | GND TP40/TP41 use `TestPoint_Loop_D2.50mm_Drill1.0mm` (THT) |
| G3-10 | NOTE (carry) | **Open → Gate 5** | `pot_pad_map` and the D3 rotation (G2B-18) must be confirmed with the 3D render and the JLC placement preview. Do not order before then |
| G3-11 | NOTE | Unchanged | Supply watch: PCM2706C 195, pot 133 (`check_bom.py` warnings) |

## 🧑 Decisions

None needed for this gate. The open items that need the user later are unchanged: G3-10/G2B-18 at Gate 5 (pot taper direction, LED pin 1), and buying the PCM2706C and the pot early (G3-11).

## Recommendation

Phase 4 may start. Fix G3B-01 to G3B-04 in one regeneration pass (layout/generator text, and deleting the stale library entries before footprints are assigned), then re-run `sh scripts/build_schematic.sh`, which must stay at ERC 0 and compare PASS. Fix G3B-05 in `architecture.md` in the same session. The NOTEs are optional.

_Reviewer artefacts (scratchpad, not part of the repo): independent checker `indep_check.py`, mutation runner and logs, page renders._
