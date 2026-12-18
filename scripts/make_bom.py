#!/usr/bin/env python3
"""Generate parts/bom_master.csv from the line items below.

Rev B (ADR-008). Refs come from scripts/make_spec.py bom_groups(), so BOM and spec always agree.
New and multiplied parts (ICs, LED, toggle, crystal, diodes) were re-read on the LCSC API on CHECKED_UTC;
basic/extended from jlcsearch. Passive lines carry the Phase 2 figures of the same day. Re-verify before ordering: run scripts/check_bom.py, then refresh this file.
Phase 5 (2026-12-15): stock / price / CHECKED_UTC of every line were refreshed by `scripts/stock_check.py --apply`:
stock and 1-piece price are those of the line's procurement source, i.e. the JLCPCB parts library for the
JLC-assembled SMD lines and LCSC for the hand-assembled THT lines (jacks, toggles, pots). Report: out/fab/stock_check.md.
Footprints: KiCad stock libraries where a stock footprint exists (cross-checked against the
EasyEDA import and the datasheet land pattern, see parts/datasheets/NOTES.md); otherwise lcsc:*.
"""
import csv
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from make_spec import bom_groups  # noqa: E402  (refs come from the netlist spec generator)

CHECKED_UTC = "2026-12-15T13:44Z"
OUT = pathlib.Path(__file__).resolve().parent.parent / "parts" / "bom_master.csv"
TI = "https://www.ti.com/lit/ds/symlink/{}.pdf"
R0603, C0603, C0805 = ("Resistor_SMD:R_0603_1608Metric", "Capacitor_SMD:C_0603_1608Metric",
                       "Capacitor_SMD:C_0805_2012Metric")
UNIROYAL = ("UNI-ROYAL(Uniroyal Elec)", None)  # datasheet: the LCSC product page (filled in main)

