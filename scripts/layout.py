"""Part placement for gen_schematic.py (rev B, ADR-008). Only positions live here; every connection comes
from design/netlist_spec.yaml, every field from parts/bom_master.csv.

Coordinates in mm on the 1.27 mm grid (A3 = 420 x 297, A4 = 297 x 210). Signal flow left -> right,
supplies at the top (power symbols point up), GND at the bottom.
Symbol orientation cheat-sheet (rot = CCW degrees):
  Device:R / Device:C rot 0: pin 1 top (y-3.81), pin 2 bottom (y+3.81); rot 90: pin 1 left, pin 2 right.
  SMAJ TVS rot 270: cathode (1) up, anode (2) down (+-5.08).
  BLM21 ferrite rot 0: pin 1 left, pin 2 right (+-5.08).
  AO3400A rot 0: G left (x-5.08), D up (x+2.54, y-5.08), S down (x+2.54, y+5.08).
  XL-B1615OGW rot 90: anode 2 up (x-1.27, y-5.08); cathodes down: 4 green (x-8.89), 3 white (x-1.27),
  1 orange (x+6.35), all at y+5.08.
  BAT54C rot 0: A1 left (x-7.62), A2 right (x+7.62), K down (y+5.08).
  SN74LVC1G17 rot 270: A left (x-8.89, y), NC (y-2.54), GND (y+2.54); VCC right (x+7.62, y-2.54), Y (y+2.54).
  2MD3 toggle rot 270: throws left (x-3.81): 8 GND y-7.62, 1 y-5.08, 3 y, 4 y+2.54, 6 y+7.62, 7 GND y+10.16;
  commons right (x+3.81): 2 y-2.54, 5 y+5.08.
  RK09 pot rot 180: A1/A2 left (x-5.08, y-+2.54), B1/B2 right, W1 up (y-7.62), W2 down (y+7.62).
  PCM5102A rot 180: I2S inputs on the left, OUTL/OUTR on the right.  CH334F rot 180: upstream port left,
  downstream ports right.
Parts placed pin-tip to pin-tip connect directly; s.w() draws a wire between two pin tips; s.o() overrides the
stub direction / kind of one pin (e.g. a side power pin turned into a power symbol above or below the IC).
s.dnote(ic, caps) writes the "which cap at which pin" note, generated from the spec (Gate 3 G3-08a).
"""

FB_FIELDS = ((0, -4.45, None), (0, 2.79, None))
USB_FIELDS = ((-6.35, -19.69, None), (3.81, -19.69, None))
SRC_REF = lambda k, i: f"{100 * k + i:d}"  # noqa: E731  k01..k99 -> 101.. (source k)
OUT_REF = lambda n, i: f"{100 * (4 + n) + i:d}"  # noqa: E731  output n -> 501.. 801..


def divider(s, top, bot, x, y, stub=5.08):
    """Vertical divider: 'top' at (x, y), 'bot' directly below, pins touching; label to the right."""
    s.p(top, x, y)
    s.p(bot, x, y + 7.62)
    s.o(f"{top}.2", dir="right", stub=stub)


def hres(s, ref, x, y):
    """Horizontal resistor: pin 1 left, pin 2 right."""
    s.p(ref, x, y, 90, fields=((0, -2.54, None), (0, 2.54, None)))


def caps(s, refs, x, y, dx=10.16):
    for i, r in enumerate(refs):
        s.p(r, x + i * dx, y)


def pwr_up(s, *keys, stub=2.54):
    for k in keys:
        s.o(k, dir="up", kind="pwr", stub=stub)


def gnd_down(s, *keys, stub=2.54):
    for k in keys:
        s.o(k, dir="down", kind="pwr", stub=stub)


