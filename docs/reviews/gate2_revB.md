# Gate 2 re-review, rev B (Phase 2 v2): parts, footprints, netlist spec

Reviewer: independent design-reviewer. Date: 2026-12-14.
I did not create this design. I checked it against `docs/requirements.md`, ADR-008 and the datasheets. I did not use the designers' explanations as evidence.

**Scope:**
- `scripts/make_spec.py`, which generates `design/netlist_spec.yaml` (215 nets, 1011 pins).
- `scripts/make_bom.py`, which generates `parts/bom_master.csv` (49 lines, 291 parts).
- `scripts/check_bom.py`, `power_budget.py` and `dc_offset.py`.
- `parts/datasheets/NOTES.md`; `hw/libs/lcsc/`.
- `docs/requirements.md`, including its change log; ADR-008, including "Phase 2 v2 implementation"; `docs/architecture.md`; `docs/bringup_test_plan.md`.
- Earlier reviews: `gate2.md`, `gate2_response.md` and `gate3.md`.

**Datasheets read:**
- WCH CH334/CH335 V2.91 (Chinese). I rendered and read pp. 2–10, 17–20 and 26–28.
- TI: PCM2706C SBFS036B, TPS2552/53 SLVS841G, TPS2121 SLVSEA3F, TPS7A20, PCM5102A.
- XINGLIGHT XL-A1615OGW (p. 9), JSMSEMI BAT54C (p. 1), Dailywell 2M series (M6 DPDT, p. 4).

## 1. Verdict

**FAIL: 1 open BLOCKER (G2B-01). There are also 4 MAJOR findings.**

**What is right:**
- The hub choice is sound. CH334F is MTT (DS Table 1-1), and its pinout, straps and supply mode are wired correctly.
- The TPS2552 polarity and ILIM, the PCM2706C HOST/PSEL/TEST/FSEL straps, the BAT54C and 74LVC1G17 pinouts and the toggle wiring all match their datasheets.

**What is wrong:**
- **G2B-01 (BLOCKER):** the status LED is a **common-cathode** part, but the spec wires it as common anode. R7.1 cannot work as specified.
- **G2B-02:** when USB is present and aux is absent, 3V3_D can be back-powered. This undoes the G3-01 fix ("RAIL_EN guaranteed low with no aux") and suppresses the amber LED state.
- **G2B-03:** the suspend budget leaves out the four bridge D+ pull-ups. The real total is about 2.96 mA, above the R5.3 limit of 2.5 mA, so the script's PASS is wrong.
- **G2B-04:** the 1 ms USB-loss mute (R6.6) is not shown. The script uses the wrong trip voltage.
- **G2B-05:** the PCM2706C VBUS deviation (4.326 V) has no user acceptance yet, and the R5.1 text quotes a different number.

## 2. Checks re-run by the reviewer

| # | Check | Result |
|---|---|---|
| 1 | `make_spec.py` → spec; `make_bom.py` → BOM | Ran cleanly. Both outputs are **byte-identical** to the committed files (`diff -q` against copies taken first). 215 nets, 1011 pins, 291 parts in 49 groups |
| 2 | `check_bom.py` | **PASS**: 49 lines, 291 parts, 25 Extended lines. 2 warnings: the pot (133) and PCM2706C (195) are under 2× the requirement of 100 |
| 3 | `power_budget.py` | **PASS** as written:<br>- USB: 272 mA vs 400 mA eFuse minimum.<br>- Suspend: 2.06 mA.<br>- USB-loss mute: 0.56 ms. Aux-loss mute: 0.26 ms.<br>- PCM2706C VBUS 4.326 V is flagged as a DEVIATION.<br>**The suspend and USB-loss results are wrong: see G2B-03 and G2B-04** |
| 4 | `dc_offset.py` | **PASS**: 4.71 mV (toggle on); 4.75 mV with the toggle off and the 2.2k bleed. Over temperature: 5.11 / 5.26 mV |
| 5 | LCSC live (`wmsc.lcsc.com` product API, 2026-12-14) and jlcsearch for part type | 12 parts sampled: C5187527, C46506, C55266, C19829662, C916424, C5349938, C545196, C9002, C2651268, C20917, C4190, C23254.<br>- All MPN/brand/package pairs match the BOM. No LCSC number is invented.<br>- Stock matches or is higher, except: TPS2553 C55266 now 14 645 (BOM 15 792); 82k C23254 453 700 (BOM 713 701). Both still pass.<br>- Basic per jlcsearch: C9002, C20917, C4190. Extended: C916424, C5349938, C19829662, C46506, C5187527. This agrees with the BOM.<br>- **C5349938 is listed as "Diode Configuration = Common Cathode"** → G2B-01 |
| 6 | CH334F pinout | Checked against DS Fig. 1-1 (QFN-24 drawing) and Table 1-3 (4F column):<br>- 1 OVCUR#, 2 NC, 3 XO, 4 XI, 5/6 DM4/DP4, 7/8 DM3/DP3, 9/10 DM2/DP2, 11/12 DM1/DP1.<br>- 13 LED3/SCL, 14 DMU, 15 DPU, 16 RESET#, 17 NC, 18 PSELF, 19 V5, 20 VDD33, 21 LED4/SDA, 22 LED1, 23 LED2, 24 PWREN#, 0/EP GND.<br>All match `make_spec.py` lines 106–157 and 206 ✓ |
| 7 | Footprints sampled | - CH334F: stock QFN-24 4×4 EP 2.6 ✓ (DS §5.5).<br>- Toggle `SW-TH_2MD3T2B1M6RES`: 3-2-1 / 6-5-4 on 2.54 mm, support pins 5.08 apart and 5.08 below the pin row ✓ (DS M6 DPDT).<br>- LED: pad order ✓, pad geometry deviates (G2B-11) |

