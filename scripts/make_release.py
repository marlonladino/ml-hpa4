"""ML-HPA4 Phase 7: assemble and check the release package in out/.  Run:  .venv/bin/python scripts/make_release.py

It does not regenerate anything: run `bash scripts/export_fab.sh` (board), `.venv/bin/python mech/enclosure.py` and
`.venv/bin/python mech/fit_check.py` (enclosure) first. It then
  1. checks that the inputs are consistent, all by content (final audit F-07):
     - board SHA = out/fab/board_sha256.txt, so the fab outputs belong to this board;
     - mech/out/manifest.json (written by enclosure.py) matches the current enclosure sources and board STEP;
     - the input stamp in mech/fit_check.md matches the current sources, exports and board STEP, and the result is PASS;
     - fab_check, rotation_verify, drc_final and check_routing_final report PASS;
     - the released schematic PDFs have the same text as a fresh export of hw/hpa4.kicad_sch;
     - every file out/README.md and out/fab/ORDER_NOTES.md names exists;
  2. only if every check passed: copies the printable parts, the assembly STEP, the renders and fit_check.md to out/mech/,
  3. writes out/mech/print_estimate.md (filament per unit from the STL volumes) and out/mech_cost.json,
  4. writes out/SHA256SUMS for every release file, subfolders included (out/fab/work excluded).
Exit 1 on any failed check; nothing in out/ is changed then.
"""
import hashlib
import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT, FAB, MECH = ROOT / "out", ROOT / "out" / "fab", ROOT / "mech"
sys.path.insert(0, str(MECH))
import board_model as bm  # noqa: E402

KICAD_CLI = Path.home() / "Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
GENERATED = {"mech/print_estimate.md", "mech_cost.json", "SHA256SUMS"}   # written by this script
fails = []


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def check(ok, msg):
    print(("PASS " if ok else "FAIL ") + msg)
    if not ok:
        fails.append(msg)


def stl_volume_mm3(p):
    """Signed-tetrahedron volume of a closed STL (binary or ASCII)."""
    data = p.read_bytes()
    tris = []
    n = struct.unpack("<I", data[80:84])[0] if len(data) >= 84 else 0
    if len(data) == 84 + 50 * n:                                  # binary
        for i in range(n):
            v = struct.unpack("<12f", data[84 + 50 * i: 84 + 50 * i + 48])
            tris.append((v[3:6], v[6:9], v[9:12]))
    else:                                                          # ASCII
        pts = [tuple(map(float, ln.split()[1:4])) for ln in data.decode().splitlines() if ln.strip().startswith("vertex")]
        tris = [pts[i:i + 3] for i in range(0, len(pts), 3)]
    vol = 0.0
    for a, b, c in tris:
        vol += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6
    return abs(vol)


def pdf_text(p):
    """Per-page text with date-like lines removed (the title block carries the export date)."""
    import pymupdf as fitz
    date = re.compile(r"\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{2,4}|Date")
    with fitz.open(p) as doc:
        return [[ln for ln in pg.get_text().splitlines() if not date.search(ln)] for pg in doc]


def stamp_diff(recorded):
    """Paths whose current content hash differs from the recorded one (or that vanished)."""
    out = []
    for rel, h in recorded.items():
        f = ROOT / rel
        if not f.exists() or bm.content_stamp([rel])[rel] != h:
            out.append(rel)
    return out


# ---------------------------------------------------------------- 1. consistency (all by content)
board = ROOT / "hw" / "hpa4.kicad_pcb"
rec = (FAB / "board_sha256.txt").read_text().split()[0]
check(sha(board) == rec, f"board SHA {sha(board)[:8]} = out/fab/board_sha256.txt {rec[:8]} (fab outputs belong to this board)")

man = MECH / "out" / "manifest.json"
if man.exists():
    srcs = json.loads(man.read_text())["sources"]
    stale = stamp_diff(srcs)
    check(set(srcs) == set(bm.STAMP_SOURCES) and not stale,
          "enclosure exports built from the current sources and board STEP (mech/out/manifest.json)"
          + (f" (changed since: {', '.join(stale)})" if stale else ""))
