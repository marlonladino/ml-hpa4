#!/bin/sh
# Placement-checkpoint renders into out/pcb/placement/ (3D top/bottom/angled + 2D plot with refdes and zones).
set -e
cd "$(dirname "$0")/.."
KC="$HOME/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
O=out/pcb/placement
mkdir -p "$O"
B=hw/hpa4.kicad_pcb
"$KC" pcb render -o "$O/top.png" --side top -w 2400 -h 1600 --quality high --background opaque "$B"
"$KC" pcb render -o "$O/bottom.png" --side bottom -w 2400 -h 1600 --quality high --background opaque "$B"
# angled view from the front-left, above: shows the jacks/toggles on top and the pots below the board
"$KC" pcb render -o "$O/angled_front.png" -w 2400 -h 1600 --quality high --background opaque --perspective \
    --rotate '-60,0,-20' --zoom 1.1 "$B"
"$KC" pcb render -o "$O/front_edge.png" --side front -w 2400 -h 900 --quality high --background opaque --zoom 1.6 "$B"
# close-up of groups 1-2 from the front: pot on its 1.0 mm spacer below the board, jack pins beside the pot frame
"$KC" pcb render -o "$O/pot_spacer_front.png" --side front -w 3600 -h 1300 --quality high --background opaque --zoom 6 --pan '3,0,0' "$B"
# 2D plot: fab (refdes), courtyards, pads, outline, zone annotations
"$KC" pcb export svg -o "$O/placement_2d.svg" --mode-single --exclude-drawing-sheet --page-size-mode 2 \
    -l F.Silkscreen,F.Courtyard,F.Cu,Edge.Cuts,User.Comments "$B"
"$KC" pcb export svg -o "$O/placement_2d_bottom.svg" --mode-single --exclude-drawing-sheet --page-size-mode 2 --mirror \
    -l B.Silkscreen,B.Courtyard,B.Cu,Edge.Cuts,User.Comments "$B"
# PNG previews (macOS Quick Look renders the SVG onto a square canvas; crop to the board aspect 150 x 94)
if command -v qlmanage >/dev/null 2>&1; then
    for f in placement_2d placement_2d_bottom; do
        qlmanage -t -s 3000 -o "$O" "$O/$f.svg" >/dev/null 2>&1 && mv "$O/$f.svg.png" "$O/$f.png" \
            && .venv/bin/python -c "import sys; from PIL import Image, ImageOps; im = Image.open(sys.argv[1]).convert('RGB'); im.crop(ImageOps.invert(im).getbbox()).save(sys.argv[1])" "$O/$f.png" || echo "PNG conversion of $f failed (SVG is fine)"
    done
fi
