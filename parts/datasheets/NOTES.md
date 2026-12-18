# Datasheet notes and land-pattern checks (Phase 2)

Datasheets were read from ti.com (symlink PDFs) plus the maker pages linked in `parts/bom_master.csv`. PDFs are not committed; the URLs are in the BOM.
Stock and part type were read on each JLCPCB part page on 2026-12-14 (`scripts/make_bom.py`, CHECKED_UTC).

## Footprint policy
1. Symbols for ICs come from easyeda2kicad (`hw/libs/lcsc/lcsc.kicad_sym`). Each pin number and name below was checked against the datasheet pin table.
2. Footprints come from the **KiCad 10 stock library** when one exists for the exact TI package code. Each was cross-checked against the EasyEDA import (`scripts/fp_report.py`) and the datasheet land pattern. In every case the two sources agree on pitch, pad count and row span to within 0.1 mm.
3. The EasyEDA footprint is used only where no stock footprint exists (pot), or where it carries JLC's placement polarity (LED).

| Part | Package code | Footprint used | Check |
|---|---|---|---|
| PCM2706CPJTR | TQFP-32 7×7 0.8 | Package_QFP:TQFP-32_7x7mm_P0.8mm | Stock and EasyEDA: 32 pads, 0.8 pitch, span 8.3/8.7 mm ✓ |
| PCM5102APWR | TSSOP-20 (PW) | Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm | 20 pads, 0.65 pitch, row span 5.7/5.9 mm ✓ |
| OPA1622IDRCR | VSON-10 **DRC0010J** | Package_SON:Texas_DRC0010J | Datasheet package DRC0010J = stock name. 10 × 0.24×0.6 pads at 0.5 mm; EP 1.65×2.4 mm (pad 11) ✓. EasyEDA EP was an odd custom polygon, so it was rejected |
| OPA1612AIDR | SOIC-8 | Package_SO:SOIC-8_3.9x4.9mm_P1.27mm | ✓ |
| TPS2553DBVR | SOT-23-6 | Package_TO_SOT_SMD:SOT-23-6 | 0.95 pitch ✓ |
| TPS2121RUXR | VQFN-HR-12 **RUX0012A** | Package_DFN_QFN:Texas_VQFN-HR-12_2x2.5mm_P0.5mm | TI land pattern: 4× 0.4×1.05 (pins 1, 2, 7, 8), 8× 0.2×0.6, 0.5 pitch, 2.3 / 1.35 / 0.7 spans. Stock and EasyEDA match exactly ✓ |
| LM27761DSGR | WSON-8 **DSG0008A** | Package_SON:Texas_DSG0008A_WSON-8-1EP_2x2mm_P0.5mm_EP0.9x1.6mm | 0.5 pitch, EP 0.9×1.6 (pad 9) in both sources ✓. The EasyEDA file name says P0.65, but its pads are at 0.5 |
| TPS7A2042P / TPS7A2033P | SOT-23-5 (DBV) | Package_TO_SOT_SMD:SOT-23-5 | ✓ |
| TPS3808G01DRVR | WSON-6 **DRV0006A** | Package_SON:WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm | 0.65 pitch, EP 1.0×1.6 (pad 7) in both sources ✓ |
| USBLC6-2SC6 (ST) | SOT-23-6 | Package_TO_SOT_SMD:SOT-23-6 | ✓ |
| AO3400A (Gate 2, was 2N7002) | SOT-23 | Package_TO_SOT_SMD:SOT-23 | Pins 1 G, 2 S, 3 D (lcsc symbol checked) ✓ |
| SMAJ6.0A (Gate 2) | SMA (DO-214AC) | Diode_SMD:D_SMA | Pad 1 = cathode ✓ (lcsc symbol SMAJ6.0A_C19077525: 1 = C, 2 = A) |
| X322512MSB4SI | 3225 4-pad | Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm | Identical to EasyEDA (1.2×1.4 pads, 2.2×1.7 spans). Pads 1/3 crystal, 2/4 GND ✓ |
| BLM21PG221SN1D | 0805 | Inductor_SMD:L_0805_2012Metric | ✓ |
| ~~KT-0603R~~ | rev A only | — | Replaced in rev B by XL-B1615OGW (see the rev B table below) |
| TYPE-C-31-M-12 | USB-C 16P | Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12 | Signal pads at 0.5 pitch, A1/B12 at ±3.25, A4/B9 at ±2.45, shell slots ±4.32 with 4.18 mm row offset. Matches EasyEDA. Stock has separate A1/B12 pads, so use the stock symbol `Connector:USB_C_Receptacle_USB2.0_16P` |
| NMJ6HCD2 | THT | Connector_Audio:Jack_6.35mm_Neutrik_NMJ6HCD2_Horizontal | Stock: T/R/S at 0, 6.35, 12.7; TN/RN/SN 16.23 behind; Ø1.4 drill. EasyEDA: same grid, Ø1.5 ✓. Body 18.2 mm wide |
| RK09712200HA / RK0971221Z0X | Alps RK097 dual | lcsc:RES-ADJ-TH_RK0971221XXX | Alps catalog drawing 2 (no switch): 6 × Ø1.0 holes, 2.5 mm grid, first column 5 mm from the mounting surface. Drawing 4 (switch): the same 6 holes plus 2 switch holes 6.25 mm behind them. The EasyEDA footprint (8 × Ø1.1) is drawing 4, so **both parts fit one footprint**. The stock KiCad RK097 dual has only the 6 holes |

