# ML-HPA4 — Architecture (Phase 1, proposed for Gate 1)

Status: **rev B (ADR-008) re-approved at Gate 1 on 2026-12-14.** Rev A was approved at Gate 1 (2026-12-14): PCM2706C UAC1, 1.0 Vrms max, 6.35 mm jacks only, no master volume, aux 5 V input added. Part numbers are the Phase 1 picks; LCSC numbers were seen in stock on 2026-12-14 but are **only fully verified in Phase 2** (`parts/bom_master.csv`).

## 1. Block diagram (rev B, ADR-008)

```mermaid
flowchart LR
  subgraph REAR["Rear panel"]
    USBC["USB-C 'USB'<br/>CC1/CC2 5.1 kΩ"]
    AUX["USB-C power-only<br/>'5V DC' (required)"]
  end
  USBC -- "D+/D− 90 Ω" --> ESD["USBLC6-2SC6"] --> HUB["4-port USB 2.0 hub, MTT<br/>(CH334-class, Phase 2)"]
  USBC -- VBUS --> EF["Ferrite + TVS + TPS2553<br/>trip 400–498 mA"] -- V_USB --> HUB
  HUB -- "port power (ganged)" --> LS["Load switch"] -- "V_BR" --> BR1 & BR2 & BR3 & BR4
  HUB -- "FS port 1..4" --> BR1["PCM2706C #1"] & BR2["PCM2706C #2"] & BR3["PCM2706C #3"] & BR4["PCM2706C #4"]
  BR1 -- I²S --> D1["PCM5102A #1 → att → OPA1612"] -- SRC1 --> S
  BR2 -- I²S --> D2["DAC/buffer #2"] -- SRC2 --> SW2
  BR3 -- I²S --> D3["DAC/buffer #3"] -- SRC3 --> SW3
  BR4 -- I²S --> D4["DAC/buffer #4"] -- SRC4 --> SW4
  S(("SRC1")) --> P1["Pot 1 → OPA1622 → Jack 1"]
  S --> SW2["Toggle 2 (1/2)"] --> P2["Pot 2 → OPA1622 → Jack 2"]
  S --> SW3["Toggle 3 (1/3)"] --> P3["Pot 3 → OPA1622 → Jack 3"]
  S --> SW4["Toggle 4 (1/4)"] --> P4["Pot 4 → OPA1622 → Jack 4"]
  AUX --> AP["Ferrite + TVS + OV/ILIM<br/>(TPS2121 single input)"] -- "V_SYS" --> PWR["3V3_D, 3V3_A, +4.2 V, −3.9 V"]
  BR1 & BR2 & BR3 & BR4 -- "SSPND (OR)" --> SEQ["RAIL_EN = any SSPND AND aux<br/>TPS3808 300 ms → AMP_EN"]
```

Routing rule (R3.7): output 1 ← source 1; output *n* ← toggle *n* ∈ {source 1, source *n*}. The toggle is before the pot, so each driver stage is unchanged from rev A.

## 2. Signal chain and gain staging

| Stage | Part | Gain | Level at 0 dBFS, volume max | Reason |
|---|---|---|---|---|
| DAC out | PCM5102A | — | 2.1 Vrms (2.97 Vpk), ground-centred | DS: "Full-scale single-ended output 2.1 VRMS (GND center)"; no coupling caps needed |
| Attenuator | 2 resistors, ≈10 kΩ total | ×0.476 (−6.4 dB) | 1.0 Vrms | Sets the max output (R3.6, ADR-005) **before** the active stages so nothing clips on ±4 V rails; also gives the DAC a defined load ≥ 1 kΩ (DS: line output load min 1 kΩ, typ 10 kΩ) |
| Buffer/splitter | OPA1612, non-inverting | ×1 | 1.0 Vrms | Drives 4 pots in parallel (2.5 kΩ load; DS: swing within 600 mV of rails into 2 kΩ). Isolates the outputs from each other |
| Volume | Dual-gang 10 kΩ log pot per output | 0 … ×1 | 0 … 1.0 Vrms | Pot before the driver, so the driver stays at a fixed, low gain |
| Driver | OPA1622 (1 per stereo output), non-inverting | ×1 | 1.0 Vrms into 16–300 Ω | Unity-gain stable (DS §8), > 600 pF capacitive-load drive, short-circuit protected, Iq 2.6 mA/ch, EN pin with reduced-pop shutdown |
| Output | Direct to jack (no series R, no coupling cap) | — | Z_out ≪ 1 Ω | Meets R3.4; DC-coupled from a ground-centred DAC, so offset is just the op-amp offsets |

