"""MicroDuck body PCB (power board): battery switch, servo connectors on battery voltage, logic supply, torso IMU.

Sits on the front of the battery support between the hips (where the clones put their IMU board).
The ESP32 is on the head board; this board is its peripheral.
"""
from kgen import Design
from head import LINK

PFET = 'Transistor_FET:DMP3013SFV'
C0805 = 'Capacitor_SMD:C_0805_2012Metric'
C0402 = 'Capacitor_SMD:C_0402_1005Metric'
R0402 = 'Resistor_SMD:R_0402_1005Metric'
EH_SIDE = 'Connector_JST:JST_EH_S3B-EH_1x03_P2.50mm_Horizontal'
EH_TOP = 'Connector_JST:JST_EH_B3B-EH-A_1x03_P2.50mm_Vertical'
SH2 = 'Connector_JST:JST_SH_SM02B-SRSS-TB_1x02-1MP_P1.00mm_Horizontal'
TP = 'TestPoint:TestPoint_Pad_D1.0mm'
BUSES = (('L', 'LEFT LEG'), ('R', 'RIGHT LEG'), ('H', 'HEAD'))


def build():
    d = Design('microduck_body', 'MicroDuck body PCB (power board) - battery switch, servo connectors, torso IMU', rev='C')

    d.block('bat', '1. Battery input (2S, 6.4-8.4 V): wire pads, reverse-polarity + main switch (back-to-back P-FET), bulk capacitors')
    d.add('J1', 'Connector_Generic:Conn_01x02', 'BATTERY 2S (pad 1 = +)', {1: 'VBAT_IN', 2: 'GND'},
          'Connector_Wire:SolderWire-0.5sqmm_1x02_P4.6mm_D0.9mm_OD2.1mm', note='0.5 mm2 leads from the battery contact board above')
    d.add('Q1', PFET, 'DMP3013SFV', {'D': 'VBAT_IN', 'S': 'VBAT_MID', 'G': 'PWR_GATE'}, note='reverse-polarity FET; alt AON7407')
    d.add('Q2', PFET, 'DMP3013SFV', {'D': 'VBAT', 'S': 'VBAT_MID', 'G': 'PWR_GATE'}, note='main switch FET')
    d.R('R1', '100k', 'PWR_GATE', 'VBAT_MID')
    d.R('R2', '10k', 'PWR_GATE', 'PWR_SW')
    d.add('J2', 'Connector_Generic_MountingPin:Conn_01x02_MountingPin', 'PWR SWITCH (closed=on)',
          {1: 'PWR_SW', 2: 'GND', 'MP': 'GND'}, SH2)
    d.add('D1', 'Device:D_TVS', 'SMAJ10CA', {1: 'VBAT', 2: 'GND'}, 'Diode_SMD:D_SMA')
    for r in ('C1', 'C3'):
        d.add(r, 'Device:C_Polarized', '100u 16V polymer, max 3.1 mm high', {1: 'VBAT', 2: 'GND'},
              'Capacitor_Tantalum_SMD:CP_EIA-7343-31_Kemet-D', note='bulk capacitance against brown-outs')

    d.block('conn', '2. Servo connectors (JST EH, XL330 pinout: 1 GND, 2 VDD, 3 DATA): switched battery voltage, unregulated, '
                    'as on the original MicroDuck; data lines come from the head board')
    for i, (b, label) in enumerate(BUSES):
        d.add('J%d1' % (i + 1), 'Connector_Generic:Conn_01x03', 'SERVO %s' % label,
              {1: 'GND', 2: 'VBAT', 3: 'DATA_' + b}, EH_SIDE if b != 'H' else EH_TOP)
        d.add('D%d' % (40 + i), 'Diode:ESD5Zxx', 'ESD5Z5.0T1G', {'K': 'DATA_' + b, 'A': 'GND'})
        d.add('C%d' % (10 + 10 * i), 'Device:C', '10u 25V', {1: 'VBAT', 2: 'GND'}, C0805)
    d.R('R7', '1k', 'V5', 'LED_PWR')
    d.add('D3', 'Device:LED', 'GREEN', {'A': 'LED_PWR', 'K': 'GND'}, 'LED_SMD:LED_0603_1608Metric')

    d.block('logic', '3. Logic supply: 5 V / 2 A for the head (AP63205), local 3.3 V for the IMU')
    d.add('U3', 'Regulator_Switching:AP63205WU', 'AP63205WU-7',
          {'IN': 'VBAT', 'EN': None, 'GND': 'GND', 'SW': 'LG_SW', 'BST': 'LG_BST', 'FB': 'V5'},
          note='EN left open = enabled (internal pull-up)')
    d.add('C50', 'Device:C', '10u 25V', {1: 'VBAT', 2: 'GND'}, C0805)
    d.C('C51', '100n', 'LG_BST', 'LG_SW')
    d.add('L50', 'Device:L', '4.7u 2A', {1: 'LG_SW', 2: 'V5'}, 'Inductor_SMD:L_Changjiang_FNR4030S')
    d.add('C52', 'Device:C', '22u 10V', {1: 'V5', 2: 'GND'}, C0805)
    d.add('C53', 'Device:C', '22u 10V', {1: 'V5', 2: 'GND'}, C0805)
    d.add('U4', 'Regulator_Linear:AP2112K-3.3', 'AP2112K-3.3TRG1', {'VIN': 'V5', 'EN': 'V5', 'GND': 'GND', 'VOUT': '+3V3'},
          lcsc='C51118')
    d.C('C54', '1u', '+3V3')
    d.C('C55', '1u', 'V5')

    d.block('imu', '4. Torso IMU LSM6DSV16X (I2C 0x6A) and link to the head board (JST GH 10-pin, locking)')
    d.add('U5', 'Sensor_Motion:LSM6DSL', 'LSM6DSV16XTR',
          {'SDO/SA0': 'GND', 'SDX': 'GND', 'SCX': 'GND', 'SDA': 'TIMU_SDA', 'SCL': 'TIMU_SCL', 'CS': '+3V3',
           'VDDIO': '+3V3', 'VDD': '+3V3', 'GND': 'GND', 'INT1': 'TIMU_INT1', 'INT2': None}, lcsc='C5267406')
    d.C('C56', '100n', '+3V3')
    d.C('C57', '100n', '+3V3')

    d.block('iso', '4a. Link isolation (docs/link.md): the torso IMU only ever sees the body 3.3 V. TCA4307 I2C buffer, '
                   'high-impedance while unpowered or disabled, enabled by an MCP120 only once the 5 V is above 4.4 V; '
                   'interrupt through an open-drain inverter with partial-power-down outputs (cable INT is active low)')
    d.add('U60', 'MicroDuck:TCA4307', 'TCA4307DGKR',
          {'EN': 'LINK_EN', 'SCLOUT': 'TIMU_SCL', 'SCLIN': 'B_SCL', 'GND': 'GND', 'READY': 'LINK_RDY',
           'SDAIN': 'B_SDA', 'SDAOUT': 'TIMU_SDA', 'VCC': '+3V3'},
          note='IN side = neck cable (pull-ups on the head board), OUT side = torso IMU')
    d.C('C60', '100n', '+3V3', fp=C0402)
    d.R('R60', '10k', 'TIMU_SDA', '+3V3', fp=R0402)
    d.R('R61', '10k', 'TIMU_SCL', '+3V3', fp=R0402)
    d.R('R62', '10k', 'LINK_RDY', '+3V3', fp=R0402)
    d.add('U61', 'Power_Supervisor:MCP120-xxxxTT', 'MCP120T-450I/TT', {'VDD': 'V5', 'VSS': 'GND', '~{RST}': 'LINK_EN'},
          note='open drain, trip 4.25-4.50 V, 150-700 ms release delay: buffer connects only with the head supply up')
    d.R('R63', '10k', 'LINK_EN', '+3V3', fp=R0402)
    d.C('C61', '100n', 'V5', fp=C0402)
    d.add('U62', '74xGxx:74LVC1G06', 'SN74LVC1G06DCKR', {2: 'TIMU_INT1', 4: 'B_IMU_INT', 5: '+3V3', 3: 'GND'},
          'Package_TO_SOT_SMD:SOT-353_SC-70-5', note='open drain with Ioff: never sources into the head, no clamp when unpowered')
    d.C('C62', '100n', '+3V3', fp=C0402)
    pins = dict(LINK)
    pins['MP'] = 'GND'
    d.add('J8', 'Connector_Generic_MountingPin:Conn_01x10_MountingPin', 'HEAD GH-10', pins,
          'Connector_JST:JST_GH_BM10B-GHS-TBT_1x10-1MP_P1.25mm_Vertical')

    d.block('tp', '5. Test points and mounting')
    for i, n in enumerate(['VBAT', 'V5', '+3V3', 'GND']):
        d.add('TP%d' % (i + 1), 'Connector:TestPoint', n, {1: n}, TP)
    for i in range(4):
        d.add('H%d' % (i + 1), 'Mechanical:MountingHole', 'M2', {}, 'MountingHole:MountingHole_2.2mm_M2')

    d.flags(['GND', 'VBAT_IN', 'VBAT', 'V5'])
    d.check()
    return d


if __name__ == '__main__':
    import os
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'body')
    os.makedirs(out, exist_ok=True)
    d = build()
    d.write_sch(os.path.join(out, 'microduck_body.kicad_sch'), paper='A2', width=560)
    d.write_netjson(os.path.join(out, 'microduck_body.net.json'))
    print(len(d.parts), 'parts,', len(d.nets()), 'nets')
