# Phase 7 final audit (design-reviewer), release candidate rev B

_2026-12-15. Scope: the working tree = HEAD `64fc9d3` + the uncommitted Phase 7 changes. Board `hw/hpa4.kicad_pcb` SHA-256 `cec6acfc…` (= `out/fab/board_sha256.txt`). I re-ran every check myself. Scripts that rewrite release files (`check_fab.py`, `check_routing.py`, ERC/`compare_netlist.py`, `check_bom.py`, `power_budget.py`, `dc_offset.py`, `impedance.py`) ran on a scratch copy of the repo; `fit_check.py` and `make_release.py` ran in the repo, as the brief asks. I did not re-run `export_fab.sh`._

## Verdict: **RELEASE-READY**, once the 4 MINOR items are fixed and the 🧑 items are answered

- **Findings:** 0 BLOCKER, 0 MAJOR, 4 MINOR (F-01 … F-04), 12 NOTE (F-05 … F-16).
- **Automated checks:** all pass.
- **Fab outputs:** the Gerbers and drills match HEAD apart from timestamps.
- **Requirements:** every requirement has a verification path.
- **Gate history:** every earlier gate closed its BLOCKER, MAJOR and MINOR findings.
- **Carried item closed here:** I closed G3-10, the pot taper direction, against the Alps drawing (§2).

None of the MINOR items touches copper, Gerbers or the BOM. Each one is a short text or script fix. It is safe to order the PCB before they are fixed.

---

## 1. Automated checks (re-run by me)

| Check | Command | Result |
|---|---|---|
| DRC gate, literal | `kicad-cli pcb drc --exit-code-violations --schematic-parity hw/hpa4.kicad_pcb` | **exit 0**: 0 violations, 0 unconnected, 0 parity. Board SHA unchanged. |
| ERC | `kicad-cli sch erc --exit-code-violations --severity-all hw/hpa4.kicad_sch` (as in `build_schematic.sh`) | **exit 0**, 0 violations. The schematic has not changed since `out/schematic/erc.rpt`. |
| Netlist vs spec | `compare_netlist.py` | **PASS**: 350 components, 233/233 nets, 41 TPs, 0 unexplained differences. |
| BOM | `check_bom.py` | **PASS**, exit 0. 50 lines, 305 parts. 2 known stock warnings: pots 133, PCM2706C 195. |
| Routing | `check_routing.py` (KiCad Python) | **PASS**, exit 0. 0 via-in-pad. 350 footprints compared pad by pad. Output is the same as `out/fab/check_routing_final.txt`. |
| Fab (parsed Gerbers) | `check_fab.py` | **PASS**, exit 0. 1429/1429 holes. The regenerated `fab_check.md` and `.json` are byte-identical to the released ones. |
| Power | `power_budget.py` | **PASS**. USB 272 vs 400 mA. Suspend 2.74 vs 3.0 mA. Aux 441 vs 1000 mA. Mute 0.47 / 0.53 ms. The 4.326 V deviation is marked accepted. |
| DC offset | `dc_offset.py` | **PASS**: 4.71 mV; 4.75 mV with the toggle off (25 °C). Over temperature: 5.11 / 5.26 mV (F-13). |
| Impedance | `impedance.py` | **PASS** |
| Enclosure | `.venv/bin/python mech/fit_check.py` | **124 checks, 0 FAIL**, exit 0. The new pot STEP axis is checked in Z: ΔX 0.000, ΔZ 0.000 for RV501–RV801. The result is identical to the previous `fit_check.md`. |
| Release | `.venv/bin/python scripts/make_release.py` | **PASS**, exit 0. 7/7 checks. Print estimate 177 g, hardware 1.90 USD. `SHA256SUMS` lists 52 files, and `shasum -c` verifies them. |
| Fab outputs vs HEAD | `git diff` of `out/fab/gerbers/*` and `spacer_gerbers/*` with date lines ignored | **0 changed lines** in all 19 files. The board diff vs HEAD is only the 4 pot `(model …)` entries (path and offset). |

**Renders.** I looked at `out/fab/renders/angled_front.png`. The pots now show the 20 mm shaft with no nut or washer. The jack, toggle and USB-C models are in place.

## 2. Gate history

