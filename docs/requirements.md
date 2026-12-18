# ML-HPA4 — Requirements & acceptance criteria

Changes need the user's approval and are logged at the bottom.
**Interpretation (confirmed in brief):** "4-channel" = four independent **stereo** headphone outputs.
**Rev B (user, 2026-12-14, ADR-008):**
- The board contains **four USB audio devices**, called sources 1–4, behind an on-board hub.
- Output 1 always plays source 1.
- Output *n* (n = 2–4) plays source 1 or source *n*, selected with a front-panel toggle.

Verification methods: **A** = analysis/calculation script, **I** = inspection (files, renders, BOM), **T** = bench test on the built unit (see `docs/bringup_test_plan.md`), **S** = automated script check.

All Gate 1 decisions are applied (2026-12-14). **Rev B (ADR-008) re-approved at Gate 1 on 2026-12-14.**

## R1 Host interface
| ID | Requirement | Acceptance criterion | Verify |
|---|---|---|---|
| R1.1 | USB-C receptacle, USB 2.0 | USB-C 16-pin (USB 2.0) receptacle; D+/D− of both orientations joined; CC1/CC2 each with its own 5.1 kΩ ±1 % to GND | I |
| R1.2 | Driverless USB Audio Class | Enumerates as a USB 2.0 hub with **four USB Audio devices**. Each plays audio with **no driver install** on Windows 10+, macOS 12+, and Linux (ALSA snd-usb-audio). **All four play simultaneously**: 48 kHz streams on all four for 10 min with no dropouts and no "insufficient bandwidth/power" errors (rev B) | T |
| R1.3 | No custom firmware | No firmware is written for this project: fixed-function hub + 4 × PCM2706C bridges (ADR-001, ADR-008) | I |

## R2 Audio format
| ID | Requirement | Acceptance criterion | Verify |
|---|---|---|---|
| R2.1 | ≥ 24-bit/96 kHz (UAC2) target; 16/48 (UAC1) only with user approval | Host shows a USB Audio Class 1 device, 16-bit, 32/44.1/48 kHz (**UAC1 fallback approved by the user at Gate 1**, ADR-001) | T |
| R2.2 | One stereo DAC per source, I²S from its bridge | Four stereo DAC ICs, one per source. Each bridge→DAC link is I²S only (BCK, LRCK, DATA, optional SCK) (rev B) | I |

## R3 Outputs, volume, load
| ID | Requirement | Acceptance criterion | Verify |
|---|---|---|---|
| R3.1 | 4 × stereo outputs, 6.35 mm TRS | 4 PCB-mount 6.35 mm stereo jacks on the front panel; **no** parallel 3.5 mm jacks (Gate 1) | I |
| R3.2 | Independent volume per output | One dual-gang log ("A" taper) pot per output, shaft through the front panel; turning one pot changes its own output by < 0.1 dB | I, T |
| R3.3 | Loads 16–300 Ω | Specs below met into 32 Ω and 300 Ω. Into 16 Ω: stable and undistorted up to the power budget (see R6.4) | T |
| R3.4 | Output impedance < 1 Ω | Z_out < 1 Ω, 20 Hz–20 kHz (measured: 1 kHz, 300 Ω vs open load) | T |
| R3.5 | Stable with all 4 outputs loaded | No oscillation (scope, 10 MHz BW) with all 8 channels driving 32 Ω ‖ 470 pF at max volume, 1 kHz −3 dBFS | T |
| R3.7 | Source select (rev B) | Outputs 2–4 each have a front-panel DPDT **On-Off-On** toggle: **source 1** / **off** (centre: output muted) / **its own source** (output *n* ↔ source *n*). It switches L and R together. Output 1 is fixed to source 1. The toggle acts before the volume pot (user, 2026-12-14: the only right-angle DPDT at LCSC is On-Off-On) | I, T |
| R3.6 | Max output level | 1.0 Vrms ±0.5 dB at 0 dBFS with the volume fully up (Gate 1, ADR-005) | A, T |

## R4 Performance (measured at the jack, A-weighting where stated)
| ID | Requirement | Acceptance criterion | Verify |
|---|---|---|---|
| R4.1 | THD+N | < 0.01 % at 1 mW into 32 Ω (0.179 Vrms), 1 kHz, 20 Hz–20 kHz BW | T |
| R4.2 | SNR | > 100 dB(A), referred to max output (R3.6), digital silence, volume fully up | T |
| R4.3 | Crosstalk L↔R, between outputs and between sources | < −70 dB at 1 kHz, 32 Ω loads, measured at the jack contacts. This includes leakage of source *m* into an output set to another source (rev B) | T |
| R4.4 | No audible pop | Peak transient at a 32 Ω load < 10 mV on: USB plug-in, unplug, aux plug-in/unplug, host sleep/wake, headphone plug-in at any volume, **flipping a source toggle with both sources silent** (rev B) | T |
| R4.5 | Frequency response | 20 Hz–20 kHz within ±0.5 dB (derived requirement) | T |

