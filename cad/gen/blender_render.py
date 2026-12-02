"""Render the MicroDuck with its two boards in Blender (Cycles).

usage: blender -b --python blender_render.py -- <xl330|hd1910|boards> [shot ...] [--samples N] [--scale S]

Inputs are in cad/build/bl (see cad/README.md): scene.json from blender_prep.py, head.glb / body.glb from
KiCad, hd1910.obj and ps_<variant>.stl from SolidCraft. Output goes to docs/img/render_*.jpg.
Scene units are metres; the robot stands in its trunk frame (+X forward, +Z up).
"""
import bpy, bmesh, json, math, os, re, sys
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
BL = os.path.join(HERE, '..', 'build', 'bl')
OUT = os.path.join(HERE, '..', '..', 'docs', 'img')
argv = sys.argv[sys.argv.index('--') + 1:]
VARIANT = argv[0]
SAMPLES = int(argv[argv.index('--samples') + 1]) if '--samples' in argv else 192
SCALE = float(argv[argv.index('--scale') + 1]) if '--scale' in argv else 1.0
SHOTS = [a for a in argv[1:] if not a.startswith('--') and not a.replace('.', '').isdigit()]
SCENE = json.load(open(os.path.join(BL, 'scene.json')))
# parts of the donor robots that the two boards replace
REPLACED = {'radxa_zero_3w_simplified', 'zero clamp', 'camera_8m_219_simplified', 'uc01_simple', 'max98357a_module_simplified',
            'tof_vl53l8cx_board_simplified', 'mic_ics43434_round_simplified', 'imu_lsm6dsv16x_module_simplified',
            'power_board_simplified', 'pcb__raspberry_pi_zero_2_w', 'elec_rpi_robot_hat_pcb', 'lens', 'm12_lens_holder',
            'power_support'}      # the battery contact board (banana_pcb_locker) stays


# ---------------------------------------------------------------- materials
def mat(name, color, rough=0.45, metal=0.0, alpha=1.0, coat=0.0, trans=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*color, 1)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    p.inputs['Alpha'].default_value = alpha
    p.inputs['Coat Weight'].default_value = coat
    p.inputs['Transmission Weight'].default_value = trans
    m.blend_method = 'BLEND' if alpha < 1 else 'OPAQUE'
    return m


def materials():
    return {
        'shell': mat('shell', (0.86, 0.85, 0.82), 0.38, coat=0.25),
        'face': mat('face', (0.012, 0.012, 0.015), 0.12, coat=0.6),
        'eye': mat('eye', (0.01, 0.01, 0.012), 0.05, coat=1.0),
        'beak': mat('beak', (1.0, 0.22, 0.0), 0.45),
        'rubber': mat('rubber', (0.03, 0.03, 0.032), 0.75),
        'structure': mat('structure', (0.62, 0.63, 0.65), 0.5),
        'servo': mat('servo', (0.022, 0.023, 0.026), 0.36, coat=0.15),
        'steel': mat('steel', (0.72, 0.73, 0.75), 0.22, metal=1.0),
        'battery': mat('battery', (0.06, 0.06, 0.065), 0.55),
        'support': mat('support', (0.62, 0.63, 0.65), 0.5),
        'glass': mat('glass', (0.55, 0.70, 0.85), 0.06, alpha=0.10, coat=0.3),
    }


def kind(name):
    n = name.lower()
    if 'face_part' in n:
        return 'face'
    if 'shell' in n:
        return 'shell'
    if 'noenoeil' in n:
        return 'eye'
    if 'jaw' in n or 'soft_mouth' in n or n.startswith('foot'):
        return 'beak'
    if n.startswith('sole'):
        return 'rubber'
    if n.startswith('xl330') or n.startswith('hd1910'):
        return 'servo'
    if 'seeed_bearing' in n or re.match(r'bearing_\d', n):
        return 'steel'
    if n.startswith('np') or 'speaker' in n:
        return 'battery'
    return 'structure'


# ---------------------------------------------------------------- geometry
def smooth(ob, angle=40):
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6 if max(ob.dimensions) < 1 else 1e-3)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(angle))


def new_objects(fn):
    before = set(bpy.data.objects)
    fn()
    return [o for o in bpy.data.objects if o not in before]


def base(name):
    return re.sub(r'(\.\d+| \(.*\))+$', '', name).strip()


