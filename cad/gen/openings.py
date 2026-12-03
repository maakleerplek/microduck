"""Measure the passages the cables and battery leads need, on sections of the robot meshes (rest pose).

usage: openings.py xl330|hd1910      writes cad/results/openings_<variant>.txt and section images to cad/build/sec_*.png

  - the opening in the middle of the trunk base (neck cable, head servo cable)
  - the free width between the two legs' hip links below the trunk base, and between the hip yaw servos above it
  - the gap between the battery support and the hip yaw servos at the battery-lead positions
  - the depth of the cavity behind the head board
"""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fit, geom, plugs, sections, sweep


def segs(parts, names, axis, val):
    out = []
    for link, name, tri in parts:
        if name.split(' (')[0] in names:
            s = geom.section(tri, axis, val)
            if len(s):
                out.append(s)
    return np.vstack(out) if out else np.zeros((0, 2, 3))


def crossings(s, axis_along, at, across):
    pts = []
    for a, b in s:
        if (a[across] - at) * (b[across] - at) <= 0 and a[across] != b[across]:
            t = (at - a[across]) / (b[across] - a[across])
            pts.append(a[axis_along] + t * (b[axis_along] - a[axis_along]))
    return pts


def free_interval(s, axis_along, at, lo, hi, across, c0, c1):
    """Free span along `axis_along` on the line `across`=at... (segments s), between the material crossing it nearest
    to the centre c (searching c0..c1). Returns (start, end) of the free interval that contains (c0+c1)/2."""
    pts = []
    for a, b in s:
        if (a[across] - at) * (b[across] - at) <= 0 and a[across] != b[across]:
            t = (at - a[across]) / (b[across] - a[across])
            pts.append(a[axis_along] + t * (b[axis_along] - a[axis_along]))
    c = (c0 + c1) / 2
    left = [p for p in pts if p <= c and p >= lo]
    right = [p for p in pts if p >= c and p <= hi]
    return (max(left) if left else None, min(right) if right else None)


def span(a, b):
    if a is None and b is None:
        return 'free (no part within 30 mm)'
    return 'y %s..%s (%s wide)' % ('-' if a is None else round(a, 1), '-' if b is None else round(b, 1),
                                   round(b - a, 1) if a is not None and b is not None else 'open on one side')