## 3. Datasheet net check (independently verified, no finding unless noted)

| Item | Evidence | OK? |
|---|---|---|
| CH334F PSELF | Pin 18 is in GND (`make_spec.py:298`). DS Table 1-3: "PSELF … internal pull-up, default high = self-powered, low = bus-powered" | ✓ (pull-up current: G2B-03) |
| CH334F V5/VDD33, external 3.3 V mode | V5 and VDD33 both on `3V3_HUB`, from TPS7A2033. DS 4.2: "External supply @V5, no internal LDO: 3.15–3.5 V". DS 6.1 recommends this mode. Abs max VDD33 4.0 V. 1 µF on V5; 0.1 + 10 µF on VDD33 (DS Table 1-3) | ✓ |
| CH334F RESET# | Left open. DS 1.4: "internal pull-up, low active, leave fully floating when not resetting" | ✓ |
| CH334F XI/XO | No external caps. DS 6.1: "XI and XO have ≈16 pF built in; do not add external load caps to X1" | ✓ (CL mismatch: G2B-12) |
| CH334F PWREN# / OVCUR# polarity | DS 1.4: "PWREN# … low = on" (type O, 3.3 V push-pull, VOH spec). "OVCUR# … low = over-current", type 5I. TPS2552 EN is active low (DS: "EN = Active Low for the TPS2552"). FAULT is open drain | ✓ polarity (pull-up: G2B-06, G2B-07) |
| CH334F upstream D+/D− without series R | DS Fig. 6-1 connects DPU/DMU directly. The 1.5k upstream pull-up is internal (DS p.1) | ✓ |
| CH334F LED pins, NC pins | 13, 21, 22, 23 open. 21/13 are EEPROM SDA/SCL during reset only, and the EEPROM is optional. 2 and 17 are NC | ✓ |
| TPS2552 (U18) | DBV: 1 IN = V_USB, 2 GND, 3 EN# = PWREN#, 4 FAULT# → OVCUR#, 5 ILIM 82k, 6 OUT = V_BR. ILIM 82k → 287/323/365 mA (DS eqs.; matches the script) vs 184 mA load. rDS(on) 135 mΩ max (DBV, −40…125 °C) | ✓ |
| PCM2706C straps | Pin 3 HOST → GND: "low: 100 mA" (DS pin table and Table 1). TEST (10) and PSEL (16) → VDD. FSEL (9) → GND: I²S. FUNC3 (4) and HID0–2 (6–8) → GND. CK (14) open. DT (15) 1.5k up. ZGND (25) → GND | ✓ |
| PCM2706C SSPND → BAT54C | S1→D4.1, S2→D4.2, S3→D5.1, S4→D5.2; cathodes D4.3/D5.3 → SSPND_ANY. JSMSEMI DS p.1: BAT54C 1 = A, 2 = A, 3 = common K | ✓ |
| 74LVC1G17 (U19) | 1 NC, 2 A = RAIL_BUF_IN, 3 GND, 4 Y = RAIL_EN, 5 VCC = 3V3_D | ✓ pins (clone Ioff: G2B-02) |
| TPS2121 single input | RUX pins:<br>- IN2 (2), CP2 (3), OV2 (4) and ST (9) → GND. DS pin table: CP2/OV2/PR1 "connect to GND if not required"; §10: "ST pin can be connected to GND".<br>- DS §9.4: "If only one input voltage is valid … that input will power the output" | ✓ (G2B-14) |
| Toggle | Spec 2 = COM1 (1/3 throws), 5 = COM2 (4/6 throws), 7/8 support pins → GND. The footprint matches the DS M6 DPDT drawing | ✓. Lever-to-contact mapping is deferred to the sample (spec `toggle_positions`) |
| LED D3 | DS p.9 circuit: the diode bars of all three chips join at **pin 2, marked "−"**. The anodes are 1 (O), 3 (G) and 4 (W). The lcsc symbol draws the same thing (bar side → pin 2). LCSC lists "Common Cathode" | **✗ G2B-01** |

## 4. State analysis (R6.6, R7.1)

