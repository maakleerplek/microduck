"""Body PCB (power board) placement: 52 x 42 mm, sits on the front of the battery support between the hips.

Board X runs towards the robot's left (+Y of the trunk), board Y runs down (-Z of the trunk); the component
side faces forward. Height budget on the component side: 4.5 mm, except the centre column (x 17..35),
which may be 9 mm for the top-entry connectors. Only 0603-size parts go on the back.
Run with KiCad python.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcbgen import *

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'body')
W, H = 52.0, 42.0
POWER = ['VBAT_IN', 'VBAT_MID']
# battery and switch nodes are carried by planes and hand-laid tracks; the router only adds sense lines and small loads
MID = ['VBAT', 'VIN_PWR', 'VS_L', 'VS_R', 'VS_H', 'SW_L', 'SW_R', 'SW_H', 'V5', '+3V3', 'LG_SW']

# buck cells: (bus, first reference number, centre x, centre y, rotation of the cell)
CELLS = (('R', 20, 16.2, 17.0, 270), ('L', 10, 38.8, 17.0, 270), ('H', 30, 33.0, 30.0, 0))


def xf(cx, cy, th, x, y):
    """Cell-local (x, y) -> board coordinates for a cell rotated th degrees (KiCad sense, y down)."""
    c, s = math.cos(math.radians(th)), math.sin(math.radians(th))
    return (cx + x * c + y * s, cy - x * s + y * c)


def cell(b, bus, n, cx, cy, th):
    """One TPS565208 buck, laid out by hand. Local frame: IC at the origin, inductor and output to -x,
    input capacitors to +y. Local coordinates are in the IC's unrotated footprint frame."""
    P = b.put
    t = lambda x, y: xf(cx, cy, th, x, y)
    put = lambda ref, x, y, rot=0: P(ref, *t(x, y), (rot + th) % 360, anchor='o')
    put('U%d' % n, 0, 0)
    put('L%d' % n, -6.7, 0)                       # pad 2 (SW) next to the IC, pad 1 (output) away from it
    put('C%d' % (n + 1), -0.2, 2.9)               # input caps: pad 1 (VIN) under the VIN pin
    put('C%d' % (n + 2), -0.2, 4.9)
    for k, y in enumerate((-2.2, 0.0, 2.2)):      # output caps: pad 2 (VS) towards the inductor
        put('C%d' % (n + 3 + k), -12.9, y)
    put('C%d' % n, 2.3, -2.7)                     # bootstrap
    put('R%d' % n, 3.8, 0.4, 90)                  # feedback divider
    put('R%d' % (n + 1), 3.8, 3.4, 90)
    vin, vs, sw = 'VIN_PWR', 'VS_' + bus, 'SW_' + bus
    T = lambda net, pts, w: b.track(net, [t(*p) for p in pts], w)
    V = lambda net, x, y: b.via(net, *t(x, y), 0.7, 0.35)
    T(sw, [(-1.14, 0.0), (-3.68, 0.0)], 0.5)
    # input: IC pin 3 -> first input cap pad -> second cap pad -> via, all on exact pad centres
    pin3, c1, c2 = b.pad_xy('U%d' % n, 3), b.pad_xy('C%d' % (n + 1), 1), b.pad_xy('C%d' % (n + 2), 1)
    b.track(vin, [pin3, c1], 0.5)
    b.track(vin, [c1, c2, t(-1.15, 6.1)], 1.0)
    b.track(vin, [c1, t(-2.7, 2.9)], 0.8)
    b.track(vin, [c2, t(-2.7, 4.9)], 0.8)
    for p in ((-2.7, 2.9), (-2.7, 4.9), (-1.15, 6.1)):
        V(vin, *p)
    T('GND', [(-1.14, -0.95), (-1.14, -2.35)], 0.5)
    V('GND', -1.14, -2.35)
    for y in (2.9, 4.9):
        T('GND', [(0.75, y), (2.2, y)], 0.8)
        V('GND', 2.2, y)
    T(vs, [(-9.72, 0.0), (-11.95, 0.0)], 1.2)
    T(vs, [(-11.95, -3.7), (-11.95, 3.7)], 1.0)
    for p in ((-11.95, -3.7), (-11.95, 3.7), (-9.72, -2.2), (-9.72, 2.2)):
        V(vs, *p)
    T(vs, [(-9.72, -2.2), (-9.72, 2.2)], 1.0)
    for y in (-2.2, 0.0, 2.2):
        T('GND', [(-13.85, y), (-15.1, y)], 0.8)
        V('GND', -15.1, y)


