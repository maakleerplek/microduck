"""Render the fitted robot with SolidCraft: overall view, body-board close-up, head-board close-up.
usage: views.py xl330|hd1910"""
import json, os, sys, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fit
v = sys.argv[1]
B, SC = fit.B, fit.SC
OUT = os.path.join(fit.B, 'views')
os.makedirs(OUT, exist_ok=True)
REPLACED = {'radxa_zero_3w_simplified', 'zero clamp', 'camera_8m_219_simplified', 'uc01_simple', 'max98357a_module_simplified',
            'tof_vl53l8cx_board_simplified', 'mic_ics43434_round_simplified', 'imu_lsm6dsv16x_module_simplified',
            'power_board_simplified',
            'pcb__raspberry_pi_zero_2_w', 'elec_rpi_robot_hat_pcb', 'lens', 'm12_lens_holder', 'banana_pcb_locker'}
subprocess.run([SC, 'eval', v + '_fit.sc', '--json-out', '_v_eval.json', '--quiet'], cwd=B, capture_output=True)
d = json.load(open(os.path.join(B, '_v_eval.json')))
def bb(b):
    x = b['bbox']
    return (x['min'], x['max']) if isinstance(x, dict) else (x[0], x[1])
bodies = {b['name']: bb(b) for b in d['bodies']}
pb, ph = bodies['microduck_body_PCB'], bodies['microduck_head_PCB']
def near(n, box, m):
    a, c = bodies[n]
    return all(a[i] >= box[0][i] - m[i] and c[i] <= box[1][i] + m[i] for i in range(3))
board = {n for n in bodies if near(n, pb, (10, 4, 2)) or near(n, ph, (9, 3, 3))} - {'power_support', 'trunk_base'}
gone = [n for n in bodies if n in REPLACED or n.split(' (')[0] in REPLACED]
legs = [n for n in bodies if bodies[n][1][2] < 0 and n not in board and n not in gone and not n.startswith('power_support') and not n.startswith('np')]
def run(cmds, out):
    json.dump({"commands": cmds}, open(os.path.join(B, '_v.json'), 'w'))
    r = subprocess.run([SC, 'run', '_v.json', '--in', v + '_fit.sc', '--save', out, '--quiet'] + (['--validation', 'off'] if v == 'xl330' else []),
                       cwd=B, capture_output=True, text=True)
    if not os.path.exists(os.path.join(B, out)):
        print(r.stdout[-400:], r.stderr[-800:])
def snap(design, name, cam, w, h, opts):
    a = [SC, 'snapshot', '--in', design, '--out', os.path.join(OUT, name), '--width', str(w), '--height', str(h), '--camera', json.dumps(cam),
         '--no-grid', '--no-axes']
    for n, o in opts:
        if n in bodies and ':' not in n:
            a += ['--body', '%s:opacity=%s' % (n, o)]
    r = subprocess.run(a, cwd=B, capture_output=True, text=True)
    print(name, 'ok' if os.path.exists(os.path.join(OUT, name)) else r.stderr[-300:])
run([{"command": "solid.remove", "params": {"bodies": gone}}], v + '_view_all.sc')
run([{"command": "solid.remove", "params": {"bodies": gone + legs}}], v + '_view_body.sc')
hc = [(ph[0][i] + ph[1][i]) / 2 for i in range(3)]
shells = [('top_head_shell', 0.22), ('face_part', 0.25), ('noenoeil', 0.25), ('left_shell', 0.28), ('right_shell', 0.28)]
snap(v + '_view_all.sc', 'robot_%s.png' % v, {"target": [10, 0, 25], "yaw": 3.75, "pitch": 0.12, "distance": 520}, 1200, 1400, shells)
snap(v + '_view_body.sc', 'body_pcb_in_%s.png' % v, {"target": [-14, 0, -6], "yaw": 3.6, "pitch": 0.0, "distance": 260}, 1300, 1000, [])
snap(v + '_view_all.sc', 'head_pcb_in_%s.png' % v, {"target": hc, "yaw": 3.5, "pitch": 0.12, "distance": 170}, 1300, 1000,
     [('top_head_shell', 0.18), ('face_part', 0.12), ('noenoeil', 0.12), ('jaw', 0.5)])
