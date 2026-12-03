"""HD-1910 (kryakva) head: clearance of the head board's top corners to the top head shell, and an internally
trimmed copy of the shell.

usage: head_trim.py        (after fit.py hd1910) writes cad/results/head_trim.txt and
                           cad/hd1910/top_head_shell_trimmed.step / .3mf

The head board has the Pi Zero outline (3 mm corner radius). In the clone's head its top corners come within reach of
the inside of the top head shell. Two ways out, both reported:
  - board: a larger radius on the two top corners (computed here for 0.5 mm clearance; a board change, not made here)
  - shell: remove material inside the shell around each top corner (cylinder of corner radius + CLEAR along X through
    the board's thickness + CLEAR each side). Only the inside surface changes; the wall that remains is reported.
The trimmed shell is derived from kryakva's top_head_shell (AleksWolf, CC BY-NC-SA 4.0).
"""
import json, os, subprocess, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fit, geom, plugs, sections

CLEAR = 0.5
OUT = os.path.join(HERE, '..', 'hd1910', 'top_head_shell_trimmed')


def corners():
    """Top-corner arcs of the head board from Edge.Cuts: [(centre KiCad x, y, radius)] for the two arcs nearest the top."""
    t = plugs.sx.parse(open(os.path.join(fit.HW, 'head', 'microduck_head.kicad_pcb')).read())
    arcs = []
    for g in t:
        if isinstance(g, list) and g and g[0] == 'gr_arc' and plugs.sx.first(g, 'layer')[1] == 'Edge.Cuts':
            p = [np.array([float(v) for v in plugs.sx.first(g, k)[1:3]]) for k in ('start', 'mid', 'end')]
            # circle through three points
            a, b, c = p
            d = 2 * (a[0] * (b[1] - c[1]) + b[0] * (c[1] - a[1]) + c[0] * (a[1] - b[1]))
            ux = ((a @ a) * (b[1] - c[1]) + (b @ b) * (c[1] - a[1]) + (c @ c) * (a[1] - b[1])) / d
            uy = ((a @ a) * (c[0] - b[0]) + (b @ b) * (a[0] - c[0]) + (c @ c) * (b[0] - a[0])) / d
            arcs.append((ux, uy, float(np.hypot(*(a - (ux, uy))))))
    return sorted(arcs, key=lambda a: a[1])[:2]          # smallest KiCad y = top edge


def corner_report(variant):
    """[(corner centre world, radius, inside-surface distance from the arc, wall, radius needed)] for one variant."""
    M = plugs.placement(variant, 'head')
    sb = plugs.step_bodies('head')
    pcb_lo, pcb_hi = [v for k, v in sb.items() if k.endswith('_PCB')][0]
    xb0 = (M[:, :3] @ np.array([0, 0, pcb_lo[2]]) + M[:, 3])[0]
    xb1 = (M[:, :3] @ np.array([0, 0, pcb_hi[2] + 0.08]) + M[:, 3])[0]
    shell = np.vstack([t for l, n, t in geom.place(sections.parts(variant), geom.Robot().frames()) if n == 'top_head_shell'])
    pts = np.vstack([geom.section(shell, 0, x).reshape(-1, 3) for x in np.linspace(xb0, xb1, 5)])
    out = []
    for kx, ky, r in corners():
        c = M[:, :3] @ np.array([kx, -ky, 0]) + M[:, 3]
        side = np.sign(c[1])
        q = pts[np.sign(pts[:, 1]) == side][:, 1:]
        d = np.hypot(q[:, 0] - c[1], q[:, 1] - c[2])
        corner_pt = np.array([c[1] + side * r, c[2] + r])
        need = next((rr for rr in np.arange(r, 15.01, 0.25)
                     if np.min(np.hypot(q[:, 0] - (corner_pt[0] - side * rr), q[:, 1] - (corner_pt[1] - rr))) - rr >= CLEAR), None)
        out.append((c, r, float(d.min()) - r, need))
    return out


def xl330_corners():
    L = ['XL330 head (meshes only, report): board top corners vs the inside of top_head_shell']
    for c, r, gap, need in corner_report('xl330'):
        L.append('corner at y %+.1f z %.1f (radius %.1f): inside surface %.2f mm from the arc (%s); radius for %.1f mm clearance: %s'
                 % (c[1], c[2], r, gap, 'overlap' if gap < 0 else 'clear', CLEAR, '%.2f mm' % need if need else '> 15 mm'))
    return L


