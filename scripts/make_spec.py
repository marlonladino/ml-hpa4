#!/usr/bin/env python3
"""Generate design/netlist_spec.yaml (rev B, ADR-008) from one place.

Rev B = USB hub (CH334F) + 4 sources (PCM2706C -> PCM5102A -> attenuator -> OPA1612 buffer)
+ 4 outputs (pot -> OPA1622 -> 6.35 mm jack); outputs 2..4 have a DPDT On-Off-On source toggle.

Reference designators:
  1..99        global: USB input, aux input, hub, power, sequencing, LED
  k01..k99     source k = 1..4   (U101 bridge, U102 DAC, U103 buffer, Y101, R1xx, C1xx; 200s = source 2 ...)
  b01..b99     output n = 1..4 with b = 4+n (500s = output 1, 600s = output 2, ...)

Every pin of every part appears exactly once (a net or no_connect); scripts/check_bom.py enforces it.
Every value carries a reason ("why"): [DS:x] = datasheet of x, power_budget.py / dc_offset.py = script.

Also provides bom_groups() for scripts/make_bom.py, so the BOM and the spec can never disagree on refs.

Run: .venv/bin/python scripts/make_spec.py   (writes design/netlist_spec.yaml)
"""
import collections
import pathlib

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "design/netlist_spec.yaml"
SRC = (1, 2, 3, 4)
OUTS = (1, 2, 3, 4)

nets = collections.OrderedDict()
no_connect = []
groups = collections.defaultdict(list)   # BOM group key -> refs


def part(key, *refs):
    for r in refs:
        if r not in groups[key]:
            groups[key].append(r)
    return refs[0] if len(refs) == 1 else refs


def net(name, pins, why):
    assert name not in nets, f"duplicate net {name}"
    nets[name] = {"pins": list(pins), "why": why}


def add(name, pins):
    nets[name]["pins"] += list(pins)


def nc(pins, why):
    no_connect.append({"pins": list(pins), "why": why})


def s(k, i):   # ref number for source k
    return 100 * k + i


def o(n, i):   # ref number for output n
    return 100 * (4 + n) + i


# =============================================================== global parts
part("usb_c", "J1", "J2")
part("tvs", "D1", "D2")
part("usblc6", "U1")
part("efuse", "U2")
part("mux", "U3")
part("ldo42", "U4")
part("lm27761", "U5")
part("ldo33", "U6", "U7", "U17")
part("supervisor", "U15", "U20")
part("hub", "U16")
part("pwrsw", "U18")
part("schmitt", "U19")
part("nfet", "Q1", "Q2", "Q3")
part("led3c", "D3")
part("bat54c", "D4", "D5")
part("ferrite", "FB1", "FB2")
part("xtal", "Y2")

# ---------------- USB input J1 -> ESD -> hub upstream; VBUS -> eFuse -> V_USB
part("r5k1", "R1", "R2", "R3", "R4")
part("c100n", "C1", "C2", "C3", "C4", "C19", "C20", "C63", "C65", "C66", "C67")
part("c1u", "C21", "C22", "C23", "C24", "C43", "C60", "C61", "C62")
part("c4u7", "C36", "C37", "C45")
part("c10u", "C38", "C46", "C47", "C48", "C49", "C50", "C64")
part("c22u", "C54")
part("r59k", "R15")
part("r10k", "R16", "R18", "R19", "R21", "R47", "R53")
part("r100k", "R17", "R27", "R28", "R48", "R50", "R52", "R56")
part("r15k", "R22")
part("r43k", "R24")
part("r82k", "R25", "R51")
part("r220k", "R26")
part("r330k", "R29", "R54")
part("r39k", "R30", "R55")
part("r4k7", "R13")
part("r1k", "R49")

net("VBUS_J1", ["J1.A4", "J1.A9", "J1.B4", "J1.B9", "D1.1", "U1.5", "C20.1", "FB1.1"],
    "Connector VBUS; TVS D1 and USBLC6 VBUS clamp at the connector [R6.3]")
net("VBUS_F", ["FB1.2", "C43.1", "C1.1", "U2.1", "U2.3", "R16.1"],
    "Filtered VBUS into the eFuse; C43 1 uF (USB >= 1 uF, <= 10 uF). TPS2553 EN tied to IN = always on [DS:TPS2553]")
net("USB_CC1", ["J1.A5", "R1.1"], "5.1k Rd [R1.1/R5.2]")
net("USB_CC2", ["J1.B5", "R2.1"], "5.1k Rd")
net("USB_DP_J", ["J1.A6", "J1.B6", "U1.1", "U1.6", "U16.15"],
    "Both plug orientations joined; ESD flow-through (USBLC6 pins 1/6) to hub upstream DPU. No series R: "
    "the CH334 PHY is high-speed terminated and has the 1.5k upstream pull-up inside [DS:CH334 1, 6.1]")