# ref, value, description, mfr, mpn, lcsc, package, footprint, jlc_type, stock, price, datasheet, notes
# key (group from scripts/make_spec.py), value, description, mfr, mpn, lcsc, package, footprint, jlc_type, stock, price, datasheet, notes
ITEMS = [
    # ---- connectors / panel parts
    ("usb_c", "USB-C", "USB-C 16P receptacle: J1 rear 'USB' (data + hub/bridge power), J2 rear '5V DC' (power only)", "Korean Hroparts Elec", "TYPE-C-31-M-12",
     "C165948", "SMD+THT shell", "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", "Extended", 178168, 0.1862,
     "http://www.krhro.com/uploads/soft/180320/1-1P320120243.pdf", "R1.1/R5.5. Extended: no Basic USB-C 16P. J2 D+/D- not connected."),
    ("jack", "NMJ6HCD2", "6.35 mm stereo jack, switched, horizontal THT, chrome ferrule", "Neutrik", "NMJ6HCD2",
     "C368502", "THT", "Connector_Audio:Jack_6.35mm_Neutrik_NMJ6HCD2_Horizontal", "Extended", 1033, 3.3002,
     "https://www.neutrik.com/en/product/nmj6hcd2", "R3.1. THT allowed (R8.2). Switch contacts unused. Backup PJ-611 C309278."),
    ("pot", "10k 15A", "Dual-gang 10 kOhm log (15A) pot, 9 mm, horizontal, flat 20 mm shaft, no detent, no switch", "ALPSALPINE", "RK09712200HA",
     "C470545", "THT", "lcsc:RES-ADJ-TH_RK0971221XXX", "Extended", 133, 2.2269,
     "https://tech.alpsalpine.com/cms.media/product_catalog_rv_01_rk097_en_d953249ce7.pdf",
     "R3.2. Superset 8-hole footprint (switch version C22387186 drops in). Stock 133 >= 100 needed; re-check before order."),
    ("toggle", "2MD3 On-Off-On", "Sub-miniature DPDT toggle On-Off-On, right angle PC mount (M6), gold contacts, 10-48 bushing", "Dailywell", "2MD3T2B1M6RES",
     "C545196", "THT", "lcsc:SW-TH_2MD3T2B1M6RES", "Extended", 499, 1.708,
     "https://datasheet.lcsc.com/datasheet/pdf/1d0923b56d16c9dc4ebd781e04e66fe9.pdf",
     "R3.7 source select on outputs 2-4. Only right-angle DPDT at LCSC; On-Off-On centre = mute accepted by the user 2026-12-14. Gold contacts for low-level audio. Footprint matches DS M6 DPDT (2.54 grid, 1.09 holes)."),
    # ---- ICs
    ("usblc6", "USBLC6-2SC6", "USB 2.0 ESD array, upstream D+/D- and VBUS", "STMicroelectronics", "USBLC6-2SC6",
     "C7519", "SOT-23-6", "Package_TO_SOT_SMD:SOT-23-6", "Extended", 29720, 0.1613,
     "https://www.st.com/resource/en/datasheet/usblc6-2.pdf", "R6.3. Original ST part chosen over TECH PUBLIC clone C2827654."),
    ("efuse", "TPS2553DBVR", "Current-limited power switch (eFuse), USB VBUS, RILIM=59k", "Texas Instruments", "TPS2553DBVR",
     "C55266", "SOT-23-6", "Package_TO_SOT_SMD:SOT-23-6", "Extended", 14281, 0.5381, TI.format("tps2553"),
     "R5.3/R5.4/R6.4. Trip 400/446/498 mA (power_budget.py). All USB current flows through it."),
    ("pwrsw", "TPS2552DBVR", "Current-limited power switch, active-low EN: bridge VBUS from hub PWREN#, RILIM 82k", "Texas Instruments", "TPS2552DBVR",
     "C46506", "SOT-23-6", "Package_TO_SOT_SMD:SOT-23-6", "Extended", 7115, 0.5577, TI.format("tps2552"),
     "ADR-008/R5.3: bridges powered only after hub configuration. Active-low EN matches CH334 PWREN#. Same family/footprint as U2."),
    ("hub", "CH334F", "USB 2.0 4-port hub, MTT, ganged port power, QFN-24 4x4", "WCH", "CH334F",
     "C5187527", "QFN-24 4x4", "Package_DFN_QFN:QFN-24-1EP_4x4mm_P0.5mm_EP2.6x2.6mm", "Extended", 34204, 0.6229,
     "https://datasheet.lcsc.com/datasheet/pdf/77721fceaa29165ba79c58173b46c67f.pdf",
     "ADR-008 hub: MTT (DS 1.2), 85 mA max / 0.4 mA suspend (DS 4.2), GANG PWREN#/OVCUR#. Stock footprint matches DS 5.5 (EP 2.6, 0.5 pitch); EasyEDA EP 2.8 not used."),
    ("mux", "TPS2121RUXR", "Power mux used single-input: aux 5 V -> V_SYS, OV1 5.6 V, ILM ~1-2 A", "Texas Instruments", "TPS2121RUXR",
     "C485916", "VQFN-HR-12 2x2.5", "Package_DFN_QFN:Texas_VQFN-HR-12_2x2.5mm_P0.5mm", "Extended", 40340, 0.8479, TI.format("tps2121"),
     "R5.5/ADR-007/008. IN2 grounded (aux only); keeps OV cut-off and current limit."),
    ("ldo42", "TPS7A2042P", "LDO 4.2 V 300 mA, +4V2 analog rail", "Texas Instruments", "TPS7A2042PDBVR",
     "C2877861", "SOT-23-5", "Package_TO_SOT_SMD:SOT-23-5", "Extended", 2425, 0.3303, TI.format("tps7a20"),
     "R6.1/ADR-004. EN = RAIL_EN."),
    ("lm27761", "LM27761DSGR", "Inverting charge pump + LDO, -3.9 V analog rail", "Texas Instruments", "LM27761DSGR",
     "C129351", "WSON-8 2x2", "Package_SON:Texas_DSG0008A_WSON-8-1EP_2x2mm_P0.5mm_EP0.9x1.6mm", "Extended", 39916, 1.0957, TI.format("lm27761"),
     "R6.1/ADR-004. |VOUT| = 3.904 V. EP to GND."),
    ("ldo33", "TPS7A2033P", "LDO 3.3 V 300 mA: U6 3V3_D, U7 3V3_A, U17 3V3_HUB", "Texas Instruments", "TPS7A2033PDBVR",
     "C2862740", "SOT-23-5", "Package_TO_SOT_SMD:SOT-23-5", "Extended", 103740, 0.2074, TI.format("tps7a20"),
     "R6.2. U17 feeds CH334 V5/VDD33 in 'no internal LDO' mode (V_USB can be < 4.5 V)."),
    ("pcm2706c", "PCM2706CPJTR", "USB Audio Class 1 bridge, I2S out, bus powered (HOST low = 100 mA)", "Texas Instruments", "PCM2706CPJTR",
     "C2651268", "TQFP-32 7x7", "Package_QFP:TQFP-32_7x7mm_P0.8mm", "Extended", 195, 9.0197, TI.format("pcm2706c"),
     "R1.2/R1.3/ADR-001/008. 4 per board: stock 195 >= 100 needed but thin (20 units = 41 % of stock); buy first."),
    ("pcm5102a", "PCM5102APWR", "Stereo 32-bit DAC, 2.1 Vrms ground-centred out", "Texas Instruments", "PCM5102APWR",
     "C107671", "TSSOP-20", "Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm", "Extended", 799, 1.681, TI.format("pcm5102a"),
     "R2.2/ADR-002. One per source."),
    ("opa1612", "OPA1612AIDR", "Dual low-noise op amp, unity-gain source buffer", "Texas Instruments", "OPA1612AIDR",
     "C94590", "SOIC-8", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", "Extended", 10056, 1.2131, TI.format("opa1612"),
     "ADR-003. Buffer 1 drives up to 4 pots (2.5 kOhm), buffers 2-4 at most one."),
    ("opa1622", "OPA1622IDRCR", "Dual headphone driver op amp with EN, one per output", "Texas Instruments", "OPA1622IDRCR",
     "C2876559", "VSON-10 3x3 (DRC0010J)", "Package_SON:Texas_DRC0010J", "Extended", 2720, 2.9691, TI.format("opa1622"),
     "R3/ADR-003. Unity gain. Thermal pad (pin 11) to V-."),
    ("supervisor", "TPS3808G01DRVR", "Supervisor x2: U15 senses V_SYS (aux loss, MR = RAIL_EN), U20 senses V_USB (USB loss); 3.83 V, 300 ms delay, RESET wired onto AMP_EN", "Texas Instruments", "TPS3808G01DRVR",
     "C477447", "WSON-6 2x2", "Package_SON:WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm", "Extended", 2753, 0.9783, TI.format("tps3808"),
     "R4.4/R6.6, G2B-04. DRV pinout: 1 VDD, 2 SENSE, 3 CT, 4 MR, 5 GND, 6 RESET, 7 EP."),
    ("schmitt", "SN74LVC1G17DCKR", "Single Schmitt buffer, push-pull, IOFF: SSPND_ANY -> RAIL_EN (VCC = 3V3_D)", "Texas Instruments", "SN74LVC1G17DCKR",
     "C10425", "SC-70-5", "Package_TO_SOT_SMD:SOT-353_SC-70-5", "Extended", 34687, 0.1241, TI.format("sn74lvc1g17"),
     "G3-01 fix: push-pull RAIL_EN. G2B-02: genuine TI part, IOFF +-10 uA at VCC = 0 [DS elec. char.], so SSPND_ANY cannot back-power 3V3_D. DCK pinout 1 NC, 2 A, 3 GND, 4 Y, 5 VCC (DS)."),
    ("iso_buf", "74LVC125APW", "Quad buffer, 3-state, 5.5 V tolerant inputs, IOFF: I2S isolation USB domain -> DAC domain, one per source", "Nexperia", "74LVC125APW,118",
     "C6059", "TSSOP-14", "Package_SO:TSSOP-14_4.4x5mm_P0.65mm", "Extended", 51063, 0.1367,
     "https://datasheet.lcsc.com/datasheet/pdf/afac30e71dba4b76082cd4ce6ef1d804.pdf",
     "G2B-02 (user chose isolation buffers 2026-12-14): IOFF <= 10 uA at VCC = 0 V guaranteed (DS table 7), unlike TI SN74LVC125A whose DS gives no IOFF line. Pins: OE# 1/4/10/13, A 2/5/9/12, Y 3/6/8/11, GND 7, VCC 14 (DS 5.2)."),
    ("nfet", "AO3400A", "N-MOSFET logic level (Vth max 1.45 V): Q1 green LED, Q2 orange LED, Q3 orange inhibit", "Alpha & Omega Semicon", "AO3400A",
     "C20917", "SOT-23", "Package_TO_SOT_SMD:SOT-23", "Basic", 1337231, 0.0781,
     "https://datasheet.lcsc.com/datasheet/pdf/130876b936da464599428c58fd8de8f6.pdf", "R7.1. Pins 1 G, 2 S, 3 D."),
    ("tvs", "SMAJ6.0A", "TVS 6.0 V standoff, 400 W, unidirectional: D1 USB VBUS, D2 aux VBUS", "R+O (hongjiacheng)", "SMAJ6.0A",
     "C19077525", "SMA", "Diode_SMD:D_SMA", "Extended", 137744, 0.0384,
     "https://datasheet.lcsc.com/datasheet/pdf/f3d2c9df3269749880b305befd579c39.pdf", "R6.3. VRWM 6.0 V (G2-12). Clamp exceeds TPS2553 7 V abs max at full surge: accepted residual risk. Pin 1 = K. Brand per LCSC (G3-05)."),
    ("led3c", "XL-B1615OGW", "3-colour LED 1615, COMMON ANODE: orange + green used (white unused)", "XINGLIGHT", "XL-B1615OGW",
     "C5349937", "SMD-4P 1.6x1.5", "lcsc:LED_XINGLIGHT_XL-B1615OGW_1.6x1.5mm", "Extended", 2385, 0.039,
     "https://datasheet.lcsc.com/datasheet/pdf/8f61493c9057a597b63aa8498a26885c.pdf",
     "R7.1. G2B-01: the XL-A variant is common cathode; XL-B is the common-anode version (DS p.9, LCSC 'Common Anode'). Orange 602 nm is the amber colour. Footprint drawn from the DS recommended pattern (G2B-11)."),
    ("bat54c", "BAT54C", "Dual Schottky, common cathode: diode-OR of the 4 SSPND outputs", "JSMSEMI", "BAT54C",
     "C916424", "SOT-23", "Package_TO_SOT_SMD:SOT-23", "Extended", 669390, 0.0087,
     "https://datasheet.lcsc.com/datasheet/pdf/1c4700b48cd023ce038e0bcf313fb788.pdf", "ADR-008 RAIL_EN = any SSPND. No Basic BAT54C. Pins 1/2 A, 3 K (DS p.1)."),
    ("ferrite", "220R@100MHz", "Ferrite bead 0805, 2 A, 45 mOhm DCR: FB1 USB VBUS, FB2 aux VBUS", "Murata Electronics", "BLM21PG221SN1D",
     "C85840", "0805", "Inductor_SMD:L_0805_2012Metric", "Extended", 644482, 0.0266,
     "https://www.murata.com/en-us/products/productdetail?partno=BLM21PG221SN1D", "R6.3. Basic GZ2012D601TF rejected: 300 mOhm DCR."),
    ("xtal", "12MHz", "Crystal 12 MHz, CL 20 pF, 3225 4-pad: Y2 hub, Y101-Y401 bridges", "YXC Crystal Oscillators", "X322512MSB4SI",
     "C9002", "3225-4P", "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm", "Basic", 261725, 0.093,
     "https://datasheet.lcsc.com/datasheet/pdf/a84bd8d530dd46e4b0f6d0ee59d8a89c.pdf", "PCM2706C and CH334 need 12 MHz. Hub has internal load caps (~11 pF eff.): est. +80 ppm pull, inside USB +-500 ppm; Basic part avoids a fee."),
    # ---- resistors 0603 1 %
    ("r5k1", "5.1k", "Resistor 0603 1% (CC1/CC2 Rd on J1 and J2)", *UNIROYAL[:1], "0603WAF5101T5E", "C23186", "0603", R0603, "Basic", 13611548, 0.0015, UNIROYAL[1], "R1.1/R5.2 USB-C sink Rd."),
    ("r22", "22R", "Resistor 0603 1%: bridge D+/D- series, I2S series damping, OPA1612 output isolation", *UNIROYAL[:1], "0603WAF220JT5E", "C23345", "0603", R0603, "Basic", 5640222, 0.0014, UNIROYAL[1], "PCM2706C ref. design; OPA1612 DS 8.4 (G2-11)."),
    ("r1k5", "1.5k", "Resistor 0603 1%: bridge D+ pull-up, DT pull-up", *UNIROYAL[:1], "0603WAF1501T5E", "C22843", "0603", R0603, "Basic", 2768718, 0.0015, UNIROYAL[1], "D+ full-speed pull-up [USB 2.0]; DT per PCM2706C fig. 35."),
    ("r1m", "1M", "Resistor 0603 1%, bridge crystal feedback", *UNIROYAL[:1], "0603WAF1004T5E", "C22935", "0603", R0603, "Basic", 5598468, 0.0016, UNIROYAL[1], "PCM2706C crystal circuit [DS]."),
    ("r59k", "59k 0.1%", "Resistor 0603 0.1% 25 ppm, TPS2553 ILIM", "YAGEO", "RT0603BRD0759KL", "C705787", "0603", R0603, "Extended", 16188, 0.0287, None, "G2-03: 0.1 % keeps max trip <= 500 mA. Extended justified: no Basic 0.1 %."),
    ("r10k", "10k", "Resistor 0603 1%: eFuse FAULT pull-up, AMP_EN pull-up, PR1/OV1 bottoms, buffer input series, PWREN# pull-up", *UNIROYAL[:1], "0603WAF1002T5E", "C25804", "0603", R0603, "Basic", 43202545, 0.0017, UNIROYAL[1], "Divider bottoms and pull-ups."),
    ("r100k", "100k", "Resistor 0603 1%: SSPND_ANY / RAIL_EN pull-downs, LM27761 R2, TPS3808 CT, orange gate R", *UNIROYAL[:1], "0603WAF1003T5E", "C25803", "0603", R0603, "Basic", 17812392, 0.002, UNIROYAL[1], "CT 100k = 300 ms [TPS3808 DS]; LM27761 R2 >= 50k [DS]."),
    ("r15k", "15k", "Resistor 0603 1%, TPS2121 PR1 top", *UNIROYAL[:1], "0603WAF1502T5E", "C22809", "0603", R0603, "Basic", 2619660, 0.0029, UNIROYAL[1], "PR1 = 0.4 x V_AUX."),
    ("r43k", "43k", "Resistor 0603 1%, TPS2121 OV1 top", *UNIROYAL[:1], "0603WAF4302T5E", "C23172", "0603", R0603, "Extended", 208552, 0.0016, UNIROYAL[1], "OV1 5.62 V. Extended justified: Basic 39k/47k give 5.19/6.04 V."),
    ("r82k", "82k", "Resistor 0603 1%: TPS2121 ILM, TPS2552 ILIM", *UNIROYAL[:1], "0603WAF8202T5E", "C23254", "0603", R0603, "Basic", 711070, 0.0022, UNIROYAL[1], "ILM ~1.0/1.5/2.0 A; TPS2552 287/365 mA min/max vs 184 mA bridge load."),
    ("r220k", "220k", "Resistor 0603 1%, LM27761 R1", *UNIROYAL[:1], "0603WAF2203T5E", "C22961", "0603", R0603, "Basic", 648134, 0.0015, UNIROYAL[1], "|VOUT| = 3.904 V."),
    ("r330k", "330k", "Resistor 0603 1%, TPS3808 SENSE top: R29 on V_SYS, R54 on V_USB", *UNIROYAL[:1], "0603WAF3303T5E", "C23137", "0603", R0603, "Basic", 631013, 0.0017, UNIROYAL[1], "Trip 0.405 x 369/39 = 3.83 V: aux-loss mute (R29) and USB-loss mute (R54)."),
    ("r39k", "39k", "Resistor 0603 1%, TPS3808 SENSE bottom (R30, R55)", *UNIROYAL[:1], "0603WAF3902T5E", "C23153", "0603", R0603, "Basic", 615058, 0.0018, UNIROYAL[1], "See R29/R54."),
    ("r470", "470R", "Resistor 0603 1%, PCM5102A output RC filter", *UNIROYAL[:1], "0603WAF4700T5E", "C23179", "0603", R0603, "Basic", 4171363, 0.002, UNIROYAL[1], "470 Ohm + 2.2 nF [PCM5102A DS]."),
    ("r4k7", "4.7k", "Resistor 0603 1%: attenuator series/shunt, green LED", *UNIROYAL[:1], "0603WAF4701T5E", "C23162", "0603", R0603, "Basic", 17458798, 0.0016, UNIROYAL[1], "x0.4762 -> 1.000 Vrms (R3.6); green LED 0.45 mA (green ~10x brighter than orange)."),
    ("r2k2", "2.2k", "Resistor 0603 1%: pot-input bleed to GND on outputs 2-4 (toggle centre = off)", *UNIROYAL[:1], "0603WAF2201T5E", "C4190", "0603", R0603, "Basic", 5369375, 0.0015, UNIROYAL[1], "R3.7/R6.6: off position silent, DC offset 4.75 mV (dc_offset.py --rx 2200); BUF1 worst load 567 Ohm."),
    ("r1k", "1.0k", "Resistor 0603 1%: OPA1622 feedback, orange LED", *UNIROYAL[:1], "0603WAF1001T5E", "C21190", "0603", R0603, "Basic", 32785358, 0.0015, UNIROYAL[1], "G2-02 DC offset 4.71 mV (dc_offset.py); orange LED 2.9 mA."),
    # ---- capacitors
    ("c100n", "100nF", "MLCC 0603 50 V X7R: local decoupling, TPS2121 SS", "YAGEO", "CC0603KRX7R9BB104", "C14663", "0603", C0603, "Basic", 34117146, 0.0071, "https://datasheet.lcsc.com/datasheet/pdf/23ccee80ee542e7cf156a772bb589942.pdf", "Decoupling at every IC supply pin."),
    ("c1u", "1uF", "MLCC 0603 50 V X5R: bridge regulators, LDO inputs, LM27761 flying, OPA1622 V-, hub V5", "Samsung Electro-Mechanics", "CL10A105KB8NNNC", "C15849", "0603", C0603, "Basic", 14222182, 0.0087, "https://datasheet.lcsc.com/datasheet/pdf/02336ea48ea44ca18c72517dd3cb7b47.pdf", "PCM2706C 1 uF [DS]; LM27761 C1 [DS]; CH334 V5 1 uF [DS 1.4]."),
    ("c2u2", "2.2uF", "MLCC 0603 16 V X5R: PCM5102A CAPP-CAPM, VNEG", "Samsung Electro-Mechanics", "CL10A225KO8NNNC", "C23630", "0603", C0603, "Basic", 2872889, 0.0081, "https://datasheet.lcsc.com/datasheet/pdf/02336ea48ea44ca18c72517dd3cb7b47.pdf", "PCM5102A 2.2 uF [DS]."),
    ("c4u7", "4.7uF", "MLCC 0805 25 V X5R: LM27761 VOUT/VIN, V_USB, bridge VBUS, OPA1622 V+", "Samsung Electro-Mechanics", "CL21A475KAQNNNE", "C1779", "0805", C0805, "Basic", 1748001, 0.0203, "https://datasheet.lcsc.com/datasheet/pdf/02336ea48ea44ca18c72517dd3cb7b47.pdf", "LM27761 [DS 7.2.2.5] (G2-08)."),
    ("c10u", "10uF", "MLCC 0805 25 V X5R: CP_OUT, aux in, V_SYS, LDO outputs, DAC CPVDD/AVDD/DVDD, hub VDD33", "Samsung Electro-Mechanics", "CL21A106KAYNNNE", "C15850", "0805", C0805, "Basic", 8662669, 0.0221, "https://datasheet.lcsc.com/datasheet/pdf/02336ea48ea44ca18c72517dd3cb7b47.pdf", "LM27761 CPOUT 10 uF [DS] (G2-08); CH334 VDD33 10 uF [DS 1.4]."),
    ("c22u", "22uF", "MLCC 0805 25 V X5R: V_SYS bulk at U3 OUT", "Samsung Electro-Mechanics", "CL21A226MAQNNNE", "C45783", "0805", C0805, "Basic", 3868845, 0.0737, "https://datasheet.lcsc.com/datasheet/pdf/02336ea48ea44ca18c72517dd3cb7b47.pdf", "V_SYS bulk."),
    ("c33p", "33pF", "MLCC 0603 50 V C0G: bridge crystal load", "Samsung Electro-Mechanics", "CL10C330JB8NNNC", "C1663", "0603", C0603, "Basic", 1129352, 0.0089, "https://datasheet.lcsc.com/datasheet/pdf/02336ea48ea44ca18c72517dd3cb7b47.pdf", "CL 20 pF: 2 x (20 - ~3.5 pF stray) = 33 pF."),
    ("c2n2", "2.2nF", "MLCC 0603 50 V C0G: PCM5102A output RC filter", "YAGEO", "CC0603JRNPO9BN222", "C107043", "0603", C0603, "Extended", 167517, 0.0124, "https://datasheet.lcsc.com/datasheet/pdf/4eca2bb4b507f1633db47e922d632b95.pdf", "Extended justified: no Basic 2.2 nF C0G."),
]

