"""MicroDuck KiCad generator: one netlist description -> .kicad_sch (+ .kicad_pcb via pcb.py).

Run with any python3 for schematics; PCB steps need KiCad's bundled python (pcbnew).
"""
import copy, math, uuid, json, os
from sx import parse, dump, find, first, Q

KSHARE = '/Applications/KiCad/KiCad.app/Contents/SharedSupport/'
_libcache = {}
LOCAL_LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lib')
NS = uuid.UUID('6d696372-6f64-7563-6b00-000000000001')


def uid(*key):
    return str(uuid.uuid5(NS, '/'.join(str(k) for k in key)))


def load_symbol(lib, name):
    """Return flattened (no 'extends') symbol s-expr named 'lib:name'."""
    t = _libcache.get(lib)
    if t is None:
        local = os.path.join(LOCAL_LIB, lib + '.kicad_sym')        # project symbols KiCad does not ship (lib/)
        t = _libcache[lib] = parse(open(local if os.path.exists(local) else KSHARE + 'symbols/' + lib + '.kicad_sym').read())
    syms = {s[1]: s for s in find(t, 'symbol')}
    s = syms[name]
    ext = first(s, 'extends')
    if ext:
        base = copy.deepcopy(syms[ext[1]])
        assert not first(base, 'extends')
        out = ['symbol', Q(lib + ':' + name)]
        out += [x for x in base[2:] if not (isinstance(x, list) and x[0] in ('property', 'symbol'))]
        out += find(s, 'property')
        for u in find(base, 'symbol'):
            u[1] = Q(name + u[1][len(ext[1]):])
            out.append(u)
        return out
    s = copy.deepcopy(s)
    s[1] = Q(lib + ':' + name)
    return s


class Pin:
    def __init__(self, num, name, typ, x, y, ang, unit):
        self.num, self.name, self.typ, self.x, self.y, self.ang, self.unit = num, name, typ, x, y, ang, unit


def sym_pins(sym):
    pins = []
    for u in find(sym, 'symbol'):
        unit = int(u[1].rsplit('_', 2)[1])
        for p in find(u, 'pin'):
            at = first(p, 'at')
            pins.append(Pin(str(first(p, 'number')[1]), str(first(p, 'name')[1]), p[1],
                            float(at[1]), float(at[2]), int(float(at[3])), unit))
    return pins


class Part:
    def __init__(self, ref, sym, value, fp, pins, block='misc', dnp=False, lcsc='', note='', mfr='', mpn='', opt=''):
        self.ref, self.value, self.fp, self.block, self.dnp, self.lcsc, self.note = ref, value, fp, block, dnp, lcsc, note
        # orderable part (manufacturer, part number) and assembly option group ('' = always fitted)
        self.mfr, self.mpn, self.opt = mfr, mpn, opt
        self.lib, self.name = sym.split(':')
        self.sym = load_symbol(self.lib, self.name)
        self.pins = sym_pins(self.sym)
        if fp is None:
            self.fp = [p[2] for p in find(self.sym, 'property') if p[1] == 'Footprint'][0]
        self.net = {}  # pin number -> net (None = no connect)
        nums = {p.num for p in self.pins}
        for k, v in pins.items():
            k = str(k)
            hits = [p for p in self.pins if p.num == k] or [p for p in self.pins if p.name == k]
            assert hits, '%s: no pin %s' % (ref, k)
            for p in hits:
                self.net[p.num] = v
        for p in self.pins:
            if p.num not in self.net:
                assert p.typ == 'no_connect', '%s: pin %s (%s) unassigned' % (ref, p.num, p.name)
                self.net[p.num] = None
        self.units = sorted({p.unit for p in self.pins if p.unit > 0}) or [1]


