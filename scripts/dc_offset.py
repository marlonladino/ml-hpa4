#!/usr/bin/env python3
"""Worst-case output DC offset at the jack (R6.6: |Voffset| < 5 mV). Gate 2 finding G2-02.

Chain: PCM5102A (bipolar zero error) -> 470R/4.7k/4.7k attenuator -> OPA1612 follower
-> 22R -> 10k log pot (top = buffer, bottom = GND) -> OPA1622 follower with RF in the
feedback path (OUT -> RF -> -IN) to cancel the bias-current error.

At pot ratio k (wiper fraction of the buffer signal), the source resistance seen by the
OPA1622 +IN is k(1-k)*R_POT. The OPA1622 IB is unipolar (same direction into both inputs,
DS 6.5 lists 1.2 typ / 2.0 max uA, no sign), so the error is IB*(Rs - RF) +- IOS*max(Rs,RF).
Upstream DC (DAC + OPA1612) is scaled by k.

Rev B (ADR-008, R3.7): outputs 2-4 have an On-Off-On toggle before the pot. In the centre (off)
position the pot top is not driven; a bleed resistor RX from the pot top to GND bounds the source
resistance: Rs = k*R_POT || ((1-k)*R_POT + RX), with no upstream DC. RX also loads the source
buffer when selected (BUF1 worst: pot 1 + 3 x (pot || RX)).

Run: .venv/bin/python scripts/dc_offset.py [--rf 1000] [--rx 2200]   Exit 1 if a worst case >= 5 mV.
"""
import argparse
import sys

LIMIT = 5e-3                       # R6.6
R_POT = 10e3                       # BOM RV1-RV4
DAC_BPZ = 2e-3                     # [DS:PCM5102A 6.5] bipolar zero error +-2 mV max
ATT = 4.7 / (0.47 + 4.7 + 4.7)     # BOM R31/R33/R35
R_ATT_TH = (0.47e3 + 4.7e3) * 4.7e3 / (0.47e3 + 4.7e3 + 4.7e3)
BUF_VOS, BUF_IB = 0.5e-3, 250e-9   # [DS:OPA1612 6.5] VOS +-0.5 mV (SOIC), IB +-250 nA
DRV_VOS = 0.5e-3                   # [DS:OPA1622 6.5] VOS +-0.5 mV (25 C; 0.6 mV over temp)
DRV_IB = (0.0, 2.0e-6)             # [DS:OPA1622 6.5] IB 1.2 typ / 2.0 max uA (unipolar), min not given
DRV_IOS = 50e-9                    # [DS:OPA1622 6.5] IOS +-50 nA


def worst(rf, ib_max=DRV_IB[1], drv_vos=DRV_VOS):
    up = DAC_BPZ * ATT + BUF_VOS + BUF_IB * R_ATT_TH
    w, at = 0.0, None
    for i in range(101):
        k = i / 100
        rs = k * (1 - k) * R_POT
        for ib in (DRV_IB[0], ib_max):
            bias = ib * (rs - rf)
            sym = drv_vos + DRV_IOS * max(rs, rf) + k * up
            v = abs(bias) + sym
            if v > w:
                w, at = v, (k, ib, rs)
    return w, at, up


def worst_off(rf, rx, ib_max=DRV_IB[1], drv_vos=DRV_VOS):
    """Toggle in the centre (off) position: pot top to GND through RX only."""
    w, at = 0.0, None
    for i in range(101):
        k = i / 100
        lo, hi = k * R_POT, (1 - k) * R_POT + rx
        rs = lo * hi / (lo + hi) if lo + hi else 0.0
        for ib in (DRV_IB[0], ib_max):
            v = abs(ib * (rs - rf)) + drv_vos + DRV_IOS * max(rs, rf)
            if v > w:
                w, at = v, (k, ib, rs)
    return w, at


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rf", type=float, default=1000.0, help="OPA1622 feedback resistor (ohm), BOM r1k group")
    ap.add_argument("--rx", type=float, default=2200.0, help="bleed resistor pot top -> GND on outputs 2-4 (ohm)")
    a = ap.parse_args()
    ok = True
    for rf in sorted({0.0, a.rf}):
        w, (k, ib, rs), up = worst(rf)
        wt, _, _ = worst(rf, ib_max=2.2e-6, drv_vos=0.6e-3)
        tag = "design" if rf == a.rf else "without RF (reference)"
        print(f"RF = {rf:6.0f} ohm ({tag}): worst |Vos| = {w*1e3:.2f} mV at k={k:.2f} (Rs {rs:.0f} ohm, IB {ib*1e6:.1f} uA); "
              f"over temperature {wt*1e3:.2f} mV; upstream DC {up*1e3:.2f} mV")
        if rf == a.rf:
            ok = w < LIMIT
    for rx in sorted({1e12, a.rx}):
        w, (k, ib, rs) = worst_off(a.rf, rx)
        wt, _ = worst_off(a.rf, rx, ib_max=2.2e-6, drv_vos=0.6e-3)
        tag = "design" if rx == a.rx else "no bleed resistor (reference)"
        print(f"toggle OFF, RX = {'open' if rx > 1e11 else f'{rx:.0f} ohm'} ({tag}): worst |Vos| = {w*1e3:.2f} mV at k={k:.2f} "
              f"(Rs {rs:.0f} ohm); over temperature {wt*1e3:.2f} mV")
        if rx == a.rx:
            ok = ok and w < LIMIT
    pot_rx = R_POT * a.rx / (R_POT + a.rx)
    load = 1 / (1 / R_POT + 3 / pot_rx)
    print(f"BUF1 worst load with all three toggles on source 1: {load:.0f} ohm (OPA1612 DS swing spec at 2 kOhm: "
          f"1.41 Vpk needs {1.41/load*1e3:.2f} mA, trivial; 22R isolation loss {20*__import__('math').log10(load/(load+22)):.2f} dB)")
    print(f"limit {LIMIT*1e3:.0f} mV (R6.6, 25 C datasheet limits) -> {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
