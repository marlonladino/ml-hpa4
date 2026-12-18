#!/bin/sh
# Phase 4: regenerate hw/hpa4.kicad_pcb from the schematic + scripts/pcb_place.py, route it (scripts/route_pcb.sh:
# scripted critical routing, leftover rounds, GND stitching, zones, silkscreen, DRC with schematic parity), then
# the placement checks, the routing metrics and the renders.
# Exit non-zero if generation fails, the placement checks fail, the L4 rule of the metrics fails, check_routing.py
# fails, or the literal gate command `kicad-cli pcb drc --exit-code-violations --schematic-parity` does not exit 0.
# PLACEMENT_ONLY=1: stop after placement (old behaviour: DRC + checks + renders of the unrouted board).
set -e
cd "$(dirname "$0")/.."
KC="$HOME/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
KPY="$HOME/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3.9"
mkdir -p out/pcb/placement
if [ "${PLACEMENT_ONLY:-0}" = "1" ]; then
    sh scripts/regen_board.sh
    "$KC" pcb drc --schematic-parity --severity-all --format json -o out/pcb/drc.json hw/hpa4.kicad_pcb || true
    .venv/bin/python scripts/drc_summary.py out/pcb/drc.json
    rc=0
    "$KPY" scripts/check_placement.py || rc=$?
    sh scripts/render_pcb.sh
    exit $rc
fi
sh scripts/route_pcb.sh                 # regen_board.sh + routing + DRC (out/pcb/drc.json, drc.rpt)
rc=0
"$KPY" scripts/check_placement.py 2>&1 | grep -v -e wxApp -e Fontconfig | tail -1
"$KPY" scripts/check_placement.py >/dev/null 2>&1 || rc=$?
.venv/bin/python scripts/route_metrics.py > out/pcb/route/metrics.txt || rc=$?
tail -3 out/pcb/route/metrics.txt
"$KPY" scripts/check_routing.py hw/hpa4.kicad_pcb 2>&1 | grep -v -e wxApp -e Fontconfig > out/pcb/route/check_routing.txt || true
cat out/pcb/route/check_routing.txt
grep -q "^check_routing: PASS" out/pcb/route/check_routing.txt || rc=1
# the Gate 4 literal gate command (all severities; lib_footprint_mismatch is set to ignore in the project and
# replaced by check_routing.py's pad-level compare, see gen_pcb.py write_project)
"$KC" pcb drc --exit-code-violations --schematic-parity hw/hpa4.kicad_pcb -o out/pcb/drc_gate.rpt >/dev/null \
    && echo "DRC gate: exit 0 (0 violations, 0 unconnected, parity 0)" || { echo "DRC gate: violations - see out/pcb/drc_gate.rpt"; rc=1; }
sh scripts/render_routed.sh
exit $rc
