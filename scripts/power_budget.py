#!/usr/bin/env python3
"""ML-HPA4 power budget, rail headroom and thermal check -- rev B (ADR-008, multi-source).

Architecture rev B (ADR-008, user decisions 2026-12-14):
  * USB VBUS -> TPS2553 eFuse (<= 500 mA) -> V_USB powers ONLY the USB hub and the
    4 x PCM2706C bridges (digital side).
  * Everything else (4 x PCM5102A, 4 x OPA1612 buffers, 4 x OPA1622 drivers, LED) runs
    from the rear "5V DC" aux input ONLY (V_SYS). Without aux the outputs stay muted.

Every constant has a source tag:  [DS:<part> <section>] = datasheet value,
[USB] = USB 2.0 / Type-C spec value, [LCSC] = LCSC/JLCPCB listing value (to be
replaced by the datasheet value in Phase 2), [ASSUME] = engineering assumption that
must be confirmed on the bench (listed in docs/bringup_test_plan.md).

Worst case per the requirements: all 4 outputs, both channels, continuous
full-scale sine (0 dBFS) at max volume into 32 ohm. 16 ohm is reported for
information only.

Run:  .venv/bin/python scripts/power_budget.py            (prints report)
      .venv/bin/python scripts/power_budget.py --md out.md (also writes markdown)
Exit code 1 if a check fails.
"""
import argparse
import math
import sys

# ---------------------------------------------------------------- USB input
VBUS_NOM = 5.00
VBUS_MIN_DEVICE = 4.40   # [USB] USB 2.0 min at a bus-powered device (after cable drop)
I_USB_DEFAULT = 0.500    # [USB] USB 2.0 configured / Type-C "Default USB Power"
I_USB_UNCONFIG = 0.100   # [USB] USB 2.0 limit before configuration
I_HUB_PORT_BUSPWR = 0.100  # [USB] 11.13: a bus-powered hub grants 100 mA per downstream port
SUSPEND_LIMIT = 0.0030   # R5.3 as changed by the user 2026-12-14 (G2B-03): <= 3.0 mA (USB 2.0 7.2.3 says 2.5 mA)

R_FERRITE = 0.045        # [DS:BLM21PG221SN1D] DCR 45 mohm max (BOM FB1)
R_EFUSE = 0.135          # [DS:TPS2553 6.5] RDS(on) max 135 mohm (DBV)
RILIM_TOL = 0.001        # BOM R15 59.0k 0.1 %


def efuse_limits(rilim_k, tol=RILIM_TOL):
    """[DS:TPS2553 8.2 eq.1-3] current-limit threshold vs RILIM (kohm) -> (min,nom,max) A.
    The DS equations exclude resistor tolerance (DS 8.5.1), so min uses R(1+tol), max R(1-tol)."""
    return (25230 / (rilim_k * (1 + tol)) ** 1.016 / 1000, 23950 / rilim_k ** 0.977 / 1000,
            22980 / (rilim_k * (1 - tol)) ** 0.94 / 1000)