Levels at 1.0 Vrms max: 31 mW into 32 Ω, 3.3 mW into 300 Ω. Noise estimate (A-wt, worst case pot at mid ≈ 2.5 kΩ source): ≈ 0.9 µV in 20 kHz → ≈ 120 dB below 1.0 Vrms, so the DAC (112 dB) dominates → **R4.2 (> 100 dB(A)) has about 10 dB margin**.
The 16-bit UAC1 source (approved) limits the *signal's* dynamic range to about 96 dB. Measured SNR with digital silence is unaffected.

## 3. Clocking
The bridge recovers the audio clock from USB (PCM2706C "SpAct" PLL from a 12.000 MHz crystal, DS: XTI 11.994–12.006 MHz). It outputs I²S **SCK (system clock), BCK, LRCK, DATA**. The PCM5102A takes SCK directly; its internal PLL is a fallback when SCK is absent. Sample rates: 32 / 44.1 / 48 kHz (UAC1). The crystal sits within 5 mm of the bridge; I²S passes through the 74LVC125A isolation buffer: each driven segment is ≤ 30 mm over solid L2 GND (bridge → buffer ≤ 15.4 mm; buffer → 22 Ω → DAC 21–28.3 mm, Gate 4 G4-08), with 22 Ω series termination at the buffer output (43 Ω trace; 22 Ω + driver output impedance ≈ 34–42 Ω).

## 4. Grounding
- One unbroken ground plane on layer 2, with no AGND/DGND split. Separation comes from **placement** (zones) and return-path control, not plane cuts.
- Zones, rear → front: USB/bridge/digital (rear) | DAC + power regulation (middle) | buffer + 4 driver channels + pots + jacks (front). The charge pump (2 MHz) sits in the middle zone, away from the analog inputs and pots, with its input/output loops minimised on the top layer.
- PCM5102A AGND/DGND/CPGND go to the plane right at the pins (DS layout), with the DAC straddling the digital/analog zones.
- Each jack sleeve returns straight to the plane under its own driver through several vias, never sharing a trace with another output. Crosstalk budget: −70 dB into 32 Ω needs < 10 mΩ shared return impedance. The plane can do that; **jack contact resistance cannot be controlled** (see risks).
- OPA1622 GND pin (EN reference + compensation) goes to a quiet plane point near each driver.

## 5. Power tree (rev B)

```mermaid
flowchart TB
  VBUS["USB VBUS 4.40–5.25 V"] --> E["Ferrite + TVS + TPS2553 trip 400–498 mA"] --> VU["V_USB"]
  VU --> HUB["USB hub (≤ 90 mA target)"]
  VU --> LS["Load switch (hub port power)"] --> BR["4 × PCM2706C VBUS (≤ 46 mA each)"]
  AUXV["Aux 5 V (required)"] --> F2["Ferrite + TVS + OV ≈ 5.6 V / ILIM ≥ 1 A"] --> VSYS["V_SYS"]
  VSYS --> L1["TPS7A2033 → 3V3_D: 4 × DAC DVDD, logic, LED"]
  VSYS --> L2["TPS7A2033 → 3V3_A: 4 × DAC AVDD + CPVDD"]
  VSYS --> LP["TPS7A2042 → +4.2 V"]
  VSYS --> LN["LM27761 → −3.9 V"]
  LP & LN --> AMPS["4 × OPA1612 + 4 × OPA1622"]
```

