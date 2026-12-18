#!/usr/bin/env python3
"""ML-HPA4 stackup and controlled-impedance calculator (Phase 4, ADR-009).

What it does
  1. Holds the JLCPCB 4-layer 1.6 mm stackups we consider (values copied from
     https://jlcpcb.com/impedance, read 2026-12-14; the page has no version or date).
  2. Computes L1-over-L2 microstrip geometry two ways:
       a. Closed form: Hammerstad & Jensen (1980) single microstrip with the
          Wheeler/Hammerstad thickness correction, plus the IPC-2141A / Wadell
          edge-coupled approximation  Zdiff = 2*Z0*(1 - 0.48*exp(-0.96*s/h)).
          (IPC-2141A eq. for Z0 = 87/sqrt(er+1.41)*ln(5.98h/(0.8w+t)) is printed
          too, for reference only; it is poor for w/h > 1.)
       b. A quasi-static 2-D finite-difference field solver (Laplace, energy method)
          that includes the solder mask (Dk 3.8, 0.6 mil over copper, 1.2 mil over
          laminate, per the same JLCPCB page). This is the number we design to.
  3. Solves for the USB 90 ohm differential width at the chosen gap and the
     50 ohm single-ended width, and prints IPC-2221 current-capacity widths for
     the power net classes (currents from docs/power_budget.md).

Run:  .venv/bin/python scripts/impedance.py            (full, ~1 min)
      .venv/bin/python scripts/impedance.py --quick    (closed form only)
Exit code 0 = all checks pass (computed geometry within JLC capability and the
field-solver result within +-5 % of target; R8.3 allows +-10 %).
"""
from __future__ import annotations

import argparse
import math
import sys

import numpy as np

C0 = 299_792_458.0          # m/s
EPS0 = 8.8541878128e-12     # F/m
MIL = 0.0254                # mm

# --- JLCPCB stackups (mm), source: https://jlcpcb.com/impedance, read 2026-12-14 -------------
STACKUPS = {
    "JLC04161H-3313": dict(
        t_outer=0.035, t_inner=0.0152,        # 1 oz outer finished, 0.5 oz inner
        h_pp=0.0994, er_pp=4.1,               # 3313 x1 prepreg L1-L2 (and L3-L4)
        h_core=1.265, er_core=4.6,            # core L2-L3 incl. copper "1.3 mm H/HOZ"
    ),
    "JLC04161H-7628": dict(
        t_outer=0.035, t_inner=0.0152,
        h_pp=0.2104, er_pp=4.4,               # 7628 x1 prepreg
        h_core=1.065, er_core=4.6,            # "1.1 mm H/HOZ with copper"
    ),
}
MASK = dict(er=3.8, t_over_cu=0.6 * MIL, t_over_lam=1.2 * MIL)   # JLCPCB "Controlled Impedance PCB Parameters"

# JLCPCB 4-layer capability (https://jlcpcb.com/capabilities/pcb-capabilities): min trace/space 0.09 mm
# (3.5 mil) for 1 oz outer. We keep >= 0.10 mm for margin.
JLC_MIN_TRACE = 0.10
JLC_MIN_SPACE = 0.10

CHOSEN = "JLC04161H-3313"
USB_GAP = 0.15          # mm, chosen edge-to-edge gap for the USB pair (see ADR-009)


# --------------------------------------------------------------------------- closed form
def hj_z0(w: float, h: float, t: float, er: float) -> tuple[float, float]:
    """Hammerstad-Jensen microstrip Z0 and eeff, with thickness correction (no mask)."""
    if t > 0:
        dw1 = t / math.pi * math.log(1 + 4 * math.e / (t / h * (1 / math.tanh(math.sqrt(6.517 * w / h))) ** 2))
        dwr = 0.5 * (1 + 1 / math.cosh(math.sqrt(er - 1))) * dw1
    else:
        dw1 = dwr = 0.0

    def z_air(u):
        f = 6 + (2 * math.pi - 6) * math.exp(-((30.666 / u) ** 0.7528))
        return 60 * math.log(f / u + math.sqrt(1 + (2 / u) ** 2))

    def e_eff(u):
        a = 1 + math.log((u ** 4 + (u / 52) ** 2) / (u ** 4 + 0.432)) / 49 + math.log(1 + (u / 18.1) ** 3) / 18.7
        b = 0.564 * ((er - 0.9) / (er + 3)) ** 0.053
        return (er + 1) / 2 + (er - 1) / 2 * (1 + 10 / u) ** (-a * b)

    u1 = (w + dw1) / h
    ur = (w + dwr) / h
    ee = e_eff(ur) * (z_air(u1) / z_air(ur)) ** 2
    z0 = z_air(ur) / math.sqrt(e_eff(ur))
    return z0, ee


