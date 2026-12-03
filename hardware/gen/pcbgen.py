"""PCB builder helpers (run with KiCad's bundled python: needs pcbnew)."""
import json, os, pcbnew
from pcbnew import VECTOR2I, FromMM, ToMM

FPDIR = '/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/'
OX, OY = 100.0, 60.0  # board origin on the page (mm)
LAYER = {'F': pcbnew.F_Cu, 'In1': pcbnew.In1_Cu, 'In2': pcbnew.In2_Cu, 'B': pcbnew.B_Cu}


def V(x, y):
    return VECTOR2I(FromMM(OX + x), FromMM(OY + y))


class Board:
    @classmethod
    def wrap(cls, pcb, w, h):
        """Wrap an already built/routed pcbnew board (for post-route copper)."""
        self = cls.__new__(cls)
        self.b, self.w, self.h = pcb, w, h
        self.nets, self.placed = {}, {}
        self.fp = {f.GetReference(): f for f in pcb.GetFootprints()}
        return self

    def __init__(self, netjson, w, h, radius=1.5):
        self.d = json.load(open(netjson))
        self.w, self.h = w, h
        self.b = pcbnew.BOARD()
        self.b.SetCopperLayerCount(4)
        self.nets = {}
        self.fp = {}
        self.placed = {}
        for p in self.d['parts']:
            if not p['fp']:
                continue
            lib, name = p['fp'].split(':')
            f = pcbnew.FootprintLoad(FPDIR + lib + '.pretty', name)
            assert f, p['fp']
            f.SetFPID(pcbnew.LIB_ID(lib, name))
            f.SetReference(p['ref'])
            f.SetValue(p['value'])
            f.SetPath(pcbnew.KIID_PATH('/' + p['uuid']))
            if p.get('dnp'):
                f.SetDNP(True)
            self.b.Add(f)
            pads = {}
            for pad in f.Pads():
                pads.setdefault(pad.GetNumber(), []).append(pad)
            for num, net in p['nets'].items():
                if net is None:
                    pn = p.get('pinnames', {}).get(num, '~')
                    nm = 'unconnected-(%s-%sPad%s)' % (p['ref'], '' if pn in ('~', '') else pn + '-', num)
                    for pad in pads.get(num, []):
                        ni = pcbnew.NETINFO_ITEM(self.b, nm)
                        self.b.Add(ni)
                        pad.SetNet(ni)
                    continue
                assert num in pads, '%s pad %s missing in %s' % (p['ref'], num, p['fp'])
                for pad in pads[num]:
                    pad.SetNet(self.net(net))
            self.fp[p['ref']] = f
        self.outline(radius)

    def net(self, name):
        if name not in self.nets:
            ex = self.b.FindNet('/' + name)
            if ex:
                self.nets[name] = ex
                return ex
            ni = pcbnew.NETINFO_ITEM(self.b, '/' + name)
            self.b.Add(ni)
            self.nets[name] = ni
        return self.nets[name]

    def outline(self, r):
        w, h = self.w, self.h
        def seg(a, b):
            s = pcbnew.PCB_SHAPE(self.b)
            s.SetShape(pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(V(*a)); s.SetEnd(V(*b))
            s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(FromMM(0.1))
            self.b.Add(s)
        def arc(a, m, b):
            s = pcbnew.PCB_SHAPE(self.b)
            s.SetShape(pcbnew.SHAPE_T_ARC)
            s.SetArcGeometry(V(*a), V(*m), V(*b))
            s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(FromMM(0.1))
            self.b.Add(s)
        # r: one corner radius, or (top, bottom) where top is the y = 0 edge
        t, u = (r, r) if not isinstance(r, (tuple, list)) else r
        kt, ku = t * (1 - 0.70710678), u * (1 - 0.70710678)
        seg((t, 0), (w - t, 0)); arc((w - t, 0), (w - kt, kt), (w, t))
        seg((w, t), (w, h - u)); arc((w, h - u), (w - ku, h - ku), (w - u, h))
        seg((w - u, h), (u, h)); arc((u, h), (ku, h - ku), (0, h - u))
        seg((0, h - u), (0, t)); arc((0, t), (kt, kt), (t, 0))

    # ---- placement -------------------------------------------------------
    def bbox(self, ref):
        f = self.fp[ref]
        f.BuildCourtyardCaches()
        lay = pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd
        c = f.GetCourtyard(lay)
        if c.OutlineCount() == 0:
            bb = f.GetBoundingBox(False)
        else:
            bb = c.BBox()
        return (ToMM(bb.GetLeft()) - OX, ToMM(bb.GetTop()) - OY, ToMM(bb.GetRight()) - OX, ToMM(bb.GetBottom()) - OY)

    def put(self, ref, x, y, rot=0, side='F', anchor='c'):
        """anchor: 'o' footprint origin at x,y; 'c' courtyard centre; 'tl' courtyard top-left ..."""
        f = self.fp[ref]
        assert ref not in self.placed, ref
        f.SetPosition(V(0, 0))
        f.SetOrientationDegrees(0)
        if side == 'B' and not f.IsFlipped():
            f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        f.SetOrientationDegrees(rot)
        if anchor != 'o':
            l, t, r, b = self.bbox(ref)
            ax = {'l': l, 'r': r}.get(anchor[-1], (l + r) / 2) if anchor != 'c' else (l + r) / 2
            ay = {'t': t, 'b': b}.get(anchor[0], (t + b) / 2) if anchor != 'c' else (t + b) / 2
            x, y = x - ax, y - ay
        f.SetPosition(V(x, y))
        self.placed[ref] = side
        return self.bbox(ref)

    def pack(self, refs, x0, y0, x1, y1, side='F', rot=0, gap=0.25, rots=None):
        """Flow-pack refs left-to-right, top-to-bottom inside the region."""
        cx, cy, rowh = x0, y0, 0
        for ref in refs:
            r = (rots or {}).get(ref, rot)
            l, t, rr, b = self.put(ref, 0, 0, r, side, 'tl')
            w, h = rr - l, b - t
            if cx + w > x1 + 1e-6 and cx > x0:
                cx, cy, rowh = x0, cy + rowh + gap, 0
            del self.placed[ref]
            self.put(ref, cx, cy, r, side, 'tl')
            cx += w + gap
            rowh = max(rowh, h)
            if cy + h > y1 + 1e-6:
                print('PACK OVERFLOW at %s: y=%.1f > %.1f' % (ref, cy + h, y1))
        return cy + rowh

    def pad_xy(self, ref, num):
        for pad in self.fp[ref].Pads():
            if pad.GetNumber() == str(num):
                p = pad.GetPosition()
                return ToMM(p.x) - OX, ToMM(p.y) - OY
        raise KeyError((ref, num))

    # ---- copper ----------------------------------------------------------
    def zone(self, net, layer, pts, prio=0, clearance=0.25, solid=False, minw=0.25):
        z = pcbnew.ZONE(self.b)
        z.SetLayer(LAYER[layer])
        z.SetNetCode(self.net(net).GetNetCode())
        o = z.Outline()
        o.NewOutline()
        for x, y in pts:
            o.Append(FromMM(OX + x), FromMM(OY + y))
        z.SetAssignedPriority(prio)
        z.SetLocalClearance(FromMM(clearance))
        z.SetMinThickness(FromMM(minw))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid else pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(FromMM(0.3))
        z.SetThermalReliefSpokeWidth(FromMM(0.5))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        self.b.Add(z)
        return z

    def module_body_courtyard(self, ref, x0, y0, x1, y1):
        """The ESP32 module's library courtyard and keep-out include the antenna clearance area. Replace the
        courtyard with the module body (footprint coordinates) and let the keep-out forbid copper only, so
        mounting holes and plastic parts may sit beside the antenna.  DRC then reports the footprint as differing
        from the library (lib_footprint_mismatch): an intended, documented warning (docs/fab.md)."""
        f = self.fp[ref]
        for g in list(f.GraphicalItems()):
            if g.GetLayer() == pcbnew.F_CrtYd:
                f.Remove(g)
        p = f.GetPosition()
        r = pcbnew.PCB_SHAPE(f)
        r.SetShape(pcbnew.SHAPE_T_RECT)
        r.SetStart(VECTOR2I(p.x + FromMM(x0), p.y + FromMM(y0)))
        r.SetEnd(VECTOR2I(p.x + FromMM(x1), p.y + FromMM(y1)))
        r.SetLayer(pcbnew.F_CrtYd); r.SetWidth(FromMM(0.05))
        f.Add(r)
        for z in f.Zones():
            z.SetDoNotAllowFootprints(False)
            z.SetDoNotAllowPads(False)

    def keepout(self, layer, x0, y0, x1, y1, vias=False):
        """Temporary 'no tracks' rule area that keeps the autorouter out of power copper."""
        z = pcbnew.ZONE(self.b)
        z.SetIsRuleArea(True)
        z.SetLayer(LAYER[layer])
        z.SetZoneName('route_keepout')
        z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(not vias); z.SetDoNotAllowPads(False)
        z.SetDoNotAllowCopperPour(False); z.SetDoNotAllowFootprints(False)
        o = z.Outline(); o.NewOutline()
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            o.Append(FromMM(OX + x), FromMM(OY + y))
        self.b.Add(z)

    def drop_keepouts(self):
        for z in list(self.b.Zones()):
            if z.GetIsRuleArea() and z.GetZoneName() == 'route_keepout':
                self.b.Remove(z)

    def clear_at(self, net, x, y, r=0.35, clr=0.25):
        """True if a through via of radius r at x,y clears every other-net pad, track and via."""
        import math
        full = '/' + net
        for f in self.b.GetFootprints():
            for pad in f.Pads():
                if pad.GetNetname() == full:
                    continue
                bb = pad.GetBoundingBox()
                l, t, rr, bt = (ToMM(bb.GetLeft()) - OX, ToMM(bb.GetTop()) - OY, ToMM(bb.GetRight()) - OX, ToMM(bb.GetBottom()) - OY)
                if l - r - clr < x < rr + r + clr and t - r - clr < y < bt + r + clr:
                    return False
        for t in self.b.GetTracks():
            same = t.GetNetname() == full
            a, c = t.GetStart(), t.GetEnd()
            ax, ay, cx, cy = ToMM(a.x) - OX, ToMM(a.y) - OY, ToMM(c.x) - OX, ToMM(c.y) - OY
            dx, dy = cx - ax, cy - ay
            L2 = dx * dx + dy * dy
            u = 0 if L2 == 0 else max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / L2))
            d = math.hypot(x - ax - u * dx, y - ay - u * dy)
            w = ToMM(t.GetWidth()) / 2 if t.Type() != pcbnew.PCB_VIA_T else 0.4
            if same and t.Type() != pcbnew.PCB_VIA_T:
                continue
            if d < r + w + (clr if not same else 0.3):
                return False
        if x < 0.8 or y < 0.8 or x > self.w - 0.8 or y > self.h - 0.8:
            return False
        return True

    def stitch_checked(self, net, pts, maxn=99):
        n = 0
        for x, y in pts:
            if n < maxn and self.clear_at(net, x, y):
                self.via(net, x, y, 0.7, 0.35)
                n += 1
        return n

    def corridor(self, layer, a, c, width, trim=0.9):
        """Reserve the path of a future fat track a->c (points), leaving the end pads reachable."""
        import math
        (x0, y0), (x1, y1) = a, c
        L = math.hypot(x1 - x0, y1 - y0)
        if L <= 2 * trim + 0.2:
            return
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        x0, y0, x1, y1 = x0 + ux * trim, y0 + uy * trim, x1 - ux * trim, y1 - uy * trim
        h = width / 2 + 0.2
        self.keepout(layer, min(x0, x1) - h * abs(uy) - 0.01, min(y0, y1) - h * abs(ux) - 0.01,
                     max(x0, x1) + h * abs(uy) + 0.01, max(y0, y1) + h * abs(ux) + 0.01)

    def rect(self, net, layer, x0, y0, x1, y1, **kw):
        return self.zone(net, layer, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], **kw)

    def via(self, net, x, y, dia=0.8, drill=0.4):
        v = pcbnew.PCB_VIA(self.b)
        v.SetPosition(V(x, y))
        try:
            v.SetWidth(pcbnew.F_Cu, FromMM(dia))
        except TypeError:
            v.SetWidth(FromMM(dia))
        v.SetDrill(FromMM(drill))
        v.SetNetCode(self.net(net).GetNetCode())
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        self.b.Add(v)

    def pads_other(self, net):
        out = []
        for f in self.b.GetFootprints():
            for pad in f.Pads():
                if pad.GetNetname() != '/' + net:
                    bb = pad.GetBoundingBox()
                    out.append((ToMM(bb.GetLeft()) - OX, ToMM(bb.GetTop()) - OY, ToMM(bb.GetRight()) - OX, ToMM(bb.GetBottom()) - OY))
        return out

    def via_ok(self, net, x, y, r=0.4, clr=0.3):
        if not hasattr(self, '_vias'):
            self._vias = []
        for (l, t, rr, b) in self.pads_other(net):
            if l - r - clr < x < rr + r + clr and t - r - clr < y < b + r + clr:
                return False
        for (vx, vy) in self._vias:
            if (vx - x) ** 2 + (vy - y) ** 2 < (2 * r + clr) ** 2:
                return False
        return True

    def stitch(self, net, x0, y0, x1, y1, pitch=2.0, maxn=99):
        n = 0
        y = y0
        while y <= y1 + 1e-6:
            x = x0
            while x <= x1 + 1e-6:
                if n < maxn and self.via_ok(net, x, y):
                    self.via(net, x, y)
                    self._vias.append((x, y))
                    n += 1
                x += pitch
            y += pitch
        return n

    def zone_around(self, net, layer, pads, margin=1.2, **kw):
        pts = [self.pad_xy(r, n) for r, n in pads]
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        return self.rect(net, layer, max(0.3, min(xs) - margin), max(0.3, min(ys) - margin),
                         min(self.w - 0.3, max(xs) + margin), min(self.h - 0.3, max(ys) + margin), **kw)

    def track(self, net, pts, width, layer='F'):
        for a, c in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(self.b)
            t.SetStart(V(*a)); t.SetEnd(V(*c))
            t.SetWidth(FromMM(width)); t.SetLayer(LAYER[layer])
            t.SetNetCode(self.net(net).GetNetCode())
            t.SetLocked(True)
            self.b.Add(t)

    def text(self, s, x, y, size=1.0, layer=pcbnew.F_SilkS, rot=0):
        t = pcbnew.PCB_TEXT(self.b)
        t.SetText(s)
        t.SetPosition(V(x, y))
        t.SetLayer(layer)
        t.SetTextSize(VECTOR2I(FromMM(size), FromMM(size)))
        t.SetTextThickness(FromMM(size * 0.15))
        t.SetTextAngleDegrees(rot)
        if layer == pcbnew.B_SilkS:
            t.SetMirrored(True)
        self.b.Add(t)

    def tidy_refs(self, size=0.7):
        """Hide values and place every reference where it clears copper openings, other silk and the edge."""
        for f in self.fp.values():
            f.Value().SetVisible(False)
        return place_refs(self.b, sizes=(size, 0.6))

    def save(self, path):
        missing = [r for r in self.fp if r not in self.placed]
        assert not missing, 'unplaced: %s' % missing
        pcbnew.SaveBoard(path, self.b)
        write_rules(path[:-len('.kicad_pcb')] + '.kicad_dru', self.b)


