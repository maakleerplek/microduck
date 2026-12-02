#!/bin/sh
# Regenerate everything: schematics -> placement -> autoroute -> checks -> fab outputs.
set -e
cd "$(dirname "$0")"
KP=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
for N in body head; do
  python3 $N.py
  $KP ${N}_pcb.py 2>&1 | grep -v wxApp
  $KP route.py ../$N/microduck_$N.kicad_pcb 20 ${N}_pcb 2>&1 | grep -E "^routed" || true
  ./export.sh $N
done