net("USB_DN_J", ["J1.A7", "J1.B7", "U1.3", "U1.4", "U16.14"], "ESD flow-through (pins 3/4) to hub upstream DMU")
net("EFUSE_ILIM", ["U2.5", "R15.1"], "RILIM 59.0k 0.1 % -> 400/446/498 mA incl. tolerance [power_budget.py]")
net("EFUSE_FAULT", ["U2.4", "R16.2"], "Open-drain FAULT, 10k pull-up to VBUS_F; test point")
net("V_USB", ["U2.6", "C2.1", "C45.1", "U17.1", "U17.3", "C60.1", "U18.1", "C65.1", "D3.2", "R54.1"],
    "eFuse output: powers ONLY the hub (via U17 3.3 V LDO) and the bridges (via U18 load switch) [ADR-008]. "
    "Also the status-LED common anode, pin 2 '+' (green Vf up to 3.0 V) [DS:XL-B1615OGW p.9]")

# ---------------- Aux input J2 (required for audio) -> TPS2121 (single input) -> V_SYS
net("AUX_CC1", ["J2.A5", "R3.1"], "5.1k Rd so a USB-C adapter supplies 5 V")
net("AUX_CC2", ["J2.B5", "R4.1"], "5.1k Rd")
net("VBUS_J2", ["J2.A4", "J2.A9", "J2.B4", "J2.B9", "D2.1", "FB2.1"], "Aux VBUS, TVS at connector; test point (G3-02)")
net("V_AUX", ["FB2.2", "C46.1", "U3.7", "C3.1", "R22.1", "R24.1"], "TPS2121 IN1, the only input in rev B [ADR-008]")
net("MUX_PR1", ["U3.6", "R22.2", "R19.1"], "PR1 = 0.4 x V_AUX (15k/10k): IN1 valid above 2.5 V [DS:TPS2121]")
net("MUX_OV1", ["U3.5", "R24.2", "R21.1"], "OV1 trip 1.06 x 53k/10k = 5.62 V (window 5.27-5.93 V, G2-13)")
net("MUX_ILM", ["U3.10", "R25.1"], "82k -> ~1.0/1.5/2.0 A [DS:TPS2121]")
net("MUX_SS", ["U3.11", "C4.1"], "100 nF soft start")
net("V_SYS", ["U3.1", "U3.8", "C47.1", "C54.1", "U4.1", "C21.1", "U5.1", "C37.1", "U6.1", "U6.3", "C22.1",
              "U7.1", "C23.1", "R29.1"],
    "System rail from aux only. U6 (3V3_D) EN = IN (always on while aux is present). Supervisor sense divider "
    "R29/R30 now on V_SYS: aux loss mutes within 1 ms (power_budget.py)")

# ---------------- Rails
net("V_POS", ["U4.5", "C48.1"], "+4.2 V, TPS7A2042, EN = RAIL_EN (loads added per source/output below)")
net("V_NEG", ["U5.4", "C36.1", "R26.1"], "-3.9 V, LM27761 LDO output, EN = RAIL_EN; C36 4.7 uF 0805 (G2-08)")
net("CP_OUT", ["U5.3", "C38.1"], "Charge-pump output, 10 uF [DS:LM27761 7.2.2.5.1]; test point (G3-02)")
net("CP_FLY_P", ["U5.8", "C24.1"], "Flying cap 1 uF")
net("CP_FLY_N", ["U5.7", "C24.2"], "Flying cap 1 uF")
net("LM_FB", ["U5.5", "R26.2", "R27.1"], "220k/100k -> 3.904 V")
net("3V3_D", ["U6.5", "C49.1", "U15.1", "C19.1", "R28.1", "U19.5", "C66.1", "Q3.1", "U20.1", "U20.4", "C67.1", "R56.1"],
    "TPS7A2033P (active discharge), aux domain: 4 x DAC DVDD, 4 x I2S isolation buffer VCC, both supervisors, RAIL_EN "
    "buffer VCC; also the 'aux present' signal for the orange-LED inhibit Q3. Every USB-domain signal entering this "
    "domain goes through a part with guaranteed IOFF (74LVC125A, SN74LVC1G17 TI) so it cannot be back-powered (G2B-02). "
    "U20 MR tied to VDD (not used)")
