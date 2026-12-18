"""ML-HPA4 placement table (Phase 4, placement checkpoint). Pure data + small helpers, Python 3.9 compatible
(imported by gen_pcb.py and check_placement.py, which run under KiCad's own Python).

Frame: mech/interface.yaml board frame. X to the right, Y toward the rear, origin = board front-left corner.
x_kicad = 100 + X, y_kicad = 200 - Y. Rotations are KiCad orientations in degrees (CCW seen from the top);
because board +Y is screen-up, a CCW rotation in the board frame is the same as KiCad's.

Each entry: ref -> (X, Y, rot, side[, aim]). side 'F' or 'B'. 'aim' = "REF.PAD": for a 2-pad part the generator
picks rot or rot+180, whichever puts the part's non-GND pad nearest to that IC pin (decoupling orientation).
The same aim map is the decoupling association used by check_placement.py.

Lanes: source k and output k share a lane centred on jack k (docs/layout_plan.md section 1).
"""

BOARD_W, BOARD_D, CORNER_R = 150.0, 94.0, 2.0
JACK_X = [12.0, 49.5, 87.0, 124.5]          # interface.yaml front_panel.parts.jack.X_axis
POT_X = [25.75, 63.25, 100.75, 138.25]      # jack X + 13.75
TOGGLE_X = {2: 35.0, 3: 72.5, 4: 110.0}     # jack X - 14.5 (outputs 2-4)
# Pot spacer (interface.yaml rev 3, front_panel.parts.pot.spacer): each pot sits on a 1.0 mm FR4 spacer, so its seating
# plane is 1.0 below the board bottom. Outline X relative to the pot axis, Y in the board frame.
POT_SPACER_T = 1.0
POT_SPACER_X = (-3.5, 3.5)
POT_SPACER_Y = (1.0, 8.5)
POT_FP_Y = 8.87                             # pot footprint origin Y (9.37 behind the mounting face at Y -0.5)
HOLES = {"H1": (4.5, 28.0), "H2": (145.5, 28.0), "H3": (4.5, 89.5), "H4": (145.5, 89.5)}
USB_X = {"J1": 75.0, "J2": 135.0}
D3_POS = (90.0, 92.75)

# Lane-specific X shift of the analog sub-block (DAC, attenuator, OPA1612) relative to the jack axis.
# Lane 1 is moved +1.0 mm so the OPA1612 group clears the H1 keep-out (courtyard edge X 7.99).
ANALOG_SHIFT = {1: 1.0, 2: 0.0, 3: 0.0, 4: 0.0}

P = {}


def put(ref, x, y, rot=0, side="F", aim=None):
    if ref in P:
        raise ValueError(f"{ref} placed twice")
    P[ref] = (round(x, 3), round(y, 3), rot, side, aim)


# ------------------------------------------------------------------ mechanical parts (interface.yaml)
for ref, (x, y) in HOLES.items():
    put(ref, x, y)
for n, xj in enumerate(JACK_X, start=1):
    jref = f"J{4 + n}01"
    # footprint origin = pad T at (X_axis + 8.115, 16.20); fp +x -> board -Y, fp +y -> board -X  => rot 270
    put(jref, xj + 8.115, 16.20, 270)
    # pot on the bottom: footprint (0,0) at Y 8.87, fp +y -> board -Y, flipped left-right
    # KiCad flips top-bottom (mirror in Y); + rot 180 = the physical left-right turn-over (fp +y -> board -Y)
    put(f"RV{4 + n}01", POT_X[n - 1], POT_FP_Y, 180, "B")
for n, xt in TOGGLE_X.items():
    put(f"SW{4 + n}01", xt, 7.33, 0)       # footprint (0,0) at Y 7.33, fp +y -> board -Y
put("J1", USB_X["J1"], 90.85, 180)         # fp (0,0) at Y 94.5 - 3.65, opening (+y) toward the rear
put("J2", USB_X["J2"], 90.85, 180)
put("D3", *D3_POS, 0)