# ------------------------------------------------------ USB side: hub + 4 bridges
N_SRC = 4                # independent USB audio devices = DACs = buffers (ADR-008)
# Hub = WCH CH334F (Phase 2 v2). DS 4.2 ICC gives TYPICAL values only: 85 mA with 4 HIGH-speed downstream
# devices, 25 mA with 4 full-speed ones (our case). The 85 mA typical of the heavier case is used as the bound
# (3.4x the typical of our case); no DS maximum exists (G2B-13).
HUB_I = 0.085            # [DS:CH334 4.2] ICC typ, upstream HS, 4 downstream HS
HUB_I_SUSPEND = 0.0004   # [DS:CH334 4.2] ISLP max (without the 1.5k upstream pull-up, counted below)
LDO_HUB_IQ = 0.00001     # [ASSUME] TPS7A2033 ground current at light load (U17)
R_BRSW = 0.135           # [DS:TPS2552 6.5] rDS(on) max -40..125 C (DBV), bridge VBUS switch U18
LED_USB_I = 0.0029       # orange LED (5.0-2.1)/1.0k; green 0.45 mA, never both (R7.1)
HUB_DESCRIPTOR = 0.100   # [ASSUME] hub bMaxPower; bus-powered hub incl. its own logic
PCM2706C_I = 0.046       # [DS:PCM2706C 7.6] 46 mA max (headphone DAC operation; I2S mode less)
PCM2706C_I_SUSPEND = 0.00019  # [DS:PCM2706C 7.6] 190 uA max
PCM2706C_DESCRIPTOR = 0.100   # [DS:PCM2706C pin HOST] HOST low -> 100 mA bMaxPower (ADR-008)
PCM2706C_VBUS_MIN = 4.35      # [DS:PCM2706C 7.3] bus-powered VBUS min
USB_SUSPEND_TERMS = {    # mA, host suspended; aux may or may not be present (aux load is not on USB)
    "CH334F suspend [DS 4.2 ISLP 0.4 mA max]": HUB_I_SUSPEND * 1000,
    "TPS7A2033 (3V3_HUB) ground current [ASSUME 10 uA]": LDO_HUB_IQ * 1000,
    "TPS2552 supply current, enabled [DS:TPS2552 6.5 IIN_on max at RILIM 82k ~0.15 mA]": 0.15,
    "4 x PCM2706C suspend [DS 190 uA max]": N_SRC * 0.19,
    "TPS2553 supply current [DS:TPS2553 6.5 IIN_on max ~0.15 mA]": 0.15,
    "hub upstream D+ 1.5k pull-up into host 15k [USB]": 3.3 / 16.5,
    "4 x bridge D+ 1.5k pull-up into hub downstream 15k (G2B-03) [USB, DS:CH334 p.1]": N_SRC * 3.3 / 16.5,
    "CH334F PSELF internal pull-up into GND strap [DS:CH334 4.2 IPU 80 uA max]": 0.08,
    "PWREN# pull-up 100k (hub drives PWREN# low while ports powered) [3.3 V/100k]": 0.033,
    "U20 V_USB sense divider 330k+39k [5.25 V/369k]": 5.25 / 369,
    "R53 OVCUR# 10k pull-up vs CH334 IPDOC pull-down [DS:CH334 4.2, 40 uA max] (G2B-21)": 0.04,
    "SMAJ6.0A leakage at 5.25 V [ASSUME 100 uA, bench B14]": 0.10,
}

# ------------------------------------------------------- aux 5 V input (required)
AUX_ILIM_MIN = 1.0       # [DS:TPS2121 7.5] RILM 80 kohm -> 1.0 A min (aux protection kept, ADR-007)
AUX_V_MIN = 4.75         # [ASSUME] 5 V +-5 % adapter
R_AUX_PATH = 0.045 + 0.100   # ferrite + TPS2121 RON max [DS:TPS2121 7.5]

# ---------------------------------------------------------------- rails
V_POS = 4.20             # TPS7A2042 fixed 4.2 V  [DS:TPS7A20 ordering]
V_NEG = -3.90            # LM27761 1.22 V x (1 + 220k/100k) [DS:LM27761 7.2.2]
LDO_POS_DROPOUT = 0.145  # [DS:TPS7A20 5.5] 145 mV @300 mA
LDO_POS_IGND = 0.002     # [DS:TPS7A20 5.5]
LDO_POS_IMAX = 0.300     # [DS:TPS7A20 5.3]
INV_ROUT = 2.5           # [DS:LM27761 5.5] + margin [ASSUME]
INV_LDO_DROPOUT = 0.10   # [ASSUME] at up to 250 mA
INV_IQ = 0.0006          # [DS:LM27761 5.5]
INV_IOUT_MAX = 0.250     # [DS:LM27761 5.3]
LDO_3V3_IMAX = 0.300     # [DS:TPS7A20 5.3] (3V3_A and 3V3_D are TPS7A2033)

# --------------------------------------------------------------- loads (aux side)
N_CH = 2 * 4             # driver channels (4 stereo outputs)
OPA1622_IQ = 0.0033      # [DS:OPA1622 6.5] 3.3 mA max per channel
OPA1622_HEADROOM = 1.0   # [ASSUME] swing from rail at <= 100 mA
OPA1622_RTHJA = 47.6     # [DS:OPA1622 6.4] VSON-10
BUF_IQ = 0.0036 * 2      # [DS:OPA1612 6.5] 3.6 mA/ch max, 2 ch per buffer
DAC_I_AVDD = 0.011       # [DS:PCM5102A 6.5] AVDD + CPVDD 11 mA max (3V3_A)
DAC_I_DVDD = 0.013       # [DS:PCM5102A 6.5] DVDD 13 mA max (3V3_D)
LED_I = 0.002            # [ASSUME]
MISC_I = 0.005           # [ASSUME] supervisor, pull-ups, OR logic
T_AMB_INSIDE = 45.0      # [ASSUME]


def usb_side():
    return HUB_I + N_SRC * PCM2706C_I + LED_USB_I


