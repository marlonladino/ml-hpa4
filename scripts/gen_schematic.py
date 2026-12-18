#!/usr/bin/env python3
"""Generate the ML-HPA4 hierarchical KiCad schematic from design/netlist_spec.yaml + parts/bom_master.csv.

Usage: .venv/bin/python scripts/gen_schematic.py
Writes hw/hpa4.kicad_pro, hw/hpa4.kicad_sch (root), hw/<sheet>.kicad_sch, hw/sym-lib-table, hw/fp-lib-table.

How connections are drawn (no hand-drawn wires to get wrong):
  * every pin's net comes from the spec (pin -> net map); the layout below only places parts;
  * each pin end gets a short stub + net label (local label if the net lives on one sheet,
    global label if it crosses sheets or is a supply rail), or a power symbol when the pin
    points the natural way (GND down, positive rails up);
  * pins of different parts placed tip-to-tip (dividers, RC filters) are connected directly and
    labelled once at the joint (with a junction dot);
  * spec no_connect pins get a no-connect flag.
  * test points come from the spec's test_points list (TP n = n-th entry; layout.py only places them);
  * decoupling notes ("C101 -> pin 2 VCCP") are generated from the spec for the caps layout.py assigns to an IC.
Additions beyond the spec (see docs/reviews/gate3_designer_notes.md): test points TP*, PWR_FLAGs,
mounting holes H1-H4 (non-plated, no net). Every placed real symbol has Footprint, Datasheet, LCSC Part # and
MPN filled (TP/H: "n/a (not assembled)", in_bom no) - Gate 3 G3-03.
"""
import csv
import hashlib
import json
import math
import pathlib
import subprocess
import sys
import uuid as uuidlib

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import kisexpr as K  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
HW = ROOT / "hw"
PROJECT = "hpa4"
VERSION = "20250114"  # KiCad 9 schematic format; KiCad 10 reads it natively

POWER = {"GND", "V_SYS", "V_POS", "V_NEG", "3V3_D", "3V3_A", "V_USB", "V_AUX", "V_BR", "3V3_HUB"}
PWR_LIB = {"GND": "power:GND", "V_NEG": "power:VEE"}  # others power:VCC
TP_FP = "TestPoint:TestPoint_Pad_D1.5mm"
TP_GND_FP = "TestPoint:TestPoint_Loop_D2.50mm_Drill1.0mm"  # THT wire loop for the scope ground clip (G3-09)
# "~" is KiCad's empty marker and is dropped from the netlist, so the datasheet field says what the part is (G3-03)
TP_DS = "n/a (PCB test point, no part)"
MH_DS = "n/a (PCB mounting hole, no part)"
NA = "n/a (not assembled)"
MH_FP = "MountingHole:MountingHole_3.2mm_M3"

G = 1.27


def snap(v):
    return round(round(v / G) * G, 4)


def U(*parts):
    """Deterministic UUID (stable output between runs)."""
    return str(uuidlib.UUID(hashlib.md5("/".join(map(str, parts)).encode()).hexdigest()))


# ------------------------------------------------------------------ inputs
SPEC = yaml.safe_load((ROOT / "design/netlist_spec.yaml").open())
BOM = {}
for row in csv.DictReader((ROOT / "parts/bom_master.csv").open()):
    for ref in row["ref"].split():
        BOM[ref] = row

PIN2NET = {}
for net, d in SPEC["nets"].items():
    for p in d["pins"]:
        PIN2NET[p] = net
NC = set()
for nc in SPEC["no_connect"]:
    for p in nc.get("pins", [nc.get("pin")]):
        NC.add(p)


def lib_id_for(ref):
    pre = "".join(c for c in ref if c.isalpha())
    n = int("".join(c for c in ref if c.isdigit()))
    if pre == "J":
        return "Connector:USB_C_Receptacle_USB2.0_16P" if n <= 2 else "Connector_Audio:AudioJack3_SwitchTR"
    if pre == "RV":
        return "lcsc:RK0971221Z0X"
    if pre == "D":
        return {1: "lcsc:SMAJ6.0A_C19077525", 2: "lcsc:SMAJ6.0A_C19077525", 3: "lcsc:XL-B1615OGW"}.get(n, "Diode:BAT54C")
    if pre == "SW":
        return "lcsc:2MD3T2B1M6RES"
    if pre == "Q":
        return "lcsc:AO3400A"
    if pre == "Y":
        return "lcsc:X322512MSB4SI"
    if pre == "FB":
        return "lcsc:BLM21PG221SN1D"
    if pre == "U":
        return "lcsc:" + BOM[ref]["mpn"]
    if pre == "R":
        return "Device:R"
    if pre == "C":
        return "Device:C"
    raise KeyError(ref)


