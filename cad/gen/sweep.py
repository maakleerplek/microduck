"""Clearance of the boards, plugs, cables and battery leads against the robot, at rest and over the leg joint ranges.

usage: sweep.py xl330|hd1910 [--quick]

Robot parts are triangle meshes (geom.py; for hd1910 the SolidCraft tessellation of the kryakva STEP assembly), with
the battery support replaced by the modified power_support_pcb (cad/build/bl/ps_<variant>.stl). Board-side items are
the boxes of plugs.items(): PCB, component bounding boxes, plugs, cable bends, battery leads, solder protrusions.
Robot surfaces are sampled every 0.7 mm, so distances are good to about +-0.4 mm; negative numbers are penetration
depths. Joint ranges are those of robot_walk.xml (MicroDuck MJCF); the clone's joint axes coincide with it.

Writes cad/results/sweep_<variant>.txt.
"""
import itertools, os, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fit, geom, plugs, sections

RES = os.path.join(HERE, '..', 'results')
LEGS = {'left': ['yaw2roll', 'hip_l', 'upper_leg_left', 'leg', 'ankle_left'],
        'right': ['bearing_roll', 'hip_l_2', 'upper_leg_right', 'leg_2', 'ankle_right']}
# parts of the donor robots that the boards replace (not obstacles)
REPLACED = {'radxa_zero_3w_simplified', 'zero clamp', 'camera_8m_219_simplified', 'uc01_simple', 'max98357a_module_simplified',
            'tof_vl53l8cx_board_simplified', 'mic_ics43434_round_simplified', 'imu_lsm6dsv16x_module_simplified',
            'power_board_simplified', 'pcb__raspberry_pi_zero_2_w', 'elec_rpi_robot_hat_pcb', 'lens', 'm12_lens_holder',
            'power_support'}


def robot_parts(variant):
    pr = [p for p in sections.parts(variant) if p[1].split(' (')[0] not in REPLACED]
    ps = os.path.join(fit.B, 'bl', 'ps_%s.stl' % variant)
    if not os.path.exists(ps):
        raise SystemExit('missing %s: run blender_inputs.sh (or export power_support_pcb.step as STL)' % ps)
    pr.append(('trunk_base', 'power_support_pcb', geom.load_stl(ps)))      # trunk frame = trunk_base link frame
    return pr


def link_points(parts, links, step):
    """{link: (points in the link frame, part index per point, part names)}"""
    out = {}
    for L in links:
        P, I, names = [], [], []
        for link, name, tri in parts:
            if link == L:
                p = geom.sample(tri, step)
                P.append(p); I.append(np.full(len(p), len(names))); names.append(name)
        out[L] = (np.vstack(P), np.concatenate(I), names) if P else (np.zeros((0, 3)), np.zeros(0, int), [])
    return out


class Boxes:
    def __init__(self, items, margin=12.0):
        self.items = items
        self.lo = np.array([i['lo'] for i in items])
        self.hi = np.array([i['hi'] for i in items])
        self.rlo, self.rhi = self.lo.min(0) - margin, self.hi.max(0) + margin

    def dist(self, pts):
        """(per item: min distance, index of the closest point) for the points; inf where no point is in range."""
        m = np.all((pts >= self.rlo) & (pts <= self.rhi), axis=1)
        n = len(self.items)
        d, j = np.full(n, np.inf), np.full(n, -1)
        if not m.any():
            return d, j
        idx = np.nonzero(m)[0]
        p = pts[idx]
        for c in range(0, len(p), 4000):                  # all boxes at once, in chunks of points
            q = p[c:c + 4000, None, :]
            e = np.maximum(self.lo[None] - q, q - self.hi[None])          # (points, boxes, 3)
            dd = np.where(e.max(-1) > 0, np.sqrt((np.maximum(e, 0) ** 2).sum(-1)), e.max(-1))
            a = dd.argmin(0)
            v = dd[a, np.arange(n)]
            better = v < d
            d[better], j[better] = v[better], idx[c + a[better]]
        return d, j


def transform(P, T):
    T = T.copy(); T[:3, 3] *= 1000
    return P @ T[:3, :3].T + T[:3, 3]


def static(variant, parts, items, lines):
    """Rest pose: every board-side item against every robot part."""
    rob = geom.Robot()
    F = rob.frames()
    allp = geom.place(parts, F)
    bx = Boxes(items, margin=4.0)
    res = {}
    for link, name, tri in allp:
        p = geom.sample(tri)
        m = np.all((p >= bx.rlo) & (p <= bx.rhi), axis=1)
        if not m.any():
            continue
        p = p[m]
        for k, it in enumerate(items):
            d = geom.box_distance(p, bx.lo[k], bx.hi[k])
            dm = float(d.min())
            if dm < 3.0 and (it['name'] not in res or dm < res[it['name']][0]):
                res[it['name']] = (dm, name, p[int(np.argmin(d))])
    lines.append('== rest pose: board-side items within 3 mm of a robot part (mesh), min distance (negative = overlap depth)')
    for n, (d, part, at) in sorted(res.items(), key=lambda kv: kv[1][0]):
        kind = [i['kind'] for i in items if i['name'] == n][0]
        lines.append('  %6.2f mm  %-7s %-40s %-36s at %s' % (d, kind, n[:40], part[:36], np.round(at, 1).tolist()))
    return res