net("3V3_A", ["U7.5", "C50.1", "R18.1"], "TPS7A2033, EN = RAIL_EN: 4 x DAC AVDD/CPVDD; AMP_EN pull-up R18")
net("3V3_HUB", ["U17.5", "C61.1", "U16.19", "C62.1", "U16.20", "C63.1", "C64.1", "R52.1"],
    "TPS7A2033 from V_USB. CH334 V5 and VDD33 both on external 3.3 V ('no internal LDO' mode, V5 3.15-3.5 V), "
    "because V_USB can be 4.35 V < the internal LDO's 4.5 V minimum [DS:CH334 4.2, 6.1]. V5 1 uF, VDD33 0.1+10 uF")

# ---------------- Hub CH334F (U16)
net("HUB_XI", ["U16.4", "Y2.1"], "12 MHz crystal, no external load caps (CH334 has ~16 pF on XI/XO inside) [DS:CH334 6.1]")
net("HUB_XO", ["U16.3", "Y2.3"], "see HUB_XI. Basic C9002 has CL 20 pF vs ~11 pF effective: est. +80 ppm, inside USB +-500 ppm")
net("HUB_PWREN_N", ["U16.24", "U18.3", "R52.2"],
    "Ganged port power (active low) -> TPS2552 EN (active low) [DS:CH334 3.1.3, DS:TPS2552]. 100k pull-up to 3V3_HUB "
    "keeps the bridges off until the hub is configured (R5.3); 100k instead of 10k saves 0.3 mA suspend (G2B-03)")
net("HUB_OVCUR_N", ["U16.1", "U18.4", "R53.2"],
    "TPS2552 open-drain FAULT -> hub OVCUR#. 10k pull-up to 3V3_HUB: >= 2.9 V against the 40 uA internal pull-down "
    "(DS:CH334 4.2 IPDOC), so no false over-current (G2B-07)")
add("3V3_HUB", ["R53.1"])
net("BRSW_ILIM", ["U18.5", "R51.1"], "TPS2552 RILIM 82k -> 287/~330/365 mA (DS eq.; bridges need 184 mA)")
net("V_BR", ["U18.6"], "Bridge VBUS, switched by the hub port power (loads added per source)")
nc(["U16.2", "U16.17"], "CH334F NC pins")
nc(["U16.13", "U16.21", "U16.22", "U16.23"],
   "Hub port LEDs not used; LED3/SCL and LED4/SDA only read an EEPROM during reset (none fitted) [DS:CH334 1.4]")
nc(["U16.16"], "RESET#/CDP: internal ~25k pull-up, DS recommends leaving it floating when not used [DS:CH334 3.2]")

# ---------------- Sequencing: SSPND OR -> RAIL_EN buffer -> supervisor -> AMP_EN
net("SSPND_ANY", ["D4.3", "D5.3", "R17.1", "R47.1", "R50.1"],
    "Diode-OR (BAT54C common cathode) of the 4 bridge SSPND outputs: high while any USB audio device is active. "
    "100k pull-down. The diodes isolate unpowered bridges")
net("RAIL_BUF_IN", ["R47.2", "U19.2"],
    "10k series into the Schmitt buffer: limits clamp current when 3V3_D is off (no aux) and SSPND_ANY is high")
net("RAIL_EN", ["U19.4", "R48.1", "U4.3", "U5.6", "U7.3", "U15.4"],
    "Push-pull buffer output (VCC = 3V3_D): defined low with no host OR no aux, fixing Gate 3 G3-01 "
    "(no weak pull-up fighting a pull-down). Enables +4.2 V, -3.9 V, 3V3_A and drives supervisor MR. 100k pull-down")
net("SUP_SENSE", ["U15.2", "R29.2", "R30.1"], "0.405 V x 369k/39k = 3.83 V on V_SYS: aux loss mutes (R6.6)")
net("SUP_CT", ["U15.3", "R28.2"], "100k to VDD = 300 ms release delay [DS:TPS3808]")
net("SUP2_SENSE", ["U20.2", "R54.2", "R55.1"],
    "Second TPS3808 senses V_USB: 0.405 V x 369k/39k = 3.83 V (V_USB min in use 4.35 V). USB unplug -> RESET low "
    "within ~0.4 ms (power_budget.py), independent of the bridge POR (G2B-04). SENSE is rated to 7 V with VDD = 0 "
    "[DS:TPS3808 abs max], so V_USB with no aux is safe")
net("SUP2_CT", ["U20.3", "R56.2"], "100k to VDD = 300 ms release delay after USB returns [DS:TPS3808]")
net("AMP_EN", ["U15.6", "U20.6", "R18.2", "Q1.1"],
    "Two TPS3808 RESET outputs wired-AND (open drain, 10k to 3V3_A): high 300 ms after RAIL_EN high, V_SYS > 3.83 V "
    "and V_USB > 3.83 V; low at once on suspend (RAIL_EN via U15 MR), aux loss (U15 SENSE) or USB loss (U20 SENSE). "
    "Drives OPA1622 EN, DAC XSMT, green LED")