| Gate | BLOCKER / MAJOR / MINOR | Closure evidence |
|---|---|---|
| Gate 2 (rev A) | G2-01 BLOCKER closed by the user's decision. G2-06 superseded by G2B-05. G2-22 closed (R18 10k to 3V3_A, gate3 netlist check). G2-23 → bench B19. G2-24 → `power_budget.py` mute calc. G2-25 fixed (`gate2_response.md`). G2-26 fixed (plan 7.8: 5.27–5.93 V). | All closed |
| Gate 2 rev B | Round 2: 0 open BLOCKER/MAJOR. G2B-19 MINOR → G3B-05, closed. | Closed |
| Gate 3 (rev A) | G3-01, G3-02 MAJOR closed and G3-03/04/05/08 MINOR closed (`gate3_revB.md` disposition table). | Closed |
| Gate 3 rev B | G3B-01 … G3B-05 MINOR closed: STATUS l.185–186 and `gate3_designer_notes.md` l.150–166. I spot-checked G3B-05: architecture §6 now describes rev B. | Closed |
| Gate 4 | Round 3: 0 BLOCKER/MAJOR/open MINOR. G4-02 accepted by the user (R8.3). The delta check after that passed. | Closed |
| Gate 6 | Round 2: 0 BLOCKER/MAJOR/MINOR. G6D-M1 is fixed: the enclosure-designer prompt now says 65. | Closed |

### NOTEs still open (none blocks the release)

- **Bench-deferred:**
  - G2B-08: source 1 drops 0.33 dB when the toggles select it (R3.6), checked in 6.1.
  - G2B-12: hub crystal CL, covered by B11.
  - G2-21: XSMT falling edge, step 4.1.3.
  - G2B-18: D3 orientation, to check in the JLC DFM preview (ORDER_NOTES §5; rotation_verify ok).
- **Tooling and text:**
  - G2B-15: `check_bom` symbol coverage.
  - G3B-09: field name `LCSC Part`.
  - Gate 4 N17: V_POS_E has a 0.97 mm section; widening is optional.
- **Gate 6:**
  - N10: optional group bracket.
  - N11, N18, N19: info only.
  - N15: the washer has no verified orderable part. The nut is sourced (`n15_pot_nut.md`).
  - G6D-N2: the label check covers the Z edges only.
- **Supply watch:** G2-17 / G3-11. PCM2706C 195 and pots 133 are below 5× need for 20 units.
- **G3-10 (pot taper direction): closed by this review.**
  - The Alps drawing No.2 front view (shaft toward the viewer, terminals down) numbers the terminals 1, 2, 3 from left to right. The mounting-hole view puts ③ on the CW side.
  - Pad A (signal in) is at footprint x +2.5, which is the viewer's right in that front view. So A = terminal 3 = the CW end.
  - Mounting the pot on the bottom side is a physical rotation of the part, so the mapping still holds. I confirmed it on the board: RV501 A1 is at X 23.25 and B1 (GND) at X 28.25, mirrored about the axis as expected for a part turned upside down.
  - So clockwise turns the volume up with the A taper. Plan step 6.13 confirms this on the bench.
  - No gate ever recorded this closure (no Gate 5 review exists). This entry records it.

## 3. Requirements traceability

Legend:
- **A/S** = met by analysis or a script (cited).
- **I** = met by inspection (cited).
- **B** = deferred to the bench (B-number or step in `docs/bringup_test_plan.md`).
- **Dev** = accepted deviation (change-log entry).