## R5 Power
| ID | Requirement | Acceptance criterion | Verify |
|---|---|---|---|
| R5.1 | Power sources (rev B) | **USB VBUS (4.40–5.25 V) powers only the hub and the four bridges.** Audio output **requires** the rear "5V DC" input (R5.5). Without it the host still sees the four devices, but the outputs stay muted. USB-only operation is dropped (user, 2026-12-14, ADR-008). PCM2706C VBUS worst case at a 4.40 V port is **4.326 V vs 4.35 V minimum**, a deviation accepted by the user on 2026-12-14 (G2B-05). It stacks ferrite + eFuse + TPS2552 at max RDS(on); typical is ≈ 4.45 V. Bench B15 | A, T |
| R5.2 | CC sink | 5.1 kΩ on each of CC1 and CC2 (Rd) | I |
| R5.3 | Power budget fits the port (rev B) | USB current (hub + 4 bridges) < eFuse minimum trip. eFuse maximum trip ≤ 500 mA including RILIM tolerance. Each bridge declares ≤ 100 mA (bus-powered hub ports), and the host-visible total is ≤ 500 mA. < 100 mA before configuration: the bridges are powered by the hub's port power. USB suspend current ≤ 3.0 mA. This deviates from the USB 2.0 figure of 2.5 mA (user, 2026-12-14, G2B-03): the 4 bridges' mandatory D+ pull-ups alone draw 0.8 mA. Bench B14. Aux side: worst case (4 outputs, both channels, 32 Ω, 0 dBFS sine, max volume) < aux current-limit minimum. Not intended to sit behind a 100 mA bus-powered external hub | A (`scripts/power_budget.py` PASS), T |
| R5.4 | Current limit + soft-start | eFuse/load switch with set current limit, soft-start, reverse-current blocking | I, T |
| R5.5 | Aux power input (rev B: required) | Second rear USB-C, power-only (5 V, ≥ 2 A adapter). It is the **only** supply of the DACs, buffers and drivers, with over-voltage cut-off ≈ 5.6 V and current limit ≤ 2 A. USB current stays ≤ 500 mA in every state (ADR-007, ADR-008) | I, T |

## R6 Rails & protection
| ID | Requirement | Acceptance criterion | Verify |
|---|---|---|---|
| R6.1 | Low-noise bipolar rails for the drivers | ±4 V class rails from LDO (+) and a regulated charge pump (−); noise < 20 µVrms (10 Hz–100 kHz) per datasheets | A, T |
| R6.2 | Analog/digital supply separation | Separate LDOs for DAC analog (AVDD/CPVDD) and digital (DVDD); the bridge has its own supply path | I |
| R6.3 | USB ESD + VBUS filtering | TVS/ESD array on D+/D− and VBUS; ferrite + bulk capacitance on VBUS | I |
| R6.4 | Reverse/over-current | eFuse current limit ≤ 500 mA; reverse-current blocking | I, T |
| R6.5 | Output short-circuit tolerant | A direct short on any output, at any volume, for 60 s causes no damage. Normal operation resumes once the short is removed | T |
| R6.6 | DC offset / muting | Output DC offset < ±5 mV; outputs muted until aux is present, the rails are good and ≈ 300 ms have passed since a bridge left suspend (any SSPND high; USB link active — Gate 2: "configured" cannot be detected). The rail enable has a guaranteed logic low with no host or no aux (Gate 3 G3-01). Muted within 1 ms when USB VBUS or aux drops (rev B) | A (`scripts/dc_offset.py`), T |

## R7 UI & mechanics
| ID | Requirement | Acceptance criterion | Verify |
|---|---|---|---|
| R7.1 | Status LED (rev B) | One two-colour LED: **green** = USB link active and outputs enabled; **amber** = USB link active but no "5V DC" (outputs muted); **off** = no host or suspended | I, T |
| R7.2 | Panels | Front: device name "ML-HPA4" (user 2026-12-18), 4 jacks + 4 knobs labelled 1–4, plus 3 source toggles on outputs 2–4, labelled "1 OFF 2", "1 OFF 3", "1 OFF 4" (lever positions; user 2026-12-15, Gate 6 N1). No master volume (Gate 1). Rear: USB-C "USB" + USB-C "5V DC" | I |
| R7.3 | Enclosure | ≈ 160 × 100 × 65 mm outside (was 80; user 2026-12-15); each part fits a 220 × 220 mm bed; PETG; M3 heat-set inserts; vents; rubber-foot recesses; debossed labels (user 2026-12-15, Gate 6 N9: was "embossed") | I, S (`mech/fit_check.py`) |

