#!/usr/bin/env bash
# Rebuild the 3D models and renders for the review page from ../tile/tile.kicad_pcb.
set -euo pipefail
cd "$(dirname "$0")"
PCB=../tile/tile.kicad_pcb
kicad-cli pcb export glb --subst-models --include-tracks --include-pads --include-zones \
  --include-silkscreen --include-soldermask -f -o tile.glb "$PCB"
kicad-cli pcb export glb --subst-models --include-silkscreen --include-soldermask -f -o tile_lite.glb "$PCB"
for s in top bottom; do
  kicad-cli pcb render --side $s -w 1600 -h 2000 -o ../renders/tile_$s.png "$PCB"
  python3 -c "from PIL import Image; im=Image.open('../renders/tile_$s.png').convert('RGB'); im.thumbnail((1000,1250)); im.save('tile_$s.jpg', quality=85)"
done
gzip -9kf tile.glb tile_lite.glb index.html mold.html
# mold model: (cd ../../mechanical/molds && python3 tile_mold.py && python3 review_glb.py)