# ------------------------------------------------------------------ source lanes k = 1..4
BRIDGE_Y, BUFFER_Y, DAC_Y, OPA_Y = 67.0, 56.9, 45.8, 28.0


def source_lane(k):
    xj = JACK_X[k - 1]
    s = ANALOG_SHIFT[k]
    r = lambda i: f"{100 * k + i:02d}"  # noqa: E731
    U = lambda i: f"U{r(i)}"            # noqa: E731
    C = lambda i: f"C{r(i)}"            # noqa: E731
    R = lambda i: f"R{r(i)}"            # noqa: E731

    # --- USB bridge PCM2706C (TQFP-32), rot 0: I2S DATA/SCK/BCK on the +X face (front half), LRCK on the -X face,
    #     USB D-/D+/VBUS on the +X face (rear half), XTI/XTO + DT/VDD on the front face, VCCL/VCCR/VCOM at the rear.
    br, yb = U(1), BRIDGE_Y
    put(br, xj, yb, 0)
    put(C(5), xj - 2.7, yb + 6.9, 90, aim=f"{br}.32")    # VCOM 1u
    put(C(3), xj - 1.0, yb + 6.9, 90, aim=f"{br}.30")    # VCCR 1u
    put(C(2), xj + 0.7, yb + 6.9, 90, aim=f"{br}.27")    # VCCL 1u
    put(C(6), xj + 6.22, yb + 4.7, 90, aim=f"{br}.24")   # V_BR 4.7u (0805) (-0.18 X: USB pair slot, routing)
    # Gate 4: C k04 (VDD 1u) sits at pin 21 (G4-09), so the USB 22R pair moves 2.1 mm east and the D+ pull-up
    # R k03 sits between them and C k06, west of the hub-side pair (its branch stays on L1, G4-03)
    put(R(2), xj + 9.1, yb + 0.85, 180)                  # D- 22R (bridge end); rot 180: pad 1 (hub side) faces the hub
    put(R(1), xj + 9.1, yb + 2.45, 180)                  # D+ 22R (routing: pad 2 = bridge side on the left)
    put(R(3), xj + 7.975, yb + 4.7, 90)                  # D+ 1.5k pull-up above R k01.2, 0.3 west (USB pair lane east of it)
    put(C(1), xj - 6.6, yb + 2.3, 90, aim=f"{br}.2")     # VCCP 1u
    put(f"TP{19 + k}", xj - 6.6, yb + 6.2)               # S{k}_BR_VDD
    put(C(4), xj + 6.65, yb - 0.7, 0, aim=f"{br}.21")     # VDD 1u at pin 21 (G4-09); pad 2 GND to its own via
    put(R(4), xj + 3.15, yb - 6.45, 0)                   # DT pull-up 1.5k (pins 15/16; +1.35: XTO channel, and the LRCK hop + its GND via west of it, Gate 4)
    # crystal cluster at the front-left of the bridge (XTI/XTO are front-face pins 12/13)
    put(f"Y{r(1)}", xj - 1.6, yb - 7.4, 270)
    put(C(7), xj - 4.4, yb - 7.4, 90)                    # XTI load 33p
    put(C(8), xj - 1.4, yb - 11.0, 0)                    # XTO load 33p
    put(R(5), xj - 6.1, yb - 7.4, 270)                   # 1M feedback (rot 270: pad 1 = XTI on the rear side, short XTO, routing)

    # --- isolation buffer 74LVC125A (TSSOP-14) on the domain boundary, in front of the bridge's I2S face
    bf, yf = U(4), BUFFER_Y
    put(bf, xj + 4.5, yf, 0)
    put(C(9), xj + 8.9, yb - 6.45, 0, aim=f"{bf}.14")    # VCC 100n

    # --- DAC PCM5102A (TSSOP-20), rot 90: digital pins (11-20) on the rear face, analog (1-10) on the front face
    dac = U(2)
    xd, yd = xj + s, DAC_Y
    put(dac, xd, yd, 90)
    # 22R series resistors (damping) between buffer and DAC, in DAC pin order LRCK, DATA, BCK, SCK.
    # rot 270: pad 1 (_BUF) faces the buffer, pad 2 faces the DAC. The one remaining I2S crossing per lane (SCK_BUF
    # vs BCK, see placement_notes) passes between the pads of the BCK 22R.
    put(R(7), xd - 0.25, yd + 5.6, 270)
    put(R(8), xd + 1.45, yd + 5.6, 270)
    put(R(6), xd + 3.15, yd + 5.6, 270)
    put(R(9), xd + 4.85, yd + 5.6, 270)
    put(C(16), xd - 2.6, yd + 5.6, 90, aim=f"{dac}.18")  # LDOO 100n
    put(C(14), xd - 4.4, yd + 5.2, 90, aim=f"{dac}.20")  # DVDD 100n
    put(C(15), xd - 6.4, yd + 4.6, 90, aim=f"{dac}.20")  # DVDD 10u (0805)
    put(C(17), xd - 1.875, yd - 4.6, 0)                  # CAPP-CAPM 2.2u, straight under pins 2/4
    put(C(10), xd - 4.4, yd - 4.4, 90, aim=f"{dac}.1")   # CPVDD 100n
    put(C(12), xd - 6.4, yd - 4.2, 90, aim=f"{dac}.1")   # CPVDD 10u (0805)
    put(C(18), xd - 1.6, yd - 6.6, 0, aim=f"{dac}.5")    # VNEG 2.2u (second row; VNEG runs between CAPM and OUTL)
    put(C(11), xd + 3.0, yd - 4.6, 0, aim=f"{dac}.8")    # AVDD 100n
    put(C(13), xd + 5.6, yd - 3.9, 90, aim=f"{dac}.8")   # AVDD 10u (0805)
    # I2S test points (BCK, LRCK, DATA, SCK) in a column on the lane's left side
    tp0 = 24 + 4 * (k - 1)
    # TP order top->bottom LRCK, DATA, BCK, SCK = the DAC pin order, so the TP stubs (routed under the DAC body) never cross
    for i, y in enumerate((47.0, 52.6, 49.8, 44.2)):   # i = 0 BCK, 1 LRCK, 2 DATA, 3 SCK
        put(f"TP{tp0 + i}", xj - 10.3, y)
    # output RC + attenuator: OUTL/OUTR leave the front face in the middle; L chain left, R chain right
    put(R(10), xd - 1.0, yd - 9.6, 90)                   # OUTL 470R
    put(C(19), xd - 2.7, yd - 9.6, 90)                   # FL 2.2n
    put(R(12), xd - 1.0, yd - 12.9, 90)                  # FL->ATT_L 4.7k
    put(R(14), xd - 2.7, yd - 12.9, 90)                  # ATT_L shunt 4.7k
    put(R(11), xd + 2.6, yd - 9.6, 90)                   # OUTR 470R
    put(C(20), xd + 4.3, yd - 9.6, 90)                   # FR 2.2n
    put(R(13), xd + 2.6, yd - 12.9, 90)                  # FR->ATT_R 4.7k
    put(R(15), xd + 4.3, yd - 12.9, 90)                  # ATT_R shunt 4.7k

    # --- OPA1612 buffer (SOIC-8), rot 0: A half (L) on the left, B half (R) on the right
    op = U(3)
    put(op, xd + 0.8, OPA_Y, 0)
    put(C(21), xd + 5.8, OPA_Y + 1.4, 90, aim=f"{op}.8")  # V+ 100n
    if k == 1:
        # Gate 4 (G4-09): lane 1's V- cap sits inside H1's 5 mm L4/via keep-out at the usual spot (its GND pad
        # had no via within 4.7 mm): below the OPA1612 instead, GND pad toward open board for its via
        put(C(22), xd - 1.7, OPA_Y - 3.6, 0, aim=f"{op}.4")
    else:
        put(C(22), xd - 3.8, OPA_Y - 1.9, 90, aim=f"{op}.4")  # V- 100n
    put(R(16), xd - 3.8, OPA_Y + 1.2, 90)                 # BUF_L -> SRCk_L 22R
    put(R(17), xd + 5.8, OPA_Y - 1.8, 90)                 # BUF_R -> SRCk_R 22R


