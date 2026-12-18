"""ML-HPA4 scripted routing plan (venv Python). Reads out/pcb/route/geom.json (scripts/pcb_geom.py), routes the
critical nets in stages and writes out/pcb/route/route.json, which scripts/route_pcb.py applies to the board.

Stages (each one's result is cached in out/pcb/route/stage_<name>.json, so a later stage can be re-planned alone):
  usb      upstream pair J1 -> U1 -> U16 (fixed geometry) and the 4 downstream 90 ohm pairs (A* centre line +
           offset), GND stitching vias along the pairs
  xtal     12 MHz crystals (hub + 4 bridges), short L1 traces
  i2s      per lane: bridge -> 74LVC125A -> 22R -> DAC (+ TP), L1 only
  fanout   GND vias at every SMD GND pad; power-pad vias into their own L3 band; EP thermal via arrays
  audio    DAC -> RC/attenuator -> OPA1612 -> SRC bus / toggles -> pots -> OPA1622 -> jacks, L1
  stitch   (run last, once) GND stitching vias: 5 mm grid where L3 is GND fill + a 3 mm fence along the edge
  leftover everything still open after the stages above, from KiCad's ratsnest (out/pcb/drc.json of the
           previous round): grid router on L1/L4 at net-class width, necked down only at fine-pitch pins
           (route_pcb.sh runs it in rounds; Freerouting 2.1.0 was tried first, see docs/reviews/routing_notes.md)

Usage: .venv/bin/python scripts/route_plan.py [first_stage]   (stages before first_stage are loaded from cache)
"""
import json
import functools
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import route_lib as RL  # noqa: E402
import route_zones as RZ  # noqa: E402

ROOT = RL.ROOT
OUT = RL.OUT
GEOM = os.path.join(OUT, "geom.json")
W_USB, S_USB = 0.145, 0.15
PITCH = W_USB + S_USB                  # centre-to-centre of the two traces
W_PAIR = 2 * W_USB + S_USB             # width of the pseudo centre-line track
LOG = []
FAILS = []


def log(*a):
    s = " ".join(str(x) for x in a)
    LOG.append(s)
    print(s, flush=True)


def stage_file(name):
    return os.path.join(OUT, f"stage_{name}.json")


# ===================================================================================================== USB
def usb_upstream(b):
    """J1 -> U1 (USBLC6, flow-through) -> U16 on L1, fixed geometry (Gate 4 G4-01/G4-02).
    U1's middle column (pin 5 VBUS on the J1 side, pin 2 GND on the hub side) sits between the D+ (pins 6/1) and
    D- (pins 4/3) runs, so both get their via in that column, outside the pads (no via in a pad, G4-01). That fixes
    the geometry:
      J1 -> U1 (1.7 mm, inside the J1/U1 pad escape): B6 (D+) and B7 (D-) drop straight onto U1 pins 6 / 4 (1.9 mm
        apart, they cannot couple); A6 (D+) joins B6 over the top of the pad row, A7 (D-) drops and joins the D-
        run below A6; the VBUS via sits in the box this closes, 0.95 mm from both runs.
      U1 -> U16 (2.5 mm): D+ / D- leave pins 1 / 3 straight down past the GND via under pin 2, then close to the
        coupled 0.145 / 0.15 pair centred between U16 pins 15 / 14 and run coupled into the hub pins."""
    w = W_USB
    t = "usb_up"
    DP, DN = "USB_DP_J", "USB_DN_J"
    b6, a7, a6, b7 = b.pxy("J1.B6"), b.pxy("J1.A7"), b.pxy("J1.A6"), b.pxy("J1.B7")
    u1_6, u1_1, u1_4, u1_3 = b.pxy("U1.6"), b.pxy("U1.1"), b.pxy("U1.4"), b.pxy("U1.3")
    u1_2, u1_5 = b.pxy("U1.2"), b.pxy("U1.5")
    h15, h14 = b.pxy("U16.15"), b.pxy("U16.14")
    hp = PITCH / 2
    R = lambda q: (round(q[0], 4), round(q[1], 4))
    # --- J1 -> U1
    yl = b6[1] - 1.055                       # A7 link row: 0.25 below the pad bottoms (0.725 below centre)
    dp1 = [b6, (b6[0], yl + 0.15), (u1_6[0], yl + 0.15 - (b6[0] - u1_6[0])), u1_6]
    dn1 = [b7, (b7[0], yl + 0.15), (u1_4[0], yl + 0.15 - (u1_4[0] - b7[0])), u1_4]
    # --- U1 -> U16: GND via 0.4 below pin 2's pad (web), runs straight down until the D+ bend clears it by 0.82
    yb1 = u1_1[1] - 0.6625                   # U1 bottom pad edge
    vg = (u1_2[0], round(yb1 - 0.45, 3))
    xdp2, xdn2 = (h15[0] + h14[0]) / 2 - hp, (h15[0] + h14[0]) / 2 + hp
    yh = h15[1] + 0.4125 + 0.2               # 0.2 above the U16 pad tops
    yc = min(vg[1] + (vg[0] - u1_1[0]) - 0.82 * math.sqrt(2), yh + (xdp2 - u1_1[0]) + 0.25)
    ye = yc - (xdp2 - u1_1[0])               # where the pair is formed
    dp2 = [u1_1, (u1_1[0], yc), (xdp2, ye), (xdp2, yh + (xdp2 - h15[0])), (h15[0], yh), h15]
    dn2 = [u1_3, (u1_3[0], ye + (u1_3[0] - xdn2)), (xdn2, ye), (xdn2, yh + (h14[0] - xdn2)), (h14[0], yh), h14]
    dp1, dn1, dp2, dn2 = ([R(q) for q in RL.simplify(x)] for x in (dp1, dn1, dp2, dn2))
    # D+ runs straight through U1 under the body (pins 6 -> 1), D- likewise (4 -> 3)
    b.add_path(DP, "F", dp1, w, t)
    b.add_path(DP, "F", [u1_6, u1_1], w, t)
    b.add_path(DP, "F", dp2, w, t)
    b.add_path(DN, "F", [u1_4, u1_3], w, t)
    LP = RL.plen(dp1) + RL.plen([u1_6, u1_1]) + RL.plen(dp2)
    LN0 = RL.plen(dn1) + RL.plen([u1_4, u1_3]) + RL.plen(dn2)
    # length match on the hub leg: D- (the shorter, inner run) gets bumps between U1 and U16 if needed
    if LP - LN0 > 0.1:
        dn2 = lengthen(b, DN, dn2, LP - LN0, 1, w, partner=DP)
    b.add_path(DN, "F", dn1, w, t)
    b.add_path(DN, "F", dn2, w, t)
    LN = RL.plen(dn1) + RL.plen([u1_4, u1_3]) + RL.plen(dn2)
    # duplicate pads: A6 (D+) over the top of the pad row into B6; A7 (D-) down, then right to the D- run
    yt = a6[1] + 1.1
    b.add_path(DP, "F", [a6, (a6[0], yt), (b6[0], yt), b6], w, t + "_stub")
    b.add_path(DN, "F", [a7, (a7[0], yl), (b7[0], yl)], w, t + "_stub")
    # VBUS (pin 5) and GND (pin 2) vias in U1's middle column
    vv = (u1_5[0], round(u1_5[1] + 0.6625 + 0.45, 3))
    b.add_track("VBUS_J1", "F", u1_5, vv, 0.4, "usb_up_u1")
    b.add_via("VBUS_J1", vv, "usb_up_u1")
    b.add_track("GND", "F", u1_2, vg, 0.3, "usb_up_u1")
    b.add_via("GND", vg, "usb_up_u1")
    # VBUS_J1 on L4 at its class width (1.0) from the middle-column via to a via at each VBUS pad pair of J1:
    # A9/B4 (west, with C20.1) and A4/B9 (east)
    a9, a4, c20 = b.pxy("J1.A9"), b.pxy("J1.A4"), b.pxy("C20.1")
    v2 = (c20[0], round(c20[1] + 0.475 + 0.45, 3))
    v3 = (a4[0], round(a4[1] - 0.725 - 0.85, 3))
    # 0.5 mm stubs, offset 0.05 off the GND pad next to each VBUS pad (PWR_IN clearance 0.25)
    a9s = (round(a9[0] + 0.05, 3), a9[1])
    a4s = (round(a4[0] - 0.05, 3), a4[1])
    v3 = (a4s[0], v3[1])
    b.add_track("VBUS_J1", "F", c20, v2, 0.5, "usb_up_vbus")
    b.add_track("VBUS_J1", "F", (a9s[0], a9[1] - 0.85), v2, 0.5, "usb_up_vbus")
    b.add_track("VBUS_J1", "F", a9s, (a9s[0], a9[1] - 0.85), 0.5, "usb_up_vbus")
    b.add_track("VBUS_J1", "F", a4s, v3, 0.5, "usb_up_vbus")
    for v in (v2, v3):
        b.add_via("VBUS_J1", v, "usb_up_vbus")
    b.add_track("VBUS_J1", "B", v2, vv, 1.0, "usb_up_vbus")
    b.add_track("VBUS_J1", "B", vv, v3, 1.0, "usb_up_vbus")
    coupled = ye - yh                         # straight coupled run (the 45 degree neck-outs not counted)
    log(f"usb upstream: D+ {LP:.3f} mm, D- {LN:.3f} mm, skew {abs(LP - LN):.3f} mm, coupled {coupled:.2f} mm; "
        f"VBUS via {vv}, GND via {vg}")
    L = {DP: LP, DN: LN}
    # CC1 (J1.A5) sits between the D- pad B7 and B8: no room below, so it leaves upwards to a via under the
    # receptacle and continues on L4 (leftover router); a GND via within 1 mm of it (ADR-009)
    a5 = b.pxy("J1.A5")
    pv = (a5[0] + 0.05, round(a5[1] + 1.7, 3))
    b.add_track("USB_CC1", "F", a5, (a5[0], pv[1]), 0.2, "usb_up_cc")
    b.add_track("USB_CC1", "F", (a5[0], pv[1]), pv, 0.2, "usb_up_cc")
    b.add_via("USB_CC1", pv, "usb_up_cc")
    if gnd_spot(b, pv) is not None:
        b.add_via("GND", gnd_spot(b, pv), "usb_up_cc")
    elif gnd_stub(b, pv, "usb_up_cc") is None:
        log("WARNING usb upstream: no GND via within 1 mm of the CC1 via")
    return {"up": {"dp": L[DP], "dn": L[DN], "coupled": coupled}}


def bump_pts(a, u, n, h, top, c=0.12):
    """One rectangular bump with 45-degree chamfered corners starting at a, along u, height h on side n."""
    P = lambda s, t: (round(a[0] + u[0] * s + n[0] * t, 4), round(a[1] + u[1] * s + n[1] * t, 4))
    return [P(0, 0), P(c, c), P(c, h - c), P(2 * c, h), P(top - 2 * c, h), P(top - c, h - c), P(top - c, c), P(top, 0)]


