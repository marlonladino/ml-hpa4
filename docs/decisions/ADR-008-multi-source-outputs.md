# ADR-008: Four USB audio sources with per-output source toggles

Status: **accepted. Gate 1 re-approved by the user on 2026-12-14**, with a two-colour status LED (R7.1). The user chose the direction on 2026-12-14. This ADR supersedes the single-DAC chain of ADR-001/002/007 where they conflict.

## Context
The user wants this routing:
- Output 1 always plays source 1.
- Output *n* (n = 2…4) plays either source 1 or source *n*, picked with a front-panel toggle switch.

Rev A had one USB stream and one DAC, so there was no second source to choose. The user's answers on 2026-12-14:
1. **Source:** four separate USB audio devices behind an on-board USB hub. The host sees 4 driverless sound cards.
2. **Switch:** a panel DPDT toggle, one per output 2–4.
3. **Power:** the aux 5 V input becomes **required for audio**. USB powers only the hub and the four bridges.

## Options considered for the source

| Option | Result |
|---|---|
| **Hub + 4 × PCM2706C (UAC1)** | **Chosen.** No firmware. Each bridge is the part already verified in Phase 2. Driverless on every OS. About 30 more parts. |
| One 8-channel UAC2 bridge + 4 DACs | No fixed-function UAC2 bridge was in stock (ADR-001). XMOS needs firmware, which R1.3 rules out. |
| Analog line inputs on outputs 2–4 | The user did not choose it. |

## Options considered for power (worst case, `scripts/power_budget.py`)

| Item | Current |
|---|---|
| Hub + 4 bridges | 274 mA |
| DACs, buffers and drivers: idle | 216 mA |
| DACs, buffers and drivers: 32 Ω full-scale on all 8 channels | 441 mA |
| **USB-only total: idle** | **≈ 490 mA** |
| **USB-only total: worst case** | **≈ 715 mA** |

The eFuse trips at 400 mA minimum, so USB-only power cannot work on a standard 500 mA port, even at idle. The options were:
- **aux required** (chosen);
- USB-C current detection (≥ 1.5 A Rp) with a higher eFuse limit (not chosen).

## Decision

### USB
- **USB topology:** J1 → ESD → **4-port USB 2.0 hub IC** → 4 × PCM2706C, one per downstream port, on board and non-removable.
  - **Hub requirements for Phase 2**, from the datasheet:
    - **multi-TT (MTT)**. Four full-speed isochronous streams behind a single-TT hub share one 12 Mbit/s TT. Linux xHCI is known to refuse such configurations with "not enough bandwidth".
    - operating current ≤ 90 mA, suspend ≤ 1.0 mA;
    - ganged port-power control output;
    - in stock ≥ 5×.
  - **Candidates:**
    - WCH CH334 family (C4154405 CH334R QSOP-16, 23 k; C5187527 CH334F QFN-24, 35 k; LCSC lists 85 mA / 0.4 mA). MTT and crystal still need to be checked; the WCH site did not serve the datasheet to the fetcher.
    - Genesys GL852G (C7501404, MTT; LCSC lists 100 mA / 2.5 mA, so it fails the limits unless the datasheet says otherwise).
    - FE1.1s / GL850G / SL2.1A are single-TT, so they are fallbacks only.
- **Bridges:**
  - **HOST pin = low**, which makes each bridge declare 100 mA (DS pin table: "low: 100 mA, high: 500 mA"). A bus-powered hub port only grants 100 mA (USB 2.0 §11.13). With HOST high, the host would refuse to configure the bridges.
  - PSEL = high (bus-powered).
  - Each bridge has its own 12 MHz crystal.
  - Bridge VBUS is switched by the hub's ganged port-power output through one load switch. Only the hub draws current before configuration (target < 100 mA).
- **Naming on the host:** all four bridges present the TI default descriptors ("USB Audio DAC"). Hosts tell them apart by port location, which is fixed on the board. The user may need to rename them once in the OS (macOS Audio MIDI Setup, Windows Sound settings). Custom names would need the PCM2706C external-ROM mode and an own VID/PID, which is not planned. This is risk K10.

