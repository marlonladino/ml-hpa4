# Gate 3 review: Schematic (Phase 3)

_2026-12-14, design-reviewer. I did not create this design. I checked it against `docs/requirements.md`, `design/netlist_spec.yaml` and the TI datasheets, which I downloaded and read again for this review. Every check below was re-run by me. I did not rely on `gate3_designer_notes.md`._

## Verdict: **PASS with conditions**

- **No BLOCKER.**
- The capture matches the spec exactly. ERC is genuinely clean. Fields, footprints and LCSC numbers check out.
- **Two MAJOR findings must be closed before PCB layout starts:**
  - **G3-01:** the rail enable floats into the undefined EN region when the unit runs on aux power with no USB host.
  - **G3-02:** the gate criterion "test points on every rail" is not fully met.
- The MINOR items can be fixed in the same regeneration pass.

## Checks re-run

| # | Check | How | Result |
|---|---|---|---|
| 1 | Full rebuild | `sh scripts/build_schematic.sh` (exit 0) | PASS. 9 sheets, 135 BOM parts, 0 overlaps |
| 2 | Determinism | Re-ran `gen_schematic.py`, then compared `shasum` of all `hw/*.kicad_sch` | Byte-identical |
| 3 | ERC | `kicad-cli sch erc --severity-all --exit-code-violations` into a scratch dir | **0 errors, 0 warnings**, exit 0. `hpa4.kicad_pro` has no custom `pin_map`, no `rule_severities` overrides and no exclusions. Only KiCad's 4 default-ignored checks are ignored |
| 4 | Netlist diff | `scripts/compare_netlist.py` | PASS. 90/90 nets, 34 NC pins, 4 SN footprint-only pads, 18 TPs, 4 holes |
| 5 | Is the diff script vacuous? | Logic read through. Mutation tests on a scratch copy: (a) one `FB1_R` label renamed to `FB1_L` in `headphone_out_1`; (b) `VOL1_L`/`VOL1_R` swapped in the spec | Both caught (3 and 4 unexplained differences). The script is not vacuous. See G3-04 for the gaps |
| 6 | BOM | `.venv/bin/python scripts/check_bom.py` | PASS. One known warning: pot stock |
| 7 | Symbol pin numbers vs footprint pads | My own script: KiCad XML netlist pins compared with the pad names in the footprint files (stock + lcsc) | All 157 parts match, except the 4 jack `SN` pads (spec NC). Not checked by `compare_netlist.py` (G3-04) |
| 8 | Field completeness | My own XML netlist parse | All 135 BOM parts have Value, Footprint, LCSC Part #, MPN and Datasheet filled. TP1–18 and H1–4 have the fields, but they are **empty** (G3-03) |
| 9 | Rendered output | PDF rasterised (pymupdf) to scratch and every page viewed. Zoomed on U3, RV1, J3 | 10 pages, legible at zoom. 10 SVGs present. Cosmetic issues in G3-08 |
| 10 | Pin types vs datasheet | Every `TYPES` entry in `scripts/lcsc_pin_types.py` compared with the pin tables of PCM2706C, PCM5102A, OPA1622, TPS2553, TPS2121, LM27761, TPS7A20 and TPS3808 | Consistent. Choices are acceptable (G3-06) |
| 11 | Critical nets vs datasheets | See the "Spot checks" table | All OK except G3-01 |
| 12 | LCSC numbers (12 sampled) | wmsc.lcsc.com product API + jlcsearch | All MPN/package match. One manufacturer-field error (G3-07) |
| 13 | Footprints (sampled) | Stock footprint pad geometry vs datasheet land pattern | OPA1622 DRC0010J EP 1.65×2.4 ✓. LM27761 DSG EP 0.9×1.6 ✓. TPS2121 RUX 4×0.4×1.05 large pads on pins 1/2/7/8 ✓ |

### Spot checks against the datasheets

