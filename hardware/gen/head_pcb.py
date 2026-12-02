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
    b = Board(os.path.join(OUT, 'microduck_head.net.json'), W, H, radius=3.0)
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
    # strips beside the module
    b.pack(['U40', 'U41', 'U42'], 8.0, 25.4, 26.0, 29.7, rot=0, gap=1.2)
    b.pack(['SW1', 'SW2', 'D10', 'R11'], 7.6, 0.4, 26.0, 4.6, gap=0.6, rots={'D10': 90, 'R11': 90})
    # ---- parts that must line up with the face (board centre = eye centre in both robot variants) ----
    P('D20', 30.5, 15.5); P('D21', 36.5, 15.5)      # eye LEDs, behind the eye opening where the camera lens was
    P('U6', 54.6, 16.0, 90)                         # ToF, 22 mm left of the eye centre: behind the face's ToF slot
    P('U7', 31.2, 5.3, 0, side='B')                 # microphone on the back: its bottom port opens to the front
    # ---- the rest, right of the module ----
    P('U5', 41.6, 16.0)                             # head IMU
    b.pack(['U3', 'C13'], 27.0, 21.5, 30.6, 29.6, rot=90, gap=0.4)
    b.pack(['U2', 'C1', 'C3', 'D1', 'D2'], 35.5, 7.0, 50.2, 13.6, gap=0.4)
    P('C2', 47.2, 22.6, 0)
    P('U8', 53.0, 9.4)                              # amp next to the speaker connector
    # ================= bottom side: passives =================
    b.pack(['C40', 'R40', 'R50', 'R70', 'C41', 'R41', 'R51', 'R71', 'C42', 'R42', 'R52', 'R72'],
           7.0, 21.9, 30.4, 29.7, side='B', rot=90, gap=0.9)
    b.pack(['R10', 'C12', 'C10', 'C11', 'TP1', 'TP2'], 7.0, 0.4, 27.0, 7.6, side='B', rot=90, gap=0.7)
    b.pack(['R1', 'R2', 'R3', 'D3', 'R20', 'R21', 'R22', 'R23', 'C22', 'C23', 'C30', 'R30'],
           34.6, 0.6, 58.0, 8.4, side='B', rot=90, gap=0.7)
    b.pack(['R12', 'R13', 'R32', 'C33', 'C34', 'C20', 'C21', 'C31', 'C32', 'R31'], 42.5, 20.4, 58.0, 29.4, side='B', rot=90, gap=0.7)
    return b


def zones(b):
    b.rect('GND', 'In1', 0.3, 0.3, W - 0.3, H - 0.3, prio=0)


def post_route(pcb):
    pass


if __name__ == '__main__':
    b = build()
    zones(b)
    b.tidy_refs()
    b.save(os.path.join(OUT, 'microduck_head.kicad_pcb'))
    write_pro(os.path.join(OUT, 'microduck_head.kicad_pro'), 'microduck_head', POWER, MID)
    print('saved')
