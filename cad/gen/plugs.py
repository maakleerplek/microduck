"""Mating plugs, cable bends, battery leads and solder protrusions of the two boards, placed from the board files.

usage: plugs.py xl330|hd1910      adds them to cad/build/<variant>_fit.sc (from fit.py) as solids, saves
                                  <variant>_plugs.sc and runs the SolidCraft clearance check of the new bodies
                                  against the robot; prints the result and writes cad/results/plugs_<variant>.txt

Everything is read from hardware/<board>/<board>.kicad_pcb (footprint positions, rotations, through-hole pads) and
from the KiCad STEP export (component bodies), and placed with the same transforms as fit.py, so the models follow
board changes after a re-run.

Geometry is simplified to boxes (envelopes). Dimensions come from the JST catalogue extracts where stated; the rest are
assumptions, listed in ASSUME and in docs/mechanical.md. Nothing here was measured on a real part.
"""
import json, os, subprocess, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', '..', 'hardware', 'gen'))
import fit
import sx

RES = os.path.join(HERE, '..', 'results')
R_BOARD = [[0, 1, 0], [0, 0, 1], [1, 0, 0]]      # STEP x -> +Y, y -> +Z, z (component side) -> +X, as fit.py

ASSUME = {
    # JST catalogue (GH, EH): housing sizes
    'GHR10': (13.75, 4.15, 5.7),          # GHR-10V-S: width B, depth, height
    'EHR3': (9.5, 3.8, 6.5),              # EHR-3: width B, depth, height (length along the mating direction)
    # assumptions
    'GH_SEAT': 1.0,                       # housing bottom above the PCB surface when mated (vertical GH header)
    'EH_SEAT': 1.5,                       # same for the vertical EH header
    'EH_SIDE_OUT': 3.0,                   # side-entry EH: housing sticks out this far past the header face
    'EH_SIDE_Z': (0.4, 4.2),              # side-entry EH: housing from / to this height above the PCB surface
    'NECK_CABLE': 4.5,                    # 10 x AWG28 (insulation <= 1.0 mm) laced into a round bundle, diameter
    'SERVO_CABLE': 3.0,                   # 3 wires of about 1.3 mm, round bundle, diameter
    'BEND_R': 2.0,                        # inside bend radius of every wire bundle
    # trunk-base opening the neck and head-servo cables pass through, x range (measured by openings.py on the meshes)
    'SLOT_X': {'xl330': (-10.0, 6.0), 'hd1910': (-10.0, 10.0)},   # xl330: extended slot (trunk_base_xl330.py)
    'LEAD_RUN_Z': -5.4,                   # battery leads run sideways at this world z (bottom of the wire): above the board's
                                          # top edge (-6.5), below the hip-yaw servos (-3.0)
    'LEAD_OUT_X': -12.5,                  # world x the leads first go out to: in front of the support's shelf (x <= -13.7)
    'LEAD_SLOT_DX': 2.0,                  # lead axis behind the slot's rear end (mm), both leads side by side across the slot
    'SLOT_Y': (-3.0, 3.0),
    'LEAD_OD': 2.0,                       # battery lead, 0.5 mm2 silicone wire, outside diameter
    'LEAD_R': 2.0,                        # inside bend radius of a battery lead
    'TAIL': {'EH': 3.2, 'PH': 3.4, 'C': 1.6},  # pin tail below the seating plane by series (JST EH catalogue; PH, USB-C shell
                                          # tabs assumed); the protrusion is tail - board thickness (min 0.5 mm, fillet)
    'TAIL_WIRE': 1.5,                     # battery lead end + fillet below the board, trimmed
    'TRUNK_Z': 3.0,                       # cable and lead risers are modelled up to this height (above the trunk base)
}


# ---------------------------------------------------------------- board files
def _rot(x, y, deg):
    a = np.radians(deg)
    return x * np.cos(a) + y * np.sin(a), -x * np.sin(a) + y * np.cos(a)