# ------------------------------------------------------------------ output lanes n = 1..4 (front strip)
def output_lane(n):
    xj = JACK_X[n - 1]
    b = 4 + n
    ref = lambda p, i: f"{p}{100 * b + i}"  # noqa: E731
    drv = ref("U", 1)
    # OPA1622 (VSON-10) rot 180: outputs (OUT_L, OUT_R) face the jack (-X), inputs/supplies face +X
    put(drv, xj + 15.0, 19.6, 180)
    put(ref("R", 1), xj + 14.3, 16.6, 0)                     # OUT_L -> FB_L 1.0k
    put(ref("R", 2), xj + 14.3, 22.6, 0)                     # OUT_R -> FB_R 1.0k
    put(ref("C", 1), xj + 18.9, 18.7, 0, aim=f"{drv}.2")     # V+ 100n
    put(ref("C", 2), xj + 19.1, 16.4, 0, aim=f"{drv}.2")     # V+ 4.7u (0805)
    put(ref("C", 3), xj + 18.9, 20.5, 0, aim=f"{drv}.4")     # V- 100n
    put(ref("C", 4), xj + 18.9, 22.3, 0, aim=f"{drv}.4")     # V- 1u
    if n >= 2:  # bleed resistors right at the toggle COM pins (2 = POT_L, 5 = POT_R)
        xt = TOGGLE_X[n]
        # Gate 4 (G4-03): POT_R's bleed (R b04, COM pin 5 is the nearer pin) in the lower slot, so POT_R runs
        # straight up on L1 and POT_L passes west of the toggle (no L4 jump across the V_POS band edge)
        put(ref("R", 4), xt, 13.3, 0, aim=f"SW{b}01.5")
        put(ref("R", 3), xt, 15.0, 0, aim=f"SW{b}01.2")


