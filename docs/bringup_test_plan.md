# ML-HPA4 rev B: bring-up and test plan (Phase 7)

_systems-architect, 2026-12-15. Board `hw/hpa4.kicad_pcb` (rev B, ADR-008). Supersedes the Phase 1–3 item list; every B1–B27 item is kept and mapped into the procedure (index in §9)._

This plan covers the checks that analysis and scripts cannot make. Run it on the first assembled unit, in order. Do not skip a hold point (**HOLD**): if a check fails there, stop and debug before powering further.

**Sources used for expected values.** Every number is tagged with its source:
- `[PB]`: `scripts/power_budget.py` / `docs/power_budget.md` (rev B, PASS).
- `[DCO]`: `scripts/dc_offset.py`.
- `[NS]`: `design/netlist_spec.yaml` (nets, resistor values).
- `[NOTES]`: `parts/datasheets/NOTES.md`.
- `[DS:part §]`: manufacturer datasheet. The ones read for this plan are TPS7A20 SBVS338H, LM27761 SNVSA85D, TPS2553 SLVS841G, TPS2121 SLVSEA3F and PCM2706C SBFS036B.
- `[R…]`: `docs/requirements.md`.
- `[ON]`: `out/fab/ORDER_NOTES.md`.
- `[MR]`: `mech/README.md`.
- `[ARCH]`: `docs/architecture.md`.

Where no source gives a value, the plan says **record** and sets no limit.

**Board coordinates.** X, Y are in mm from the board front-left corner (KiCad aux origin 100, 200; Y points toward the rear panel), as in the CPL and `mech/interface.yaml`. All test points are 1.5 mm top-side pads, except TP40/TP41, which are Ø2.5 mm GND loops.

---

## 0. Equipment

| Item | Requirement | Used in |
|---|---|---|
| Bench supply, 2 channels | 0–6.5 V, adjustable current limit with 1 mA resolution, remote sense, ≥ 2.5 A on one channel | §2, §7 |
| 2 × USB-C breakout, power-only | VBUS + GND to banana, CC left open (the board has its own 5.1 kΩ Rd) | J2 aux feed |
| USB-C data pass-through breakout with VBUS cut | Host D+/D− and GND pass through; board VBUS from the bench supply | B3, B15, B24, B27 (USB current and V_BR set-up) |
| USB-C inline power meter (USB 2.0 data) | mA resolution | quick checks, B21 |
| DMM, 2 × | 4½ digit, 10 µA range; diode test | §1, §3 |
| Oscilloscope | ≥ 100 MHz, 4 channels, single-shot, BW limit 10 MHz / 20 MHz, FFT; current probe or 0.1 Ω shunt + diff probe | §4, B6, B8, B9, B18, B27 |
| Audio interface (loopback ADC/DAC) | Line input accepts ≥ 1.0 Vrms (+2.2 dBu) without clipping; balanced or differential input; own loopback THD+N ≤ −90 dB at 0.18 Vrms; A-weighted noise floor ≤ 3 µV at the input range used. Reason: ≥ 10 dB below the R4.1 (−80 dB) and R4.2 (10 µV(A) re 1 Vrms) limits | §6 |
| Software | REW (or ARTA), each OS's audio tools (§5), `lsusb`/`aplay` on Linux | §5, §6 |
| Dummy loads | 8 × 32 Ω (1 %, ≥ 0.25 W; 1.0 Vrms → 31 mW), 8 × 16 Ω (≥ 0.25 W), 2 × 300 Ω, 8 × 470 pF C0G. Fitted to 6.35 mm TRS plugs, wired at the plug contacts | §6, §7 |
| TRS break-out | 6.35 mm TRS plug to separate T/R/S wires, to measure **at the jack contacts** (R4.3) | §6 |
| Electronic load | ≥ 3 A, CC mode, ramp | §7 eFuse/ILM |
| Thermocouples | 6 × type K with tape, plus a meter or logger | B10 |
| Host PCs | Windows 10+, macOS 12+, Linux with snd-usb-audio (R1.2) | §5 |
| Misc. | Magnifier or microscope, 0.3 mm feeler gauge [ON §4], 2.5 mm jack trim gauge, ESD mat | §1 |

**Ground-loop rule.** The ML-HPA4 sleeve is board GND, which is tied to the host USB ground. If the interface input is single-ended and its own host is mains-grounded, use a battery-powered laptop or the same PC for both. Otherwise the measured noise and crosstalk include loop hum.

**Interface reference.** Before the board tests, record the interface's own loopback (its output to its input) at 0.179 Vrms and 1.0 Vrms (THD+N, A-weighted noise, frequency response). Each board result is valid only if it is ≥ 10 dB away from this floor.

---

## 1. Inspection and continuity before power (no supply connected)

### 1.1 Visual (PCBA as received)
| Step | Check | Pass | Source |
|---|---|---|---|
| 1.1.1 | Pin 1 and orientation of every IC; LED D3; TVS D1/D2 (cathode = pad 1 toward VBUS); BAT54C D4/D5 | All match the assembly drawing and `rotation_verify.md` | [ON §3, §5] |
| 1.1.2 | Specific JLC rotation risks: **D3** (nearly square LED), **U1** (USBLC6 per-part exception), **J1/J2** (centre shift) | Correct | [ON §5] |
| 1.1.3 | Solder at the 0.5 mm-pitch QFN/VQFN/VSON/WSON and on the exposed pads (U3, U5, U16, U501–U801) | No bridges; EP joints visible at the edge | [ON §2] |
| 1.1.4 | Test points TP1–TP41 are bare and solderable; no part was placed on them | Bare | [ON §3] |

### 1.2 Hand assembly (do it in this order) [ON §4, MR assembly 1–2]
| Step | Check | Pass |
|---|---|---|
| 1.2.1 | Jacks J501–J801: R/S pins cut to 2.1 mm before insertion and soldered with the front plate or a jig fitted | R/S lead ends 0.5 ± 0.1 mm below the board bottom; no joint stands higher than the cut end |
| 1.2.2 | Toggles SW601–SW801 soldered with the same panel alignment | Bushings line up with the panel holes |
| 1.2.3 | One 1.0 mm FR4 spacer per pot on the bottom side | Seated flat over the pot pin field |
| 1.2.4 | Pots RV501–RV801 fitted from the bottom through the spacer and soldered on top | Fillet visible on every pin (protrusion 0.9 mm nominal, 0.64 mm worst case) |
| 1.2.5 | Gap between the pot frame and the jack R/S joints | ≥ 0.3 mm with a feeler gauge (one sample); no bridge to spacer or pot frame |

