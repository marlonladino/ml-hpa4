#!/bin/sh
# Phase 4 routing: placed board (scripts/regen_board.sh) -> scripted critical routing (route_plan.py stages
# usb, xtal, i2s, fanout, audio) -> zones (route_pcb.py apply) -> leftover rounds (KiCad ratsnest from DRC ->
# grid router, route_plan.py leftover) -> silkscreen + fill (route_pcb.py finish) -> DRC with schematic parity.
# Usage: sh scripts/route_pcb.sh [first_plan_stage]
#   LEFTOVER_ROUNDS=n   number of ratsnest rounds (default 4)
#   USE_FREEROUTING=1   route the leftovers with Freerouting 2.1.0 instead (DSN/SES round trip). Tried on
#                       2026-12-14: it left > 200 connections open after 14 passes, see docs/reviews/routing_notes.md
set -e
cd "$(dirname "$0")/.."
KC="$HOME/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
KPY="$HOME/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3.9"
JAVA="$HOME/Applications/temurin-jdk21/jdk-21.0.13.1+2/Contents/Home/bin/java"
FR="$HOME/Applications/freerouting-2.1.0/freerouting-2.1.0.jar"
R=out/pcb/route
quiet() { grep -v -e wxApp -e Fontconfig || true; }
# pcbnew rewrites the project file of the board it saves (drops the schematic sheet list): put the generated one back
keep_pro() { cp $R/hpa4.kicad_pro.keep hw/hpa4.kicad_pro; }
drc() {
    "$KC" pcb drc --schematic-parity --severity-all --format json -o out/pcb/drc.json hw/hpa4.kicad_pcb >/dev/null || true
}
sh scripts/regen_board.sh
.venv/bin/python scripts/route_plan.py ${1:-}
"$KPY" scripts/route_pcb.py apply $R/route.json $R/placed.kicad_pcb hw/hpa4.kicad_pcb 2>&1 | quiet; keep_pro
if [ "${USE_FREEROUTING:-0}" = "1" ]; then
    "$KPY" scripts/route_pcb.py dsn hw/hpa4.kicad_pcb $R/hpa4.dsn 2>&1 | quiet
    .venv/bin/python scripts/dsn_prep.py $R/hpa4.dsn $R/hpa4_fr.dsn
    "$JAVA" -Djava.awt.headless=true -jar "$FR" -de $R/hpa4_fr.dsn -do $R/hpa4.ses -mp ${FR_PASSES:-20} -mt 1 \
        > $R/freerouting.log 2>&1 || { tail -20 $R/freerouting.log; exit 1; }
    "$KPY" scripts/route_pcb.py ses hw/hpa4.kicad_pcb $R/hpa4.ses hw/hpa4.kicad_pcb 2>&1 | quiet; keep_pro
elif [ "${NO_AUTOROUTE:-0}" != "1" ]; then
    i=0
    while [ $i -lt ${LEFTOVER_ROUNDS:-4} ]; do
        drc
        n=$(.venv/bin/python -c "import json; print(len(json.load(open('out/pcb/drc.json'))['unconnected_items']))")
        echo "leftover round $((i + 1)): $n unconnected"
        [ "$n" = "0" ] && break
        LEFTOVER_APPEND=1 .venv/bin/python scripts/route_plan.py leftover > $R/leftover.log 2>&1 || { tail -20 $R/leftover.log; exit 1; }
        grep -e "^leftover" -e FAIL $R/leftover.log || true
        "$KPY" scripts/route_pcb.py apply $R/route.json $R/placed.kicad_pcb hw/hpa4.kicad_pcb 2>&1 | quiet; keep_pro
        i=$((i + 1))
    done
fi
# GND stitching last (route_plan.py stitch loads every stage from its cache, adds the vias, rewrites route.json)
# (output to a file first: a crash of the stage must stop the build, not vanish in the grep)
.venv/bin/python scripts/route_plan.py stitch > $R/stitch.log 2>&1 || { tail -20 $R/stitch.log; exit 1; }
grep -e "^stitch" -e FAIL -e "WARNING power" $R/stitch.log || true
"$KPY" scripts/route_pcb.py apply $R/route.json $R/placed.kicad_pcb hw/hpa4.kicad_pcb 2>&1 | quiet; keep_pro
"$KPY" scripts/route_pcb.py finish hw/hpa4.kicad_pcb 2>&1 | quiet; keep_pro
"$KPY" scripts/route_pcb.py frag hw/hpa4.kicad_pcb 2>&1 | quiet; keep_pro
drc
"$KC" pcb drc --schematic-parity --severity-all -o out/pcb/drc.rpt hw/hpa4.kicad_pcb >/dev/null || true
.venv/bin/python scripts/drc_summary.py out/pcb/drc.json