Budget (`scripts/power_budget.py` rev B, PASS; details in `docs/power_budget.md`):
- **USB:** hub + 4 bridges + LED = 272 mA against the 400 mA eFuse minimum trip. The host sees hub 100 mA + 4 × 100 mA = 500 mA. Suspend 2.74 mA, against the R5.3 limit of ≤ 3.0 mA (user deviation, G2B-03).
- **Aux:** worst case is 441 mA (32 Ω, all 8 channels at full scale) and idle is 216 mA, against the 1.0 A limit minimum.
- **Hub:** CH334F, 85 mA typical with 4 HS devices (25 mA typical with 4 FS, our case; the DS gives no maximum), 0.4 mA suspend.

**Rev B sequencing summary (ADR-008; full sequence in §6):**
- RAIL_EN = SSPND1 OR … OR SSPND4 (2 × BAT54C) through a TI SN74LVC1G17 powered from 3V3_D. It is push-pull, so RAIL_EN is low with no host, and the buffer is unpowered with no aux (Gate 3 G3-01).
- Every signal crossing from the USB domain into the aux domain goes through a part with a guaranteed IOFF (4 × 74LVC125A on I²S, SN74LVC1G17 on SSPND_ANY; G2B-02).
- Supervisors: U15 senses V_SYS (aux loss) and has MR = RAIL_EN. U20 senses V_USB (USB loss). Their open-drain RESET outputs are wired together onto AMP_EN.
- The bridges are powered from USB, and the rails from aux only.
- Each DAC mutes itself when its bridge's clocks stop (PCM5102A clock-loss mute). So a source that is idle or suspended while others play stays silent.

## 6. Mute and pop suppression (sequence)
Rev B, as captured on the `sequencing_ui` and `power_rails` sheets (nets RAIL_EN, SSPND_ANY, AMP_EN, SUP_SENSE, SUP2_SENSE in `design/netlist_spec.yaml`).

1. **Power-up:** aux 5 V ("5V DC", J2) → TPS2121 → V_SYS. U6 (EN tied to IN) brings up **3V3_D** whenever aux is present: DAC DVDD, the 74LVC125A isolation buffers, both supervisors and the RAIL_EN buffer. USB (J1) → TPS2553 eFuse → V_USB powers only the CH334F hub (U17 → 3V3_HUB) and, once the hub is configured and asserts PWREN#, the four PCM2706C bridges through the U18 TPS2552 switch (V_BR). The bridges are **never** fed from aux. Until a USB audio stream exists, SSPND_ANY is low (100 k pull-down), so the U19 SN74LVC1G17 drives **RAIL_EN low** (push-pull; R48 100 k holds it low when U19 is unpowered, i.e. with no aux). V_POS, V_NEG and 3V3_A stay off, AMP_EN is low, and the OPA1622 outputs are unpowered, so the headphones see nothing.
2. **USB audio active:** a bridge's SSPND goes high at the host's bus reset (DS §9.3.10; the PCM2706C has no "configured" output, accepted at Gate 2, R5.3/R6.6). The four SSPND outputs are diode-ORed (2 × BAT54C) into SSPND_ANY → 10 k → U19 → **RAIL_EN high**, which enables U4 (+4.2 V), U5 (−3.9 V) and U7 (3V3_A). AMP_EN is the wired-AND of two TPS3808 open-drain RESET outputs (10 k pull-up to 3V3_A):
   - **U15** senses **V_SYS** (aux, R29 330 k / R30 39 k) with **MR = RAIL_EN**;
   - **U20** senses **V_USB** (R54 330 k / R55 39 k, MR tied to its VDD = 3V3_D).
   Both trip at 0.405 V × 369 k / 39 k = **3.83 V** and release after CT = 100 k → **300 ms**. So AMP_EN rises 300 ms after RAIL_EN is high, V_SYS > 3.83 V and V_USB > 3.83 V. The ±rails themselves are not monitored: they settle within ms, far inside the 300 ms delay (Gate 2 G2-07; residual risk: a failed LM27761 is not detected). AMP_EN drives the OPA1622 EN pins (DS: "Low-Power Shutdown Mode With Reduced Pop"), the PCM5102A XSMT pins (soft un-mute ramp) and the green LED (Q1). Each DAC also mutes itself while its own bridge sends no clocks (PCM5102A clock-loss mute), so an idle source stays silent while others play.