def ipc2141_z0(w, h, t, er):
    return 87 / math.sqrt(er + 1.41) * math.log(5.98 * h / (0.8 * w + t))


def closed_zdiff(w, s, h, t, er):
    z0, _ = hj_z0(w, h, t, er)
    return 2 * z0 * (1 - 0.48 * math.exp(-0.96 * s / h))


# --------------------------------------------------------------------------- field solver
def fd_solve(w: float, h: float, t: float, er: float, s: float | None, mask: bool, dielectric: bool,
             step: float | None = None) -> float:
    """Return capacitance per metre (odd-mode C of one line if s is given, else single line).

    Uniform grid, 5-point finite-volume Laplace with cell permittivity; ground = L2 plane (y=0)
    and a grounded box far away (>= 8 h above, >= 8 h + 3 w beside). Energy method:
    single line at 1 V:   C = 2 W.   Odd mode (+1 V / -1 V):  C_odd = W  (W = 1/2 sum eps |E|^2).
    """
    import scipy.sparse as sp
    import scipy.sparse.linalg as spla

    d = step or min(h / 20, t / 4, w / 20)
    span = (2 * w + (s or 0)) + 2 * (10 * h + 3 * w)
    top = h + t + 12 * h
    nx = int(round(span / d)) + 1
    ny = int(round(top / d)) + 1
    xs = np.arange(nx) * d - span / 2
    ys = np.arange(ny) * d

    # cell permittivity, cells are between nodes: shape (ny-1, nx-1); cell centres
    xc = (xs[:-1] + xs[1:]) / 2
    yc = (ys[:-1] + ys[1:]) / 2
    X, Y = np.meshgrid(xc, yc)
    eps = np.ones_like(X)
    if s is None:
        traces = [(-w / 2, w / 2)]
    else:
        traces = [(-s / 2 - w, -s / 2), (s / 2, s / 2 + w)]
    if dielectric:
        eps[Y < h] = er
        if mask:
            m = (Y >= h) & (Y < h + MASK["t_over_lam"])
            eps[m] = MASK["er"]
            for x0, x1 in traces:      # conformal coat over the trace and its side walls
                m2 = (X >= x0 - MASK["t_over_cu"]) & (X <= x1 + MASK["t_over_cu"]) & (Y >= h) & (Y < h + t + MASK["t_over_cu"])
                eps[m2] = MASK["er"]

    # fixed nodes
    XN, YN = np.meshgrid(xs, ys)
    fixed = np.zeros((ny, nx), bool)
    val = np.zeros((ny, nx))
    fixed[0, :] = fixed[-1, :] = True
    fixed[:, 0] = fixed[:, -1] = True
    for i, (x0, x1) in enumerate(traces):
        m = (XN >= x0 - 1e-9) & (XN <= x1 + 1e-9) & (YN >= h - 1e-9) & (YN <= h + t + 1e-9)
        fixed |= m
        val[m] = 1.0 if i == 0 else -1.0

    # coefficients between node (j,i) and neighbours: average of the two adjacent cells
    epad = np.pad(eps, 1, mode="edge")           # (ny+1, nx+1), cell (j,i) -> epad[j+1,i+1]
    # east link of node (j,i): cells (j-1,i) and (j,i)
    cE = 0.5 * (epad[0:ny, 1:nx + 1] + epad[1:ny + 1, 1:nx + 1])
    cW = 0.5 * (epad[0:ny, 0:nx] + epad[1:ny + 1, 0:nx])
    cN = 0.5 * (epad[1:ny + 1, 0:nx] + epad[1:ny + 1, 1:nx + 1])
    cS = 0.5 * (epad[0:ny, 0:nx] + epad[0:ny, 1:nx + 1])

    idx = -np.ones((ny, nx), int)
    free = ~fixed
    idx[free] = np.arange(free.sum())
    n = int(free.sum())
    rows, cols, data = [], [], []
    rhs = np.zeros(n)
    J, I = np.nonzero(free)
    k = idx[J, I]
    diag = cE[J, I] + cW[J, I] + cN[J, I] + cS[J, I]
    rows.append(k); cols.append(k); data.append(diag)
    for dj, di, c in ((0, 1, cE), (0, -1, cW), (1, 0, cN), (-1, 0, cS)):
        j2, i2 = J + dj, I + di
        cc = c[J, I]
        nb_free = free[j2, i2]
        rows.append(k[nb_free]); cols.append(idx[j2[nb_free], i2[nb_free]]); data.append(-cc[nb_free])
        nf = ~nb_free
        np.add.at(rhs, k[nf], cc[nf] * val[j2[nf], i2[nf]])
    A = sp.csr_matrix((np.concatenate(data), (np.concatenate(rows), np.concatenate(cols))), shape=(n, n))
    phi = val.copy()
    phi[free] = spla.spsolve(A.tocsc(), rhs)

    # energy per unit length: sum over cells of 1/2 eps |E|^2 * d^2 (field at cell centre)
    ex = ((phi[:-1, 1:] - phi[:-1, :-1]) + (phi[1:, 1:] - phi[1:, :-1])) / (2 * d)
    ey = ((phi[1:, :-1] - phi[:-1, :-1]) + (phi[1:, 1:] - phi[:-1, 1:])) / (2 * d)
    W = 0.5 * EPS0 * float(np.sum(eps * (ex ** 2 + ey ** 2))) * d * d   # mm^2 * (V/mm)^2 -> dimensionless; F/m
    return W if s is not None else 2 * W


