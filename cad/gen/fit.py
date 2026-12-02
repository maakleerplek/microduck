"""Fit the two MicroDuck PCBs into one robot variant with SolidCraft and adapt the printed parts.

usage: fit.py xl330|hd1910 [--no-head]

  xl330  : original Pollen geometry. Trunk and head meshes are placed from the MJCF; the battery support comes
           from a STEP conversion of the original mesh so it can be modified.
  hd1910 : kryakva clone assembly (STEP, Feetech HD-1910 servos), which uses the same trunk frame.

Trunk frame: +X forward, +Y left, +Z up, origin at the trunk base, millimetres.

What it does
  body : adds two side rails with four M2 insert bosses to the battery support (the plate is 43 mm wide, the
         board 52 mm) and places the body board on its front face, between the hips.
  head : places the head board where the original computer board sits (same 65 x 30 mm outline and holes).
Outputs go to cad/<variant>/, intermediates to cad/build/.
"""
import json, sys, subprocess, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mjcf_asm

def _local(key):
    """Machine-specific paths: environment variable first, else cad/gen/local.json (not in git)."""
    p = os.path.join(HERE, 'local.json')
    return json.load(open(p)).get(key) if os.path.exists(p) else None


SC = os.environ.get('SOLIDCRAFT_CLI') or _local('solidcraft_cli') or 'solidcraft-cli'
SRC = os.environ.get('MICRODUCK_CAD_SRC') or _local('cad_src') or os.path.join(HERE, '..', 'upstream')
MJCF = SRC + '/md_src/microduck_rl/src/mjlab_microduck/robot/microduck/robot_walk.xml'
PS_STEP_A = SRC + '/cad_src/microduck-step-3d-models-ai-stl/02_STEP_final/power_support__电池支架__x1.step'
ASM_B = SRC + '/cad_src/kryakva/cad/assembly.step'
HW = os.path.join(HERE, '..', '..', 'hardware')
B = os.path.join(HERE, '..', 'build')

# ---- body board on the battery support -------------------------------------------------------------
PLATE_X = -21.0                 # front face of the battery support plate
RAIL_Y0, RAIL_Y1 = 19.5, 26.5   # side rails widen the plate from +-21.5 to +-26.5
RAIL_Z0, RAIL_Z1 = -49.5, -6.0
BOSS_H = 1.6                    # stand-off under the PCB: room for the 0603 parts on its back
BODY_W, BODY_H, BODY_T = 52.0, 42.0, 1.0
BODY_Z_TOP = -6.5               # world Z of the board's top edge: just under the shelf that carries the trunk base
BODY_HOLES = [(2.5, 2.5), (49.5, 2.5), (2.5, 39.5), (49.5, 39.5)]     # board coords: x right, y down
INSERT_D, INSERT_L = 3.2, 3.8
# board-coordinate rectangles (x0, y0, x1, y1) around through-hole pins: leg connectors and the head servo connector
PIN_POCKETS = [(0.2, 6.5, 4.6, 15.5), (47.4, 6.5, 51.8, 15.5), (27.6, 3.0, 32.0, 12.0)]
# ---- head board -------------------------------------------------------------------------------------
HEAD_W, HEAD_H = 65.0, 30.0


def body_b2w(bx, by):
    """Body-board coords (x right, y down, seen from the front) -> trunk (y, z)."""
    return (bx - BODY_W / 2, BODY_Z_TOP - by)


def box(x0, y0, z0, x1, y1, z1, op, name, target=None, body=None):
    p = {"corner": [x0, y0, z0], "length": round(x1 - x0, 4), "width": round(y1 - y0, 4), "height": round(z1 - z0, 4),
         "operation": op, "name": name}
    if target:
        p["targets"] = [target]
    if body:
        p["body_name"] = body
    return {"command": "solid.box", "params": p}


def cyl(base, axis, d, h, op, name, target=None):
    p = {"base": list(base), "axis": list(axis), "diameter": d, "height": h, "operation": op, "name": name}
    if target:
        p["targets"] = [target]
    return {"command": "solid.cylinder", "params": p}