nc(["U19.1"], "74LVC1G17 pin 1 NC")

# ---------------- Status LED (R7.1): green = enabled, orange (amber) = USB active but no aux
net("LED_G_K", ["D3.4", "R13.1"], "Green cathode. (5.0-2.9)/4.7k = 0.45 mA: green is ~10x brighter than orange [DS]")
net("LED_G_SW", ["R13.2", "Q1.3"], "Q1 low-side switch, gate = AMP_EN")
net("LED_O_K", ["D3.1", "R49.1"], "Orange cathode. (5.0-2.1)/1.0k = 2.9 mA")
net("LED_O_SW", ["R49.2", "Q2.3"], "Q2 low-side switch")
net("LED_O_G", ["Q2.1", "R50.2", "Q3.3"],
    "Q2 gate = SSPND_ANY via 100k, pulled low by Q3 whenever 3V3_D is up (aux present): orange = USB active AND no aux")
nc(["D3.3"], "White chip (pin 3) of the 3-colour LED not used [DS:XL-B1615OGW p.9]")

# =============================================================== sources 1..4
for k in SRC:
    U_BR, U_DAC, U_BUF, Y = f"U{s(k,1)}", f"U{s(k,2)}", f"U{s(k,3)}", f"Y{s(k,1)}"
    part("pcm2706c", U_BR)
    part("pcm5102a", U_DAC)
    part("opa1612", U_BUF)
    U_ISO = f"U{s(k,4)}"
    part("iso_buf", U_ISO)
    part("xtal", Y)
    R = {i: f"R{s(k,i)}" for i in range(1, 18)}
    C = {i: f"C{s(k,i)}" for i in range(1, 23)}
    part("r22", R[1], R[2], R[6], R[7], R[8], R[9], R[16], R[17])
    part("r1k5", R[3], R[4])
    part("r1m", R[5])
    part("r470", R[10], R[11])
    part("r4k7", R[12], R[13], R[14], R[15])
    part("c1u", C[1], C[2], C[3], C[4], C[5])
    part("c4u7", C[6])
    part("c33p", C[7], C[8])
    part("c100n", C[9], C[10], C[11], C[14], C[16], C[21], C[22])
    part("c10u", C[12], C[13], C[15])
    part("c2u2", C[17], C[18])
    part("c2n2", C[19], C[20])
    # Fixed hub-port -> source map (risk K10): source k on CH334F downstream port 5 - k.
    # Placement checkpoint (user, 2026-12-14): with the hub at rot 90 its port pins run DM4/DP4 (5/6, front face)
    # then DM3..DM1 (7-12, right face, front -> rear). Sources 1/2 lie left, 3/4 right of the hub, so port 4 -> S1,
    # 3 -> S2, 2 -> S3, 1 -> S4 lets all 4 downstream pairs fan out on L1 without crossing each other or the
    # upstream pair (pins 14/15, rear face). Port numbering is functionally identical [DS:CH334 1.4].
    port = 5 - k
    dm, dp = {1: (11, 12), 2: (9, 10), 3: (7, 8), 4: (5, 6)}[port]
    p = f"S{k}_"
    # USB from hub port 5 - k
    net(f"{p}USB_DP_H", [f"U16.{dp}", f"{R[1]}.1"],
        f"Hub DP{port} -> 22R series [DS:PCM2706C fig 35]. Port {port} -> source {k} (fixed map, K10; port = 5 - k "
        "so the 4 pairs do not cross on L1, placement checkpoint 2026-12-14)")
    net(f"{p}USB_DN_H", [f"U16.{dm}", f"{R[2]}.1"], f"Hub DM{port} -> 22R series")
    net(f"{p}USB_DP", [f"{R[1]}.2", f"{U_BR}.23", f"{R[3]}.1"], "1.5k full-speed pull-up to bridge VDD [USB 2.0]")
    net(f"{p}USB_DN", [f"{R[2]}.2", f"{U_BR}.22"], "22R series")
    add("V_BR", [f"{U_BR}.24", f"{C[6]}.1"])
    # bridge supplies / strapping
    net(f"{p}BR_VCCP", [f"{U_BR}.2", f"{C[1]}.1"], "Internal regulator, 1 uF [DS:PCM2706C]")
    net(f"{p}BR_VCCL", [f"{U_BR}.27", f"{C[2]}.1"], "1 uF")
    net(f"{p}BR_VCCR", [f"{U_BR}.30", f"{C[3]}.1"], "1 uF")
    net(f"{p}BR_VCOM", [f"{U_BR}.32", f"{C[5]}.1"], "1 uF")
    net(f"{p}BR_VDD", [f"{U_BR}.21", f"{C[4]}.1", f"{R[3]}.2", f"{R[4]}.2", f"{U_BR}.10", f"{U_BR}.16"],
        "3.3 V digital (1 uF); tie-highs TEST (10) and PSEL (16) = bus powered. HOST (3) goes to GND in rev B: "
        "100 mA descriptor, required behind a bus-powered hub port [DS:PCM2706C pin table, ADR-008]. Test point (G3-02)")
    net(f"{p}BR_DT", [f"{U_BR}.15", f"{R[4]}.1"], "DT pull-up 1.5k per DS Fig. 35 (G2-14)")
    net(f"{p}XTI", [f"{U_BR}.12", f"{Y}.1", f"{C[7]}.1", f"{R[5]}.1"], "12 MHz, CL 20 pF -> 33 pF load caps, 1M feedback")
    net(f"{p}XTO", [f"{U_BR}.13", f"{Y}.3", f"{C[8]}.1", f"{R[5]}.2"], "see XTI")
    net(f"{p}SSPND", [f"{U_BR}.11", ("D4.1", "D4.2", "D5.1", "D5.2")[k - 1]],
        "Bridge SSPND (high = USB link active) into the diode-OR")
    nc([f"{U_BR}.14"], "CK must be left open [DS:PCM2706C]")
    nc([f"{U_BR}.28", f"{U_BR}.29"], "VOUTL/VOUTR unused (internal DAC not used)")
    # I2S
    # I2S crosses from the USB domain (bridge on V_BR) to the aux domain (DAC on 3V3_D) through a 74LVC125A
    # powered from 3V3_D: IOFF <= 10 uA with VCC = 0, inputs 5.5 V tolerant [DS:74LVC125A Nexperia 7, 9] (G2B-02)
    # Gate assignment (all 4 gates identical, OE# tied low): LRCK gate 1 (2A/3Y), DATA gate 2 (5A/6Y), BCK gate 3
    # (9A/8Y), SCK gate 4 (12A/11Y). Chosen at the placement checkpoint (user, 2026-12-14) so the bridge -> buffer ->
    # 22R -> DAC fan-out has 1 crossing per lane (was >= 3), taken between the pads of an 0603 22R, not on L4.
    for nm, pin, r, a, y in (("LRCK", 5, 7, 2, 3), ("BCK", 19, 6, 9, 8), ("SCK", 18, 9, 12, 11), ("DATA", 17, 8, 5, 6)):
        dac_pin = {"LRCK": 15, "BCK": 13, "SCK": 12, "DATA": 14}[nm]
        net(f"{p}I2S_{nm}_SRC", [f"{U_BR}.{pin}", f"{U_ISO}.{a}"],
            f"PCM2706C {nm} (FSEL = 0 -> I2S mode) -> isolation buffer input (short trace, no series R needed)")
        net(f"{p}I2S_{nm}_BUF", [f"{U_ISO}.{y}", f"{R[r]}.1"], "isolation buffer output")
        net(f"{p}I2S_{nm}", [f"{R[r]}.2", f"{U_DAC}.{dac_pin}"], "22R source damping at the buffer; test point")
    add("3V3_D", [f"{U_ISO}.14", f"{C[9]}.1"])
    # DAC
    add("3V3_A", [f"{U_DAC}.1", f"{U_DAC}.8", f"{C[10]}.1", f"{C[11]}.1", f"{C[12]}.1", f"{C[13]}.1"])
    add("3V3_D", [f"{U_DAC}.20", f"{C[14]}.1", f"{C[15]}.1"])
    add("AMP_EN", [f"{U_DAC}.17"])
    net(f"{p}DAC_CAPP", [f"{U_DAC}.2", f"{C[17]}.1"], "2.2 uF flying [DS:PCM5102A]")
    net(f"{p}DAC_CAPM", [f"{U_DAC}.4", f"{C[17]}.2"], "2.2 uF flying")
    net(f"{p}DAC_VNEG", [f"{U_DAC}.5", f"{C[18]}.1"], "2.2 uF")
    net(f"{p}DAC_LDOO", [f"{U_DAC}.18", f"{C[16]}.1"], "0.1 uF")
    for ch, dpin, rf, cf, rs, rsh, bufin in (("L", 6, 10, 19, 12, 14, 3), ("R", 7, 11, 20, 13, 15, 5)):
        net(f"{p}DAC_OUT{ch}", [f"{U_DAC}.{dpin}", f"{R[rf]}.1"], "470R + 2.2nF C0G output filter [DS:PCM5102A]")
        net(f"{p}DAC_F{ch}", [f"{R[rf]}.2", f"{C[cf]}.1", f"{R[rs]}.1"], "filter node")
        net(f"{p}ATT_{ch}", [f"{R[rs]}.2", f"{R[rsh]}.1", f"{U_BUF}.{bufin}"], "x0.4762 attenuator -> 1.000 Vrms [R3.6]")
    # buffer
    add("V_POS", [f"{U_BUF}.8", f"{C[21]}.1"])
    add("V_NEG", [f"{U_BUF}.4", f"{C[22]}.1"])
    net(f"{p}BUF_L", [f"{U_BUF}.1", f"{U_BUF}.2", f"{R[16]}.1"], "Unity-gain buffer; feedback before the isolation R")
    net(f"{p}BUF_R", [f"{U_BUF}.7", f"{U_BUF}.6", f"{R[17]}.1"], "see BUF_L")
    net(f"SRC{k}_L", [f"{R[16]}.2"], "Source output (22R isolation, OPA1612 DS 8.4, G2-11); loads added at the outputs")
    net(f"SRC{k}_R", [f"{R[17]}.2"], "see SRC_L")