3. **Unplug, aux loss or host sleep:** AMP_EN drops **immediately** (no delay on the falling edge) when:
   - V_USB falls below 3.83 V (USB unplug: U20, ≈ 0.47 ms, `power_budget.py`; the rails are still up at that moment);
   - V_SYS falls below 3.83 V (aux unplug: U15 SENSE, ≈ 0.53 ms);
   - or every bridge suspends (host sleep): SSPND_ANY → RAIL_EN low → U15 MR. On this path the rails, 3V3_A and AMP_EN switch off together, and the OPA1622s are disabled as their supply goes away (bench B6/B19).
   The PCM5102A also mutes itself on clock loss or undervoltage (DS: PowerSense two-level mute). With USB active but no aux, RAIL_EN stays low (U19 unpowered), there is no audio, and the orange LED shows "aux missing" (Q2 from SSPND_ANY, inhibited by Q3 while 3V3_D is up).
4. **Headphone plug-in at volume:** the TRS plug briefly shorts tip/ring to sleeve. OPA1622 is short-circuit protected, and the ground-centred output has no DC, so there is no thump.
Supervisor: TPS3808G01DRVR (Phase 2), values in `design/netlist_spec.yaml`.

## 7. Key decisions (ADRs)
| ADR | Decision | Status |
|---|---|---|
| [ADR-001](decisions/ADR-001-usb-bridge.md) | USB→I²S bridge = PCM2706C (UAC1) | accepted (Gate 1) |
| [ADR-002](decisions/ADR-002-dac.md) | DAC = PCM5102A | proposed |
| [ADR-003](decisions/ADR-003-headphone-driver.md) | Driver = OPA1622 ×4, buffer = OPA1612 | proposed |
| [ADR-004](decisions/ADR-004-power.md) | eFuse TPS2553 + TPS7A2042 (+4.2 V) + LM27761 (−3.9 V) + 3.3 V LDOs | proposed |
| [ADR-005](decisions/ADR-005-max-output-level.md) | Max output 1.0 Vrms, pots before fixed-gain drivers | accepted (Gate 1) |
| [ADR-007](decisions/ADR-007-aux-power-input.md) | Aux 5 V input: USB-C power-only + TPS2121 priority mux | accepted (Gate 1); connector type can change in Phase 2 |
| [ADR-008](decisions/ADR-008-multi-source-outputs.md) | 4 USB audio sources (hub + 4 × PCM2706C/PCM5102A/OPA1612), DPDT source toggles on outputs 2–4, aux 5 V required | **accepted (Gate 1 re-approval, 2026-12-14)** |
| [ADR-006](decisions/ADR-006-kicad-tooling.md) | KiCad editing via Python (kiutils) + kicad-cli, no MCP server | proposed |