| Req | Status | Evidence / path |
|---|---|---|
| R1.1 | I + S | CC1/CC2 5.1 kΩ R1–R4 in the netlist (`compare_netlist` PASS); step 1.3.3 |
| R1.2 | **B** | B11 (5.1–5.4), B21 (5.5–5.6). Highest-risk item (§6) |
| R1.3 | I | ADR-001/008: fixed-function hub + PCM2706C, no firmware |
| R2.1 | B | B11 (5.3), 4.3. UAC1 approved at Gate 1 (Dev, ADR-001) |
| R2.2 | I + S | 4 × PCM5102A, I²S only (`compare_netlist`) |
| R3.1 | I + S | 4 × NMJ6HCD2 in the BOM; `fit_check` openings |
| R3.2 | I + B | Dual-gang A pot (BOM); 6.13 (no B-number); taper direction closed in §2 |
| R3.3 | B | 6.1, 6.3, 6.5 (B7) |
| R3.4 | B | 6.12 (B7) |
| R3.5 | B | 6.19 (B8) |
| R3.6 | A + B | 2.1 Vrms × 4.7k / (0.47k + 4.7k + 4.7k) = 1.00 Vrms (netlist spec); swing in `power_budget.py`; 6.1, 6.2 (B1). Residual G2B-08 (−0.33 dB) |
| R3.7 | I + B | Netlist SW601–SW801; 6.15, 6.16 (B22) |
| R4.1–R4.3 | B | B7 (6.4–6.8), B22 (6.9), B9 (6.10) |
| R4.4 | B | B6, B12, B19, B22 (4.1.7, 6.14, 6.15) |
| R4.5 | B | 6.3 (B7) |
| R5.1 | A + **Dev** + B | `power_budget.py` DEVIATION 4.326 V (change log 2026-12-14, G2B-05); B15, B23 |
| R5.2 | I | 1.3.3 |
| R5.3 | A + **Dev** + B | `power_budget.py` PASS; suspend ≤ 3.0 mA (change log, G2B-03); B3, B14, B24, B27 |
| R5.4 | I + B | TPS2553/TPS2121 (BOM); 7.5, 7.9. Soft-start has no bench step (F-14) |
| R5.5 | I + B | 6.18, 7.7, 7.8 (B12). Upper OV window untestable: ADR-007 residual |
| R6.1 | A + B | Datasheet noise figures; ripple and B9 (6.10) |
| R6.2 | I | Separate LDOs U6/U7 (netlist); 1.3.2 |
| R6.3 | I | USBLC6 U1, SMAJ6.0A D1/D2, FB1/FB2 (netlist) |
| R6.4 | I + B | 7.5, 7.9 |
| R6.5 | B | 7.1 (B5) |
| R6.6 | A + B | `dc_offset.py`, `power_budget.py` mute times; B13, B17, B18, B20 |
| R7.1 | I + B | 4.2 (no B-number) |
| R7.2 | I + B | Front-plate STEP and `render_front`; lever side 6.16 (B22) |
| R7.3 | S + I + **Dev** | `fit_check.py` PASS; 65 mm and debossed labels (change log 2026-12-15); thermal B10 (7.13). F-02 asks to confirm the N9 entry |
| R8.1 | S | `check_bom.py` PASS (≥ 5× for 5 units) |
| R8.2 | I | Passives ≥ 0603 (`check_bom`). The toggles are THT, which the text does not allow (F-03) |
| R8.3 | A + I + **Dev** | `impedance.py` PASS; G4-02 deviation (change log 2026-12-15) |

**No requirement lacks a verification path.** The only text gap is F-03, R8.2 against the THT toggles.

## 4. Phase 7 deliverables

### `out/README.md`
- **Files:** every listed file exists except `fab/stock_check.md` (F-01). `board_sha256.txt` is in the release but not described (F-12).
- **Schematic PDF:** `fab/hpa4_revB_schematic.pdf` and `schematic/hpa4_schematic.pdf` differ only in CreationDate (6 bytes).
- **Ordering steps:** they agree with ORDER_NOTES §1–4 (stackup, impedance remark, ENIG, tented vias, 1 / 0.5 oz, no mark, Economic else Standard, top-only PCBA, DFM checks D3/U1/J1/J2, spacer order, hand-part list).
- **BOM/CPL counts:** 47 lines and 294 placements, confirmed from the CSVs.
- **Cost arithmetic:**
  - 55 + 89 + 329 + 127 + 6 + 25 = 631 ✓.
  - 20 units: `cost_estimate.md` gives 1912.95 ≈ 1913 ✓.
  - Enclosure: 4.42 + 1.90 = 6.32 per unit; × 5 = 31.6 ≈ 32 ✓; × 20 = 126.4, but the README says 127 and a total of 2040, where 2039 is correct (F-16, trivial).
  - Per unit: 663 / 5 = 133 ✓ and 2040 / 20 = 102 ✓.
  - Filament "about 180 g" vs 177 g ✓.

### `docs/bringup_test_plan.md`