# ------------------------------------------------------------------ geometry helpers
DIRS = {"right": (1, 0), "left": (-1, 0), "up": (0, -1), "down": (0, 1)}


def dname(v):
    x, y = round(v[0]), round(v[1])
    return {(1, 0): "right", (-1, 0): "left", (0, -1): "up", (0, 1): "down"}[(x, y)]


def text_w(s, size=1.27):
    return len(s) * size * 0.95 + 0.3


class Box:
    def __init__(self, x0, y0, x1, y1, owner, what):
        self.x0, self.y0, self.x1, self.y1 = min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)
        self.owner, self.what = owner, what

    def hits(self, o, m=0.15):
        return not (self.x1 - m <= o.x0 or o.x1 - m <= self.x0 or self.y1 - m <= o.y0 or o.y1 - m <= self.y0)


# ------------------------------------------------------------------ sheet model
class Sheet:
    def __init__(self, name, title, paper="A3", page=2):
        self.name, self.title, self.paper, self.page = name, title, paper, page
        self.parts = []      # (ref, lib_id, x, y, rot, opts)
        self.ov = {}         # pinkey -> dict(dir=, stub=, kind=)
        self.tps = []        # (ref, net, x, y)
        self.flags = []      # (net, x, y)
        self.notes = []      # (text, x, y, size)
        self.mholes = []     # (ref, x, y)
        self.dnotes = []     # (ic, [caps], x, y)
        self.pwires = []     # (pinkeyA, pinkeyB): straight wire between two pin tips; B gets no label
        self.uuid = U("sheet", name)
        self.desc = ""

    def p(self, ref, x, y, rot=0, **opts):
        if abs(snap(x) - x) > 0.011 or abs(snap(y) - y) > 0.011:
            print(f"WARNING: {self.name} {ref} ({x}, {y}) is off the 1.27 mm grid; snapped")
        self.parts.append((ref, lib_id_for(ref), snap(x), snap(y), rot, opts))

    def o(self, pinkey, **kw):
        self.ov[pinkey] = kw

    def w(self, a, b):
        self.pwires.append((a, b))
        self.ov.setdefault(b, {})["kind"] = "none"

    def tp(self, net, x, y):
        """Test point on a spec test_points net; the TP number is assigned from the spec order."""
        self.tps.append([None, net, snap(x), snap(y)])

    def dnote(self, ic, caps, x, y):
        """Decoupling note for ic: one line per cap naming the IC pin(s) it sits at (G3-08a)."""
        self.dnotes.append((ic, caps, snap(x), snap(y)))

    def flag(self, net, x, y):
        self.flags.append((net, snap(x), snap(y)))

    def note(self, text, x, y, size=1.27):
        self.notes.append((text, snap(x), snap(y), size))


