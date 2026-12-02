"""MicroDuck body PCB (power board): battery input, three 5 V servo bucks, torso IMU, servo connectors.

Sits on the front of the battery support between the hips (where the clones put their IMU board).
The ESP32 is on the head board; this board is its peripheral.
"""
from kgen import Design
from head import LINK

PFET = 'Transistor_FET:DMP3013SFV'
C0805 = 'Capacitor_SMD:C_0805_2012Metric'
EH_SIDE = 'Connector_JST:JST_EH_S3B-EH_1x03_P2.50mm_Horizontal'
EH_TOP = 'Connector_JST:JST_EH_B3B-EH-A_1x03_P2.50mm_Vertical'
SH2 = 'Connector_JST:JST_SH_SM02B-SRSS-TB_1x02-1MP_P1.00mm_Horizontal'
L_PWR = 'Inductor_SMD:L_Changjiang_FXL0630'
TP = 'TestPoint:TestPoint_Pad_D1.0mm'
BUSES = (('L', 'LEFT LEG'), ('R', 'RIGHT LEG'), ('H', 'HEAD'))


def build():
    d = Design('microduck_body', 'MicroDuck body PCB (power board) - battery, 3 x 5 V servo bucks, torso IMU', rev='B')

    d.block('bat', '1. Battery input (2S, 6.4-8.4 V): wire pads, reverse-polarity + main switch (back-to-back P-FET), current monitor')
    d.add('J1', 'Connector_Generic:Conn_01x02', 'BATTERY 2S (pad 1 = +)', {1: 'VBAT_IN', 2: 'GND'},
          'Connector_Wire:SolderWire-1sqmm_1x02_P5.4mm_D1.4mm_OD2.7mm', note='leads from the battery contact board')
    d.add('Q1', PFET, 'DMP3013SFV', {'D': 'VBAT_IN', 'S': 'VBAT_MID', 'G': 'PWR_GATE'}, note='reverse-polarity FET; alt AON7407')
    d.add('Q2', PFET, 'DMP3013SFV', {'D': 'VBAT', 'S': 'VBAT_MID', 'G': 'PWR_GATE'}, note='main switch FET')
    d.R('R1', '100k', 'PWR_GATE', 'VBAT_MID')
    d.R('R2', '10k', 'PWR_GATE', 'PWR_SW')
    d.add('J2', 'Connector_Generic_MountingPin:Conn_01x02_MountingPin', 'PWR SWITCH (closed=on)',
          {1: 'PWR_SW', 2: 'GND', 'MP': 'GND'}, SH2)
    d.add('D1', 'Device:D_TVS', 'SMAJ10CA', {1: 'VBAT', 2: 'GND'}, 'Diode_SMD:D_SMA')
    d.add('C1', 'Device:C_Polarized', '100u 16V polymer, max 3.1 mm high', {1: 'VIN_PWR', 2: 'GND'},
          'Capacitor_Tantalum_SMD:CP_EIA-7343-31_Kemet-D')
    d.R('R5', '5m 1% 2W', 'VBAT', 'VIN_PWR', fp='Resistor_SMD:R_2512_6332Metric')
    d.add('U2', 'Sensor_Energy:INA226', 'INA226AIDGSR',
          {'Vbus': 'VIN_PWR', 'Vin+': 'VBAT', 'Vin-': 'VIN_PWR', 'VS': '+3V3', 'GND': 'GND', 'A0': 'GND', 'A1': 'GND',
           'SDA': 'B_SDA', 'SCL': 'B_SCL', '~{Alert}': 'FAULT_N'}, lcsc='C49851', note='I2C 0x40: battery voltage and current')
    d.C('C2', '100n', '+3V3')

    d.block('buck', '2. Servo supply: one TPS565208 5.0 V buck per bus (about 3 A continuous, 5 A peak), enabled together by EN_BUS')
    for i, (b, label) in enumerate(BUSES):
        n = 10 + 10 * i
        d.add('U%d' % n, 'Regulator_Switching:TPS565208', 'TPS565208DDCR',
              {'VIN': 'VIN_PWR', 'EN': 'EN_BUS', 'GND': 'GND', 'SW': 'SW_' + b, 'VBST': 'BST_' + b, 'VFB': 'FB_' + b})
        d.add('L%d' % n, 'Device:L', '3.3u 6A max 3 mm high', {1: 'VS_' + b, 2: 'SW_' + b}, L_PWR)
        d.C('C%d' % n, '100n', 'BST_' + b, 'SW_' + b)
        d.R('R%d' % n, '54.9k 1%', 'VS_' + b, 'FB_' + b)
        d.R('R%d' % (n + 1), '10.0k 1%', 'FB_' + b, 'GND')
        d.add('C%d' % (n + 1), 'Device:C', '10u 25V', {1: 'VIN_PWR', 2: 'GND'}, C0805)
        d.add('C%d' % (n + 2), 'Device:C', '10u 25V', {1: 'VIN_PWR', 2: 'GND'}, C0805)
        for k in range(3):
            d.add('C%d' % (n + 3 + k), 'Device:C', '22u 10V', {1: 'GND', 2: 'VS_' + b}, C0805)

    d.block('en', '3. Servo power enable: head GPIO through the hardware kill loop; INA226 alert / FAULT_N low forces it off')
    d.add('J5', 'Connector_Generic_MountingPin:Conn_01x02_MountingPin', 'SERVO KILL (closed=armed)',
          {1: 'SERVO_EN', 2: 'EN_BUS', 'MP': 'GND'}, SH2)
    d.R('R6', '100k', 'EN_BUS', 'GND')
    d.add('D2', 'Device:D_Schottky', 'BAT54WS', {'A': 'EN_BUS', 'K': 'FAULT_N'}, 'Diode_SMD:D_SOD-323')
    d.R('R7', '1k', 'VS_H', 'LED_ARM')
    d.add('D3', 'Device:LED', 'RED', {'A': 'LED_ARM', 'K': 'GND'}, 'LED_SMD:LED_0603_1608Metric')

    d.block('conn', '4. Servo connectors (JST EH, XL330 pinout: 1 GND, 2 VDD, 3 DATA); data lines come from the head board')
    for i, (b, label) in enumerate(BUSES):
        for k in (1,):       # one connector per bus: the EH contact (3 A) matches the buck's continuous rating
            d.add('J%d%d' % (i + 1, k), 'Connector_Generic:Conn_01x03', 'SERVO %s' % label,
                  {1: 'GND', 2: 'VS_' + b, 3: 'DATA_' + b}, EH_SIDE if b != 'H' else EH_TOP)
        d.add('D%d' % (40 + i), 'Diode:ESD5Zxx', 'ESD5Z5.0T1G', {'K': 'DATA_' + b, 'A': 'GND'})

    d.block('logic', '5. Logic supply: 5 V / 2 A for the head (AP63205), local 3.3 V for IMU and current monitor')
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

    d.block('imu', '6. Torso IMU LSM6DSV16X (I2C 0x6A) and link to the head board (JST GH 12-pin, locking)')
    d.add('U5', 'Sensor_Motion:LSM6DSL', 'LSM6DSV16XTR',
          {'SDO/SA0': 'GND', 'SDX': 'GND', 'SCX': 'GND', 'SDA': 'B_SDA', 'SCL': 'B_SCL', 'CS': '+3V3',
           'VDDIO': '+3V3', 'VDD': '+3V3', 'GND': 'GND', 'INT1': 'B_IMU_INT', 'INT2': None}, lcsc='C5267406')
    d.C('C56', '100n', '+3V3')
    d.C('C57', '100n', '+3V3')
    pins = dict(LINK)
    pins['MP'] = 'GND'
    d.add('J8', 'Connector_Generic_MountingPin:Conn_01x12_MountingPin', 'HEAD GH-12', pins,
          'Connector_JST:JST_GH_BM12B-GHS-TBT_1x12-1MP_P1.25mm_Vertical')

    d.block('tp', '7. Test points and mounting')
    for i, n in enumerate(['VBAT', 'V5', '+3V3', 'GND', 'EN_BUS']):
        d.add('TP%d' % (i + 1), 'Connector:TestPoint', n, {1: n}, TP)
    for i in range(4):
        d.add('H%d' % (i + 1), 'Mechanical:MountingHole', 'M2', {}, 'MountingHole:MountingHole_2.2mm_M2')

    d.flags(['GND', 'VBAT_IN', 'VBAT', 'VIN_PWR', 'V5', 'VS_L', 'VS_R', 'VS_H'])
    d.check()
    return d


if __name__ == '__main__':
    import os
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'body')
    os.makedirs(out, exist_ok=True)
    d = build()
    d.write_sch(os.path.join(out, 'microduck_body.kicad_sch'), paper='A1', width=780)
    d.write_netjson(os.path.join(out, 'microduck_body.net.json'))
    print(len(d.parts), 'parts,', len(d.nets()), 'nets')