class Design:
    def __init__(self, name, title, rev='A'):
        self.name, self.title, self.rev = name, title, rev
        self.parts = []
        self.blocks = []  # (name, title)
        self.refs = set()
        # assembly variants: name -> option groups that are fitted (parts with opt='' are always fitted)
        self.variants = {}

    def block(self, name, title):
        self.blocks.append((name, title))
        self._cur = name

    def add(self, ref, sym, value, pins, fp=None, **kw):
        assert ref not in self.refs, ref
        self.refs.add(ref)
        p = Part(ref, sym, value, fp, pins, block=self._cur, **kw)
        self.parts.append(p)
        return p

    # convenience
    def R(self, ref, val, a, b, fp='Resistor_SMD:R_0603_1608Metric', **kw):
        return self.add(ref, 'Device:R', val, {1: a, 2: b}, fp, **kw)

    def C(self, ref, val, a, b='GND', fp='Capacitor_SMD:C_0603_1608Metric', **kw):
        return self.add(ref, 'Device:C', val, {1: a, 2: b}, fp, **kw)

    def nets(self):
        n = {}
        for p in self.parts:
            for num, net in p.net.items():
                if net:
                    n.setdefault(net, []).append((p.ref, num))
        return n

    def check(self):
        bad = {k: v for k, v in self.nets().items() if len(v) < 2}
        assert not bad, 'single-pin nets: %s' % bad

    # ---------------- schematic -----------------
    def write_sch(self, path, paper='A1', width=800.0):
        root = uid(self.name, 'root')
        libsyms = {}
        items = []
        G = 1.27

        def snap(v):
            return round(round(v / G) * G, 4)

        def text(s, x, y, size=1.27, bold=False):
            f = ['font', ['size', size, size]] + ([['bold', 'yes']] if bold else [])
            return ['text', Q(s), ['exclude_from_sim', 'no'], ['at', x, y, 0],
                    ['effects', f, ['justify', 'left', 'bottom']], ['uuid', Q(uid(self.name, 'txt', s, x, y))]]

        def prop(name, val, x, y, hide=False, just=None):
            e = ['effects', ['font', ['size', 1.27, 1.27]]]
            if just:
                e.append(['justify', just])
            if hide:
                e.append(['hide', 'yes'])
            return ['property', Q(name), Q(val), ['at', x, y, 0], e]

        cx, cy = 20.0, 30.0
        rowh = 0.0
        pwr_n = 0
        for bname, btitle in self.blocks:
            parts = [p for p in self.parts if p.block == bname]
            if not parts:
                continue
            # new block starts on a new row
            cy += rowh + (14 if rowh else 0)
            cx = 20.0
            rowh = 0.0
            by0 = cy
            items.append(text(btitle, cx, cy - 3, 2.5, True))
            cy += 4
            for p in parts:
                key = p.lib + ':' + p.name
                libsyms[key] = p.sym
                for unit in p.units:
                    pins = [q for q in p.pins if q.unit in (0, unit)]
                    # extents incl. stubs + labels
                    xs, ys = [0], [0]
                    geo = []
                    for q in pins:
                        net = p.net[q.num]
                        dx, dy = -math.cos(math.radians(q.ang)), math.sin(math.radians(q.ang))  # outward, sheet coords
                        dx, dy = round(dx), round(dy)
                        L = 2.54 + (len(net) * 1.1 + 1 if net else 1.5)
                        ex, ey = q.x, -q.y
                        xs += [ex, ex + dx * L]
                        ys += [ey, ey + dy * L]
                        geo.append((q, ex, ey, dx, dy, net))
                    two = len(p.pins) <= 2
                    minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)
                    if two:
                        maxx = max(maxx, 3 + max(len(p.ref), len(p.value)) * 1.1)
                        minx = min(minx, -3)
                    else:
                        miny -= 5
                    w, h = maxx - minx + 6, maxy - miny + 5
                    if cx + w > width and cx > 20:
                        cx = 20.0
                        cy += rowh + 4
                        rowh = 0.0
                    X, Y = snap(cx - minx + 3), snap(cy - miny + 2)
                    cx += w
                    rowh = max(rowh, h)
                    suid = uid(self.name, p.ref, unit)
                    s = ['symbol', ['lib_id', Q(key)], ['at', X, Y, 0], ['unit', unit],
                         ['exclude_from_sim', 'no'], ['in_bom', 'no' if (p.ref[0] in '#H' or p.ref.startswith('TP') or p.fp.startswith('Connector_Wire:')) else 'yes'],
                         ['on_board', 'no' if p.ref[0] == '#' else 'yes'], ['dnp', 'yes' if p.dnp else 'no'],
                         ['uuid', Q(suid)]]
                    if two:
                        s.append(prop('Reference', p.ref, X + 2.2, Y - 1.2, just='left'))
                        s.append(prop('Value', p.value, X + 2.2, Y + 1.4, just='left'))
                    else:
                        bx = min(q.x for q in pins) + 2.54
                        by = -max(q.y for q in pins) - 2.5
                        if any(q.ang in (90, 270) for q in pins):
                            by = min(-q.y for q in pins) + 1.0
                        s.append(prop('Reference', p.ref, X + bx, Y + by - 2.0, just='left'))
                        s.append(prop('Value', p.value, X + bx, Y + by, just='left'))
                    s.append(prop('Footprint', p.fp, X, Y, hide=True))
                    s.append(prop('Datasheet', '', X, Y, hide=True))
                    s.append(prop('Description', '', X, Y, hide=True))
                    if p.mpn:
                        s.append(prop('MPN', p.mpn, X, Y, hide=True))
                    if p.lcsc:
                        s.append(prop('LCSC', p.lcsc, X, Y, hide=True))
                    if p.note:
                        s.append(prop('Note', p.note, X, Y, hide=True))
                    if p.mfr:
                        s.append(prop('Manufacturer', p.mfr, X, Y, hide=True))
                    if p.mpn:
                        s.append(prop('MPN', p.mpn, X, Y, hide=True))
                    if p.opt:
                        # visible, so the printed schematic shows which parts belong to an optional feature
                        s.append(prop('Option', 'OPTION: ' + p.opt, X + (2.2 if two else 0), Y + (3.9 if two else 2.0), just='left'))
                    for q in p.pins:
                        s.append(['pin', Q(q.num), ['uuid', Q(uid(self.name, p.ref, 'pin', q.num))]])
                    s.append(['instances', ['project', Q(self.name),
                                            ['path', Q('/' + root), ['reference', Q(p.ref)], ['unit', unit]]]])
                    items.append(s)
                    seen = set()
                    for q, ex, ey, dx, dy, net in geo:
                        px, py = round(X + ex, 4), round(Y + ey, 4)
                        if (px, py) in seen:
                            continue
                        seen.add((px, py))
                        if net is None:
                            if q.typ != 'no_connect' or True:
                                items.append(['no_connect', ['at', px, py], ['uuid', Q(uid(self.name, p.ref, 'nc', q.num))]])
                            continue
                        qx, qy = round(px + dx * 2.54, 4), round(py + dy * 2.54, 4)
                        items.append(['wire', ['pts', ['xy', px, py], ['xy', qx, qy]],
                                      ['stroke', ['width', 0], ['type', 'default']],
                                      ['uuid', Q(uid(self.name, p.ref, 'w', q.num))]])
                        ang = {(1, 0): 0, (-1, 0): 180, (0, -1): 90, (0, 1): 270}[(dx, dy)]
                        just = ['justify', 'left', 'bottom'] if ang in (0, 90) else ['justify', 'right', 'bottom']
                        items.append(['label', Q(net), ['at', qx, qy, ang],
                                      ['effects', ['font', ['size', 1.27, 1.27]], just],
                                      ['uuid', Q(uid(self.name, p.ref, 'l', q.num))]])
        sch = ['kicad_sch', ['version', 20250114], ['generator', Q('eeschema')], ['generator_version', Q('9.0')],
               ['uuid', Q(root)], ['paper', Q(paper)],
               ['title_block', ['title', Q(self.title)], ['rev', Q(self.rev)], ['company', Q('MicroDuck controller')],
                ['comment', 1, Q('Generated by hardware/gen - edit the generator, not this file')]],
               ['lib_symbols'] + [libsyms[k] for k in sorted(libsyms)]]
        sch += items
        sch.append(['sheet_instances', ['path', Q('/'), ['page', Q('1')]]])
        sch.append(['embedded_fonts', 'no'])
        open(path, 'w').write(dump(sch) + '\n')
        local = sorted({p.lib for p in self.parts if os.path.exists(os.path.join(LOCAL_LIB, p.lib + '.kicad_sym'))})
        if local:  # project library table, so KiCad finds the symbols from hardware/gen/lib
            rel = os.path.relpath(LOCAL_LIB, os.path.dirname(os.path.abspath(path)))
            open(os.path.join(os.path.dirname(path), 'sym-lib-table'), 'w').write(
                '(sym_lib_table\n  (version 7)\n' + ''.join(
                    '  (lib (name "%s")(type "KiCad")(uri "${KIPRJMOD}/%s/%s.kicad_sym")(options "")(descr "MicroDuck project symbols"))\n'
                    % (l, rel, l) for l in local) + ')\n')
        self.root_uuid = root
        return cy + rowh

    def write_netjson(self, path):
        d = {'name': self.name, 'root': uid(self.name, 'root'), 'parts': [
            {'ref': p.ref, 'value': p.value, 'fp': p.fp, 'uuid': uid(self.name, p.ref, p.units[0]),
             'nets': p.net, 'pinnames': {q.num: q.name for q in p.pins}, 'dnp': p.dnp, 'lcsc': p.lcsc, 'note': p.note, 'block': p.block,
             'mfr': p.mfr, 'mpn': p.mpn, 'opt': p.opt}
            for p in self.parts if p.ref[0] != '#'], 'variants': self.variants}
        json.dump(d, open(path, 'w'), indent=1)

    def flags(self, nets):
        self.block('flags', 'ERC power flags')
        for i, n in enumerate(nets):
            self.add('#FLG%02d' % (i + 1), 'power:PWR_FLAG', 'PWR_FLAG', {1: n}, fp='')
