#!/bin/sh
# Fabrication outputs for one board: export.sh body|head
set -e
N=$1
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
D="$(cd "$(dirname "$0")/.." && pwd)/$N"
P=microduck_$N
G="$(cd "$(dirname "$0")" && pwd)"
cd "$D"
rm -rf fab && mkdir -p fab/gerbers
$K sch erc --severity-all --format report -o fab/erc.rpt $P.kicad_sch >/dev/null 2>&1 || true
$K pcb drc --severity-all --schematic-parity --format report -o fab/drc.rpt $P.kicad_pcb >/dev/null 2>&1 || true
$K sch export pdf -o fab/${P}_schematic.pdf $P.kicad_sch >/dev/null 2>&1
$K pcb export gerbers -o fab/gerbers/ -l F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts $P.kicad_pcb >/dev/null 2>&1
$K pcb export drill -o fab/gerbers/ --format excellon --excellon-separate-th --generate-map --map-format gerberx2 $P.kicad_pcb >/dev/null 2>&1
# job file: copy the copper layer numbers from the Gerber headers (KiCad 9.0.4 bug) and check all declarations
python3 "$G/gbrjob_check.py" fab/gerbers
$K pcb export pos -o fab/${P}_pos.csv --format csv --units mm --side both --exclude-dnp $P.kicad_pcb >/dev/null 2>&1
$K pcb export step -o fab/$P.step --subst-models --force $P.kicad_pcb >/dev/null 2>&1 || echo "STEP export failed"
$K pcb export pdf -o fab/${P}_assembly_top.pdf -l F.Fab,F.SilkS,Edge.Cuts --include-border-title $P.kicad_pcb >/dev/null 2>&1
$K pcb export pdf -o fab/${P}_assembly_bottom.pdf -l B.Fab,B.SilkS,Edge.Cuts --mirror --include-border-title $P.kicad_pcb >/dev/null 2>&1
python3 - "$D/$P.net.json" "fab/${P}_bom.csv" <<'PY'
import json, sys, csv, collections
d = json.load(open(sys.argv[1]))
g = collections.OrderedDict()
for p in d['parts']:
    if p['ref'][0] == 'H' and p['ref'][1:].isdigit() or p['ref'].startswith('TP'):
        continue
    g.setdefault((p['value'], p['fp'], p.get('lcsc', ''), p.get('dnp', False)), []).append(p)
w = csv.writer(open(sys.argv[2], 'w'))
w.writerow(['Qty', 'References', 'Value', 'Footprint', 'LCSC', 'DNP', 'Note'])
for (v, fp, lcsc, dnp), ps in g.items():
    w.writerow([len(ps), ' '.join(p['ref'] for p in ps), v, fp.split(':')[1], lcsc, 'DNP' if dnp else '',
                '; '.join(sorted({p['note'] for p in ps if p.get('note')}))])
PY
(cd fab && zip -qr ${P}_gerbers.zip gerbers)
echo "== $N: $(grep -c . fab/${P}_bom.csv) BOM lines"; grep -E "Found|violations|unconnected|parity" fab/drc.rpt | head -5; ls fab