**10 TPs and nets, checked on the board with pcbnew:**
- TP1 VBUS_J1 (56.0, 81.2), TP6 V_BR (65.4, 68.85), TP9 V_SYS (137.0, 77.0), TP11 V_NEG (136.9, 62.0), TP15 RAIL_EN (137.0, 39.4), TP17 AMP_EN (147.6, 39.0), TP19 SUP2_SENSE (62.4, 55.0), TP23 S4_BR_VDD (117.9, 73.2), TP25 S1_I2S_LRCK (1.7, 52.6), TP41 GND (75.0, 30.0).
- All match the plan, net and position (within 0.05 mm rounding).
- I checked all 41 TPs; all match.
- One ambiguity in the §8.1 row label (F-10).

**10 expected values, checked against their sources:**
1. V_NEG −3.904 V = 1.22 × (1 + 220k/100k), window −3.79 … −4.02 (VFB 1.202–1.238, 1 %) ✓.
2. V_POS 4.137–4.263 ✓.
3. SUP2_SENSE 0.528 V at 5.00 V ✓.
4. eFuse 400–498 mA ✓.
5. Aux OV 5.27–5.93 V ✓ (G2-26).
6. Suspend ≤ 3.0 / est. 2.74 mA ✓.
7. Aux 441 / 216 / 666 mA, −rail 280 mA ✓.
8. DC offset 4.71 / 4.75 mV ✓.
9. 1 mW at 32 Ω = 0.179 Vrms = −14.9 dBFS ✓; 1 Ω = 0.029 dB ✓.
10. V_BR drop ≤ 25 mV (184 mA × 0.135 Ω) ✓; V_SYS ≥ 4.69 V ✓.

One wording error: step 2.2.2 (F-09).

**Safety (hardware and user):**
- The order is sound:
  - inspection and resistance first, with a HOLD;
  - then aux alone at 1.0 V / 20 mA, ramped to 5 V / 100 mA;
  - then USB without a host at 150 mA, then with a host at 350 mA (below the 400 mA eFuse minimum);
  - then both at 300 mA idle, raised to 700 mA and 1.0 A only for the load tests.
- Destructive tests come after §6, with a re-check afterwards.
- The OV sweep stops at the LM27761 absolute maximum.
- TP current paths are adequate: TP9 and TP3 have 1.0 mm feeds; TP41 is a THT loop in the pour.
- Gaps: F-04 (no headphone warning) and F-08 (ordering of the stress tests and the optional reverse-polarity test).

### New since Gate 6

**`make_pot_step.py` and `RK09712200HA_hpa4.step`.** I measured the STEP myself and compared it with Alps drawing No.2 (rendered from the catalog PDF):

| Feature | STEP | Drawing |
|---|---|---|
| Body width | 9.5 | 9.5 ✓ |
| Body height | 11.35 | 6.5 + 4.85 ✓ |
| Body depth | 9.55 | 9.55 ✓ |
| Bushing | 7.0 long | LB 7 ✓ |
| Shaft | Ø6 to 20.0 from the mounting surface | L1 20 ✓ |
| Flat | leaves 4.5, over 12 | 4.5 / ℓ 12 ✓ |
| Axis | 6.5 above the seating plane | 6.5 ✓ |
| Terminals | 3.5 long | 3.5 ✓ |
| Terminal rows | 5.0 / 7.5 behind the mounting surface | 5 + 2.5 ✓ |
| Terminal pitch | 2.5 | 2.5 ✓ |

- There are 9 solids and no nut.
- The model matches `interface.yaml` and the footprint pads (model y −1.87 / −4.37).
- The fit check confirms the axis in the board STEP at Z −9.100.
- Docstring nits: F-06.

**`apply_3d_models.py`.** It changed only the 4 pot model entries (board diff above), and the Gerbers are unchanged. Docstring nit: F-06.

**`make_release.py`.** Its checks are meaningful:
- The board-SHA tie is strong, because `export_fab.sh` wipes and regenerates `out/fab/` and writes the SHA.
- The fab_check, rotation and DRC JSON checks read outputs that are tied to that SHA.

Weaknesses: F-07.

**`n15_pot_nut.md`.** It is sound:
- The M7 × 0.75 thread, LB 7 and Ø6 / L1 20 agree with the drawing I rendered.
- The stack-up arithmetic is correct: engagement 2.0 mm, knob gap 3.5.
- It is honest about what it could not verify (RS 403, washer).
- `board_model.py` now cites it.
- `interface.yaml` still says `[ASSUME sizes]` and "no part number verified" (F-11).

