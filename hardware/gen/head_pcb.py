"""Head PCB (master) placement. Pi Zero outline 65 x 30 mm, holes 58 x 23 mm. Run with KiCad python."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcbgen import *

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'head')
W, H = 65.0, 30.0
POWER = []
MID = ['V5', 'V5_SYS', '+3V3', 'VBUS', 'SPK_P', 'SPK_N']


def build():
    b = Board(os.path.join(OUT, 'microduck_head.net.json'), W, H, radius=(5.25, 3.0))   # top corners 5.25 mm: clear of the HD-1910 head shell (docs/mechanical.md)
    P = b.put
    b.module_body_courtyard('U1', -8.5, -12.9, 8.5, 12.9)
    P('U1', 12.9, 15.0, 90, anchor='o')            # antenna towards the left short edge
    P('H1', 3.5, 3.5); P('H2', 61.5, 3.5); P('H3', 3.5, 26.5); P('H4', 61.5, 26.5)
    # connectors on the edges
    # body link: top-entry connector on the BACK of the board, pin row horizontal. The cable comes up the neck into
    # the cavity behind the board, so it plugs in from behind without a twist (pin 1 on the same side as on the body board).
    P('J1', 44.0, 14.5, 0, side='B')
    P('J2', 36.0, 30.6, 0, anchor='b')             # USB-C, bottom long edge next to the module's USB pins
    P('J4', 65.3, 11.0, 90, anchor='r')            # speaker
    # strips beside the module. The bus transceivers stand upright so the corner below the module's 3.3 V pin is
    # free for its decoupling (C10, C11) and the USB pair has room to reach the module's USB pins.
    # Each one's RX pad sits under the module's RX pin of its bus (transceiver_ties()).
    for u, x in (('U40', 12.47), ('U41', 16.28), ('U42', 20.09)):
        P(u, x, 27.125, 90, anchor='o')
    b.pack(['SW1', 'SW2', 'D10', 'R11'], 7.6, 0.4, 26.0, 4.6, gap=0.6, rots={'D10': 90, 'R11': 90})
    # ---- parts that must line up with the face (board centre = eye centre in both robot variants) ----
    P('D20', 30.5, 15.5); P('D21', 36.5, 15.5)      # eye LEDs, behind the eye opening where the camera lens was
    P('U6', 54.6, 16.0, 90)                         # ToF, 22 mm left of the eye centre: behind the face's ToF slot
    P('U7', 31.2, 5.3, 0, side='B')                 # microphone on the back: its bottom port opens to the front
    # ---- the rest, right of the module ----
    P('U5', 41.6, 16.0)                             # head IMU
    # USB ESD part turned so the connector-side pins face the connector's pad row and the module-side pins face
    # the module: the pair then runs on F.Cu without crossing (usb_pair())
    P('U3', 28.745, 23.595, 270, anchor='o')
    P('C13', 43.8, 27.6, 90)                        # VBUS capacitor, below the bulk capacitor
    b.pack(['C1', 'D1', 'D2'], 35.5, 7.0, 50.2, 13.6, gap=0.4)
    # ESP32 supply decoupling right at the module's 3.3 V pin (U1 pad 2) and its ground pin (pad 1)
    face(b, 'C11', 8.3, 25.25, 'F', 0, 1, +1)
    face(b, 'C10', 8.3, 27.15, 'F', 0, 1, +1)
    # 3.3 V buck on the back, behind the module (clear of its pad rows and thermal vias): L1, U2, C4 input,
    # C3 output, R4/R5 feedback. Output into the In2 3.3 V plane and a hand-laid back track to C10 (supply_path())
    b.put('U2', 22.0, 10.0, 0, 'B')                 # SW pin 3 top left, VIN pin 4 top right (checked in supply_path)
    face(b, 'L1', 18.15, 9.05, 'B', 0, 1, +1)
    face(b, 'C3', 17.55, 12.3, 'B', 90, 1, -2)
    face(b, 'C4', 25.3, 10.0, 'B', 90, 1, -2)
    P('R4', 21.4, 12.9, 0, side='B'); P('R5', 21.4, 14.6, 0, side='B')
    P('C2', 47.2, 22.6, 0)
    P('U8', 53.0, 9.4)                              # amp next to the speaker connector
    # ================= bottom side: passives =================
    # bus passives behind the transceivers, right of C10's vias
    b.pack(['C40', 'R40', 'R50', 'R70', 'C41', 'R41', 'R51', 'R71', 'C42', 'R42', 'R52', 'R72'],
           11.0, 21.9, 30.4, 29.3, side='B', rot=90, gap=0.9)
    b.pack(['R10', 'C12', 'TP1', 'TP2'], 7.0, 0.4, 27.0, 7.6, side='B', rot=90, gap=0.7)
    b.pack(['R1', 'R2', 'R3', 'D3', 'R20', 'R21', 'R22', 'R23', 'C22', 'C23', 'C30', 'R30'],
           34.6, 0.6, 58.0, 8.4, side='B', rot=90, gap=0.7)
    b.pack(['R12', 'R13', 'R32', 'C33', 'C34', 'C20', 'C21', 'C31', 'C32', 'R31'], 42.5, 20.4, 58.0, 29.4, side='B', rot=90, gap=0.7)
    return b


def face(b, ref, x, y, side, rot, pad, direction):
    """Place ref centred at x, y and turn it 180 degrees if needed so that pad lies towards direction
    (+1 right, -1 left, +2 down, -2 up of the part centre)."""
    b.put(ref, x, y, rot, side)
    px, py = b.pad_xy(ref, pad)
    d = {1: px - x, -1: x - px, 2: py - y, -2: y - py}[direction]
    if d < 0:
        del b.placed[ref]
        b.put(ref, x, y, rot + 180, side)


def supply_path(b):
    """Issue #3/#4: 3.3 V from the buck on the back straight into the module's 3.3 V pin, with short ground."""
    p = b.pad_xy
    u2, u1 = p('U1', 2), p('U1', 1)
    c11v, c11g, c10v, c10g = p('C11', 1), p('C11', 2), p('C10', 1), p('C10', 2)
    # front: module pad 2 -> C11 -> C10 -> two vias to the back; module pad 1 (GND) -> C11 -> C10 -> ground vias
    b.track('+3V3', [(u2[0], u2[1] + 0.3), (c11v[0], c11v[1]), (c10v[0], c10v[1])], 0.8)
    b.track('GND', [(u1[0], u1[1] + 0.3), (c11g[0], c11g[1]), (c10g[0], c10g[1])], 0.8)
    vx = c10v[0] + 1.2
    b.track('+3V3', [c10v, (vx, c10v[1])], 0.8)
    b.track('+3V3', [(vx, c10v[1] - 0.4), (vx, c10v[1] + 0.4)], 0.6)
    for dy in (-0.4, 0.4):
        b.via('+3V3', vx, c10v[1] + dy, 0.6, 0.3)
    for gx in (c10g[0], c10g[0] + 0.95):
        b.via('GND', gx, c10g[1] + 1.5, 0.6, 0.3)
    b.track('GND', [c10g, (c10g[0], c10g[1] + 1.5), (c10g[0] + 0.95, c10g[1] + 1.5)], 0.6)
    # back, buck: U2 SW -> L1 -> C3 -> vias into the In2 plane; C4 -> U2 VIN; ground vias at U2, C3 and C4
    sw, gnd, vin = p('U2', 3), p('U2', 2), p('U2', 4)
    assert sw[0] < vin[0] and abs(sw[1] - vin[1]) < 0.01, 'U2 orientation'
    l1, l2 = p('L1', 1), p('L1', 2)
    c3v, c3g, c4v, c4g = p('C3', 1), p('C3', 2), p('C4', 1), p('C4', 2)
    b.track('SW3V3', [sw, l1], 0.6, 'B')
    b.track('+3V3', [l2, c3v], 0.8, 'B')
    ox = c3v[0] - 1.35
    b.track('+3V3', [c3v, (ox, c3v[1]), (ox, c3v[1] + 0.85)], 0.6, 'B')
    for dy in (0, 0.85):
        b.via('+3V3', ox, c3v[1] + dy, 0.6, 0.3)
    # and a back track from the buck output to C10's vias, beside the module's thermal vias and the bus passives
    b.track('+3V3', [(ox, c3v[1] + 0.85), (12.6, c3v[1] + 0.85), (12.6, 21.4), (vx, 21.4), (vx, c10v[1] + 0.4)], 0.6, 'B')
    b.track('GND', [c3g, (c3g[0] - 1.15, c3g[1])], 0.5, 'B')
    b.via('GND', c3g[0] - 1.15, c3g[1], 0.6, 0.3)
    mx = (sw[0] + vin[0]) / 2                         # between the two pad columns, under the IC body
    b.track('GND', [gnd, (mx, gnd[1])], 0.3, 'B')
    b.via('GND', mx, gnd[1], 0.5, 0.25)
    b.track('V5_SYS', [vin, c4v], 0.6, 'B')
    g = (c4g[0] - 1.3, c4g[1] + 1.05)
    b.track('GND', [c4g, g], 0.5, 'B')
    b.via('GND', g[0], g[1], 0.6, 0.3)
    # buck input from the diode-OR capacitor C1 on the front: back track, then one via next to C1
    c1 = p('C1', 1)
    vv = (c1[0] - 1.6, c4v[1])
    b.track('V5_SYS', [c4v, vv], 0.6, 'B')
    b.via('V5_SYS', vv[0], vv[1], 0.6, 0.3)
    b.track('V5_SYS', [vv, (vv[0], c1[1]), c1], 0.6)


