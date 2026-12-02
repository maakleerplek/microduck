"""Read a MuJoCo MJCF (onshape-to-robot export) and emit a SolidCraft command script that inserts the
meshes of selected bodies at their world placement (all joints at zero), in millimetres.

usage: mjcf_asm.py robot.xml out_script.json --root BODY [--depth N] [--frame BODY] [--skip mesh,mesh]
"""
import sys, json, os, argparse
import xml.etree.ElementTree as ET
import numpy as np


def q2m(q):
    w, x, y, z = q
    n = (w * w + x * x + y * y + z * z) ** 0.5
    w, x, y, z = w / n, x / n, y / n, z / n
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def tf(el):
    T = np.eye(4)
    T[:3, 3] = [float(v) for v in (el.get('pos') or '0 0 0').split()]
    T[:3, :3] = q2m([float(v) for v in (el.get('quat') or '1 0 0 0').split()])
    return T


def collect(xml, root, depth=0, frame=None, skip=()):
    r = ET.parse(xml).getroot()
    files = {(m.get('name') or os.path.splitext(m.get('file'))[0]): m.get('file') for m in r.find('asset').findall('mesh')}
    out, frames = [], {}

    def walk(b, T, inside, d):
        T = T @ tf(b)
        frames[b.get('name')] = T
        here = inside or b.get('name') == root
        if here:
            for g in b.findall('geom'):
                if g.get('mesh') and g.get('mesh') not in skip and (g.get('class') or 'visual') == 'visual':
                    out.append((b.get('name'), g.get('mesh'), files[g.get('mesh')], T @ tf(g)))
        for c in b.findall('body'):
            if not here or d < depth:
                walk(c, T, here, d + 1 if here else d)
            else:
                frames[c.get('name')] = T @ tf(c)
    for b in r.find('worldbody').findall('body'):
        walk(b, np.eye(4), False, 0)
    F = np.linalg.inv(frames[frame or root])
    return [(b, m, f, F @ T) for b, m, f, T in out], {k: F @ v for k, v in frames.items()}


def script(parts, meshdir):
    cmds, seen = [], {}
    for b, m, f, T in parts:
        seen[m] = seen.get(m, 0) + 1
        name = m if seen[m] == 1 else '%s_%d' % (m, seen[m])
        M = T.copy()
        M[:3, 3] *= 1000.0
        cmds.append({"command": "file.insert_mesh", "params": {"path": os.path.join(meshdir, f), "units": "m", "name": name}})
        cmds.append({"command": "occurrence.move", "params": {"occurrence": name, "space": "world",
                                                               "to_matrix": [round(float(v), 6) for v in M[:3, :].reshape(-1)],
                                                               "tolerance": 1e-4, "move_grounded": True}})
    return cmds


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('xml'); ap.add_argument('out')
    ap.add_argument('--root', required=True); ap.add_argument('--depth', type=int, default=0)
    ap.add_argument('--frame'); ap.add_argument('--skip', default='')
    a = ap.parse_args()
    parts, frames = collect(a.xml, a.root, a.depth, a.frame, tuple(s for s in a.skip.split(',') if s))
    json.dump({"commands": script(parts, os.path.join(os.path.dirname(os.path.abspath(a.xml)), 'assets'))}, open(a.out, 'w'), indent=1)
    for b, m, f, T in parts:
        print('%-14s %-40s at %s mm' % (b, m, np.round(T[:3, 3] * 1000, 1)))
