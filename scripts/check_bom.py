#!/usr/bin/env python3
"""Gate-2 checks for parts/bom_master.csv and design/netlist_spec.yaml. Exit 0 = PASS.

BOM (R8.1/R8.2):
  - every line has an lcsc number (C<digits>), mpn, footprint; no 'UNVERIFIED' anywhere
  - stock >= STOCK_FACTOR x (qty per board x UNITS)
  - every Extended part has a justification in notes
  - every footprint exists (KiCad stock library or hw/libs/lcsc/lcsc.pretty)
  - passives are 0603 or larger (no 0402)
  - checked_utc is present
Netlist:
  - every BOM ref is in the netlist and vice versa
  - every named footprint pad of every part is used exactly once (net or no_connect)
  - no pin names a pad its footprint does not have; every net has >= 2 pins
  - for parts with an lcsc symbol: every symbol pin number is a pad of the footprint
Project library hygiene (G3B-03), warnings only:
  - every symbol in hw/libs/lcsc/lcsc.kicad_sym is placed in the schematic (lib_id census of hw/*.kicad_sch)
  - every footprint in hw/libs/lcsc/lcsc.pretty is used by a BOM line
  - every lcsc symbol's default Footprint field names an existing footprint
"""
import csv
import pathlib
import re
import sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
KICAD_FP = pathlib.Path.home() / "Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
LCSC_FP = ROOT / "hw/libs/lcsc/lcsc.pretty"
LCSC_SYM = ROOT / "hw/libs/lcsc/lcsc.kicad_sym"
UNITS, STOCK_FACTOR = 5, 5

errors, warnings = [], []


def err(m):
    errors.append(m)


def fp_path(fp):
    lib, name = fp.split(":", 1)
    base = LCSC_FP if lib == "lcsc" else KICAD_FP / f"{lib}.pretty"
    return base / f"{name}.kicad_mod"


def fp_pads(path):
    """Named pads of a footprint (both the KiCad 6-8 one-line and KiCad 9+ multi-line formats)."""
    names = set(re.findall(r'\(pad\s+"?([^"\s()]*)"?\s+(?:smd|thru_hole|connect)', path.read_text()))
    names.discard("")
    return names


def sym_pins():
    t = LCSC_SYM.read_text()
    out = {}
    for b in re.split(r'\n  \(symbol "', t)[1:]:
        out[b.split('"')[0]] = set(re.findall(r'\(number\s+"([^"]*)"', b))
    return out


def lib_hygiene(bom_fps):
    """Warn on lcsc library entries no placed part uses (rejected parts left behind are a footprint trap)."""
    placed = set()
    for sch in (ROOT / "hw").glob("*.kicad_sch"):
        placed |= set(re.findall(r'\(lib_id "lcsc:([^"]+)"', sch.read_text()))
    if not placed:
        warnings.append("lcsc library census skipped: no schematic sheets in hw/")
        return
    lib = LCSC_SYM.read_text()
    for b in re.split(r'\n  \(symbol "', lib)[1:]:
        name = b.split('"')[0]
        if name not in placed:
            warnings.append(f"lcsc symbol {name} is not placed in the schematic: remove it from {LCSC_SYM.name}")
        m = re.search(r'"Footprint"\s*"([^"]*)"', b)
        if m and m[1] and not fp_path(m[1]).exists():
            warnings.append(f"lcsc symbol {name}: default Footprint {m[1]} does not exist")
    used = {fp.split(":", 1)[1] for fp in bom_fps if fp.startswith("lcsc:")}
    for f in sorted(LCSC_FP.glob("*.kicad_mod")):
        if f.stem not in used:
            warnings.append(f"lcsc footprint {f.stem} is not used by any BOM line: remove it from {LCSC_FP.name}")


def expand(refspec):
    out = []
    for part in str(refspec).replace(" ", "").split(","):
        m = re.fullmatch(r"([A-Z]+)(\d+)-(?:[A-Z]+)?(\d+)", part)
        if m:
            out += [f"{m[1]}{i}" for i in range(int(m[2]), int(m[3]) + 1)]
        elif part:
            out.append(part)
    return out


