#!/bin/sh
# Inputs for blender_render.py and sweep.py, in cad/build/bl. Run from anywhere, after fit.py for both variants.
#   scene.json            part and board placements (blender_prep.py)
#   head.glb, body.glb    the boards from KiCad, with copper, mask and silkscreen
#   hd1910.obj            the kryakva assembly tessellated by SolidCraft (only rebuilt when missing or older than kryakva.sc)
#   ps_<variant>.stl      the modified battery supports
# Environment: KICAD_CLI (default: the macOS KiCad 9 app), SOLIDCRAFT_CLI / cad/gen/local.json as for fit.py.
set -e
GEN=$(cd "$(dirname "$0")" && pwd)
HW=$GEN/../../hardware
BL=$GEN/../build/bl
K=${KICAD_CLI:-/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli}
SC=$(cd "$GEN" && python3 -c 'import fit; print(fit.SC)')
mkdir -p "$BL"
cd "$GEN" && python3 blender_prep.py
for b in head body; do
  "$K" pcb export glb --subst-models --include-tracks --include-pads --include-zones --include-silkscreen --include-soldermask \
      -o "$BL/$b.glb" "$HW/$b/microduck_$b.kicad_pcb" >/dev/null 2>&1 ||
    echo "  kicad-cli reported problems for $b (it does when 3D models are missing from the library)"
  [ "$BL/$b.glb" -nt "$HW/$b/microduck_$b.kicad_pcb" ] || { echo "no $b.glb written"; exit 1; }
done
cd "$GEN/../build"
if [ ! -f bl/hd1910.obj ] || [ kryakva.sc -nt bl/hd1910.obj ]; then
  "$SC" run --in kryakva.sc --out bl/hd1910.obj --quiet
fi
for v in xl330 hd1910; do
  "$SC" run --in "$GEN/../$v/power_support_pcb.step" --out "bl/ps_$v.stl" --quiet
done
echo "blender inputs in $BL"