def pcb(board):
    """Footprints of a KiCad board: {ref: {x, y, rot, side, lib, pads: [(num, x, y, drill)]}}, plus the edge box."""
    t = sx.parse(open(os.path.join(fit.HW, board, 'microduck_%s.kicad_pcb' % board)).read())
    fps = {}
    for fp in sx.find(t, 'footprint'):
        ref = [p for p in sx.find(fp, 'property') if p[1] == 'Reference'][0][2]
        at = sx.first(fp, 'at')
        x, y, r = float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0.0
        pads = []
        for pd in sx.find(fp, 'pad'):
            pa = sx.first(pd, 'at')
            dx, dy = _rot(float(pa[1]), float(pa[2]), r)
            dr = sx.first(pd, 'drill')
            pads.append((pd[1], x + dx, y + dy, float(dr[-1]) if dr and pd[2] == 'thru_hole' else None))
        fps[ref] = {'x': x, 'y': y, 'rot': r, 'side': 'bottom' if sx.first(fp, 'layer')[1] == 'B.Cu' else 'top', 'lib': fp[1], 'pads': pads}
    xs, ys = [], []
    for g in t:
        if isinstance(g, list) and g and g[0] in ('gr_line', 'gr_arc', 'gr_rect') and sx.first(g, 'layer')[1] == 'Edge.Cuts':
            for k in ('start', 'end', 'mid'):
                e = sx.first(g, k)
                if e:
                    xs.append(float(e[1])); ys.append(float(e[2]))
    return fps, (min(xs), min(ys), max(xs), max(ys))


def step_bodies(board):
    """Bodies of the board STEP export, {name: (min, max)} in STEP coordinates (x = KiCad x, y = -KiCad y, z up from
    the board's back face). Cached in cad/build, refreshed when the STEP changes."""
    st = os.path.join(fit.HW, board, 'fab', 'microduck_%s.step' % board)
    cache = os.path.join(fit.B, '_step_%s.json' % board)
    if not (os.path.exists(cache) and os.path.getmtime(cache) > os.path.getmtime(st)):
        subprocess.run([fit.SC, 'eval', os.path.abspath(st), '--json-out', cache, '--quiet'], cwd=fit.B, capture_output=True)
    d = json.load(open(cache))
    out = {}
    for b in d['bodies']:
        bb = b['bbox']
        out[b['name']] = (bb['min'], bb['max']) if isinstance(bb, dict) else (bb[0], bb[1])
    return out


def placement(variant, board):
    """3x4 (mm) STEP -> trunk frame, as fit.py places the board."""
    sb = step_bodies(board)
    c0 = [v for k, v in sb.items() if k.endswith('_PCB')][0][0]
    if board == 'body':
        corner = (fit.PLATE_X + fit.BOSS_H, -fit.BODY_W / 2, fit.BODY_Z_TOP - fit.BODY_H)
    elif variant == 'hd1910':
        corner = (66.9, -fit.HEAD_W / 2, 135.0 - fit.HEAD_H / 2)
    else:
        lo = fit.head_board_a()
        corner = (float(lo[0]), -fit.HEAD_W / 2, float(lo[2]))
    return np.array(fit.place(R_BOARD, corner, c0)).reshape(3, 4)


def _w(M, lo, hi):
    a = M[:, :3] @ np.array(lo, float) + M[:, 3]
    b = M[:, :3] @ np.array(hi, float) + M[:, 3]
    return np.minimum(a, b).tolist(), np.maximum(a, b).tolist()


def _part_name(n):
    return n.split(' (')[0]


