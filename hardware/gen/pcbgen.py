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
        k = r * (1 - 0.70710678)
        seg((r, 0), (w - r, 0)); arc((w - r, 0), (w - k, k), (w, r))
        seg((w, r), (w, h - r)); arc((w, h - r), (w - k, h - k), (w - r, h))
        seg((w - r, h), (r, h)); arc((r, h), (k, h - k), (0, h - r))
        seg((0, h - r), (0, r)); arc((0, r), (k, k), (r, 0))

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
        mounting holes and plastic parts may sit beside the antenna."""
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
        for ref, f in self.fp.items():
            r = f.Reference()
            r.SetTextSize(VECTOR2I(FromMM(size), FromMM(size)))
            r.SetTextThickness(FromMM(size * 0.15))
            f.Value().SetVisible(False)

    def save(self, path):
        missing = [r for r in self.fp if r not in self.placed]
        assert not missing, 'unplaced: %s' % missing
        pcbnew.SaveBoard(path, self.b)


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
            "rule_severities": {"lib_footprint_issues": "ignore", "lib_footprint_mismatch": "ignore",
                                "silk_overlap": "ignore", "silk_over_copper": "ignore", "silk_edge_clearance": "ignore",
                                "text_height": "ignore", "text_thickness": "ignore"},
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