COARSE, FINE = 2.0, 0.7      # sampling steps (mm): coarse pass over all poses, fine pass where the coarse one comes close


def sweep(variant, parts, items, lines, quick=False):
    rob = geom.Robot()
    bitems = [i for i in items if i['board'] == 'body']
    bx = Boxes(bitems)
    nq = (5, 5, 5, 5) if quick else (7, 7, 9, 7)
    summary = {}
    for side, links in LEGS.items():
        lf = link_points(parts, links, FINE)
        lc = {}
        for L, (P, I, names) in lf.items():          # coarse set: one fine point per COARSE-sized voxel
            _, k = np.unique(np.floor(P / COARSE).astype(np.int64), axis=0, return_index=True)
            lc[L] = (P[k], I[k], names)
        jn = geom.LEG_JOINTS[side][:4]
        rng = [rob.joint[j][2] for j in jn]
        grids = [np.unique(np.r_[np.linspace(lo, hi, n), 0.0]) for (lo, hi), n in zip(rng, nq)]

        def evaluate(poses):
            """per item: (min distance, pose, robot part) over the poses, coarse pass then fine pass. A link's placement
            depends only on the joints before it, so each distinct placement is evaluated once."""
            keys = [[(a, tuple(q[:min(a + 1, len(jn))])) for a in range(len(links))] for q in poses]
            uniq = {}
            for i, ks in enumerate(keys):
                for key in ks:
                    uniq.setdefault(key, i)
            frames = {}
            coarse = {}
            for key, i in uniq.items():
                a = key[0]
                L = links[a]
                if i not in frames:
                    frames[i] = rob.frames(dict(zip(jn, poses[i])))
                coarse[key] = bx.dist(transform(lc[L][0], frames[i][L]))[0] if len(lc[L][0]) else np.full(len(bitems), np.inf)
            best = {k: (np.inf, None, None) for k in range(len(bitems))}
            cmin = np.min(np.array(list(coarse.values())), axis=0)
            diag = COARSE * 3 ** 0.5                   # a coarse point stands for fine points up to this far away
            todo = {}
            for key, c in coarse.items():
                for k in np.nonzero(c <= cmin + diag)[0]:
                    todo.setdefault(key, []).append(k)
            for key, ks in todo.items():
                a, i = key[0], uniq[key]
                L = links[a]
                P, I, names = lf[L]
                W = transform(P, frames[i][L])
                for k in ks:
                    g = cmin[k] + diag + 0.1
                    m = np.all((W >= bx.lo[k] - g) & (W <= bx.hi[k] + g), axis=1)
                    if not m.any():
                        continue
                    idx = np.nonzero(m)[0]
                    d = geom.box_distance(W[idx], bx.lo[k], bx.hi[k])
                    j = int(np.argmin(d))
                    if d[j] < best[k][0]:
                        best[k] = (float(d[j]), poses[i], names[I[idx[j]]])
            return best

        # self-check of a pose: the leg against the trunk's own parts (pairs that are already within 1 mm at rest, such
        # as a servo and its horn, are left out), so a pose the robot cannot reach without hitting itself shows up
        from scipy.spatial import cKDTree
        fixed = [(n, cKDTree(geom.sample(t, FINE))) for l, n, t in geom.place(parts, rob.frames()) if l == 'trunk_base']
        F0 = rob.frames()
        pairs = []
        for L in links:
            P = transform(lc[L][0], F0[L])
            for n, tr in fixed:
                if len(P) and tr.query(P, distance_upper_bound=1.0)[0].min() > 1.0:
                    pairs.append((L, n, tr))

        def self_check(q):
            F = rob.frames(dict(zip(jn, q)))
            best = (np.inf, '', '')
            for L, n, tr in pairs:
                d = tr.query(transform(lf[L][0], F[L]), distance_upper_bound=8.0)[0].min()
                if d < best[0]:
                    best = (d, L, n)
            return best

        def qs(q):
            return ', '.join('%s %+.0f' % (j.split('_', 1)[1], np.degrees(v)) for j, v in zip(jn, q))
        cases = [('hip yaw alone', [(a, 0, 0, 0) for a in grids[0]]),
                 ('hip roll alone', [(0, a, 0, 0) for a in grids[1]]),
                 ('hip pitch alone', [(0, 0, a, 0) for a in grids[2]]),
                 ('knee alone', [(0, 0, 0, a) for a in grids[3]]),
                 ('hip yaw x roll', list(itertools.product(grids[0], grids[1], [0], [0]))),
                 ('all four joints', list(itertools.product(*grids)))]
        for label, poses in cases:
            t = time.time()
            best = evaluate(poses)
            k = min(best, key=lambda k: best[k][0])
            d, q, part = best[k]
            summary[(side, label)] = best
            sc = self_check(q) if q is not None else (np.inf, '', '')
            lines.append('  %-5s %-16s %5d poses  min %7.2f mm  %-32s - %-26s at %s  (%.0f s)'
                         % (side, label, len(poses), d, (part or '')[:32], bitems[k]['name'][:26], '-' if q is None else qs(q), time.time() - t))
            lines.append('        at that pose the leg is %s from the robot\'s own trunk parts%s'
                         % ('more than 8 mm' if not np.isfinite(sc[0]) else '%.1f mm' % sc[0], '' if not np.isfinite(sc[0]) else ' (%s - %s; 0 = touching or inside)' % (sc[1], sc[2][:30])))
            print(lines[-1], flush=True)
        # per item, over all four joints
        best = summary[(side, 'all four joints')]
        lines.append('  %s leg, all four joints: closest approach per board-side item (items within 6 mm only)' % side)
        for k in sorted(best, key=lambda k: best[k][0]):
            d, q, part = best[k]
            if d < 6:
                lines.append('      %7.2f mm  %-30s %-32s at %s' % (d, bitems[k]['name'][:30], (part or '')[:32], qs(q)))
    return summary