def build_sheets(Sheet):
    sheets = []

    # ================================================================ usb_power
    s = Sheet("usb_power", "USB input, aux input, protection, eFuse, aux power path", "A3", 2)
    s.desc = ("J1 USB-C data + bus power: TVS, USBLC6,\nTPS2553 eFuse 400/446/498 mA -> V_USB (hub + bridges)\n"
              "J2 USB-C '5V DC' aux: TVS, TPS2121\n-> V_SYS (all audio rails)\nout: V_USB, V_SYS, USB_DP_J/DN_J")
    s.note("USB INPUT (rear 'USB'): data + bus power for the hub and the four USB bridges only", 20.32, 22.86, 2.0)
    s.note("J1 VBUS: TVS D1 + USBLC6 (U1) clamp at the connector -> ferrite FB1 -> TPS2553 eFuse U2 "
           "(RILIM 59.0k 0.1 % -> trip 400/446/498 mA) -> V_USB (usb_hub sheet: hub LDO U17, bridge switch U18;\n"
           "sequencing_ui sheet: USB-loss supervisor U20 sense divider, status LED anode). D+/D- (both plug orientations joined) pass through the USBLC6 "
           "to the hub upstream port.", 20.32, 27.94)
    y0 = 71.12
    s.p("J1", 35.56, y0, fields=USB_FIELDS)
    s.p("R1", 81.28, y0 - 3.81)
    s.p("R2", 96.52, y0 - 3.81)
    s.p("D1", 111.76, y0 - 3.81, 270)
    s.p("C20", 127.0, y0 - 3.81)
    s.p("U1", 177.8, y0)
    s.p("FB1", 232.41, 53.34, fields=FB_FIELDS)
    s.p("C43", 254.0, 71.12)
    s.p("C1", 269.24, 71.12)
    s.p("U2", 322.58, 66.04)
    s.p("R16", 289.56, 88.9)
    s.p("R15", 358.14, 81.28)
    s.p("C2", 375.92, 81.28)
    s.p("C45", 391.16, 81.28)
    s.dnote("U2", ["C43", "C1", "C2", "C45"], 335.28, 96.52)
    for i, net in enumerate(("VBUS_J1", "VBUS_F", "V_USB", "EFUSE_FAULT")):
        s.tp(net, 165.1 + i * 22.86, 119.38)
    s.flag("VBUS_F", 259.08, 119.38)

    s.note("AUX INPUT (rear '5V DC', power only, required for audio) -> TPS2121 used as a single-input switch",
           20.32, 137.16, 2.0)
    s.note("IN1 = V_AUX; IN2, CP2, OV2 tied to GND (aux-only power path, ADR-008). PR1 = 0.4 x V_AUX via R22/R19; "
           "OV1 trip 5.62 V (R24/R21); ILM 82k -> ~1.5 A; SS 100 nF.\n"
           "V_SYS (mux output) feeds all audio regulators on the power_rails sheet and the aux-loss supervisor U15.",
           20.32, 142.24)
    y1 = 180.34
    s.p("J2", 35.56, y1, fields=USB_FIELDS)
    s.p("R3", 81.28, y1 - 3.81)
    s.p("R4", 96.52, y1 - 3.81)
    s.p("D2", 111.76, y1 - 3.81, 270)
    s.p("FB2", 137.16, 162.56, fields=FB_FIELDS)
    s.p("C46", 165.1, 177.8)
    s.p("C3", 180.34, 177.8)
    s.p("U3", 289.56, 180.34)
    divider(s, "R22", "R19", 210.82, 220.98)
    divider(s, "R24", "R21", 238.76, 220.98)
    s.p("R25", 330.2, 224.79)
    s.p("C4", 345.44, 224.79)
    s.p("C47", 365.76, 224.79)
    s.p("C54", 381.0, 224.79)
    s.dnote("U3", ["C46", "C3", "C47", "C54"], 320.04, 165.1)
    for i, net in enumerate(("VBUS_J2", "V_AUX", "V_SYS", "GND")):
        s.tp(net, 154.94 + i * 22.86, 254.0)
    s.flag("V_AUX", 251.46, 254.0)
    s.flag("GND", 271.78, 254.0)
    sheets.append(s)

    # ================================================================ usb_hub
    s = Sheet("usb_hub", "CH334F 4-port USB hub, hub LDO, bridge power switch", "A3", 3)
    s.desc = ("U16 CH334F MTT hub (bus powered)\nU17 TPS7A2033 -> 3V3_HUB\nU18 TPS2552 -> V_BR (bridge VBUS)\n"
              "in: USB_DP_J/DN_J, V_USB\nout: S1..S4_USB_DP_H/DN_H, V_BR")
    s.note("USB HUB: WCH CH334F, upstream from J1, one downstream port per USB audio source", 20.32, 22.86, 2.0)
    s.note("PSELF low = bus powered. V5 and VDD33 both on 3V3_HUB (external 3.3 V LDO U17, because V_USB can be below "
           "the 4.5 V the internal LDO needs) [DS:CH334 4.2, 6.1].\n"
           "Port 5-k -> source k (DP4/DM4 -> source 1 ... DP1/DM1 -> source 4, fixed map, K10). 12 MHz crystal, load caps internal. "
           "RESET#/CDP left open (internal pull-up), port LEDs unused.\n"
           "Ganged port power: PWREN# (100k pull-up, bridges off until configured) -> TPS2552 EN (active low) -> V_BR; "
           "TPS2552 FAULT -> OVCUR# (10k pull-up).", 20.32, 27.94)
    s.note("U17 TPS7A2033: 3V3_HUB", 40.64, 53.34, 1.5)
    s.p("U17", 76.2, 73.66)
    s.p("C60", 50.8, 93.98)
    s.p("C61", 101.6, 93.98)
    s.p("U16", 210.82, 132.08, 180, fields=((0, -19.05, None), (-8.89, 17.78, None)))
    s.p("C62", 132.08, 81.28)
    s.p("C63", 144.78, 81.28)
    s.p("C64", 157.48, 81.28)
    s.dnote("U16", ["C62", "C63", "C64"], 127.0, 58.42)
    s.p("Y2", 266.7, 165.1)
    s.note("U18 TPS2552: bridge VBUS switch, RILIM 82k -> 287-365 mA", 40.64, 165.1, 1.5)
    s.p("U18", 88.9, 193.04)
    s.p("C65", 50.8, 220.98)
    s.p("R51", 119.38, 220.98)
    s.p("R52", 157.48, 182.88)
    s.p("R53", 170.18, 182.88)
    s.dnote("U17", ["C60", "C61"], 40.64, 104.14)
    s.dnote("U18", ["C65"], 40.64, 236.22)
    for i, net in enumerate(("3V3_HUB", "V_BR", "HUB_OVCUR_N")):
        s.tp(net, 190.5 + i * 25.4, 241.3)
    sheets.append(s)

    # ================================================================ power_rails
    s = Sheet("power_rails", "Regulators: +4.2 V, -3.9 V, 3V3_D, 3V3_A", "A3", 4)
    s.desc = ("U4 TPS7A2042 -> V_POS +4.2 V\nU5 LM27761 -> V_NEG -3.9 V\nU6 TPS7A2033 -> 3V3_D (aux present)\n"
              "U7 TPS7A2033 -> 3V3_A\nin: V_SYS, RAIL_EN")
    s.note("POWER RAILS (all fed from V_SYS, i.e. from the aux input)", 20.32, 22.86, 2.0)
    s.note("RAIL_EN (push-pull buffer U19 on the sequencing_ui sheet: high while any USB audio source is active and "
           "aux is present) gates V_POS, V_NEG and 3V3_A.\n"
           "3V3_D is on whenever aux is present (U6 EN tied to IN): DAC DVDD, isolation buffers, supervisors, RAIL_EN "
           "buffer.", 20.32, 27.94)
    s.note("U4 TPS7A2042: V_POS +4.2 V (OPA1612 buffers, OPA1622 drivers)", 40.64, 45.72, 1.5)
    s.p("U4", 101.6, 63.5)
    s.p("C21", 63.5, 78.74)
    s.p("C48", 134.62, 78.74)
    s.note("U6 TPS7A2033: 3V3_D, always on with aux", 40.64, 96.52, 1.5)
    s.p("U6", 101.6, 114.3)
    s.p("C22", 63.5, 129.54)
    s.p("C49", 134.62, 129.54)
    s.note("U7 TPS7A2033: 3V3_A (PCM5102A AVDD/CPVDD x4, AMP_EN pull-up), EN = RAIL_EN", 40.64, 147.32, 1.5)
    s.p("U7", 101.6, 165.1)
    s.p("C23", 63.5, 180.34)
    s.p("C50", 134.62, 180.34)
    s.note("U5 LM27761: V_NEG -3.9 V = -1.22 V x (1 + R26/R27) = -1.22 x (1 + 220k/100k)", 200.66, 45.72, 1.5)
    s.p("U5", 261.62, 68.58)
    s.p("C37", 218.44, 101.6)
    s.p("C38", 233.68, 101.6)
    s.p("C36", 248.92, 101.6)
    s.p("C24", 294.64, 101.6)
    divider(s, "R26", "R27", 320.04, 99.06)
    s.dnote("U4", ["C21", "C48"], 40.64, 203.2)
    s.dnote("U6", ["C22", "C49"], 101.6, 203.2)
    s.dnote("U7", ["C23", "C50"], 160.02, 203.2)
    s.dnote("U5", ["C37", "C38", "C36", "C24"], 200.66, 124.46)
    for i, net in enumerate(("V_POS", "V_NEG", "CP_OUT", "3V3_D", "3V3_A", "GND")):
        s.tp(net, 210.82 + i * 22.86, 160.02)
    sheets.append(s)

    # ================================================================ sequencing_ui
    s = Sheet("sequencing_ui", "Sequencing (RAIL_EN, AMP_EN) and status LED", "A3", 5)
    s.desc = ("D4/D5 diode-OR of the 4 SSPND\nU19 Schmitt buffer -> RAIL_EN\nU15/U20 TPS3808 -> AMP_EN (mute)\n"
              "D3 status LED (green / orange)\nin: S1..S4_SSPND, V_SYS, V_USB, 3V3_D, 3V3_A")
    s.note("SEQUENCING + STATUS LED", 20.32, 22.86, 2.0)
    s.note("RAIL_EN: the four bridge SSPND outputs (high = USB audio active) are diode-ORed (BAT54C) into SSPND_ANY "
           "(100k pull-down) -> 10k -> SN74LVC1G17 on 3V3_D (IOFF, push-pull).\n"
           "RAIL_EN is therefore low with no active host OR no aux (fixes G3-01). AMP_EN = wired-AND of two TPS3808 "
           "RESET outputs (10k pull-up to 3V3_A): U15 senses V_SYS (aux),\n"
           "MR = RAIL_EN; U20 senses V_USB. Both trip at 0.405 V x 369k/39k = 3.83 V; CT 100k -> 300 ms release.",
           20.32, 27.94)
    s.note("RAIL_EN buffer", 25.4, 50.8, 1.5)
    s.p("D4", 45.72, 68.58, fields=((0, -6.35, None), (0, -3.81, None)))
    s.p("D5", 45.72, 104.14, fields=((0, -6.35, None), (0, -3.81, None)))
    s.p("R17", 81.28, 101.6)
    hres(s, "R47", 104.14, 81.28)
    s.p("U19", 160.02, 81.28, 270, fields=((-2.54, -7.62, None), (3.81, 7.62, "left")))
    gnd_down(s, "U19.3")
    pwr_up(s, "U19.5")
    s.p("R48", 193.04, 99.06)
    s.p("C66", 177.8, 60.96)
    s.dnote("U19", ["C66"], 147.32, 111.76)

    s.note("U15: aux-loss / suspend supervisor (SENSE = V_SYS, MR = RAIL_EN)", 25.4, 134.62, 1.5)
    divider(s, "R29", "R30", 50.8, 157.48)
    s.p("U15", 121.92, 165.1, pins={"7": {"kind": "pwr", "dir": "up"}},
        fields=((-7.62, -5.08, None), (0, 7.87, None)))
    s.p("C19", 81.28, 195.58)
    s.p("R28", 93.98, 195.58)
    s.p("R18", 162.56, 152.4)
    s.dnote("U15", ["C19"], 25.4, 205.74)

    s.note("U20: USB-loss supervisor (SENSE = V_USB, MR tied to VDD)", 200.66, 134.62, 1.5)
    divider(s, "R54", "R55", 223.52, 157.48)
    s.p("U20", 297.18, 165.1, pins={"7": {"kind": "pwr", "dir": "up"}},
        fields=((-7.62, -5.08, None), (0, 7.87, None)))
    s.p("C67", 254.0, 195.58)
    s.p("R56", 266.7, 195.58)
    s.dnote("U20", ["C67"], 200.66, 205.74)

    s.note("Status LED D3 (common anode on V_USB): green = AMP_EN (playing), orange = USB active but no aux",
           210.82, 50.8, 1.5)
    s.p("D3", 252.73, 76.2, 90, fields=((-3.81, -6.35, "right"), (-3.81, -3.81, "right")))
    s.p("R13", 243.84, 85.09)
    s.p("Q1", 241.3, 93.98, fields=((-6.35, 3.81, "right"), (-6.35, 6.35, "right")))
    s.o("D3.4", dir="left", kind="label")
    s.o("R13.2", dir="left", kind="label")
    s.p("R49", 259.08, 85.09)
    s.p("Q2", 256.54, 93.98, fields=((7.62, -1.27, "left"), (7.62, 1.27, "left")))
    s.o("D3.1", dir="right", kind="label", stub=5.08)
    s.o("R49.2", dir="right", kind="label", stub=5.08)
    s.o("Q2.1", dir="down", kind="vlabel", stub=5.08)
    hres(s, "R50", 307.34, 76.2)
    s.p("Q3", 330.2, 93.98, fields=((7.62, -1.27, "left"), (7.62, 1.27, "left")))
    pwr_up(s, "Q3.1", stub=5.08)
    for i, net in enumerate(("SSPND_ANY", "RAIL_EN", "AMP_EN", "SUP2_SENSE")):
        s.tp(net, 165.1 + i * 25.4, 251.46)
    sheets.append(s)

    # ================================================================ sources 1..4
    for k in range(1, 5):
        r = lambda i: SRC_REF(k, i)  # noqa: E731
        R = lambda i: f"R{r(i)}"  # noqa: E731
        C = lambda i: f"C{r(i)}"  # noqa: E731
        Ubr, Udac, Ubuf, Uiso, Y = f"U{r(1)}", f"U{r(2)}", f"U{r(3)}", f"U{r(4)}", f"Y{r(1)}"
        s = Sheet(f"source_{k}", f"Audio source {k}: USB bridge, DAC, buffer", "A3", 5 + k)
        s.desc = (f"{Ubr} PCM2706C (hub port {5 - k}) + {Y}\n{Uiso} 74LVC125A I2S isolation\n"
                  f"{Udac} PCM5102A, filter, x0.476 att.\n{Ubuf} OPA1612 buffer\nout: SRC{k}_L / SRC{k}_R")
        p = f"S{k}_"
        s.note(f"AUDIO SOURCE {k}: hub port {5 - k} -> PCM2706C -> 74LVC125A isolation -> PCM5102A -> filter/attenuator "
               f"-> OPA1612 -> SRC{k}_L/R", 20.32, 22.86, 2.0)
        s.note(f"Bridge {Ubr} is bus powered from V_BR (HOST low = 100 mA descriptor, FSEL low = I2S out). Its I2S "
               f"outputs enter the aux (3V3_D) domain through {Uiso} (IOFF, 5.5 V tolerant inputs, all OE tied low) "
               f"so a streaming bridge cannot back-power the DAC (G2B-02).\n"
               f"DAC {Udac}: DEMP/FLT/FMT low, XSMT = AMP_EN. 470R/2.2nF filter, then 4.7k/(470R + 4.7k + 4.7k) = x0.4762 "
               f"(2.1 Vrms -> 1.000 Vrms) into the OPA1612 unity buffer; 22R isolation resistors to the "
               f"output toggles / pots.", 20.32, 27.94)
        # --- USB in, crystal
        s.note(f"from hub port {5 - k}", 22.86, 48.26, 1.5)
        hres(s, R(1), 45.72, 58.42)
        hres(s, R(2), 45.72, 66.04)
        hres(s, R(3), 45.72, 76.2)
        hres(s, R(4), 45.72, 83.82)
        s.note("12 MHz, CL 20 pF", 22.86, 93.98, 1.5)
        hres(s, R(5), 45.72, 101.6)
        s.p(Y, 45.72, 114.3)
        s.p(C(7), 27.94, 139.7)
        s.p(C(8), 66.04, 139.7)
        # --- bridge
        s.p(Ubr, 116.84, 93.98)
        caps(s, [C(1), C(2), C(3), C(4), C(5), C(6)], 91.44, 142.24)
        s.dnote(Ubr, [C(1), C(2), C(3), C(4), C(5), C(6)], 160.02, 124.46)
        # --- isolation buffer + 22R I2S series
        s.p(Uiso, 195.58, 93.98)
        gnd_down(s, f"{Uiso}.7")
        pwr_up(s, f"{Uiso}.14")
        s.p(C(9), 228.6, 71.12)
        s.dnote(Uiso, [C(9)], 177.8, 111.76)
        for i, ref in enumerate((R(7), R(6), R(9), R(8))):   # LRCK, BCK, SCK, DATA
            hres(s, ref, 266.7, 81.28 + i * 7.62)
        for i, net in enumerate(("I2S_BCK", "I2S_LRCK", "I2S_DATA", "I2S_SCK")):
            s.tp(p + net, 303.53 + i * 20.32, 76.2)
        s.tp(p + "BR_VDD", 303.53, 101.6)
        # --- DAC
        s.p(Udac, 86.36, 198.12, 180)
        caps(s, [C(i) for i in range(10, 19)], 45.72, 248.92, 12.7)
        s.dnote(Udac, [C(i) for i in range(10, 19)], 157.48, 236.22)
        # --- filter + attenuator (L at yy=187.96, R at 218.44)
        for yy, (ra, rb, cc, rs) in ((187.96, (R(10), R(12), C(19), R(14))), (218.44, (R(11), R(13), C(20), R(15)))):
            s.p(ra, 144.78, yy, 90)          # 470R
            s.p(cc, 157.48, yy + 3.81)       # 2.2nF C0G, pin 1 on the node
            s.p(rb, 170.18, yy, 90)          # 4.7k series
            s.p(rs, 182.88, yy + 3.81)       # 4.7k shunt, pin 1 on the node
            s.w(f"{cc}.1", f"{ra}.2")
            s.w(f"{cc}.1", f"{rb}.1")
            s.w(f"{rs}.1", f"{rb}.2")
        # --- buffer
        s.p(Ubuf, 241.3, 200.66)
        s.w(f"{Ubuf}.1", f"{Ubuf}.2")
        s.w(f"{Ubuf}.7", f"{Ubuf}.6")
        pwr_up(s, f"{Ubuf}.8")
        s.p(C(21), 233.68, 231.14)
        s.p(C(22), 246.38, 231.14)
        s.dnote(Ubuf, [C(21), C(22)], 223.52, 246.38)
        hres(s, R(16), 289.56, 196.85)
        hres(s, R(17), 289.56, 207.01)
        s.note(f"to the output toggles / pots (SRC{k}_L/R)", 279.4, 220.98, 1.5)
        if k == 1:
            s.note("SRC1 feeds output 1 directly and the 'source 1' throw of the toggles on outputs 2-4.",
                   279.4, 226.06)
        sheets.append(s)

    # ================================================================ headphone outputs
    for n in range(1, 5):
        o = lambda i: OUT_REF(n, i)  # noqa: E731
        U, J, RV, SW = f"U{o(1)}", f"J{o(1)}", f"RV{o(1)}", f"SW{o(1)}"
        s = Sheet(f"headphone_out_{n}", f"Headphone output {n}: "
                  + ("" if n == 1 else f"{SW}, ") + f"{RV}, {U}, {J}", "A4", 9 + n)
        s.desc = ((f"fixed on source 1\n" if n == 1 else f"{SW} toggle: source 1 / off / source {n}\n")
                  + f"{RV} dual 10k log pot\n{U} OPA1622, EN = AMP_EN\n{J} 6.35 mm jack")
        s.note(f"HEADPHONE OUTPUT {n}", 20.32, 22.86, 2.0)
        if n == 1:
            src = "SRC1_L/R (source 1, fixed)"
        else:
            src = (f"toggle {SW} (On-Off-On: source 1 / off / source {n}; centre = mute, R3.7) with 2.2k bleed "
                   f"resistors R{o(3)}/R{o(4)}")
        s.note(f"{src} -> {RV} dual 10k log -> OPA1622 {U} unity gain (1.0k feedback R{o(1)}/R{o(2)}) -> 6.35 mm "
               f"jack {J}.\nEN = AMP_EN (muted until 300 ms after power / USB good). Exposed pad (11) to V_NEG per "
               f"OPA1622 DS. Pot switch pads SW1/SW2 are unpopulated (RK09712200HA has no switch).", 20.32, 27.94)
        if n > 1:
            s.p(SW, 45.72, 101.6, 270, fields=((0, -13.97, None), (0, -11.43, None)))
            s.p(f"R{o(3)}", 68.58, 124.46)
            s.p(f"R{o(4)}", 78.74, 124.46)
        s.p(RV, 106.68, 101.6, 180, fields=((-6.35, -11.43, "right"), (-6.35, -8.89, "right")))
        s.p(U, 157.48, 101.6)
        s.p(f"R{o(1)}", 205.74, 83.82, 90)
        s.p(f"R{o(2)}", 205.74, 121.92, 90)
        s.p(J, 238.76, 101.6)
        caps(s, [f"C{o(i)}" for i in range(1, 5)], 132.08, 147.32, 15.24)
        s.dnote(U, [f"C{o(i)}" for i in range(1, 5)], 20.32, 152.4)
        sheets.append(s)

    # ================================================================ root
    root = Sheet("root", "ML-HPA4 rev B block diagram", "A3", 1)
    root.note("ML-HPA4 rev B: USB hub -> 4 independent USB DACs -> 4 headphone outputs with source toggles",
              20.32, 22.86, 2.5)
    root.note("Signal: J1 USB -> usb_hub (CH334F) -> source_1..4 (PCM2706C -> 74LVC125A -> PCM5102A -> OPA1612) -> "
              "SRC1..4 -> headphone_out_1..4 (output 1 fixed on source 1; outputs 2-4: toggle source 1 / off / own "
              "source -> pot -> OPA1622 -> jack).\n"
              "Power: J1 VBUS (eFuse 400/446/498 mA) -> V_USB -> hub + bridges only. J2 aux 5 V -> TPS2121 -> V_SYS -> "
              "power_rails (V_POS +4.2 V, V_NEG -3.9 V, 3V3_D, 3V3_A). sequencing_ui: SSPND OR -> RAIL_EN, "
              "supervisors -> AMP_EN (mute), LED.\n"
              "All connections between sheets use global labels / power symbols with the net names of "
              "design/netlist_spec.yaml (rev B, ADR-008).", 20.32, 30.48)
    col = (25.4, 114.3, 203.2, 292.1)
    W, H = 63.5, 30.48
    rows = lambda i: 50.8 + i * 38.1  # noqa: E731
    pos = {"usb_power": (0, 0), "power_rails": (0, 1), "sequencing_ui": (0, 2), "usb_hub": (1, 0)}
    for k in range(1, 5):
        pos[f"source_{k}"] = (2, k - 1)
        pos[f"headphone_out_{k}"] = (3, k - 1)
    for sh in sheets:
        c, rr = pos[sh.name]
        sh.box = (col[c], rows(rr), W, H)
    root.note("USB ->", 92.71, 62.23, 1.8)
    root.note("ports 1-4 ->", 181.61, 62.23, 1.6)
    root.note("SRC1..4 ->", 270.51, 62.23, 1.6)
    root.note("Mounting holes: 4x M3, non-plated (NPTH), no net (plastic enclosure). Not parts: excluded from the BOM.",
              20.32, 208.28)
    root.mholes = [("H1", 30.48, 223.52), ("H2", 63.5, 223.52), ("H3", 96.52, 223.52), ("H4", 129.54, 223.52)]
    return sheets, root