def aux_side(v_rms, r_load):
    ipk = v_rms * math.sqrt(2) / r_load
    i_rail_ch = ipk / math.pi                 # class AB: each rail Ipk/pi per channel
    i_pos = N_CH * (i_rail_ch + OPA1622_IQ) + N_SRC * BUF_IQ
    i_neg = i_pos
    i_3v3a = N_SRC * DAC_I_AVDD
    i_3v3d = N_SRC * DAC_I_DVDD + MISC_I + LED_I
    total = (i_pos + LDO_POS_IGND) + (i_neg + INV_IQ) + i_3v3a + i_3v3d
    return {"ipk": ipk, "i_pos": i_pos, "i_neg": i_neg, "i_3v3a": i_3v3a, "i_3v3d": i_3v3d,
            "total": total}


def headroom(v_rms, a, v_in):
    v_sys = v_in - a["total"] * R_AUX_PATH
    v_pos = min(V_POS, v_sys - LDO_POS_DROPOUT)
    v_neg = max(V_NEG, -(v_sys - a["i_neg"] * INV_ROUT) + INV_LDO_DROPOUT)
    swing = min(v_pos, -v_neg) - OPA1622_HEADROOM
    vpk = v_rms * math.sqrt(2)
    return {"v_sys": v_sys, "v_pos": v_pos, "v_neg": v_neg, "vpk": vpk, "swing": swing,
            "ok": swing >= vpk}