def load_robot(variant, mats):
    """Returns {object: kind}."""
    robot = {}
    if variant == 'xl330':
        for p in SCENE['xl330_parts']:
            if p['name'] in REPLACED:
                continue
            ob = new_objects(lambda: bpy.ops.wm.stl_import(filepath=p['stl']))[0]
            ob.matrix_world = Matrix(p['matrix'])
            ob.name = p['name']
            robot[ob] = kind(p['name'])
    else:
        obs = new_objects(lambda: bpy.ops.wm.obj_import(filepath=os.path.join(BL, 'hd1910.obj'), forward_axis='Y', up_axis='Z'))
        for ob in obs:
            if ob.type != 'MESH' or base(ob.name) in REPLACED:
                bpy.data.objects.remove(ob)
                continue
            ob.matrix_world = Matrix.Scale(0.001, 4) @ ob.matrix_world
            robot[ob] = kind(ob.name)
    ps = new_objects(lambda: bpy.ops.wm.stl_import(filepath=os.path.join(BL, 'ps_%s.stl' % variant)))[0]
    ps.matrix_world = Matrix.Scale(0.001, 4)
    ps.name = 'power_support_pcb'
    robot[ps] = 'support'
    bpy.context.view_layer.update()
    for ob, k in robot.items():
        smooth(ob)
        ob.data.materials.clear()
        ob.data.materials.append(mats[k])
    return robot


def load_board(which, m34=None):
    """Import a KiCad GLB. m34 = row-major 3x4 placement in mm (as fit.py); None leaves it lying flat."""
    obs = new_objects(lambda: bpy.ops.import_scene.gltf(filepath=os.path.join(BL, which + '.glb')))
    root = bpy.data.objects.new(which + '_pcb', None)
    bpy.context.scene.collection.objects.link(root)
    for o in obs:
        if o.parent is None:
            o.parent = root
    if m34:
        M = Matrix([m34[0:4], m34[4:8], m34[8:12], [0, 0, 0, 1]])
        M.translation *= 0.001
        root.matrix_world = M
    bpy.context.view_layer.update()
    meshes = [o for o in obs if o.type == 'MESH']
    for m in {s.material for o in meshes for s in o.material_slots if s.material}:
        p = m.node_tree.nodes.get('Principled BSDF') if m.use_nodes else None
        if p and p.inputs['Alpha'].default_value < 0.999:        # solder mask: keep it see-through but not milky
            p.inputs['Roughness'].default_value = 0.3
            p.inputs['Base Color'].default_value = (0.005, 0.11, 0.045, 1)
            p.inputs['Alpha'].default_value = 0.97
    return root, meshes


def bbox(obs):
    lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    for o in obs:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            lo = Vector(map(min, lo, w)); hi = Vector(map(max, hi, w))
    return lo, hi


# ---------------------------------------------------------------- studio
def studio(floor_z, size):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    try:
        prefs.compute_device_type = 'METAL'
        prefs.get_devices()
        for d in prefs.devices:
            d.use = True
        sc.cycles.device = 'GPU'
    except Exception as e:
        print('GPU not used:', e)
    sc.cycles.samples = SAMPLES
    sc.cycles.use_denoising = True
    sc.cycles.transparent_max_bounces = 48
    sc.cycles.max_bounces = 10
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.render.image_settings.file_format = 'JPEG'
    sc.render.image_settings.quality = 90
    # backdrop colour for the camera, soft white light for everything else
    w = bpy.data.worlds.new('w')
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes['Background']
    cam_bg = nt.nodes.new('ShaderNodeBackground')
    cam_bg.inputs['Color'].default_value = (0.62, 0.66, 0.72, 1)
    bg.inputs['Color'].default_value = (1, 1, 1, 1)
    bg.inputs['Strength'].default_value = 0.22
    lp, mix = nt.nodes.new('ShaderNodeLightPath'), nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(lp.outputs['Is Camera Ray'], mix.inputs['Fac'])
    nt.links.new(bg.outputs['Background'], mix.inputs[1])
    nt.links.new(cam_bg.outputs['Background'], mix.inputs[2])
    nt.links.new(mix.outputs['Shader'], nt.nodes['World Output'].inputs['Surface'])
    bpy.ops.mesh.primitive_plane_add(size=size * 60, location=(0, 0, floor_z))
    floor = bpy.context.object
    floor.is_shadow_catcher = True
    return floor


def lights(target, r):
    for o in [o for o in bpy.data.objects if o.type == 'LIGHT']:
        bpy.data.objects.remove(o)

    def area(az, el, dist, size, power, col=(1, 1, 1)):
        d = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
        L = bpy.data.lights.new('L', 'AREA')
        L.shape = 'DISK'; L.size = size * r; L.energy = power * r * r; L.color = col
        o = bpy.data.objects.new('L', L)
        bpy.context.scene.collection.objects.link(o)
        o.location = target + d * dist * r
        o.rotation_euler = (target - o.location).to_track_quat('-Z', 'Y').to_euler()
    return area