for _k in range(1, 5):
    source_lane(_k)
    output_lane(_k)

# ------------------------------------------------------------------ rear zone: USB input (J1), hub, bridge power
put("U1", 75.0, 82.6, 90)                  # USBLC6 flow-through, D+ column left, D- column right
put("R2", 70.3, 83.0, 90)                  # CC2 5.1k
put("R1", 78.1, 83.0, 90)                  # CC1 5.1k
put("D1", 60.6, 91.1, 0)                   # SMAJ6.0A on VBUS_J1
put("FB1", 66.6, 91.4, 0)
put("C20", 72.1, 83.4, 90, aim="J1.B4")    # VBUS_J1 100n at the connector
put("U2", 63.2, 86.4, 0)                   # TPS2553 eFuse
put("C43", 58.2, 86.9, 90, aim="U2.1")     # VBUS_F 1u
put("C1", 59.9, 86.9, 90, aim="U2.1")      # VBUS_F 100n
put("C2", 66.6, 87.6, 90, aim="U2.6")      # V_USB 100n
put("C45", 67.1, 84.0, 0, aim="U2.6")      # V_USB 4.7u
put("R15", 63.2, 83.3, 0)                  # ILIM 59k 0.1 %
put("R16", 59.2, 83.9, 0)                  # FAULT pull-up
for i, x in enumerate((56.0, 59.0, 62.0, 65.0)):
    put(f"TP{1 + i}", x, 81.2)             # VBUS_J1, VBUS_F, V_USB, EFUSE_FAULT (Y 81.2: S1 USB pair runs below, routing)
put("TP5", 68.2, 81.2)                      # 3V3_HUB