# ---- silkscreen ----------------------------------------------------------------------------------------
# Reference designators are placed by a search instead of where the library left them, so the rules can stay
# switched on (issue #9).  Everything here works in absolute page millimetres on any pcbnew board, so it does not
# depend on a particular placement.
SILK_CLR = 0.1      # mm, text to other silk and to solder-mask openings
EDGE_CLR = 0.3      # mm, text to the board edge
REF_REACH = 1.2     # mm, the farthest a reference may sit from its own courtyard
REF_GAP = 0.4       # mm, between two references, so neighbouring names do not run together
SILK = {'F': pcbnew.F_SilkS, 'B': pcbnew.B_SilkS}
MASK = {'F': pcbnew.F_Mask, 'B': pcbnew.B_Mask}
CRTYD = {'F': pcbnew.F_CrtYd, 'B': pcbnew.B_CrtYd}


def _mm_box(bb, m=0.0):
    return (ToMM(bb.GetLeft()) - m, ToMM(bb.GetTop()) - m, ToMM(bb.GetRight()) + m, ToMM(bb.GetBottom()) + m)


def _tbox(t):
    """Box of a text's actual strokes (GetBoundingBox adds the line spacing and is far too loose)."""
    try:
        return _mm_box(t.GetEffectiveTextShape().BBox())
    except Exception:
        return _mm_box(t.GetBoundingBox())


