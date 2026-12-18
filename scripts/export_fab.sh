#!/bin/bash
# ML-HPA4 Phase 5: every fabrication output from hw/hpa4.kicad_pcb into out/fab/. Foreground, stops on the first error.
#
#   bash scripts/export_fab.sh > out/fab_export.log   (≈ 1.5 min; network only for a cold EasyEDA cache in out/fab/work/easyeda)
# Stock/prices are refreshed separately (network): .venv/bin/python scripts/stock_check.py [--apply]
#
# Gerbers/drill follow JLCPCB's KiCad guide (https://jlcpcb.com/help/article/how-to-generate-gerber-and-drill-files-in-kicad-8):
#   layers F/In1/In2/B.Cu, F/B.Paste, F/B.Silkscreen, F/B.Mask, Edge.Cuts; Protel extensions; subtract soldermask from
#   silkscreen; vias tented (board setting); Excellon, absolute origin, mm, decimal, alternate oval-hole mode, PTH and
#   NPTH in separate files, drill map. Zones are plotted as filled and saved (they are part of the Gate 4 board; the
#   final DRC below confirms the fill is current).
# JLC order-number marker: JLC dropped order numbers in May 2026 and asks NOT to put "JLCJLCJLCJLC" on silk
#   (https://jlcpcb.com/help/article/How-to-mark-on-PCB). Since 2026-12-15 route_silk.py no longer places it; the
#   plot-copy step below is kept as a guard: it strips the marker if it ever reappears (and then proves every other
#   layer byte-identical), and with no marker present the copy equals the board.
# The board file is never written: its SHA-256 is compared before and after.
set -euo pipefail
cd "$(dirname "$0")/.."
KC="$HOME/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
KPY="$HOME/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3.9"
PY=.venv/bin/python
B=hw/hpa4.kicad_pcb
O=out/fab
W=$O/work
NAME=hpa4_revB
LAYERS=F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts

step() { echo; echo "=== $*"; }
kpy() {   # run a script in KiCad's Python; its wx/fontconfig noise goes to a log, shown on failure
    if ! "$KPY" "$@" 2>"$W/kpy.err"; then cat "$W/kpy.err"; echo "FAILED: $*"; exit 1; fi
}
gerbers() {   # board outdir
    "$KC" pcb export gerbers -o "$2" -l "$LAYERS" --subtract-soldermask "$1" >/dev/null
}

SHA0=$(shasum -a 256 "$B" | cut -d' ' -f1)
step "clean $O (keeps the EasyEDA pad cache, the hand-written ORDER_NOTES.md and the live stock_check.md)"
mkdir -p "$W"
find "$O" -mindepth 1 -maxdepth 1 ! -name work ! -name ORDER_NOTES.md ! -name stock_check.md -exec rm -rf {} +
find "$W" -mindepth 1 -maxdepth 1 ! -name easyeda -exec rm -rf {} +

step "board facts (read-only dump)"
kpy scripts/fab_board_dump.py "$B" "$W/board.json"

step "plot copy without the JLC order-number marker"
mkdir -p "$W/plot"
cp hw/hpa4.kicad_pro hw/hpa4.kicad_dru "$W/plot/"
"$PY" - "$B" "$W/plot/hpa4.kicad_pcb" <<'EOF'
import re, sys
s = open(sys.argv[1]).read()
pat = re.compile(r'\n\t\(gr_text "JLCJLCJLCJLC"\n.*?\n\t\)(?=\n)', re.S)
blocks = pat.findall(s)
assert len(blocks) <= 1 and all(b.count("(gr_text") == 1 and '(layer "B.SilkS")' in b for b in blocks), blocks
s2 = pat.sub("", s)
assert "JLCJLCJLCJLC" not in s2 and len(s) - len(s2) == sum(map(len, blocks))
open(sys.argv[2], "w").write(s2)
print(f"order-number marker blocks removed: {len(blocks)} (expected 0 since 2026-12-15)")
EOF

step "Gerbers + Excellon"
mkdir -p "$O/gerbers" "$O/drill_map" "$W/orig_gerbers"
gerbers "$W/plot/hpa4.kicad_pcb" "$O/gerbers"
"$KC" pcb export drill -o "$O/gerbers/" --format excellon --drill-origin absolute --excellon-units mm \
    --excellon-zeros-format decimal --excellon-oval-format alternate --excellon-separate-th \
    --generate-map --map-format pdf "$W/plot/hpa4.kicad_pcb" >/dev/null