put("U16", 75.0, 76.0, 90)                 # CH334F: upstream on the rear face (to U1/J1), downstream on the +X side
put("Y2", 75.0, 70.6, 180)                 # hub crystal in front, away from the USB pairs
put("C62", 70.8, 77.6, 0, aim="U16.19")    # V5 1u
put("C63", 70.8, 75.95, 0, aim="U16.20")   # VDD33 100n
put("C64", 70.55, 74.1, 0, aim="U16.20")   # VDD33 10u
put("R52", 70.7, 71.6, 0)                  # PWREN# pull-up (+0.6 X: two USB pairs pass west of it; HUB_OVCUR_N passes east of it, Gate 4)
put("R53", 70.9, 69.9, 0)                  # OVCUR# pull-up (+0.8 X, routing)
put("TP18", 53.0, 81.35)                   # HUB_OVCUR_N (moved off the S1/S2 USB pair channels, routing)
put("U17", 63.0, 77.0, 0)                  # TPS7A2033 -> 3V3_HUB
put("C60", 60.0, 77.0, 90, aim="U17.1")    # V_USB 1u (+0.5 in Y: opens the S1 USB pair corridor at Y 74.7, routing)
put("C61", 66.4, 77.6, 90, aim="U17.5")    # 3V3_HUB 1u
put("U18", 63.0, 72.4, 0)                  # TPS2552 -> V_BR
put("C65", 60.0, 72.6, 90, aim="U18.1")    # V_USB 100n (-0.3 in Y: S1 USB pair corridor, routing)
put("R51", 65.9, 71.6, 270)                # BRSW_ILIM (-0.5 X: S1/S2 USB pair column; Gate 4: -1.0 Y for the U18.6 V_BR via, rot 270 so pad 1 faces U18 pin 5)
put("TP6", 65.4, 68.85)                    # V_BR (moved 1.2 left: S1/S2 USB pair column at X 68; -0.35 Y: R51 courtyard, Gate 4)

# status LED drivers next to D3 (rear, right of J1)
put("Q1", 95.0, 90.6, 0)
put("Q2", 99.5, 90.6, 0)
put("Q3", 104.0, 90.6, 0)
put("R13", 95.0, 86.6, 0)
put("R49", 99.5, 86.6, 0)
put("R50", 104.0, 86.6, 0)

# ------------------------------------------------------------------ domain boundary, centre (X 61-79, Y 54-67)
put("D4", 64.0, 64.5, 0)                   # BAT54C SSPND1/2
put("D5", 76.0, 64.5, 0)                   # BAT54C SSPND3/4
put("R17", 72.0, 64.5, 0)                  # SSPND_ANY pull-down
put("R47", 72.0, 62.6, 0)                  # SSPND_ANY -> buffer input
put("U19", 72.0, 59.8, 0)                  # SN74LVC1G17 -> RAIL_EN (3V3_D)
put("C66", 74.6, 59.8, 90, aim="U19.5")
put("R48", 72.0, 57.2, 0)                  # RAIL_EN pull-down
put("TP16", 77.4, 60.4)                    # SSPND_ANY
put("U20", 66.0, 58.6, 0)                  # TPS3808 USB-loss supervisor
put("C67", 68.6, 58.6, 90, aim="U20.4")
put("R55", 63.4, 58.6, 90)                 # SUP2_SENSE divider (bottom)
put("R54", 66.0, 61.4, 0)                  # SUP2_SENSE divider (top, from V_USB)
put("R56", 66.0, 55.4, 0)                  # SUP2_CT
put("TP19", 62.4, 55.0)                    # SUP2_SENSE
put("TP40", 68.0, 46.0)                    # GND loop (centre)
put("TP41", 75.0, 30.0)                    # GND loop (front centre)