# ---------------------------------------------------------------- the models
def items(variant, boards=('body', 'head')):
    """World (trunk frame) boxes: [{name, kind, board, lo, hi}]. kind: pcb, part, plug, cable, lead, solder."""
    A = ASSUME
    out = []
    for board in boards:
        M = placement(variant, board)
        sb = step_bodies(board)
        fps, (ex0, ey0, ex1, ey1) = pcb(board)
        pcb_lo, pcb_hi = [v for k, v in sb.items() if k.endswith('_PCB')][0]
        bot = pcb_lo[2]                          # PCB back face in STEP z
        # front face: where the front components sit (the substrate body of the export is thinner than the board)
        top = min(lo[2] for n, (lo, hi) in sb.items() if not n.endswith('_PCB') and lo[2] > bot + 0.3)
        th = top - bot

        def add(name, kind, lo, hi):
            l, h = _w(M, lo, hi)
            out.append({'name': '%s_%s' % (board, name), 'kind': kind, 'board': board, 'lo': l, 'hi': h})
        for n, (lo, hi) in sb.items():
            lo = list(lo)
            hi = list(hi)
            if not n.endswith('_PCB') and lo[2] < bot - 0.3 and hi[2] > top + 0.3:
                # through-hole part: the box covers its body only; the pin tails are the 'solder' items below
                if hi[2] - top > bot - lo[2]:
                    lo[2] = bot
                else:
                    hi[2] = top
            add(n.replace(' ', '_').replace(':', '_').replace('/', '_')[:60], 'pcb' if n.endswith('_PCB') else 'part', lo, hi)

        def header(ref):
            """STEP bbox of the connector body of a footprint (the body whose bbox holds the footprint's pads)."""
            f = fps[ref]
            px = [p[1] for p in f['pads'] if p[0] not in ('MP', '')]
            py = [-p[2] for p in f['pads'] if p[0] not in ('MP', '')]
            best = None
            for n, (lo, hi) in sb.items():
                if _part_name(n).startswith(f['lib'].split(':')[1][:12]) and lo[0] - 0.5 <= min(px) and max(px) <= hi[0] + 0.5 \
                        and lo[1] - 0.5 <= min(py) and max(py) <= hi[1] + 0.5:
                    best = (lo, hi)
            return best, (min(px), min(py), max(px), max(py))

        for ref, f in sorted(fps.items()):
            lib = f['lib']
            front = f['side'] == 'top'
            sgn = 1 if front else -1
            surf = top if front else bot
            if 'JST_GH' in lib and 'Vertical' in lib or 'JST_EH' in lib and 'Vertical' in lib:
                gh = 'JST_GH' in lib
                (hlo, hhi), (px0, py0, px1, py1) = header(ref)
                w, d, h = A['GHR10'] if gh else A['EHR3']
                seat = A['GH_SEAT'] if gh else A['EH_SEAT']
                cx, cy = (hlo[0] + hhi[0]) / 2, (hlo[1] + hhi[1]) / 2       # centre of the header body
                along_x = (px1 - px0) >= (py1 - py0)          # pin row direction in the board plane
                hx, hy = (w / 2, d / 2) if along_x else (d / 2, w / 2)
                z0, z1 = surf + sgn * seat, surf + sgn * (seat + h)
                add(ref + '_plug', 'plug', (cx - hx, cy - hy, min(z0, z1)), (cx + hx, cy + hy, max(z0, z1)))
                D = A['NECK_CABLE'] if gh else A['SERVO_CABLE']
                R = A['BEND_R']
                if board == 'head':
                    # the neck cable comes up from the neck into the cavity behind the board: bend down, riser to the
                    # board's bottom edge
                    zb = z1 + sgn * (R + D)
                    add(ref + '_cable_bend', 'cable', (cx - D / 2, cy - (R + D), min(z1, zb)), (cx + D / 2, cy + D / 2, max(z1, zb)))
                    add(ref + '_cable_riser', 'cable', (cx - D / 2, pcb_lo[1], min(z1 + sgn * R, zb)), (cx + D / 2, cy - R, max(z1 + sgn * R, zb)))
                else:
                    # body board: the bundle runs forward (out of the board) to the trunk-base opening, then up through
                    # it. Neck cable at the back of the opening, head-servo cable in front of it.
                    sx0, sx1 = A['SLOT_X'][variant]
                    r_end = (A['SLOT_Y'][1] - A['SLOT_Y'][0]) / 2          # the slot's ends are round
                    xr = sx0 + r_end + A['NECK_CABLE'] / 2 if gh else sx0 + r_end + A['NECK_CABLE'] + 0.5 + A['SERVO_CABLE'] / 2
                    yc = float(np.clip(cx + M[1, 3], A['SLOT_Y'][0] + D / 2 + 0.25, A['SLOT_Y'][1] - D / 2 - 0.25)) - M[1, 3]   # STEP x of the bundle
                    zr = xr - M[0, 3]                                # STEP z of the riser axis
                    ztop = A['TRUNK_Z'] - M[2, 3]                    # STEP y of world z = TRUNK_Z
                    add(ref + '_cable_run', 'cable', (min(cx, yc) - D / 2, cy - D / 2, z1), (max(cx, yc) + D / 2, cy + D / 2, zr + D / 2))
                    add(ref + '_cable_riser', 'cable', (yc - D / 2, cy - D / 2, zr - D / 2), (yc + D / 2, ztop, zr + D / 2))
            elif 'JST_EH' in lib and 'Horizontal' in lib:
                (hlo, hhi), (px0, py0, px1, py1) = header(ref)
                w, d, L = A['EHR3']
                # opening faces away from the pads: towards the nearer board edge in x
                cx_pad = (px0 + px1) / 2
                out_dir = 1 if (hlo[0] + hhi[0]) / 2 > cx_pad else -1
                face = hhi[0] if out_dir > 0 else hlo[0]
                cy = (py0 + py1) / 2
                z0, z1 = surf + A['EH_SIDE_Z'][0], surf + A['EH_SIDE_Z'][1]
                xo = face + out_dir * A['EH_SIDE_OUT']
                add(ref + '_plug', 'plug', (min(face, xo), cy - w / 2, z0), (max(face, xo), cy + w / 2, z1))
                # wires leave straight out; the route on to the leg servos is not known, so only the room the bundle
                # needs to leave the plug and bend (R + D) is modelled
                D, R = A['SERVO_CABLE'], A['BEND_R']
                xb = xo + out_dir * (R + D)
                zc = (z0 + z1) / 2
                add(ref + '_cable_exit', 'cable', (min(xo, xb), cy - D / 2 - R, zc - D / 2 - R), (max(xo, xb), cy + D / 2 + R, zc + D / 2 + R))
            elif lib.startswith('Connector_Wire:SolderWire'):
                od, R = A['LEAD_OD'], A['LEAD_R']
                ztop = A['TRUNK_Z'] - M[2, 3]
                # chosen route (mechanical.md section 5, decision B + D): out of the front face, up to just below the
                # trunk base, sideways to the cable slot, forward to its rear end and up through it, the two leads side
                # by side across the slot, behind the neck bundle
                zrun = A['LEAD_RUN_Z'] - M[2, 3]                             # STEP y of the sideways run
                zl = A['SLOT_X'][variant][0] + A['LEAD_SLOT_DX'] - M[0, 3]   # STEP z of the rising leads
                pads = sorted(f['pads'], key=lambda p: p[1])
                for k, (num, x, y, drill) in enumerate(pads):
                    y = -y
                    xt = (-1.1 if k == 0 else 1.1) - M[1, 3]                 # STEP x of the lead in the slot
                    zf = A['LEAD_OUT_X'] - od / 2 - M[0, 3]                   # STEP z of the riser, in front of the shelf
                    add('%s_%s_lead_bend' % (ref, num), 'lead', (x - od / 2, y - od / 2, top), (x + od / 2, y + R + od, zf + od))
                    add('%s_%s_lead_riser' % (ref, num), 'lead', (x - od / 2, y + R, zf), (x + od / 2, zrun + od, zf + od))
                    add('%s_%s_lead_side' % (ref, num), 'lead', (min(x, xt) - od / 2, zrun, zf), (max(x, xt) + od / 2, zrun + od, zf + od))
                    add('%s_%s_lead_fwd' % (ref, num), 'lead', (xt - od / 2, zrun, min(zf, zl)), (xt + od / 2, zrun + od, max(zf, zl) + od / 2))
                    add('%s_%s_lead_up' % (ref, num), 'lead', (xt - od / 2, zrun, zl - od / 2), (xt + od / 2, ztop, zl + od / 2))
            # solder protrusions of through-hole pads on the far side of the board
            if not lib.startswith('Connector'):
                continue                                 # vias in thermal pads etc. are flush
            for num, x, y, drill in f['pads']:
                if drill is None:
                    continue
                tail = A['TAIL_WIRE'] if lib.startswith('Connector_Wire') else \
                    max(A['TAIL'].get(lib.split(':')[1].split('_')[1], 1.0 + th) - th, 0.5)
                r = max(drill / 2 + 0.6, 0.9)
                y = -y
                if front:
                    add('%s_%s_solder' % (ref, num), 'solder', (x - r, y - r, bot - tail), (x + r, y + r, bot))
                else:
                    add('%s_%s_solder' % (ref, num), 'solder', (x - r, y - r, top), (x + r, y + r, top + tail))
    return out