def _pt_box(x, y, b):
    dx = max(b[0] - x, 0, x - b[2]); dy = max(b[1] - y, 0, y - b[3])
    return (dx * dx + dy * dy) ** 0.5


def _pt_seg(x, y, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    L2 = dx * dx + dy * dy
    u = 0 if L2 == 0 else max(0, min(1, ((x - x1) * dx + (y - y1) * dy) / L2))
    return ((x - x1 - u * dx) ** 2 + (y - y1 - u * dy) ** 2) ** 0.5


def _segs_cross(a, b, c, d):
    def o(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return o(a, b, c) * o(a, b, d) < 0 and o(c, d, a) * o(c, d, b) < 0


def _seg_box_dist(s, b):
    x1, y1, x2, y2 = s
    if _pt_box(x1, y1, b) == 0 or _pt_box(x2, y2, b) == 0:
        return 0.0
    cs = ((b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3]))
    for i in range(4):
        if _segs_cross((x1, y1), (x2, y2), cs[i], cs[(i + 1) % 4]):
            return 0.0
    return min([_pt_seg(x, y, x1, y1, x2, y2) for x, y in cs] + [_pt_box(x1, y1, b), _pt_box(x2, y2, b)])


def _hits(box, obs, clr):
    """obs items: ('box', l, t, r, b) or ('seg', x1, y1, x2, y2, half_width)."""
    for o in obs:
        if o[0] == 'box':
            if box[0] < o[3] + clr and o[1] < box[2] + clr and box[1] < o[4] + clr and o[2] < box[3] + clr:
                return True
        elif _seg_box_dist(o[1:5], box) < o[5] + clr:
            return True
    return False


def _shape_obs(g):
    """Obstacle(s) for a silkscreen graphic: exact segments for lines and outline rectangles, else its bbox."""
    if g.Type() != pcbnew.PCB_SHAPE_T:
        return [('box',) + _tbox(g)]
    hw = ToMM(g.GetWidth()) / 2 if g.GetWidth() > 0 else 0.0
    if g.GetShape() == pcbnew.SHAPE_T_SEGMENT:
        a, c = g.GetStart(), g.GetEnd()
        return [('seg', ToMM(a.x), ToMM(a.y), ToMM(c.x), ToMM(c.y), hw)]
    if g.Type() == pcbnew.PCB_SHAPE_T and g.GetShape() == pcbnew.SHAPE_T_RECT and not g.IsFilled():
        try:
            cs = [(ToMM(p.x), ToMM(p.y)) for p in g.GetRectCorners()]
            return [('seg',) + cs[i] + cs[(i + 1) % 4] + (hw,) for i in range(4)]
        except Exception:
            pass
    return [('box',) + _mm_box(g.GetBoundingBox(), hw if g.Type() == pcbnew.PCB_SHAPE_T else 0)]


def _side(f):
    return 'B' if f.IsFlipped() else 'F'


def _courtyard(f):
    f.BuildCourtyardCaches()
    c = f.GetCourtyard(CRTYD[_side(f)])
    if c.OutlineCount():
        return _mm_box(c.BBox())
    return _mm_box(f.GetBoundingBox(False))


def _silk_world(pcb, side):
    """Fixed obstacles on one side: silk graphics and visible texts (owner kiid kept so a part can skip its own),
    solder-mask openings, other parts' courtyards, and the board edge."""
    lay, mask = SILK[side], MASK[side]
    silk, crt, edge = [], [], []
    for f in pcb.GetFootprints():
        own = f.m_Uuid.AsString()
        for g in f.GraphicalItems():
            if g.GetLayer() == lay and (g.Type() != pcbnew.PCB_TEXT_T or g.IsVisible()):
                silk += [(own, o, g.m_Uuid.AsString()) for o in _shape_obs(g)]
        for fld in f.GetFields():
            if fld.IsVisible() and fld.GetLayer() == lay and not fld.IsReference():
                silk.append((own, ('box',) + _tbox(fld), fld.m_Uuid.AsString()))
        for pad in f.Pads():
            if pad.IsOnLayer(mask):
                try:
                    m = ToMM(pad.GetSolderMaskExpansion(mask))
                except TypeError:
                    m = ToMM(pad.GetSolderMaskExpansion())
                silk.append((own, ('box',) + _mm_box(pad.GetBoundingBox(), max(m, 0.0)), 'pad'))
        if _side(f) == side:
            crt.append((own, ('box',) + _courtyard(f)))
    for t in pcb.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T and not t.IsTented(mask):
            silk.append(('', ('box',) + _mm_box(t.GetBoundingBox()), 'via'))
    for g in pcb.GetDrawings():
        if g.GetLayer() == lay:
            silk += [('', o, g.m_Uuid.AsString()) for o in _shape_obs(g)]
        elif g.GetLayer() == pcbnew.Edge_Cuts and g.Type() == pcbnew.PCB_SHAPE_T:
            edge += _shape_obs(g) if g.GetShape() == pcbnew.SHAPE_T_SEGMENT else []
    outline = pcbnew.SHAPE_POLY_SET()
    pcb.GetBoardPolygonOutlines(outline)
    return silk, crt, edge, outline


def _inside(outline, box, m):
    l, t, r, b = box[0] - m, box[1] - m, box[2] + m, box[3] + m
    pts = [(l, t), (r, t), (r, b), (l, b), ((l + r) / 2, t), ((l + r) / 2, b), (l, (t + b) / 2), (r, (t + b) / 2)]
    return all(outline.Contains(VECTOR2I(FromMM(x), FromMM(y))) for x, y in pts)


def _text_geom(t, size, ang):
    """Size the text and return (width, height, bbox-centre offset from the anchor) at that angle."""
    t.SetTextSize(VECTOR2I(FromMM(size), FromMM(size)))
    t.SetTextThickness(FromMM(max(0.1, size * 0.15)))
    t.SetTextAngleDegrees(ang)
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
    t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
    p = t.GetPosition()
    l, tp, r, b = _tbox(t)
    return r - l, b - tp, ((l + r) / 2 - ToMM(p.x), (tp + b) / 2 - ToMM(p.y))


def _candidates(cbox, w, h, reach, inside=True):
    """Text centres around (and inside) a courtyard box, with their distance from it."""
    l, t, r, b = cbox
    out = []
    step = 0.2
    for g in [0.0, 0.15, 0.3, 0.5, 0.75, 1.0, 1.2]:
        if g > reach:
            break
        nx = int(((r - l) + w) / 2 / step) + 1
        ny = int(((b - t) + h) / 2 / step) + 1
        cx, cy = (l + r) / 2, (t + b) / 2
        for i in range(-nx, nx + 1):
            x = cx + i * step
            out.append((g, abs(i) * step, x, t - g - h / 2))
            out.append((g, abs(i) * step, x, b + g + h / 2))
        for j in range(-ny, ny + 1):
            y = cy + j * step
            out.append((g, abs(j) * step, l - g - w / 2, y))
            out.append((g, abs(j) * step, r + g + w / 2, y))
    if inside and (r - l) > w and (b - t) > h:
        sx, sy = max(step, (r - l - w) / 12), max(step, (b - t - h) / 12)
        x = l + w / 2
        while x <= r - w / 2 + 1e-9:
            y = t + h / 2
            while y <= b - h / 2 + 1e-9:
                out.append((1.5, abs(x - (l + r) / 2) + abs(y - (t + b) / 2), x, y))   # under the part: last resort
                y += sy
            x += sx
    return out


def place_refs(pcb, sizes=(0.7, 0.6), reach=REF_REACH, verbose=True):
    """Move, shrink or hide each footprint's reference so it clears solder-mask openings, other silkscreen, other
    parts' courtyards and the board edge.  Library silk (outlines, pin-1 and polarity marks) is never touched; a
    footprint's own silk texts (e.g. a pin-1 '1') are only nudged when they collide with a neighbour.  A reference
    that finds no clear spot within `reach` mm of its courtyard is hidden on the silkscreen; it stays on the
    assembly drawing (the library ${REFERENCE} text on the Fab layer)."""
    stats = {'placed': 0, 'shrunk': 0, 'hidden': [], 'nudged': [], 'stuck': []}
    fps = list(pcb.GetFootprints())
    for side in ('F', 'B'):
        silk, crt, edge, outline = _silk_world(pcb, side)
        placed = []                                       # boxes of references already placed on this side

        def near(objs, box, pad=3.0):
            l, t, r, b = box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad
            return [o for o in objs if (o[1] < r and o[3] > l and o[2] < b and o[4] > t) if o[0] == 'box'] + \
                   [o for o in objs if o[0] == 'seg' and min(o[1], o[3]) < r and max(o[1], o[3]) > l
                    and min(o[2], o[4]) < b and max(o[2], o[4]) > t]

        def clear(box, own, local_silk, local_crt, local_edge, skip=(), clr=SILK_CLR):
            ec = EDGE_CLR if clr > 0 else 0.0
            if not _inside(outline, box, ec) or _hits(box, local_edge, ec):
                return False
            obs = [o for (k, o, u) in local_silk if u not in skip]
            if _hits(box, obs, clr) or _hits(box, placed, max(clr, REF_GAP)):
                return False
            return not _hits(box, [o for (k, o) in local_crt if k != own], 0.0)

        mine = [f for f in fps if _side(f) == side]
        # 1. a footprint's own silk texts (pin-1 numbers and the like) keep their place unless they hit a neighbour
        for f in mine:
            own = f.m_Uuid.AsString()
            for g in f.GraphicalItems():
                if g.Type() != pcbnew.PCB_TEXT_T or g.GetLayer() != SILK[side] or not g.IsVisible():
                    continue
                uid = g.m_Uuid.AsString()
                box = _tbox(g)
                ls = [(k, o, u) for (k, o, u) in silk if o in near([o], box)]
                le = near(edge, box)
                if clear(box, own, ls, [], le, skip=(uid,), clr=0.0):     # what KiCad's DRC itself flags
                    continue
                # move it at most 2 mm, and only to spots where the same pad is still the nearest one, so a pin
                # number keeps pointing at its pin
                p0 = g.GetPosition()
                cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
                pads = [(ToMM(pd.GetPosition().x), ToMM(pd.GetPosition().y), pd.GetNumber()) for pd in f.Pads()]

                def nearest(x, y):
                    return min(pads, key=lambda q: (q[0] - x) ** 2 + (q[1] - y) ** 2)[2] if pads else None
                pin = nearest(cx, cy)
                region = (box[0] - 2.5, box[1] - 2.5, box[2] + 2.5, box[3] + 2.5)
                ls = [(k, o, u) for (k, o, u) in silk if near([o], region)]
                le = near(edge, region)
                best = None
                for i in range(-13, 14):
                    for j in range(-13, 14):
                        dx, dy = i * 0.15, j * 0.15
                        if dx * dx + dy * dy > 4.0 or nearest(cx + dx, cy + dy) != pin:
                            continue
                        nb = (box[0] + dx, box[1] + dy, box[2] + dx, box[3] + dy)
                        if clear(nb, own, ls, [], le, skip=(uid,)):
                            d = dx * dx + dy * dy
                            if best is None or d < best[0]:
                                best = (d, dx, dy)
                if best:
                    g.SetPosition(VECTOR2I(p0.x + FromMM(best[1]), p0.y + FromMM(best[2])))
                    stats['nudged'].append('%s "%s"' % (f.GetReference(), g.GetText()))
                    silk = [(k, ('box',) + _tbox(g), u) if u == uid else (k, o, u) for (k, o, u) in silk]
                else:
                    stats['stuck'].append('%s "%s"' % (f.GetReference(), g.GetText()))
        # 2. references, smallest parts first: they have the fewest places to go
        mine.sort(key=lambda f: (lambda c: (c[2] - c[0]) * (c[3] - c[1]))(_courtyard(f)))
        for f in mine:
            own, ref = f.m_Uuid.AsString(), f.Reference()
            if not ref.IsVisible() and ref.GetLayer() != SILK[side]:
                continue
            ref.SetLayer(SILK[side])
            ref.SetMirrored(side == 'B')
            cb = _courtyard(f)
            pref = 0 if (cb[2] - cb[0]) >= (cb[3] - cb[1]) else 90
            region = (cb[0] - reach - 3, cb[1] - reach - 3, cb[2] + reach + 3, cb[3] + reach + 3)
            ls = [(k, o, u) for (k, o, u) in silk if near([o], region)]
            lc = [(k, o) for (k, o) in crt if near([o], region)]
            le = near(edge, region)
            cands = []
            for si, size in enumerate(sizes):
                for ang in (pref, 90 - pref):
                    w, h, off = _text_geom(ref, size, ang)
                    for g, slide, x, y in _candidates(cb, w, h, reach):
                        score = g + 0.15 * slide + (0.35 if ang != pref else 0) + 0.8 * si
                        cands.append((score, size, ang, off, (x - w / 2, y - h / 2, x + w / 2, y + h / 2)))
            cands.sort(key=lambda c: c[0])
            others = [o[1:] for (k, o) in lc if k != own]

            def ours(box):
                """The text must sit nearer its own part than any other, or it would name the wrong one."""
                cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
                d = _pt_box(cx, cy, cb)
                return all(_pt_box(cx, cy, o) > d + 0.1 for o in others)
            for score, size, ang, off, box in cands:
                if ours(box) and clear(box, own, ls, lc, le):
                    _text_geom(ref, size, ang)
                    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
                    ref.SetPosition(VECTOR2I(FromMM(cx - off[0]), FromMM(cy - off[1])))
                    ref.SetVisible(True)
                    placed.append(('box',) + box)
                    stats['placed'] += 1
                    if size != sizes[0]:
                        stats['shrunk'] += 1
                    break
            else:
                _text_geom(ref, sizes[0], pref)
                ref.SetVisible(False)
                stats['hidden'].append(f.GetReference())
    if verbose:
        print('refs: %d placed (%d at a smaller size), %d hidden %s; own texts nudged %s, still colliding %s'
              % (stats['placed'], stats['shrunk'], len(stats['hidden']), ' '.join(sorted(stats['hidden'])),
                 stats['nudged'] or '-', stats['stuck'] or '-'))
    return stats


def remove_dangling(pcb):
    """Delete track segments with an end that connects to nothing (left-over router stubs), repeating until none
    is left, so a dead-end chain goes completely.  Removing such a segment never breaks a connection.  Zones must
    be filled first so a track ending in a pour counts as connected."""
    gone = []                    # keep the Python wrappers alive: pcbnew hands removed items over to Python
    while True:
        pcb.BuildConnectivity()
        c = pcb.GetConnectivity()
        dead = [t for t in pcb.GetTracks() if t.Type() in (pcbnew.PCB_TRACE_T, pcbnew.PCB_ARC_T)
                and c.TestTrackEndpointDangling(t, False, VECTOR2I())]
        if not dead:
            return len(gone)
        for t in dead:
            a, e = t.GetStart(), t.GetEnd()
            print('removed dangling %s stub on %s (%.3f, %.3f)-(%.3f, %.3f) mm'
                  % (t.GetNetname(), t.GetLayerName(), ToMM(a.x), ToMM(a.y), ToMM(e.x), ToMM(e.y)))
            gone.append(t)
            pcb.Remove(t)


# ---- DRC exceptions ------------------------------------------------------------------------------------
# All DRC checks run at KiCad's default severity.  The only exceptions are listed here, each with its reason, and
# they are scoped to one footprint type and one check.  docs/fab.md lists them as well.
#
# Library silk that touches the board edge, for footprints that are placed on the edge on purpose.  The fab clips
# silk at the outline, so nothing is lost; the rule keeps the check active for every other footprint and for these
# footprints' silk against anything other than the edge.
EDGE_SILK_WAIVERS = {
    'Connector_USB:USB_C_Receptacle_*':
        'the receptacle overhangs the board edge by design; its library silk marks the PCB edge line',
    'RF_Module:ESP32-S3-WROOM-*':
        'the module antenna end sits flush with the board edge by design; its outline line lies on the edge',
}
# Not expressible as a rule, so it stays a visible DRC warning (lib_footprint_mismatch, 1 per head board):
#   U1 (RF_Module:ESP32-S3-WROOM-1): Board.module_body_courtyard() replaces the library courtyard (which includes
#   the antenna clearance area) with the module body and relaxes its keep-out to copper only.  Intentional.


def write_rules(path, pcb):
    """Write the board's custom DRC rules (.kicad_dru) with the exceptions above for the footprints present."""
    import fnmatch
    out = ['(version 1)',
           '# Generated by hardware/gen/pcbgen.py (write_rules); do not edit. Explicit, documented DRC exceptions:',
           '# see EDGE_SILK_WAIVERS in pcbgen.py and docs/fab.md.']
    for f in sorted(pcb.GetFootprints(), key=lambda f: f.GetReference()):
        lib = str(f.GetFPID().GetUniStringLibId())
        for pat, why in EDGE_SILK_WAIVERS.items():
            if fnmatch.fnmatch(lib, pat):
                ref = f.GetReference()
                out += ['', '# %s %s: %s' % (ref, lib, why),
                        '(rule "edge silk %s"' % ref,
                        '  (constraint silk_clearance)',
                        "  (condition \"A.memberOfFootprint('%s') && B.Layer == 'Edge.Cuts'\")" % ref,
                        '  (severity ignore))']
    open(path, 'w').write('\n'.join(out) + '\n')


def write_pro(path, name, power_nets, mid_nets, via=(0.5, 0.25)):
    def cls(n, clr, tw, vd, vh):
        return {"name": n, "clearance": clr, "track_width": tw, "via_diameter": vd, "via_drill": vh,
                "bus_width": 12, "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25, "diff_pair_width": 0.2,
                "line_style": 0, "microvia_diameter": 0.3, "microvia_drill": 0.1,
                "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)", "wire_width": 6,
                "priority": 2147483647 if n == 'Default' else 0}
    pro = {
        "board": {"design_settings": {
            "defaults": {"track_widths": [0.2, 0.3, 0.5, 0.8, 1.2]},
            "rules": {"min_clearance": 0.127, "min_track_width": 0.127, "min_via_diameter": 0.45,
                      "min_through_hole_diameter": 0.2, "min_via_annular_width": 0.1,
                      "min_copper_edge_clearance": 0.2, "min_hole_clearance": 0.2,
                      "min_hole_to_hole": 0.25, "solder_mask_to_copper_clearance": 0.0,
                      "min_silk_clearance": 0.0, "min_text_height": 0.5, "min_text_thickness": 0.08},
            # every check at its KiCad default; the exceptions are custom rules (write_rules) and documented
            "rule_severities": {},
        }},
        "meta": {"filename": name + ".kicad_pro", "version": 3},
        "net_settings": {
            "classes": [cls("Default", 0.15, 0.2, via[0], via[1]), cls("Mid", 0.15, 0.3, via[0], via[1]),
                        cls("Power", 0.2, 0.5, 0.7, 0.35)],
            "meta": {"version": 4},
            "netclass_patterns": [{"netclass": "Power", "pattern": "/" + n} for n in power_nets] +
                                 [{"netclass": "Mid", "pattern": "/" + n} for n in mid_nets],
        },
        "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []},
    }
    json.dump(pro, open(path, 'w'), indent=2)