### 1.3 Resistance to GND on each rail (DMM, red on the rail, black on TP40/TP41)
Wait about 10 s for the capacitors to charge, then read. The "designed path" column lists the only resistive paths to GND on that net, from the netlist. Everything else on the net is an IC or a capacitor, so the reading is IC-dependent: **record** it, and compare it with the same rail on the next unit and across the four identical sources.

**FAIL if any rail reads < 100 Ω.** Reason: the lowest designed resistive path on any rail is about 17 kΩ, so a reading below 100 Ω is a short or a reversed part.

| TP | Net | Designed resistive path to GND [NS] | Reading |
|---|---|---|---|
| TP1 | VBUS_J1 | none (D1 TVS, U1 clamp) | record |
| TP2 | VBUS_F | none (R16 10k goes to the open-drain FAULT) | record |
| TP3 | V_USB | R54 330k + R55 39k = 369 kΩ; D3 LED | record |
| TP5 | 3V3_HUB | none (R52/R53 pull-ups to open-drain/IC pins) | record |
| TP6 | V_BR | none | record |
| TP7 | VBUS_J2 | none (D2 TVS) | record |
| TP8 | V_AUX | R22 15k + R19 10k ‖ R24 43k + R21 10k ≈ 17.0 kΩ | ≈ 17 kΩ or less |
| TP9 | V_SYS | R29 330k + R30 39k = 369 kΩ | record |
| TP10 | V_POS | none | record |
| TP11 | V_NEG (COM lead on GND; reverse the leads as well) | R26 220k + R27 100k = 320 kΩ | record |
| TP12 | CP_OUT | none | record |
| TP13 | 3V3_D | none (R28/R56 go to CT pins) | record |
| TP14 | 3V3_A | none (R18 goes to open-drain AMP_EN) | record |
| TP20–TP23 | S1…S4_BR_VDD | none (1.5k pull-ups go to D+/DT) | record ×4, match within the group |

| Step | Check | Pass | Source |
|---|---|---|---|
| 1.3.2 | Rail-to-rail: V_POS↔V_NEG, V_SYS↔V_USB, V_USB↔V_BR, 3V3_D↔3V3_A | No reading < 100 Ω (no rails are designed to be joined) | [NS] |
| 1.3.3 | CC pins with the USB-C breakout: J1 CC1, CC2 and J2 CC1, CC2 to GND | 5.1 kΩ ±1 % each | R1.1, R5.2, [NS] R1–R4 |
| 1.3.4 | Jack sleeve (each J501–J801 S) to TP40 | < 1 Ω | [ARCH §4] |
| 1.3.5 | Jack T and R to GND, with the pot at minimum and at maximum | Not a short (OPA1622 output plus the 1.0 k feedback network); record | [NS] |

**HOLD:** all of §1 passes.

---

## 2. First power-up (current-limited)

Use one bench channel for each input. Measure current on the supply and voltage at the TPs. Ramp each supply slowly (about 5 s from 0 to 5 V) while watching the current. If the supply goes into current limit at any step, turn it off and debug.

### 2.1 Aux only, USB disconnected (B13)
| Step | Set-up | Expected | Source |
|---|---|---|---|
| 2.1.1 | Aux supply 1.0 V, limit 20 mA, into J2 | Current near zero; **record**. The TPS2121 is below its PR1 valid threshold (2.5 V) | [NS] MUX_PR1 |
| 2.1.2 | Ramp to 5.00 V, limit 100 mA | **Aux current < 50 mA** | B13 |
| 2.1.3 | TP7 / TP8 / TP9 | TP9 V_SYS ≈ TP8 − I × 0.145 Ω (ferrite 45 mΩ + TPS2121 RON 100 mΩ max) | [PB] R_AUX_PATH |
| 2.1.4 | TP13 3V3_D | 3.25–3.35 V (U6 EN = IN, always on with aux) | [DS:TPS7A20 §5.5] ±1.5 % |
| 2.1.5 | TP15 RAIL_EN, TP10 V_POS, TP11 V_NEG, TP14 3V3_A, TP17 AMP_EN | RAIL_EN < 0.2 V; rails and AMP_EN < 0.3 V; LED D3 off | B13, B23, G3-01 |
| 2.1.6 | TP1 VBUS_J1, TP3 V_USB, TP6 V_BR | < 0.3 V: aux never back-feeds the USB domain | [ARCH §6] ("bridges are never fed from aux") |
| 2.1.7 | I²S TP24–TP39 (scope, 4 at a time) | Quiet, < 0.8 V (74LVC125A inputs held by the unpowered bridges) | B13, G2B-20 |

### 2.2 USB power without a host (aux off, then on)
Feed J1 from the second channel through the VBUS-cut breakout with **no host connected**: 5.00 V, limit 150 mA.
| Step | Expected | Source |
|---|---|---|
| 2.2.1 | USB current < 100 mA; **record** (the hub is powered, but the bridges stay off) | R5.3, [PB] "attach → configuration: hub only, 85 mA typ" |
| 2.2.2 | TP2 VBUS_F within 12 mV of TP1, and TP3 V_USB within 37 mV of TP2, at 272 mA (scale with the measured current) | [PB] FB1 45 mΩ, TPS2553 135 mΩ max |
| 2.2.3 | TP4 EFUSE_FAULT ≈ TP2 (high = no fault) | [NS] R16 pull-up to VBUS_F |
| 2.2.4 | TP5 3V3_HUB 3.25–3.35 V | [DS:TPS7A20 §5.5] |
| 2.2.5 | TP6 V_BR < 0.3 V: the hub is not configured, so PWREN# stays high (R52 100k pull-up) | [NS] HUB_PWREN_N, G2B-06 |
| 2.2.6 | TP18 HUB_OVCUR_N ≥ 2.9 V | [NS] G2B-07 |
| 2.2.7 | TP19 SUP2_SENSE = TP3 × 39/369 (0.528 V at 5.00 V) | [NS] R54/R55 |
| 2.2.8 | Aux off: TP9 V_SYS and TP13 3V3_D < 0.3 V (USB never feeds the aux domain) | B23 |
| 2.2.9 | Aux on (5.00 V, limit 100 mA): aux current unchanged from 2.1.2; RAIL_EN still < 0.2 V | B13 |