def build():
    b = Board(os.path.join(OUT, 'microduck_body.net.json'), W, H, radius=1.5)
    P = b.put
    P('H1', 2.5, 2.5); P('H2', 49.5, 2.5); P('H3', 2.5, 39.5); P('H4', 49.5, 39.5)
    # leg connectors, side entry on the long edges
    P('J21', -0.1, 11.0, 270, anchor='l')          # robot right leg (board left)
    P('J11', 52.1, 11.0, 90, anchor='r')           # robot left leg (board right)
    # centre column: tall top-entry connectors
    P('J8', 23.9, 11.0, 90)                        # head link
    P('J31', 29.8, 7.5, 90, anchor='c')            # head servo chain
    for bus, n, cx, cy, th in CELLS:
        cell(b, bus, n, cx, cy, th)
    # battery section, lower left
    P('Q1', 11.0, 26.7, 270); P('Q2', 15.3, 26.7, 270)
    P('R5', 12.3, 31.3, 0)
    if b.pad_xy('R5', 1)[0] < b.pad_xy('R5', 2)[0]:
        del b.placed['R5']; P('R5', 12.3, 31.3, 180)      # pad 1 (battery side) under Q2
    P('U2', 12.3, 35.7, 0)
    P('J1', 8.4, 40.0, 0, anchor='o')
    P('J2', -0.1, 31.0, 270, anchor='l')
    # logic supply, enable parts and kill connector, right side
    P('J5', 52.1, 34.0, 90, anchor='r')
    b.pack(['U3', 'L50', 'C50', 'C52', 'C53'], 43.2, 17.4, 51.6, 30.8, gap=0.4)
    b.pack(['U4', 'D2', 'D3'], 38.4, 28.4, 45.0, 37.4, gap=0.6)
    P('D1', 41.6, 39.8, 0)
    P('C1', 27.0, 39.4, 0)
    P('U5', 35.2, 39.5)
    # ================= back side: 0603 parts only =================
    b.pack(['R1', 'R2', 'C2', 'R6', 'R7', 'C51', 'C54', 'C55', 'C56', 'C57', 'D40', 'D41', 'D42', 'TP1', 'TP2', 'TP3', 'TP4', 'TP5'],
           20.8, 13.5, 32.2, 25.4, side='B', rot=90, gap=0.7)
    return b


VIN_POLY = [(0.4, 17.3), (9.7, 17.3), (9.7, 12.9), (20.6, 12.9), (20.6, 24.3), (17.1, 24.3), (17.1, 37.3), (26.9, 37.3),
            (26.9, 23.1), (32.3, 23.1), (32.3, 12.9), (42.3, 12.9), (42.3, 17.3), (51.6, 17.3), (51.6, 41.6), (0.4, 41.6)]


def battery_path(b):
    """Hand-laid battery path: wire pad -> Q1 -> Q2 -> shunt -> battery plane (In2)."""
    p = b.pad_xy
    j, q1d = p('J1', 1), p('Q1', 5)
    # J1 is through-hole: run up the back of the board, then through vias into Q1's drain pad
    b.track('VBAT_IN', [j, (6.6, j[1] - 1.8), (6.6, q1d[1]), (q1d[0] - 0.6, q1d[1])], 1.5, 'B')
    for dy in (-0.7, 0.7):
        b.via('VBAT_IN', q1d[0] - 0.6, q1d[1] + dy, 0.7, 0.35)
    b.track('VBAT_IN', [(q1d[0] - 0.6, q1d[1] - 0.7), (q1d[0] - 0.6, q1d[1] + 0.7)], 1.0, 'B')
    s1, s2 = p('Q1', 2), p('Q2', 2)
    off = 1.9 if s1[1] > q1d[1] else -1.9             # run the source link on the far side of the pads
    b.track('VBAT_MID', [s1, (s1[0], s1[1] + off), (s2[0], s2[1] + off), s2], 1.0)
    q2d, r1 = p('Q2', 5), p('R5', 1)
    b.track('VBAT', [q2d, (r1[0], q2d[1]), r1], 1.5)
    r2 = p('R5', 2)
    for dx, dy in ((-0.5, -1.0), (-0.5, 1.0), (0.4, 0.0)):
        b.via('VIN_PWR', r2[0] + dx, r2[1] + dy, 0.7, 0.35)


def zones(b):
    """Planes present while autorouting. In1 = ground. In2 = power: battery after the shunt, and one 5 V region
    per bus that the connector pins land in."""
    b.rect('GND', 'In1', 0.3, 0.3, W - 0.3, H - 0.3, prio=0)
    battery_path(b)
    # battery plane: everything the three 5 V regions leave free (drawn without overlap; the autorouter stalls on overlapping planes)
    b.zone('VIN_PWR', 'In2', VIN_POLY, prio=1, solid=True)
    b.zone('VS_R', 'In2', [(0.4, 0.4), (20.5, 0.4), (20.5, 12.6), (9.4, 12.6), (9.4, 17.0), (0.4, 17.0)], prio=5, solid=True)
    b.zone('VS_L', 'In2', [(32.4, 0.4), (51.6, 0.4), (51.6, 17.0), (42.6, 17.0), (42.6, 12.6), (32.4, 12.6)], prio=5, solid=True)
    b.zone('VS_H', 'In2', [(20.9, 0.4), (32.0, 0.4), (32.0, 22.8), (26.6, 22.8), (26.6, 37.0), (17.4, 37.0), (17.4, 24.6), (20.9, 24.6)],
           prio=5, solid=True)


def post_route(pcb):
    """Called by route.py after the autorouter. The board is 1.0 mm thick to fit the 8 mm deep bay."""
    pcb.GetDesignSettings().SetBoardThickness(FromMM(1.0))
    b = Board.wrap(pcb, W, H)
    # the battery plane again on the back, so a signal crossing the inner plane cannot cut it in two
    b.zone('VIN_PWR', 'B', VIN_POLY, prio=2, solid=True)
    n = b.stitch_checked('GND', [(x + 0.5 * (int(y) % 2), y) for y in [2.0 + 3.0 * k for k in range(13)] for x in [3.0 + 3.0 * i for i in range(16)]], maxn=60)
    print('post_route: %d ground stitching vias' % n)
    for t in [t for t in pcb.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T and t.GetLength() < FromMM(0.02)]:
        pcb.Remove(t)                                     # zero-length leftovers of the session import


if __name__ == '__main__':
    b = build()
    zones(b)
    b.tidy_refs()
    b.save(os.path.join(OUT, 'microduck_body.kicad_pcb'))
    write_pro(os.path.join(OUT, 'microduck_body.kicad_pro'), 'microduck_body', POWER, MID)
    print('saved')