| Item | Evidence | OK? |
|---|---|---|
| USB-C CC | `USB_CC1` = J1.A5–R1, `USB_CC2` = J1.B5–R2. 5.1k each, to GND. Same on J2 (R3/R4) | ✓ R1.1/R5.2 |
| USB D+/D− | J1.A6+B6 → `USB_DP_J`, A7+B7 → `USB_DN_J`. USBLC6: I/O1 = pins 1/6, I/O2 = 3/4, VBUS = 5, GND = 2 (ST pinout). 22R series (R5/R6). 1.5k D+ pull-up to the bridge VDD (PCM2706C DS Fig. 35, R2/R9 = 1.5k, R3/R4 = 22R) | ✓ |
| PCM2706C strapping | Checked against the PJT pin table: FSEL(9) = GND → I²S; TEST(10), PSEL(16), HOST(3) → VDD(21); FUNC3(4), HID0–2(6–8) → GND; CK(14) open; VOUTL/R(28/29) open; DT(15) 1.5k pull-up; VCOM(32) 1 µF | ✓ |
| PCM5102A | DEMP(10), FLT(11), FMT(16) → GND. XSMT(17) = AMP_EN. LDOO(18) 0.1 µF. CAPP/CAPM 2.2 µF. VNEG 2.2 µF. DVDD = 3V3_D, AVDD/CPVDD = 3V3_A | ✓ |
| OPA1622 | DS pinout: 1 +INA, 2 V+, 3 GND, 4 V−, 5 +INB, 6 −INB, 7 OUTB, 8 EN, 9 OUTA, 10 −INA, EP → V− (DS "connect thermal die pad to V–"). OUTA → J.T (left), OUTB → J.R. 1.0k OUT → −IN. EN = AMP_EN (VEN ≥ 0.82 V, referred to the GND pin) | ✓ |
| TPS2553 (DBV) | 1 IN, 2 GND, 3 EN (active high on TPS2553) tied to IN, 4 FAULT open drain + 10k, 5 ILIM 59k 0.1 %, 6 OUT | ✓ |
| TPS2121 (RUX) | 1/8 OUT, 2 IN2 = V_USB, 7 IN1 = V_AUX, 4 OV2 → GND and 9 ST → GND (DS: "connect to GND if not required"), 10 ILM 82k, 11 SS 100 nF, 12 GND | ✓ |
| LM27761 (DSG) | 1 VIN = V_SYS, 3 CPOUT 10 µF, 4 VOUT = V_NEG, 5 VFB on 220k (VOUT) / 100k (GND), 6 EN = RAIL_EN, 7/8 flying 1 µF, pad → GND. −1.22 × 3.2 = −3.90 V | ✓ |
| LDO enables | U6 EN = V_SYS (always on). U4, U7 and U5 EN = RAIL_EN | ✓ wiring. **G3-01** for the level |
| Mute path | TPS3808 DRV: 1 VDD = 3V3_D, 2 SENSE (330k/39k on V_USB), 3 CT 100k → VDD (300 ms), 4 MR = RAIL_EN, 6 RESET (open drain, 10k → 3V3_A) = AMP_EN → 4× OPA1622 EN, PCM5102A XSMT, Q1 gate | ✓ |
| Pot → jack | POT_L → RVn.A1, RVn.W1 → OPA1622 +INA, OUTA → Jn.T. B1/B2 → GND. Right channel the same on gang 2 → ring | ✓ (taper orientation: G3-10) |

## Findings