## 8. Risks (flagged for review and bench test)
| # | Risk | Mitigation |
|---|---|---|
| K1 | **No fixed-function UAC2 bridge in stock** at LCSC/JLCPCB (SA9123/SA9123L, SA9227, CM6632A, CM6642, CT7601, SSS1700, KT02xx, CX31993: all 0 on 2026-12-14) | ADR-001 options; the bridge sits in its own corner with a clean I²S boundary, so a later revision can swap it |
| K2 | (rev A) USB-only budget limit | **Closed by rev B:** analog runs from aux only |
| K2b | With aux, 16 Ω on all 8 channels at continuous full scale needs 280 mA from the −3.9 V rail (rev B, incl. 4 buffers) (LM27761 rated 250 mA, abs max 300 mA) | Informative case only; bench test B4 with aux |
| K3 | OPA1622 continuous short protection applies to **one amplifier per package** (DS footnote); a TRS plug-in shorts both channels briefly | Low rails (±4 V) keep fault dissipation around 1 W per package for milliseconds, then thermal shutdown protects. Bench test R6.5 |
| K4 | Crosstalk −70 dB depends on the shared sleeve contact resistance of the jack (≈ 10–20 mΩ → −64 … −70 dB into 32 Ω) | Measure at the jack contacts as R4.3 states; pick a jack with low contact resistance in Phase 2 |
| K5 | 2 MHz charge-pump noise coupling into the analog stages | Integrated post-LDO (DS: 20 µVrms), layout zoning, OPA1622 high PSRR in the audio band; scope check in bring-up |
| K6 | Capacitive headphone cables / long leads → oscillation | OPA1622 drives > 600 pF (DS); R3.5 test with 470 pF |
| K7 | Low stock: PCM2706C 195 pcs, **4 per unit in rev B** | 5 units pass the 5× rule; 20 units take 41 % of stock. Buy the bridges first and re-check at Phase 5 |
| K8 | Temperature inside the closed case | Thermal margins large (Tj ≤ 74 °C at 45 °C inside); vents; measure in bring-up |
| K9 | Four full-speed isochronous streams behind one hub: a single-TT hub shares 12 Mbit/s, and Linux xHCI can refuse it ("not enough bandwidth") | Require an MTT hub (Phase 2); R1.2 simultaneous-playback test on all 3 OSes |
| K10 | Four identical "USB Audio DAC" devices on the host | Fixed hub-port order: CH334F downstream port 4 → source 1, 3 → 2, 2 → 3, 1 → 4 (port = 5 − k, chosen so the USB pairs do not cross on L1; placement checkpoint 2026-12-14). Rename once in the OS; document in the manual (the OS shows the hub port number, not the source number) |
| K11 | Board area: 3 more bridge/DAC/buffer groups + hub + 3 toggles on a ≈ 150 × 90 mm board | Fit check at Phase 4 placement; bottom-side SMT allowed if needed |
| K12 | Toggle click when switching sources with audio playing | Inherent to switching live audio. Only the "both silent" case is a requirement (R4.4) |

## 9. Mechanical interface (input to Phase 4/6)
**Superseded by `mech/interface.yaml` rev 2 (user decisions 2026-12-14):** board 150 × 94 mm; front panel in two rows: jacks + source toggles on the top side (upper row), pots mounted on the board's bottom side (lower row of knobs), 18 mm standoffs; LED via 3 mm light pipe to a rear-panel hole; enclosure = bottom tray + front and rear panel plates + U-shaped lid. The single side-by-side row below does not fit (≈172 mm needed).

- Board about 150 × 90 mm (fits inside 160 × 100 with 2.4 mm walls + clearance), horizontal, on 4 × M3 standoffs.
- Front edge: 4 groups of (pot + 6.35 mm jack), plus a right-angle DPDT toggle on groups 2–4, side by side at ≈ 37.5 mm group pitch, shaft and jack centres at the same height above the PCB. No 3.5 mm jacks, no master volume (Gate 1).
- Rear edge: two USB-C receptacles, "USB" (data + power) and "5V DC" (aux, power-only), mid- or top-mount chosen in Phase 2, and the LED (light pipe or front-mounted LED: decided with the enclosure).
- These numbers become `mech/interface.yaml` at the start of Phase 4.