else:
    check(False, "mech/out/manifest.json present (re-run mech/enclosure.py)")

fit = MECH / "fit_check.md"
ft = fit.read_text()
check("**Result: PASS**" in ft, "mech/fit_check.md Result: PASS")
m = re.search(r"<!-- inputs (\{.*?\}) -->", ft)
if m:
    stamp = json.loads(m.group(1))
    exports_now = set(bm.export_files())
    stale = stamp_diff(stamp)
    extra = sorted(exports_now - set(stamp))
    check(not stale and not extra, f"fit_check.md input stamp matches the current content of {len(stamp)} files"
          + (f" (changed: {', '.join(stale + extra)})" if stale or extra else ""))
else:
    check(False, "fit_check.md carries an input stamp (re-run mech/fit_check.py)")

fc = json.loads((FAB / "fab_check.json").read_text())
check(fc.get("fails") == [] and "**Result: PASS**" in (FAB / "fab_check.md").read_text(), "out/fab/fab_check PASS (no fails)")
rv = json.loads((FAB / "rotation_verify.json").read_text())
check(len(rv) > 0 and all(r.get("status") == "ok" for r in rv), f"out/fab/rotation_verify: {len(rv)} footprint/part pairs ok")
drc = json.loads((FAB / "drc_final.json").read_text())
nviol = len(drc.get("violations", [])) + len(drc.get("unconnected_items", [])) + len(drc.get("schematic_parity", []))
check(nviol == 0, f"out/fab/drc_final.json: {nviol} violations / unconnected / parity")
cr = (FAB / "check_routing_final.txt").read_text().strip().splitlines()
check(bool(cr) and cr[-1].strip() == "check_routing: PASS", "out/fab/check_routing_final.txt: check_routing PASS")

with tempfile.TemporaryDirectory() as td:
    fresh = Path(td) / "sch.pdf"
    r = subprocess.run([str(KICAD_CLI), "sch", "export", "pdf", "-o", str(fresh), str(ROOT / "hw" / "hpa4.kicad_sch")],
                       capture_output=True, text=True)
    if r.returncode != 0 or not fresh.exists():
        check(False, f"fresh schematic PDF export ({r.stderr.strip()[:120]})")
    else:
        ref = pdf_text(fresh)
        for rel in ("fab/hpa4_revB_schematic.pdf", "schematic/hpa4_schematic.pdf"):
            same = pdf_text(OUT / rel) == ref
            check(same, f"out/{rel} has the same text as a fresh export of the current schematic ({len(ref)} pages)")

named = sorted(set(re.findall(r"`((?:fab|mech|schematic)/[^`*]+?\.[A-Za-z0-9]+)`", (OUT / "README.md").read_text())))
gone = [n for n in named if n not in GENERATED and not ((OUT / n).exists() or (ROOT / n).exists()
                                                      or (n.startswith("mech/") and (MECH / "out" / n[5:]).exists()))]
check(named and not gone, f"out/README.md names {len(named)} files, all present" + (f" (missing: {', '.join(gone)})" if gone else ""))
refs = sorted(set(re.findall(r"`([a-z0-9_]+\.(?:md|csv|zip|step|pdf|json))`", (FAB / "ORDER_NOTES.md").read_text())))
gone = [r for r in refs if not any((d / r).exists() for d in (FAB, OUT, ROOT / "parts", ROOT / "docs"))]
check(not gone, f"out/fab/ORDER_NOTES.md: {len(refs)} referenced files present" + (f" (missing: {', '.join(gone)})" if gone else ""))

if fails:
    print(f"make_release: FAILED ({len(fails)} checks); out/ left unchanged")
    sys.exit(1)

# ---------------------------------------------------------------- 2. copy enclosure files (only after every check passed)
dst = OUT / "mech"
if dst.exists():
    shutil.rmtree(dst)
dst.mkdir(parents=True)
for p in sorted((MECH / "out").iterdir()):
    if p.suffix in (".stl", ".3mf", ".step", ".png") or p.name == "manifest.json":
        shutil.copy2(p, dst / p.name)
shutil.copy2(fit, dst / "fit_check.md")