def fd_z(w, h, t, er, s=None, mask=True, step=None):
    c = fd_solve(w, h, t, er, s, mask, True, step)
    ca = fd_solve(w, h, t, er, s, mask, False, step)
    z = 1 / (C0 * math.sqrt(c * ca))
    ee = c / ca
    return (2 * z if s is not None else z), ee


def solve_width(target, f, lo=0.05, hi=0.6, tol=1e-4):
    """Bisection on width: f(w) decreases with w."""
    for _ in range(40):
        mid = (lo + hi) / 2
        if f(mid) > target:
            lo = mid
        else:
            hi = mid
        if hi - lo < tol:
            break
    return (lo + hi) / 2


# --------------------------------------------------------------------------- IPC-2221 current
def ipc2221_width(i_a: float, dt_c: float, t_mm: float, internal: bool) -> float:
    """Minimum width (mm) for current i_a at temperature rise dt_c, IPC-2221 fig. 6-4 fit."""
    k = 0.024 if internal else 0.048
    area_mil2 = (i_a / (k * dt_c ** 0.44)) ** (1 / 0.725)
    t_mil = t_mm / MIL
    return area_mil2 / t_mil * MIL


NET_CLASSES = [
    # name, design current A, why, chosen width mm
    ("PWR_IN", 2.0, "VBUS_J2/VBUS_F2/V_SYS: TPS2121 ILM max 2.0 A (fault limit, DS 7.5); VBUS_J1..V_USB: TPS2553 trip <= 0.498 A", 1.0),
    ("PWR_RAIL", 0.30, "+4V2 / -3V9 / CP_OUT: 168 mA worst case (power_budget.py 32 ohm), LDO limit 300 mA; 3V3_A 44, 3V3_D 59 mA", 0.5),
    ("AUDIO_OUT", 0.10, "OPA1622 out -> jack: 1.41 Vpk / 32 ohm = 44 mA pk (16 ohm 88 mA); wide for low R and inductance", 0.5),
    ("AUDIO", 0.01, "line-level audio (DAC out, attenuator, buffers, pots, toggles): mA at most", 0.25),
    ("DEFAULT", 0.01, "logic, I2S, control", 0.20),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="closed form only (no field solver)")
    args = ap.parse_args()
    ok = True

    print("ML-HPA4 controlled impedance (ADR-009). Stackup data: https://jlcpcb.com/impedance (read 2026-12-14)\n")
    for name, su in STACKUPS.items():
        h, t, er = su["h_pp"], su["t_outer"], su["er_pp"]
        total = 2 * su["t_outer"] + 2 * su["h_pp"] + su["h_core"] + 0  # core value already includes inner Cu
        total_cu = total + 2 * su["t_inner"]
        print(f"{name}: L1-L2 prepreg h = {h} mm, er = {er}; core {su['h_core']} mm er {su['er_core']}; "
              f"board ~{total:.3f}-{total_cu:.3f} mm")
        w50c = solve_width(50, lambda w: hj_z0(w, h, t, er)[0])
        w90c = solve_width(90, lambda w: closed_zdiff(w, USB_GAP, h, t, er))
        print(f"  closed form (no mask): 50 ohm w = {w50c:.3f} mm (IPC-2141A at that w: {ipc2141_z0(w50c, h, t, er):.1f} ohm); "
              f"90 ohm diff w = {w90c:.3f} mm @ s = {USB_GAP} mm")
        if name == CHOSEN:
            chosen = (h, t, er, w50c, w90c)
    print()

    h, t, er, w50c, w90c = chosen
    print(f"Chosen stackup {CHOSEN}: microstrip L1 over solid GND L2.")
    if args.quick:
        print("  --quick: field solver skipped; closed-form numbers above are estimates without solder mask.")
        return 0

    # field solver, with solder mask
    w50 = solve_width(50, lambda w: fd_z(w, h, t, er)[0], lo=0.08, hi=0.40, tol=0.002)
    z50, ee50 = fd_z(round(w50, 2), h, t, er)
    w90 = solve_width(90, lambda w: fd_z(w, h, t, er, s=USB_GAP)[0], lo=0.06, hi=0.40, tol=0.002)
    w90r = round(w90 / 0.005) * 0.005
    z90, ee90 = fd_z(w90r, h, t, er, s=USB_GAP)
    print(f"  field solver (mask Dk {MASK['er']}, {MASK['t_over_cu']:.4f} mm over Cu):")
    print(f"    50 ohm single-ended : w = {w50:.3f} mm -> use {round(w50, 2):.2f} mm: Z0 = {z50:.1f} ohm, eeff {ee50:.2f}")
    print(f"    90 ohm differential : w = {w90:.3f} mm, s = {USB_GAP} mm -> use w = {w90r:.3f} mm: "
          f"Zdiff = {z90:.1f} ohm, eeff {ee90:.2f}")
    # sensitivity: +-10 % width (etch), +-10 % h
    for lab, kw in (("w -0.02 mm", dict(w=w90r - 0.02)), ("w +0.02 mm", dict(w=w90r + 0.02)),
                    ("s +0.02 mm", dict(s=USB_GAP + 0.02)), ("h -10 %", dict(h=h * 0.9)), ("h +10 %", dict(h=h * 1.1))):
        p = dict(w=w90r, h=h, s=USB_GAP)
        p.update(kw)
        zz, _ = fd_z(p["w"], p["h"], t, er, s=p["s"])
        print(f"      sensitivity {lab:11s}: Zdiff = {zz:.1f} ohm")
    # self-check of the solver against closed form with no mask (should agree within a few %)
    zc_fd, _ = fd_z(w50c, h, t, er, mask=False)
    print(f"  solver check: closed-form 50 ohm width {w50c:.3f} mm, no mask -> field solver {zc_fd:.1f} ohm")

    checks = [
        ("90 ohm width >= JLC min trace", w90r >= JLC_MIN_TRACE),
        ("90 ohm gap >= JLC min space", USB_GAP >= JLC_MIN_SPACE),
        ("Zdiff within +-5 % of 90 ohm", abs(z90 - 90) <= 4.5),
        ("Z0 within +-5 % of 50 ohm", abs(z50 - 50) <= 2.5),
        ("solver vs closed form within 5 %", abs(zc_fd - 50) <= 2.5),
    ]

    print("\nIPC-2221 minimum widths (outer 1 oz 0.035 mm / inner 0.5 oz 0.0152 mm, dT = 10 C) and chosen net classes:")
    print("| class | design I (A) | min outer (mm) | min inner (mm) | chosen (mm) | why |")
    print("|---|---|---|---|---|---|")
    for name, i_a, why, chosen_w in NET_CLASSES:
        wo = ipc2221_width(i_a, 10, 0.035, False)
        wi = ipc2221_width(i_a, 10, 0.0152, True)
        print(f"| {name} | {i_a} | {wo:.3f} | {wi:.3f} | {chosen_w} | {why} |")
        checks.append((f"{name} chosen >= outer minimum", chosen_w >= wo))

    print()
    for lab, good in checks:
        print(f"  [{'ok' if good else 'FAIL'}] {lab}")
        ok &= good
    print("\nRESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