### Audio path
- **Audio path per source *n*:** PCM2706C *n* → PCM5102A *n* → attenuator (×0.476) → OPA1612 buffer *n* (G = +1) → **SRC*n*_L/R**.
- **Routing:**
  - Output 1 pot ← SRC1.
  - Output *n* pot ← DPDT toggle SW*n* (common), with throw "1" = SRC1 and throw "*n*" = SRC*n*.
  - The toggle sits **before** the volume pot, so the driver stage is unchanged.
  - Load on the BUF1 output is at most 4 pots in parallel (2.5 kΩ), the same as rev A. BUF2–4 drive at most one pot.
  - *(Superseded in Phase 2 v2: the toggle is On-Off-On, so each pot input on outputs 2–4 gets a 2.2k bleed to GND; see below.)* Original text: no bleed resistors are needed. The pot keeps the OPA1622 input referenced to GND through the pot track during the break-before-make gap. The click is set by the DC difference between two buffers (< 1 mV, ground-centred chain).
- **Toggle:** a right-angle PCB-mount DPDT miniature toggle, so the lever points through the front panel like the pot shafts.
  - LCSC candidates: **C545196** 2MD3T2B1M6RES, right angle, 524 in stock. Need for 20 units = 60, so it passes the 5× rule.
  - Vertical alternatives: C496170, C908268. Verify in Phase 2.
  - Through-hole, which R8.2 allows for panel controls.

### Power, sequencing and output level
- **Power:**
  - V_USB (behind TPS2553, ≤ 500 mA) feeds **only** the hub and the four bridges.
  - V_SYS comes **only from the aux "5V DC" input**, through the existing protection (ferrite, TVS, TPS2121 used for OV cut-off and ILM). It feeds 3V3_D, 3V3_A, +4.2 V and −3.9 V.
  - The TPS2121 IN2 (USB) path is dropped. Phase 2 may replace TPS2121 with a single-input 5 V eFuse with OVP.
- **Sequencing:**
  - RAIL_EN = (any SSPND high) AND aux present. This guarantees a defined low when no host or no aux is present, which answers Gate 3 finding G3-01 by design.
  - AMP_EN = RAIL_EN, held for 300 ms after the rails are good (TPS3808). Fast fall on aux loss (U15 on V_SYS) and on USB loss (second TPS3808, U20, on V_USB; Phase 2 v2, G2B-04).
  - Without aux, the host still sees the 4 devices, but the outputs stay off. A two-colour LED shows it: green = outputs enabled, amber = USB link active but no aux (R7.1, Gate 1).
- **Max output** stays 1.0 Vrms (ADR-005). The aux side has ample margin: 441 mA against the 1.0 A minimum limit.

## Consequences
- **Requirements:** R1.2, R2.2, R3.7 (new), R4.3, R4.4, R5.1, R5.3, R5.5, R6.6, R7.1 and R7.2 change. See the change log in `requirements.md`.
- **Phase 2 rework:**
  - hub selection, the bridge-VBUS load switch and the RAIL_EN logic;
  - 3 more PCM2706C. **Supply risk K7 grows.** LCSC had 195 on 2026-12-14 and the board now uses 4 per unit. The `check_bom.py` rule (5 units × 5) needs 100, so it still passes. A 20-unit run needs 80, which is 41 % of stock, so buy the bridges first. There is no second source at LCSC (PCM2704C has no I²S output);
  - 3 more PCM5102A, OPA1612 and crystals; 3 toggles;
  - netlist spec v2.
- **Phase 3 rework:** new sheets. As built (Phase 3 v2, 13 pages): root, `usb_power`, `usb_hub`, `power_rails`, `sequencing_ui`, `source_1..4` (bridge + I²S isolation + DAC + buffer per source) and `headphone_out_1..4` (toggle on outputs 2–4, pot, driver, jack). The originally planned `usb_audio_bridge_x4` / `dac_x4` / `source_select` split was replaced by one sheet per source and the toggle on each output sheet (G3B-08b).
- **Board area and front panel:** each front group (37.5 mm pitch) now holds a jack, a pot and a toggle. Board area grows by about 3 × (bridge + crystal + DAC + buffer) plus the hub, about 25 cm² of parts and routing. A fit check against the 150 × 90 mm board happens at Phase 4 placement. Bottom-side SMT may be needed.
- **USB-only operation is no longer possible.** This is a deliberate change of R5.1, approved by the user on 2026-12-14.

