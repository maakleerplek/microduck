"""Cross-sections of a robot variant (rest pose) with the boards, plugs, cables and battery leads.

usage: sections.py xl330|hd1910 AXIS VALUE OUT.png [x0,x1 y0,y1] [--scale 8]
  AXIS x|y|z, VALUE in mm (trunk frame). Without a box the plot spans the body-board region.
Robot parts are drawn as cut outlines; board-side items (from plugs.py) as filled rectangles where the plane cuts them.
"""
import os, sys, pickle
import numpy as np
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fit, geom

CACHE = os.path.join(fit.B, 'geom_%s.pkl')


def parts(variant):
    """Link-frame triangles of every robot part, cached in cad/build (delete the cache after changing the CAD)."""
    p = CACHE % variant
    src = geom.OBJ_B if variant == 'hd1910' else fit.MJCF
    if os.path.exists(p) and os.path.getmtime(p) > os.path.getmtime(src):
        return pickle.load(open(p, 'rb'))
    rob, pr = geom.hd1910_parts() if variant == 'hd1910' else geom.xl330_parts()
    pickle.dump(pr, open(p, 'wb'), protocol=4)
    return pr


COLS = [(31, 119, 180), (255, 127, 14), (44, 160, 44), (148, 103, 189), (140, 86, 75), (214, 39, 40), (23, 190, 207),
        (188, 189, 34), (127, 127, 127), (227, 119, 194), (0, 0, 128), (128, 128, 0), (0, 128, 128), (128, 0, 64)]


def draw(variant, axis, val, out, box=None, scale=8, q=None, items=None, skip=(), robot=None):
    ai = 'xyz'.index(axis)
    ax = [i for i in range(3) if i != ai]
    box = box or ((-40, 30), (-45, 10)) if axis == 'y' else box or ((-35, 35), (-45, 10)) if axis == 'x' else box or ((-40, 30), (-35, 35))
    (x0, x1), (y0, y1) = box
    W, H = int((x1 - x0) * scale), int((y1 - y0) * scale)
    im = Image.new('RGB', (W, H + 58), 'white')
    dr = ImageDraw.Draw(im)
    for g in range(int(np.floor(x0 / 10) * 10), int(x1) + 1, 10):
        X = (g - x0) * scale
        dr.line([(X, 0), (X, H)], fill=(228, 228, 228)); dr.text((X + 2, 2), str(g), fill=(130, 130, 130))
    for g in range(int(np.floor(y0 / 10) * 10), int(y1) + 1, 10):
        Y = H - (g - y0) * scale
        dr.line([(0, Y), (W, Y)], fill=(228, 228, 228)); dr.text((2, Y + 2), str(g), fill=(130, 130, 130))
    P = lambda p: ((p[ax[0]] - x0) * scale, H - (p[ax[1]] - y0) * scale)
    legend = {}
    for link, name, tri in geom.place(robot or parts(variant), geom.Robot().frames(q)):
        base = name.split(' (')[0]
        if base in skip:
            continue
        s = geom.section(tri, ai, val)
        if len(s):
            u, v = s[:, :, ax[0]], s[:, :, ax[1]]
            s = s[np.all((u >= x0) & (u <= x1) & (v >= y0) & (v <= y1), axis=1)]
        if not len(s):
            continue
        c = legend.setdefault(base, COLS[len(legend) % len(COLS)])
        for a, b in s:
            dr.line([P(a), P(b)], fill=c, width=2)
    for it in items or []:
        lo, hi = np.array(it['lo']), np.array(it['hi'])
        if lo[ai] <= val <= hi[ai]:
            a, b = P(lo), P(hi)
            dr.rectangle([min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])],
                         outline=(0, 0, 0), fill={'pcb': (60, 140, 80), 'part': (120, 190, 130), 'plug': (250, 220, 120),
                                                  'cable': (250, 160, 60), 'lead': (220, 60, 60), 'solder': (150, 150, 150)}.get(it['kind'], (200, 200, 200)))
    x, y = 4, H + 4
    for n, c in legend.items():
        if x + 7 * min(len(n), 24) > W:
            x, y = 4, y + 13
        dr.text((x, y), n[:24], fill=c)
        x += 7 * min(len(n), 24) + 12
    dr.text((W - 160, H - 14), '%s  %s = %g mm' % (variant, axis, val), fill=(0, 0, 0))
    im.save(out)


if __name__ == '__main__':
    a = sys.argv[1:]
    sc = float(a[a.index('--scale') + 1]) if '--scale' in a else 8
    a = [s for i, s in enumerate(a) if s != '--scale' and (i == 0 or a[i - 1] != '--scale')]
    box = [tuple(float(v) for v in a[4].split(',')), tuple(float(v) for v in a[5].split(','))] if len(a) > 5 else None
    import plugs, sweep
    draw(a[0], a[1], float(a[2]), a[3], box, sc, items=plugs.items(a[0]), robot=sweep.robot_parts(a[0]))