## R8 Components & PCB
| ID | Requirement | Acceptance criterion | Verify |
|---|---|---|---|
| R8.1 | Sourcing | Every part has a verified LCSC number, in stock ≥ 5× needed quantity, assemblable by JLCPCB; Basic/Preferred preferred; each Extended part justified | S (`scripts/check_bom.py`) |
| R8.2 | Mostly SMD | Through-hole only for jacks, pots and the panel source toggles (user 2026-12-15, final audit F-03), and only if no SMD option fits; the 2 GND test loops TP40/TP41 are THT by intent; passives ≥ 0603 (0402 only if unavoidable) | I |
| R8.3 | PCB | 4 layers, JLCPCB standard stackup; USB D+/D− 90 Ω ±10 % differential, geometry from that stackup. **Deviation accepted (user, 2026-12-15, G4-02):** the ≈ 9.5 mm upstream breakout J1 → U1 (USBLC6 flow-through) → U16 cannot be coupled; ≈ 8.3 mm at ≈ 100–101.5 Ω (+13 %), ≈ 51 ps, reflection ≤ 6 % | I, A |

## Change log
- 2026-12-18 — **Branding (user):** the device is renamed HPA-4 → **ML-HPA4** (R7.2 front panel). PCB bottom silkscreen: open source hardware logo, "Marlon Ladino", device name and date. Electrical design unchanged.
- 2026-12-15 — **Gate 7 (user):** R8.2 also allows the 3 through-hole panel toggles and the 2 GND test loops (final audit F-03). Final approval given; release tagged `hpa4-revB`.
- 2026-12-15 — **Gate 6 N9 (user):** R7.3 labels are debossed into the plate face (prints face-down on the bed), not embossed.
- 2026-12-15 — **Phase 6 (user):** R7.3 enclosure height 80 → 65 mm (taken off the top; `mech/interface.yaml` rev 5). R7.2 toggle legend "1 OFF n" (Gate 6 N1).
- 2026-12-14 — **Rev B (user decision, ADR-008, Gate 1 re-approved):**
  - Four USB audio sources behind an on-board hub; outputs 2–4 get source-select toggles (R1.2, R1.3, R2.2, new R3.7, R4.3, R4.4, R7.2).
  - Aux 5 V is required for audio, and USB powers only the hub and bridges (R5.1, R5.3, R5.5, R6.6).
  - R7.1: two-colour LED, green = enabled, amber = no 5V DC (user, Gate 1).
- 2026-12-14 — **Phase 2 v2 (user):** R3.7 toggles are On-Off-On, with the centre position muting the output.
- 2026-12-14 — **Phase 2 v2 (user):** accepted deviation: PCM2706C VBUS worst case 4.326 V vs 4.35 V min (4.40 V port, ferrite + TPS2553 + TPS2552 at max RDS(on)), same class as G2-06. Verified on the bench in B15.
- 2026-12-14 — **Gate 2 rev B response (user):** R5.1 text corrected to the 4.326 V bridge-pin value (G2B-05). R5.3 suspend limit changed from < 2.5 mA to ≤ 3.0 mA (G2B-03). The I²S back-power fix uses isolation buffers, so R5.1 itself is unchanged (G2B-02). No hub prototype before layout (G2B-13).
  - The rev A Gate 2 deviations G2-06 and R5.3 (pre-configuration idle) are replaced by the new R5.1/R5.3.
- 2026-12-14 — initial expansion (no requirement changed).
- 2026-12-14 — **Gate 2 (user):** G2-06 accepted: R5.1 carries a documented deviation (PCM2706C VBUS 4.333 V vs 4.35 V min in the stacked worst case; bench B15).
- 2026-12-14 — **Gate 2 (user):** R5.3, R6.6, R7.1 reworded. The PCM2706C SSPND pin flags USB suspend, not configuration (DS §9.3.10), so "configured" is replaced by "USB link active"; the idle current after bus reset but before configuration is an accepted deviation. R5.3 also gains the RILIM-tolerance and suspend-current (< 2.5 mA) criteria.
- 2026-12-14 — **Gate 1 (user):** UAC1 PCM2706C fallback approved (R2.1); max output 1.0 Vrms (R3.6); no 3.5 mm jacks (R3.1); no master volume; aux 5 V input added (R5.5).
- 2026-12-15 — **Gate 4 (user):** R8.3 deviation accepted for the upstream USB breakout (G4-02, `docs/reviews/gate4.md` round 2): electrically ≈ 51 ps long, reflection ≤ 6 %, no measurable risk at 480 Mbit/s. The downstream hub pairs remain coupled 90 Ω.