# ------------------------------------------------------------------ aux input + power block (right edge)
put("R4", 128.4, 83.2, 90)                 # AUX CC2 5.1k
put("R3", 126.7, 83.2, 90)                 # AUX CC1 5.1k
put("D2", 145.4, 83.4, 0)                  # SMAJ6.0A on VBUS_J2
put("FB2", 139.2, 82.6, 90)
put("TP7", 136.6, 81.6)                    # VBUS_J2
put("U3", 145.5, 77.5, 0)                  # TPS2121 power mux
put("C46", 146.9, 73.6, 0, aim="U3.7")     # V_AUX 10u
put("C3", 147.9, 76.3, 90, aim="U3.7")      # V_AUX 100n
put("C47", 142.6, 77.6, 90, aim="U3.1")    # V_SYS 10u
put("C54", 142.0, 80.5, 0, aim="U3.1")     # V_SYS 22u
put("R25", 148.6, 80.0, 90)                # ILM (Gate 4: swapped with C4 so MUX_ILM / MUX_SS leave pins 10 / 11
put("C4", 145.5, 80.85, 0)                 # SS   without crossing: pin 11 -> left, pin 10 -> right;
                                           # +0.25 Y (round 2; D2 courtyard above): MUX_ILM passes between C4 and the U3.9 GND via)
put("R19", 138.9, 72.0, 90)
put("R24", 140.6, 72.0, 90)
put("R21", 142.3, 72.0, 90)
put("R22", 144.0, 72.0, 90)
put("TP8", 148.4, 71.0)                    # V_AUX
put("TP9", 137.0, 77.0)                    # V_SYS

put("U5", 143.5, 64.5, 0)                  # LM27761 charge pump (-3.9 V), far from the analog inputs
put("C24", 146.3, 65.0, 270)               # flying 1u (rot 270: pad 1 = FLY_P next to U5.8, no crossing; routing)
put("C37", 140.0, 66.6, 0, aim="U5.1")     # VIN 4.7u
put("C38", 140.0, 64.3, 0, aim="U5.3")     # CP_OUT 10u
put("C36", 140.0, 62.0, 0, aim="U5.4")     # V_NEG 4.7u
put("R26", 146.3, 61.6, 90)
put("R27", 148.0, 61.6, 90)
put("TP12", 148.5, 66.6)                   # CP_OUT
put("TP11", 136.9, 62.0)                   # V_NEG

put("U6", 143.5, 57.6, 0)                  # TPS7A2033 -> 3V3_D (always on with aux)
put("C22", 139.9, 57.9, 90, aim="U6.1")
put("C49", 147.2, 57.9, 90, aim="U6.5")
put("TP13", 137.0, 57.9)                   # 3V3_D
put("U4", 143.5, 51.4, 0)                  # TPS7A2042 -> V_POS +4.2 V
put("C21", 139.9, 51.7, 90, aim="U4.1")
put("C48", 147.2, 51.7, 90, aim="U4.5")
put("TP10", 137.0, 51.7)                   # V_POS
put("U7", 143.5, 45.2, 0)                  # TPS7A2033 -> 3V3_A
put("C23", 139.9, 45.5, 90, aim="U7.1")
put("C50", 147.2, 45.5, 90, aim="U7.5")
put("TP14", 137.0, 45.5)                   # 3V3_A
put("U15", 143.5, 39.0, 0)                 # TPS3808 aux supervisor -> AMP_EN
put("C19", 140.4, 39.6, 90, aim="U15.1")
put("R28", 141.0, 35.2, 90)
put("R29", 142.7, 35.2, 90)
put("R30", 144.4, 35.2, 90)
put("R18", 146.1, 35.2, 90)                # AMP_EN pull-up to 3V3_A
put("TP15", 137.0, 39.4)                   # RAIL_EN
put("TP17", 147.6, 39.0)                   # AMP_EN

# ------------------------------------------------------------------ zone annotations for the 2D plot (Cmts.User)
ZONES = [
    ("R  USB / digital (USB domain)", 0.5, 57.5, 149.5, 93.5),
    ("M  DAC + analog (aux domain)", 0.5, 31.0, 132.5, 56.5),
    ("F  analog out / front panel", 0.5, 0.5, 149.5, 30.5),
    ("POWER (aux)", 133.0, 31.0, 149.5, 73.0),
]
BOUNDARY_Y = 57.0   # USB/aux domain boundary (isolation buffers straddle it)