# ------------------------------------------------------------------ writer
class Writer:
    def __init__(self, sheets, root_extra):
        self.sheets = sheets
        self.root_uuid = U("root")
        self.root_extra = root_extra
        self.pwr_n = 0
        self.flg_n = 0
        self.net_sheets = {}
        self.problems = []
        self.label_count = {}

    # net scope ------------------------------------------------------
    def scope(self):
        for sh in self.sheets:
            for ref, lib, x, y, rot, opts in sh.parts:
                for pn in {p[0] for p in K.pins(lib)}:
                    net = PIN2NET.get(f"{ref}.{pn}")
                    if net:
                        self.net_sheets.setdefault(net, set()).add(sh.name)
            for ref, net, *_ in sh.tps:
                self.net_sheets.setdefault(net, set()).add(sh.name)
            for net, *_ in sh.flags:
                self.net_sheets.setdefault(net, set()).add(sh.name)

    def is_global(self, net):
        # Nets use global labels: names are unique design-wide (the spec names), and local labels
        # (text above the wire) collide with global-label boxes at the 2.54 mm IC pin pitch.
        # A net that is fully wired and only named by ONE label gets a local label instead
        # (avoids KiCad's "global label only appears once" check).
        return net in POWER or self.label_count.get(net, 2) > 1

    # primitive emitters ---------------------------------------------
    @staticmethod
    def eff(size=1.27, justify=None, hide=False, bold=False):
        s = f"(effects (font (size {size} {size}){' (bold yes)' if bold else ''})"
        if justify:
            s += f" (justify {justify})"
        if hide:
            s += " (hide yes)"
        return s + ")"

    def prop(self, name, val, x, y, ang=0, hide=False, justify=None, size=1.27):
        return (f'\t\t(property {K.q(name)} {K.q(val)} (at {x:.6g} {y:.6g} {ang}) '
                f'{self.eff(size, justify, hide)})\n')

    def symbol(self, sh, lib, ref, value, x, y, rot, fields, path, in_bom=True, on_board=True,
               extra_props=(), ref_hidden=False):
        """fields: dict name->(x, y, justify) for Reference/Value (justify as seen on the page)."""
        fa = 90 if rot in (90, 270) else 0   # field angles are stored relative to the symbol
        # KiCad keeps field text readable: when field angle + symbol rotation = 180 it is drawn turned
        # round, which mirrors the justification.
        flip = {"left": "right", "right": "left"} if (rot + fa) % 360 == 180 else {}
        u = U(sh.name, "sym", ref)
        s = (f'\t(symbol (lib_id {K.q(lib)}) (at {x:.6g} {y:.6g} {rot}) (unit 1)\n'
             f'\t\t(exclude_from_sim no) (in_bom {"yes" if in_bom else "no"}) (on_board {"yes" if on_board else "no"}) (dnp no)\n'
             f'\t\t(uuid "{u}")\n')
        rx, ry, rj = fields["Reference"]
        vx, vy, vj = fields["Value"]
        s += self.prop("Reference", ref, rx, ry, fa, ref_hidden, flip.get(rj, rj))
        s += self.prop("Value", value, vx, vy, fa, fields.get("value_hidden", False), flip.get(vj, vj))
        for name, val in extra_props:
            s += self.prop(name, val, x, y, 0, True)
        for pn in sorted({p[0] for p in K.pins(lib)}):
            s += f'\t\t(pin {K.q(pn)} (uuid "{U(sh.name, ref, "pin", pn)}"))\n'
        s += (f'\t\t(instances (project {K.q(PROJECT)} (path {K.q(path)} (reference {K.q(ref)}) (unit 1))))\n'
              f'\t)\n')
        return s

    def wire(self, sh, a, b):
        if abs(a[0] - b[0]) < 1e-6 and abs(a[1] - b[1]) < 1e-6:
            return ""
        return (f'\t(wire (pts (xy {a[0]:.6g} {a[1]:.6g}) (xy {b[0]:.6g} {b[1]:.6g})) (stroke (width 0) (type default))'
                f' (uuid "{U(sh.name, "w", a, b)}"))\n')

    def label(self, sh, net, pt, d):
        """Label at pt whose text runs in direction d (right/left/up/down)."""
        if self.counting:
            self.label_count[net] = self.label_count.get(net, 0) + 1
        ang = {"right": 0, "up": 90, "left": 180, "down": 270}[d]
        x, y = pt
        u = U(sh.name, "lab", net, pt)
        w = text_w(net)
        if self.is_global(net):
            j = "left" if d in ("right", "up") else "right"
            s = (f'\t(global_label {K.q(net)} (shape passive) (at {x:.6g} {y:.6g} {ang}) (fields_autoplaced yes)\n'
                 f'\t\t{self.eff(1.27, j)} (uuid "{u}")\n'
                 f'\t\t(property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {x:.6g} {y:.6g} 0) {self.eff(1.27, j, True)})\n'
                 f'\t)\n')
            w += 2.6
            h = 1.15
        else:
            j = "left bottom" if d in ("right", "up") else "right bottom"
            s = (f'\t(label {K.q(net)} (at {x:.6g} {y:.6g} {ang}) (fields_autoplaced yes) {self.eff(1.27, j)}'
                 f' (uuid "{u}"))\n')
            h = 1.6
        if d == "right":
            box = Box(x + 0.2, y - h, x + w, y + (h if self.is_global(net) else 0.1), "lab", net)
        elif d == "left":
            box = Box(x - w, y - h, x - 0.2, y + (h if self.is_global(net) else 0.1), "lab", net)
        elif d == "up":
            box = Box(x - h, y - w, x + (h if self.is_global(net) else 0.1), y - 0.2, "lab", net)
        else:
            box = Box(x - h, y + 0.2, x + (h if self.is_global(net) else 0.1), y + w, "lab", net)
        self.boxes.append(box)
        return s

    def power(self, sh, net, pt, d):
        """Power symbol whose graphic points in direction d from pt."""
        lib = PWR_LIB.get(net, "power:VCC")
        natural = "down" if net == "GND" else "up"
        rot = {("up", "up"): 0, ("up", "down"): 180, ("up", "left"): 90, ("up", "right"): 270,
               ("down", "down"): 0, ("down", "up"): 180, ("down", "right"): 90, ("down", "left"): 270}[(natural, d)]
        self.pwr_n += 1
        ref = f"#PWR{self.pwr_n:03d}"
        x, y = pt
        dx, dy = DIRS[d]
        if d in ("up", "down"):
            vx, vy, j = x, y + dy * (4.0 if net == "GND" else 3.6), None
        else:
            vx, vy, j = x + dx * 3.3, y, ("left" if d == "right" else "right")
        f = {"Reference": (x, y, None), "Value": (vx, vy, j)}
        tw = text_w(net)
        if j is None:
            self.boxes.append(Box(vx - tw / 2, vy - 0.8, vx + tw / 2, vy + 0.8, "pwr", net))
        elif j == "left":
            self.boxes.append(Box(vx, vy - 0.8, vx + tw, vy + 0.8, "pwr", net))
        else:
            self.boxes.append(Box(vx - tw, vy - 0.8, vx, vy + 0.8, "pwr", net))
        return self.symbol(sh, lib, ref, net, x, y, rot, f, self.path(sh), in_bom=False, on_board=True,
                           extra_props=[("Footprint", ""), ("Datasheet", "~")], ref_hidden=True)

    def path(self, sh):
        return f"/{self.root_uuid}" if sh is None or sh.name == "root" else f"/{self.root_uuid}/{sh.uuid}"

    # sheet body ------------------------------------------------------
    def connect(self, sh, net, tip, d, stub, kind):
        out = ""
        dx, dy = DIRS[d]
        end = (snap(tip[0] + dx * stub), snap(tip[1] + dy * stub))
        if kind == "pwr":
            out += self.wire(sh, tip, end) + self.power(sh, net, end, d)
            return out
        out += self.wire(sh, tip, end)
        ld = d if d in ("left", "right") else "right"
        if d in ("up", "down") and kind == "vlabel":
            ld = d
        out += self.label(sh, net, end, ld)
        return out

    def part_fields(self, lib, x, y, rot, opts, ref, value):
        x0, y0, x1, y1 = K.body_bbox(lib)
        pts = [K.xf(px, py, rot) for px, py in ((x0, y0), (x1, y1), (x0, y1), (x1, y0))]
        bx0, bx1 = x + min(p[0] for p in pts), x + max(p[0] for p in pts)
        by0, by1 = y + min(p[1] for p in pts), y + max(p[1] for p in pts)
        pins = K.pins(lib)
        dirs = set()
        for pn, nm, px, py, a, ln, ty in pins:
            v = K.xf(-math.cos(math.radians(a)), -math.sin(math.radians(a)), rot)
            dirs.add(dname(v))
        cx = (bx0 + bx1) / 2
        mode = opts.get("fields")
        if mode is None:
            if len(pins) <= 3 and dirs <= {"up", "down"}:
                mode = "right"
            elif len(pins) <= 3 and dirs <= {"left", "right"}:
                mode = "topbot"
            else:
                mode = "ic"
        if mode == "right":
            fx = bx1 + 0.8
            f = {"Reference": (fx, y - 1.27, "left"), "Value": (fx, y + 1.27, "left")}
        elif mode == "left":
            fx = bx0 - 0.8
            f = {"Reference": (fx, y - 1.27, "right"), "Value": (fx, y + 1.27, "right")}
        elif mode == "topbot":
            f = {"Reference": (cx, by0 - 1.4, None), "Value": (cx, by1 + 1.4, None)}
        elif mode == "ic":
            f = {"Reference": (cx, by0 - 1.6, None), "Value": (cx, by1 + 1.6, None)}
        elif isinstance(mode, tuple):  # ((dx,dy,just),(dx,dy,just)) relative to symbol origin
            (a, b, ja), (c, e, jb) = mode
            f = {"Reference": (x + a, y + b, ja), "Value": (x + c, y + e, jb)}
        else:
            raise ValueError(mode)
        self.boxes.append(Box(bx0, by0, bx1, by1, ref, "body"))
        for k, s in (("Reference", ref), ("Value", value)):
            fx, fy, j = f[k]
            tw = text_w(s)
            if j is None:
                self.boxes.append(Box(fx - tw / 2, fy - 0.7, fx + tw / 2, fy + 0.7, ref, k))
            elif j == "left":
                self.boxes.append(Box(fx, fy - 0.7, fx + tw, fy + 0.7, ref, k))
            else:
                self.boxes.append(Box(fx - tw, fy - 0.7, fx, fy + 0.7, ref, k))
        return f

    def sheet_body(self, sh):
        self.boxes = []
        out = ""
        libs = set()
        tips = {}
        groups = {}  # tip -> list of (pinkey, net_or_NC, outward_dir, small)
        for ref, lib, x, y, rot, opts in sh.parts:
            libs.add(lib)
            b = BOM[ref]
            f = self.part_fields(lib, x, y, rot, opts, ref, b["value"])
            extra = [("Footprint", b["footprint"]), ("Datasheet", b["datasheet_url"]),
                     ("Description", b["description"]), ("LCSC Part #", b["lcsc"]), ("MPN", b["mpn"]),
                     ("Manufacturer", b["mfr"])]
            out += self.symbol(sh, lib, ref, b["value"], x, y, rot, f, self.path(sh), extra_props=extra)
            pins = K.pins(lib)
            small = len(pins) <= 3
            for pn, nm, px, py, a, ln, ty in pins:
                ox, oy = K.xf(px, py, rot)
                tip = (snap(x + ox), snap(y + oy))
                v = K.xf(-math.cos(math.radians(a)), -math.sin(math.radians(a)), rot)
                key = f"{ref}.{pn}"
                if key in NC:
                    net = None
                elif key in PIN2NET:
                    net = PIN2NET[key]
                else:
                    self.problems.append(f"{sh.name}: {key} not in spec (no net, not NC)")
                    continue
                groups.setdefault(tip, []).append((key, net, dname(v), small, opts))
                tips[key] = tip
        for a, b in sh.pwires:
            if PIN2NET.get(a) != PIN2NET.get(b):
                self.problems.append(f"{sh.name}: wire {a}-{b} joins different nets")
            out += self.wire(sh, tips[a], tips[b])
            out += f'\t(junction (at {tips[a][0]:.6g} {tips[a][1]:.6g}) (diameter 0) (color 0 0 0 0) (uuid "{U(sh.name, "jw", a, b)}"))\n'
        for tip, members in groups.items():
            nets = {m[1] for m in members}
            if len(nets) != 1:
                self.problems.append(f"{sh.name}: pins {[m[0] for m in members]} touch but nets differ {nets}")
                continue
            net = nets.pop()
            if net is None:
                out += f'\t(no_connect (at {tip[0]:.6g} {tip[1]:.6g}) (uuid "{U(sh.name, "nc", tip)}"))\n'
                continue
            ov = {}
            for m in members:
                ov.update(m[4].get("pins", {}).get(m[0].split(".")[1], {}))
                ov.update(sh.ov.get(m[0], {}))
            stacked = len({m[0].split(".")[0] for m in members}) == 1   # stacked pins of one symbol
            if len(members) > 1 and not stacked:
                d = ov.get("dir", "up")
                out += f'\t(junction (at {tip[0]:.6g} {tip[1]:.6g}) (diameter 0) (color 0 0 0 0) (uuid "{U(sh.name, "j", tip)}"))\n'
            else:
                d = ov.get("dir", members[0][2])
            small = all(m[3] for m in members)
            kind = ov.get("kind")
            if kind is None:
                natural = "down" if net == "GND" else "up"
                if net in POWER and d == natural:
                    kind = "pwr"
                elif small and d in ("up", "down"):
                    kind = "vlabel"   # vertical label: keeps neighbouring R/C labels from colliding
                else:
                    kind = "label"
            if kind == "none":
                continue
            if kind == "pwr":
                stub = ov.get("stub", 0 if small else 2.54)
            else:
                stub = ov.get("stub", 2.54)
            out += self.connect(sh, net, tip, d, stub, kind)
        # test points: pin at bottom of the TP graphic; stub down, then label / GND
        for ref, net, x, y in sh.tps:
            libs.add("Connector:TestPoint")
            f = {"Reference": (x + 1.6, y - 4.0, "left"), "Value": (x + 1.6, y - 2.2, "left"),
                 "value_hidden": True}
            self.boxes.append(Box(x - 0.8, y - 4.1, x + 0.8, y - 2.5, ref, "body"))
            self.boxes.append(Box(x + 1.6, y - 4.7, x + 1.6 + text_w(ref), y - 3.3, ref, "Reference"))
            fp = TP_GND_FP if net == "GND" else TP_FP
            kind = "THT wire loop" if net == "GND" else "SMD pad"
            out += self.symbol(sh, "Connector:TestPoint", ref, "TestPoint", x, y, 0, f, self.path(sh),
                               in_bom=False, extra_props=[("Footprint", fp), ("Datasheet", TP_DS),
                                                          ("Description", f"Test point {net}, {kind} (not assembled, "
                                                                          "not in BOM)"),
                                                          ("LCSC Part #", NA), ("MPN", NA), ("Manufacturer", NA)])
            if net == "GND":
                out += self.power(sh, "GND", (x, y), "down")
            else:
                out += self.wire(sh, (x, y), (x, y + 2.54)) + self.label(sh, net, (x, snap(y + 2.54)), "right")
        for net, x, y in sh.flags:
            libs.add("power:PWR_FLAG")
            self.flg_n += 1
            ref = f"#FLG{self.flg_n:02d}"
            f = {"Reference": (x, y, None), "Value": (x, y - 3.4, None)}
            self.boxes.append(Box(x - 4, y - 4.2, x + 4, y - 0.2, ref, "body"))
            out += self.symbol(sh, "power:PWR_FLAG", ref, "PWR_FLAG", x, y, 0, f, self.path(sh),
                               in_bom=False, extra_props=[("Footprint", ""), ("Datasheet", "~")], ref_hidden=True)
            if net == "GND":
                out += self.power(sh, "GND", (x, y), "down")
            else:
                out += self.wire(sh, (x, y), (x, y + 2.54)) + self.label(sh, net, (x, snap(y + 2.54)), "right")
        for ref, x, y in sh.mholes:
            libs.add("Mechanical:MountingHole")
            f = {"Reference": (x + 3.5, y - 1, "left"), "Value": (x + 3.5, y + 1, "left")}
            out += self.symbol(sh, "Mechanical:MountingHole", ref, "M3 NPTH", x, y, 0, f, self.path(sh),
                               in_bom=False, extra_props=[("Footprint", MH_FP), ("Datasheet", MH_DS),
                                                          ("Description", "M3 mounting hole, non-plated, no net "
                                                                          "(PCB feature, not a part)"),
                                                          ("LCSC Part #", NA), ("MPN", NA), ("Manufacturer", NA)])
        for ic, caps, x, y in sh.dnotes:
            text = self.decoupling_text(ic, caps)
            lines = text.split("\n")
            self.boxes.append(Box(x, y, x + max(len(l) for l in lines) * 1.0, y + len(lines) * 2.1, "note", ic))
            out += (f'\t(text {K.q(text)} (exclude_from_sim no) (at {x:.6g} {y:.6g} 0) '
                    f'{self.eff(1.27, "left top")} (uuid "{U(sh.name, "dn", ic)}"))\n')
        for text, x, y, size in sh.notes:
            out += (f'\t(text {K.q(text)} (exclude_from_sim no) (at {x:.6g} {y:.6g} 0) '
                    f'{self.eff(size, "left top", bold=size > 1.6)} (uuid "{U(sh.name, "t", text[:40], x, y)}"))\n')
        for lib in list(libs):
            pass
        return out, libs

    def decoupling_text(self, ic, caps):
        """'U101 decoupling (place at the pin):' + one line per cap: 'C101 1uF -> pin 2 VCCP'."""
        lib = lib_id_for(ic)
        names = {p[0]: p[1].replace("~{", "").replace("}", "") for p in K.pins(lib)}
        ptype = {p[0]: p[6] for p in K.pins(lib)}
        lines = [f"{ic} decoupling (place at the pin):"]
        at = SPEC.get("decoupling", {})
        for c in caps:
            if c in at and at[c].split(".")[0] == ic:
                pn = at[c].split(".")[1]
                lines.append(f"  {c} {BOM[c]['value']} -> pin {pn} {names.get(pn, '')}".rstrip())
                continue
            n1, n2 = PIN2NET.get(f"{c}.1"), PIN2NET.get(f"{c}.2")
            hits = []
            for net in (n1, n2):
                if net in (None, "GND"):
                    continue
                pins = sorted((p.split(".")[1] for p in SPEC["nets"][net]["pins"] if p.split(".")[0] == ic),
                              key=lambda s: int(s) if s.isdigit() else 0)
                # a rail also tied to logic inputs (EN, TEST, MR...): name only the supply pins it decouples
                sup = [pn for pn in pins if ptype.get(pn, "").startswith("power")]
                hits += [f"{pn} {names.get(pn, '')}".strip() for pn in (sup or pins)]
            if not hits:
                self.problems.append(f"decoupling note: {c} shares no net with {ic}")
            lines.append(f"  {c} {BOM[c]['value']} -> pin {' / '.join(hits)}")
        return "\n".join(lines)

    def overlaps(self, sh):
        bad = []
        bx = self.boxes
        for i in range(len(bx)):
            for k in range(i + 1, len(bx)):
                a, b = bx[i], bx[k]
                if a.owner == b.owner and a.owner not in ("lab", "pwr"):
                    continue
                if a.hits(b):
                    bad.append(f"{sh.name}: overlap {a.owner}/{a.what} <> {b.owner}/{b.what} "
                               f"@({a.x0:.1f},{a.y0:.1f})")
        return bad

    def lib_symbols(self, libs):
        libs = set(libs) | {"power:VCC", "power:GND", "power:VEE"}
        return "\t(lib_symbols\n" + "".join("\t\t" + K.emit(K.embedded(l), 3) + "\n" for l in sorted(libs)) + "\t)\n"

    def header(self, uuid, paper, title, page_comment):
        return (f'(kicad_sch (version {VERSION}) (generator "hpa4_gen_schematic") (generator_version "9.0")\n'
                f'\t(uuid "{uuid}")\n\t(paper "{paper}")\n'
                f'\t(title_block (title {K.q(title)}) (date "2026-12-14") (rev "B")\n'
                f'\t\t(company "ML-HPA4 USB DAC / 4x headphone amplifier")\n'
                f'\t\t(comment 1 "Generated by scripts/gen_schematic.py - do not edit")\n'
                f'\t\t(comment 2 {K.q(page_comment)}))\n')

    def assign_tps(self):
        """TP n = n-th entry of the spec's test_points list (G3-02); layout.py only places them."""
        free = list(enumerate(SPEC.get("test_points", []), 1))
        for sh in self.sheets + [self.root_extra]:
            for tp in sh.tps:
                hit = next((i for i, (n, net) in enumerate(free) if net == tp[1]), None)
                if hit is None:
                    self.problems.append(f"{sh.name}: test point on {tp[1]} is not (or no longer) in the spec list")
                    tp[0] = f"TP{900 + len(self.problems)}"
                    continue
                n, _ = free.pop(hit)
                tp[0] = f"TP{n}"
            sh.tps = [tuple(tp) for tp in sh.tps]
        for n, net in free:
            self.problems.append(f"spec test point TP{n} ({net}) not placed")

    def write(self):
        self.assign_tps()
        tp_problems = list(self.problems)
        self.scope()
        # pass 1: count labels per net (decides global vs local), pass 2: write
        self.counting = True
        for sh in self.sheets + [self.root_extra]:
            self.sheet_body(sh)
        self.counting = False
        self.problems, self.pwr_n, self.flg_n = tp_problems, 0, 0
        HW.mkdir(exist_ok=True)
        all_overlaps = []
        # sub-sheets
        for sh in self.sheets:
            body, libs = self.sheet_body(sh)
            all_overlaps += self.overlaps(sh)
            txt = self.header(sh.uuid, sh.paper, sh.title, f"Sheet: {sh.name}") + self.lib_symbols(libs) + body + ")\n"
            (HW / f"{sh.name}.kicad_sch").write_text(txt)
        # root
        r = self.root_extra
        body, libs = self.sheet_body(r)
        all_overlaps += self.overlaps(r)
        for i, sh in enumerate(self.sheets):
            x, y, w, h = sh.box
            body += (f'\t(sheet (at {x} {y}) (size {w} {h}) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no)\n'
                     f'\t\t(fields_autoplaced yes) (stroke (width 0.1524) (type solid)) (fill (color 0 0 0 0.0000))\n'
                     f'\t\t(uuid "{sh.uuid}")\n'
                     f'\t\t(property "Sheetname" {K.q(sh.name)} (at {x} {y - 0.7:.6g} 0) {self.eff(1.27, "left bottom")})\n'
                     f'\t\t(property "Sheetfile" {K.q(sh.name + ".kicad_sch")} (at {x} {y + h + 0.6:.6g} 0) '
                     f'{self.eff(1.27, "left top")})\n'
                     f'\t\t(instances (project {K.q(PROJECT)} (path "/{self.root_uuid}" (page "{sh.page}"))))\n\t)\n')
            if sh.desc:
                body += (f'\t(text {K.q(sh.desc)} (exclude_from_sim no) (at {x + 2.54} {y + 3.81} 0) '
                         f'{self.eff(1.27, "left top")} (uuid "{U("root", "desc", sh.name)}"))\n')
        txt = (self.header(self.root_uuid, r.paper, r.title, "Root sheet: block diagram") + self.lib_symbols(libs) + body
               + '\t(sheet_instances (path "/" (page "1")))\n)\n')
        (HW / f"{PROJECT}.kicad_sch").write_text(txt)
        return all_overlaps