# ---------------------------------------------------------------- 3. print estimate
PETG_DENSITY = 1.27          # g/cm3, typical PETG datasheet value
PETG_USD_PER_KG = 25.0       # ASSUMPTION: typical 1 kg spool price; replace with yours
SOLID_FRACTION = 0.85        # ASSUMPTION: 4 perimeters + 5 top/bottom + 30 % gyroid (mech/README print settings) on 2.5 mm walls
QTY = {"tray": 1, "lid": 1, "front_plate": 1, "rear_plate": 1, "knob": 4, "jack_spacer": 4}
rows, total_g = [], 0.0
for part, q in QTY.items():
    v = stl_volume_mm3(MECH / "out" / f"{part}.stl") / 1000.0    # cm3
    g = v * PETG_DENSITY * SOLID_FRACTION * q
    total_g += g
    rows.append((part, q, v, g))
# hardware per unit (mech/README BOM); prices are ASSUMPTIONS (typical small-pack prices), not quotes
HW = [("M3 x 5.7 heat-set insert", 10, 0.08), ("M3 x 6 pan head + washer", 4, 0.06), ("M3 x 8 button head", 6, 0.06),
      ("rubber bumper 10-12 x 3", 4, 0.10), ("Ø3 PMMA rod (5.8 mm)", 1, 0.10)]
hw_usd = sum(q * p for _, q, p in HW)
filament_usd = total_g / 1000 * PETG_USD_PER_KG
lines = ["# Enclosure print and hardware estimate (scripts/make_release.py)", "",
         f"Filament from the exported STL volumes × {PETG_DENSITY} g/cm³ (PETG) × {SOLID_FRACTION} solid fraction (**assumption**, "
         "the mech/README print settings on 2.5 mm walls). The real figure comes from your slicer.", "",
         "| Part | Qty / unit | Solid volume (cm³ each) | Filament (g, all) |", "|---|---|---|---|"]
lines += [f"| {p} | {q} | {v:.1f} | {g:.0f} |" for p, q, v, g in rows]
lines += [f"| **total per unit** | | | **{total_g:.0f} g ≈ {filament_usd:.2f} USD** at {PETG_USD_PER_KG:.0f} USD/kg (**assumption**) |", "",
          "| Hardware per unit (mech/README BOM) | Qty | USD each (**assumption**) |", "|---|---|---|"]
lines += [f"| {n} | {q} | {p:.2f} |" for n, q, p in HW]
lines += [f"| **total** | | **{hw_usd:.2f}** |", "",
          "Not included: the optional M7 pot nuts (see `docs/reviews/n15_pot_nut.md`), printer time, failed prints."]
(dst / "print_estimate.md").write_text("\n".join(lines) + "\n")
mc = {"filament_g_per_unit": round(total_g), "filament_usd_per_unit": round(filament_usd, 2), "hardware_usd_per_unit": round(hw_usd, 2),
      "assumptions": {"petg_usd_per_kg": PETG_USD_PER_KG, "solid_fraction": SOLID_FRACTION, "hardware_prices": "typical small-pack"}}
(OUT / "mech_cost.json").write_text(json.dumps(mc, indent=1) + "\n")
print(f"print estimate: {total_g:.0f} g PETG/unit, hardware {hw_usd:.2f} USD/unit")

# ---------------------------------------------------------------- 4. checksums
rel = [p for p in sorted(FAB.rglob("*")) if p.is_file() and "work" not in p.relative_to(FAB).parts] + [p for p in sorted(dst.iterdir()) if p.is_file()] + \
      [OUT / "schematic" / "hpa4_schematic.pdf", OUT / "README.md", OUT / "mech_cost.json"]
missing = [str(p.relative_to(ROOT)) for p in rel if not p.exists()]
check(not missing, f"release files present ({', '.join(missing) or 'all'})")
assert not (rel and any("work" in p.relative_to(OUT).parts for p in rel))
(OUT / "SHA256SUMS").write_text("".join(f"{sha(p)}  {p.relative_to(OUT)}\n" for p in rel if p.exists()))
print(f"wrote out/SHA256SUMS ({sum(p.exists() for p in rel)} files)")

print("make_release:", "FAILED" if fails else "PASS")
sys.exit(1 if fails else 0)