## Phase 2 v2 implementation (2026-12-14)
- **Hub:** WCH CH334F (C5187527), QFN-24 4×4. It is MTT (DS §1.2): 85 mA typical with 4 HS downstream, 25 mA typical with 4 FS (DS §4.2 gives no maximum), 0.4 mA suspend. Port power is ganged, with PWREN# and OVCUR#. PSELF is tied low, so the hub is bus-powered. V5 and VDD33 run from their own TPS7A2033 (`3V3_HUB`), because V_USB can be below the 4.5 V that the internal LDO needs. There are no external crystal caps (they are internal). GL852G was rejected: 100 mA, 2.5 mA suspend. Footprint: KiCad stock `QFN-24-1EP_4x4mm_P0.5mm_EP2.6x2.6mm`, which matches DS §5.5.
- **Bridge power:** TPS2552 (C46506). Its active-low EN is driven by the hub's PWREN#, with a 10k pull-up so the bridges stay off before configuration. RILIM 82k gives 287–365 mA. Its 135 mΩ max RDS(on) brings the PCM2706C VBUS worst case to **4.326 V**, against a 4.35 V minimum. It is the same class of deviation as G2-06, and **the user accepted it on 2026-12-14** (power_budget.py, bench B15).
- **RAIL_EN (fixes G3-01):** the four SSPND outputs are diode-ORed with 2 × BAT54C into a 74LVC1G17 Schmitt buffer, powered from 3V3_D, with a 10k series resistor in front. The output is push-pull, so RAIL_EN is low whenever no host is active or aux is absent.
- **Mute paths:** the TPS3808 senses V_SYS at a 3.83 V trip. If aux is lost, the outputs mute in ≈0.26 ms. If USB is lost, V_BR collapses, then SSPND, RAIL_EN and finally MR, in ≈0.56 ms (assumes the bridge load, bench B18).
- **Status LED:** XINGLIGHT **XL-B1615OGW (C5349937)**, common anode (pin 2) on V_USB. The XL-A1615OGW first chosen is common cathode and would never light (Gate 2 rev B G2B-01). Pins: 1 orange K, 4 green K, 3 white K. Green (Q1, AMP_EN) runs at 0.45 mA and orange (Q2) at 2.9 mA. The orange gate comes from SSPND_ANY through 100k and is pulled low by Q3 when 3V3_D is up (aux present). The white chip is not used. Footprint drawn from the datasheet's recommended pattern (G2B-11).
- **Toggle:** Dailywell 2MD3T2B1M6RES (C545196), On-Off-On with gold contacts. It is the only right-angle DPDT at LCSC. The user accepted that the centre position mutes (R3.7). A 2.2k bleed resistor from each pot input to GND keeps the off position silent and keeps the DC offset at 4.75 mV, under the 5 mV limit (`dc_offset.py`). With all three toggles on source 1, buffer 1 sees 567 Ω. Support pins 7/8 connect to GND for ESD.
- **Spec and BOM** are now generated from one place (`scripts/make_spec.py`; `make_bom.py` imports its ref groups). Refdes ranges: 1–99 global, 100s–400s sources 1–4, 500s–800s outputs 1–4.
- **Gate 2 rev B response (2026-12-14):**
  - **I²S isolation (G2B-02, user's choice):** each source gets a Nexperia 74LVC125APW (C6059) powered from 3V3_D, between the bridge outputs and the DAC. IOFF is ≤ 10 µA at VCC = 0 and the inputs are 5.5 V tolerant, so a streaming bridge cannot back-power the DAC domain when aux is absent. U19 is now the genuine TI SN74LVC1G17DCKR (C10425), which has a guaranteed IOFF.
  - **USB-loss mute (G2B-04):** second TPS3808 (U20) on 3V3_D, SENSE = V_USB × 39/369 (3.69–3.98 V), RESET wired onto AMP_EN. It mutes in 0.47 ms at 80 mA minimum load, without depending on the bridge's POR.
  - **Suspend (G2B-03):** the honest total is 2.70 mA (2.74 mA in the current `power_budget.py`, final audit F-05). The PWREN# pull-up is now 100k. The user changed R5.3 to ≤ 3.0 mA.
  - **OVCUR# (G2B-07):** 10k pull-up to 3V3_HUB.