| State | RAIL_EN | AMP_EN | LED intended → **actual (as specified)** | Notes |
|---|---|---|---|---|
| No USB, no aux | low (U19 unpowered, R48) | low | off → off | ✓ |
| Aux only | low: SSPND_ANY = 0 via R17 | low | off → off | ✓ G3-01 closed **for this state** |
| USB only | **should be low**: U19 unpowered | low | amber → **no light** (G2B-01). **Also at risk from 3V3_D back-power (G2B-02)** | Back-power path 1: SSPND_ANY → R47 10k → U19 input clamp (the clone's Ioff is "not guaranteed", BOM note) → 3V3_D. Path 2: PCM2706C SCK/BCK/LRCK/DATA → 22R → PCM5102A inputs with DVDD = 0 |
| USB + aux, link active | high | high after 300 ms | green → no light (G2B-01) | Logic ✓ |
| Host suspend | low (SSPND low) | low | off → off | ✓ |
| USB unplug at runtime | falls only when SSPND_ANY < VT− | falls with RAIL_EN | — | **1 ms not shown (G2B-04)** |
| Aux unplug at runtime | falls with 3V3_D | TPS3808 SENSE on V_SYS: 0.26 ms | — | ✓ by analysis; the load assumption is optimistic (G2B-16) |

**Other back-power paths checked, all OK:**
- **V_USB LED node:** no path into the aux side.
- **BAT54C into unpowered bridges:** the bridges are always powered together on V_BR, so a reverse-biased diode never feeds an unpowered bridge.
- **Hub D± into a bridge with V_BR off:** the hub does not drive an unpowered or disabled port, and its downstream pins have 15k pull-downs.
- **DAC I²S inputs with the bridge off:** the DAC side is input-only, so it has no source to back-feed from.

## 5. Findings

| ID | Sev | Location | Finding | Evidence | Required action |
|---|---|---|---|---|---|
| G2B-01 | **BLOCKER** | `make_spec.py:112-114` (V_USB incl. D3.2), `:175-182` (LED_* nets, Q1/Q2/Q3); ADR-008 l.97; BOM D3; NOTES l.80 | **The XL-A1615OGW is common cathode, not common anode.**<br>- The spec ties pin 2 to V_USB and switches pins 1 and 3 to GND with N-FETs. That reverse-biases both LEDs (up to 5.25 V), so neither colour can light.<br>- R7.1 (green/amber) fails in every state. | - DS p.9 circuit: pin 2 is marked "−", and the diode bars join at pin 2. Rendered at 400 dpi.<br>- `hw/libs/lcsc/lcsc.kicad_sym` "XL-A1615OGW": the triangles point to the bar line at +x, which goes to pin 2.<br>- LCSC C5349938: "Diode Configuration = Common Cathode".<br>- I did not check the DS reverse-voltage rating. | Re-design the LED drive, then re-run the state table in §4. Two options:<br>(a) Keep C5349938. Pin 2 → GND, and drive each anode high-side through its resistor. For example, use a P-FET from V_USB per colour with the existing N-FET logic driving its gate. Green = AMP_EN; amber = SSPND_ANY AND NOT aux.<br>(b) Choose a verified **common-anode** bi-colour part (datasheet + LCSC), and keep the low-side topology.<br>Update NOTES (pin roles), ADR-008 and the LED `why` texts. Recompute the LED current and the USB budget |
| G2B-02 | MAJOR | `make_spec.py:163-167` (RAIL_BUF_IN/RAIL_EN), `:230-233` (I²S), `:137-139` (3V3_D); BOM U19 note | **3V3_D can be back-powered with USB present and aux absent.** This defeats "RAIL_EN has a guaranteed logic low with no aux" (R6.6, G3-01) and the amber state (R7.1).<br>- **Path 1:** SSPND_ANY ≈ 3 V → R47 10k → U19 input. The BOM note itself says the TECH PUBLIC clone's Ioff "not guaranteed". If the clone has an input clamp to VCC, about 0.24 mA flows into 3V3_D. That rail is almost unloaded with aux off (TPS3808 µA, U19, caps).<br>- **Path 2:** four PCM2706C outputs (SCK, BCK, LRCK, DATA) drive the PCM5102A inputs through only 22R while the PCM5102A DVDD = 0. Clocks run whenever the host streams, and with no aux the host still sees the devices (R5.1).<br>- **Effect:** a partly powered 3V3_D turns on Q3 (Vth ≤ 1.45 V), which kills amber. U19 can then drive RAIL_EN high. V_SYS can also be fed backwards through U6, because TPS7A20 DS §6.3.7 says "reverse current can possibly flow from the output to the input". | - PCM5102A DS abs max: the digital inputs are rated with DVDD at 3.3 V (−0.3…3.9 V), and the XSMT note says "–0.3 V to DVDD+0.3 V". No unpowered-input rating is given.<br>- BOM U19 notes.<br>- TPS7A20 DS §6.3.7. | (1) U19: use a part with a guaranteed Ioff. TI SN74LVC1G17DCKR, **C10425**: LCSC brand TI, SC-70-5, 32 645 in stock. The designer must verify the Ioff line in the TI DS and the footprint.<br>(2) I²S: show from the PCM5102A DS that unpowered inputs are high-impedance, or isolate them. Options: an Ioff buffer powered from 3V3_D, or series R large enough to limit the clamp current below the rail's leakage needs. Moving DAC DVDD to the USB side would change R5.1 (🧑).<br>(3) Add the case "USB only, host streaming on all 4" to the analysis. Extend bench B23: 3V3_D < 0.3 V, V_SYS < 0.3 V, RAIL_EN < 0.2 V, LED amber |
| G2B-03 | MAJOR | `power_budget.py:61-68` (USB_SUSPEND_TERMS); R5.3; architecture l.71; B14/B24 | **The suspend current is about 2.96 mA, against the R5.3 limit of 2.5 mA. The script's PASS is wrong.**<br>- The script counts the hub's upstream D+ pull-up, but not the **four bridge D+ 1.5k pull-ups into the hub's downstream 15k pull-downs**: 4 × 3.3/16.5k = **0.80 mA**. The PCM2706C 190 µA suspend spec cannot include them, because one pull-up alone draws 200 µA.<br>- Also missing: the CH334F PSELF internal pull-up into the GND strap, up to 80 µA. And IIN_on of TPS2552/TPS2553 at 59–82k is closer to 0.14–0.15 mA max than to 0.13 mA.<br>- Total: 2.06 + 0.80 + 0.08 + 0.02 ≈ **2.96 mA**. | - PCM2706C DS 7.5: suspend 150/190 µA.<br>- CH334 DS 4.2: IPU 16–80 µA (LED/PSELF/PGANG); downstream 15k pull-downs (DS p.1).<br>- TPS255x DS 6.5: IIN_on 130–150 µA max. | Add the missing terms to the script so it FAILs honestly. Then either:<br>(a) Reduce the current. R52 → 100k saves 0.30 mA. Port power could also be cut in suspend, but CH334F has no SUSP pin, so that would need another signal.<br>(b) If the designer can cite the USB 2.0 suspend rule for a compound device (a hub with embedded functions) that allows more, ask the user to reword R5.3 (🧑).<br>Fix the architecture "≈ 2.2 mA" text and the B14 estimate |
| G2B-04 | MAJOR | `power_budget.py:190-191`; R6.6; B18 | **The 1 ms USB-loss mute is not demonstrated.**<br>- The script times V_BR from 5.25 V to **3.6 V**. But RAIL_EN only falls when SSPND_ANY (≈ bridge VDD − 0.3 V) drops below the U19 VT−, which is well below 3.6 V.<br>- The bridge's regulated VDD follows VBUS down below about 3.5 V, and SSPND stays high until the PCM2706C power-on reset. The DS gives that as VDD 1.6–2.4 V, "equivalent to VBUS exceeding 3-V typical".<br>- With the script's own 80 mA load and 27 µF, reaching 3.0 V takes 0.76 ms and 2.0 V takes 1.10 ms.<br>- Also, the load is not constant: it collapses when the hub (Vlvr 2.6–3.15 V) and the bridges reset, so the tail gets slower.<br>- The 5 ms bus-idle suspend detection is too slow to help. | - PCM2706C DS §9.3.1 (POR); CH334 DS 4.2 Vlvr.<br>- Script line 191: `(5.25 - 3.6)`. | Sense V_USB directly. Example: a second TPS3808 (the same part, already in the BOM) on V_USB at about 4.0 V, with its open-drain RESET wire-ANDed onto AMP_EN. Both outputs are open drain, so no extra logic is needed. Then model that path in the script. Keep B18 as the bench check and update its "0.69 ms" text |
| G2B-05 | MAJOR (🧑) | R5.1 (`requirements.md:50`); `power_budget.py:177`; ADR-008 l.94 | **The PCM2706C VBUS deviation needs the user's re-acceptance, and R5.1 quotes the wrong number.**<br>- R5.1 says "4.351 V vs 4.35 V". That is the V_USB value. The bridge pin sits behind the TPS2552 and gets 4.40 − 0.272 × 0.180 − 0.184 × 0.135 = **4.326 V**.<br>- Typical conditions give about 4.45 V, so the risk is real but small. | `power_budget.py` output: DEVIATION 4.326 V | Ask the user to accept 4.326 V (bench B15, re-run at a 4.326 V pin voltage). Correct the R5.1 text with the user's approval and log it in the change log |
| G2B-06 | MINOR | `make_spec.py:148-150` (HUB_PWREN_N, R52 → 3V3_HUB) | **The bridges may be powered before the hub is configured** (R5.3 "< 100 mA before configuration").<br>- The TPS2552 EN is active low, and its pull-up comes from 3V3_HUB. While 3V3_HUB ramps (after V_USB), EN is below the 0.66 V threshold, so the switch is enabled.<br>- During the CH334 POR (Trpor 5–14 ms), the DS does not say how PWREN# is driven. | - TPS2552 DS: VIL 0.66 V; ton 3 ms; UVLO 2.35 V.<br>- CH334 DS §3.2.1. | Probably benign, because ton is 3 ms and the LDO starts faster. Add a bring-up step: scope V_BR and the VBUS current at attach (B24). If V_BR blips, add an RC delay or a gate that holds EN high. PWREN# is a 3.3 V output, so a pull-up to V_USB is not allowed |
| G2B-07 | MINOR | `make_spec.py:151` (HUB_OVCUR_N) | **OVCUR# relies on the hub's weak internal pull-up.** DS 4.2 lists both an OVCUR# pull-up (IPUOC 8–24 µA) and a pull-down (IPDOC 2–40 µA). The default OC_LEVEL = 0 detector is threshold-based (Fig. 3-1-4 sets the trip with a 12k/15k divider; VIX ±0.2 V). The DS figures say the external pull-up "can be omitted", but a false over-current would cut power to all four bridges (R1.2). | CH334 DS §3.1, Figs. 3-1-1/3-1-3, Table 4.2 (IPUOC, IPDOC, VIX) | Add a 10k pull-up from OVCUR# to 3V3_HUB (Basic C25804). That gives ≥ 2.9 V even with 40 µA of pull-down, and TPS2552 FAULT sinks 1 mA at ≤ 0.18 V. It adds no suspend current |
| G2B-08 | MINOR | `dc_offset.py` "BUF1 worst load 567 ohm … −0.33 dB"; R3.6 | **SRC1 level now depends on the toggles.**<br>- With all three toggles on source 1, the 22R isolation into 567 Ω costs 0.33 dB. With all on their own source, it costs 0.02 dB. So output 1 moves by up to 0.31 dB when outputs 2–4 are switched.<br>- This uses most of the R3.6 ±0.5 dB band, on top of the DAC gain error (G2-10). | Script output; G2-10 disposition | Put the level budget in a script, including tolerance. Consider 10R isolation (check OPA1612 DS §8.4 stability with the on-board trace C) or a larger bleed with RF re-tuned. Not a requirement failure today, because R3.6 is verified by T |
| G2B-09 | MINOR | NOTES.md l.27, 34, 53, 59, 61; ADR-008 l.64; architecture l.71, 79, 83-84; bringup B14/B15/B18 | **Stale rev A text.** NOTES.md says:<br>- "HOST = 1 (500 mA descriptor)" (rev B: HOST = 0).<br>- "CP2 = 0.333·V_USB" (now GND).<br>- "330k/39k on V_USB" (now V_SYS).<br>- "MR … driven by SSPND" (now RAIL_EN from U19).<br>- KT-0603R LED (now XL-A1615OGW).<br>Elsewhere:<br>- ADR-008 l.64 "No bleed resistors are needed" contradicts l.98 (2.2k bleed).<br>- Architecture §5/§6 still describe SENSE = V_USB and say "otherwise unchanged".<br>- B14/B15/B18 quote 1.9 mA, 4.33 V and 0.69 ms. | Files as cited | Update them in the same pass as the fixes. NOTES.md is the pin-fact reference for Phase 3, so its errors would carry into the schematic |
| G2B-10 | MINOR | `make_bom.py:90-92`; `gen_schematic.py:283, 423, 437, 446` | **G3-05 and G3-03 are not fully closed.**<br>- G3-05: the D1/D2 brand is fixed (R+O), but `datasheet_url` is still the LCSC product page. The same goes for the new D4/D5 (BAT54C), Q1–Q3 and Y*, although LCSC serves a PDF for each of them (`pdfUrl` in the product API).<br>- G3-03: test points and holes still get empty Datasheet/Footprint fields in `gen_schematic.py`. | LCSC product API `pdfUrl` for C916424, C20917, C9002 | Use the LCSC PDF URLs. Close G3-03 in Phase 3 v2 as agreed |
| G2B-11 | MINOR | `hw/libs/lcsc/lcsc.pretty/LED-SMD_4P-L1.6-W1.5_XL-A1615OGW.kicad_mod` | The pad order is correct (DS top view 1 TL, 2 BL, 3 TR, 4 BR). The **geometry differs from the DS land pattern**:<br>- Pads are 0.65 × 0.65 at y ±0.42 mm, which leaves a 0.19 mm gap between rows.<br>- The DS recommends 0.45 × 0.65 pads with a 0.30 mm gap (centres ±0.475).<br>- The narrower gap is a bridging risk on a 4-pad 1.6 mm part. | DS p.9 "Recommended Soldering Pattern" | Use the DS pattern. Re-check after G2B-01, which may change the part |
| G2B-12 | NOTE | `make_spec.py:146-147` (Y2 = C9002, CL 20 pF) | The hub crystal load is mismatched. The CH334 has about 16 pF on each pin, so the effective CL is about 8 pF + strays ≈ 11 pF against the crystal's 20 pF. The designer's +80 ppm estimate is plausible for C1 ≈ 5 fF and C0 ≈ 2 pF. With tolerance (±10) and stability (±20) the total stays well inside ±500 ppm (HS upstream). | CH334 DS §6.1; LCSC C9002 (12 MHz, 20 pF, ±10/±20 ppm, 80 Ω) | Acceptable. Optional: a 10 pF crystal such as ABRACON ABM8-272-T3, **C20625731** (LCSC: 10 pF, ±30 ppm, 9 265 in stock; the frequency must be confirmed as 12 MHz on the product page). Bench: measure the hub clock with a low-capacitance probe or via SOF timing |
| G2B-13 | NOTE | ADR-008, K9, R1.2 | **USB topology.**<br>- MTT rests on WCH DS Table 1-1 only. The PCM2706C streams are small (≈ 200 B/ms each), and one TT per port removes the single-TT bottleneck.<br>- The remaining risk is host xHCI bandwidth accounting for split isochronous transactions (seen on some Intel/AMD controllers) and unknown CH334 firmware behaviour.<br>- The hub's own bMaxPower is an [ASSUME] (100 mA). The CH334 85 mA figure is a **typical** value (DS 4.2 gives no maximum), although the BOM, ADR and script call it "max". With FS downstream the DS typical is 25 mA, so the margin is large. | CH334 DS Table 1-1, 4.2 | Before PCB layout, consider a quick prototype: CH334 module + 4 PCM2706C boards, run R1.2/B21 on Windows, macOS and Linux (Intel and AMD xHCI). Read the hub descriptor (bMaxPower, self/bus-powered) with `lsusb -v`. Change "max" to "typ" in the docs |
| G2B-14 | NOTE | `make_spec.py:296-318` (U3 IN2/CP2/OV2/ST to GND) | The TPS2121 DS does not say "connect IN2 to GND". Its single-valid-input behaviour (§9.4) and reverse-current blocking cover IN2 = 0 V. Grounding is acceptable. ADR-008 already allows a single-input eFuse with OVP later | TPS2121 DS §9.4, pin table | None required. Keep B12 (OV window) |
| G2B-15 | NOTE | `check_bom.py` | Two coverage gaps:<br>- The symbol-pin ⊆ footprint-pad check runs only for `U*` refs. D3, SW* and RV* use lcsc symbols that are not checked; I checked D3 and SW by hand.<br>- The "Extended justification" test is `len(notes) ≥ 5`, so it does not prove a reason. On reading, every Extended line has a plausible reason (no Basic equivalent, or a specific IC). | `check_bom.py` lines in `main()` | Extend the symbol check to every lcsc-symbol ref (this is G3-04 in spirit) |
| G2B-16 | NOTE | `dc_offset.py`; `power_budget.py:222-224` | (a) Toggle-off DC offset is 4.75 mV at 25 °C and 5.26 mV over temperature, against ±5 mV. This is the same class as the accepted G2-02 margin.<br>(b) The aux-loss mute uses the **maximum** quiescent load (216 mA), which gives the fastest discharge. With typical Iq it is about 0.35–0.4 ms, still < 1 ms. | Script outputs | Use the minimum load in the script for the conservative case. Measure DC offset at B17 with the toggle in all three positions |
| G2B-17 | NOTE | Architecture l.78 | With rev B, an idle source *n* (no clocks) shares rails and AMP_EN with a playing source. Starting or stopping a stream on source *n* while output *n* is selected may click (PCM5102A clock-detect power-up/down). R4.4 does not cover this case | PCM5102A clock-halt behaviour | Add it to B22 as a recorded observation |

## 6. Disposition of carried findings

| ID | Rev B status | Check |
|---|---|---|
| G3-01 | **Fixed by design for "no host" and for "aux only"** (push-pull U19, R48). **Not robust for "USB, no aux"**: see G2B-02 | §4 |
| G3-02 | **Closed.** `TEST_POINTS` (`make_spec.py:324-327`) now includes CP_OUT, VBUS_J2 and S1–S4_BR_VDD, plus V_BR, 3V3_HUB and SSPND_ANY; the spec builder asserts every TP net exists | Spec regenerated |
| G3-03 | **Open**, Phase 3 item (G2B-10) | `gen_schematic.py` |
| G3-05 | **Partly closed** (brand fixed, datasheet URLs not) (G2B-10) | BOM |
| G2-06 | Replaced by the rev B deviation 4.326 V: **needs the user (G2B-05)** | `power_budget.py` |

## 7. Decisions that need the user (🧑)

1. **G2B-05:** accept the PCM2706C VBUS deviation of 4.326 V (worst-case stack, bench B15), and approve the corrected R5.1 wording.
2. **G2B-03:** if the suspend current cannot be brought under 2.5 mA by design, decide whether R5.3 may be reworded. The designer must first show the USB 2.0 clause that applies to a compound device.
3. **G2B-02:** only if the chosen fix moves PCM5102A DVDD onto the USB side. That changes R5.1 ("USB powers only the hub and bridges") and the USB budget.
4. **G2B-13 (optional):** whether to spend time and money on a hub + 4-bridge prototype before PCB layout to de-risk R1.2.

## 8. Conditions to pass Gate 2 (rev B)

1. **G2B-01** fixed: correct LED polarity/drive in `make_spec.py`, BOM, NOTES and ADR-008. Re-run the §4 state table.
2. **G2B-02** fixed: U19 with a guaranteed Ioff, and the I²S back-power path resolved or proven harmless from the datasheet.
3. **G2B-03** and **G2B-04:** `power_budget.py` corrected so it reflects reality. The design changed (or R5.3 reworded by the user) so that it passes.
4. **G2B-05:** the user's decision recorded in `requirements.md`.
5. Re-run `make_spec.py`, `make_bom.py`, `check_bom.py`, `power_budget.py` and `dc_offset.py`. All must PASS.

The MINOR items (G2B-06 to G2B-11) should be fixed in the same pass. The NOTEs need no action before Phase 3, except G2B-13 if the user chooses to prototype.

## 9. Follow-up review (round 2)

Date: 2026-12-14. Inputs:
- The designer's changes, and the user's decisions in the `requirements.md` change log (G2B-05 accepted, R5.1 corrected, R5.3 suspend limit ≤ 3.0 mA, isolation buffers for G2B-02, no hub prototype).
- The changed `make_spec.py`, `make_bom.py` and `power_budget.py`; NOTES.md, ADR-008, architecture §5/§6 and the bring-up plan.
- Datasheets: XL-B1615OGW (p.3, p.9), Nexperia 74LVC125A (C6059), TI SN74LVC1G17 (C10425), TI TPS3808.

### 9.1 Scripts (re-run by the reviewer)
| Script | Result |
|---|---|
| `make_spec.py` / `make_bom.py` | 233 nets, 1092 pins; 50 BOM lines, 305 parts |
| `check_bom.py` | **PASS**: 26 Extended lines. Warnings unchanged: pot 133 and PCM2706C 195 are under 2× the requirement |
| `power_budget.py` | **PASS**:<br>- USB: 272 mA vs 400 mA.<br>- Suspend: **2.70 mA vs 3.0 mA**, with the bridge pull-ups, PSELF, IIN_on 0.15 mA and the U20 divider now counted.<br>- U20 USB-loss mute: **0.47 ms** at 80 mA. U20 does not trip in normal use (3.69–3.98 V vs 4.351 V).<br>- Aux-loss mute: **0.53 ms** at 50 % of maximum idle.<br>- DEVIATION 4.326 V is marked accepted |
| `dc_offset.py` | **PASS**, unchanged: 4.71 / 4.75 mV at 25 °C |
| LCSC live | **C5349937** XL-B1615OGW, XINGLIGHT, "Diode Configuration = **Common Anode**", 2 380 in stock.<br>**C6059** 74LVC125APW,118, Nexperia, TSSOP-14, 51 090 in stock.<br>**C10425** SN74LVC1G17DCKR, **TI**, SC-70-5, 32 645 in stock.<br>All match the BOM |

### 9.2 Disposition
| ID | Status | Reviewer check |
|---|---|---|
| G2B-01 | **Closed** | - **DS p.9 circuit:** pin 2 is marked "+", and the anodes of all three chips join at pin 2. Cathodes: 1 = O, 4 = G, 3 = W. I rendered and zoomed the page myself.<br>- **lcsc symbol `XL-B1615OGW`:** the triangle bases sit on the rail to pin 2 (x = +5.08), and the bars face pins 1, 3 and 4 ✓.<br>- **Spec:** D3.2 on V_USB, LED_O_K = D3.1, LED_G_K = D3.4, D3.3 NC ✓.<br>- **Footprint `LED_XINGLIGHT_XL-B1615OGW_1.6x1.5mm`:** pad 1 (−0.625, −0.475) top-left, 2 bottom-left, 4 top-right, 3 bottom-right. This matches the DS top view (①TL, ②BL, ④TR, ③BR). Pads are 0.45 × 0.65 at 1.25 mm horizontal and 0.95 mm vertical centre-to-centre, which is the DS recommended pattern ✓ (also closes G2B-11). The silk dot is at pin 1.<br>- **Residual:** the numbered DS view is assumed to be the top view (the polarity triangle is beside ①/②). Confirm rotation and pin 1 in the JLC placement preview, as for G2-16.<br>- **Drive:** green (4.35 − 3.1)/4.7k ≥ 0.27 mA worst case is dim but on; orange ≈ 2–3 mA. VR 5 V (DS p.3) is no longer stressed |
| G2B-02 | **Closed by design** | - **74LVC125A:** pinout 1/4/10/13 OE#, A 2/5/9/12, Y 3/6/8/11, GND 7, VCC 14. The spec maps LRCK 2→3, BCK 5→6, SCK 9→8, DATA 12→11; OE# to GND; VCC = 3V3_D with 100 nF ✓. Nexperia DS: "fully specified for partial power down applications using IOFF", **IOFF ±10 µA max at VCC = 0 V**, inputs tolerant to 5.5 V ✓.<br>- **U19:** now a genuine TI part. DS: "Ioff Supports Partial-Power-Down Mode Operation". VT− is 0.89–1.2 V at VCC = 3 V ✓.<br>- **Bench B23** now checks 3V3_D < 0.3 V, V_SYS < 0.3 V and amber with all 4 streaming ✓. This matters because Q3 (Vth min ≈ 0.65 V) is the most sensitive node: 16 × 10 µA worst-case IOFF is only safe if little of it reaches 3V3_D. The typical figure is 0.1 µA per pin |
| G2B-03 | **Closed (user deviation R5.3 ≤ 3.0 mA)** | The terms are complete except one small item (G2B-21). R52 is now 100k |
| G2B-04 | **Closed by design** | - **U20 wiring:** VDD = 3V3_D, MR in 3V3_D, CT = R56 100k to VDD, SENSE = R54 330k / R55 39k from V_USB, RESET on AMP_EN (wired-AND with U15), GND/EP ✓. The trip no longer depends on the bridge POR.<br>- The 0.47 ms result depends on the 80 mA minimum-load assumption. The discharge needs ≥ ≈ 36 mA to stay under 1 ms (28 µF × 1.27 V / 1 ms). Keep B18 and measure idle (not streaming) bridge current there |
| G2B-05 | **Closed (user)** | R5.1 now states 4.326 V, with a change-log entry ✓. B15 is updated to 4.326 V at the V_BR pins ✓ |
| G2B-06 | **Closed → bench** | New B27 ✓ |
| G2B-07 | **Closed** | R53 10k from OVCUR# to 3V3_HUB ✓ |
| G2B-08 | **Deferred (accepted)** | Verified by T (R3.6). No objection |
| G2B-09 | **Mostly closed** | NOTES.md, ADR-008 (LED, U20, bleed), the bring-up plan and architecture §5 are corrected. Residuals in G2B-19 |
| G2B-10 | **Closed** | Every non-resistor line now has a PDF datasheet URL. Commodity resistors keep the LCSC product page, which was accepted in G3-05. G3-03 remains a Phase 3 item |
| G2B-11 | **Closed** | See G2B-01 |
| G2B-12, G2B-15 | **Deferred (accepted)** | NOTEs only |
| G2B-13 | **Closed (user: no prototype)** | "typ" is fixed in the script and in architecture §5. Residual in G2B-19. R1.2 risk is carried to B21 |
| G2B-14, G2B-17 | Closed / bench | B26 added for G2B-17 ✓ |
| G2B-16 | **Closed** | Aux-loss mute is now 0.53 ms at 50 % of maximum idle. B17 covers all 3 toggle positions ✓ |

### 9.3 New back-power and side-effect checks
| Path | Verdict |
|---|---|
| U20 SENSE with VDD = 0 (aux absent, USB present) | **OK.** TPS3808 abs max VSENSE is −0.3…7 V, independent of VDD (DS 6.1). With 5.25 V on V_USB, the divider holds SENSE at about 0.55 V. To forward-bias any internal diode into VDD the pin would need ≈ 0.6 V, but the 39k bottom resistor already sinks ≈ 15 µA at 0.6 V, while R54 can only supply ≈ 14 µA. So no measurable current can reach 3V3_D |
| U20 RESET with VDD = 0 | OK. AMP_EN's pull-up (3V3_A) is also off in that state |
| Buffer Y outputs → 22R → DAC | OK. The buffer and the DAC DVDD are both on 3V3_D, so this is the same domain |
| Bridge outputs → buffer A inputs, buffer VCC = 0 (USB only) | OK by IOFF (above) |
| **Buffer A inputs floating, VCC = 3V3_D on, bridge unpowered (aux only)** | **Acceptable without pull-downs. Bench-check it.**<br>- An unpowered PCM2706C output pin is clamped by its own ESD diodes: to its VDD rail, which sits at 0 V (V_BR is discharged by the TPS2552 output discharge, and the bridge VDD node is loaded through the D+ 1.5k into the hub's 15k), and to GND. So the A input is held between about −0.5 V and +0.5 V. That is below the 74LVC125A VIL (0.8 V), so the input reads as a defined low with negligible ΔICC.<br>- Leakage and noise cannot lift it above the upper clamp.<br>- I advise against adding pull-downs: they would load the bridge outputs in suspend (up to 16 × 33 µA at 100k) and eat the 0.3 mA suspend margin.<br>- Confirm on the bench in B13: aux current and buffer outputs quiet (G2B-20) |
| SSPND_ANY → R47 → U19 (aux off) | OK. TI Ioff |
| R53 OVCUR# pull-up | Adds the OVCUR# internal pull-down current (≤ 40 µA, CH334 DS 4.2 IPDOC) continuously, including suspend (G2B-21) |

### 9.4 New findings (round 2)
| ID | Sev | Location | Finding | Evidence | Required action |
|---|---|---|---|---|---|
| G2B-18 | NOTE | D3 footprint | The polarity (pin 1 = orange K, top-left) relies on the DS numbered outline view being the top view. The DS bottom view carries an unnumbered "T" mark | XL-B1615OGW DS p.9 | Confirm rotation and pin 1 in the JLC placement preview before ordering (with G2-16/G3-10) |
| G2B-19 | MINOR | `ADR-008:93`, `docs/power_budget.md:27`, `architecture.md` §6 steps 1–3 | **Leftover stale text:**<br>- ADR-008 l.93 and `power_budget.md` l.27 still say "85 mA **max**".<br>- Architecture §6 steps 1–3 still describe rev A ("eFuse soft-starts V_SYS", "MR = SSPND, SENSE = V_USB"). A mapping sentence in §5 tells the reader how to translate, but the steps themselves are wrong as written | Files as cited | Fix "max" → "typ". Rewrite §6 steps 1–3 for rev B. This is the sequence Phase 3 will implement, so it should be readable as written |
| G2B-20 | NOTE | Bring-up B13 | The aux-only state now has 16 buffer inputs tied to unpowered bridges (§9.3) | — | Add to B13: aux current < 50 mA, and no activity on S*_I2S_* (scope) with USB absent |
| G2B-21 | NOTE | `power_budget.py` USB_SUSPEND_TERMS | R53 (10k to 3V3_HUB) carries the OVCUR# internal pull-down current, up to 40 µA, and this term is missing. The total becomes ≈ 2.74 mA, still under 3.0 mA | CH334 DS 4.2 IPDOC 2/5/40 µA | Add the term |

### 9.5 Verdict (round 2)

**PASS: no open BLOCKER or MAJOR.**
- G2B-01 to G2B-05 are closed: G2B-01, G2B-02 and G2B-04 by design changes I verified against the datasheets; G2B-03 and G2B-05 by the user's recorded decisions plus corrected analysis.
- All five scripts pass.
- I found no new back-power path. The floating buffer inputs in the aux-only state are bounded below VIL by the unpowered bridge's clamps, so they are acceptable without pull-downs.

**Carried into Phase 3:**
- **G2B-19 (MINOR):** stale text.
- **Notes:** G2B-18 (LED rotation in the JLC preview), G2B-20 (B13 addition), G2B-21 (suspend term).
- **Deferred items accepted by the user/designer:** G2B-08, G2B-12, G2B-15 and G3-03.
- **Bench checks that close analysis assumptions:** B14, B15, B18 (minimum load ≥ 36 mA), B23 and B27.
