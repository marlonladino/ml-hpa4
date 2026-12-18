#!/bin/sh
# Routed-board renders into out/pcb/routed/: 3D top/bottom/angled, and one 2D plot per copper layer (with the
# outline) so plane integrity (L2 GND, L3 bands + GND fill), slivers and islands can be inspected; plus top/bottom
# silkscreen plots. SVG from kicad-cli, PNG via macOS Quick Look (cropped to the board).
set -e
cd "$(dirname "$0")/.."
KC="$HOME/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
O=out/pcb/routed
B=hw/hpa4.kicad_pcb
mkdir -p "$O"
"$KC" pcb render -o "$O/top.png" --side top -w 3000 -h 1900 --quality high --background opaque "$B"
"$KC" pcb render -o "$O/bottom.png" --side bottom -w 3000 -h 1900 --quality high --background opaque "$B"
"$KC" pcb render -o "$O/angled_front.png" -w 2400 -h 1600 --quality high --background opaque --perspective \
    --rotate '-60,0,-20' --zoom 1.1 "$B"
svg() {   # name layers [extra args]
    n=$1; l=$2; shift 2
    "$KC" pcb export svg -o "$O/$n.svg" --mode-single --exclude-drawing-sheet --page-size-mode 2 -l "$l,Edge.Cuts" "$@" "$B" >/dev/null
}
svg L1_F.Cu F.Cu
svg L2_In1.Cu In1.Cu
svg L3_In2.Cu In2.Cu
svg L4_B.Cu B.Cu --mirror
svg silk_top F.Silkscreen,F.Mask
svg silk_bottom B.Silkscreen,B.Mask --mirror
if command -v qlmanage >/dev/null 2>&1; then
    for f in L1_F.Cu L2_In1.Cu L3_In2.Cu L4_B.Cu silk_top silk_bottom; do
        qlmanage -t -s 3000 -o "$O" "$O/$f.svg" >/dev/null 2>&1 && mv "$O/$f.svg.png" "$O/$f.png" \
            && .venv/bin/python -c "import sys; from PIL import Image, ImageOps; im = Image.open(sys.argv[1]).convert('RGB'); im.crop(ImageOps.invert(im).getbbox()).save(sys.argv[1])" "$O/$f.png" \
            || echo "PNG conversion of $f failed (SVG is fine)"
    done
fi
echo "renders in $O"