| ID | Severity | File / ref | Finding and evidence | Suggested fix |
|---|---|---|---|---|
| G3-01 | **MAJOR** | `design/netlist_spec.yaml` nets `RAIL_EN`, R17. Sheets `usb_audio_bridge`, `ui_leds`, `power_rails` | **RAIL_EN sits in the undefined enable region when the board runs on aux with no USB host (bring-up case B13, ADR-007).** When V_USB = 0 the PCM2706C is unpowered and SSPND is not driven. U15 (TPS3808) MR has an internal pull-up to its VDD = 3V3_D, which is always on in aux mode: R_MR 70 k min / 90 k typ (TPS3808 DS §6.5). That pull-up against R17 10k ‖ 2 × 500 k TPS7A20 EN pull-downs gives RAIL_EN = 3.3 × 9.6/(9.6 + R_MR) = **0.29 V (typ) to 0.40 V (worst)**. TPS7A20 V_EN(LOW) is **0.3 V max** (DS §5.5) and LM27761 VIL is **0.4 V max**, so U4, U7 and U5 are not guaranteed off. The outputs stay muted, because MR < 0.3·VDD and SENSE is low. But the ± rails and 3V3_A may come up partly or fully with no host. That breaks B13 ("Amp rails off, aux current < 50 mA") and the suspend logic of ADR-007. Gate 2 counted the MR pull-up current (G2-04) but not its effect on the voltage | Lower R17 to **4.7 k**: worst case 3.3 × 4.6/74.6 = **0.20 V** < 0.3 V. With SSPND high this adds only 0.7 mA. In suspend SSPND is driven low, so the suspend current is unchanged. Alternatively, buffer MR from RAIL_EN with a small N-FET (DS Fig. 7-4). Update the spec and the BOM (`R17` moves to a 4.7k line), add the case to `scripts/power_budget.py` (RAIL_EN level, aux-only), and keep B13 in the bring-up plan |
| G3-02 | **MAJOR** | `scripts/compare_netlist.py` `TP_NETS`. Sheets `power_rails`, `usb_audio_bridge`, `usb_power` | **"Test points on every rail" is not met. The designer defined the rail list themselves in `TP_NETS`.** These rails have no TP: **CP_OUT** (LM27761 unregulated negative output; bring-up B2/B9 need it to separate charge-pump and LDO behaviour), **BR_VDD** (PCM2706C 3.3 V regulator, which supplies the D+ pull-up and the HOST/TEST/PSEL straps; first thing to probe when enumeration fails), and **VBUS_J2** (aux connector side of FB2; only V_AUX after the ferrite is covered). Covered today: VBUS_J1, VBUS_F, V_USB, V_AUX, V_SYS, V_POS, V_NEG, 3V3_D, 3V3_A, GND ×2, RAIL_EN, AMP_EN, EFUSE_FAULT, I²S BCK/LRCK/DATA/SCK (all 4 I²S lines ✓) | Add TPs on CP_OUT, BR_VDD and VBUS_J2, and add them to `TP_NETS`. Optional, cheap: BR_VCCP, DAC_LDOO, DAC_VNEG (internal regulator outputs), or note that their decoupling cap pads are the probe points |
| G3-03 | MINOR | TP1–TP18, H1–H4 (all sheets, root) | The gate says every symbol has Value, Footprint, LCSC Part #, MPN and Datasheet. On the TPs and holes the fields exist but are empty strings, so a BOM/CPL tool cannot tell "intentionally none" from "forgotten" | Fill them explicitly. For example LCSC Part # = `n/a (not assembled)`, MPN = `n/a`, Datasheet = `~` or the KiCad footprint doc. Keep `in_bom no` |
| G3-04 | MINOR | `scripts/compare_netlist.py` | (a) The `footprint_only` branch accepts **any** spec no_connect pin missing from the netlist as "footprint-only". It never checks that the pad exists in the footprint and has no symbol pin, so a symbol that lost a pin would pass silently. Today only J3–J6.SN fall there, and that is correct. (b) The script compares symbol pin numbers with the spec but never checks them against the **footprint pad names**. This is what the PCB actually uses. My independent check found them consistent for all parts. (c) The generator and the checker both read the same spec, so the PASS proves capture fidelity, not design correctness. That is fine, but it should be stated in the gate summary | Parse the assigned footprint for each component. Assert symbol pins ⊆ pads, and that every pad without a symbol pin is a spec no_connect. Fail otherwise |
| G3-05 | MINOR | `parts/bom_master.csv` D1/D2 (→ schematic fields) | The manufacturer is recorded as "hongjiacheng". LCSC lists C19077525 (SMAJ6.0A, DO-214AC) under brand **R+O**. The Datasheet field for D1/D2, Q1, D3, Y1 and all passives is the LCSC product page, not a datasheet. For D1/D2 a real PDF exists (`datasheet.lcsc.com/…?productCode=C19077525`) | Correct the manufacturer in `make_bom.py`/BOM. Use the LCSC datasheet PDF URL where one exists (at least for D1/D2, Q1, D3, Y1). Product pages are acceptable for commodity R/C |
| G3-06 | NOTE | `scripts/lcsc_pin_types.py` | Reviewed against the datasheets, and the pin types are correct: PCM2706C VCCP/VCCL/VCCR/VDD as power_out (DS note 5: internal regulators, decoupling only), PCM5102A LDOO/VNEG as power_out, TPS3808/TPS2553 RESET/FAULT as open_collector, OPA1622 EP as passive. **TPS2121 OUT pin 8 = passive** and **ST = passive** only drop ERC coverage of those two pins. A miswire there is still caught by the netlist diff, and ST to GND is the datasheet's own "not required" connection. Nothing real is masked. The 3 PWR_FLAGs (GND, VBUS_F, V_AUX) sit only on nets fed from a connector through passives, so they are legitimate. The hidden pin names (pot, ferrite, USBLC6, crystal) lose no information: in the first three the names equal the numbers, and the crystal GND pins carry GND labels | None. Keep the rationale in the script header |
| G3-07 | NOTE | `docs/reviews/gate3_designer_notes.md` vs the rendered sheets | The `usb_power` sheet text says the eFuse trips at "401/446/497 mA". `docs/power_budget.md` and the spec say **400/446/498 mA** | Use one set of numbers, taken from `power_budget.py` output |
| G3-08 | MINOR | All sheets (PDF) | Readability. (a) Every IC pin goes to a label, and the decoupling caps sit in a row away from their IC with nothing linking them to a pin. Examples: C25–C29/C45 for U8, C15–C18/C51–C53 for U9. A layout engineer cannot see which cap belongs at which pin without the netlist. (b) The title-block comment "…do not edit by hand" runs past the right border on every page. (c) The RV symbol draws a switch (SW1/SW2) that the fitted RK09712200HA does not have. (d) The root sheet has no sheet pins. All connections are global labels, so the block diagram shows no interfaces graphically. The block text partly covers this | (a) Place the caps beside the pins they decouple, or add a one-line note per IC (e.g. "C25 at pin 2 VCCP"). (b) Shorten the comment. (c) Add a note: "switch pads unpopulated (RK09712200HA)". (d) Acceptable as is. Optionally add hierarchical pins for the main signal path |
| G3-09 | NOTE | TP footprints | All TPs are `TestPoint_Pad_D1.5mm` (SMD pad). GND TP7/TP18 are what the scope ground clip attaches to during B7/B9/B18 | Use a THT loop (e.g. Keystone 5000-series, if JLC stocks it) or at least a THT pad for the 2 GND TPs |
| G3-10 | NOTE (carry-over) | `pot_pad_map`, D3 | Still open from Gate 2 (G2-15, G2-16): the pot A/W/B → Alps pin 3/2/1 mapping (taper direction) and the KT-0603R polarity. The footprint data I can see is consistent but not conclusive. Pads A1/A2 are at x = +2.5 and B at −2.5, rows nearest the shaft. The LED silk chamfer sits at pad 2, which is K in the symbol | Close both at Gate 5 with the 3D render and the JLC placement preview. Do not order before then |
| G3-11 | NOTE | Sourcing (spot check 2026-12-14) | LCSC live: C2651268 PCM2706CPJTR TQFP-32, stock **195**. C485916 TPS2121RUXR VQFN-HR-12, 39 514. C107671 PCM5102APWR, 2 089. C129351 LM27761DSGR, 40 202. C19077525 SMAJ6.0A DO-214AC, 134 120. C705787 RT0603BRD0759KL 59k 0.1 %, 11 140. C165948 TYPE-C-31-M-12, 157 295. C368502 NMJ6HCD2, 1 033. jlcsearch: C2876559 OPA1622IDRCR VSON-10, 2 726. C477447 TPS3808G01DRVR WSON-6, 2 809. C470545 RK09712200HA, 137. C2286 KT-0603R 0603. All MPN/package pairs match the BOM | Supply watch unchanged: PCM2706C and the pot are thin. Buy early |

## Conditions to pass
1. Fix **G3-01**. Change R17, or buffer MR. Re-run `power_budget.py` with the aux-only RAIL_EN level case.
2. Fix **G3-02**. Add TPs on CP_OUT, BR_VDD and VBUS_J2, and extend `TP_NETS`.
3. Regenerate (`sh scripts/build_schematic.sh`): ERC 0/0, compare PASS, check_bom PASS.

MINOR items G3-03/04/05/08 should be fixed in the same pass. NOTEs need no action except G3-10, which is a hard gate at Gate 5.