def camera(target, az, el, r, lens=85, res=(1600, 1600), margin=1.12):
    sc = bpy.context.scene
    cam = sc.camera
    if cam is None:
        cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
        sc.collection.objects.link(cam)
        sc.camera = cam
    cam.data.lens = lens
    cam.data.sensor_width = 36
    sc.render.resolution_x, sc.render.resolution_y = int(res[0] * SCALE), int(res[1] * SCALE)
    fov = 2 * math.atan(18 / lens) * min(1.0, res[1] / res[0])
    dist = r * margin / math.sin(fov / 2)
    az, el = math.radians(az), math.radians(el)
    d = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
    cam.location = target + d * dist
    cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
    cam.data.clip_start, cam.data.clip_end = dist / 100, dist * 20
    return az, el


def light_rig(target, r, az_deg):
    a = lights(target, r)
    az = math.radians(az_deg)
    a(az + 0.75, 0.85, 3.2, 2.6, 300)                       # key, high and to one side
    a(az - 0.95, 0.35, 3.4, 3.2, 70, (0.92, 0.96, 1.0))    # fill
    a(az + 2.7, 0.6, 3.4, 2.0, 200, (1.0, 0.95, 0.88))      # rim from behind


def render(name):
    bpy.context.scene.render.filepath = os.path.join(OUT, 'render_%s.jpg' % name)
    bpy.ops.render.render(write_still=True)
    print('RENDERED', name)


def setmat(robot, mats, glass=(), hide=()):
    for ob, k in robot.items():
        ob.hide_render = ob in hide
        ob.data.materials.clear()
        ob.data.materials.append(mats['glass'] if k in glass else mats[k])
        ob.visible_shadow = k not in glass


# ---------------------------------------------------------------- shots
def robot_shots(variant):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = materials()
    robot = load_robot(variant, mats)
    hroot, hmesh = load_board('head', SCENE['head'][variant])
    broot, bmesh_ = load_board('body', SCENE['body'])
    lo, hi = bbox(robot)
    studio(lo.z, (hi - lo).length)
    c = (lo + hi) / 2
    R = (hi - lo).length / 2
    want = lambda s: not SHOTS or s in SHOTS
    if want('hero'):
        setmat(robot, mats)
        camera(c, 38, 10, R, res=(1600, 2000), margin=1.02)
        light_rig(c, R, 38)
        render('%s_hero' % variant)
    if want('xray'):
        setmat(robot, mats, glass=('shell', 'face', 'eye'))
        camera(c, 38, 10, R, res=(1600, 2000), margin=1.02)
        light_rig(c, R, 38)
        render('%s_xray' % variant)
    if want('head'):
        setmat(robot, mats, glass=('shell', 'face', 'eye'))
        hl, hh = bbox(hmesh)
        hc, hr = (hl + hh) / 2, (hh - hl).length / 2
        camera(hc, 28, 12, hr * 1.25, res=(1800, 1350))
        light_rig(hc, hr * 2.2, 28)
        render('%s_head' % variant)
    if want('body'):
        bl_, bh_ = bbox(bmesh_)
        bc, br = (bl_ + bh_) / 2, (bh_ - bl_).length / 2
        # legs and hips in front of the board are left out so the board can be seen
        hide = {ob for ob, k in robot.items() if k not in ('support', 'battery', 'shell')
                and bbox([ob])[1].z < 0.004 and bbox([ob])[1].x > bc.x - 0.004}
        setmat(robot, mats, hide=hide)
        camera(bc + Vector((0, 0, 0.012)), 32, 4, br * 1.75, res=(1800, 1350))
        light_rig(bc, br * 3.0, 32)
        render('%s_body' % variant)


def board_shots():
    for which, az in (('head', -62), ('body', -58)):
        if SHOTS and which not in SHOTS:
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        root, meshes = load_board(which)
        lo, hi = bbox(meshes)
        floor = studio(lo.z - 0.0002, (hi - lo).length)
        c, R = (lo + hi) / 2, (hi - lo).length / 2
        camera(c, az, 38, R, lens=100, res=(1800, 1200), margin=1.05)
        light_rig(c, R, az)
        render('board_%s' % which)


if VARIANT == 'boards':
    board_shots()
else:
    robot_shots(VARIANT)