def rails(support):
    c = []
    for s, tag in ((1, 'L'), (-1, 'R')):
        y0, y1 = sorted((s * RAIL_Y0, s * RAIL_Y1))
        c.append(box(PLATE_X - 3.0, y0, RAIL_Z0, PLATE_X, y1, RAIL_Z1, "join", "Rail" + tag, support))
    for k, (bx, by) in enumerate(BODY_HOLES):
        y, z = body_b2w(bx, by)
        c.append(cyl((PLATE_X, y, z), (1, 0, 0), 5.6, BOSS_H, "join", "Boss%d" % k, support))
        c.append(cyl((PLATE_X + BOSS_H, y, z), (-1, 0, 0), INSERT_D, INSERT_L, "cut", "BossInsert%d" % k, support))
    # pockets for the through-hole pins that stick out of the back of the board
    for k, (bx0, by0, bx1, by1) in enumerate(PIN_POCKETS):
        (y0, z1), (y1, z0) = body_b2w(bx0, by0), body_b2w(bx1, by1)
        c.append(box(PLATE_X - 2.2, y0, z0, PLATE_X + BOSS_H + 0.2, y1, z1, "cut", "PinPocket%d" % k, support))
    return c


def step_bbox(path):
    """Bounding box min of the board substrate in a KiCad STEP export."""
    out = os.path.join(B, '_pcb_eval.json')
    subprocess.run([SC, 'eval', os.path.abspath(path), '--json-out', out, '--quiet'], cwd=B, capture_output=True)
    d = json.load(open(out))
    for b in d['bodies']:
        if b['name'].endswith('_PCB'):
            bb = b['bbox']
            return bb['min'] if isinstance(bb, dict) else bb[0]
    raise SystemExit('no substrate body in ' + path)


def place(R, corner_world, corner_step):
    """Row-major 3x4: rotation R (columns = images of the STEP x, y, z axes) and the translation that puts the
    STEP point corner_step at corner_world."""
    R = np.array(R, float).T
    t = np.array(corner_world, float) - R @ np.array(corner_step, float)
    return [round(float(v), 6) for v in np.hstack([R, t[:, None]]).reshape(-1)]


def run(script, out_sc, in_sc=None, res='_res.json', extra=()):
    json.dump({"commands": script}, open(os.path.join(B, '_s.json'), 'w'), indent=1)
    a = [SC, 'run', '_s.json', '--save', out_sc, '--results', '--json-out', res] + list(extra)
    if in_sc:
        a += ['--in', in_sc]
    subprocess.run(a, cwd=B, capture_output=True, text=True)
    d = json.load(open(os.path.join(B, res)))
    if isinstance(d, dict) and d.get('error'):
        raise SystemExit('FAILED: ' + json.dumps(d['error'])[:1500])
    return d


def head_board_a():
    """World (trunk-frame) bounding box min of the original head's Pi Zero board, from its mesh."""
    import struct
    parts, _ = mjcf_asm.collect(MJCF, 'trunk_base', 99)
    for b_, m, f, T in parts:
        if m == 'pcb__raspberry_pi_zero_2_w':
            fh = open(os.path.join(os.path.dirname(MJCF), 'assets', f), 'rb')
            fh.read(80)
            n = struct.unpack('<I', fh.read(4))[0]
            v = np.frombuffer(fh.read(n * 50), dtype=np.dtype([('n', '<3f4'), ('v', '<9f4'), ('a', '<u2')]))['v'].reshape(-1, 3).astype(float)
            w = ((T[:3, :3] @ v.T).T + T[:3, 3]) * 1000.0
            return w.min(0)
    raise SystemExit('no Pi Zero mesh in the MJCF')