def lengthen(b, net, path, need, side, w, prefer=None, gap=0.5, top=0.5, hmax=1.0, hmin=0.26, partner=None):
    """Add `need` mm to a polyline by bumps on one side (side +1 = left of travel) of its straight segments,
    greedily: each segment takes as much as fits (clearance-checked against foreign copper), the last one is sized
    to the remainder. Returns the new path; logs a warning if the full amount did not fit."""
    if need <= 0.02:
        return path
    c = 0.12
    k2 = 2 * c * (2 - math.sqrt(2))
    per = lambda h: 2 * h - k2                      # length added by one bump of height h
    path = list(path)
    left = need
    order = sorted(range(len(path) - 1), key=lambda i: -math.hypot(path[i + 1][0] - path[i][0], path[i + 1][1] - path[i][1]))
    if prefer is not None:
        order.sort(key=lambda i: math.hypot((path[i][0] + path[i + 1][0]) / 2 - prefer[0], (path[i][1] + path[i + 1][1]) / 2 - prefer[1]))
    seg_list = [(path[i], path[i + 1]) for i in order]
    for a, e in seg_list:
        if left <= 0.01:
            break
        L = math.hypot(e[0] - a[0], e[1] - a[1])
        if L < top + 1.0:
            continue
        u = ((e[0] - a[0]) / L, (e[1] - a[1]) / L)
        n = (-u[1] * side, u[0] * side)
        mmax = int((L - 0.8 + gap) // (top + gap))
        best = None
        for m in range(mmax, 0, -1):
            for h in (hmax, 0.8, 0.6, 0.45, hmin):
                span = m * top + (m - 1) * gap
                s0 = (L - span) / 2

                def build(h):
                    pts = [a]
                    for j in range(m):
                        st = s0 + j * (top + gap)
                        q = (a[0] + u[0] * st, a[1] + u[1] * st)
                        pts += bump_pts(q, u, n, h, top, c)
                    pts.append(e)
                    return RL.simplify(pts)
                pts = build(h)
                add = RL.plen(pts) - L
                if add > left + 1e-4:
                    h = h - (add - left) / (2 * m)          # added length is linear in h (2 per bump)
                    if h < hmin:
                        continue
                    pts = build(h)
                    add = RL.plen(pts) - L
                if all(b.seg_ok(net, "F", p, q, w, also_own=(partner,) if partner else ()) for p, q in zip(pts, pts[1:])):
                    if best is None or add > best[0]:
                        best = (add, pts)
                    break
            if best and best[0] >= left - 1e-6:
                break
        if best:
            i = next(j for j in range(len(path) - 1) if path[j] == a and path[j + 1] == e)
            path = path[:i] + best[1] + path[i + 2:]
            left -= best[0]
    if left > 0.03:
        log(f"WARNING lengthen {net}: {left:.3f} of {need:.3f} mm not added")
    return path


def route_pair(b, k, dp, dn, start, sdir, end, edir, relax, tag, window_pts=None, extra=None, margin=10.0,
               block=()):
    """Route one 90 ohm pair: A* centre line of width W_PAIR from `start` (pair centre just outside the source
    pins, leaving in direction sdir) to `end` (pair centre where the pair splits to its pads, arriving in edir),
    then offset +-PITCH/2. D+ is on the left of the direction of travel at both ends (checked)."""
    b.alias["__PAIR__"] = {dp, dn}
    # lead-in/out straight pieces so the offsets are parallel to the pin rows
    s1 = (start[0] + sdir[0] * 0.4, start[1] + sdir[1] * 0.4)
    e1 = (end[0] - edir[0] * 1.2, end[1] - edir[1] * 1.2)
    # the pair must arrive along edir and leave along sdir: block the cells around the lead-in/out pieces
    def box(p, q, d, m=0.5):
        mx, my = (m, 0) if d[0] == 0 else (0, m)
        return (min(p[0], q[0]) - mx, min(p[1], q[1]) - my, max(p[0], q[0]) + mx, max(p[1], q[1]) + my)
    bl = list(block)
    for p, q, d in ((end, e1, edir), (start, s1, (-sdir[0], -sdir[1]))):
        # box from the far end up to 0.1 before the lead point
        q2 = (q[0] + d[0] * 0.1, q[1] + d[1] * 0.1)
        bl.append(box(p, q2, d))
    runs, _ = b.route("__PAIR__", [("pt", s1)], [("pt", e1)], w=W_PAIR, layers=("F",), relax=relax, tag=tag,
                      keep=False, block=bl, window_pts=window_pts, extra=extra, margin=margin, turn=3.0)
    c = [start] + RL.smooth45(runs[0][1]) + [end]
    c = RL.simplify(c)
    # make sure the first/last segments are not degenerate
    pdp = RL.offset_polyline(c, +PITCH / 2)
    pdn = RL.offset_polyline(c, -PITCH / 2)
    b.alias.pop("__PAIR__")
    return c, pdp, pdn


def usb_downstream(b):
    """Hub ports 4..1 -> sources 1..4 (K10). Each pair leaves the hub pins, runs as a coupled pair and arrives at
    the 22R pair (R k01 = D+, R k02 = D-, pad 1 toward the hub) from the rear (heading -Y), D+ on the +X side:
    D+ ends on R k01.1 from above, D- threads between the pads of R k01 to R k02.1 (placement_notes 9.3)."""
    res = {}
    hub = b.fps["U16"]["pos"]
    relax_hub = [(hub[0], hub[1], 3.2, 0.15)]
    order = [1, 2, 3, 4]
    # S1 passes the U17/U18 column north of U17 (below the TP row), S2 between U17 and U18: keep S1 out of the
    # lower slot so S2 still fits there
    pair_block = {1: [(58.5, 73.0, 61.5, 76.5), (65.0, 68.6, 68.2, 75.4)]}   # + S1 on the east side of the column at X 68
    port = {1: ("U16.5", "U16.6", (0, -1)), 2: ("U16.7", "U16.8", (1, 0)), 3: ("U16.9", "U16.10", (1, 0)),
            4: ("U16.11", "U16.12", (1, 0))}
    for k in order:
        dn_h, dp_h = f"S{k}_USB_DN_H", f"S{k}_USB_DP_H"
        pn, pp, sdir = port[k]
        PN, PP = b.pxy(pn), b.pxy(pp)
        # pair start: just outside the pin row, centre between the two pins
        cx, cy = (PN[0] + PP[0]) / 2, (PN[1] + PP[1]) / 2
        out = 0.9
        if k == 1:
            # front-face port: both traces drop out of the pin row, then the pair heads +X right away (crystal Y2
            # sits in front of the hub); D+ (pin 6, the right one) on top = left of travel
            start = (PP[0] + 0.25, PP[1] - 0.81)
            sdir = (1, 0)
        else:
            start = (cx + out, cy)
        r1, r2 = b.pxy(f"R{k}01.1"), b.pxy(f"R{k}02.1")
        # pair end: above R k01.1 (Gate 4: the 22R pair moved east of R k03 / C k06). The pair centre sits 0.45
        # west of "D+ on the pad centre line": midway between R k03 (west) and, in lane 2, C65 (east), 0.45 from
        # both; D+ steps onto the pad inside R k01's courtyard (pad escape)
        end = (round((r1[0] - PITCH / 2 - 0.45) / 0.05) * 0.05, r1[1] + 1.35)
        relax = relax_hub + [(r1[0], r1[1], 1.6, 0.2)]
        t = f"usb_s{k}"
        try:
            c, pdp, pdn = route_pair(b, k, dp_h, dn_h, start, sdir, end, (0, -1), relax, t, block=pair_block.get(k, ()))
        except RL.NoRoute as e:
            log(f"FAIL usb S{k}: {e}")
            FAILS.append(f"usb S{k}")
            continue
        # breakouts at the hub: pin -> straight out of the pad row -> offset trace start
        def hub_break(pin, q):
            if k == 1:
                return [pin, (pin[0], q[1]), q]
            return [pin, (q[0] - 0.25, pin[1]), q] if abs(pin[1] - q[1]) > 1e-6 else [pin, q]
        dp_path = hub_break(PP, pdp[0])[:-1] + pdp
        dn_path = hub_break(PN, pdn[0])[:-1] + pdn
        # bridge end: D+ straight down onto R k01.1; D- jogs into the gap between the R k01 pads, then onto R k02.1
        gap_x = (b.pxy(f"R{k}01.1")[0] + b.pxy(f"R{k}01.2")[0]) / 2
        dp_path += [(pdp[-1][0], r1[1] + 0.2), r1]      # straight down into R k01.1 (pad spans the offset)
        yj = r1[1] + 0.8
        dn_path += [(pdn[-1][0], yj), (gap_x, yj), (gap_x, r2[1] + 0.45), r2]
        dp_path = RL.simplify(dp_path)
        dn_path = RL.simplify(dn_path)
        b.add_path(dn_h, "F", dn_path, W_USB, t)
        # length match: D+ (left of travel) gets bumps on its outer side
        dp_path = lengthen(b, dp_h, dp_path, RL.plen(dn_path) - RL.plen(dp_path), +1, W_USB, partner=dn_h)
        b.add_path(dp_h, "F", dp_path, W_USB, t)
        Lp, Ln = RL.plen(dp_path), RL.plen(dn_path)
        res[k] = {"dp": Lp, "dn": Ln, "centre": c}
        log(f"usb S{k}: D+ {Lp:.2f} mm, D- {Ln:.2f} mm, skew {Lp - Ln:+.3f} mm, {len(c)} centre points")
    return res


def usb_bridge_side(b):
    """22R pad 2 -> bridge pins 23 (D+) / 22 (D-), L1, fixed geometry (Gate 4: coupled 0.145 / 0.15 like the rest
    of the pair, DRC diff-pair gap): from the 22R pads (1.6 mm apart) both close at 45 degrees onto the pair
    centred between pins 22 / 23, run coupled west and open to the pins (0.8 mm pitch) just outside the pad tips.
    Then the 1.5k D+ pull-up R k03 (straight above R k01.2) on L1 (Gate 4 G4-03: no L4)."""
    rep = {}
    w = W_USB
    hp = PITCH / 2
    for k in range(1, 5):
        t = f"usb_br{k}"
        p22, p23 = b.pxy(f"U{k}01.22"), b.pxy(f"U{k}01.23")
        r2, r1 = b.pxy(f"R{k}02.2"), b.pxy(f"R{k}01.2")
        ym = (p22[1] + p23[1]) / 2
        ydn, ydp = ym - hp, ym + hp
        xs = p22[0] + 1.475 / 2 + 0.55       # 0.55 beyond the pin tips
        # the split ends 0.1 inside each pad tip, no parallel pad-entry stubs (KiCad's diff-pair gap check
        # treats two parallel 0.8 mm pitch stubs as a coupled section with a 0.655 mm gap)
        xe = p22[0] + 1.475 / 2 - 0.1
        dn = [r2, (r2[0] - abs(ydn - r2[1]), ydn), (xs, ydn), (xe, p22[1])]
        dp = [r1, (r1[0] - abs(r1[1] - ydp), ydp), (xs, ydp), (xe, p23[1])]
        dn = [(round(x, 4), round(y, 4)) for x, y in dn]
        dp = [(round(x, 4), round(y, 4)) for x, y in dp]
        b.add_path(f"S{k}_USB_DN", "F", dn, w, t)
        b.add_path(f"S{k}_USB_DP", "F", dp, w, t)
        net = f"S{k}_USB_DP"
        b.route(net, [f"R{k}01.2"], [f"R{k}03.1"], w=W_USB, layers=("F",), tag=t + "_pu", margin=3)
        rep[k] = {"dp": round(RL.plen(dp), 3), "dn": round(RL.plen(dn), 3), "coupled": round(r1[0] - abs(r1[1] - ydp) - xs, 3)}
    log(f"usb bridge side: {rep}")
    return rep


def stitch_pairs(b, nets, step=2.5, off=0.95, tag="stitch_usb"):
    """GND vias along the routed USB tracks, on both sides, every `step` mm where they fit."""
    n = 0
    inband = lookup(any_band(b, -0.6), b)     # a via antipad (0.3 + 0.3) would reach into the band
    for t in list(b.tracks):
        if t["net"] not in nets or t["layer"] != "F":
            continue
        a, c = t["a"], t["b"]
        L = math.hypot(c[0] - a[0], c[1] - a[1])
        if L < 0.8:
            continue
        ux, uy = (c[0] - a[0]) / L, (c[1] - a[1]) / L
        m = int(L // step) + 1
        for i in range(m):
            s = (i + 0.5) * L / m
            px, py = a[0] + ux * s, a[1] + uy * s
            for sgn in (1, -1):
                q = (round(px - uy * off * sgn, 2), round(py + ux * off * sgn, 2))
                # not inside an L3 power band (its antipads neck the band, G4-11: V_BR at X 80)
                if inband is not None and inband(np.array([q[0]]), np.array([q[1]]))[0]:
                    continue
                if b.via_at("GND", q, tag):
                    n += 1
    return n


def u18_vbr_via(b):
    """Placed in the usb stage before the downstream pairs, so the S2 hub pair routes round it."""
    # TPS2552 U18 pin 6 (V_BR out): the S2 hub pair passes 1 mm above it, so no via fits above the pin; fixed
    # via to the right of the pin (R51 moved down for it) inside the V_BR_T tab: 0.36 to the pin, 0.35 to R51.2,
    # 0.48 to the S2 pair
    if "U18.6" in b.pads:
        x, y = b.pxy("U18.6")
        q = (round(x + 1.31, 3), round(y + 0.2, 3))
        if b.via_at("V_BR", q, "fan_pwr", min_pitch=0.6):
            b.add_track("V_BR", "F", (x, y), (round(x + 1.11, 3), y), 0.5, "fan_pwr")
            b.add_track("V_BR", "F", (round(x + 1.11, 3), y), q, 0.5, "fan_pwr")
        else:
            log(f"WARNING usb: fixed via for U18.6 at {q} does not fit")


def stage_usb(b):
    u18_vbr_via(b)
    r = usb_upstream(b)
    r["down"] = usb_downstream(b)
    usb_bridge_side(b)
    usbnets = {n for n in b.nets if b.cls(n) == "USB_90"}
    n = stitch_pairs(b, usbnets)
    log(f"usb: {n} GND stitching vias")
    return r


# ===================================================================================================== helpers
def chain(b, net, pads, w=None, layers=("F",), tag="", margin=3.0, relax=None, hop=False, **kw):
    """Connect the pads of a net in the given order: first pad -> second pad, every further pad -> the net's
    existing copper. Logs and records failures instead of raising."""
    ok = True
    for i, p in enumerate(pads[1:]):
        # later pads join the copper already laid plus the pads chained so far (not the net's other, still
        # unconnected pads)
        src = [pads[0]] if i == 0 else ["copper"] + [q for q in pads[:i + 1] if not isinstance(q, tuple)]
        try:
            if hop and len(layers) > 1:
                route_hop(b, net, src, [p], tag, w=w, layers=layers, margin=margin, relax=relax, **kw)
            else:
                b.route(net, src, [p], w=w, layers=layers, tag=tag, margin=margin, relax=relax, **kw)
        except RL.NoRoute as e:
            log(f"FAIL {tag} {net} -> {p}: {e}")
            FAILS.append(f"{tag}:{net}:{p}")
            ok = False
    return ok


def net_len(b, net, layer=None):
    return sum(math.hypot(t["b"][0] - t["a"][0], t["b"][1] - t["a"][1]) for t in b.tracks
               if t["net"] == net and (layer is None or t["layer"] == layer))


# ===================================================================================================== crystals
def stage_xtal(b):
    """12 MHz crystals: short L1 traces, the crystal's own GND pads get vias straight to L2 (guard), no vias on
    XI/XO. Hub: U16.4/3 -> Y2.1/3. Bridges: U k01.12/13 -> Y k01.1/3 -> C k07/C k08, R k05 (1M) across."""
    rep = {}
    hub = b.fps["U16"]["pos"]
    rel = [(hub[0], hub[1], 2.8, 0.2)]
    chain(b, "HUB_XI", ["U16.4", "Y2.1"], w=0.2, tag="xtal_hub", relax=rel)
    chain(b, "HUB_XO", ["U16.3", "Y2.3"], w=0.2, tag="xtal_hub", relax=rel)
    for k in range(1, 5):
        t = f"xtal{k}"
        # XTI runs in the 0.8 mm channel between the bridge pin row and crystal pad 4 (true gaps >= 0.2; the
        # router's raster margin would close it, so 0.15 + margin there), XTO goes down between pad 4 and R k04
        x12, y12 = b.pxy(f"U{k}01.12")
        lead = (x12, round(y12 - 1.09, 3))       # mid-channel: 0.25 to the pin row and to crystal pad 4
        b.add_track(f"S{k}_XTI", "F", (x12, y12), lead, 0.2, t)
        rx = [(x12 - 1.2, y12 - 1.09, 1.2, 0.15)]
        # SSPND (pin 11, boxed in by XTI below): escape inwards under the bridge body to a via (L4 to D4/D5 later)
        x11, y11 = b.pxy(f"U{k}01.11")
        ps = (x11, round(y11 + 1.55, 3))
        b.add_track(f"S{k}_SSPND", "F", (x11, y11), ps, 0.2, t)
        b.add_via(f"S{k}_SSPND", ps, t)
        chain(b, f"S{k}_XTO", [f"U{k}01.13", f"Y{k}01.3"], w=0.2, tag=t)
        chain(b, f"S{k}_XTI", [("pt", lead, ("F",)), f"Y{k}01.1"], w=0.2, tag=t, relax=rx)
        chain(b, f"S{k}_XTI", [f"Y{k}01.1", f"C{k}07.1", f"R{k}05.1"], w=0.2, tag=t)
        chain(b, f"S{k}_XTO", [f"Y{k}01.3", f"C{k}08.1", f"R{k}05.2"], w=0.2, tag=t)
    for y in ["Y2"] + [f"Y{k}01" for k in range(1, 5)]:
        for num in ("2", "4"):
            key = f"{y}.{num}"
            if key in b.pads and b.pads[key]["net"] == "GND":
                if b.fanout(key, w=0.3, rmax=1.6, tag="xtal_gnd") is None:
                    # pad 4 of the bridge crystals is boxed in by XTI/XTO and the bridge pins; no via in the pad
                    # (Gate 4 G4-01): a longer stub, else the L1 GND pour / leftover router ties it
                    if b.fanout(key, w=0.3, rmax=2.6, tag="xtal_gnd") is None:
                        log(f"WARNING xtal: no GND via for {key}")
    for n in ["HUB_XI", "HUB_XO"] + [f"S{k}_XT{c}" for k in range(1, 5) for c in "IO"]:
        rep[n] = round(net_len(b, n), 2)
    log("xtal lengths:", rep)
    return rep


# ===================================================================================================== I2S
def stage_i2s(b):
    """Per lane: bridge -> 74LVC125A (SRC), buffer -> 22R (BUF), 22R -> DAC + TP. L1 only, 0.2 mm.
    Order follows the placement_notes 9.2 topology; SCK_BUF goes under the buffer body and between the pads of the
    BCK 22R (the one crossing per lane)."""
    rep = {}
    for k in range(1, 5):
        U, B, D = f"U{k}01", f"U{k}04", f"U{k}02"
        # GND pins that end up enclosed by I2S traces get their via first, inside the part outline:
        # DAC pins 16/19 (top row) and 3 (bottom row) between the pin rows, buffer pins 4/10 under the body
        for key, d in ((f"{D}.16", (0, -1.7)), (f"{D}.19", (0, -1.7)), (f"{D}.3", (0, 1.15)),
                       (f"{B}.4", (1.35, 0)), (f"{B}.10", (-1.35, 0)), (f"{B}.13", (-1.35, 0))):
            pp = b.pxy(key)
            q = (round(pp[0] + d[0], 3), round(pp[1] + d[1], 3))
            if b.via_at("GND", q, "i2s_gnd"):
                b.add_track("GND", "F", pp, q, 0.25, "i2s_gnd")
            else:
                log(f"WARNING i2s lane {k}: GND via for {key} at {q} does not fit")
        # buffer VCC (pin 14) straight up to its 100 nF C k09.1 (which has the via into the 3V3_D band)
        p14, c9 = b.pxy(f"{B}.14"), b.pxy(f"C{k}09.1")
        mid = (round(c9[0] - 0.1, 3), round(p14[1] + 0.6, 3))
        b.add_track("3V3_D", "F", p14, mid, 0.3, "i2s_gnd")
        b.add_track("3V3_D", "F", mid, c9, 0.3, "i2s_gnd")
        t = f"i2s{k}"
        R = {"BCK": f"R{k}06", "LRCK": f"R{k}07", "DATA": f"R{k}08", "SCK": f"R{k}09"}
        TP = {"BCK": f"TP{24 + 4 * (k - 1)}", "LRCK": f"TP{25 + 4 * (k - 1)}", "DATA": f"TP{26 + 4 * (k - 1)}",
              "SCK": f"TP{27 + 4 * (k - 1)}"}
        n = lambda s: f"S{k}_I2S_{s}"
        # buffer outputs first (short, fixed topology), SCK_BUF before BCK_BUF so it can take the gap of R k06
        chain(b, n("LRCK_BUF"), [f"{B}.3", f"{R['LRCK']}.1"], w=0.2, tag=t)
        chain(b, n("DATA_BUF"), [f"{B}.6", f"{R['DATA']}.1"], w=0.2, tag=t)
        chain(b, n("SCK_BUF"), [f"{B}.11", f"{R['SCK']}.1"], w=0.2, tag=t)
        chain(b, n("BCK_BUF"), [f"{B}.8", f"{R['BCK']}.1"], w=0.2, tag=t)
        # 22R -> DAC
        for s in ("LRCK", "DATA", "BCK", "SCK"):
            chain(b, n(s), [f"{R[s]}.2", f"{D}.{ {'LRCK': 15, 'DATA': 14, 'BCK': 13, 'SCK': 12}[s] }"], w=0.2, tag=t)
        # bridge -> buffer inputs
        chain(b, n("DATA_SRC"), [f"{U}.17", f"{B}.5"], w=0.2, tag=t, margin=4)
        chain(b, n("SCK_SRC"), [f"{U}.18", f"{B}.12"], w=0.2, tag=t, margin=4)
        chain(b, n("BCK_SRC"), [f"{U}.19", f"{B}.9"], w=0.2, tag=t, margin=4)
        # LRCK_SRC: bridge pin 5 is on the bridge's west side, enclosed on L1 by the crystal cluster (south) and the
        # USB pair + 22R (east): one L4 hop (deviation from ADR-009, routing_notes 4), never under the crystal,
        # L3 under it is GND fill; GND stitching via next to each signal via
        yc = b.fps[f"Y{k}01"]["pos"]
        xb = (yc[0] - 5.5, yc[1] - 4.2, yc[0] + 1.7, yc[1] + 2.2, ("B",))          # crystal cluster, L4 keep-out
        # Gate 4 (G4-03): L1 is not possible (with the LRCK hop on L1 the 74LVC125A DATA pins 5/6 on the same
        # west column cannot be reached - tried, routing_notes); the hop runs only where L3 is GND fill (notch in
        # the 3V3_D band, route_zones) and each of its vias gets a GND via within 1 mm
        # DT pull-up R k04 -> bridge pin 15 first: it shares the strip under the bridge's south pin row with the
        # LRCK hop's lower via and its GND via
        chain(b, f"S{k}_BR_DT", [f"R{k}04.1", f"{U}.15"], w=0.2, tag=t + "_dt", margin=3)
        route_hop(b, n("LRCK_SRC"), [f"{U}.5"], [f"{B}.2"], t + "_l4", w=0.2, layers=("F", "B"), margin=5,
                  via_cost=30.0, layer_mult=[1.0, 2.0], block=[xb], layer_allow={"B": lookup(gnd_l3(b), b)})
        for s in ("DATA", "BCK", "SCK", "LRCK"):
            pin = f"{D}.{ {'LRCK': 15, 'DATA': 14, 'BCK': 13, 'SCK': 12}[s] }"
            xj = b.fps[D]["pos"][0]
            # SCK/BCK/DATA stubs run under the DAC body (keep them off the 22R row); LRCK, the top TP, from R k07.2
            blk = [] if s == "LRCK" else [(xj - 8.6, 49.55, xj + 7.0, 54.0)]
            try:
                b.route(n(s), "net" if s == "LRCK" else [pin], [f"{TP[s]}.1"], w=0.2, tag=t + "_tp", margin=4,
                        block=blk)
            except RL.NoRoute as e:
                log(f"FAIL {t} TP {n(s)}: {e}")
                FAILS.append(f"{t}:tp:{n(s)}")
        for s in ("LRCK", "DATA", "BCK", "SCK"):
            Lsrc = net_len(b, n(s + "_SRC"))
            Lbuf = net_len(b, n(s + "_BUF"))
            # DAC-side length without the TP stub: R.2 -> DAC pin (tag t only)
            Ldac = sum(math.hypot(q["b"][0] - q["a"][0], q["b"][1] - q["a"][1]) for q in b.tracks
                       if q["net"] == n(s) and q["tag"] == t)
            rep[n(s)] = {"src": round(Lsrc, 2), "buf": round(Lbuf, 2), "dac": round(Ldac, 2),
                         "total": round(Lsrc + Lbuf + Ldac, 2), "tp_stub": round(net_len(b, n(s)) - Ldac, 2)}
        log(f"i2s lane {k}: " + ", ".join(f"{s} {rep[n(s)]['total']}" for s in ("LRCK", "DATA", "BCK", "SCK")))
    return rep


# ===================================================================================================== fan-out
BAND_CACHE = {}


def band_mask(b, net, shrink):
    """Raster mask (whole board) of the L3 power band(s) of `net`, eroded by `shrink` mm."""
    key = (net, shrink)
    if key in BAND_CACHE:
        return BAND_CACHE[key]
    from scipy import ndimage
    r = b.res
    X = np.arange(b.nx) * r
    Y = np.arange(b.ny) * r
    PX, PY = np.meshgrid(X, Y)
    m = np.zeros((b.ny, b.nx), bool)
    for name, (n, polys) in RZ.L3_POWER.items():
        if n == net:
            for poly in polys:
                m |= RL.pip(PX, PY, poly)
    if shrink > 0:
        d = ndimage.distance_transform_edt(m) * r
        m = d >= shrink
    elif shrink < 0:                      # grown by -shrink (cells within that distance of the band)
        d = ndimage.distance_transform_edt(~m) * r
        m = d <= -shrink
    BAND_CACHE[key] = m
    return m


def any_band(b, shrink=0.0):
    m = np.zeros((b.ny, b.nx), bool)
    for n in {v[0] for v in RZ.L3_POWER.values()}:
        m |= band_mask(b, n, shrink)
    return m


def gnd_l3(b, gap=0.6):
    """Raster mask: L3 is GND fill here (>= gap from every power band; the zone clearance is 0.3)."""
    key = ("__gnd__", gap)
    if key not in BAND_CACHE:
        from scipy import ndimage
        d = ndimage.distance_transform_edt(~any_band(b, 0.0)) * b.res
        BAND_CACHE[key] = d >= gap
    return BAND_CACHE[key]


def quiet_l3(b, shrink=0.6):
    """Raster mask: L3 under this cell is GND fill or the inside of a quiet analog rail band (V_POS, V_NEG)."""
    return gnd_l3(b) | band_mask(b, "V_POS", shrink) | band_mask(b, "V_NEG", shrink)


def gnd_spot(b, pos, rmax=1.0):
    """A GND via position <= rmax from pos that clears everything (no via placed), or None."""
    r = b.res
    # (radii <= 0.95: the 1 mm rule must still hold after KiCad's nm rounding of both via positions)
    for rad in [x for x in (0.95, 0.9, 0.85, 0.8, 0.75, 0.7, 0.65) if x <= rmax]:
        for ang in range(0, 360, 10):
            q = (round(pos[0] + rad * math.cos(math.radians(ang)), 3), round(pos[1] + rad * math.sin(math.radians(ang)), 3))
            if any(math.hypot(v["pos"][0] - q[0], v["pos"][1] - q[1]) < 0.6 for v in b.vias):
                continue
            iy, ix = int(round(q[1] / r)), int(round(q[0] / r))
            if b.via_block[iy, ix]:
                continue
            vf = b.via_forbid[iy, ix]
            if vf >= 0 and vf != b.nid["GND"]:
                continue
            sl, i0, j0 = b.window([q], 1.5)
            if all(b.ok_mask(L, "GND", sl, RL.VIA_D / 2, kind="via")[iy - j0, ix - i0] for L in RL.LAYERS):
                return q
    return None


def gnd_stub(b, pos, tag, rmax=1.0):
    """No free spot for a lone GND via next to pos: fan out a nearby GND pad (<= 2.5 mm) to a via that lands
    <= rmax from pos (short stub on the pad's layer). Returns the via position or None."""
    near = sorted((math.hypot(p["pos"][0] - pos[0], p["pos"][1] - pos[1]), k) for k, p in b.pads.items()
                  if p["net"] == "GND" and p["smd"])
    for d, k in near:
        if d > 2.5:
            break
        q = b.fanout(k, w=0.25, rmax=2.5, tag=tag,
                     allow=lambda PX, PY: np.hypot(PX - pos[0], PY - pos[1]) <= rmax)
        if q is not None:
            return q
    return None


def route_hop(b, net, src, dst, tag, tries=8, **kw):
    """Route a connection that may change layers (ADR-009: a GND via within 1 mm of every signal via). Each try
    routes, then looks for a GND via spot next to every new signal via; a via position without one is barred for
    vias (via_block square) and the connection is routed again. If no try works out, the first route is kept and
    its vias get the nearest GND via that fits (reported). Raises RL.NoRoute if it cannot be routed at all."""
    barred = []
    tt = f"{tag}_try"
    for i in range(tries):
        for (x, y) in barred:
            b.via_block[int((y - 0.35) / b.res):int((y + 0.35) / b.res) + 1,
                        int((x - 0.35) / b.res):int((x + 0.35) / b.res) + 1] = True
        try:
            runs, vias = b.route(net, src, dst, tag=tt, **kw)
        except RL.NoRoute:
            if i == 0:
                raise
            break
        miss = []
        for v in vias:
            if any(o["net"] == "GND" and math.hypot(o["pos"][0] - v[0], o["pos"][1] - v[1]) <= 0.98 for o in b.vias):
                continue
            q = gnd_spot(b, v)
            if q is not None:
                b.add_via("GND", q, tt)      # placed now so the next via's search sees it
            elif gnd_stub(b, v, tt) is None:
                miss.append(v)
        if not miss:
            for x in b.tracks + b.vias:
                if x["tag"] == tt:
                    x["tag"] = tag
            if vias:
                log(f"{tag}: {net} vias {[tuple(map(float, v)) for v in vias]} with GND vias <= 1 mm (try {i + 1})")
            if barred:
                b.rerender()                 # drop the bars
            return runs, vias
        b.remove_tag(tt)                     # (rerender: bars cleared, set again above)
        barred.extend(miss)
    b.remove_tag(tt)
    runs, vias = b.route(net, src, dst, tag=tag, **kw)
    left = gnd_next_to(b, net, tag + "_gnd")
    log(f"WARNING {tag}: {net} no via placement with a GND via <= 1 mm in {tries} tries; kept the first route, "
        f"{len(left)} via(s) without one")
    return runs, vias


def gnd_next_to(b, net, tag, rmax=1.0):
    """A GND via within rmax (centre to centre) of every via of `net` where one fits (ADR-009 return path next
    to a layer change); returns the vias left without one."""
    miss = []
    for v in [v for v in b.vias if v["net"] == net]:
        if any(o["net"] == "GND" and math.hypot(o["pos"][0] - v["pos"][0], o["pos"][1] - v["pos"][1]) <= min(rmax, 0.98)
               for o in b.vias):
            continue
        q = gnd_spot(b, v["pos"], rmax)
        if q is None:
            miss.append(tuple(v["pos"]))
        else:
            b.add_via("GND", q, tag)
    return miss


def lookup(mask, b):
    def f(PX, PY):
        ix = np.clip(np.round(PX / b.res).astype(int), 0, b.nx - 1)
        iy = np.clip(np.round(PY / b.res).astype(int), 0, b.ny - 1)
        return mask[iy, ix]
    return f


# band power pads whose via must stay on one side (dx, dy from the pad centre -> allowed)
FAN_SIDE = {
    "C64.1": lambda dx, dy: dx <= 0.2,     # 3V3_HUB cap next to U16 pin 24: HUB_PWREN_N enters the pin from the west
    "C64.2": lambda dx, dy: dx <= 0.2,     # its GND pad: R52.1's 3V3_HUB feed passes between the two pads
    "U3.12": lambda dx, dy: dy <= 0.3,     # TPS2121 GND pin 12: not above it, MUX_SS leaves pin 11 upwards
    "U3.9": lambda dx, dy: dy >= 0.6,      # GND pin 9: straight up (MUX_ILM passes round it; the space right of
                                           # it takes the V_AUX band vias of the C3 end, G4-13)
}

# exposed pads: thermal via arrays (offsets from the pad centre, in mm)
EP_VIAS = {
    "U16.25": [(-0.65, -0.65), (0.65, -0.65), (-0.65, 0.65), (0.65, 0.65), (0, 0)],      # CH334F EP 2.6 x 2.6, GND
    # LM27761 EP 0.9 x 1.6, GND: vias toward the EP ends (Gate 4 G4-01) so one paste window fits between them
    "U5.9": [(0, -0.55), (0, 0.55)],
    "U15.7": [(0, -0.4), (0, 0.4)],                                                      # TPS3808 EP, GND
    "U20.7": [(0, -0.4), (0, 0.4)],
}
for _k in range(5, 9):                                                                    # OPA1622 EP = V- (ADR-003)
    EP_VIAS[f"U{_k}01.11"] = [(-0.4, -0.4), (0.4, -0.4), (-0.4, 0.4), (0.4, 0.4)]


def volr_via(b, m):
    x5, y5 = b.pxy(f"U{m}01.5")
    return (round(x5 + 0.5, 3), round(y5 + 0.85, 3))


def ampen_via(b, m):
    x8, y8 = b.pxy(f"U{m}01.8")
    return (round(x8 - 1.7, 3), y8)


def stage_fanout(b):
    """Vias from pads to the planes: EP thermal arrays; every SMD GND pad -> via to L2 (as close as possible,
    preferring places outside the L3 power bands); every power pad that lies over its own L3 band -> via inside
    that band. Pads of the power nets outside their band are connected in the power stage."""
    rep = {"ep": 0, "gnd": 0, "gnd_missing": [], "pwr": 0, "pwr_missing": []}
    # OPA1622 supply pins (0.5 pitch, +X face: 1 VOL_L, 2 V_POS, 3 GND, 4 V_NEG, 5 VOL_R): fixed escapes straight
    # to the decoupling caps (C b01 V+ / C b03 V-), GND pin 3 between them to C b01.2 (which has its via); this
    # leaves pins 1/5 free for the wiper inputs (VOL_R drops to L4 at a via above pin 5, audio stage)
    for m in range(5, 9):
        U = f"U{m}01"
        x, y = b.pxy(f"{U}.3")
        cp, cn, cg = b.pxy(f"C{m}01.1"), b.pxy(f"C{m}03.1"), b.pxy(f"C{m}01.2")
        for net, pts, w in (("V_POS", [(x, y - 0.5), (x + 0.9, y - 0.5), (x + 1.1, y - 0.7), (cp[0], y - 0.7)], 0.3),
                            ("V_NEG", [(x, y + 0.5), (x + 0.9, y + 0.5), (x + 1.1, y + 0.7), (cn[0], y + 0.7)], 0.3),
                            ("GND", [(x, y), (cg[0] - 0.45, y), (cg[0] - 0.1, y - 0.35), (cg[0] - 0.1, cg[1] + 0.3)],
                             0.2)):
            pts = [(round(a, 3), round(c, 3)) for a, c in pts]
            for a, c in zip(pts, pts[1:]):
                b.add_track(net, "F", a, c, w, "opa_sup")
        # VOL_R: pin 5 -> short escape up between the IC and C b03/C b04; the audio stage continues it on L1 round
        # the cap column to the wiper (Gate 4 G4-03: no L4)
        x5, y5 = b.pxy(f"{U}.5")
        pv = volr_via(b, m)
        for a, c in (((x5, y5), (x5 + 0.35, y5)), ((x5 + 0.35, y5), (x5 + 0.5, y5 + 0.15)), ((x5 + 0.5, y5 + 0.15), pv)):
            b.add_track(f"VOL{m - 4}_R", "F", a, c, 0.25, "opa_sup")
    # TPS3808 U20 pin 1 (3V3_D) is boxed in by its SENSE/CT and AMP_EN neighbours: fixed via up-left into the
    # 3V3_D band (0.2+ to R55.2, R54.1 and the pin row)
    p1 = b.pxy("U20.1")
    q = (round(p1[0] - 0.31, 3), round(p1[1] + 0.7, 3))
    if b.via_at("3V3_D", q, "u20_pwr", min_pitch=0.9):
        b.add_track("3V3_D", "F", p1, q, 0.25, "u20_pwr")
    else:
        log("WARNING fanout: U20.1 via does not fit")
    # TPS2121 U3 OUT pins 1 and 8 (V_SYS, same row, both must be tied): straight 0.4 mm link under the body,
    # 0.3 to the pin rows above and below (Gate 4 G4-03: the leftover router had put it on L4 at 0.5 mm)
    if "U3.1" in b.pads and "U3.8" in b.pads:
        b.add_track("V_SYS", "F", b.pxy("U3.1"), b.pxy("U3.8"), 0.4, "u3_out")
    # LM27761 pin 6 (RAIL_EN) is enclosed by FB (pin 5) and the flying-cap trace (pin 7): out to the right, down
    # between the pin row and C24, via above R26 -> L4 to U4/U7 (leftover router)
    p6 = b.pxy("U5.6")
    pts = [p6, (round(p6[0] + 0.6, 3), p6[1]), (round(p6[0] + 0.95, 3), round(p6[1] - 0.35, 3)),
           (round(p6[0] + 0.95, 3), round(p6[1] - 1.2, 3))]
    for a, c in zip(pts, pts[1:]):
        b.add_track("RAIL_EN", "F", a, c, 0.2, "u5_ctl")
    b.add_via("RAIL_EN", pts[-1], "u5_ctl")
    # LM27761 GND pin 2 sits between V_SYS and CP_OUT: tie it straight into the GND exposed pad (which has vias)
    p2, ep = b.pxy("U5.2"), b.pxy("U5.9")
    b.add_track("GND", "F", p2, (round(ep[0] - 0.2, 3), p2[1]), 0.2, "u5_gnd")
    SKIP_GND = {f"U{m}01.3" for m in range(5, 9)} | {"U5.2"}
    for key, offs in EP_VIAS.items():
        p = b.pads[key]
        for dx, dy in offs:
            q = (round(p["pos"][0] + dx, 3), round(p["pos"][1] + dy, 3))
            b.add_via(p["net"], q, "ep")
            rep["ep"] += 1
    bands = any_band(b, 0.0)
    pen_band = lookup(bands, b)
    have = {}
    for v in b.vias:
        have.setdefault(v["net"], []).append(v["pos"])

    def near_via(p, net, r=1.0):
        return any(math.hypot(q[0] - p[0], q[1] - p[1]) < r for q in have.get(net, []))
    # GND pads, small first (they have the fewest options)
    gnd = [k for k, p in b.pads.items() if p["net"] == "GND" and p["smd"] and "F" in p["poly"] and k not in EP_VIAS
           and k not in SKIP_GND]
    gnd.sort(key=lambda k: b.pads[k]["size"][0] * b.pads[k]["size"][1])
    for k in gnd:
        p = b.pads[k]
        if near_via(p["pos"], "GND", 0.9):
            continue
        if k in FAN_SIDE:
            v = b.fanout(k, w=0.3, rmax=1.6, tag="fan_gnd",
                         allow=lambda PX, PY, f=FAN_SIDE[k], p=p: f(PX - p["pos"][0], PY - p["pos"][1]))
            if v is not None:
                rep["gnd"] += 1
                have.setdefault("GND", []).append(v)
                continue
        v = b.fanout(k, w=0.3, rmax=1.6, tag="fan_gnd", penalty=lambda PX, PY: 0.8 * pen_band(PX, PY))
        if v is None:
            v = b.fanout(k, w=0.25, rmax=2.4, tag="fan_gnd", relax=[(p["pos"][0], p["pos"][1], 0.6, 0.15)])
        if v is None and k.startswith("C"):
            # decoupling cap GND pad (G4-09: C122 next to the H1 keep-out): a longer 0.3 mm stub is still
            # better than the pour-only return 4.7 mm away
            v = b.fanout(k, w=0.3, rmax=3.2, tag="fan_gnd")
        if v is None:
            rep["gnd_missing"].append(k)
        else:
            rep["gnd"] += 1
            have.setdefault("GND", []).append(v)
    # DAC 3V3_A cap C k11 (right of DAC pin 7): its via goes straight below pad 1, so the DAC_OUTR lead-out keeps
    # its channel down the left side (Gate 4: the via-in-pad keep-out pushed the free-placed via into it)
    fixed = set()
    for k in range(1, 5):
        key = f"C{k}11.1"
        if key in b.pads and b.pads[key]["net"] == "3V3_A":
            x, y = b.pxy(key)
            q = (round(x, 3), round(y - b.pads[key]["size"][1] / 2 - RL.VIA_D / 2 - 0.125, 3))
            if b.via_at("3V3_A", q, "fan_pwr", min_pitch=0.6):
                b.add_track("3V3_A", "F", (x, y), q, 0.4, "fan_pwr")
                have.setdefault("3V3_A", []).append(q)
                fixed.add(key)
                rep["pwr"] += 1
            else:
                log(f"WARNING fanout: fixed via for {key} at {q} does not fit")
    # power pads over their own band
    for net in sorted({v[0] for v in RZ.L3_POWER.values()}):
        allow = lookup(band_mask(b, net, 0.45), b)
        inside = lookup(band_mask(b, net, 0.0), b)
        pads = [k for k, p in b.pads.items() if p["net"] == net and p["smd"] and "F" in p["poly"]]
        for k in pads:
            p = b.pads[k]
            if not inside(np.array([p["pos"][0]]), np.array([p["pos"][1]]))[0]:
                continue
            if k in fixed or k == "U18.6" or near_via(p["pos"], net, 0.9):
                continue
            w = 0.4 if b.cls(net) in ("PWR_RAIL", "PWR_IN") else 0.3
            if k in FAN_SIDE:
                # keep the via off the side where a signal has to pass (Gate 4 routing)
                v = b.fanout(k, w=w, rmax=1.8, tag="fan_pwr",
                             allow=lambda PX, PY, f=FAN_SIDE[k], p=p: allow(PX, PY) & f(PX - p["pos"][0], PY - p["pos"][1]))
                if v is not None:
                    rep["pwr"] += 1
                    have.setdefault(net, []).append(v)
                    continue
            v = b.fanout(k, w=w, rmax=1.8, tag="fan_pwr", allow=allow)
            if v is None:
                v = b.fanout(k, w=0.3, rmax=2.6, tag="fan_pwr", allow=allow)
            if v is None:
                rep["pwr_missing"].append(k)
            else:
                rep["pwr"] += 1
                have.setdefault(net, []).append(v)
    # V_AUX current path (aux input FB2 -> TPS2121 IN1, PWR_IN: 2 A in the current-limit case) runs through the
    # L3 V_AUX band: a second via on each end, so it does not hang on one 0.3 mm barrel (~0.5 mm of track)
    allow1 = lookup(band_mask(b, "V_AUX", 0.45), b) if "V_AUX" in BAND_NETS else None
    # (Gate 4 round 2, G4-13: 4 vias per end, ADR-009 2 per amp at the 2 A design current)
    for k in ("FB2.2", "C3.1"):
        if allow1 is None or k not in b.pads:
            continue
        pk = b.pxy(k)
        for _ in range(3):
            if sum(1 for v in b.vias if v["net"] == "V_AUX" and math.hypot(v["pos"][0] - pk[0], v["pos"][1] - pk[1]) <= 2.6) >= 4:
                break
            mine = [tuple(v["pos"]) for v in b.vias if v["net"] == "V_AUX"]
            far = (lambda PX, PY, mine=mine: allow1(PX, PY) & np.all(
                [np.hypot(PX - q[0], PY - q[1]) >= 0.9 for q in mine] or [np.ones_like(PX, bool)], axis=0))
            v = None
            # the C3.1 end may also take its vias from U3.7 (the IN1 pin itself, 1.7 mm away, joined to C3.1 on L1)
            for src in ((k,) if k != "C3.1" else ("C3.1", "U3.7")):
                v = b.fanout(src, w=0.5 if src != "U3.7" else 0.4, rmax=2.4, tag="fan_pwr",
                             allow=lambda PX, PY, far=far: far(PX, PY) & (np.hypot(PX - pk[0], PY - pk[1]) <= 2.5))
                if v is not None:
                    break
            if v is None:
                # no straight fan-out left: a via joined on L1 to the end's existing V_AUX copper (the pad or a
                # via of this end), anywhere in the band within 2.5 mm, holes >= 0.85 mm apart
                ends = [pk] + [tuple(x["pos"]) for x in b.vias if x["net"] == "V_AUX"
                               and math.hypot(x["pos"][0] - pk[0], x["pos"][1] - pk[1]) <= 2.6]
                cands = sorted(((math.hypot(gx - pk[0], gy - pk[1]), (round(gx, 2), round(gy, 2)))
                                for gx in np.arange(pk[0] - 2.5, pk[0] + 2.5, 0.05)
                                for gy in np.arange(pk[1] - 2.5, pk[1] + 2.5, 0.05)))
                for d, q in cands:
                    if d > 2.5 or not allow1(np.array([q[0]]), np.array([q[1]]))[0]:
                        continue
                    if any(math.hypot(x["pos"][0] - q[0], x["pos"][1] - q[1]) < 0.85 for x in b.vias):
                        continue
                    src = next((e for e in ends if b.seg_ok("V_AUX", "F", e, q, 0.4)), None)
                    if src is None:
                        continue
                    if b.via_at("V_AUX", q, "fan_pwr", min_pitch=0.85):
                        b.add_track("V_AUX", "F", src, q, 0.4, "fan_pwr")
                        v = q
                        break
            if v is None:
                rep["pwr_missing"].append(k + " (extra via)")
                break
            rep["pwr"] += 1
    log(f"fanout: EP vias {rep['ep']}, GND {rep['gnd']} (missing {rep['gnd_missing']}), power {rep['pwr']} "
        f"(missing {rep['pwr_missing']})")
    return rep


# ===================================================================================================== audio
AUD_KW = dict(layers=("F", "B"), via_cost=12.0, layer_mult=[1.0, 2.5], turn=2.0)
AUD_FINE = [f"U{k}0{i}" for k in range(1, 5) for i in (2, 3)] + [f"U{m}01" for m in range(5, 9)]


def aud_relax(b):
    """0.2 mm clearance discs on the pins of the fine-pitch analog parts (DRC rule 'AUDIO pad escape at
    fine-pitch parts' allows 0.2 inside their courtyards; a 0.6 mm disc round each pad centre stays inside)."""
    return [(p["pos"][0], p["pos"][1], max(p["size"]) / 2 + 0.25, 0.2) for k, p in b.pads.items()
            if k.split(".")[0] in AUD_FINE]


def stage_audio(b):
    """Analog paths, L1 first. L4 is allowed for short jumps only (ADR-009: L3 under the front area is GND fill
    or the quiet V_POS band); THT pads (pots, toggles, jacks) are on both layers. Per group, in the same order so
    the four groups come out alike: DAC -> RC -> attenuator -> OPA1612 -> SRC resistor; OPA1622 feedback and
    output (output pin -> feedback node at 0.25 inside the loop, feedback node -> jack at AUDIO_OUT 0.5);
    pot wiper -> OPA1622 input. Then the source buses: SRC1 (output 1 pot + every toggle pin 1/4), SRCn, POTn."""
    rep = {}
    t = "aud"
    AUD_KW["relax"] = aud_relax(b)
    # Gate 4 (G4-03, ADR-009): an audio jump to L4 only where L3 under it is GND fill or inside a quiet analog
    # rail band (V_POS / V_NEG, >= 0.6 from its edge); L4 costs 4 x L1
    AUD_KW["layer_allow"] = {"B": lookup(quiet_l3(b), b)}
    AUD_KW["layer_mult"] = [1.0, 4.0]
    # VOL k_R first (Gate 4 G4-03: L1 only, like VOL k_L): from the pin-5 escape up over C b04, down the outer
    # side of the decoupling column to the wiper W2. The west side of the OPA1622 is kept free (feedback loops
    # and the outputs to the jack go there).
    for m in range(5, 9):
        x1 = b.pxy(f"U{m}01.1")[0]
        chain(b, f"VOL{m - 4}_R", [("pt", volr_via(b, m), ("F",)), f"RV{m}01.W2"], w=0.25, tag=f"{t}_vol{m - 4}",
              margin=10, relax=AUD_KW["relax"], turn=2.0, block=[(x1 - 12.0, 9.0, x1 - 0.9, 30.0)])
    for k in range(1, 5):
        s = f"/source_{k}/S{k}_"
        U2, U3 = f"U{k}02", f"U{k}03"
        R = lambda i: f"R{k}{i:02d}"
        C = lambda i: f"C{k}{i:02d}"
        # DAC outputs (pins 6/7, 0.65 pitch): fixed lead-outs that split the two channels apart first (L to -X,
        # R to +X), so both route on L1 and mirror each other
        lead = {}
        # (R stays nearly straight: the C k11 3V3_A via sits just right of pin 7)
        for pin, net, lp in ((6, f"S{k}_DAC_OUTL", [(0, -0.95), (-0.17, -1.12)]),
                             (7, f"S{k}_DAC_OUTR", [(0, -0.85), (-0.15, -1.0), (-0.15, -1.35)])):
            x, y = b.pxy(f"{U2}.{pin}")
            pts = [(x, y)] + [(round(x + dx, 3), round(y + dy, 3)) for dx, dy in lp]
            for a, c in zip(pts, pts[1:]):
                b.add_track(net, "F", a, c, 0.25, f"{t}_src{k}")
            lead[net] = ("pt", pts[-1], ("F",))
        chain(b, f"S{k}_DAC_OUTR", [lead[f"S{k}_DAC_OUTR"], f"{R(11)}.1"], w=0.25, tag=f"{t}_src{k}", margin=3, **AUD_KW)
        chain(b, f"S{k}_DAC_OUTL", [lead[f"S{k}_DAC_OUTL"], f"{R(10)}.1"], w=0.25, tag=f"{t}_src{k}", margin=3, **AUD_KW)
        for net, pads in (
                          (s + "DAC_FL", [f"{R(10)}.2", f"{C(19)}.1", f"{R(12)}.1"]),
                          (s + "DAC_FR", [f"{R(11)}.2", f"{C(20)}.1", f"{R(13)}.1"]),
                          (f"S{k}_ATT_L", [f"{R(12)}.2", f"{U3}.3", f"{R(14)}.1"]),
                          (f"S{k}_ATT_R", [f"{R(13)}.2", f"{U3}.5", f"{R(15)}.1"]),
                          (f"S{k}_BUF_L", [f"{U3}.1", f"{U3}.2", f"{R(16)}.1"]),
                          (f"S{k}_BUF_R", [f"{U3}.7", f"{U3}.6", f"{R(17)}.1"])):
            net = net if net in b.nid else net.split("/")[-1]
            chain(b, net, pads, w=0.25, tag=f"{t}_src{k}", margin=3, **AUD_KW)
    for m in range(5, 9):
        o = m - 4
        U, J, RV = f"U{m}01", f"J{m}01", f"RV{m}01"
        R = lambda i: f"R{m}{i:02d}"
        rl = AUD_KW["relax"]
        # AMP_EN (pin 8, between the two outputs): straight out to a via; the outputs (pins 9/7) get fixed
        # escapes that open away from it (inside the courtyard the AUDIO pad-escape rule allows 0.2)
        x8, y8 = b.pxy(f"{U}.8")
        pe = ampen_via(b, m)
        b.add_track("AMP_EN", "F", (x8, y8), pe, 0.2, f"{t}_out{o}")
        b.add_via("AMP_EN", pe, f"{t}_out{o}")
        lead = {}
        for pin, net, sg in ((9, f"OUT{o}_L", -1), (7, f"OUT{o}_R", 1)):
            x, y = b.pxy(f"{U}.{pin}")
            pts = [(x, y), (round(x - 0.45, 3), y), (round(x - 0.85, 3), round(y + sg * 0.4, 3))]
            for a, c in zip(pts, pts[1:]):
                b.add_track(net, "F", a, c, 0.25, f"{t}_out{o}")
            lead[net] = ("pt", pts[-1], ("F",))
        chain(b, f"FB{o}_L", [f"{U}.10", f"{R(1)}.2"], w=0.25, tag=f"{t}_out{o}", margin=2, relax=rl)
        chain(b, f"FB{o}_R", [f"{U}.6", f"{R(2)}.2"], w=0.25, tag=f"{t}_out{o}", margin=2, relax=rl)
        chain(b, f"OUT{o}_L", [lead[f"OUT{o}_L"], f"{R(1)}.1"], w=0.25, tag=f"{t}_out{o}", margin=2, relax=rl)
        chain(b, f"OUT{o}_R", [lead[f"OUT{o}_R"], f"{R(2)}.1"], w=0.25, tag=f"{t}_out{o}", margin=2, relax=rl)
        chain(b, f"OUT{o}_L", [f"{R(1)}.1", f"{J}.T"], w=0.5, tag=f"{t}_out{o}", margin=3, **AUD_KW)
        chain(b, f"OUT{o}_R", [f"{R(2)}.1", f"{J}.R"], w=0.5, tag=f"{t}_out{o}", margin=3, **AUD_KW)
        chain(b, f"VOL{o}_L", [f"{RV}.W1", f"{U}.1"], w=0.25, tag=f"{t}_vol{o}", margin=4, **AUD_KW)
    # source bus 1: buffer resistor -> output-1 pot -> toggle pins 1/4 of outputs 2..4
    for side, rr, pa, sp in (("L", "R116.2", "RV501.A1", "1"), ("R", "R117.2", "RV501.A2", "4")):
        chain(b, f"SRC1_{side}", [rr, pa] + [f"SW{m}01.{sp}" for m in range(6, 9)], w=0.25, tag=f"{t}_bus1",
              margin=4, **AUD_KW)
    for n in range(2, 5):
        m = n + 4
        for side, rr, sp, pp, rp, ap in (("L", f"R{n}16.2", "3", "2", f"R{m}03.1", "A1"),
                                         ("R", f"R{n}17.2", "6", "5", f"R{m}04.1", "A2")):
            chain(b, f"SRC{n}_{side}", [rr, f"SW{m}01.{sp}"], w=0.25, tag=f"{t}_bus{n}", margin=4, **AUD_KW)
            chain(b, f"POT{n}_{side}", [f"SW{m}01.{pp}", rp, f"RV{m}01.{ap}"], w=0.25, tag=f"{t}_pot{n}",
                  margin=4, **AUD_KW)
    # jack sleeves (architecture 4): the THT S pad ties to L2 directly (FULL connection); add >= 3 GND vias
    # round it in the L1 GND pour so the return reaches L2 under its own driver over several paths
    # GND via within 1 mm of every audio layer-change via (return path to L2/L3 next to the jump)
    miss = [m for n in sorted({v["net"] for v in b.vias if b.cls(v["net"]) in ("AUDIO", "AUDIO_OUT")})
            for m in gnd_next_to(b, n, f"{t}_jgnd")]
    nj = sum(1 for v in b.vias if b.cls(v["net"]) in ("AUDIO", "AUDIO_OUT"))
    rep["jump_vias_without_gnd"] = len(miss)
    log(f"audio: {nj} layer-change vias, {nj - len(miss)} with a GND via <= 1 mm, without: {miss}")
    rep["sleeve_vias"] = {}
    for m in range(5, 9):
        x, y = b.pxy(f"J{m}01.S")
        n = 0
        for rad in (2.4, 2.9, 3.4):
            for ang in range(0, 360, 20):
                q = (round(x + rad * math.cos(math.radians(ang)), 2), round(y + rad * math.sin(math.radians(ang)), 2))
                if n < 4 and q[1] > 0.9 and b.via_at("GND", q, f"{t}_sleeve", min_pitch=1.6):
                    n += 1
        rep["sleeve_vias"][f"J{m}01"] = n
        if n < 3:
            log(f"WARNING audio: only {n} sleeve vias at J{m}01")
    for net in sorted(n for n in b.nid if b.cls(n) in ("AUDIO", "AUDIO_OUT")):
        rep[net] = {"len": round(net_len(b, net), 2), "L4": round(net_len(b, net, "B"), 2),
                    "vias": sum(1 for v in b.vias if v["net"] == net)}
    log(f"audio: sleeve vias {rep['sleeve_vias']}")
    log("audio: " + ", ".join(f"{k.split('/')[-1]} {v['len']}" + (f" (L4 {v['L4']}, {v['vias']} vias)" if v['L4'] or v['vias'] else "")
                              for k, v in rep.items() if isinstance(v, dict) and "len" in v))
    return rep


# ===================================================================================================== control
def stage_ctrl(b):
    """AMP_EN (R18 -> 4 x OPA1622 EN pin 8 -> 4 x PCM5102A XSMT pin 17, plus U15/U20/TP17/Q1 later): a slow
    control net that spans the whole board. Routed as one chain, mostly on L4 (layer cost F 2.5 : B 1, via cost
    25) so it crosses the lanes with few layer changes, instead of the leftover router's short hops."""
    # Gate 4: short links the leftover router could no longer place once the via-in-pad keep-out (G4-01)
    # and the relaid hub-side USB corridor had narrowed the hub / power-mux areas: route them first, on L1
    # (HUB_OVCUR_N is DC: it crosses under the S1 USB pair on L4, L2 GND between them)
    # (HUB_PWREN_N after HUB_OVCUR_N: U16 pin 24 is reached from the west, between C64 and the pin, once
    # C64's 3V3_HUB via is kept off that side (fanout); U16 pin 1 goes down past R52)
    for net, pads, w, lays in (("MUX_SS", ["U3.11", "C4.1"], 0.2, ("F",)),
                               ("MUX_ILM", ["U3.10", "R25.1"], 0.2, ("F", "B")),
                               ("BRSW_ILIM", ["U18.5", "R51.1"], 0.2, ("F",)),
                               ("MUX_OV1", ["U3.5", "R21.1", "R24.2"], 0.2, ("F",)),
                               ("HUB_OVCUR_N", ["U18.4", "R53.2", "U16.1"], 0.2, ("F", "B")),
                               ("HUB_PWREN_N", ["U18.3", "R52.2", "U16.24"], 0.2, ("F", "B")),
                               # the PWREN#/OVCUR# pull-ups' 3V3_HUB end: up between C64's pads (its GND via
                               # kept to the west, FAN_SIDE) onto C64.1
                               ("3V3_HUB", ["R53.1", "R52.1", "C64.1"], 0.4, ("F",))):
        if all(p in b.pads for p in pads):
            chain(b, net, pads, w=w, layers=lays, tag="ctrl_pre", margin=4, via_cost=10.0)
    # V_POS: the two L3 bands (C under the OPA1612s, E under the OPA1622s) are tied by one 0.5 mm (class
    # width) link near the right end, from a via in band C to a via in band E (Gate 4 G4-03: the leftover router
    # had found a 15 mm 0.4 mm L4 link in lane 1)
    fv = lookup(band_mask(b, "V_POS", 0.45), b)
    try:
        runs, _ = b.route("V_POS", [("viazone", lambda PX, PY: fv(PX, PY) & (PY > 25.0) & (PX > 126.0))],
                [("viazone", lambda PX, PY: fv(PX, PY) & (PY < 20.0) & (PX > 126.0))], w=0.5, layers=("F", "B"),
                via_cost=8.0, layer_mult=[1.0, 1.0], turn=1.5, margin=3.0, tag="vpos_link",
                window_pts=[(126.0, 14.0), (146.0, 32.0)])
        for q in (runs[0][1][0], runs[-1][1][-1]):       # the source end gets no via from the router
            if not any(v["net"] == "V_POS" and math.hypot(v["pos"][0] - q[0], v["pos"][1] - q[1]) < 1e-3
                       for v in b.vias):
                b.add_via("V_POS", (round(float(q[0]), 4), round(float(q[1]), 4)), "vpos_link")
        log(f"ctrl: V_POS band link {sum(RL.plen(ps) for _, ps in runs):.1f} mm, ends {runs[0][1][0]} / {runs[-1][1][-1]}")
    except RL.NoRoute as ex:
        log(f"FAIL ctrl V_POS band link: {ex}")
        FAILS.append("ctrl:V_POS:link")
    rep = {}
    t = "ctrl"
    stops = ["R18.2"]
    for m in (8, 7, 6, 5):
        stops.append(("pt", ampen_via(b, m), ("F", "B")))
        stops.append(f"U{m - 4}02.17")
    ok = 0
    for i, e in enumerate(stops[1:], start=1):
        try:
            b.route("AMP_EN", [stops[i - 1]], [e], w=0.2, layers=("F", "B"),
                    via_cost=25.0, layer_mult=[2.5, 1.0], turn=1.5, margin=10.0, tag=t)
            ok += 1
        except RL.NoRoute as ex:
            log(f"FAIL ctrl AMP_EN -> {e}: {ex}")
            FAILS.append(f"ctrl:AMP_EN:{e}")
    rep["AMP_EN"] = {"segments": ok, "len": round(net_len(b, "AMP_EN"), 1), "L4": round(net_len(b, "AMP_EN", "B"), 1),
                     "vias": sum(1 for v in b.vias if v["net"] == "AMP_EN")}
    log(f"ctrl: {rep}")
    return rep


# ===================================================================================================== leftovers
DRC_JSON = os.path.join(ROOT, "out", "pcb", "drc.json")
BAND_NETS = {v[0] for v in RZ.L3_POWER.values()}
LAYER_OF = {"F.Cu": "F", "B.Cu": "B", "In1.Cu": "In1", "In2.Cu": "In2"}
WIDTH_STEPS = (1.0, 0.5, 0.4, 0.3, 0.25, 0.2)


def _seg_pts(b, net, pos, layer):
    """Points on the net's track (on `layer`) that passes through pos: its ends and every ~0.4 mm."""
    out = []
    for t in b.tracks:
        if t["net"] != net or t["layer"] != layer:
            continue
        (ax, ay), (bx, by) = t["a"], t["b"]
        dx, dy = bx - ax, by - ay
        ll = dx * dx + dy * dy
        u = 0.0 if ll == 0 else max(0.0, min(1.0, ((pos[0] - ax) * dx + (pos[1] - ay) * dy) / ll))
        if math.hypot(ax + u * dx - pos[0], ay + u * dy - pos[1]) > 0.02:
            continue
        n = max(1, int(math.sqrt(ll) / 0.4))
        out += [("pt", (round(ax + dx * i / n, 4), round(ay + dy * i / n, 4)), (layer,)) for i in range(n + 1)]
    return out


def _item(b, it):
    """DRC unconnected item -> route terminal (pad key, ('pt', pos, layers)) or None (zone)."""
    import re
    d = it["description"]
    pos = (round(it["pos"]["x"] - 100.0, 4), round(200.0 - it["pos"]["y"], 4))
    m = re.match(r"Pad (\S+) \[.*?\] of (\S+) on", d)
    if m:
        key = f"{m.group(2)}.{m.group(1)}"
        return key if key in b.pads else ("pt", pos)
    if d.startswith("Via"):
        return ("pt", pos, ("F", "B"))
    m = re.match(r"Track \[(.*?)\] on (\S+)", d)
    if m:
        lay = LAYER_OF.get(m.group(2), "F")
        pts = _seg_pts(b, m.group(1), pos, lay)
        return pts if pts else ("pt", pos, (lay,))
    return None


def stage_leftover(b):
    """Everything the scripted stages left open, taken from KiCad's own ratsnest: each unconnected pair in
    out/pcb/drc.json (written by the previous apply + DRC round) is routed with the grid router on L1/L4, at the
    net-class width, necked down step by step only where a fine-pitch pin forces it. GND pads still open get a
    via. Run repeatedly by route_pcb.sh (previous rounds are kept: LEFTOVER_APPEND=1)."""
    import re
    rep = {"routed": 0, "failed": [], "necked": {}, "gnd_vias": 0}
    if os.environ.get("LEFTOVER_APPEND") == "1" and os.path.exists(stage_file("leftover")):
        d = json.load(open(stage_file("leftover")))
        for t in d["tracks"]:
            b.add_track(t["net"], t["layer"], tuple(t["a"]), tuple(t["b"]), t["w"], t["tag"])
        for v in d["vias"]:
            b.add_via(v["net"], tuple(v["pos"]), v["tag"], v.get("d", RL.VIA_D), v.get("drill", RL.VIA_DRILL))
        old = d.get("report") or {}
        rep["routed"] = old.get("routed", 0)
        rep["necked"] = old.get("necked", {})
        rep["gnd_vias"] = old.get("gnd_vias", 0)
    if not os.path.exists(DRC_JSON) or os.environ.get("LEFTOVER_APPEND") != "1":
        log("leftover: no DRC input yet (first round)")
        return rep
    drc = json.load(open(DRC_JSON))
    jobs = []
    for v in drc.get("unconnected_items", []):
        its = v["items"]
        m = re.search(r"\[([^\]]+)\]", its[0]["description"])
        net = m.group(1) if m else None
        if net is None or net not in b.nid:
            continue
        a, c = _item(b, its[0]), _item(b, its[1])
        if net == "GND":
            for e in (a, c):
                if isinstance(e, str):
                    if b.fanout(e, w=0.25, rmax=2.5, tag="left_gnd") is not None:
                        rep["gnd_vias"] += 1
                    else:
                        rep["failed"].append(f"GND via {e}")
            continue
        if a is None or c is None:
            rep["failed"].append(f"{net}: zone edge {its[0]['description'][:30]} / {its[1]['description'][:30]}")
            continue
        pa = b.pxy(a) if isinstance(a, str) else (a[0][1] if isinstance(a, list) else a[1])
        pc = b.pxy(c) if isinstance(c, str) else (c[0][1] if isinstance(c, list) else c[1])
        dist = math.hypot(pa[0] - pc[0], pa[1] - pc[1])
        pwr = b.cls(net) in ("PWR_IN", "PWR_RAIL") or net in BAND_NETS
        # order: short local signals first (they have the fewest options, typically fine-pitch pins), then power,
        # then the long signals
        # (a very short power link, e.g. a pull-up pair, goes with the short signals: a signal via dropped
        # between two adjacent pads would otherwise cut it off)
        jobs.append(((0 if dist < 8.0 else 2) if not pwr else (0 if dist < 3.0 else 1), dist, net, a, c))
    jobs.sort(key=lambda j: (j[0], j[1]))
    # second try: base 0.2 clearance round the pins of fine-pitch ICs/connectors (the DRC pad-escape rules allow
    # it inside their courtyards; a disc of half the pad length + 0.25 stays inside)
    fine_pads = [p for k, p in b.pads.items() if p["smd"] and min(p["size"]) <= 0.45 and k[0] in "UJ"]
    for _, dist, net, a, c in jobs:
        pwr = b.cls(net) in ("PWR_IN", "PWR_RAIL") or net in BAND_NETS
        # never wider than the pads it lands on (a wide track centred on a narrow pad would reach the neighbours)
        wcap = min([min(b.pads[e]["size"]) for e in (a, c) if isinstance(e, str)] + [9.0])
        w0 = min(b.width(net), wcap)
        base = 0.25 if b.cls(net) == "PWR_IN" else 0.2
        fine = [(p["pos"][0], p["pos"][1], max(p["size"]) / 2 + 0.25, base) for p in fine_pads]
        done = False
        # a pad of a net with an L3 band may instead end in a via inside its band (eroded 0.45)
        if net in BAND_NETS:
            bm = band_mask(b, net, 0.45)
            fn = lookup(bm, b)
            for e in (a, c):
                if isinstance(e, str):
                    pe = b.pxy(e)
                    if True:
                        try:
                            b.route(net, [e], [("viazone", lambda PX, PY, fn=fn: fn(PX, PY))],
                                    w=min(w0, 0.4), layers=("F",), turn=1.5, margin=3.0, tag="left_band",
                                    relax=fine, max_len=4.0)
                            done = True
                            break
                        except RL.NoRoute:
                            pass
            if done:
                rep["routed"] += 1
                continue
        # attempts: plain; with the fine-pitch pad-escape discs; wide window; wide window preferring L4 (slow
        # signals and power only reach this point; USB/I2S/audio are routed by the stages above)
        for relax, mg, lm in ((None, max(4.0, 0.3 * dist), 1.3), (fine, max(4.0, 0.3 * dist), 1.3),
                              (fine, max(15.0, dist), 1.3), (fine, max(20.0, dist), 0.7)):
            for w in [x for x in WIDTH_STEPS if x <= w0 + 1e-6] or [w0]:
                # Gate 4 (G4-03): power on L4 only at its full class width (PWR_IN 1.0, PWR_RAIL 0.5); a necked
                # power route stays on L1 (check_routing.py fails any L4 power segment below class width)
                lays = ("F",) if (pwr and w < b.width(net) - 1e-6) else ("F", "B")
                try:
                    # USB CC (G4-05): every via gets a GND via <= 1 mm (route_hop retries the via spots)
                    (functools.partial(route_hop, b) if net.startswith("USB_CC") else
                     (lambda n, s, d, tag, **kw: b.route(n, s, d, tag=tag, **kw)))(
                        net, a if isinstance(a, list) else [a], c if isinstance(c, list) else [c], tag="left", w=w,
                        layers=lays, via_cost=6.0 if lm < 1 else 10.0,
                        layer_mult=[1.0, lm][:len(lays)], turn=1.5, margin=mg, relax=relax)
                    done = True
                    if w < w0 - 1e-6:
                        rep["necked"][net] = min(w, rep["necked"].get(net, 9))
                    break
                except RL.NoRoute:
                    continue
            if done:
                break
        if not done and pwr:
            # power branch to a small pad that found no L1-only way: the pad gets a short stub + via, and the
            # rest goes at the full class width, L4 allowed (G4-03: power on L4 only at class width)
            for e, o in ((a, c), (c, a)):
                if done or not isinstance(e, str):
                    continue
                tg = f"left_pv{len(b.vias)}"
                v = b.fanout(e, w=min(0.4, min(b.pads[e]["size"])), rmax=2.0, tag=tg)
                if v is None:
                    continue
                wo = min([min(b.pads[o]["size"])] if isinstance(o, str) else [9.0] + [b.width(net)])
                wo = min(wo, b.width(net))
                for mg in (max(6.0, 0.4 * dist), max(20.0, dist)):
                    try:
                        b.route(net, [("pt", v, ("F", "B"))], o if isinstance(o, list) else [o],
                                w=b.width(net) if wo >= b.width(net) - 1e-6 else wo,
                                layers=("F", "B") if wo >= b.width(net) - 1e-6 else ("F",),
                                via_cost=6.0, layer_mult=[1.0, 0.8], turn=1.5, margin=mg, tag=tg)
                        done = True
                        break
                    except RL.NoRoute:
                        continue
                if done:
                    for x in b.tracks + b.vias:
                        if x["tag"] == tg:
                            x["tag"] = "left_pwr"
                else:
                    b.remove_tag(tg)
        if done:
            rep["routed"] += 1
        else:
            rep["failed"].append(f"{net}: {str(a)[:60]} -> {str(c)[:60]}")
            log(f"FAIL leftover {net}: {str(a)[:60]} -> {str(c)[:60]}")
    for net in sorted(n for n in b.nid if n.startswith("USB_CC")):
        left = gnd_next_to(b, net, "left_ccgnd", 0.95)
        if left:
            log(f"WARNING leftover: {net} vias without a GND via <= 1 mm: {left}")
    log(f"leftover: routed {rep['routed']}, GND vias {rep['gnd_vias']}, necked {rep['necked']}, "
        f"failed {len(rep['failed'])}")
    return rep


def widen_power(b):
    """Bring necked power tracks back to the ADR-009 class width (PWR_IN 1.0, PWR_RAIL 0.5) wherever the
    clearance allows. The leftover router caps a route at the width of the narrowest pad it lands on and steps
    down when a corridor is tight, so a whole run can come out at 0.3 mm. Here each narrow segment is tried at
    the widest step that fits; if that fails, a segment ending on a pad keeps its narrow width only over the
    last (half pad length + 0.3 mm) and is widened in between. Wider copper is painted over the old track (a
    superset), so later checks see it; the board is re-rasterised once at the end."""
    steps = (1.0, 0.8, 0.6, 0.5, 0.4)
    rep = {"widened": 0, "split": 0, "kept": 0}
    pads_by_net = {}
    for k, p in b.pads.items():
        pads_by_net.setdefault(p["net"], []).append(p)

    def end_pad(net, q, layer):
        for p in pads_by_net.get(net, ()):
            if math.hypot(p["pos"][0] - q[0], p["pos"][1] - q[1]) <= max(p["size"]) / 2 + 1e-3:
                return p
        return None

    for t in list(b.tracks):
        net = t["net"]
        if not (b.cls(net) in ("PWR_IN", "PWR_RAIL") or net in BAND_NETS):
            continue
        target = b.width(net)
        if t["w"] >= target - 1e-6:
            continue
        a, c = tuple(t["a"]), tuple(t["b"])
        L = math.hypot(c[0] - a[0], c[1] - a[1])
        done = False
        for w in [x for x in steps if t["w"] + 1e-6 < x <= target + 1e-6]:
            if b.seg_ok(net, t["layer"], a, c, w):
                b.tracks.remove(t)
                b.add_track(net, t["layer"], a, c, w, t["tag"] + "_w")
                rep["widened"] += 1
                done = True
                break
            # keep the pad ends narrow
            ka = end_pad(net, a, t["layer"])
            kc = end_pad(net, c, t["layer"])
            sa = max(ka["size"]) / 2 + 0.3 if ka else 0.0
            sc = max(kc["size"]) / 2 + 0.3 if kc else 0.0
            if (ka or kc) and L > sa + sc + 0.3:
                u = ((c[0] - a[0]) / L, (c[1] - a[1]) / L)
                a2 = (a[0] + u[0] * sa, a[1] + u[1] * sa)
                c2 = (c[0] - u[0] * sc, c[1] - u[1] * sc)
                if b.seg_ok(net, t["layer"], a2, c2, w):
                    b.tracks.remove(t)
                    if sa:
                        b.add_track(net, t["layer"], a, a2, t["w"], t["tag"])
                    b.add_track(net, t["layer"], a2, c2, w, t["tag"] + "_w")
                    if sc:
                        b.add_track(net, t["layer"], c2, c, t["w"], t["tag"])
                    rep["split"] += 1
                    done = True
                    break
        if not done:
            rep["kept"] += 1
    b.rerender()
    log(f"widen power: {rep}")
    return rep


PWR_VIAS_USB_SIDE = {"VBUS_J1", "VBUS_F", "V_USB"}


def power_via_arrays(b):
    """Gate 4 round 2 (G4-13, N12): ADR-009 asks 2 x 0.3 mm vias per amp of PWR_IN (2 A design current -> 4 vias
    at every layer change on the aux / system side, 2 on the <= 0.5 A USB side); the V_POS band link (all four OPA1622 V+) gets 2 per end so no single via carries it.
    For every via of such a net where its L4 copper ends, extra vias are put round it (0.9-1.4 mm away) and
    tied to it on L1 and L4 at the class width, until the end has the count. Returns {position: count}."""
    def need(net):
        # aux / system side (2 A TPS2121 current-limit case): 4; USB side (eFuse-limited, <= 0.5 A, ADR-009
        # table): 2 (the rule asks 1, 2 avoids a single via); V_POS band link: 2
        if net in PWR_VIAS_USB_SIDE or net == "V_POS":
            return 2
        return 4 if b.cls(net) == "PWR_IN" else 0
    hops = []
    for v in list(b.vias):
        n, p = v["net"], tuple(v["pos"])
        if not need(n):
            continue
        if any(t["net"] == n and t["layer"] == "B" and min(math.hypot(t["a"][0] - p[0], t["a"][1] - p[1]),
                                                             math.hypot(t["b"][0] - p[0], t["b"][1] - p[1])) < 1e-3
               for t in b.tracks):
            hops.append((n, p))
    rep = {}
    for n, p in hops:
        k, w = need(n), b.width(n)
        near = lambda: [tuple(v["pos"]) for v in b.vias if v["net"] == n
                        and math.hypot(v["pos"][0] - p[0], v["pos"][1] - p[1]) <= 1.85]
        for rad in (0.9, 1.0, 1.2, 1.4, 1.6, 1.8):
            for ang in range(0, 360, 15):
                if len(near()) >= k:
                    break
                q = (round(p[0] + rad * math.cos(math.radians(ang)), 2), round(p[1] + rad * math.sin(math.radians(ang)), 2))
                try:
                    if not all(b.seg_ok(n, L, p, q, w) for L in ("F", "B")):
                        continue
                except IndexError:          # raster window edge (board outline): no room there anyway
                    continue
                if b.via_at(n, q, "pwr_vias"):
                    for L in ("F", "B"):
                        b.add_track(n, L, p, q, w, "pwr_vias")
        rep[f"{n} {p}"] = len(near())
        if len(near()) < k:
            log(f"WARNING power vias: {n} layer change at {p} has {len(near())} vias (target {k})")
    log(f"power vias at L4 layer changes: {rep}")
    return rep


def stage_stitch(b):
    """GND stitching after all signals are in (so it never blocks a route): L1/L4 pours and the L3 GND fill are
    tied to the L2 plane by vias on a 5 mm grid (ADR-009: <= 5 mm) wherever a via fits and L3 is GND fill (the
    L3 power bands forbid foreign vias, Board.via_forbid), and by a row every 3 mm, 0.9 mm inside the board edge
    (edge fence: the pours end at the edge with no open slot antenna). A via is only placed >= 1.5 mm from every
    other via, so no row of antipads can slot the L2 plane."""
    rep = {"grid": 0, "edge": 0, "widen": widen_power(b)}
    rep["pwr_vias"] = power_via_arrays(b)
    t = "stitch"
    W, D = RL.BOARD_W, RL.BOARD_D
    e = 0.9
    pts = []
    x = 3.0
    while x <= W - 3.0 + 1e-6:
        pts += [(x, e), (x, D - e)]
        x += 3.0
    y = 3.0
    while y <= D - 3.0 + 1e-6:
        pts += [(e, y), (W - e, y)]
        y += 3.0
    for q in pts:
        for dx, dy in ((0, 0), (0.4, 0), (-0.4, 0), (0, 0.4), (0, -0.4)):
            qq = (round(q[0] + (dx if q[1] in (e, D - e) else 0), 3), round(q[1] + (dy if q[0] in (e, W - e) else 0), 3))
            if b.via_at("GND", qq, t + "_edge", min_pitch=1.5):
                rep["edge"] += 1
                break
    for gx in np.arange(2.5, W, 5.0):
        for gy in np.arange(2.5, D, 5.0):
            for dx, dy in ((0, 0), (0.6, 0), (-0.6, 0), (0, 0.6), (0, -0.6), (1.2, 0), (-1.2, 0), (0, 1.2), (0, -1.2)):
                if b.via_at("GND", (round(gx + dx, 3), round(gy + dy, 3)), t + "_grid", min_pitch=1.5):
                    rep["grid"] += 1
                    break
    log(f"stitch: {rep}")
    return rep


STAGES = [("usb", stage_usb), ("xtal", stage_xtal), ("i2s", stage_i2s), ("fanout", stage_fanout), ("audio", stage_audio), ("ctrl", stage_ctrl), ("leftover", stage_leftover), ("stitch", stage_stitch)]


def main():
    first = sys.argv[1] if len(sys.argv) > 1 else STAGES[0][0]
    only = "--only" in sys.argv
    b = RL.Board(GEOM)
    report = {}
    started = False
    for name, fn in STAGES:
        if name == first:
            started = True
        if name == "stitch" and first != "stitch":
            continue          # run once, explicitly, after the leftover rounds (route_pcb.sh)
        if not started:
            d = b.load(stage_file(name))
            report[name] = d.get("report")
            log(f"[{name}] loaded from cache")
            continue
        t0 = time.time()
        n0t, n0v = len(b.tracks), len(b.vias)
        report[name] = fn(b)
        log(f"[{name}] {len(b.tracks) - n0t} tracks, {len(b.vias) - n0v} vias, {time.time() - t0:.1f} s")
        b.save(stage_file(name), {"report": report[name]}) if False else None
        # cache: only this stage's copper
        d = {"tracks": b.tracks[n0t:], "vias": b.vias[n0v:], "report": report[name]}
        json.dump(d, open(stage_file(name), "w"), default=float)
        if only:
            break
    b.save(os.path.join(OUT, "route.json"), {"report": report, "log": LOG})
    log("wrote", os.path.join(OUT, "route.json"))


if __name__ == "__main__":
    main()