# =============================================================== outputs 1..4
for n in OUTS:
    U, J, RV = f"U{o(n,1)}", f"J{o(n,1)}", f"RV{o(n,1)}"
    part("opa1622", U)
    part("jack", J)
    part("pot", RV)
    R1, R2 = f"R{o(n,1)}", f"R{o(n,2)}"
    part("r1k", R1, R2)
    Cp, Cpb, Cn, Cnb = (f"C{o(n,i)}" for i in (1, 2, 3, 4))
    part("c100n", Cp, Cn)
    part("c4u7", Cpb)
    part("c1u", Cnb)
    if n == 1:
        add("SRC1_L", [f"{RV}.A1"])
        add("SRC1_R", [f"{RV}.A2"])
    else:
        SW = f"SW{o(n,1)}"
        part("toggle", SW)
        # Dailywell 2MD3 On-Off-On: pole 1 common 2 (throws 1/3), pole 2 common 5 (throws 4/6) [DS p.25]
        add("SRC1_L", [f"{SW}.1"])
        add("SRC1_R", [f"{SW}.4"])
        add(f"SRC{n}_L", [f"{SW}.3"])
        add(f"SRC{n}_R", [f"{SW}.6"])
        RXL, RXR = f"R{o(n,3)}", f"R{o(n,4)}"
        part("r2k2", RXL, RXR)
        net(f"POT{n}_L", [f"{SW}.2", f"{RV}.A1", f"{RXL}.1"],
            f"Toggle {n}: source 1 / off (centre) / source {n} [R3.7, user 2026-12-14]. 2.2k bleed to GND: centre position "
            "is silent and bounds the OPA1622 source resistance, DC offset 4.75 mV < 5 mV (dc_offset.py)")
        net(f"POT{n}_R", [f"{SW}.5", f"{RV}.A2", f"{RXR}.1"], "see POT_L")
    add("V_POS", [f"{U}.2", Cp + ".1", Cpb + ".1"])
    add("V_NEG", [f"{U}.4", f"{U}.11", Cn + ".1", Cnb + ".1"])
    add("AMP_EN", [f"{U}.8"])
    net(f"VOL{n}_L", [f"{RV}.W1", f"{U}.1"], f"pot {n} wiper (L) -> driver +IN")
    net(f"VOL{n}_R", [f"{RV}.W2", f"{U}.5"], f"pot {n} wiper (R) -> driver +IN")
    net(f"OUT{n}_L", [f"{U}.9", f"{R1}.1", f"{J}.T"], "driver output direct to jack, Zout << 1 R [R3.4]")
    net(f"FB{n}_L", [f"{U}.10", f"{R1}.2"], "1.0k feedback cancels IB x Rs (dc_offset.py, G2-02)")
    net(f"OUT{n}_R", [f"{U}.7", f"{R2}.1", f"{J}.R"], "driver output direct to jack")
    net(f"FB{n}_R", [f"{U}.6", f"{R2}.2"], "1.0k feedback")
    nc([f"{J}.TN", f"{J}.RN", f"{J}.SN"], "jack switch contacts unused")
    nc([f"{RV}.SW1", f"{RV}.SW2"], "switch holes of the superset pot footprint; empty with RK09712200HA")

