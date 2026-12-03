"""Body PCB (power board) placement: 42 x 32 mm, sits on the front of the battery support between the hips and
stays inside the 43 mm wide plate of the original support.

Board X runs towards the robot's left (+Y of the trunk), board Y runs down (-Z of the trunk); the component
side faces forward. Only small parts go on the back.
Run with KiCad python.

The power copper is laid by hand (see docs/power.md for the reasoning and the numbers):
- battery path: wire pad J1 -> Q1 -> Q2 at the top left, short and wide, Q2 drain into the battery planes
  (In2 and the back) through a row of vias;
- one fuse per servo chain (F11, F21, F31), each with a 1.0 mm track to its connector's supply pin;
- the AP63205 buck as one compact cell (buck_cell): input capacitors straddling VIN/GND, a 2 mm BST loop,
  a short switch node and a local ground pour with vias to the In1 ground plane;
- the 5 V output on a 1.0 mm track straight to the neck connector J8.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcbgen import *

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'body')
W, H = 42.0, 32.0
POWER = ['VBAT_IN', 'VBAT_MID', 'VS_L', 'VS_R', 'VS_H']
# the battery node is carried by planes and hand-laid copper; the router only adds small loads
MID = ['VBAT', 'V5', '+3V3', 'LG_SW']

# battery FETs, stacked below the battery pads: Q1 drain up (to J1), Q2 drain down, sources facing each other
QX, Q1Y, Q2Y = 11.3, 6.1, 10.9
# buck cell: IC position and rotation (cell-local +x = towards the inductor)
BX, BY, BTH = 10.0, 27.0, 90
# fuses: (ref, x, y); the output pad (pad 2) faces the connector
FUSES = (('F21', 10.4, 15.9), ('F31', 22.0, 18.0), ('F11', 34.3, 19.2))
# regions of hand-laid power copper: no ground stitching vias there (x0, y0, x1, y1)
KEEP_CLEAR = [(9.4, 0.4, 13.5, 13.5), (6.8, 13.4, 17.0, 30.0), (20.6, 16.0, 23.4, 21.2), (32.4, 10.2, 36.0, 22.4)]


def xf(cx, cy, th, x, y):
    """Cell-local (x, y) -> board coordinates for a cell rotated th degrees (KiCad sense, y down)."""
    c, s = math.cos(math.radians(th)), math.sin(math.radians(th))
    return (cx + x * c + y * s, cy - x * s + y * c)


def place_buck(b):
    """AP63205 cell, local frame = the IC's unrotated footprint: pins 1-3 (FB, EN, VIN) at x = -1.14, pins 4-6 (GND, SW, BST)
    at x = +1.14. Input capacitors below the IC straddling VIN (pin 3) and GND (pin 4), as in the datasheet's Figure 25;
    bootstrap capacitor right of BST/SW; inductor further right; output capacitors below the inductor."""
    t = lambda x, y: xf(BX, BY, BTH, x, y)
    put = lambda ref, x, y, rot=0: b.put(ref, *t(x, y), (rot + BTH) % 360, anchor='o')
    put('U3', 0, 0)
    put('C50', 0, 2.8)               # pad 1 (VIN) under pin 3, pad 2 (GND) under pin 4
    put('C58', 0, 4.9)
    put('C51', 2.9, -0.475, 90)       # pad 1 (BST) up, pad 2 (SW) down: checked below
    put('L50', 6.15, 0)               # pad 1 (SW) next to the IC
    put('C52', 6.1, 3.5, 180)         # pad 1 (5 V) under the inductor's output pad, pad 2 (GND) towards the IC
    put('C53', 6.1, 5.6, 180)
    p = lambda r, n: b.pad_xy(r, n)
    near = lambda a, c: math.hypot(a[0] - c[0], a[1] - c[1])
    # two-pad parts: turn them round if pad 1 does not face its partner (the KiCad rotation sense is easy to get wrong)
    for ref, (x, y, rot), (pr, pn) in (('C51', (2.9, -0.475, 90), ('U3', 6)), ('C50', (0, 2.8, 0), ('U3', 3)),
                                       ('C58', (0, 4.9, 0), ('U3', 3)), ('L50', (6.15, 0, 0), ('U3', 5)),
                                       ('C52', (6.1, 3.5, 180), ('L50', 2)), ('C53', (6.1, 5.6, 180), ('L50', 2))):
        if near(p(ref, 1), p(pr, pn)) > near(p(ref, 2), p(pr, pn)):
            del b.placed[ref]
            put(ref, x, y, rot + 180)
        assert near(p(ref, 1), p(pr, pn)) < near(p(ref, 2), p(pr, pn)), ref


def buck_copper(b):
    t = lambda x, y: xf(BX, BY, BTH, x, y)
    T = lambda net, pts, w, lay='F': b.track(net, [t(*q) for q in pts], w, lay)
    Z = lambda net, pts, **kw: b.zone(net, 'F', [t(*q) for q in pts], **kw)
    Vt = lambda net, x, y: b.via(net, *t(x, y), 0.7, 0.35)
    p = b.pad_xy
    # input loop: VIN pin -> C50 pad 1, GND pin -> C50 pad 2, both as short as the parts allow
    b.track('VBAT', [p('U3', 3), p('C50', 1)], 0.6)
    b.track('VBAT', [p('U3', 2), p('U3', 3)], 0.3)             # EN tied to VIN
    b.track('GND', [p('U3', 4), p('C50', 2)], 0.6)
    b.track('VBAT', [p('C50', 1), p('C58', 1)], 0.8)
    Z('VBAT', [(-3.0, 1.35), (-0.45, 1.35), (-0.45, 5.75), (-3.0, 5.75)], prio=3, solid=True)
    for y in (1.85, 2.95, 4.05, 5.15):
        Vt('VBAT', -2.45, y)
    # bootstrap loop: BST -> C51 -> SW, about 2 mm
    b.track('LG_BST', [p('U3', 6), p('C51', 1)], 0.4)
    # switch node: SW pin -> C51 pad 2 -> inductor pad 1, one short 0.8 mm strip
    b.track('LG_SW', [p('U3', 5), p('C51', 2), p('L50', 1)], 0.8)
    # ground: one pour joining U3 GND, both input capacitors and both output capacitors, with vias to In1
    Z('GND', [(0.35, 1.8), (3.75, 1.8), (3.75, 2.4), (5.75, 2.4), (5.75, 6.75), (0.35, 6.75)], prio=3, solid=True)
    for q in ((2.2, 2.5), (3.2, 3.3), (2.2, 3.7), (3.3, 4.6), (2.0, 5.8), (3.4, 6.1), (4.1, 5.25)):
        Vt('GND', *q)
    # output: inductor pad 2 -> C52 -> C53 on a 1.0 mm strip
    l2, c52, c53 = p('L50', 2), p('C52', 1), p('C53', 1)
    b.track('V5', [l2, c52, c53], 1.0)
    # FB senses the output at the inductor's output pad, routed around the top of the inductor (nothing under it)
    b.track('V5', [p('U3', 1)] + [t(*q) for q in ((-2.0, -0.95), (-2.0, -2.85), (7.335, -2.85))] + [p('L50', 2)], 0.25)


def link_5v(b):
    """5 V from the buck's output capacitors straight up to the neck connector's 5 V pins (1.0 mm, about 15 mm)."""
    p = b.pad_xy
    c53 = p('C53', 1)
    v5 = sorted([pad for pad in b.fp['J8'].Pads() if pad.GetNetname() == '/V5'], key=lambda q: q.GetPosition().x)
    xs = [ToMM(q.GetPosition().x) - OX for q in v5]
    ys = [ToMM(q.GetPosition().y) - OY for q in v5]
    others = [ToMM(q.GetPosition().x) - OX for q in b.fp['J8'].Pads() if q.GetNetname() not in ('/V5', '/GND')]
    if not xs or min(others) < max(xs):
        print('link_5v: J8 5 V pins are not the leftmost pins any more; 5 V left to the autorouter')
        return
    x0, yrow = 15.0, ys[0] + 1.65
    b.track('V5', [c53, (c53[0], 17.6), (x0, 17.0), (x0, yrow), (xs[-1], yrow)], 1.0)
    for x, y in zip(xs, ys):
        b.track('V5', [(x, yrow), (x, y)], 0.6)


def build():
    b = Board(os.path.join(OUT, 'microduck_body.net.json'), W, H, radius=1.5)
    P = b.put
    P('H1', 2.5, 2.5); P('H2', W - 2.5, 2.5); P('H3', 2.5, H - 2.5); P('H4', W - 2.5, H - 2.5)
    # leg connectors, side entry on the long edges
    # the mating side faces the board edge: pins inboard, plug enters from the side
    P('J21', -0.1, 11.0, 90, anchor='l')           # robot right leg (board left)
    P('J11', W + 0.1, 11.0, 270, anchor='r')       # robot left leg (board right)
    # centre: tall top-entry connectors
    # head link and head servo chain: pin rows horizontal, in the centre. Their cables leave forward between the hip
    # servos and go up through the opening in the trunk base, so a flat cable bends without a twist.
    P('J8', 22.0, 6.0, 0)                          # head link
    P('J31', 22.0, 13.2, 0, anchor='c')            # head servo chain
    # torso IMU with its decoupling, between the head connector and the left leg connector
    P('U5', 30.3, 12.5)
    P('C56', 30.3, 9.9); P('C57', 30.3, 15.1)
    # link isolation (docs/link.md): positions set during integration
    # I2C buffer with its resistors in the free strip right of F11, IMU-interrupt inverter below F11
    P('U60', 37.8, 20.2, 90)
    for ref, y in (('R60', 17.6), ('R61', 18.8), ('R62', 20.0), ('C60', 21.2)):
        P(ref, 40.8, y)
    P('U62', 34.6, 23.4); P('C62', 34.6, 25.7)
    # battery: pads at the top edge (the contact board is above the board), FETs right below them
    P('J1', 11.55, 2.2, 180, anchor='o')
    P('Q1', QX, Q1Y, 90, anchor='o'); P('Q2', QX, Q2Y, 270, anchor='o')
    P('J2', -0.1, 20.5, 270, anchor='l')
    P('C1', 23.0, 29.2, 0); P('C3', 32.0, 29.2, 0)
    P('D1', 22.6, 24.6, 0)
    # one fuse per servo chain, output pad (2) towards the connector
    for ref, x, y in FUSES:
        P(ref, x, y, 90, anchor='o')
        if b.pad_xy(ref, 2)[1] > b.pad_xy(ref, 1)[1]:
            del b.placed[ref]; P(ref, x, y, 270, anchor='o')
    # bulk decoupling of the battery plane next to each connector
    P('C10', 34.9, 4.2)
    for ref, x, y in (('C20', 12.6, 16.0), ('C30', 24.9, 18.0)):
        P(ref, x, y, 90)
        if b.pad_xy(ref, 1)[1] < b.pad_xy(ref, 2)[1]:      # pad 1 (battery) down, towards the fuse input
            del b.placed[ref]; P(ref, x, y, 270)
    # 5 V logic supply (hand-laid cell, lower left) and 3.3 V for the IMU
    place_buck(b)
    P('U4', 28.3, 18.0); P('C55', 27.0, 21.3); P('C54', 30.6, 21.3)
    P('D3', 30.6, 24.0)
    # ================= back side: small parts only =================
    # only inside the window where both battery supports are flat behind the board (x 16.5-27, y 15.4-25.6),
    # clear of the vias at F31's input
    for ref, x, y in (('R1', 17.3, 16.95), ('R2', 19.3, 16.95), ('D40', 24.0, 16.95), ('D41', 26.0, 16.95),
                      ('R7', 17.3, 23.9), ('D42', 19.3, 23.9)):
        P(ref, x, y, 90, side='B')
    P('U61', 22.2, 22.4, 0, side='B'); P('R63', 25.1, 21.0, 90, side='B'); P('C61', 26.3, 21.0, 90, side='B')   # link enable
    # test pads are flat: they go below the window
    for ref, x in (('TP1', 17.5), ('TP2', 20.0), ('TP3', 22.5), ('TP4', 25.0)):
        P(ref, x, 28.6, 0, side='B')
    return b


def battery_path(b):
    """Wire pad -> Q1 -> Q2 -> battery planes, all within 12 mm of the pad."""
    p = b.pad_xy
    j = p('J1', 1)
    # VBAT_IN: the wire pad and Q1's drain share one 3.7 mm wide pour on the front and on the back
    for lay, prio in (('F', 3), ('B', 3)):
        b.zone('VBAT_IN', lay, [(9.6, 0.6), (13.3, 0.6), (13.3, 5.2 if lay == 'F' else 4.6), (9.6, 5.2 if lay == 'F' else 4.6)],
               prio=prio, solid=True)
    for x in (10.3, 11.1, 11.9, 12.7):
        b.via('VBAT_IN', x, 3.95, 0.7, 0.35)
    # VBAT_MID: the two source rows face each other; one Z-shaped pour joins them (gate pins stay outside it)
    s1 = sorted(p('Q1', n) for n in (1, 2, 3))       # Q1 source pins, one row
    s2 = sorted(p('Q2', n) for n in (1, 2, 3))
    y1, y2 = s1[0][1], s2[0][1]
    assert y1 < y2, 'Q1 sources must face Q2 sources'
    xa0, xa1 = s1[0][0] - 0.35, s1[-1][0] + 0.35
    xb0, xb1 = s2[0][0] - 0.35, s2[-1][0] + 0.35
    ym = (y1 + y2) / 2
    b.zone('VBAT_MID', 'F', [(xa0, y1 - 0.45), (xa1, y1 - 0.45), (xa1, ym - 0.3), (xb1, ym - 0.3), (xb1, y2 + 0.45),
                             (xb0, y2 + 0.45), (xb0, ym + 0.3), (xa0, ym + 0.3)], prio=3, solid=True)
    b.via('VBAT_MID', QX, ym, 0.7, 0.35)              # for R1 on the back
    r1 = p('R1', 2)
    assert r1[1] < p('R1', 1)[1], 'R1 pad 2 (VBAT_MID) is expected at the top'
    b.track('VBAT_MID', [(QX, ym), (14.2, ym), (14.2, r1[1] - 2.2), (r1[0] - 2.2, r1[1]), r1], 0.4, 'B')
    # gates: a short stub outwards and a via each; the autorouter joins them to R1/R2 on the back
    for q, dx in (('Q1', 0.8), ('Q2', -0.8)):
        g = p(q, 4)
        b.track('PWR_GATE', [g, (g[0] + dx, g[1])], 0.3)
        b.via('PWR_GATE', g[0] + dx, g[1], 0.6, 0.3)
    # VBAT: Q2's drain into the battery planes through six vias beside the pad
    b.zone('VBAT', 'F', [(10.1, 10.6), (13.45, 10.6), (13.45, 13.35), (10.1, 13.35)], prio=3, solid=True)
    for v in ((13.05, 10.75), (13.05, 11.55), (13.05, 12.35), (10.7, 12.95), (11.5, 12.95), (12.3, 12.95)):
        b.via('VBAT', v[0], v[1], 0.7, 0.35)


def fuse_copper(b):
    """Each fuse: input pad on the battery plane through three vias, output pad to the connector supply pin, 1.0 mm."""
    p = b.pad_xy
    # right leg (J21, board left): down the inside of the connector, clear of its ground pin
    f2, j2 = p('F21', 2), p('J21', 2)
    b.track('VS_R', [j2, (9.3, j2[1]), (9.3, f2[1]), f2], 1.0)
    b.track('VS_R', [j2, (9.3, j2[1]), (9.3, f2[1] - 0.1)], 1.0, 'B')          # same path on the back, in parallel
    for y in (f2[1] - 0.9, f2[1] - 0.1):
        b.via('VS_R', 9.3, y, 0.7, 0.35)
    # head (J31): straight up under the connector to its middle pin
    f2, j2 = p('F31', 2), p('J31', 2)
    b.track('VS_H', [f2, (j2[0], f2[1]), j2], 1.5)
    # left leg (J11, board right): up beside the connector, around its data pin, into the middle pin
    f2, j2 = p('F11', 2), p('J11', 2)
    b.track('VS_L', [f2, (f2[0], 15.5), (33.1, 15.5), (33.1, j2[1]), j2], 1.0)
    b.track('VS_L', [(f2[0], f2[1] - 1.2), (f2[0], 15.5), (33.1, 15.5), (33.1, j2[1]), j2], 1.0, 'B')
    for v in ((f2[0], f2[1] - 1.2), (33.1, 14.6)):
        b.via('VS_L', v[0], v[1], 0.7, 0.35)
    # inputs
    for ref in ('F21', 'F31', 'F11'):
        x, y = p(ref, 1)
        if ref == 'F21':        # shares a pour with C20's battery pad
            c = p('C20', 1)
            b.zone('VBAT', 'F', [(9.5, 16.75), (13.5, 16.75), (13.5, 18.25), (9.5, 18.25)], prio=3, solid=True)
            vias = ((11.85, 18.0), (12.65, 18.0), (13.45, 18.0))
        else:
            b.zone('VBAT', 'F', [(x - 1.0, y - 0.6), (x + 1.0, y - 0.6), (x + 1.0, y + 1.65), (x - 1.0, y + 1.65)], prio=3, solid=True)
            vias = ((x - 0.8, y + 1.25), (x, y + 1.25), (x + 0.8, y + 1.25))
        for v in vias:
            b.via('VBAT', v[0], v[1], 0.7, 0.35)


def gnd_vias(b):
    """Extra vias from the front ground pour to the In1 plane next to every ground pin that carries servo or battery
    current, so the return does not depend on the four thermal spokes of the inner plane alone."""
    for v in ((5.6, 4.0), (8.3, 4.0),               # battery pad J1
              (6.3, 15.3), (7.9, 15.3),             # J21
              (36.7, 7.5), (36.7, 9.5),             # J11
              (18.3, 14.9), (19.9, 14.9)):          # J31
        b.via('GND', v[0], v[1], 0.7, 0.35)


def zones(b):
    """Planes present while autorouting. In1 = ground, In2 = switched battery voltage."""
    b.rect('GND', 'In1', 0.3, 0.3, W - 0.3, H - 0.3, prio=0)
    battery_path(b)
    fuse_copper(b)
    buck_copper(b)
    link_5v(b)
    gnd_vias(b)
    b.rect('VBAT', 'In2', 0.4, 0.4, W - 0.4, H - 0.4, prio=1, solid=True)


def post_route(pcb):
    """Called by route.py after the autorouter. The board is 1.0 mm thick to keep clear of the hip servos."""
    pcb.GetDesignSettings().SetBoardThickness(FromMM(1.0))
    b = Board.wrap(pcb, W, H)
    # the battery plane again on the back, so a signal crossing the inner plane cannot cut it in two
    b.rect('VBAT', 'B', 0.4, 0.4, W - 0.4, H - 0.4, prio=2, solid=True)
    free = lambda x, y: not any(x0 < x < x1 and y0 < y < y1 for x0, y0, x1, y1 in KEEP_CLEAR)
    n = b.stitch_checked('GND', [(x + 0.5 * (int(y) % 2), y) for y in [2.0 + 3.0 * k for k in range(10)] for x in [3.0 + 3.0 * i for i in range(13)]
                                   if not (y < 4.5 and 4.0 < x < 14.0) and free(x + 0.5 * (int(y) % 2), y)], maxn=40)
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