## Circuit facts used (all from the datasheets)
- **PCM2706C**:
  - Strapping: FSEL = 0 → I²S (FUNC0 = LRCK, FUNC1 = BCK, FUNC2 = SCK, DOUT = data); TEST = 1; PSEL = 1 (bus powered); **HOST = 0 (100 mA descriptor, rev B: behind a bus-powered hub port, ADR-008)**.
  - Unused inputs: FUNC3 (I²S data in) and HID0–2 (LV-TTL, internal pull-downs) tied to DGND.
  - SSPND is a *suspend* flag (active low): it goes high at bus reset, not at configuration (DS §9.3.10; Gate 2 G2-01, R5.3/R6.6 reworded).
  - USB: D+ 1.5 k pull-up; 22 Ω series on D+/D−.
  - Crystal: 12 MHz with a 1 MΩ feedback resistor.
  - Decoupling: 1 µF on VCCP/VCCL/VCCR/VDD/VCOM; 10 µF on VBUS.
  - VOUTL/R unused (open).
  - Pin 15 DT: 1.5 k pull-up per fig. 35 (R9); confirmed at Gate 2 (G2-14).
- **PCM5102A**:
  - Decoupling: 0.1 µF + 10 µF on CPVDD/AVDD/DVDD; LDOO 0.1 µF.
  - CAPP–CAPM 2.2 µF; VNEG 2.2 µF.
  - Output filter 470 Ω + 2.2 nF.
  - DEMP = FLT = FMT = 0; XSMT = AMP_EN.
- **LM27761**:
  - Output: |VOUT| = 1.22 V × (1 + R1/R2), with R2 ≥ 50 kΩ. 220 k / 100 k → −3.90 V.
  - Caps: C1 1 µF, CIN 4.7 µF, CPOUT 10 µF (DS 7.2.2.5.1, higher-current use), COUT at the LDO pin 4.7 µF 0805 so ≥ 2.2 µF remains at 3.9 V bias (Gate 2 G2-08).
  - The datasheet gives no maximum COUT; each OPA1622 adds 100 nF + 1 µF on V−.
- **TPS2121**:
  - VREF 1.06 V.
  - XCOMP priority: PR1 = 0.4·V_AUX (15k/10k), **rev B: IN2, CP2, OV2 to GND (aux-only, single valid input, DS §9.4; G2B-14).**
  - OV1 43k/10k → 5.62 V nominal, 5.27–5.93 V worst case (Gate 2 G2-13: does not guarantee the LM27761 5.8 V abs max; ADR-007); OV2 = GND.
  - ST = GND ("connect to GND if not required").
  - ILM 82k ≈ 2 A max; SS 100 nF.
- **TPS2553**: EN active high, tied to IN; RILIM 59.0k **0.1 %** → 400/446/498 mA incl. tolerance (DS §8.5.1: equations exclude it; Gate 2 G2-03); FAULT open-drain.
- **TPS3808G01 (DRV)**:
  - SENSE threshold 0.405 V ±2 %; rev B: U15 330k/39k on **V_SYS** (aux-loss mute) and U20 330k/39k on **V_USB** (USB-loss mute, G2B-04), both → 3.83 V, release ≤ 4.10 V. SENSE and MR are rated to 7 V with VDD = 0 (DS abs max), so U20 tolerates V_USB with no aux.
  - CT 100 k to VDD → 300 ms delay.
  - U15 MR has an internal 90 k pull-up and is driven by **RAIL_EN** (push-pull SN74LVC1G17 from the SSPND diode-OR, rev B G3-01). U20 MR is tied to VDD. RESET pull-up 10 k to 3V3_A (off in suspend; Gate 2 G2-22).
