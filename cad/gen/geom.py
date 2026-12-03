"""Triangle meshes of both robot variants in the trunk frame (mm), with the leg joints set to any angle.

xl330  : Pollen's meshes, placed from the MJCF (robot_walk.xml).
hd1910 : the kryakva STEP assembly, tessellated by SolidCraft (cad/build/bl/hd1910.obj, see blender_inputs.sh).
         Its joint axes coincide with the MJCF's (checked on the bearing seats: hip yaw at (6, +-17.5), roll along X at
         z -17.5, pitch along Y at x 4 / z -17.5, knee at x -31.8 / z -39.5), so the same kinematics move its parts.
"""
import os, struct, sys
import xml.etree.ElementTree as ET
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fit, mjcf_asm

OBJ_B = os.path.join(fit.B, 'bl', 'hd1910.obj')
LEG_JOINTS = {s: ['%s_hip_yaw' % s, '%s_hip_roll' % s, '%s_hip_pitch' % s, '%s_knee' % s, '%s_ankle' % s] for s in ('left', 'right')}


# ---------------------------------------------------------------- loading
def load_stl(p):
    fh = open(p, 'rb')
    fh.read(80)
    n = struct.unpack('<I', fh.read(4))[0]
    d = np.frombuffer(fh.read(n * 50), dtype=np.dtype([('n', '<3f4'), ('v', '<9f4'), ('a', '<u2')]))
    return d['v'].reshape(-1, 3, 3).astype(float)


def load_obj(p, keep=None):
    """{object name: triangles (n, 3, 3)} from an OBJ with global vertex indices. keep(name) -> bool filters objects."""
    verts, out, name, faces = [], {}, None, []

    def flush():
        if name is not None and faces and (keep is None or keep(name)):
            out[name] = np.array(faces, dtype=np.int64) - 1
    with open(p) as fh:
        for line in fh:
            c = line[:2]
            if c == 'v ':
                verts.append(line[2:])
            elif c == 'f ':
                if keep is None or keep(name):
                    faces.append([int(t.split('/')[0]) for t in line[2:].split()[:3]])
            elif c == 'o ':
                flush()
                name, faces = line[2:].strip(), []
    flush()
    V = np.array([np.array(s.split(), float) for s in verts]) if verts else np.zeros((0, 3))
    return {k: V[f] for k, f in out.items()}


# ---------------------------------------------------------------- kinematics
def _axis_rot(axis, q):
    a = np.asarray(axis, float)
    a = a / np.linalg.norm(a)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    R = np.eye(4)
    R[:3, :3] = np.eye(3) + np.sin(q) * K + (1 - np.cos(q)) * K @ K
    return R


class Robot:
    """MJCF kinematic tree. frames(q) -> {body: 4x4 in the trunk frame, metres}."""

    def __init__(self, xml=fit.MJCF):
        self.root = ET.parse(xml).getroot()
        self.joint = {}       # joint name -> (body, axis, (lo, hi))
        self.body_joint = {}
        for b in self.root.iter('body'):
            j = b.find('joint')
            if j is not None:
                rng = tuple(float(v) for v in j.get('range').split())
                self.joint[j.get('name')] = (b.get('name'), [float(v) for v in j.get('axis').split()], rng)
                self.body_joint[b.get('name')] = j.get('name')
        self.parent = {}
        for b in self.root.iter('body'):
            for c in b.findall('body'):
                self.parent[c.get('name')] = b.get('name')

    def frames(self, q=None):
        q = q or {}
        out = {}

        def walk(b, T):
            T = T @ mjcf_asm.tf(b)
            j = b.find('joint')
            if j is not None:
                T = T @ _axis_rot([float(v) for v in j.get('axis').split()], q.get(j.get('name'), 0.0))
            out[b.get('name')] = T
            for c in b.findall('body'):
                walk(c, T)
        for b in self.root.find('worldbody').findall('body'):
            walk(b, np.eye(4))
        F = np.linalg.inv(out['trunk_base'])
        return {k: F @ v for k, v in out.items()}

    def link_of(self, body):
        """The moving link (MJCF body) a body belongs to: itself."""
        return body

    def chain(self, body):
        c = []
        while body in self.parent:
            c.append(body)
            body = self.parent[body]
        return c[::-1]


TRUNK_MOD = os.path.join(fit.B, 'trunk_base_xl330.stl')


