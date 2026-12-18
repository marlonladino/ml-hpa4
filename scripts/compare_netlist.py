#!/usr/bin/env python3
"""Compare the KiCad schematic netlist with design/netlist_spec.yaml and parts/bom_master.csv.

  1. kicad-cli sch export netlist (KiCad s-expression) -> out/schematic/hpa4.net
  2. connectivity: every spec net must exist with exactly the same set of REF.PAD (test-point pins
     removed) and the same name (hierarchical path prefix '/sheet/' stripped); every schematic net
     must be a spec net.
  3. no-connects, strict (Gate 3 G3-04): every spec no_connect pin that has a symbol pin carries a
     no-connect flag (netlist pintype '...+no_connect') and is alone on its net; no other pin is
     flagged or left unconnected. A spec no_connect pad without a symbol pin is accepted only if the
     pad exists in the assigned footprint.
  4. symbol pins vs footprint pads (G3-04b): for every component, every symbol pin number is a pad of
     its footprint, and every named pad without a symbol pin is a spec no_connect.
  5. fields: every BOM ref is placed once with Value, Footprint, 'LCSC Part #', MPN, Manufacturer (G3B-06a) and Datasheet
     equal to the BOM; no component has an empty Footprint, Datasheet, 'LCSC Part #' or MPN (G3-03).
  6. test points (G3-02): exactly the spec's test_points list (GND twice), TP n on the n-th entry.
Allowed (explained) additions, reported but not counted as differences:
  - test points TP* (Connector:TestPoint, excluded from BOM): SMD pad, GND ones a THT wire loop;
  - mounting holes H* (non-plated MountingHole_3.2mm_M3, no pins, excluded from BOM);
  - spec no_connect pads that exist only in the footprint (no symbol pin), e.g. jack SN.
Exit 0 only when there are zero unexplained differences.
"""
import collections
import csv
import pathlib
import re
import subprocess
import sys

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import kisexpr as K  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "out/schematic"
TP_FP = "TestPoint:TestPoint_Pad_D1.5mm"
TP_GND_FP = "TestPoint:TestPoint_Loop_D2.50mm_Drill1.0mm"
MH_FP = "MountingHole:MountingHole_3.2mm_M3"
KICAD_FP = pathlib.Path.home() / "Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
LCSC_FP = ROOT / "hw/libs/lcsc/lcsc.pretty"


def fp_pads(fp):
    """Named pads of footprint 'Lib:Name' (None if the file is missing)."""
    lib, name = fp.split(":", 1)
    path = (LCSC_FP if lib == "lcsc" else KICAD_FP / f"{lib}.pretty") / f"{name}.kicad_mod"
    if not path.exists():
        return None
    names = set(re.findall(r'\(pad\s+"?([^"\s()]*)"?\s+(?:smd|thru_hole|connect|np_thru_hole)', path.read_text()))
    names.discard("")
    return names