def write_project():
    pro = HW / f"{PROJECT}.kicad_pro"
    data = {}
    if pro.exists():
        try:
            data = json.loads(pro.read_text())
        except json.JSONDecodeError:
            data = {}
    data.setdefault("meta", {"filename": f"{PROJECT}.kicad_pro", "version": 3})
    data["meta"]["filename"] = f"{PROJECT}.kicad_pro"
    sheets = [[U("root"), "Root"]] + [[sh.uuid, sh.name] for sh in SHEETS]
    data["sheets"] = sheets
    data.setdefault("text_variables", {})
    pro.write_text(json.dumps(data, indent=2) + "\n")
    # Project-local tables. This Mac has no global KiCad library tables (KiCad GUI never run), so the
    # stock libraries used are listed here too, via the KiCad-defined ${KICAD10_*_DIR} variables.
    sym = ["Device", "Diode", "power", "Connector", "Connector_Audio", "Mechanical"]
    fps = sorted({r["footprint"].split(":")[0] for r in BOM.values()} | {"TestPoint", "MountingHole"})
    lines = ['(sym_lib_table', '  (version 7)',
             '  (lib (name "lcsc")(type "KiCad")(uri "${KIPRJMOD}/libs/lcsc/lcsc.kicad_sym")(options "")'
             '(descr "easyeda2kicad symbols, pin numbers checked against datasheets"))']
    lines += [f'  (lib (name "{n}")(type "KiCad")(uri "${{KICAD10_SYMBOL_DIR}}/{n}.kicad_sym")(options "")(descr "KiCad stock"))'
              for n in sym]
    (HW / "sym-lib-table").write_text("\n".join(lines) + "\n)\n")
    lines = ['(fp_lib_table', '  (version 7)']
    for n in fps:
        if n == "lcsc":
            lines.append('  (lib (name "lcsc")(type "KiCad")(uri "${KIPRJMOD}/libs/lcsc/lcsc.pretty")(options "")'
                         '(descr "easyeda2kicad footprints"))')
        else:
            lines.append(f'  (lib (name "{n}")(type "KiCad")(uri "${{KICAD10_FOOTPRINT_DIR}}/{n}.pretty")(options "")'
                         '(descr "KiCad stock"))')
    (HW / "fp-lib-table").write_text("\n".join(lines) + "\n)\n")


# ================================================================== LAYOUT
from layout import build_sheets  # noqa: E402

SHEETS, ROOTSHEET = build_sheets(Sheet)


def main():
    w = Writer(SHEETS, ROOTSHEET)
    ov = w.write()
    write_project()
    for p in w.problems:
        print("PROBLEM:", p)
    for o in ov:
        print("OVERLAP:", o)
    placed = {p[0] for sh in SHEETS + [ROOTSHEET] for p in sh.parts}
    missing = sorted(set(BOM) - placed)
    extra = sorted(placed - set(BOM))
    if missing:
        print("PROBLEM: BOM refs not placed:", missing)
    if extra:
        print("PROBLEM: placed refs not in BOM:", extra)
    print(f"gen_schematic: {len(SHEETS)} sheets, {len(placed)} BOM parts placed, "
          f"{len(w.problems)} problems, {len(ov)} overlaps")
    return 1 if (w.problems or missing or extra) else 0


if __name__ == "__main__":
    sys.exit(main())
