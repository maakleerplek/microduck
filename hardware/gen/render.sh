#!/bin/sh
# usage: render.sh board.kicad_pcb out_prefix
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
$K pcb export svg --mode-single --page-size-mode 2 --exclude-drawing-sheet -l F.Cu,F.SilkS,F.CrtYd,Edge.Cuts -o $2_top.svg $1 >/dev/null 2>&1
$K pcb export svg --mode-single --page-size-mode 2 --exclude-drawing-sheet -l B.Cu,B.SilkS,B.CrtYd,Edge.Cuts -o $2_bot.svg $1 >/dev/null 2>&1
rsvg-convert -h ${3:-1600} -b white $2_top.svg -o $2_top.png; rsvg-convert -h ${3:-1600} -b white $2_bot.svg -o $2_bot.png
