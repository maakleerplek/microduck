"""Make the Gerber job file agree with the Gerber files, then check every layer declaration (issue #10).

usage: python3 gbrjob_check.py <gerber dir>

KiCad 9.0.4 writes inner copper layers into the job file as "Copper,L<layer id + 1>,Inr": with KiCad 9's layer
ids (F.Cu 0, B.Cu 2, In1.Cu 4, In2.Cu 6) that gives L5 and L7 instead of L2 and L3.  The Gerber files themselves
are right (%TF.FileFunction,Copper,L2,Inr*%).  KiCad 9.0.5 computes (id - B.Cu) / 2 + 1 instead
(pcbnew/exporters/gerber_jobfile_writer.cpp, tags 9.0.4 and 9.0.5).  This script copies the copper FileFunction
from each Gerber file's own header into the job file, so the result is right with either version, and stops with
an error if any declaration disagrees:
  - copper files are L1..LN exactly once, N = GeneralSpecs.LayerNumber, L1 = Top = F.Cu, LN = Bot = B.Cu;
  - the job file's copper order matches its MaterialStackup order (F.Cu, In1.Cu, In2.Cu, B.Cu);
  - the drill files span layers 1..N;
  - non-copper entries name the same side as their Gerber header.
"""
import glob, json, os, re, sys

d = sys.argv[1]
jobs = glob.glob(os.path.join(d, '*.gbrjob'))
assert len(jobs) == 1, 'expected one job file in %s' % d
job = json.load(open(jobs[0]))


def header(path, pat):
    m = re.search(pat, open(path, errors='replace').read(4000))
    return m.group(1) if m else None


n = job['GeneralSpecs']['LayerNumber']
fixed, copper = [], {}
for fa in job['FilesAttributes']:
    g = os.path.join(d, fa['Path'])
    ff = header(g, r'%TF\.FileFunction,([^*]*)\*%')
    assert ff, 'no FileFunction header in ' + fa['Path']
    if ff.startswith('Copper') or fa['FileFunction'].startswith('Copper'):
        if fa['FileFunction'] != ff:
            fixed.append('%s: %s -> %s' % (fa['Path'], fa['FileFunction'], ff))
            fa['FileFunction'] = ff
        copper[int(ff.split(',')[1][1:])] = (ff.split(',')[2], fa['Path'])
    else:
        side = lambda s: 'Top' if 'Top' in s else 'Bot' if 'Bot' in s else ''
        assert side(ff) == side(fa['FileFunction']), 'side differs for %s: %s / %s' % (fa['Path'], ff, fa['FileFunction'])

assert sorted(copper) == list(range(1, n + 1)), 'copper layers %s, LayerNumber %d' % (sorted(copper), n)
assert copper[1][0] == 'Top' and copper[n][0] == 'Bot' and all(copper[i][0] == 'Inr' for i in range(2, n))
names = ['F.Cu'] + ['In%d.Cu' % i for i in range(1, n - 1)] + ['B.Cu']
stack = [m['Name'] for m in job['MaterialStackup'] if m['Type'] == 'Copper']
assert stack == names, 'stackup copper order %s' % stack
for i, nm in enumerate(names, 1):
    assert copper[i][1].endswith('-%s.%s' % (nm.replace('.', '_'), copper[i][1].rsplit('.', 1)[1])), (i, copper[i][1])
for drl in glob.glob(os.path.join(d, '*.drl')):
    span = header(drl, r'TF\.FileFunction,\w+,(\d+,\d+),')
    assert span == '1,%d' % n, '%s spans %s' % (os.path.basename(drl), span)

if fixed:
    json.dump(job, open(jobs[0], 'w'), indent=2)
    open(jobs[0], 'a').write('\n')
thick = job['GeneralSpecs']['BoardThickness']
print('gbrjob: %d copper layers %s, %.2f mm%s' % (n, ' > '.join(names), thick,
      ''.join('\n  corrected ' + f for f in fixed)))