## 5. Consistency sweep

The grep covered the repo, excluding `.venv`, `.git`, `out/` binaries and `docs/project_brief.md`, which is left as written. Search terms: `80`/`55.4` in a height context, "1 M n", "2.70 mA", "missing 3D models", `cda5009b`, `cb855c8e`.

| Hit | Status |
|---|---|
| `docs/decisions/ADR-008-multi-source-outputs.md:103` "honest total is 2.70 mA" | **Stale** (now 2.74 after G2B-21). F-05 |
| `out/fab/ORDER_NOTES.md:3` "Board … at commit 941fac6 (+ bcf0bab)" | **Stale**: the released board is cec6acfc, which has new model entries and is not yet committed. F-05 |
| `docs/STATUS.md` | No Phase 7 section, yet `out/README.md` §6 points to "STATUS.md (Phase 7)". N9 is still listed as "🧑 pending" and N15 as "no part number yet". F-02 |
| `mech/interface.yaml:231, 355` | Pot nut "[ASSUME sizes]", "no part number verified". F-11 |
| `STATUS.md:11` (cda5009b), `:66` (cb855c8e), `:32/35` (80) | Dated history lines, already marked. OK |
| `enclosure.py:122`, `interface.yaml:29/56` "H 80 -> 65" | Change records. OK |
| "1 M n" | Only in historical `gate6.md` text. OK |
| "missing 3D models" | Only the `export_fab.sh` guard message and history. OK |
| `.claude/agents/enclosure-designer.md` | Says 65 (G6D-M1 fixed). OK |

## 6. Release risks that only the bench can retire (ranked)

| # | Risk | Why it ranks here | Plan coverage |
|---|---|---|---|
| 1 | **Four UAC1 bridges behind the CH334F MTT hub play simultaneously on all 3 OSes** (R1.2). There was no prototype (G2B-13). | A failure is architectural and needs a respin. | B11, B21 (5.1–5.6), multi-TT 5.2 ✓ |
| 2 | **Bridge supply margin:** PCM2706C at 4.326 V (R5.1 deviation), and the bridge load assumption behind the 0.47 ms mute | Accepted deviation; enumeration loss at weak ports | B15 (5.8), B18 (4.1.6) ✓ |
| 3 | **Audio performance:** SNR > 100 dB(A), THD+N, −70 dB crosstalk and source leakage, with charge-pump noise and the L4 audio jumps (ADR-009 Am.1) | Never simulated; layout-dependent | B7, B9, B22 (6.3–6.10) ✓ |
| 4 | **Pops and mute sequencing:** PCM5102A DVDD-on / AVDD-off suspend (G2-23), XSMT edge (G2-21), toggle flips, stream start/stop | Datasheet gives no sequencing data | B6, B12, B18, B19, B22, B26 ✓ |
| 5 | **R3.6 level ±0.5 dB:** −0.33 dB toggle loading (G2B-08) plus DAC full-scale tolerance | Little tolerance margin | 6.1 on all outputs and both toggle positions ✓ |
| 6 | **DC offset:** 4.71–4.75 mV at 25 °C against 5 mV; 5.11–5.26 mV over temperature | Margin < 6 % | 6.11 (B17) at room temperature only; F-13 |
| 7 | **Thermal in the 65 mm closed case:** the 45 °C inside-air assumption predates the height cut | | B10 (7.13) ✓ |
| 8 | **Mechanical build:** jack-pin trim vs pot gap (0.3 mm worst case), pot pin protrusion 0.64 mm, ferrule clamp 3.7 > 3.0, toggle lever side vs the "1 OFF n" legend, knob crush ribs, light pipe | Sample-dependent | 1.2.1–1.2.5, 6.16, 4.2 ✓; knob fit and ferrule clamp are in `mech/README` |
| 9 | **Suspend current** 2.74 vs 3.0 mA (TVS leakage assumed) | | B14, B24 (5.10, incl. 5.25 V) ✓ |
| 10 | **JLC placement:** D3, U1 exception, J1/J2 centre shift | Visible only after PCBA | 1.1.2 + DFM preview (ORDER_NOTES §5) ✓ |
| 11 | **Aux OV upper window** above 5.80 V cannot be tested | Accepted ADR-007 residual | 7.8 records it ✓ |

