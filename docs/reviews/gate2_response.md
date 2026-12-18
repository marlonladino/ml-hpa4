# Gate 2 — designer response to `gate2.md`

Date 2026-12-14. Scripts after the fixes: `check_bom.py` PASS (45 lines, 136 parts, 90 nets, 474 pins; one warning, pot stock 133 vs 100), `power_budget.py` PASS, `dc_offset.py` PASS.

| ID | Sev. | Disposition | Change |
|---|---|---|---|
| G2-01 | BLOCKER | **Closed by user decision (2026-12-14: "accept and reword").** Confirmed in the datasheet: SSPND flags suspend only, so it is high from bus reset (§9.3.10, Fig. 30/32). The PCM2706C has no "configured" output | R5.3, R6.6 and R7.1 reworded in `requirements.md` (change log): < 100 mA until the first bus activity; idle current between bus reset and configuration is an accepted deviation; not for 100 mA bus-powered hub ports. Architecture §6, ADR-004 and power_budget.py updated; bench B16 |
| G2-02 | MAJOR | Fixed | 1.0 kΩ OUT→−IN on every OPA1622 channel (R37–R44, nets FBn_x). New `scripts/dc_offset.py`: worst case 4.71 mV < 5 mV (7.6 mV without). Bench B17 |
| G2-03 | MAJOR | Fixed | R15 → 59.0 kΩ **0.1 %** Yageo RT0603BRD0759KL (C705787). `efuse_limits()` includes tolerance: 400/446/498 mA |
| G2-04 | MAJOR | Fixed | R18 10k→100k, CP2 divider 20k/10k→200k/100k, 3V3_A LDO (U7) EN → RAIL_EN. 3V3_D stays on so the DAC is never back-powered through its I²S inputs. Suspend estimate 1.91 mA < 2.5 mA (terms in power_budget.py). Bench B14 |
| G2-05 | MAJOR | Fixed | Path resistance now uses TPS2553 RDS(on) max 135 mΩ and ferrite 45 mΩ. Supervisor threshold 3.83 V nominal (3.69–3.98 V); the script checks release ≤ 4.10 V < V_USB min 4.33 V |
| G2-06 | MAJOR | **Accepted deviation** (documented; the user may overrule) | PCM2706C VBUS pin is 4.333 V vs 4.35 V min only when four worst cases coincide: 4.40 V port, max RDS(on), full-scale sine on all 8 channels, worst cable. The script reports it as a DEVIATION; bench B15 |
| G2-07 | MAJOR | Fixed (a: partly) | (b) SENSE moved from V_SYS to **V_USB**, so a USB loss mutes within 1 ms in aux mode too (bench B18). (a) The ±rails are not monitored: they settle in ms, well within the 300 ms delay. A failed LM27761 is an accepted residual risk, recorded in architecture §6 |
| G2-08 | MINOR | Fixed | C36 → 4.7 µF 0805 (C1779); C38 (CPOUT) → 10 µF 0805 |
| G2-09 | MINOR | Fixed | C43 → 4.7 µF (round 2: 1 µF, see G2-24): VBUS ahead of the eFuse ≤ 10 µF |
| G2-10 | MINOR | Noted | Worst-case ±0.6 dB vs ±0.5 dB comes from the PCM5102A gain error; typical ±0.2 dB. R3.6 stays verified by test (T); the attenuator is not trimmed |
| G2-11 | MINOR | Fixed | 22 Ω isolation R45/R46 at the OPA1612 outputs; feedback is taken before the resistor (−0.08 dB) |
| G2-12 | MINOR | Fixed (a); accepted (b, c) | TVS → SMAJ6.0A (C19077525, 6.0 V standoff). The surge clamp still exceeds the TPS2553 7 V abs max at full surge (any SMA TVS does); USBLC6 VBUS clamp is in parallel; residual risk recorded in the BOM notes. The maker datasheet is not available beyond the LCSC page |
| G2-13 | MINOR | Accepted, documented | ADR-007 claim corrected: OV1 5.27–5.93 V does not guarantee the LM27761 5.8 V abs max; use a regulated 5 V adapter |
| G2-14…G2-17 | NOTE | Closed/carried | NOTES.md review-items list updated |
| G2-18 | NOTE | Fixed | Every net has a `why` |
| G2-19…G2-21 | NOTE | Carried to Phase 3/7 | G2-19: documented, aux from a PC port is the user's choice. G2-20: covered by bench B5. G2-21: keep AMP_EN short and low-capacitance in layout |

## Round 2 (after `gate2.md` "Re-review (round 2)")
| ID | Disposition | Change |
|---|---|---|
| G2-22 | Fixed | R18 back to 10 kΩ, now pulled up to **3V3_A** (off in suspend, so it costs no suspend current). AMP_EN ≈ 3.3 V − 4 × 1.5 µA × 10 k ≈ 3.24 V. Q1 2N7002 → **AO3400A** (C20917, Basic, Vth max 1.45 V). Bench B20 |
| G2-06 | **Accepted by the user 2026-12-14** (R5.1 deviation recorded in requirements.md) | Unchanged; bench B15 |
| G2-23 | Bench check | B19 (sleep/wake ×20). OPA1622s are disabled at the same moment, so a DAC transient cannot reach the jack |
| G2-24 | Fixed | C44 removed, C43 → 1 µF, C45 → 4.7 µF. `power_budget.py` now checks the aux-mode mute time: 0.69 ms worst case (6.6 µF, 15 mA min bridge load [ASSUME], 5.25 → 3.69 V). Bench B18 |
| G2-25 | Fixed | Stale `why` texts (VBUS_F, EFUSE_ILIM, MUX_CP2, CP_OUT, V_NEG, AMP_EN, BR_DT) and architecture §6 step 3 updated |
| G2-26 | Fixed | B12 criterion → analysed window 5.27–5.93 V (record the value) |
| suspend | Noted | Supervisor MR pull-up added to the estimate: 1.93 mA < 2.5 mA |

Scripts after round 2: `check_bom.py` PASS (45 lines, 135 parts, 90 nets, 472 pins), `power_budget.py` PASS, `dc_offset.py` PASS.