### 2.3 USB with a host (B27, B23, B24, B3)
Connect the host through the data pass-through breakout. VBUS still comes from the bench: 5.00 V, limit **350 mA**. That is above the 272 mA estimate and below the 400 mA eFuse minimum trip [PB], so a fault shows on the bench first.
| Step | Set-up | Expected | Source |
|---|---|---|---|
| 2.3.1 (**B27**) | Scope: CH1 TP6 V_BR, CH2 USB current, CH3 PWREN# (U18 pin 3 / R52 pad 2: **no TP**), trigger on attach | V_BR stays off until the hub asserts PWREN#; current < 100 mA until configuration. **Soft-start (R5.4, final audit F-14):** record the CH2 attach current peak and its duration, and the V_USB (TP3) rise time; the inrush must not trip the host port (no "power surge" message, port stays enabled) | R5.3, R5.4, G2B-06 |
| 2.3.2 (**B3**, **B24**) | Read the current before configuration (just after attach) and after enumeration | < 100 mA before configuration. Between bus reset and configuration: **record** (accepted R5.3 deviation) | R5.3 |
| 2.3.3 | TP6 V_BR after configuration | ≈ TP3 − I_bridges × 0.135 Ω (I_bridges ≤ 184 mA) | [PB] TPS2552 135 mΩ max |
| 2.3.4 | TP20–TP23 S1…S4_BR_VDD | 3.2–3.5 V | [DS:PCM2706C §7.6] internal supply, bus-powered |
| 2.3.5 | TP16 SSPND_ANY, with the devices active (after bus reset) | High: PCM2706C VOH ≥ 2.8 V at −2 mA, minus one BAT54C drop; **record** | [DS:PCM2706C §7.6] |
| 2.3.6 (**B23**) | Aux off, all 4 devices streaming | All 4 enumerate; outputs silent; **USB current ≤ 300 mA** (estimate ≤ 272 mA); RAIL_EN < 0.2 V; 3V3_D < 0.3 V; V_SYS < 0.3 V; **LED amber** | B23, [PB] |

### 2.4 Aux + USB, first audio-capable state
Aux 5.00 V, limit **300 mA** (idle estimate 216 mA [PB]). USB as in 2.3. Plug a 32 Ω load into every jack. Set the volume to minimum and the toggles to centre (OFF).
| Step | Expected | Source |
|---|---|---|
| 2.4.1 | Aux idle current ≤ 216 mA (an estimate built from datasheet maximum quiescent currents); **record** | [PB] "idle 216 mA" |
| 2.4.2 | RAIL_EN high; all rails per §3; AMP_EN high about 300 ms after RAIL_EN; LED green | [ARCH §6], [NOTES] TPS3808 CT 100k |
| 2.4.3 | No device or regulator warmer than hand-warm after 1 min (finger or IR) | — |

**HOLD:** §2 passes. Raise the aux limit to **700 mA** for §6 (worst case 441 mA at 32 Ω [PB]) and to **1.0 A** for B4.

---

## 3. Rail checks at the test points

States: **A** = aux only. **U** = USB host only, 4 devices active. **AU** = aux + USB, outputs enabled, idle. **AU-L** = AU with all 8 channels at 1.0 Vrms into 32 Ω (0 dBFS, 1 kHz, volume max; the [PB] worst case). Supplies are at 5.00 V unless stated. "off" = < 0.3 V (B23 threshold).

| TP | Net | X, Y | A | U | AU / AU-L | Tolerance and source |
|---|---|---|---|---|---|---|
| TP1 | VBUS_J1 | 56.0, 81.2 | off | supply | supply | Host port: 4.40–5.25 V [R5.1] |
| TP2 | VBUS_F | 59.0, 81.2 | off | TP1 − I × 45 mΩ | same | FB1 DCR max [PB] |
| TP3 | V_USB | 62.0, 81.2 | off | TP2 − I × 135 mΩ | same | TPS2553 RDS(on) max [PB] |
| TP4 | EFUSE_FAULT | 65.0, 81.2 | off | ≈ TP2 (high) | same | Low = fault, VOL ≤ 180 mV at 1 mA [DS:TPS2553 §6.5] |
| TP5 | 3V3_HUB | 68.2, 81.2 | off | 3.30 V ±1.5 % (3.25–3.35) | same | [DS:TPS7A20 §5.5] |
| TP6 | V_BR | 65.4, 68.8 | off | TP3 − I × 135 mΩ | same | TPS2552 RDS(on) max [PB]. B15 condition: 4.326 V |
| TP18 | HUB_OVCUR_N | 53.0, 81.3 | off | ≥ 2.9 V | same | [NS] G2B-07 |
| TP19 | SUP2_SENSE | 62.4, 55.0 | 0 | TP3 × 39/369 | same | Trip 0.405 V ±2 % → V_USB 3.69–3.98 V [NOTES], [PB] |
| TP20–23 | S1…S4_BR_VDD | 5.4 / 42.9 / 80.4 / 117.9, 73.2 | off | 3.2–3.5 V | same | [DS:PCM2706C §7.6] |
| TP7 | VBUS_J2 | 136.6, 81.6 | supply | off | supply | Adapter ≥ 4.75 V assumed [PB] |
| TP8 | V_AUX | 148.4, 71.0 | TP7 − I × 45 mΩ | off | same | FB2 DCR [PB] |
| TP9 | V_SYS | 137.0, 77.0 | TP8 − I × 100 mΩ | off | same; AU-L ≥ 4.69 V at a 4.75 V adapter | [PB] RON max; "V_SYS min 4.69 V" |
| TP13 | 3V3_D | 137.0, 57.9 | 3.25–3.35 V | off | 3.25–3.35 V | [DS:TPS7A20 §5.5] |
| TP14 | 3V3_A | 137.0, 45.5 | off | off | 3.25–3.35 V | [DS:TPS7A20 §5.5] |
| TP10 | V_POS | 137.0, 51.7 | off | off | 4.20 V ±1.5 % (4.137–4.263) while V_SYS ≥ 4.50 V; below that, V_SYS − dropout (145 mV max at 300 mA) | [DS:TPS7A20 §5.5] |
| TP11 | V_NEG | 136.9, 62.0 | off | off | −3.904 V nominal; datasheet window −3.79 … −4.02 V; **B2** target −3.9 V ±2 % at 150 mA | VFB 1.202–1.238 V [DS:LM27761 §5.5], R26/R27 1 % [NS] |
| TP12 | CP_OUT | 148.5, 66.6 | off | off | ≈ −(V_SYS − I_neg × 2 Ω); **record**. It must stay more negative than V_NEG by more than the LDO dropout | RNEG 2 Ω typ, VDO 30 mV typ at 100 mA [DS:LM27761 §5.5] |
| TP15 | RAIL_EN | 137.0, 39.4 | < 0.2 V | < 0.2 V | > 1.2 V (expected ≈ 3V3_D, push-pull) | B23; LM27761 VIH 1.2 V [DS §5.5]; TPS7A20 VEN(HI) 0.9 V [DS §5.5] |
| TP16 | SSPND_ANY | 77.4, 60.4 | low | high | high | §2.3.5 |
| TP17 | AMP_EN | 147.6, 39.0 | low | low | ≥ 2.6 V (**B20**) | XSMT VIH 2.31 V, G2-22 |
| TP24–39 | S*_I2S_* | see §8.1 | quiet, < 0.8 V | clocks | clocks | §4.3 |
| TP40, TP41 | GND | 68.0, 46.0 / 75.0, 30.0 | — | — | — | scope ground |