Every risk is covered by the plan. #6 is only partly covered (F-13).

---

## 7. Findings

| ID | Sev | File / ref | Finding | Suggested fix |
|---|---|---|---|---|
| **F-01** | MINOR | `out/README.md` §1 ("`fab/stock_check.md` … live stock"); `out/fab/ORDER_NOTES.md` §1, §7; `scripts/export_fab.sh:39` | **`out/fab/stock_check.md` does not exist.** `stock_check.py` writes it into `out/fab/`, but `export_fab.sh` deletes everything in `out/fab/` except `work/` and `ORDER_NOTES.md`. The N14 re-export therefore removed it, and it was never committed. `make_release.py` checks only the files it collects itself, so it did not notice. The data survives in `parts/stock_check.json`. | Keep `stock_check.md` in the `export_fab.sh` exclusion list (like ORDER_NOTES), or write it outside `out/fab`. Then re-run `stock_check.py` (no `--apply`) and `make_release.py`. Have `make_release.py` check that every path named in the README table exists. |
| **F-02** | MINOR | `docs/STATUS.md:5–27`; `docs/requirements.md` R7.3 + change log | **STATUS is not current for Phase 7:**<br>- no Phase 7 section, which `out/README.md` §6 relies on;<br>- N9 is still "🧑 pending", while `requirements.md` (uncommitted) now records "Gate 6 N9 (user): debossed";<br>- N15 still says "no part number".<br>The requirement text was changed in the working tree. Nothing I can read shows the user's approval, other than the change-log line itself. | Ask the user to confirm N9 (🧑 1). Then write the Phase 7 STATUS entry: deliverables, this audit, the N9 and N15 status, and the known limits the README points to. |
| **F-03** | MINOR | `docs/requirements.md` R8.2 | **R8.2 says "Through-hole only for jacks/pots".** The board also has 3 THT toggles: R3.7, chosen by the user because LCSC has only one right-angle DPDT. It also has 2 THT GND test loops (TP40/41). No change-log entry covers this. It is a traceability gap, not a design problem. | 🧑 2: the user approves a change-log line, for example "R8.2: the source toggles (R3.7) and the GND test loops are THT". |
| **F-04** | MINOR | `docs/bringup_test_plan.md` §0 / §6 | **The plan never warns against using real headphones** before the offset, pop and stability checks pass. This is user safety: DC, oscillation or an untested pop at maximum volume is a hearing and driver risk. Every step already uses dummy loads, so only the explicit rule is missing. | Add to §0: "Use dummy loads only. Do not connect or wear headphones until 6.11 (DC offset), 6.14/6.15 (pops) and 6.19 (stability) pass on that output; first listen at minimum volume." |
| F-05 | NOTE | `ADR-008:103`; `ORDER_NOTES.md:3` | Stale values: "2.70 mA" (now 2.74), and board "commit 941fac6 (+ bcf0bab)" (the release board is cec6acfc, Phase 7 commit). | Update both texts in the Phase 7 commit. |
| F-06 | NOTE | `scripts/make_pot_step.py` docstring; `scripts/apply_3d_models.py:6` | `make_pot_step.py` says "the seat correction is 0 (gen_pcb.py POT_STEP_SEAT)", but it is −0.064 (KiCad frame correction, gen_pcb.py). `apply_3d_models.py` says "run with --check to compare Gerbers", but no `--check` option exists. | Fix both docstrings. |
| F-07 | NOTE | `scripts/make_release.py` | The checks are meaningful, with these limits:<br>(a) Freshness uses file mtimes, which a fresh clone or checkout reorders, so the check can fail or pass spuriously.<br>(b) It reads the stored `drc_final.json` and does not check `check_routing_final.txt` for PASS.<br>(c) It does not verify that the schematic PDF matches the current schematic.<br>(d) It copies files to `out/mech` before it knows the result, so a FAIL leaves a mixed state.<br>(e) `SHA256SUMS` covers top-level `out/fab` files only (not `renders/`, `drill_map/`, `gerber_png/`), although the README says "every release file".<br>(f) See F-01. | Use content hashes in place of mtimes (or a stamp file), check the routing report, recurse the subfolders or reword the README, and copy only after all checks pass. |
| F-08 | NOTE | Plan §7 order; 7.11 | 7.2 (16 Ω overload: −rail 280 mA above the 250 mA rating) and the optional 7.11 run before 7.13 (thermal). Also, the 7.11 reverse polarity puts about −0.8 V (TVS forward drop) on the TPS2121/TPS2553/USBLC6 inputs, below their typical −0.3 V absolute minimum, on what is probably the only unit. | Move 7.13 ahead of 7.1/7.2. Mark 7.11 "sacrificial unit only", or drop it. Optionally stop 7.8 at 5.70 V to leave margin for supply overshoot. |
| F-09 | NOTE | Plan 2.2.2 | "TP2, TP3 within 12 mV and 37 mV **of TP1**". TP3 is 37 mV below TP2, so TP3 can be 49 mV below TP1 at 272 mA. §3 and §8.1 have it right. | Change to "TP3 within 37 mV of TP2". |
| F-10 | NOTE | Plan §8.1 row "TP24–27 \| BCK / DATA / LRCK / SCK" | The names and coordinates are right, but the TP numbering is 24 BCK, 25 LRCK, 26 DATA, 27 SCK, so a reader may assume TP25 = DATA. | List them in TP order or as "TP24 BCK, TP26 DATA, …". |
| F-11 | NOTE | `mech/interface.yaml:231, 355`; `scripts/make_jlc_assembly.py` → `hpa4_revB_hand_assembly.csv` | interface.yaml still calls the pot nut "[ASSUME sizes]" with "no part number verified", while N15 found a verified Synth-Parts nut. The hand-assembly CSV says "solder, then trim R/S pins", which contradicts the preferred pre-cut to 2.1 mm in ORDER_NOTES §4, the README and plan 1.2.1. | Update the yaml tags and the CSV step text. |
| F-12 | NOTE | `out/README.md` §1 | `fab/board_sha256.txt`, `cost_estimate.json`, `rotation_verify.json` and `fab_check.json` are released but not described. | Add one row. |
| F-13 | NOTE | Plan 6.11; `dc_offset.py` | DC offset has 6 % margin at 25 °C and exceeds 5 mV over temperature (5.11/5.26 mV); the plan measures it only at room temperature. R6.6 is stated at 25 °C, so this is information for the builder. | Re-measure 6.11 on one output at the end of 7.13 (warm, closed case) and record it. |
| F-14 | NOTE | R5.4 "soft-start" | No bench step measures the inrush or soft-start (verified by inspection only). | Add to 2.3.1: record the attach current peak on CH2 (already scoped). |
| F-15 | NOTE | `.gitignore` (`hw/libs/lcsc/lcsc.3dshapes/*.step`) | The jack, toggle and USB-C STEP models the release STEP needs are not in git. On a fresh clone, `export_fab.sh` stops at its "missing 3D models" guard until easyeda2kicad fetches them again. The new pot STEP (`hw/libs/hpa4_3d/`) is not ignored and must be committed. | Commit `RK09712200HA_hpa4.step`. Mention the easyeda2kicad step in `out/README.md` "Rebuild". |
| F-16 | NOTE | `out/README.md` §5 | The enclosure for 20 units is 126.4 → "≈ 126" (README 127), so the total is ≈ 2039 (README 2040). Trivial rounding. | Optional. |

## 8. 🧑 Items for the user's Gate 7 decision

1. **N9 / R7.3:** confirm that "debossed labels" replaces "embossed" (it is already in `requirements.md`, uncommitted; STATUS still lists it as pending). F-02.
2. **R8.2:** approve a change-log line that allows the THT source toggles (and the THT GND test loops). F-03.
3. **Release scope:** approve the Phase 7 commit and the release tag after F-01 … F-04 are fixed. None of them changes the Gerbers, BOM or CPL, so ordering the PCB/PCBA does not need to wait.
4. **Before ordering:**
   - re-check live stock (PCM2706C 195, pots 133) and buy them first;
   - use the JLC quote in place of the assumed bare-PCB, spacer and shipping prices;
   - check D3, U1 and J1/J2 in the DFM preview;
   - optionally buy the Synth-Parts M7 nuts.
5. **Bring-up policy:** accept that R1.2 (4 simultaneous sources) and the R4 audio figures are proven only on the first unit (risks 1–3). Optionally order 2 PCBA units, so that the reverse-polarity and overload abuse tests (F-08) do not risk the only board.
