#!/bin/sh
# Regenerate the schematic, run ERC + netlist comparison, export PDF/SVG. Exit non-zero on any failure.
set -e
cd "$(dirname "$0")/.."
KC="$HOME/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
.venv/bin/python scripts/lcsc_pin_types.py
.venv/bin/python scripts/gen_schematic.py
mkdir -p out/schematic/svg
"$KC" sch erc --exit-code-violations --severity-all -o out/schematic/erc.rpt hw/hpa4.kicad_sch
.venv/bin/python scripts/compare_netlist.py
"$KC" sch export pdf -o out/schematic/hpa4_schematic.pdf hw/hpa4.kicad_sch
rm -f out/schematic/svg/*.svg
"$KC" sch export svg -o out/schematic/svg hw/hpa4.kicad_sch