def added(variant):
    return [it for it in items(variant) if it['kind'] in ('plug', 'cable', 'lead', 'solder')]


# ---------------------------------------------------------------- SolidCraft: add them and check clearance
def main(variant):
    new = added(variant)
    cmds = []
    for it in new:
        lo, hi = it['lo'], it['hi']
        cmds.append(fit.box(*lo, *hi, 'new', it['name'], body=it['name']))
    fit.run(cmds, variant + '_plugs.sc', variant + '_fit.sc', '_plugs_res.json', ['--validation', 'off'] if variant == 'xl330' else [])
    names = [it['name'] for it in new]
    # robot solids near the new bodies
    subprocess.run([fit.SC, 'eval', variant + '_plugs.sc', '--json-out', '_plugs_eval.json', '--quiet']
                   + (['--validation', 'off'] if variant == 'xl330' else []), cwd=fit.B, capture_output=True)
    d = json.load(open(os.path.join(fit.B, '_plugs_eval.json')))
    bb = {b['name']: ((b['bbox']['min'], b['bbox']['max']) if isinstance(b['bbox'], dict) else b['bbox']) for b in d['bodies']}
    if variant == 'hd1910':
        robot = {b['name'] for b in json.load(open(os.path.join(fit.B, 'kryakva_eval.json')))['bodies']}
    else:
        robot = {'power_support'}
    robot -= {'power_board_simplified', 'imu_lsm6dsv16x_module_simplified', 'radxa_zero_3w_simplified', 'zero clamp',
              'camera_8m_219_simplified', 'tof_vl53l8cx_board_simplified', 'mic_ics43434_round_simplified',
              'max98357a_module_simplified', 'uc01_simple'}
    lines = ['plugs, cables, leads and solder vs robot solids (%s), SolidCraft inspect.clearance, threshold 1.0 mm' % variant,
             'robot solids: %s' % ('the kryakva STEP assembly' if variant == 'hd1910' else 'power_support only (the rest are meshes: see sweep)')]
    for board in ('body', 'head'):
        mine = [n for n in names if n.startswith(board + '_')]
        lo = np.min([bb[n][0] for n in mine], 0) - 3
        hi = np.max([bb[n][1] for n in mine], 0) + 3
        near = [n for n in robot if n in bb and all(bb[n][0][i] <= hi[i] and bb[n][1][i] >= lo[i] for i in range(3))]
        if not near:
            lines.append('%s: no robot solid near' % board)
            continue
        json.dump({"commands": [{"command": "inspect.clearance", "params": {"bodies": mine, "against": near, "clearance": 1.0}}]},
                  open(os.path.join(fit.B, '_pc.json'), 'w'))
        rp = os.path.join(fit.B, '_pc_res.json')
        if os.path.exists(rp):
            os.remove(rp)
        subprocess.run([fit.SC, 'run', '_pc.json', '--in', variant + '_plugs.sc', '--results', '--json-out', '_pc_res.json', '--quiet']
                       + (['--validation', 'off'] if variant == 'xl330' else []), cwd=fit.B, capture_output=True)
        r = json.load(open(rp))
        r = r[0] if isinstance(r, list) else r
        if 'error' in r:
            lines.append('%s: check failed %s' % (board, json.dumps(r['error'])[:300]))
            continue
        lines.append('%s: %d bodies against %d robot solids, pairs %s, unchecked %s' % (board, len(mine), len(near), r.get('pairs_checked'), r.get('unchecked_count')))
        for o in sorted(r.get('overlaps', []), key=lambda o: -o['volume_mm3']):
            lines.append('  OVERLAP %-34s x %-30s %7.2f mm3 at %s' % (o['a'][:34], o['b'][:30], o['volume_mm3'], [round(x, 1) for x in o.get('center', [])]))
        for o in sorted(r.get('near', []), key=lambda o: o['distance_mm'])[:20]:
            lines.append('  near    %-34s - %-30s %5.2f mm' % (o['a'][:34], o['b'][:30], o['distance_mm']))
    os.makedirs(RES, exist_ok=True)
    open(os.path.join(RES, 'plugs_%s.txt' % variant), 'w').write('\n'.join(lines) + '\n')
    print('\n'.join(lines))


if __name__ == '__main__':
    main(sys.argv[1])