def base_a():
    """Whole original robot as meshes (trunk frame), with the battery support as an editable STEP solid."""
    parts, _ = mjcf_asm.collect(MJCF, 'trunk_base', 99, None, ('power_support',))
    cmds = mjcf_asm.script(parts, os.path.join(os.path.dirname(MJCF), 'assets'))
    allp, _ = mjcf_asm.collect(MJCF, 'trunk_base')
    Tm = [t for b, m, f, t in allp if m == 'power_support'][0].copy()
    Tm[:3, 3] *= 1000
    cmds += [{"command": "file.insert_step", "params": {"path": PS_STEP_A, "name": "power_support_step"}},
             {"command": "occurrence.move", "params": {"occurrence": "power_support_step", "space": "world", "tolerance": 1e-4,
                                                       "to_matrix": [round(float(v), 6) for v in Tm[:3, :].reshape(-1)], "move_grounded": True}},
             {"command": "body.rename", "params": {"body": "Open CASCADE STEP translator 8.0 1", "name": "power_support"}}]
    return cmds


def main(variant, with_head=True):
    out = os.path.join(HERE, '..', variant)
    os.makedirs(out, exist_ok=True)
    extra = []
    if variant == 'xl330':
        extra = ['--validation', 'off']      # the reverse-engineered STEP has spline kinks the full check refuses
        run(base_a(), 'a_base.sc', extra=extra)
        base = 'a_base.sc'
    else:
        if not os.path.exists(os.path.join(B, 'kryakva.sc')):
            subprocess.run([SC, 'run', ASM_B, '--save', 'kryakva.sc', '--quiet'], cwd=B)
        base = 'kryakva.sc'
    ps = os.path.join(out, 'power_support_pcb')
    cmds = rails('power_support') + [
        {"command": "file.export_step", "params": {"path": ps + '.step', "bodies": ["power_support"]}},
        {"command": "file.export_3mf", "params": {"path": ps + '.3mf', "bodies": ["power_support"], "quality": "fine"}},
        {"command": "inspect.measure", "params": {"bodies": ["power_support"]}}]
    # body board: STEP x -> +Y, y -> +Z, z (component side) -> +X
    bstep = os.path.join(HW, 'body', 'fab', 'microduck_body.step')
    c0 = step_bbox(bstep)
    Mb = place([[0, 1, 0], [0, 0, 1], [1, 0, 0]], (PLATE_X + BOSS_H, -BODY_W / 2, BODY_Z_TOP - BODY_H), c0)
    cmds += [{"command": "file.insert_step", "params": {"path": os.path.abspath(bstep), "name": "body_pcb"}},
             {"command": "occurrence.move", "params": {"occurrence": "body_pcb", "space": "world", "move_grounded": True, "to_matrix": Mb}}]
    if with_head:
        hstep = os.path.join(HW, 'head', 'fab', 'microduck_head.step')
        h0 = step_bbox(hstep)
        if variant == 'hd1910':
            # computer board of the clone: plane X = 66.9..68.5, centre (y 0, z 135); component side forward, USB edge down
            Mh = place([[0, 1, 0], [0, 0, 1], [1, 0, 0]], (66.9, -HEAD_W / 2, 135.0 - HEAD_H / 2), h0)
        else:
            # original head: the Pi Zero board stands behind the face in the same way (plane X = 67.3..68.9, centre z 131)
            lo = head_board_a()
            Mh = place([[0, 1, 0], [0, 0, 1], [1, 0, 0]], (float(lo[0]), -HEAD_W / 2, float(lo[2])), h0)
        cmds += [{"command": "file.insert_step", "params": {"path": os.path.abspath(hstep), "name": "head_pcb"}},
                 {"command": "occurrence.move", "params": {"occurrence": "head_pcb", "space": "world", "move_grounded": True,
                                                           "to_matrix": Mh, "tolerance": 1e-4}}]
    d = run(cmds, variant + '_fit.sc', base, variant + '_fit_res.json', extra)
    print(json.dumps([r for r in d if isinstance(r, dict) and 'bodies' in r and isinstance(r['bodies'], list) and r['bodies'] and isinstance(r['bodies'][0], dict)][:1])[:700])


if __name__ == '__main__':
    main(sys.argv[1], '--no-head' not in sys.argv)