# USB pair: 0.25 mm tracks, 0.16 mm gap. On the assumed JLC04161H-7628 stack-up (0.21 mm prepreg to the In1
# ground plane, er about 4.4) that is about 90 ohm differential (docs/head-power.md, section USB)
UW, UP = 0.25, 0.41


def usb_pair(b):
    """Issue #5: D+ and D- side by side on F.Cu from the USB-C pads through U3 to the module, over the In1 ground
    plane, which is kept free of other tracks and vias under the pair."""
    p = b.pad_xy
    a6, a7, b6, b7 = p('J2', 'A6'), p('J2', 'A7'), p('J2', 'B6'), p('J2', 'B7')
    top, bot = a6[1] - 0.725, a6[1] + 0.725           # pad ends (1.45 mm long pads)
    # the connector's two D- pads tied above the pad row, the two D+ pads below it (under the connector body)
    b.track('USB_CDM', [(b7[0], top + 0.2), (b7[0], top - 0.45), (a7[0], top - 0.45), (a7[0], top + 0.2)], 0.2)
    b.track('USB_CDP', [(a6[0], bot - 0.2), (a6[0], bot + 0.37), (b6[0], bot + 0.37), (b6[0], bot - 0.2)], 0.2)
    cdp, cdm = p('U3', 3), p('U3', 1)                 # connector side of the ESD part, facing the connector
    yp = top - 0.45 - 0.4 - UP                        # D+ above (outer), D- below
    ym = yp + UP
    b.track('USB_CDP', [(b6[0], top + 0.2), (b6[0], yp), (cdp[0], yp), (cdp[0], cdp[1])], UW)
    b.track('USB_CDM', [(a7[0], top - 0.45), (a7[0], ym), (cdm[0], ym), (cdm[0], cdm[1])], UW)
    dp, dm = p('U3', 4), p('U3', 6)                   # module side
    m14, m13 = p('U1', 14), p('U1', 13)
    yq = dp[1] + 1.27                                 # DP above (inner), DM below
    b.track('USB_DP', [dp, (dp[0], yq), (m14[0], yq), (m14[0], m14[1] + 0.3)], UW)
    b.track('USB_DM', [dm, (dm[0], yq + UP), (m13[0], yq + UP), (m13[0], m13[1] + 0.3)], UW)
    # ESD part ground and VBUS pins: short stubs to vias between the two signals
    g, vb = p('U3', 2), p('U3', 5)
    b.track('GND', [g, (g[0], g[1] - 0.95)], 0.3)
    b.via('GND', g[0], g[1] - 0.95, 0.5, 0.25)
    b.track('VBUS', [vb, (vb[0], vb[1] + 1.0)], 0.3)
    b.via('VBUS', vb[0], vb[1] + 1.0, 0.5, 0.25)
    # CC1 is enclosed by the pair: drop it through a via under the connector body
    cc1 = p('J2', 'A5')
    b.track('CC1', [cc1, (cc1[0], bot + 0.65)], 0.2)
    b.via('CC1', cc1[0], bot + 0.65, 0.5, 0.25)
    # the connector's left VBUS pad is enclosed too: under the connector body (clear of its plastic peg) to a via,
    # then on the back to the ESD part's VBUS via
    v4 = p('J2', 'A4')
    vv = (v4[0] + 0.3, bot + 1.6)
    b.track('VBUS', [v4, (v4[0], bot), (v4[0] + 0.3, bot + 0.3), vv], 0.2)
    b.via('VBUS', vv[0], vv[1], 0.5, 0.25)
    b.track('VBUS', [vv, (vv[0] - 0.75, vb[1] + 1.0), (vb[0], vb[1] + 1.0)], 0.3, 'B')
    # keep the router's tracks and vias off In1 under the pair (rule areas stay in the board as documentation)
    h = UW / 2 + 0.25
    b.keepout('In1', cdp[0] - h, yp - h, b6[0] + h, ym + h)
    b.keepout('In1', m13[0] - h, yq - h, dp[0] - 0.4, yq + UP + h)
    b.keepout('In1', dp[0] - 0.4, vb[1] + 1.3, dm[0] + h, yq + UP + h)
    b.keepout('In1', m13[0] - h, m13[1] + 0.8, m14[0] + h, yq)


