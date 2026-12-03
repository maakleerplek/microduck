#!/bin/sh
# Re-run every mechanical check and regenerate every picture from the current board files, in one go.
#
# usage: cad/gen/run_all.sh [--quick] [--no-render]
#   --quick      coarser joint sweep (5 steps per joint instead of 7-9; minutes instead of about an hour)
#   --no-render  skip the Blender renders (the copper pictures are still made)
#
# Needs: SolidCraft CLI and the upstream CAD sources (cad/gen/local.json or SOLIDCRAFT_CLI / MICRODUCK_CAD_SRC),
# KiCad 9 (KICAD_CLI), rsvg-convert, Blender 4.1 (BLENDER), Python 3 with numpy, scipy and Pillow.
# Results: cad/results/*.txt (small text files, kept in git so changes show up in a diff), docs/img/*.
set -e
GEN=$(cd "$(dirname "$0")" && pwd)
ROOT=$GEN/../..
QUICK=; RENDER=1
for a in "$@"; do
  case $a in --quick) QUICK=--quick ;; --no-render) RENDER= ;; *) echo "unknown option $a"; exit 2 ;; esac
done
BLENDER=${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}
RES=$GEN/../results
mkdir -p "$RES"
cd "$GEN"

echo "== fit the boards, modify the battery supports"
python3 trunk_base_xl330.py >/dev/null      # XL330: longer cable slot in the trunk base (user decision)
python3 fit.py xl330 >/dev/null
python3 fit.py hd1910 >/dev/null
echo "== board vs robot (SolidCraft, solids)"
python3 check.py xl330 > "$RES/check_xl330.txt"
python3 check.py hd1910 > "$RES/check_hd1910.txt"
echo "== plugs, cables, leads, solder (SolidCraft, solids)"
python3 plugs.py xl330 >/dev/null
python3 plugs.py hd1910 >/dev/null
echo "== mesh inputs"
./blender_inputs.sh
echo "== passages, face openings, component heights, head shell trim"
python3 openings.py xl330 >/dev/null
python3 openings.py hd1910 >/dev/null
python3 face.py >/dev/null
python3 heights.py >/dev/null
python3 head_trim.py >/dev/null
echo "== joint sweep (meshes)"
python3 sweep.py xl330 $QUICK >/dev/null
python3 sweep.py hd1910 $QUICK >/dev/null

echo "== copper pictures"
mkdir -p "$GEN/../build/copper"
for b in body head; do
  sh "$ROOT/hardware/gen/render.sh" "$ROOT/hardware/$b/microduck_$b.kicad_pcb" "$GEN/../build/copper/$b" 1200
  cp "$GEN/../build/copper/${b}_top.png" "$ROOT/docs/img/${b}_copper.png"
done

if [ -n "$RENDER" ]; then
  echo "== Blender renders"
  for v in xl330 hd1910 boards; do
    "$BLENDER" -b --python blender_render.py -- $v > "$GEN/../build/blender_$v.log" 2>&1 || { tail -20 "$GEN/../build/blender_$v.log"; exit 1; }
  done
fi
echo "done: results in cad/results, pictures in docs/img"
