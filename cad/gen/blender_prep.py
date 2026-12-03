"""Write cad/build/bl/scene.json: where every robot part and both boards go, for blender_render.py.
usage: blender_prep.py   (needs the upstream CAD sources and the KiCad STEP exports, like fit.py)"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fit, mjcf_asm

R = [[0, 1, 0], [0, 0, 1], [1, 0, 0]]          # board x -> +Y, y -> +Z, component side -> +X (as in fit.py)
bstep = os.path.join(fit.HW, 'body', 'fab', 'microduck_body.step')
hstep = os.path.join(fit.HW, 'head', 'fab', 'microduck_head.step')
c0, h0 = fit.step_bbox(bstep), fit.step_bbox(hstep)
Mb = fit.place(R, (fit.PLATE_X + fit.BOSS_H, -fit.BODY_W / 2, fit.BODY_Z_TOP - fit.BODY_H), c0)
lo = fit.head_board_a()
out = {'body': Mb,
       'head': {'hd1910': fit.place(R, (66.9, -fit.HEAD_W / 2, 135.0 - fit.HEAD_H / 2), h0),
                'xl330': fit.place(R, (float(lo[0]), -fit.HEAD_W / 2, float(lo[2])), h0)},
       'xl330_parts': []}
parts, _ = mjcf_asm.collect(fit.MJCF, 'trunk_base', 99)
assets = os.path.join(os.path.dirname(fit.MJCF), 'assets')
TRUNK_MOD = os.path.join(fit.B, 'trunk_base_xl330.stl')     # longer cable slot, trunk frame, mm (trunk_base_xl330.py)
for body, mesh, f, T in parts:
    if mesh == 'trunk_base' and os.path.exists(TRUNK_MOD):
        out['xl330_parts'].append({'name': mesh, 'stl': os.path.abspath(TRUNK_MOD),
                                   'matrix': [[0.001, 0, 0, 0], [0, 0.001, 0, 0], [0, 0, 0.001, 0], [0, 0, 0, 1]]})
        continue
    out['xl330_parts'].append({'name': mesh, 'stl': os.path.abspath(os.path.join(assets, f)),
                               'matrix': [[float(v) for v in row] for row in T]})
os.makedirs(os.path.join(fit.B, 'bl'), exist_ok=True)
json.dump(out, open(os.path.join(fit.B, 'bl', 'scene.json'), 'w'), indent=1)
print('scene.json:', len(out['xl330_parts']), 'xl330 parts')
