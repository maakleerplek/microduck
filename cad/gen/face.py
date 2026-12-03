"""Where the head board's ToF sensor, microphone and eye LEDs sit against the face, per variant.

usage: face.py            writes cad/results/face.txt

For each sensor: its position in the trunk frame (from the head board file and the placement of fit.py), the face
surfaces a ray straight forward (+X) from it crosses, and the face openings near it (from sections of the face mesh).
Used to specify the openings in docs/mechanical.md; nothing is changed on the face here.
"""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import geom, plugs, sections

FACE = ('face_part', 'noenoeil', 'top_head_shell', 'bottom_head_shell', 'jaw', 'soft_mouth_top', 'jaw_soft')


def ray_hits(tris, p, d=np.array([1.0, 0, 0])):
    """Distances along d at which the ray from p crosses the triangles (Moller-Trumbore, vectorised)."""
    v0, v1, v2 = tris[:, 0], tris[:, 1], tris[:, 2]
    e1, e2 = v1 - v0, v2 - v0
    h = np.cross(np.broadcast_to(d, e2.shape), e2)
    a = np.einsum('ij,ij->i', e1, h)
    ok = np.abs(a) > 1e-12
    f = np.where(ok, 1 / np.where(ok, a, 1), 0)
    s = p - v0
    u = f * np.einsum('ij,ij->i', s, h)
    q = np.cross(s, e1)
    v = f * (q @ d)
    t = f * np.einsum('ij,ij->i', e2, q)
    m = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 0)
    return np.sort(t[m])


def opening_near(tris, p, r=14.0, step=0.5):
    """Free (face-less) cells of a grid around p in the y-z plane: rays forward that cross no face surface within 30 mm.
    Returns the bounding box (y0, y1, z0, z1) of the free region that contains the cell closest to p, or None."""
    ys, zs = np.arange(-r, r + step, step), np.arange(-r, r + step, step)
    free = np.zeros((len(ys), len(zs)), bool)
    near = tris[(np.abs(tris[:, :, 1].mean(1) - p[1]) < r + 6) & (np.abs(tris[:, :, 2].mean(1) - p[2]) < r + 6)]
    for i, dy in enumerate(ys):
        for j, dz in enumerate(zs):
            h = ray_hits(near, p + np.array([0, dy, dz]))
            free[i, j] = not len(h[h < 30])
    if not free.any():
        return None
    # flood fill from the free cell nearest the sensor
    ii, jj = np.nonzero(free)
    k = np.argmin(ys[ii] ** 2 + zs[jj] ** 2)
    seen, stack = np.zeros_like(free), [(ii[k], jj[k])]
    while stack:
        a, b = stack.pop()
        if 0 <= a < len(ys) and 0 <= b < len(zs) and free[a, b] and not seen[a, b]:
            seen[a, b] = True
            stack += [(a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)]
    a, b = np.nonzero(seen)
    return (p[1] + ys[a].min(), p[1] + ys[a].max(), p[2] + zs[b].min(), p[2] + zs[b].max(),
            float(np.hypot(ys[ii[k]], zs[jj[k]])))


def main():
    L = ['Head-board sensors against the face (trunk frame, mm). "Face surfaces" are the crossings of a ray straight',
         'forward from the sensor with the face/shell meshes; "opening" is the face-free region nearest the sensor.']
    for variant in ('xl330', 'hd1910'):
        F = geom.Robot().frames()
        parts = geom.place(sections.parts(variant), F)
        face = np.vstack([t for l, n, t in parts if n.split(' (')[0] in FACE])
        M = plugs.placement(variant, 'head')
        sb = plugs.step_bodies('head')
        fps, _ = plugs.pcb('head')
        L.append('\n== %s' % variant)
        pcb_lo, pcb_hi = [v for k, v in sb.items() if k.endswith('_PCB')][0]
        for ref, what in (('U6', 'ToF VL53L1X'), ('U7', 'microphone ICS-43434 (bottom port, through the board)'),
                          ('D20', 'eye LED'), ('D21', 'eye LED')):
            f = fps[ref]
            z_step = (pcb_hi[2] + 1.6) if f['side'] == 'top' else pcb_hi[2]      # top: sensor face; mic: port exits the front copper
            p = M[:, :3] @ np.array([f['x'], -f['y'], z_step]) + M[:, 3]
            h = ray_hits(face, p)
            h = h[h < 40]
            o = opening_near(face, p)
            L.append('%-4s %-52s at y %+6.1f z %6.1f, front at x %.1f' % (ref, what, p[1], p[2], p[0]))
            L.append('     face surfaces straight ahead at +%s mm' % (', +'.join('%.1f' % v for v in h) if len(h) else ' none (open)'))
            if o:
                L.append('     nearest opening: y %+.1f..%+.1f, z %.1f..%.1f (%.1f x %.1f), its nearest free point %.1f mm off the sensor axis'
                         % (o[0], o[1], o[2], o[3], o[1] - o[0], o[3] - o[2], o[4]))
            else:
                L.append('     no opening within 14 mm')
        # the face's own microphone hole (kryakva: mic module at y -23 on the eye-centre height)
        c = M[:, :3] @ np.array([(fps['D20']['x'] + fps['D21']['x']) / 2, -fps['D20']['y'], pcb_hi[2]]) + M[:, 3]
        p = c + np.array([0, -23.0 - c[1], 0])
        o = opening_near(face, p, r=6.0)
        L.append('face microphone hole (searched around y -23.0, z %.1f): %s' % (p[2], 'none found' if not o else
                 'y %+.1f..%+.1f, z %.1f..%.1f (%.1f x %.1f)' % (o[0], o[1], o[2], o[3], o[1] - o[0], o[3] - o[2])))
    open(os.path.join(plugs.RES, 'face.txt'), 'w').write('\n'.join(L) + '\n')
    print('\n'.join(L))


if __name__ == '__main__':
    main()