# =============================================================== ground
gnd = ["J1.A1", "J1.A12", "J1.B1", "J1.B12", "J1.SH", "J2.A1", "J2.A12", "J2.B1", "J2.B12", "J2.SH",
       "D1.2", "D2.2", "U1.2", "U2.2", "U3.2", "U3.3", "U3.4", "U3.9", "U3.12", "U4.2", "U5.2", "U5.9", "U6.2", "U7.2",
       "U15.5", "U15.7", "U20.5", "U20.7", "R55.2", "C67.2", "U16.18", "U16.25", "U17.2", "U18.2", "U19.3", "Q1.2", "Q2.2", "Q3.2", "Y2.2", "Y2.4",
       "R1.2", "R2.2", "R3.2", "R4.2", "R15.2", "R17.2", "R19.2", "R21.2", "R25.2", "R27.2", "R30.2", "R48.2", "R51.2",
       "C1.2", "C2.2", "C3.2", "C4.2", "C19.2", "C20.2", "C21.2", "C22.2", "C23.2", "C36.2", "C37.2", "C38.2", "C43.2",
       "C45.2", "C46.2", "C47.2", "C48.2", "C49.2", "C50.2", "C54.2", "C60.2", "C61.2", "C62.2", "C63.2", "C64.2",
       "C65.2", "C66.2"]
