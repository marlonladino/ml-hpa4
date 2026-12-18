#!/bin/sh
# Regenerate the placed (unrouted) board from the schematic + scripts/pcb_place.py and dump its geometry for the
# scripted router. Used by scripts/build_pcb.sh and while iterating on the routing.
set -e
cd "$(dirname "$0")/.."
KC="$HOME/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
KPY="$HOME/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3.9"
"$KC" sch export netlist --format kicadsexpr -o out/pcb/hpa4.net hw/hpa4.kicad_sch >/dev/null
.venv/bin/python scripts/pcb_inputs.py
"$KPY" scripts/gen_pcb.py out/pcb/hpa4.net 2>&1 | grep -v -e wxApp -e Fontconfig
mkdir -p out/pcb/route
cp hw/hpa4.kicad_pcb out/pcb/route/placed.kicad_pcb
# the project file (net classes, board rules) and custom rules must travel with the board copy: pcbnew writes the
# project of the board it loaded next to the saved board
cp hw/hpa4.kicad_pro out/pcb/route/placed.kicad_pro
cp hw/hpa4.kicad_pro out/pcb/route/hpa4.kicad_pro.keep   # restored after every pcbnew save (route_pcb.sh)
cp hw/hpa4.kicad_dru out/pcb/route/placed.kicad_dru
"$KPY" scripts/pcb_geom.py hw/hpa4.kicad_pcb out/pcb/route/geom.json 2>&1 | grep -v -e wxApp -e Fontconfig