def thermal(v_rms, r_load, a, v_in):
    vs = (V_POS - V_NEG) / 2
    vpk = min(v_rms * math.sqrt(2), 2 * vs / math.pi)
    p_ch = 2 * vs * vpk / (math.pi * r_load) - vpk ** 2 / (2 * r_load)
    p_pkg = 2 * p_ch + 2 * OPA1622_IQ * (V_POS - V_NEG)
    return {
        "p_opa": p_pkg, "t_opa": T_AMB_INSIDE + p_pkg * OPA1622_RTHJA,
        "p_ldo": (v_in - V_POS) * a["i_pos"], "t_ldo": T_AMB_INSIDE + (v_in - V_POS) * a["i_pos"] * 187.1,
        "p_inv": a["i_neg"] * (v_in - abs(V_NEG)),
        "t_inv": T_AMB_INSIDE + a["i_neg"] * (v_in - abs(V_NEG)) * 67.7,
        "p_3v3d": (v_in - 3.3) * a["i_3v3d"], "t_3v3d": T_AMB_INSIDE + (v_in - 3.3) * a["i_3v3d"] * 187.1,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--md", help="write markdown report here")
    ap.add_argument("--rilim", type=float, default=59.0, help="TPS2553 RILIM in kohm (0.1 %%)")
    ap.add_argument("--vrms", type=float, default=1.0, help="max output at 0 dBFS (ADR-005)")
    a = ap.parse_args()
    out = []
    p = out.append
    checks = []

    def check(name, ok, detail):
        checks.append(ok)
        p(f"  [{'ok' if ok else 'FAIL'}] {name}: {detail}")

    lo, nom, hi = efuse_limits(a.rilim)
    p(f"ML-HPA4 power budget rev B (ADR-008): {N_SRC} USB audio devices behind a hub; analog on aux only")
    p("")
    p(f"USB side (V_USB, behind TPS2553 RILIM {a.rilim:.1f}k: trip {lo*1e3:.0f}/{nom*1e3:.0f}/{hi*1e3:.0f} mA min/nom/max)")
    i_usb = usb_side()
    check("eFuse max trip <= 500 mA", hi <= I_USB_DEFAULT, f"{hi*1e3:.0f} mA")
    check("hub + 4 bridges < eFuse min trip", i_usb < lo,
          f"{i_usb*1e3:.0f} mA (hub {HUB_I*1e3:.0f} + {N_SRC} x {PCM2706C_I*1e3:.0f} + LED {LED_USB_I*1e3:.1f}) vs {lo*1e3:.0f} mA, "
          f"margin {(lo-i_usb)*1e3:.0f} mA")
    desc = HUB_DESCRIPTOR + 0  # the hub's bMaxPower covers its downstream port budget (USB 11.13)
    check("bridges fit bus-powered hub ports (HOST pin low)", PCM2706C_DESCRIPTOR <= I_HUB_PORT_BUSPWR
          and PCM2706C_I <= I_HUB_PORT_BUSPWR,
          f"each bridge declares {PCM2706C_DESCRIPTOR*1e3:.0f} mA, draws <= {PCM2706C_I*1e3:.0f} mA; "
          f"port budget {I_HUB_PORT_BUSPWR*1e3:.0f} mA")
    check("hub declared power <= 500 mA", desc + N_SRC * I_HUB_PORT_BUSPWR <= I_USB_DEFAULT,
          f"hub {desc*1e3:.0f} + {N_SRC} x {I_HUB_PORT_BUSPWR*1e3:.0f} = "
          f"{(desc + N_SRC*I_HUB_PORT_BUSPWR)*1e3:.0f} mA as seen by the host")
    pre = HUB_I
    check("attach -> configuration < 100 mA (bridges powered by hub port power, ADR-008)",
          pre < I_USB_UNCONFIG, f"hub only {pre*1e3:.0f} mA (TPS2552 off until hub PWREN#) [DS:CH334 4.2]")
    v_usb_min = VBUS_MIN_DEVICE - i_usb * (R_FERRITE + R_EFUSE)
    v_br_min = v_usb_min - N_SRC * PCM2706C_I * R_BRSW
    dev = v_br_min < PCM2706C_VBUS_MIN
    p(f"  [{'DEVIATION' if dev else 'ok'}] PCM2706C VBUS at a 4.40 V port, all max values stacked: {v_br_min:.3f} V vs "
      f"{PCM2706C_VBUS_MIN} V min (ferrite + eFuse + TPS2552 at max RDS(on)). "
      f"{'Accepted by the user 2026-12-14 (rev B, like G2-06); bench B15' if dev else ''}")
    if dev:
        p(f"        at typical RDS(on) (TPS2553 ~85, TPS2552 85 mOhm) and 4.75 V source: "
          f"{4.75 - i_usb*(R_FERRITE+0.085) - N_SRC*PCM2706C_I*0.085 - 0.25:.2f} V with 250 mV cable drop")
    i_susp = sum(USB_SUSPEND_TERMS.values()) / 1000
    check("USB suspend current", i_susp < SUSPEND_LIMIT,
          f"{i_susp*1e3:.2f} mA vs {SUSPEND_LIMIT*1e3:.1f} mA (R5.3, user deviation from USB 2.5 mA, 2026-12-14; bench B14)")
    for k, v in USB_SUSPEND_TERMS.items():
        p(f"        {v:6.3f} mA  {k}")
    # R6.6: USB loss -> V_USB falls -> U20 (TPS3808, SENSE = V_USB x 39/369, VDD = 3V3_D from aux) pulls AMP_EN low.
    # Independent of the bridge POR (G2B-04). All USB-side caps discharge together into hub + bridges while streaming.
    c_usb = (N_SRC * 4.7 + 4.7 + 1.0 + 1.0 + 0.1 * 4) * 1.1e-6   # 4 x C{k}06, C45, C43, C60, 4 x 100 nF, +10 %
    trip2_max = 0.405 * 1.02 * (1 + 330 * 1.01 / (39 * 0.99))   # SENSE threshold +2 %, divider 1 % worst
    trip2_min = 0.405 * 0.98 * (1 + 330 * 0.99 / (39 * 1.01))
    i_usb_min = N_SRC * 0.015 + 0.020                           # [ASSUME] streaming bridges 15 mA, hub 20 mA (bench B18)
    t_usb = c_usb * (5.25 - trip2_max) / i_usb_min + 20e-6      # + TPS3808 SENSE->RESET delay [DS ~20 us]
    check("USB loss mutes within 1 ms (U20 on V_USB)", t_usb < 1e-3,
          f"{t_usb*1e3:.2f} ms ({c_usb*1e6:.0f} uF, 5.25 V -> trip max {trip2_max:.2f} V at min load {i_usb_min*1e3:.0f} mA) "
          f"[load ASSUME, bench B18]")
    v_usb_min_run = VBUS_MIN_DEVICE - i_usb * (R_FERRITE + R_EFUSE)
    check("U20 does not trip in normal use", trip2_max < v_usb_min_run,
          f"trip {trip2_min:.2f}-{trip2_max:.2f} V vs V_USB min {v_usb_min_run:.3f} V")
    p("")

    p(f"Aux side (V_SYS from '5V DC' only, ILM min {AUX_ILIM_MIN:.1f} A, adapter >= {AUX_V_MIN} V)")
    p("| Load | +rail mA | -rail mA | 3V3_A mA | 3V3_D mA | Total from aux mA | swing need/avail Vpk | OPA1622 W / Tj °C |")
    p("|---|---|---|---|---|---|---|---|")
    rows = {}
    for rl in (32, 16):
        s = aux_side(a.vrms, rl)
        h = headroom(a.vrms, s, AUX_V_MIN)
        t = thermal(a.vrms, rl, s, 5.25)
        rows[rl] = (s, h, t)
        p(f"| {rl} Ω{' (info)' if rl == 16 else ''} | {s['i_pos']*1e3:.0f} | {s['i_neg']*1e3:.0f} | "
          f"{s['i_3v3a']*1e3:.0f} | {s['i_3v3d']*1e3:.0f} | **{s['total']*1e3:.0f}** | "
          f"{h['vpk']:.2f} / {h['swing']:.2f} | {t['p_opa']:.2f} / {t['t_opa']:.0f} |")
    s, h, t = rows[32]
    idle = aux_side(0.0, 32)
    p(f"  32 Ω all 8 ch @ {a.vrms} Vrms (requirement worst case); idle {idle['total']*1e3:.0f} mA:")
    check("aux current < ILM min", s["total"] < AUX_ILIM_MIN, f"{s['total']*1e3:.0f} mA vs {AUX_ILIM_MIN*1e3:.0f} mA")
    check("+4.2 V LDO current", s["i_pos"] <= LDO_POS_IMAX, f"{s['i_pos']*1e3:.0f} mA vs {LDO_POS_IMAX*1e3:.0f} mA")
    check("-3.9 V charge pump current", s["i_neg"] <= INV_IOUT_MAX, f"{s['i_neg']*1e3:.0f} mA vs {INV_IOUT_MAX*1e3:.0f} mA")
    check("3V3 LDO currents", max(s["i_3v3a"], s["i_3v3d"]) <= LDO_3V3_IMAX,
          f"A {s['i_3v3a']*1e3:.0f} / D {s['i_3v3d']*1e3:.0f} mA vs {LDO_3V3_IMAX*1e3:.0f} mA")
    check("output swing at 4.75 V adapter", h["ok"], f"need {h['vpk']:.2f} Vpk, have {h['swing']:.2f} Vpk "
          f"(rails +{h['v_pos']:.2f} / {h['v_neg']:.2f} V)")
    check("thermal (Tj < 125 °C)", max(t["t_opa"], t["t_ldo"], t["t_inv"], t["t_3v3d"]) < 125,
          f"OPA1622 {t['t_opa']:.0f}, +LDO {t['t_ldo']:.0f}, inverter {t['t_inv']:.0f}, 3V3_D {t['t_3v3d']:.0f} °C "
          f"at {T_AMB_INSIDE:.0f} °C inside")
    # R6.6: aux loss -> V_SYS falls to the TPS3808 trip (3.83 V) -> AMP_EN low
    c_sys = (10 + 22 + 1 + 4.7 + 1 + 1) * 1.1e-6        # C47 C54 C21 C37 C22 C23 (+10 %)
    trip_max = 0.405 * 1.02 * (1 + 330 * 1.01 / (39 * 0.99))
    idle_min = 0.5 * idle["total"]                       # [ASSUME] typical quiescents ~70 % of max; 50 % as the floor (G2B-16)
    t_aux = c_sys * (5.25 - trip_max) / idle_min + 20e-6
    check("aux loss mutes within 1 ms (TPS3808 on V_SYS)", t_aux < 1e-3,
          f"{t_aux*1e3:.2f} ms ({c_sys*1e6:.0f} uF, 5.25 V -> trip max {trip_max:.2f} V at min idle {idle_min*1e3:.0f} mA "
          f"= 50 % of max idle {idle['total']*1e3:.0f} mA) [ASSUME, bench B18]")
    check("supervisor release below V_SYS min", trip_max * 1.03 < AUX_V_MIN - s["total"] * R_AUX_PATH,
          f"release <= {trip_max*1.03:.2f} V vs V_SYS min {AUX_V_MIN - s['total']*R_AUX_PATH:.2f} V")
    s16 = rows[16][0]
    p(f"  info: 16 Ω all 8 ch full scale needs {s16['i_neg']*1e3:.0f} mA from the -3.9 V pump "
      f"(rated {INV_IOUT_MAX*1e3:.0f}, abs max 300) -> risk K2b, not a requirement case")
    ok = all(checks)
    p("")
    p(f"RESULT: {'PASS' if ok else 'FAIL'}")
    text = "\n".join(out)
    print(text)
    if a.md:
        open(a.md, "w").write(text + "\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