def main(variant):
    F0 = geom.Robot().frames()
    parts = geom.place(sweep.robot_parts(variant), F0)
    L = ['%s: passages measured on mesh sections, rest pose, trunk frame (mm)' % variant]
    servo = 'xl330' if variant == 'xl330' else 'hd1910_servo_simplified'
    # 1. trunk-base opening
    for z in (-0.5, 0.5, 1.5):
        s = segs(parts, {'trunk_base'}, 2, z)
        m = [(a, b) for a, b in s if abs(a[1]) < 7.5 and abs(b[1]) < 7.5 and -14 < a[0] < 14 and -14 < b[0] < 14]
        if m:
            p = np.array(m).reshape(-1, 3)
            L.append('trunk-base opening at z %+.1f: x %.1f..%.1f (%.1f long), y %.1f..%.1f (%.1f wide)'
                     % (z, p[:, 0].min(), p[:, 0].max(), np.ptp(p[:, 0]), p[:, 1].min(), p[:, 1].max(), np.ptp(p[:, 1])))
    s = segs(parts, {'trunk_base'}, 1, 0.5)
    zs = np.array(s).reshape(-1, 3)[:, 2] if len(s) else np.zeros(1)
    L.append('trunk base thickness at the opening: z %.1f..%.1f' % (zs.min(), zs.max()))
    # 2. free width in y between the legs (below the trunk base) and between the hip yaw servos (above)
    hip = {'yaw2roll', 'hip_l', 'hip', 'bearing_roll', servo, 'seeed_bearing__configuration__22x16x4', 'bearing_22x16x4_simplified'}
    for z in (-3, -6, -10, -14, -18):
        s = segs(parts, hip, 2, z)
        for x in (-11, -9, -7, -5):
            a, b = free_interval(s, 1, x, -30, 30, 0, -1, 1)
            L.append('between the legs at z %+3d, x %+3d: %s' % (z, x, span(a, b)))
    for z in (5, 15, 25):
        s = segs(parts, {servo}, 2, z)
        for x in (-15, -5, 5):
            a, b = free_interval(s, 1, x, -30, 30, 0, -1, 1)
            L.append('between the hip yaw servos at z %+3d, x %+3d: %s' % (z, x, span(a, b)))
    # 3. support plate front vs hip yaw servo back, at the battery lead y positions
    pads = [it for it in plugs.items(variant, ('body',)) if it['kind'] == 'lead' and it['name'].endswith('riser')]
    for it in pads:
        y = (it['lo'][1] + it['hi'][1]) / 2
        s_sup = segs(parts, {'power_support_pcb'}, 1, y)
        s_srv = segs(parts, {servo}, 1, y)
        for z in (5, 15):
            ps = crossings(s_sup, 0, z, 2)
            pv = crossings(s_srv, 0, z, 2)
            a = max([p for p in ps if p < -12], default=None)       # front face of the support
            b = min(pv, default=None)                                 # back face of the servo
            L.append('lead %s, y %.1f, z %+d: support front x %s, hip yaw servo back x %s, gap %s'
                     % (it['name'].split('_')[2], y, z, a and round(a, 1), b and round(b, 1), round(b - a, 1) if a is not None and b is not None else '-'))
    # 4. head cavity behind the board (along -x from the board back face), at the board centre and at the GH plug
    hb = [it for it in plugs.items(variant, ('head',)) if it['kind'] == 'pcb'][0]
    xb = hb['lo'][0]
    head = {p[1] for p in parts if p[0] == 'jaw_soft'} | {p[1] for p in parts if p[0] == 'yaw_roll_motion'}
    hp = [(n, geom.sample(t)) for l, n, t in parts if n in head]
    regions = [('whole board outline', hb['lo'][1], hb['hi'][1], hb['lo'][2], hb['hi'][2])]
    regions += [('GH plug and cable', min(it['lo'][1] for it in hi_), max(it['hi'][1] for it in hi_),
                 min(it['lo'][2] for it in hi_), max(it['hi'][2] for it in hi_))
                for hi_ in [[it for it in plugs.items(variant, ('head',)) if it['kind'] in ('plug', 'cable')]]]
    for what, y0, y1, z0, z1 in regions:
        best = (-1e9, None)
        for n, p in hp:
            m = (p[:, 1] >= y0) & (p[:, 1] <= y1) & (p[:, 2] >= z0) & (p[:, 2] <= z1) & (p[:, 0] < xb - 0.1)
            if m.any() and p[m, 0].max() > best[0]:
                best = (p[m, 0].max(), n)
        L.append('head cavity behind the board, %s (y %.1f..%.1f, z %.1f..%.1f): nearest head part %s at x %.1f, %.1f mm behind the board back (x %.1f)'
                 % (what, y0, y1, z0, z1, best[1], best[0], xb - best[0], xb))
    out = os.path.join(plugs.RES, 'openings_%s.txt' % variant)
    open(out, 'w').write('\n'.join(L) + '\n')
    print('\n'.join(L))
    items = plugs.items(variant)
    rp = sweep.robot_parts(variant)
    img = os.path.join(HERE, '..', '..', 'docs', 'img')
    for ax, v, box, dest in (('z', -0.5, ((-40, 30), (-35, 35)), img), ('y', -9.5, ((-40, 30), (-45, 45)), img),
                             ('y', 1.0, ((-40, 30), (-45, 45)), fit.B), ('x', -10.0, ((-35, 35), (-45, 10)), fit.B)):
        sections.draw(variant, ax, v, os.path.join(dest, 'sec_%s_%s%+g.png' % (variant, ax, v)), box, 8, items=items, robot=rp)


if __name__ == '__main__':
    main(sys.argv[1])