- **OPA1622**: EN high = on (referred to the GND pin); thermal pad to V−; unity-gain stable; drives the jack directly; 1.0 k from OUT to −IN cancels IB × pot source resistance (IB 2.0 µA max, unipolar; IOS ±50 nA; Gate 2 G2-02, `scripts/dc_offset.py`).
- **USBLC6-2SC6 (ST)**: 1 I/O1, 2 GND, 3 I/O2, 4 I/O2, 5 VBUS, 6 I/O1.
- **Alps RK097**: pins ①②③ / 1 2 3 per gang; 2 = wiper. The 15A taper is referenced to pin 1 = CCW end → GND, pin 3 = signal in. From the drawing geometry: A = pin 3, W = pin 2, B = pin 1 (`pot_pad_map` in the netlist spec; reviewer agreed, G2-15). Confirm with the 3D render at Gate 3: a swap reverses the taper.

## Review items — status after Gate 2 (see docs/reviews/gate2.md)
1. PCM2706C DT pull-up: closed (G2-14, matches DS Fig. 35 R9).
2. LM27761 output capacitance: closed (G2-08, C36 → 4.7 µF 0805, C38 → 10 µF).
3. RK097 pad → taper mapping: geometric derivation confirmed by the reviewer (G2-15); final check with the 3D render at Gate 3.
4. Status LED (rev B XL-B1615OGW) pin-1 mark: check in the JLC placement preview at Gate 3/5 (G2-16).
5. Supply: PCM2706C (195) and RK09712200HA (133) are thin; re-check live stock right before ordering (G2-17).

## Rev B parts (Phase 2 v2, 2026-12-14)
| Part | Footprint | Check against the datasheet |
|---|---|---|
| CH334F C5187527 | `Package_DFN_QFN:QFN-24-1EP_4x4mm_P0.5mm_EP2.6x2.6mm` (stock) | DS §5.5: 4.0 × 4.0 body, 0.5 pitch, 0.25 lead width, EP 2.6 ± 0.2. The EasyEDA footprint (EP 2.8) is in `lcsc.pretty` but is not used. EP = pad 25 = GND. Pins as in DS §1.4 (checked against the symbol). |
| TPS2552DBVR C46506 | stock SOT-23-6 | DS pinout DBV: 1 IN, 2 GND, 3 EN#, 4 FAULT#, 5 ILIM, 6 OUT. |
| SN74LVC1G17DBVR C19829662 | stock SOT-23-5 | 1 NC, 2 A, 3 GND, 4 Y, 5 VCC (TI pinout; TECH PUBLIC clone). |
| BAT54C C916424 | stock SOT-23 | JSMSEMI DS p.1: 1 = anode, 2 = anode, 3 = common cathode. |
| ~~XL-A1615OGW C5349938~~ | not used | **Common cathode** (DS p.9 pin 2 "−", LCSC "Common Cathode"): rejected at G2B-01. |
| XL-B1615OGW C5349937 | `lcsc:LED_XINGLIGHT_XL-B1615OGW_1.6x1.5mm` (hand-drawn) | DS p.9: 2 = common anode "+", 1 = orange K (top-left), 4 = green K (top-right), 3 = white K (bottom-right). Pads 0.45 × 0.65 at x ±0.625, y ±0.475, from the DS recommended pattern (G2B-11). |
| 74LVC125APW,118 C6059 | `Package_SO:TSSOP-14_4.4x5mm_P0.65mm` | Nexperia DS 5.2: OE# 1/4/10/13, A 2/5/9/12, Y 3/6/8/11, GND 7, VCC 14. IOFF ±10 µA max at VCC = 0 (DS table 7). |
| SN74LVC1G17DCKR C10425 | `Package_TO_SOT_SMD:SOT-353_SC-70-5` | TI DS DCK: 1 NC, 2 A, 3 GND, 4 Y, 5 VCC. IOFF ±10 µA. |
| 2MD3T2B1M6RES C545196 | `lcsc:SW-TH_2MD3T2B1M6RES` | DS (M6 DPDT): 6 pins on a 2.54 grid, two rows 2.54 apart; holes 1.10 (DS Ø1.09); support pins 7/8. Which lever position closes 2-1/5-4 is checked on the sample (Phase 6 labels). |