COLS = ["ref", "value", "description", "mfr", "mpn", "lcsc", "package", "footprint", "jlc_type", "stock",
        "unit_price_usd", "qty", "checked_utc", "datasheet_url", "lcsc_url", "notes"]


def expand(refs):
    out = []
    for part in refs.split(","):
        if "-" in part:
            a, b = part.split("-")
            pre = a.rstrip("0123456789")
            out += [f"{pre}{i}" for i in range(int(a[len(pre):]), int(b[len(pre):]) + 1)]
        else:
            out.append(part)
    return out


def main():
    OUT.parent.mkdir(exist_ok=True)
    seen = set()
    with OUT.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLS)
        groups = bom_groups()
        assert set(groups) == {it[0] for it in ITEMS}, (set(groups) ^ {it[0] for it in ITEMS})
        for it in ITEMS:
            key, val, desc, mfr, mpn, lcsc, pkg, fp, typ, stock, price, ds, notes = it
            refs = sorted(groups[key], key=lambda r: (r.rstrip("0123456789"), int(r[len(r.rstrip("0123456789")):])))
            dup = seen.intersection(refs)
            assert not dup, f"duplicate refs {dup}"
            seen.update(refs)
            w.writerow([" ".join(refs), val, desc, mfr, mpn, lcsc, pkg, fp, typ, stock, price, len(refs), CHECKED_UTC,
                        ds or f"https://www.lcsc.com/product-detail/{lcsc}.html", f"https://www.lcsc.com/product-detail/{lcsc}.html", notes])
    print(f"wrote {OUT} ({len(ITEMS)} lines, {len(seen)} placed parts)")


if __name__ == "__main__":
    main()
