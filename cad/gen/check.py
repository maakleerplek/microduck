"""Interference / clearance check of the placed PCBs against the robot (SolidCraft). usage: check.py <variant>"""
import json, os, sys, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fit
v = sys.argv[1]
B = fit.B
SC = fit.SC
subprocess.run([SC, 'eval', v + '_fit.sc', '--json-out', '_fit_eval.json', '--quiet'], cwd=B, capture_output=True)
d = json.load(open(os.path.join(B, '_fit_eval.json')))
def bb(b):
    x = b['bbox']
    return (x['min'], x['max']) if isinstance(x, dict) else (x[0], x[1])
bodies = {b['name']: bb(b) for b in d['bodies']}
solid = {b['name'] for b in d['bodies'] if b.get('kind', 'solid') != 'mesh' and b.get('closed', True)}
# the boards: every body inside the two board envelopes that is not a robot part
def inside(n, lo, hi, m=0.5):
    a, c = bodies[n]
    return all(a[i] >= lo[i] - m and c[i] <= hi[i] + m for i in range(3))
sub = {n: bodies[n] for n in bodies if n.endswith('_PCB')}
print({k: [[round(x, 1) for x in p] for p in v2] for k, v2 in sub.items()})
robot0 = json.load(open(os.path.join(B, 'kryakva_eval.json')))['bodies'] if v == 'hd1910' else []
# xl330: the robot is meshes plus the one editable solid, the battery support
robot = {b['name'] for b in robot0} if robot0 else ({n for n in bodies if n not in solid} | {'power_support'})
# parts of the clone that the two boards replace: not obstacles
REPLACED = {'radxa_zero_3w_simplified', 'zero clamp', 'camera_8m_219_simplified', 'uc01_simple', 'max98357a_module_simplified',
            'tof_vl53l8cx_board_simplified', 'mic_ics43434_round_simplified', 'imu_lsm6dsv16x_module_simplified',
            'power_board_simplified'}
robot -= REPLACED
for label, pcbname, grow in (('body', 'microduck_body_PCB', (10, 4, 2)), ('head', 'microduck_head_PCB', (8, 2, 2))):
    if pcbname not in bodies:
        continue
    a, c = bodies[pcbname]
    lo = [a[i] - grow[i] for i in range(3)]; hi = [c[i] + grow[i] for i in range(3)]
    parts = [n for n in bodies if n not in robot and n not in REPLACED and inside(n, lo, hi)]
    near = [n for n in robot if n in solid and all(bodies[n][0][i] <= hi[i] + 3 and bodies[n][1][i] >= lo[i] - 3 for i in range(3))]
    print('==', label, len(parts), 'board bodies; nearby robot bodies:', near)
    if not near:
        continue
    cmd = [{"command": "inspect.clearance", "params": {"bodies": parts, "against": near, "clearance": 1.0}}]
    json.dump({"commands": cmd}, open(os.path.join(B, '_c.json'), 'w'))
    if os.path.exists(os.path.join(B, '_c_res.json')):
        os.remove(os.path.join(B, '_c_res.json'))          # never report a stale result
    pr = subprocess.run([SC, 'run', '_c.json', '--in', v + '_fit.sc', '--results', '--json-out', '_c_res.json', '--quiet']
                        + (['--validation', 'off'] if v == 'xl330' else []), cwd=B, capture_output=True, text=True)
    if not os.path.exists(os.path.join(B, '_c_res.json')):
        print('  check did not run:', pr.stderr[-300:]); continue
    r = json.load(open(os.path.join(B, '_c_res.json')))
    r = r[0] if isinstance(r, list) else r
    if 'error' in r:
        print('  check failed:', json.dumps(r['error'])[:300]); continue
    for o in r.get('overlaps', []):
        print('  OVERLAP %-42s x %-28s %.1f mm3 at %s' % (o['a'][:42], o['b'][:28], o['volume_mm3'], [round(x, 1) for x in o.get('center', [])]))
    for o in sorted(r.get('near', []), key=lambda o: o['distance_mm'])[:14]:
        print('  near    %-42s - %-28s %.2f mm' % (o['a'][:42], o['b'][:28], o['distance_mm']))
    print('  pairs checked', r.get('pairs_checked'), 'unchecked', r.get('unchecked_count'))