mv "$O"/gerbers/*-drl_map.pdf "$O/drill_map/"
mv "$O"/gerbers/*.gbrjob "$W/"
gerbers "$B" "$W/orig_gerbers"
for f in "$O"/gerbers/*.g*; do
    n=$(basename "$f")
    a=$(grep -v -e '^%TF\.' -e '^G04' "$f" | shasum | cut -d' ' -f1)
    b=$(grep -v -e '^%TF\.' -e '^G04' "$W/orig_gerbers/$n" | shasum | cut -d' ' -f1)
    if [ "$n" = "hpa4-B_Silkscreen.gbo" ] && grep -q "JLCJLCJLCJLC" "$B"; then
        [ "$a" != "$b" ] || { echo "B.Silkscreen unchanged: marker not removed?"; exit 1; }
    else
        [ "$a" = "$b" ] || { echo "FAILED: $n differs from the plot of the original board"; exit 1; }
    fi
done
grep -q "JLCJLCJLCJLC" "$B" && echo "all layers except B.Silkscreen identical to the original board's plot" \
    || echo "board has no order-number marker: every layer identical to the original board's plot"
ls "$O/gerbers"
(cd "$O/gerbers" && zip -q -X "../${NAME}_gerbers.zip" ./*)
unzip -l "$O/${NAME}_gerbers.zip"

step "JLC rotation check against each part's EasyEDA footprint"
"$PY" scripts/jlc_rotation_verify.py | tail -1

step "JLC BOM / CPL / hand-assembly list"
"$KC" pcb export pos -o "$W/pos_kicad.csv" --side both --format csv --units mm --use-drill-file-origin "$B" >/dev/null
"$PY" scripts/make_jlc_assembly.py "$W/pos_kicad.csv"

step "cost estimate (live prices from parts/stock_check.json; run scripts/stock_check.py first to refresh)"
"$PY" scripts/cost_estimate.py | sed -n '/total, Economic/p'

step "pot spacer board (1.0 mm FR4, no copper)"
mkdir -p "$W/spacer" "$O/spacer_gerbers"
"$PY" scripts/spacer_spec.py
kpy scripts/make_spacer_pcb.py "$W/spacer.json" "$W/spacer/hpa4_pot_spacer.kicad_pcb"
"$KC" pcb export gerbers -o "$O/spacer_gerbers" -l F.Cu,B.Cu,F.Mask,B.Mask,Edge.Cuts "$W/spacer/hpa4_pot_spacer.kicad_pcb" >/dev/null
"$KC" pcb export drill -o "$O/spacer_gerbers/" --format excellon --drill-origin absolute --excellon-units mm \
    --excellon-zeros-format decimal --excellon-oval-format alternate --excellon-separate-th "$W/spacer/hpa4_pot_spacer.kicad_pcb" >/dev/null
rm -f "$O"/spacer_gerbers/*.gbrjob
# empty copper layers stay in (a 2-layer order with no copper: JLC's tooling expects copper files); the empty PTH file goes
grep -q '^X' "$O"/spacer_gerbers/*-PTH.drl || rm -f "$O"/spacer_gerbers/*-PTH.drl
(cd "$O/spacer_gerbers" && zip -q -X "../hpa4_pot_spacer_gerbers.zip" ./*)
grep -c '^X' "$O"/spacer_gerbers/*NPTH.drl | sed 's/^/spacer NPTH hits: /'

step "schematic PDF, STEP, renders"
"$KC" sch export pdf -o "$O/${NAME}_schematic.pdf" hw/hpa4.kicad_sch >/dev/null
# kicad-cli exits non-zero when a 3D model is missing. Since Gate 6 every footprint has a STEP model; only the 4 pot
# spacers are VRML-only (hw/libs/hpa4_3d). Anything else fails.
"$KC" pcb export step -f --drill-origin --subst-models -o "$O/${NAME}.step" "$B" > "$W/step.log" 2>&1 || true
[ -s "$O/${NAME}.step" ] || { cat "$W/step.log"; echo "FAILED: no STEP"; exit 1; }
missing=$(sed -n 's/^Could not add 3D model for \(.*\)\.$/\1/p' "$W/step.log" | sort | tr '\n' ' ')
# Gate 6 G6-05: every footprint now has a STEP model (scripts/gen_pcb.py MODEL_BY_FP, applied by apply_3d_models.py).
[ -z "$missing" ] || { cat "$W/step.log"; echo "FAILED: missing 3D models: $missing"; exit 1; }
[ "$(grep -c 'Cannot use VRML' "$W/step.log")" = 4 ] || { cat "$W/step.log"; echo "FAILED: VRML-only models changed"; exit 1; }
echo "STEP written; models missing (known): $missing+ 4 VRML-only pot spacers"
mkdir -p "$O/renders"
"$KC" pcb render -o "$O/renders/top.png" --side top -w 3000 -h 1900 --quality high --background opaque "$B" >/dev/null
"$KC" pcb render -o "$O/renders/bottom.png" --side bottom -w 3000 -h 1900 --quality high --background opaque "$B" >/dev/null
"$KC" pcb render -o "$O/renders/angled_front.png" -w 2400 -h 1600 --quality high --background opaque --perspective \
    --rotate '-60,0,-20' --zoom 1.1 "$B" >/dev/null
"$KC" pcb render -o "$O/renders/angled_rear.png" -w 2400 -h 1600 --quality high --background opaque --perspective \
    --rotate '-60,0,160' --zoom 1.1 "$B" >/dev/null

step "checks on the Gerbers / drill files (N18)"
"$PY" scripts/check_fab.py

step "final literal DRC and check_routing on $B"
"$KC" pcb drc --exit-code-violations --schematic-parity --format json -o "$O/drc_final.json" "$B"
"$KPY" scripts/check_routing.py "$B" 2>&1 | grep -v -e wxApp -e Fontconfig -e 'traits' | sed "s|$PWD/||g" > "$O/check_routing_final.txt" || true
tail -3 "$O/check_routing_final.txt"
grep -q "^check_routing: PASS" "$O/check_routing_final.txt" || { echo "FAILED: check_routing"; exit 1; }

SHA1=$(shasum -a 256 "$B" | cut -d' ' -f1)
[ "$SHA0" = "$SHA1" ] || { echo "FAILED: $B changed during the export"; exit 1; }
echo "$SHA1  $B" > "$O/board_sha256.txt"
step "export_fab: PASS (board SHA-256 $SHA1 unchanged)"