def main():
    rows = list(csv.DictReader((ROOT / "parts/bom_master.csv").open()))
    ref_fp, ref_mpn = {}, {}
    extended = 0
    for r in rows:
        tag = f"BOM {r['ref']}"
        if "UNVERIFIED" in " ".join(r.values()).upper():
            err(f"{tag}: UNVERIFIED")
        if not re.fullmatch(r"C\d+", r["lcsc"] or ""):
            err(f"{tag}: bad lcsc '{r['lcsc']}'")
        for k in ("mpn", "footprint", "checked_utc", "datasheet_url"):
            if not r[k]:
                err(f"{tag}: empty {k}")
        need = STOCK_FACTOR * int(r["qty"]) * UNITS
        if int(r["stock"]) < need:
            err(f"{tag}: stock {r['stock']} < {need} ({STOCK_FACTOR}x {r['qty']}/board x {UNITS})")
        elif int(r["stock"]) < 2 * need:
            warnings.append(f"{tag}: stock {r['stock']} is under 2x the requirement ({need}); re-check before ordering")
        if r["jlc_type"] == "Extended":
            extended += 1
            if len(r["notes"]) < 5:
                err(f"{tag}: Extended part without justification")
        if "0402" in r["package"] + r["footprint"]:
            err(f"{tag}: 0402 not allowed (R8.2)")
        p = fp_path(r["footprint"])
        if not p.exists():
            err(f"{tag}: footprint missing {p}")
        for ref in r["ref"].split():
            if ref in ref_fp:
                err(f"duplicate ref {ref}")
            ref_fp[ref], ref_mpn[ref] = r["footprint"], r["mpn"]

    spec = yaml.safe_load((ROOT / "design/netlist_spec.yaml").open())
    used = {}

    def use(pin, where):
        if not re.fullmatch(r"[A-Z]+\d+\.[A-Za-z0-9+\-]+", pin):
            err(f"{where}: malformed pin '{pin}'")
            return
        used.setdefault(pin, []).append(where)

    for net, d in spec["nets"].items():
        pins = d["pins"]
        if len(pins) < 2:
            err(f"net {net}: fewer than 2 pins")
        for p in pins:
            use(p, net)
    for nc in spec.get("no_connect", []):
        for p in nc.get("pins", [nc.get("pin")]):
            use(p, "no_connect")

    for pin, where in used.items():
        if len(where) > 1:
            err(f"{pin} used {len(where)}x: {where}")
    net_refs = {p.split(".")[0] for p in used}
    for ref in sorted(set(ref_fp) - net_refs):
        err(f"{ref} in BOM but not in netlist")
    for ref in sorted(net_refs - set(ref_fp)):
        err(f"{ref} in netlist but not in BOM")

    pads_cache, syms = {}, sym_pins()
    for ref, fp in ref_fp.items():
        p = fp_path(fp)
        if not p.exists():
            continue
        pads = pads_cache.setdefault(fp, fp_pads(p))
        mine = {u.split(".", 1)[1] for u in used if u.split(".")[0] == ref}
        for pad in sorted(pads - mine):
            err(f"{ref}.{pad} ({fp}) not assigned to any net or no_connect")
        for pad in sorted(mine - pads):
            err(f"{ref}.{pad}: footprint {fp} has no such pad")
        if ref[0] == "U":
            s = syms.get(ref_mpn[ref])
            if s is None:
                err(f"{ref}: no lcsc symbol named {ref_mpn[ref]}")
            elif s - pads:
                err(f"{ref}: symbol pins {sorted(s - pads)} not in footprint {fp}")

    lib_hygiene(set(ref_fp.values()))
    n_parts = len(ref_fp)
    print(f"BOM lines {len(rows)}, placed parts {n_parts}, Extended lines {extended}, nets {len(spec['nets'])}, "
          f"pins used {len(used)}")
    for w in warnings:
        print("WARN ", w)
    for e in errors:
        print("ERROR", e)
    print("RESULT:", "PASS" if not errors else f"FAIL ({len(errors)} errors)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