def main():
    M = plugs.placement('hd1910', 'head')
    sb = plugs.step_bodies('head')
    pcb_lo, pcb_hi = [v for k, v in sb.items() if k.endswith('_PCB')][0]
    xb0 = (M[:, :3] @ np.array([0, 0, pcb_lo[2]]) + M[:, 3])[0]
    xb1 = (M[:, :3] @ np.array([0, 0, pcb_hi[2] + 0.08]) + M[:, 3])[0]   # the export's substrate is 0.08 thin
    _, (ex0, ey0, ex1, ey1) = plugs.pcb('head')
    shell = [t for l, n, t in geom.place(sections.parts('hd1910'), geom.Robot().frames()) if n == 'top_head_shell'][0]
    pts = np.vstack([geom.section(shell, 0, x).reshape(-1, 3) for x in np.linspace(xb0, xb1, 5)])
    L = xl330_corners()
    L.append('HD-1910 head: board top corners vs the inside of top_head_shell (mesh sections through the board thickness)')
    cuts = []
    for kx, ky, r in corners():
        c = M[:, :3] @ np.array([kx, -ky, 0]) + M[:, 3]            # corner centre, world y z
        side = np.sign(c[1])
        q = pts[np.sign(pts[:, 1]) == side][:, 1:]
        d = np.hypot(q[:, 0] - c[1], q[:, 1] - c[2])
        k = int(np.argmin(d))
        ray = (q[k] - c[1:]) / d[k]
        proj = (q - c[1:]) @ ray
        perp = np.abs((q - c[1:]) @ np.array([-ray[1], ray[0]]))
        wall = proj[(perp < 0.35) & (proj > d[k] + 0.3)]
        outer = float(wall.min()) if len(wall) else float('nan')
        # radius needed for CLEAR: centre moves inwards along the corner's bisector
        corner_pt = np.array([c[1] + side * r, c[2] + r])          # sharp corner of the outline (world y, z)
        need = None
        for rr in np.arange(r, 15.01, 0.25):
            cc = corner_pt - np.array([side * rr, rr])
            if np.min(np.hypot(q[:, 0] - cc[0], q[:, 1] - cc[1])) - rr >= CLEAR:
                need = rr
                break
        L.append('corner at y %+.1f z %.1f (radius %.1f): inside surface %.2f mm from the arc (%s), shell wall there %.1f mm; '
                 'radius for %.1f mm clearance: %s' % (c[1], c[2], r, d[k] - r, 'overlap' if d[k] < r else 'clear', outer - d[k],
                                                       CLEAR, '%.2f mm' % need if need else '> 15 mm'))
        trim = r + CLEAR - d[k]
        if trim > 0:
            L.append('    shell trim: %.2f mm deep, leaves a %.1f mm wall' % (trim, outer - (r + CLEAR)))
            cuts.append({"command": "solid.cylinder", "params": {"base": [round(xb0 - CLEAR, 3), round(float(c[1]), 3), round(float(c[2]), 3)],
                                                                 "axis": [1, 0, 0], "diameter": round(2 * (r + CLEAR), 3),
                                                                 "height": round(xb1 - xb0 + 2 * CLEAR, 3), "operation": "cut",
                                                                 "targets": ["top_head_shell"], "name": "CornerTrim%d" % len(cuts)}})
    if cuts:
        cmds = [{"command": "inspect.measure", "params": {"bodies": ["top_head_shell"]}}] + cuts + [
            {"command": "inspect.measure", "params": {"bodies": ["top_head_shell"]}},
            {"command": "inspect.clearance", "params": {"bodies": ["microduck_head_PCB"], "against": ["top_head_shell"], "clearance": 1.0}},
            {"command": "file.export_step", "params": {"path": os.path.abspath(OUT + '.step'), "bodies": ["top_head_shell"]}},
            {"command": "file.export_3mf", "params": {"path": os.path.abspath(OUT + '.3mf'), "bodies": ["top_head_shell"], "quality": "standard"}}]
        r = fit.run(cmds, 'hd1910_headtrim.sc', 'hd1910_fit.sc', '_ht_res.json', ['--validation', 'off'])
        m0 = [x for x in r if isinstance(x, dict) and 'bodies' in x and isinstance(x['bodies'], list)]
        vol = [b['volume_mm3'] for x in m0 for b in x['bodies'] if isinstance(b, dict) and b.get('name') == 'top_head_shell']
        cl = [x for x in r if isinstance(x, dict) and ('overlaps' in x or 'near' in x)]
        closed = [b.get('closed') for x in m0 for b in x['bodies'] if isinstance(b, dict) and b.get('name') == 'top_head_shell']
        if len(vol) >= 2:
            L.append('trimmed shell (SolidCraft): volume %.1f -> %.1f mm3 (%.2f mm3 removed), closed: %s' % (vol[0], vol[-1], vol[0] - vol[-1], closed[-1]))
        if cl:
            c = cl[0]
            L.append('head PCB vs trimmed shell: %d overlaps, nearest %s' % (len(c.get('overlaps', [])),
                     ', '.join('%.2f mm' % o['distance_mm'] for o in sorted(c.get('near', []), key=lambda o: o['distance_mm'])[:3]) or 'none within 1 mm'))
        L.append('written: cad/hd1910/top_head_shell_trimmed.step, .3mf')
    open(os.path.join(plugs.RES, 'head_trim.txt'), 'w').write('\n'.join(L) + '\n')
    print('\n'.join(L))


if __name__ == '__main__':
    main()