Also measure rail ripple at TP10/TP11/TP12 in AU and AU-L with the scope (20 MHz BW, short ground spring to the nearest GND via). This is the **B9** rail part (§6.10).

---

## 4. Sequencing, mute and LED (state AU unless stated)

### 4.1 Power-up and power-down sequence
| Step | Action and scope set-up | Pass | Source |
|---|---|---|---|
| 4.1.1 | Start a stream on source 1. CH1 SSPND_ANY (TP16), CH2 RAIL_EN (TP15), CH3 V_NEG (TP11), CH4 AMP_EN (TP17) | RAIL_EN follows SSPND_ANY; the rails settle well before AMP_EN; AMP_EN rises 300 ms after RAIL_EN (record the value) | [ARCH §6], TPS3808 CT 100k [NOTES] |
| 4.1.2 (**B20**) | AMP_EN level, all four OPA1622 enabled | ≥ 2.6 V; LED green | G2-22 |
| 4.1.3 | AMP_EN falling edge (USB unplug, step 4.2.1) | **Record** the fall time. The PCM5102A XSMT reads a fall ≤ 20 ns as digital mute and ≥ 6 ms as external-UVP mode | G2-21 |
| 4.1.4 (**B18**) | **USB unplug** while aux powers the analog side and a −20 dBFS tone plays. CH1 V_USB (TP3), CH2 AMP_EN, CH3 an output | AMP_EN low within **1 ms** of V_USB falling below 3.83 V (analysis 0.47 ms) | R6.6, [PB], G2-07/G2-24, G2B-04 |
| 4.1.5 (**B18**) | **Aux unplug** while playing. CH1 V_SYS (TP9), CH2 AMP_EN | AMP_EN low within **1 ms** (analysis 0.53 ms) | R6.6, [PB] |
| 4.1.6 (**B18**) | PCM2706C current in I²S mode: USB current with 1, 2, 3 and 4 devices streaming, minus the hub-only current | **Record**. Feeds the [PB] load assumption (≤ 46 mA per bridge, DS headphone-mode maximum) | [PB] PCM2706C_I |
| 4.1.7 (**B19**) | Host sleep/wake ×20 with a 32 Ω load and the output on the scope (single-shot, ±10 mV trigger) | DAC resumes every time; no pop > 10 mV; no stuck mute. The PCM5102A DVDD stays on and AVDD/CPVDD switch | G2-23, R4.4 |

### 4.2 LED (R7.1)
| State | Expected LED | Source |
|---|---|---|
| No host, any aux | off | R7.1, 2.1.5 |
| USB link active, no aux | amber (orange 2.9 mA) | R7.1, [PB] LED_USB_I |
| USB link active, aux, AMP_EN high | green (0.45 mA) | R7.1, [NS] LED_G_K |
| Host suspended | off | R7.1 |
| Light pipe in the closed case | Each colour visible from the rear | [MR] step 7 |

### 4.3 I²S at the test points (per source, while it streams 48 kHz)
| TP (source 1/2/3/4) | Net | Expected | Source |
|---|---|---|---|
| TP25 / TP29 / TP33 / TP37 | S*_I2S_LRCK | 48.000 kHz (fs) | [DS:PCM2706C Fig. 3] |
| TP24 / TP28 / TP32 / TP36 | S*_I2S_BCK | 3.072 MHz (64 fs) | same |
| TP27 / TP31 / TP35 / TP39 | S*_I2S_SCK | 12.288 MHz (256 fs) | same |
| TP26 / TP30 / TP34 / TP38 | S*_I2S_DATA | activity while playing | — |

Edges should be clean, with no ringing past the logic thresholds (22 Ω source damping [NS]). Repeat at 44.1 kHz and 32 kHz (R2.1). If a source is idle, its DAC must mute itself on clock loss [ARCH §6]: check that its outputs stay silent while another source plays.

---

## 5. USB enumeration (R1.2, R2.1, K9, K10)

Run on each host: Windows 10+, macOS 12+ and Linux. Aux is connected.

| Step | Check | Pass | B |
|---|---|---|---|
| 5.1 | Device tree. Linux: `lsusb -t`. macOS: System Information → USB. Windows: Device Manager → by connection | One hub at **480 M** with **4 audio devices at 12 M**, no driver prompt | **B11** |
| 5.2 | Hub type (Linux `lsusb -v` for the hub) | Multi-TT ("TT per port") | K9, [PB] CH334F MTT |
| 5.3 | Formats. Linux: `/proc/asound/cardN/stream0`. macOS: Audio MIDI Setup. Windows: Sound → Properties → Advanced | 16-bit, 32 / 44.1 / 48 kHz, stereo (UAC1) | R2.1, **B11** |
| 5.4 | Playback on each device, one at a time | Audio at the expected output (port map in 5.6) | **B11** |
| 5.5 | **Simultaneous:** a different tone on each of the 4 devices (for example 500 Hz / 1 / 2 / 4 kHz), 48 kHz, **10 min**, each OS | No dropouts (FFT on the interface shows no glitch sidebands); no "not enough bandwidth/power" error; USB current ≤ 300 mA | **B21**, R1.2, B23 |
| 5.6 | Port map: source *k* is on CH334F port 5 − *k* | Each device maps to the expected hub port and output. Toggles on own source: tone *k* on output *k* | **B21**, K10 |
| 5.7 | Device names on each OS | **Record** the default names (four identical names are expected, K10) and the rename steps for the manual | **B25** |
| 5.8 | VBUS from the bench so that TP6 V_BR = **4.326 V**, all 4 streaming, 10 min | Enumerate and play without dropouts | **B15** (R5.1 deviation G2B-05) |
| 5.9 | Behind a bus-powered external hub, and on a first-time Windows install (slow driver binding) | **Document** the behaviour. Amps unmute only after the link is active | **B16** |
| 5.10 | **Suspend:** host sleep, USB current with aux connected and with aux disconnected (USB 10 µA range) | **≤ 3.0 mA** (estimate 2.74 mA; includes SMAJ6.0A leakage at 5.25 V: also repeat with VBUS at 5.25 V) | **B14**, **B24**, R5.3, G2B-03 |
| 5.11 | Wake from suspend | All 4 devices return without re-plugging; LED back to green | **B19** |