for k in SRC:
    U_BR, U_DAC = f"U{s(k,1)}", f"U{s(k,2)}"
    gnd += [f"{U_BR}.{i}" for i in (1, 3, 4, 6, 7, 8, 9, 20, 25, 26, 31)]
    gnd += [f"{U_DAC}.{i}" for i in (3, 9, 10, 11, 16, 19)]
    gnd += [f"Y{s(k,1)}.2", f"Y{s(k,1)}.4", f"R{s(k,14)}.2", f"R{s(k,15)}.2"]
    gnd += [f"U{s(k,4)}.{i}" for i in (1, 4, 7, 10, 13)]   # 74LVC125A GND and all OE# low (always enabled)
    gnd += [f"C{s(k,i)}.2" for i in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 18, 19, 20, 21, 22)]
for n in OUTS:
    gnd += [f"J{o(n,1)}.S", f"RV{o(n,1)}.B1", f"RV{o(n,1)}.B2", f"U{o(n,1)}.3"]
    gnd += [f"C{o(n,i)}.2" for i in (1, 2, 3, 4)]
    if n > 1:
        gnd += [f"SW{o(n,1)}.7", f"SW{o(n,1)}.8", f"R{o(n,3)}.2", f"R{o(n,4)}.2"]
net("GND", gnd,
    "Single solid ground plane. TPS2121 IN2/CP2/OV2/ST to GND: aux-only, IN2 never valid [DS:TPS2121 'only one input "
    "valid']. PCM2706C HOST (3) low = 100 mA descriptor; FSEL low = I2S; FUNC3/HID0-2 unused inputs low. PCM5102A "
    "DEMP/FLT/FMT low. CH334F PSELF low = bus powered [DS:CH334 1.4]. Toggle support pins 7/8 to GND: ESD path "
    "for the brass lever/bushing. Shields to GND (plastic case)")

nc(["U4.4", "U6.4", "U7.4", "U17.4"], "TPS7A20 pin 4 NC [DS:TPS7A20]")
nc(["J1.A8", "J1.B8"], "SBU1/SBU2")
nc(["J2.A6", "J2.A7", "J2.B6", "J2.B7", "J2.A8", "J2.B8"], "aux is power only")

TEST_POINTS = (["VBUS_J1", "VBUS_F", "V_USB", "EFUSE_FAULT", "3V3_HUB", "V_BR", "VBUS_J2", "V_AUX", "V_SYS",
                "V_POS", "V_NEG", "CP_OUT", "3V3_D", "3V3_A", "RAIL_EN", "SSPND_ANY", "AMP_EN", "HUB_OVCUR_N", "SUP2_SENSE"]
               + [f"S{k}_BR_VDD" for k in SRC]
               + [f"S{k}_I2S_{x}" for k in SRC for x in ("BCK", "LRCK", "DATA", "SCK")])


# Which cap sits at which supply pin, where one rail feeds several pins of the same IC (Gate 3 G3B-02).
# CH334F: V5 1 uF, VDD33 0.1 + 10 uF [DS:CH334 1.4]. PCM5102A: 0.1 + 10 uF at each of CPVDD (1) and AVDD (8)
# [DS:PCM5102A typical application].
DECOUPLING = {"C62": "U16.19", "C63": "U16.20", "C64": "U16.20"}
for _k in SRC:
    DECOUPLING.update({f"C{s(_k,10)}": f"U{s(_k,2)}.1", f"C{s(_k,12)}": f"U{s(_k,2)}.1",
                       f"C{s(_k,11)}": f"U{s(_k,2)}.8", f"C{s(_k,13)}": f"U{s(_k,2)}.8"})


def bom_groups():
    return {k: list(v) for k, v in groups.items()}