def channel(variant, parts, lines, n=9):
    """Free width in y between the two legs' hip links (yaw2roll, hip) along the cable route below the trunk base, for
    both hip yaws and rolls over their ranges, each leg at its worst."""
    rob = geom.Robot()
    stations = np.arange(-12.0, 8.1, 2.0)
    zr = (-22.0, -1.0)
    edge = {}
    for side, links, sgn in (('left', LEGS['left'][:2], 1), ('right', LEGS['right'][:2], -1)):
        lp = link_points(parts, links, FINE)
        jy, jr = geom.LEG_JOINTS[side][:2]
        worst = np.full(len(stations), np.inf)
        rest = None
        for qy in np.unique(np.r_[np.linspace(*rob.joint[jy][2], n), 0.0]):
            for qr in np.unique(np.r_[np.linspace(*rob.joint[jr][2], n), 0.0]):
                F = rob.frames({jy: qy, jr: qr})
                W = np.vstack([transform(lp[L][0], F[L]) for L in links if len(lp[L][0])])
                W = W[(W[:, 2] >= zr[0]) & (W[:, 2] <= zr[1])]
                e = np.array([np.min(sgn * W[np.abs(W[:, 0] - x) <= 1.0, 1], initial=np.inf) for x in stations])
                worst = np.minimum(worst, e)
                if qy == 0 and qr == 0:
                    rest = e
        edge[side] = (worst, rest)
    lines.append('== free width between the two hip links (yaw2roll + hip) at z %.0f..%.0f, per x station; worst = both hips '
                 'turned/rolled inwards as far as their ranges allow' % zr)
    for k, x in enumerate(stations):
        wr = edge['left'][1][k] + edge['right'][1][k]
        ww = edge['left'][0][k] + edge['right'][0][k]
        lines.append('  x %+5.1f: rest %s, worst %s' % (x, 'free' if not np.isfinite(wr) else '%.1f mm (y %+.1f..%+.1f)' % (wr, -edge['right'][1][k], edge['left'][1][k]),
                                                      'free' if not np.isfinite(ww) else '%.1f mm (y %+.1f..%+.1f)' % (ww, -edge['right'][0][k], edge['left'][0][k])))


def main(variant, quick=False):
    t = time.time()
    parts = robot_parts(variant)
    items = plugs.items(variant)
    lines = ['%s: clearance of board-side items vs robot meshes (sampling 0.7 mm, +-0.4 mm)' % variant,
             'joint ranges (deg): ' + ', '.join('%s %.0f..%.0f' % (j, np.degrees(geom.Robot().joint[j][2][0]), np.degrees(geom.Robot().joint[j][2][1]))
                                              for j in geom.LEG_JOINTS['left'][:4])]
    static(variant, parts, items, lines)
    channel(variant, parts, lines)
    lines.append('== leg joint sweep: closest leg part to any body-board item (board, components, plugs, cables, leads, solder)')
    sweep(variant, parts, items, lines, quick)
    os.makedirs(RES, exist_ok=True)
    open(os.path.join(RES, 'sweep_%s.txt' % variant), 'w').write('\n'.join(lines) + '\n')
    print('\n'.join(lines))
    print('%.0f s' % (time.time() - t))


if __name__ == '__main__':
    main(sys.argv[1], '--quick' in sys.argv)