---

## 6. Audio tests (REW or ARTA)

> **⚠ Hearing and headphone safety (final audit F-04):** use only the 32 Ω / 16 Ω dummy loads until **6.11 (DC offset)**, **6.14/6.15 (pops)** and **6.19 (stability)** have passed on every output. After that, plug real headphones in only with the volume fully counter-clockwise and the host volume low, never on your head first.

**Set-up.** ML-HPA4 source *k* is the playback device; the interface line input is the recording device. Load the jack under test with 32 Ω (unless stated) via the TRS break-out, and connect the interface across T–S (L) or R–S (R) **at the jack contacts** (R4.3). With separate playback and record devices, only magnitude results are valid (no phase or timing). Use REW stepped-sine or RTA mode for distortion and noise. Disable all OS sound effects and set the OS volume to 100 % (bit-perfect). Keep the default state AU, the toggle on the source under test, and the volume fully clockwise unless stated.

**Coverage.** Run every step on all 4 outputs, both channels. On outputs 2–4, run it with the toggle in both source positions.

**Level reference.** 0 dBFS at maximum volume = 1.0 Vrms (R3.6). So 1 mW into 32 Ω (0.179 Vrms) is −14.9 dBFS at maximum volume.

| Step | Test | Method | Pass | Req / B |
|---|---|---|---|---|
| 6.1 | Max output level | 1 kHz 0 dBFS, volume max, 32 Ω and 300 Ω | 0.944–1.059 Vrms (1.0 Vrms ±0.5 dB) | R3.6 |
| 6.2 | Headroom (aux 4.75 V) | Aux supply at 4.75 V; 1 kHz 0 dBFS into 32 Ω on all 8 channels; scope the output | ≥ 1.41 Vpk without clipping (analysis 2.90 Vpk available) | **B1**, [PB] |
| 6.3 | Frequency response | Sweep 20 Hz–20 kHz at −10 dBFS, 32 Ω and 300 Ω; subtract the interface loopback | ±0.5 dB | R4.5, **B7** |
| 6.4 | THD+N | 1 kHz at 0.179 Vrms into 32 Ω (−14.9 dBFS at max volume; repeat with the pot near 12 o'clock and digital level raised to the same output), 20 Hz–20 kHz BW | < 0.01 % (−80 dB) | R4.1, **B7** |
| 6.5 | THD+N, 300 Ω and 16 Ω | 300 Ω at 1.0 Vrms. 16 Ω up to 1.0 Vrms on one output, then on all 8 channels | 300 Ω: R4.1 limit. 16 Ω: no clipping or instability; **record** THD+N | R3.3 |
| 6.6 | Noise / SNR(A) | Stream digital silence (stream active), volume max, A-weighted, 20 Hz–20 kHz | Noise < 10 µV(A), i.e. SNR > 100 dB(A) re 1.0 Vrms. If the DAC auto-mutes on zero data, also report dynamic range with a −60 dBFS 1 kHz tone | R4.2, **B7** |
| 6.7 | Crosstalk L↔R | 1 kHz 0 dBFS on L only, R silent (and the reverse), both 32 Ω; level on the undriven channel | < −70 dB | R4.3, **B7** |
| 6.8 | Crosstalk output↔output | Output 1 at 1.0 Vrms (source 1). Outputs 2–4: toggle on own source (silent stream), then on OFF; pot max; 32 Ω on all | < −70 dB on each undriven output | R4.3, **B7** |
| 6.9 | Source leakage | Source *n* at 0 dBFS; output *n* toggled to source 1 (silent). Then source 1 at 0 dBFS with output *n* on source *n* (silent) | < −70 dB | R4.3, **B22** |
| 6.10 | Charge-pump noise | (a) TP12 CP_OUT and TP11 V_NEG ripple (scope, 20 MHz BW): **record** the 2 MHz amplitude (fSW 1.7–2.3 MHz [DS:LM27761 §5.5]). (b) Output with digital silence, scope FFT to 10 MHz and interface FFT to 20 kHz | No component at fSW or its audio-band aliases above the noise floor at the outputs | **B9**, K5, R6.1 |
| 6.11 | DC offset | DMM at each jack T and R, 32 Ω load, stream silent, volume min / mid / max; outputs 2–4 in all 3 toggle positions | < ±5 mV (worst case 4.71 mV; toggle centre 4.75 mV) | **B17**, R6.6, [DCO] |
| 6.12 | Output impedance | 1 kHz (and 20 Hz, 20 kHz) at −10 dBFS: V_open (no load) and V_300 (300 Ω). Z = 300 × (V_open/V_300 − 1). Needs ≥ 0.01 dB resolution (1 Ω ↔ 0.029 dB) | < 1 Ω, 20 Hz–20 kHz | R3.4, **B7** |
| 6.13 | Volume independence | Output 1 at −10 dBFS, record outputs 2–4 (all on source 1); turn pot 1 from max to min | Others change < 0.1 dB. Level rises clockwise; **record** L/R tracking at mid rotation | R3.2 |
| 6.14 | Pops and clicks | Scope DC-coupled across 32 Ω, single-shot, trigger ±10 mV, volume max. Events: USB plug-in, unplug; aux plug-in, unplug; host sleep, wake; headphone (32 Ω plug) insertion at max and mid volume | Peak < 10 mV for every event | R4.4, **B6**, **B12** |
| 6.15 | Toggle switching | Both sources silent (streams active), flip each toggle through all positions ×10 | Transient < 10 mV at 32 Ω | R4.4, R3.7, **B22** |
| 6.16 | Toggle function and labels | Outputs 2–4 in each position | Left = source 1, centre = muted, right = source *n*, matching the panel legend "1 OFF *n*". If reversed, see [MR] open item (swap `TOGGLE_TXT`) | R3.7, R7.2, **B22** |
| 6.17 | Stream start/stop | Start and stop source *n* while output *n* plays it, and while output 1 plays source 1 | **Record** any click (PCM5102A clock detect); no limit | **B26** (G2B-17) |
| 6.18 | Aux plug/unplug while playing | Quiet and loud levels | No audible glitch at normal levels; the 4 devices stay enumerated; USB current ≤ 500 mA throughout | **B12**, R5.5 |
| 6.19 | Capacitive-load stability | All 8 channels into 32 Ω ‖ 470 pF, 1 kHz −3 dBFS, volume max; scope at 10 MHz BW on each output, and on the zero crossings | No oscillation | R3.5, **B8**, K6 |

---

## 7. Safety and abuse

Do these after §6, because some of them stress parts. Run **7.13 (thermal) first**, on the undamaged board, and re-measure 6.11 DC offset warm at its end (final audit F-08, F-13: 6 % margin at 25 °C). Run **7.11 (reverse polarity) only on a spare unit** (about −0.8 V reaches IC inputs). Repeat a short §6 check (6.1, 6.4, 6.11) afterwards to confirm no damage.

| Step | Test | Method | Pass | Req / B |
|---|---|---|---|---|
| 7.1 | Output short | Each output in turn: both T and R shorted to S at the jack, 1 kHz 0 dBFS, volume max, **60 s** | No damage; normal operation after removal (re-run 6.1/6.11 on that output) | R6.5, **B5**, K3 |
| 7.2 | Driver overload | 8 × 16 Ω, 1 kHz 0 dBFS, volume max, aux limit 1.0 A, 10 s then 60 s; watch TP11, TP12, the U5 temperature and the aux current | No damage; recovers when the load drops; **document** audible behaviour. Expected aux 666 mA, −rail 280 mA (> 250 mA rated, < 300 mA abs max) | **B4**, K2b, [PB], [DS:LM27761 §5.1/5.3] |
| 7.3 | LM27761 under load | V_NEG at 150 mA load (6 × 32 Ω channels at 0 dBFS), aux 4.75 V | −3.9 V ±2 % (assumed ROUT 2.5 Ω); must at least stay inside the DS window −3.79 … −4.02 V | **B2**, [PB] |
| 7.4 | Total current | USB current: idle, before enumeration, and with all 4 streaming. Aux current: idle and worst case (8 × 32 Ω, 0 dBFS 1 kHz, max volume) | USB < 100 mA from attach until bus reset; record between bus reset and configuration; < 400 mA (eFuse min trip) worst case. Aux worst case ≈ 441 mA, < 1.0 A (ILM min) | **B3**, R5.3, [PB] |
| 7.5 | USB eFuse (TPS2553) trip | Bench only, no host. VBUS 5.00 V, limit 1 A. Electronic load from TP3 V_USB to TP40 (soldered leads), ramp 300 → 550 mA over 5 s | Current limits at **400–498 mA**; TP4 FAULT goes low after the deglitch (3–11 ms); recovers when the load is removed. USB-side current never > 500 mA | R5.4, R6.4, [PB], [DS:TPS2553 §6.5] |
| 7.6 | Bridge switch (TPS2552), optional | As 7.5 on TP6 V_BR (hub configured) | Limit 287–365 mA; TP18 HUB_OVCUR_N goes low | [PB] |
| 7.7 | Aux current limit (TPS2121) | No USB (rails off). Aux 5.00 V, limit 3 A. Load from TP9 V_SYS to TP41, ramp to 2.2 A, pulse ≤ 1 s | Limit between **1.0 and 2.0 A**; recovers. The device can enter thermal shutdown (TSD 160 °C, auto-restart [DS:TPS2121 §7.5, §9.3]) | R5.5, [PB] |
| 7.8 | Aux over-voltage | No USB, then repeated with USB streaming. Raise aux from 5.00 V in 20 mV steps; watch TP9 V_SYS. **Stop at 5.80 V on TP7** (LM27761 VIN abs max 5.8 V; the OV window reaches 5.93 V, G2-13) | V_SYS switches off between **5.27 and 5.93 V** (record the value). If V_SYS is still on at 5.80 V, stop, record "> 5.80 V" and flag ADR-007's residual risk for this unit. USB current ≤ 500 mA throughout | **B12**, R5.5, G2-26, ADR-007, [DS:LM27761 §5.1] |
| 7.9 | Reverse current, USB | USB unplugged (J1 open). Apply 5.00 V, limit 150 mA, to TP3 V_USB | TP2 VBUS_F falls to ≈ 0 V within about 7 ms (reverse-voltage comparator 95–190 mV, turn-off 3–7 ms); TP1 ≈ 0 V | R5.4, R6.4, [DS:TPS2553 §6.5] |
| 7.10 | Domain isolation | Aux only: TP1/TP3/TP6 off (2.1.6). USB only: TP9/TP13 off (2.2.8, B23) | As stated | R5.1, G2B-02 |
| 7.11 | Reverse polarity | Not applicable as a requirement: both inputs are keyed USB-C. Optional with a breakout: −5 V, **limit 100 mA, ≤ 1 s** into J2, then J1 | The supply goes into current limit at the TVS forward drop (D1/D2 SMAJ6.0A); no damage | — |
| 7.12 | ESD | Not a requirement; no level is defined (R6.3 is verified by inspection). Optional, with an IEC 61000-4-2 simulator: contact discharges on the J1/J2 shells and jack sleeves, at a level the tester chooses and records | Device re-enumerates; no damage; **record** | R6.3 |
| 7.13 | Thermal, closed case | Fully assembled in the 65 mm enclosure (lid on, screws in), on a bench at room temperature. Thermocouples on U501 (OPA1622, mid group), U4 (+4.2 V LDO), U5 (LM27761), U6 (3V3_D), U3 (TPS2121) and the inside air above the board; wires out through a vent. 8 × 32 Ω, 1 kHz 0 dBFS, volume max, **1 h**; log every 5 min | Inside air ≤ 45 °C, the [PB] assumption (if higher, re-run `power_budget.py` with the measured value). Case temperatures below the [PB] junction estimates at 45 °C: OPA1622 55, +LDO 78, inverter 60, 3V3_D 67 °C. +LDO Tj estimate < 100 °C. No part above its datasheet limit | **B10**, K8, R7.3 |

---

## 8. Record sheet

Unit serial: ______  Date: ______  Tester: ______  Board SHA (`out/fab/board_sha256.txt`): ______
Interface and its loopback THD+N / noise floor: ______  Host OS versions: ______

### 8.1 Test-point readings
| TP | Net | X, Y | State | Expected | Measured | P/F |
|---|---|---|---|---|---|---|
| TP1 | VBUS_J1 | 56.0, 81.2 | U | supply | | |
| TP2 | VBUS_F | 59.0, 81.2 | U | TP1 − ≤ 12 mV | | |
| TP3 | V_USB | 62.0, 81.2 | U | TP2 − ≤ 37 mV | | |
| TP4 | EFUSE_FAULT | 65.0, 81.2 | U | ≈ TP2 | | |
| TP5 | 3V3_HUB | 68.2, 81.2 | U | 3.25–3.35 V | | |
| TP6 | V_BR | 65.4, 68.8 | U | TP3 − ≤ 25 mV | | |
| TP7 | VBUS_J2 | 136.6, 81.6 | A | supply | | |
| TP8 | V_AUX | 148.4, 71.0 | AU | TP7 − I × 45 mΩ | | |
| TP9 | V_SYS | 137.0, 77.0 | AU | TP8 − I × 100 mΩ | | |
| TP10 | V_POS | 137.0, 51.7 | AU | 4.137–4.263 V | | |
| TP11 | V_NEG | 136.9, 62.0 | AU | −3.79 … −4.02 V | | |
| TP12 | CP_OUT | 148.5, 66.6 | AU | record | | |
| TP13 | 3V3_D | 137.0, 57.9 | A, AU | 3.25–3.35 V | | |
| TP14 | 3V3_A | 137.0, 45.5 | AU | 3.25–3.35 V | | |
| TP15 | RAIL_EN | 137.0, 39.4 | A / AU | < 0.2 V / > 1.2 V | | |
| TP16 | SSPND_ANY | 77.4, 60.4 | U | high, record | | |
| TP17 | AMP_EN | 147.6, 39.0 | AU | ≥ 2.6 V | | |
| TP18 | HUB_OVCUR_N | 53.0, 81.3 | U | ≥ 2.9 V | | |
| TP19 | SUP2_SENSE | 62.4, 55.0 | U | TP3 × 0.1057 | | |
| TP20 | S1_BR_VDD | 5.4, 73.2 | U | 3.2–3.5 V | | |
| TP21 | S2_BR_VDD | 42.9, 73.2 | U | 3.2–3.5 V | | |
| TP22 | S3_BR_VDD | 80.4, 73.2 | U | 3.2–3.5 V | | |
| TP23 | S4_BR_VDD | 117.9, 73.2 | U | 3.2–3.5 V | | |
| TP24 / TP25 / TP26 / TP27 | S1 I²S **BCK / LRCK / DATA / SCK** (in TP order; final audit F-10) | 1.7, 47.0 / 52.6 / 49.8 / 44.2 | AU | 3.072 MHz / 48 kHz / data / 12.288 MHz | | |
| TP28 / 29 / 30 / 31 | S2 I²S BCK / LRCK / DATA / SCK | 39.2, (same Y) | AU | same | | |
| TP32 / 33 / 34 / 35 | S3 I²S BCK / LRCK / DATA / SCK | 76.7, (same Y) | AU | same | | |
| TP36 / 37 / 38 / 39 | S4 I²S BCK / LRCK / DATA / SCK | 114.2, (same Y) | AU | same | | |
| TP40, TP41 | GND | 68.0, 46.0 / 75.0, 30.0 | — | — | | |

### 8.2 B-item results
| B | Short title | Limit | Measured | P/F |
|---|---|---|---|---|
| B1 | Swing at aux 4.75 V | ≥ 1.41 Vpk undistorted | | |
| B2 | V_NEG at 150 mA | −3.9 V ±2 % | | |
| B3 | USB / aux current | < 100 mA pre-reset; < 400 mA; aux ≈ 441 mA | | |
| B4 | 8 × 16 Ω overload | no damage, recovers | | |
| B5 | Output short 60 s | no damage | | |
| B6 | Pops | < 10 mV | | |
| B7 | THD+N / SNR / crosstalk / FR / Zout / DC | R4.x, R3.4, R6.6 | (sheet 8.3) | |
| B8 | 470 pF ‖ 32 Ω | no oscillation | | |
| B9 | Charge-pump noise | no 2 MHz in the audio path | | |
| B10 | Thermal, 1 h, closed case | per §7.13 | | |
| B11 | Enumeration, 3 OS | plays, formats | | |
| B12 | Aux plug / OV cut-off | no glitch; 5.27–5.93 V; USB ≤ 500 mA | | |
| B13 | Aux, no host | rails off; < 50 mA; I²S quiet | | |
| B14 | Suspend current | ≤ 3.0 mA | | |
| B15 | Bridges at V_BR 4.326 V | no dropouts | | |
| B16 | Bus-powered hub / slow install | documented | | |
| B17 | DC offset | < ±5 mV | | |
| B18 | Mute on USB / aux loss | < 1 ms; bridge current recorded | | |
| B19 | Sleep/wake ×20 | resumes; < 10 mV | | |
| B20 | AMP_EN level | ≥ 2.6 V; LED on | | |
| B21 | 4 streams, 10 min, 3 OS; port map | no dropouts | | |
| B22 | Toggles | function; < 10 mV; leakage < −70 dB | | |
| B23 | USB, no aux | ≤ 300 mA; rails off; amber | | |
| B24 | USB pre-config and suspend current | < 100 mA; ≤ 3.0 mA | | |
| B25 | Device names | recorded | | |
| B26 | Stream start/stop click | recorded | | |
| B27 | V_BR at attach | off until PWREN#; < 100 mA | | |

### 8.3 Audio results (one row per output and channel; outputs 2–4 also with the toggle on source *n*)
| Out / ch / src | Vmax (V) | FR dev (dB) | THD+N 32 Ω (%) | Noise (µV A) | SNR (dB A) | Xtalk L↔R (dB) | Xtalk out↔out (dB) | Leak (dB) | DC min/mid/max (mV) | Zout (Ω) | P/F |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 L / S1 | | | | | | | | — | | | |
| 1 R / S1 | | | | | | | | — | | | |
| 2 L / S1 | | | | | | | | | | | |
| 2 L / S2 | | | | | | | | | | | |
| … | | | | | | | | | | | |
| 4 R / S4 | | | | | | | | | | | |

---

## 9. Traceability

### 9.1 B-item index (old item → where it is run)
| B | Section | B | Section | B | Section |
|---|---|---|---|---|---|
| B1 | 6.2 | B10 | 7.13 | B19 | 4.1.7, 5.11 |
| B2 | 3 (TP11), 7.3 | B11 | 5.1–5.4 | B20 | 3 (TP17), 4.1.2 |
| B3 | 2.3.2, 7.4 | B12 | 6.14, 6.18, 7.8 | B21 | 5.5, 5.6 |
| B4 | 7.2 | B13 | 2.1, 2.2.9 | B22 | 6.9, 6.15, 6.16 |
| B5 | 7.1 | B14 | 5.10 | B23 | 2.2.8, 2.3.6, 7.10 |
| B6 | 6.14 | B15 | 5.8 | B24 | 2.3.2, 5.10 |
| B7 | 6.3, 6.4, 6.6–6.8, 6.12 | B16 | 5.9 | B25 | 5.7 |
| B8 | 6.19 | B17 | 6.11 | B26 | 6.17 |
| B9 | 3 (ripple), 6.10 | B18 | 4.1.4–4.1.6 | B27 | 2.3.1 |

**Changes to B criteria in this revision (rev B alignment, no requirement changed):**
- **B1, B2:** the analog rails now come from aux (ADR-008), so the condition is aux at 4.75 V instead of VBUS at 4.40 V. The B2 load stays at 150 mA; the LM27761 datasheet window (−3.79 … −4.02 V) is added as the hard limit.
- **B3:** split into a USB part and an aux part, matching [PB].
- **B14:** the estimate is corrected to 2.74 mA, the current [PB] value.
- **B24:** the suspend limit is changed from < 2.5 mA to ≤ 3.0 mA, to match R5.3 as changed by the user on 2026-12-14 (G2B-03).
- **B12:** the sweep now stops at 5.80 V, to protect the LM27761 abs max.

### 9.2 Requirement → test
| Req | Verify | Test step(s) |
|---|---|---|
| R1.1 USB-C, CC Rd | I | 1.3.3 |
| R1.2 Driverless UAC, 4 devices, simultaneous | T | 5.1–5.6 (B11, B21) |
| R2.1 UAC1 16-bit 32/44.1/48 | T | 5.3, 4.3 |
| R3.1 4 × 6.35 mm jacks | I | 1.2.1 |
| R3.2 Independent volume | I, T | 6.13 |
| R3.3 Loads 16–300 Ω | T | 6.1, 6.3, 6.5 |
| R3.4 Zout < 1 Ω | T | 6.12 (B7) |
| R3.5 Stable, all outputs loaded | T | 6.19 (B8) |
| R3.6 1.0 Vrms ±0.5 dB | A, T | 6.1, 6.2 (B1) |
| R3.7 Source select | I, T | 6.15, 6.16 (B22) |
| R4.1 THD+N | T | 6.4, 6.5 (B7) |
| R4.2 SNR | T | 6.6 (B7) |
| R4.3 Crosstalk and source leakage | T | 6.7, 6.8, 6.9 (B7, B22) |
| R4.4 No pop | T | 4.1.7, 6.14, 6.15 (B6, B12, B19, B22) |
| R4.5 Frequency response | T | 6.3 |
| R5.1 Power sources, V_BR deviation | A, T | 2.1–2.3, 5.8, 7.10 (B15, B23) |
| R5.2 CC sink | I | 1.3.3 |
| R5.3 USB budget, pre-config, suspend | A, T | 2.2.1, 2.3.1–2.3.6, 5.10, 7.4 (B3, B14, B24, B27) |
| R5.4 Current limit, soft-start, reverse blocking | I, T | 2.3.1 (soft-start / inrush), 7.5, 7.9 |
| R5.5 Aux input, OV, ILIM | I, T | 6.18, 7.7, 7.8 (B12) |
| R6.1 Low-noise ± rails | A, T | 3 (ripple), 6.10 (B9) |
| R6.2 Supply separation | I | 1.3.2 |
| R6.3 USB ESD + VBUS filter | I | 1.1.1, 7.12 (optional) |
| R6.4 Over-current, reverse | I, T | 7.5, 7.9 |
| R6.5 Short-circuit tolerant | T | 7.1 (B5) |
| R6.6 DC offset, muting | A, T | 2.1.5, 4.1.1–4.1.5, 6.11 (B13, B17, B18, B20) |
| R7.1 Status LED | I, T | 4.2 |
| R7.2 Panels and legends | I | 6.16, 4.2 |
| R7.3 Enclosure | I, S | 7.13 (thermal in the 65 mm case); `mech/fit_check.py` |
| R8.x Components, PCB | S, I | not bench items (`check_bom.py`, DRC, `fab_check.md`) |

### 9.3 Known gaps (no test point, or an open assumption)
- **No TP:**
  - HUB_PWREN_N: B27 probes U18 pin 3 / R52 pad 2.
  - Per-source S*_SSPND: probe at D4/D5 pins.
  - SUP_SENSE: derive it from TP9 × 39/369.
  - Internal regulator outputs S*_BR_VCCP/VCCL/VCCR/VCOM, S*_DAC_LDOO and S*_DAC_VNEG: probe at their decoupling capacitors, for example C101, C105, C116 and C118 for source 1 (G3-02 optional item).
  - The audio nets SRC*, VOL* and OUT* are measured at the jacks.
- **Far-end rail drop:** V_POS and V_NEG have one TP each, at the regulators. If the far-end drop matters, probe at the output-4 decoupling capacitors (C801/C803).
- **Aux OV window vs LM27761:** 7.8 cannot prove a cut-off above 5.80 V without exceeding the LM27761 abs max. This is the accepted ADR-007 residual risk.
- **Thermal assumption:** the 45 °C inside-air figure [PB] predates the height change from 80 to 65 mm. 7.13 is the first check of it.
- **Assumed values that the bench confirms:**
  - OPA1622 1.0 V swing headroom (B1);
  - LM27761 ROUT 2.5 Ω (B2);
  - SMAJ6.0A leakage 100 µA (B14);
  - minimum loads behind the 0.47/0.53 ms mute times (B18);
  - CH334F current: the datasheet gives a typical value only (2.2.1).
