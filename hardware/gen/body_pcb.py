"""Body PCB (power board) placement: 42 x 32 mm, sits on the front of the battery support between the hips and
stays inside the 43 mm wide plate of the original support.

Board X runs towards the robot's left (+Y of the trunk), board Y runs down (-Z of the trunk); the component
side faces forward. Only small parts go on the back.
Run with KiCad python.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcbgen import *

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'body')
W, H = 42.0, 32.0
POWER = ['VBAT_IN', 'VBAT_MID']
# the battery node is carried by planes and hand-laid tracks; the router only adds small loads
MID = ['VBAT', 'V5', '+3V3', 'LG_SW']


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
    # link isolation (docs/link.md): IMU interrupt inverter between the leg connector and the battery pads,
    # I2C buffer and its resistors in the free corner below the switch connector
    P('U62', 11.4, 5.6); P('C62', 11.4, 8.0)
    P('U60', 7.0, 26.85, 90)
    P('R60', 1.55, 24.1); P('R61', 3.65, 24.1); P('R62', 1.55, 25.3); P('C60', 3.65, 25.3)
    # battery section, lower left
    P('Q1', 11.0, 24.8, 270); P('Q2', 15.3, 24.8, 270)
    P('J1', 11.55, 2.2, 180, anchor='o')            # battery pads at the top edge: the contact board is above the board
    P('J2', -0.1, 20.5, 270, anchor='l')
    P('C1', 23.0, 29.2, 0); P('C3', 32.0, 29.2, 0)
    P('D1', 22.6, 24.6, 0)
    # logic supply, right side
    b.pack(['U3', 'L50', 'C50', 'C51', 'C52', 'C53'], 27.2, 18.5, 41.6, 27.0, gap=0.4)
    P('U4', 23.4, 18.0); P('C54', 22.1, 21.4); P('C55', 25.2, 21.4)
    P('D3', 30.3, 17.3)
    # connector decoupling on the front
    P('C20', 10.4, 11.0, 90); P('C10', 34.9, 4.2); P('C30', 13.5, 13.2, 90)
    # ================= back side: small parts only =================
    # only inside the window where both battery supports are flat behind the board
    b.pack(['R1', 'R2', 'R7', 'D40', 'D41', 'D42', 'TP1', 'TP2', 'TP3', 'TP4'], 16.5, 15.4, 27.0, 25.6, side='B', rot=90, gap=0.5)
    P('U61', 21.0, 23.7, 0, side='B'); P('R63', 23.8, 23.6, 90, side='B'); P('C61', 25.0, 23.6, 90, side='B')   # link enable
    return b


def battery_path(b):
    """Hand-laid battery path: wire pad -> Q1 -> Q2 -> battery plane (In2 and the back)."""
    p = b.pad_xy
    j, q1d = p('J1', 1), p('Q1', 5)
    # J1 is through-hole at the top edge: run down the back of the board, then through vias into Q1's drain pad
    x = q1d[0] - 0.6
    b.track('VBAT_IN', [j, (x, j[1] + abs(j[0] - x)), (x, q1d[1])], 1.5, 'B')
    for dy in (-0.7, 0.7):
        b.via('VBAT_IN', q1d[0] - 0.6, q1d[1] + dy, 0.7, 0.35)
    b.track('VBAT_IN', [(q1d[0] - 0.6, q1d[1] - 0.7), (q1d[0] - 0.6, q1d[1] + 0.7)], 1.0, 'B')
    s1, s2 = p('Q1', 2), p('Q2', 2)
    off = 1.9 if s1[1] > q1d[1] else -1.9             # run the source link on the far side of the pads
    b.track('VBAT_MID', [s1, (s1[0], s1[1] + off), (s2[0], s2[1] + off), s2], 1.0)
    q2d = p('Q2', 5)
    for dx, dy in ((0.6, -0.8), (0.6, 0.8), (-0.4, 0.0)):
        b.via('VBAT', q2d[0] + dx, q2d[1] + dy, 0.7, 0.35)


def zones(b):
    """Planes present while autorouting. In1 = ground, In2 = switched battery voltage."""
    b.rect('GND', 'In1', 0.3, 0.3, W - 0.3, H - 0.3, prio=0)
    battery_path(b)
    b.rect('VBAT', 'In2', 0.4, 0.4, W - 0.4, H - 0.4, prio=1, solid=True)


def post_route(pcb):
    """Called by route.py after the autorouter. The board is 1.0 mm thick to keep clear of the hip servos."""
    pcb.GetDesignSettings().SetBoardThickness(FromMM(1.0))
    b = Board.wrap(pcb, W, H)
    # the battery plane again on the back, so a signal crossing the inner plane cannot cut it in two
    b.rect('VBAT', 'B', 0.4, 0.4, W - 0.4, H - 0.4, prio=2, solid=True)
    n = b.stitch_checked('GND', [(x + 0.5 * (int(y) % 2), y) for y in [2.0 + 3.0 * k for k in range(10)] for x in [3.0 + 3.0 * i for i in range(13)]
                                   if not (y < 4.5 and 4.0 < x < 14.0)], maxn=40)      # keep clear of the battery wire pads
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