def val(node, key):
    n = K.first(node, key)
    return str(n[1]) if n and len(n) > 1 else None


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    net_file = OUT / "hpa4.net"
    r = subprocess.run([str(K.KICAD_CLI), "sch", "export", "netlist", "--format", "kicadsexpr", "-o", str(net_file),
                        str(ROOT / "hw/hpa4.kicad_sch")], capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout, r.stderr)
        return 2
    tree = K.parse(net_file.read_text())
    diffs, explained = [], []

    # ---------------- components
    comps = {}
    for c in K.find(K.first(tree, "components"), "comp"):
        ref = val(c, "ref")
        fields = {str(f[1][1]): (str(f[2]) if len(f) > 2 else "") for f in K.find(K.first(c, "fields") or [], "field")}
        props = {str(p[1][1]): (str(p[2][1]) if len(p) > 2 else "") for p in K.find(c, "property")}
        if ref in comps:
            diffs.append(f"duplicate reference {ref}")
        comps[ref] = dict(value=val(c, "value"), footprint=val(c, "footprint") or "", fields=fields, props=props,
                          datasheet=val(c, "datasheet") or "")

    bom = {}
    for row in csv.DictReader((ROOT / "parts/bom_master.csv").open()):
        for ref in row["ref"].split():
            bom[ref] = row
    for ref, row in bom.items():
        c = comps.get(ref)
        if not c:
            diffs.append(f"BOM part {ref} not in schematic")
            continue
        checks = [("Value", c["value"], row["value"]), ("Footprint", c["footprint"], row["footprint"]),
                  ("LCSC Part #", c["fields"].get("LCSC Part #"), row["lcsc"]),
                  ("MPN", c["fields"].get("MPN"), row["mpn"]),
                  ("Manufacturer", c["fields"].get("Manufacturer"), row["mfr"]),
                  ("Datasheet", c["datasheet"] or c["fields"].get("Datasheet"), row["datasheet_url"])]
        for name, got, want in checks:
            if got != want:
                diffs.append(f"{ref} field {name}: schematic '{got}' != BOM '{want}'")
        if "exclude_from_bom" in c["props"]:
            diffs.append(f"{ref} is excluded from BOM")
    for ref, c in comps.items():
        got = {"Footprint": c["footprint"], "Datasheet": c["datasheet"] or c["fields"].get("Datasheet", ""),
               "LCSC Part #": c["fields"].get("LCSC Part #", ""), "MPN": c["fields"].get("MPN", "")}
        empty = [k for k, v in got.items() if not (v or "").strip()]
        if empty:
            diffs.append(f"{ref}: empty field(s) {empty} (G3-03)")
    tps, holes = [], []
    for ref, c in comps.items():
        if ref in bom:
            continue
        if ref.startswith("TP"):
            tps.append(ref)
            if c["footprint"] not in (TP_FP, TP_GND_FP):
                diffs.append(f"{ref}: footprint {c['footprint']} is not {TP_FP} / {TP_GND_FP}")
            if "exclude_from_bom" not in c["props"]:
                diffs.append(f"{ref}: test point not excluded from BOM")
        elif ref.startswith("H"):
            holes.append(ref)
            if c["footprint"] != MH_FP:
                diffs.append(f"{ref}: footprint {c['footprint']} != {MH_FP}")
            if "exclude_from_bom" not in c["props"]:
                diffs.append(f"{ref}: mounting hole not excluded from BOM")
        else:
            diffs.append(f"{ref}: placed part not in BOM and not an allowed addition")

    # ---------------- nets
    spec = yaml.safe_load((ROOT / "design/netlist_spec.yaml").open())
    spec_nets = {n: set(d["pins"]) for n, d in spec["nets"].items()}
    nc = set()
    for e in spec["no_connect"]:
        nc |= set(e.get("pins", [e.get("pin")]))
    pin2spec = {p: n for n, ps in spec_nets.items() for p in ps}

    sch_nets = {}
    tp_net = {}
    unconnected = set()
    seen_pins = set()
    flagged = set()          # pins with a no-connect flag
    comp_pins = collections.defaultdict(set)
    for n in K.find(K.first(tree, "nets"), "net"):
        name = val(n, "name")
        pins = set()
        for nd in K.find(n, "node"):
            p = f"{val(nd, 'ref')}.{val(nd, 'pin')}"
            if p in seen_pins:
                diffs.append(f"pin {p} in two nets")
            seen_pins.add(p)
            comp_pins[val(nd, "ref")].add(val(nd, "pin"))
            if (val(nd, "pintype") or "").endswith("+no_connect"):
                flagged.add(p)
            if p.startswith("TP"):
                tp_net[p.split(".")[0]] = name
            else:
                pins.add(p)
        if name.startswith("unconnected-") or (name.startswith("Net-(") and len(pins) == 1):
            unconnected |= pins
            continue
        if not pins:
            diffs.append(f"net {name} has only test points")
            continue
        sch_nets[name] = pins

    matched = set()
    for name, pins in sch_nets.items():
        base = name.rsplit("/", 1)[-1]
        cands = {pin2spec.get(p) for p in pins}
        if None in cands:
            diffs.append(f"net {name}: pins not in any spec net: {sorted(p for p in pins if p not in pin2spec)}")
            cands.discard(None)
        if len(cands) != 1:
            diffs.append(f"net {name} merges spec nets {sorted(cands)}")
            continue
        sn = cands.pop()
        if pins != spec_nets[sn]:
            diffs.append(f"net {sn}: missing {sorted(spec_nets[sn] - pins)} extra {sorted(pins - spec_nets[sn])}")
        if base != sn:
            diffs.append(f"net {sn}: schematic name '{name}'")
        if sn in matched:
            diffs.append(f"spec net {sn} split into several schematic nets")
        matched.add(sn)
    for sn in sorted(set(spec_nets) - matched):
        diffs.append(f"spec net {sn} not found in schematic")

    # no-connects (strict, G3-04)
    footprint_only = []
    pads_of = {ref: fp_pads(c["footprint"]) for ref, c in comps.items() if c["footprint"]}
    for p in sorted(nc):
        ref, pad = p.split(".", 1)
        if p in seen_pins:
            if p not in unconnected:
                diffs.append(f"no_connect pin {p} is connected")
            if p not in flagged:
                diffs.append(f"no_connect pin {p} has no no-connect flag")
        elif ref not in comps:
            diffs.append(f"no_connect pin {p}: part missing")
        elif pads_of.get(ref) is None or pad not in pads_of[ref]:
            diffs.append(f"no_connect pin {p}: no symbol pin and no such pad in footprint {comps[ref]['footprint']}")
        else:
            footprint_only.append(p)  # pad exists in the footprint only (no symbol pin): verified
    for p in sorted(unconnected - nc):
        diffs.append(f"pin {p} unconnected in schematic but not a spec no_connect")
    for p in sorted(flagged - nc):
        diffs.append(f"pin {p} has a no-connect flag but is not a spec no_connect")

    # symbol pins vs footprint pads (G3-04b)
    n_checked = 0
    for ref, c in comps.items():
        pads = pads_of.get(ref)
        if pads is None:
            diffs.append(f"{ref}: footprint file {c['footprint']} not found")
            continue
        n_checked += 1
        sym = comp_pins.get(ref, set())
        if sym - pads:
            diffs.append(f"{ref}: symbol pins {sorted(sym - pads)} are not pads of {c['footprint']}")
        for pad in sorted(pads - sym):
            if f"{ref}.{pad}" not in nc and not ref.startswith("H"):
                diffs.append(f"{ref}: footprint pad {pad} has no symbol pin and is not a spec no_connect")

    # test points (G3-02): exactly the spec list, TP n on entry n
    spec_tps = spec.get("test_points", [])
    for ref in sorted(tps, key=lambda r: int(r[2:])):
        net = tp_net.get(ref)
        base = net.rsplit("/", 1)[-1] if net else None
        i = int(ref[2:])
        want = spec_tps[i - 1] if 1 <= i <= len(spec_tps) else None
        if base != want:
            diffs.append(f"{ref} on net '{net}', spec test_points entry {i} is '{want}'")
        if (comps[ref]["footprint"] == TP_GND_FP) != (base == "GND"):
            diffs.append(f"{ref}: footprint {comps[ref]['footprint']} (GND test points use {TP_GND_FP})")
    got = collections.Counter(tp_net[r].rsplit("/", 1)[-1] for r in tp_net)
    if got != collections.Counter(spec_tps):
        diffs.append(f"test points differ from spec: missing {dict(collections.Counter(spec_tps) - got)}, "
                     f"extra {dict(got - collections.Counter(spec_tps))}")
    if footprint_only:
        explained.append(f"{len(footprint_only)} spec no_connect pads have no symbol pin (footprint-only, left "
                         f"unconnected as specified): {', '.join(footprint_only)}")
    explained.append(f"{len(tps)} test points (excluded from BOM): " + ", ".join(
        f"{r}={tp_net.get(r, '?').rsplit('/', 1)[-1]}" for r in sorted(tps, key=lambda r: int(r[2:]))))
    explained.append(f"{len(holes)} mounting holes ({', '.join(sorted(holes))}): {MH_FP}, non-plated, no net")
    explained.append(f"{len(nc) - len(footprint_only)} spec no_connect pins flagged and unconnected; "
                     f"symbol pins checked against footprint pads for {n_checked} components")

    print(f"compare_netlist: {len(comps)} components ({len(bom)} BOM parts), {len(sch_nets)} nets vs "
          f"{len(spec_nets)} spec nets, {len(nc)} spec no_connect pins")
    print("Explained differences (allowed additions):")
    for e in explained:
        print("  -", e)
    if diffs:
        print(f"UNEXPLAINED DIFFERENCES: {len(diffs)}")
        for d in diffs:
            print("  !", d)
        return 1
    print("zero unexplained differences -> PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