def main():
    spec = {
        "meta": {
            "revision": "rev B phase2 v2 (ADR-008)",
            "date": "2026-12-14",
            "generated_by": "scripts/make_spec.py (do not edit by hand)",
            "refdes": "1-99 global; k01-k99 source k (100s..400s); b01-b99 output n with b = 4+n (500s..800s)",
            "rails": {
                "VBUS_J1": "USB VBUS at the connector, 4.40-5.25 V",
                "V_USB": "after TPS2553 eFuse (<= 498 mA): hub + bridges only",
                "3V3_HUB": "TPS7A2033 from V_USB: CH334F V5 + VDD33",
                "V_BR": "TPS2552 output, hub port power: 4 x PCM2706C VBUS",
                "V_AUX": "aux 5 V after ferrite (required for audio)",
                "V_SYS": "TPS2121 output from aux only; feeds all audio regulators",
                "V_POS": "+4.2 V TPS7A2042 (EN = RAIL_EN)",
                "V_NEG": "-3.9 V LM27761 (EN = RAIL_EN)",
                "3V3_D": "TPS7A2033: DAC DVDD x4, supervisor, buffer (on while aux present)",
                "3V3_A": "TPS7A2033: DAC AVDD/CPVDD x4 (EN = RAIL_EN)",
            },
        },
        "symbols": {
            "J1-J2": "Connector:USB_C_Receptacle_USB2.0_16P",
            "J501,J601,J701,J801": "Connector_Audio:AudioJack3_SwitchTR (footprint pad SN left unconnected)",
            "RV501,RV601,RV701,RV801": "lcsc:RK0971221Z0X",
            "SW601,SW701,SW801": "lcsc:2MD3T2B1M6RES (2 = COM1, 1/3 throws; 5 = COM2, 4/6 throws; 7/8 support)",
            "D1-D2": "lcsc:SMAJ6.0A_C19077525 (1 = K, 2 = A)",
            "D3": "lcsc:XL-B1615OGW (2 = common anode '+', 1 = orange K, 4 = green K, 3 = white K) [DS p.9; G2B-01: XL-A is common cathode]",
            "D4-D5": "Diode:BAT54C (1 = A1, 2 = A2, 3 = common K)",
            "Q1-Q3": "lcsc:AO3400A (1 G, 2 S, 3 D)",
            "Y2,Y101,Y201,Y301,Y401": "lcsc:X322512MSB4SI",
            "FB1-FB2": "lcsc:BLM21PG221SN1D",
            "U*": "lcsc:<MPN> (pin numbers verified, parts/datasheets/NOTES.md); U104-U404 lcsc:74LVC125APW,118; U19 lcsc:SN74LVC1G17DCKR",
            "R*, C*": "Device:R / Device:C",
        },
        "pot_pad_map": {
            "pin3_CW_signal_in": "A", "pin2_wiper": "W", "pin1_CCW_ground": "B",
            "gang1": "left channel (A1/W1/B1)", "gang2": "right channel (A2/W2/B2)",
            "status": "derived from the drawing geometry; confirm with the 3D render at Phase 4/5",
        },
        "toggle_positions": {
            "status": "which lever position closes 2-1/5-4 vs 2-3/5-6 is checked on the 3D model / sample before "
                      "the front-panel labels are fixed (Phase 6)",
        },
        "test_points": TEST_POINTS + ["GND", "GND"],
        "decoupling": DECOUPLING,
        "nets": {k: v for k, v in nets.items()},
        "no_connect": no_connect,
    }
    for name, d in spec["nets"].items():
        assert len(d["pins"]) >= 2, f"net {name} has < 2 pins"
    for t in TEST_POINTS:
        assert t in nets, t
    pin_net = {pn: n for n, d in nets.items() for pn in d["pins"]}
    for c, pn in DECOUPLING.items():
        assert pin_net[pn] in (pin_net[c + ".1"], pin_net[c + ".2"]), (c, pn)

    class D(yaml.SafeDumper):
        def increase_indent(self, flow=False, indentless=False):
            return super().increase_indent(flow, False)

    def lst(dumper, data):
        flow = all(isinstance(x, str) for x in data) and len(data) <= 40
        return dumper.represent_sequence("tag:yaml.org,2002:seq", data, flow_style=flow)

    D.add_representer(list, lst)
    hdr = ("# ML-HPA4 netlist specification, rev B (ADR-008). GENERATED by scripts/make_spec.py - edit that script.\n"
           "# Pins are REF.PAD (footprint pad names, parts/bom_master.csv). Every pad appears exactly once.\n")
    OUT.write_text(hdr + yaml.dump(spec, Dumper=D, sort_keys=False, width=140, allow_unicode=True))
    n_pins = sum(len(v["pins"]) for v in nets.values()) + sum(len(x["pins"]) for x in no_connect)
    print(f"wrote {OUT.relative_to(ROOT)}: {len(nets)} nets, {n_pins} pins, "
          f"{sum(len(v) for v in groups.values())} parts in {len(groups)} BOM groups")


if __name__ == "__main__":
    main()
