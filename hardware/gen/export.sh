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
    g.setdefault((p['value'], p['fp'], p.get('lcsc', ''), p.get('dnp', False), p.get('mfr', ''), p.get('mpn', ''),
                  p.get('opt', '')), []).append(p)
w = csv.writer(open(sys.argv[2], 'w'))
w.writerow(['Qty', 'References', 'Value', 'Footprint', 'Manufacturer', 'MPN', 'LCSC', 'DNP', 'Option', 'Note'])
for (v, fp, lcsc, dnp, mfr, mpn, opt), ps in g.items():
    w.writerow([len(ps), ' '.join(p['ref'] for p in ps), v, fp.split(':')[1], mfr, mpn, lcsc, 'DNP' if dnp else '', opt,
                '; '.join(sorted({p['note'] for p in ps if p.get('note')}))])
PY
# assembly variants (issue #8): one BOM and one placement file per variant, both from the same net.json, so a part
# that is DNP in the BOM is also missing from the placement file. Optional parts carry an 'Option' group.
python3 - "$D/$P.net.json" fab "$P" <<'PY'
import json, sys, csv, os
d, fab, P = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3]
for var, groups in d.get('variants', {}).items():
    out = os.path.join(fab, 'variant_' + var)
    os.makedirs(out, exist_ok=True)
    off = {p['ref'] for p in d['parts'] if p.get('dnp') or (p.get('opt') and p['opt'] not in groups)}
    rows = list(csv.reader(open(os.path.join(fab, P + '_bom.csv'))))
    w = csv.writer(open(os.path.join(out, '%s_%s_bom.csv' % (P, var)), 'w'))
    w.writerow(rows[0])
    for r in rows[1:]:
        refs = r[1].split()
        for dnp in (False, True):
            sel = [x for x in refs if (x in off) == dnp]
            if sel:
                w.writerow([len(sel), ' '.join(sel)] + r[2:7] + ['DNP' if dnp else ''] + r[8:])
    pos = list(csv.reader(open(os.path.join(fab, P + '_pos.csv'))))
    w = csv.writer(open(os.path.join(out, '%s_%s_pos.csv' % (P, var)), 'w'))
    w.writerow(pos[0])
    w.writerows(r for r in pos[1:] if r[0] not in off)
    print('variant %s: %d parts not fitted' % (var, len(off)))
PY
(cd fab && zip -qr ${P}_gerbers.zip gerbers)
echo "== $N: $(grep -c . fab/${P}_bom.csv) BOM lines"; grep -E "Found|violations|unconnected|parity" fab/drc.rpt | head -5; ls fab