def transceiver_ties(b):
    """Each 74LVC2G241 has DIR on pins 1 and 7 and the bus line on pins 2 and 3; tie them under the part, and drop
    its supply pin into the 3.3 V plane, so the router only has to bring the module signals down."""
    p = b.pad_xy
    # module pins DIR, RX, TX straight down to transceiver pads 7, 6, 5, with one jog just below the module pads
    for u, pins in (('U40', (4, 5, 6)), ('U41', (7, 8, 9)), ('U42', (10, 11, 12))):
        for mp, tp in zip(pins, (7, 6, 5)):
            (xm, ym), (xt, yt) = p('U1', mp), p(u, tp)
            net = b.fp[u].FindPadByNumber(str(tp)).GetNetname()[1:]
            pts = [(xm, ym), (xm, 24.8), (xt, 24.8), (xt, yt)]
            b.track(net, [q for i, q in enumerate(pts) if i == 0 or abs(q[0] - pts[i - 1][0]) + abs(q[1] - pts[i - 1][1]) > 1e-3], 0.2)
    for u in ('U40', 'U41', 'U42'):
        p1, p2, p3, p7, p8 = (p(u, n) for n in (1, 2, 3, 7, 8))
        mid = (p1[1] + p7[1]) / 2
        net = b.fp[u].FindPadByNumber('1').GetNetname()[1:]
        b.track(net, [p7, (p7[0], mid - 0.2), (p1[0], mid + 0.25), p1], 0.2)
        b.track(b.fp[u].FindPadByNumber('2').GetNetname()[1:], [p2, p3], 0.25)
        vx = p8[0] - 0.85
        b.track('+3V3', [p8, (vx, p8[1] - 0.45)], 0.3)
        b.via('+3V3', vx, p8[1] - 0.45, 0.5, 0.25)


def zones(b):
    b.rect('GND', 'In1', 0.3, 0.3, W - 0.3, H - 0.3, prio=0)
    # 3.3 V plane on In2: the buck sits in one corner now, so the sensors, transceivers and pull-ups take their
    # supply from the plane through vias (the router adds them, as it does for ground on In1)
    b.rect('+3V3', 'In2', 0.4, 0.4, W - 0.4, H - 0.4, prio=1, solid=True)
    supply_path(b)
    usb_pair(b)
    transceiver_ties(b)
    # the router does not keep its vias 0.2 mm from the board edge below the bus transceivers
    b.keepout('F', 6.5, 29.35, 22.5, 29.9)


def post_route(pcb):
    pass


if __name__ == '__main__':
    b = build()
    zones(b)
    b.tidy_refs()
    b.save(os.path.join(OUT, 'microduck_head.kicad_pcb'))
    write_pro(os.path.join(OUT, 'microduck_head.kicad_pro'), 'microduck_head', POWER, MID)
    print('saved')