def xl330_parts():
    """[(link, mesh name, triangles in the link frame, mm)] for every visual mesh of the original robot."""
    rob = Robot()
    F0 = rob.frames()
    parts, _ = mjcf_asm.collect(fit.MJCF, 'trunk_base', 99)
    A = os.path.join(os.path.dirname(fit.MJCF), 'assets')
    out, cache = [], {}
    for body, mesh, f, T in parts:
        if mesh == 'trunk_base' and os.path.exists(TRUNK_MOD):
            # the modified trunk base with the longer cable slot (trunk_base_xl330.py), in the trunk frame, mm
            Fi = np.linalg.inv(F0[body])
            tri = (load_stl(TRUNK_MOD) / 1000.0) @ Fi[:3, :3].T + Fi[:3, 3]
            out.append((body, mesh, tri * 1000.0))
            continue
        if f not in cache:
            cache[f] = load_stl(os.path.join(A, f))
        L = np.linalg.inv(F0[body]) @ T            # mesh -> link frame
        tri = cache[f] @ L[:3, :3].T + L[:3, 3]
        out.append((body, mesh, tri * 1000.0))
    return rob, out


def hd1910_parts(rob=None, obj=OBJ_B):
    """Same for the kryakva assembly: every OBJ object is given to the MJCF link whose original (XL330) parts are
    closest to it at rest, then expressed in that link's frame."""
    rob = rob or Robot()
    F0 = rob.frames()
    _, ref = xl330_parts()
    # reference clouds per link, in the trunk frame at rest
    clouds = {}
    for link, mesh, tri in ref:
        T = F0[link].copy(); T[:3, 3] *= 1000
        clouds.setdefault(link, []).append(tri.reshape(-1, 3) @ T[:3, :3].T + T[:3, 3])
    from scipy.spatial import cKDTree
    trees = {k: cKDTree(np.vstack(v)) for k, v in clouds.items()}
    objs = load_obj(obj)
    out = []
    for name, tri in objs.items():
        pts = tri.reshape(-1, 3)
        pts = pts[np.random.default_rng(0).choice(len(pts), min(len(pts), 3000), replace=False)]
        score = {k: np.median(t.query(pts)[0]) for k, t in trees.items()}
        link = min(score, key=score.get)
        T = F0[link].copy(); T[:3, 3] *= 1000
        Ti = np.linalg.inv(T)
        out.append((link, name, tri @ Ti[:3, :3].T + Ti[:3, 3]))
    return rob, out


def place(parts, frames):
    """Parts (link-frame triangles, mm) -> trunk-frame triangles for the given frames (metres)."""
    res = []
    for link, name, tri in parts:
        T = frames[link].copy(); T[:3, 3] *= 1000
        res.append((link, name, tri @ T[:3, :3].T + T[:3, 3]))
    return res


def sample(tri, step=0.7):
    """Points on the triangles, no surface point farther than about step/2 from one of them."""
    e = np.maximum(np.linalg.norm(tri[:, 1] - tri[:, 0], axis=1), np.maximum(np.linalg.norm(tri[:, 2] - tri[:, 1], axis=1),
                                                                             np.linalg.norm(tri[:, 0] - tri[:, 2], axis=1)))
    n = np.clip(np.ceil(e / step).astype(int), 1, 60)
    pts = [tri.reshape(-1, 3)]
    for k in np.unique(n):
        if k == 1:
            continue
        t = tri[n == k]
        i, j = np.meshgrid(np.arange(k + 1), np.arange(k + 1))
        m = (i + j) <= k
        a, b = i[m] / k, j[m] / k
        pts.append((t[:, None, 0] * (1 - a - b)[None, :, None] + t[:, None, 1] * a[None, :, None] + t[:, None, 2] * b[None, :, None]).reshape(-1, 3))
    return np.unique(np.round(np.vstack(pts), 3), axis=0)


def box_distance(pts, lo, hi):
    """Signed distance of points to an axis-aligned box: positive outside, negative (depth) inside."""
    d = np.maximum(lo - pts, pts - hi)
    out = np.linalg.norm(np.maximum(d, 0), axis=1)
    inside = np.max(d, axis=1)
    return np.where(inside > 0, out, inside)


def section(tris, axis, val):
    """Segments where a plane cuts triangles."""
    d = tris[:, :, axis] - val
    s = np.sign(d)
    m = (s.min(1) < 0) & (s.max(1) > 0)
    t, d = tris[m], d[m]
    segs = []
    for tt, dd in zip(t, d):
        p = []
        for i in range(3):
            a, b = dd[i], dd[(i + 1) % 3]
            if (a > 0) != (b > 0):
                p.append(tt[i] + a / (a - b) * (tt[(i + 1) % 3] - tt[i]))
        if len(p) == 2:
            segs.append(p)
    return np.array(segs).reshape(-1, 2, 3)
