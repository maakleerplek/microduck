"""MicroDuck head PCB (master): ESP32-S3, three servo-bus transceivers, head IMU, optional sensors.

Sits in the head where the original robot has its Pi Zero-size computer (65 x 30 mm, 58 x 23 mm holes).
"""
from kgen import Design

C0805 = 'Capacitor_SMD:C_0805_2012Metric'
PH2 = 'Connector_JST:JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal'
TP = 'TestPoint:TestPoint_Pad_D1.5mm'
SOD123 = 'Diode_SMD:D_SOD-123'

# ESP32-S3 GPIO map (single source of truth). Grouped by the module edge each group leaves from.
GPIO = {
    # module pins 4-14 (one long edge). Per bus DIR, RX, TX in module pin order: that is the pad order of the upright
    # 74LVC2G241 below each group, so the lines drop straight down without crossing.
    4: 'L_DIR', 5: 'L_RX', 6: 'L_TX',
    7: 'R_DIR', 15: 'R_RX', 16: 'R_TX',
    17: 'H_DIR', 18: 'H_RX', 8: 'H_TX',
    # module pins 15-26 (short edge opposite the antenna)
    9: 'B_SDA', 10: 'B_SCL', 11: 'B_IMU_INT', 12: None, 13: None, 14: 'TOF_INT',
    21: 'LED_DIN_M', 47: 'I2S_DOUT', 48: 'I2S_DIN_M',
    # module pins 27-40 (other long edge)
    38: 'H_SDA', 39: 'H_SCL', 40: 'HIMU_INT', 41: 'I2S_BCLK', 42: 'I2S_WS',
    1: None, 2: None,
    0: 'BOOT', 46: 'STAT_LED', 3: None, 45: None, 35: None, 36: None, 37: None,
}

# 10-pin JST GH link to the body board (1:1 cable). Same table in body.py.
LINK = {1: 'V5', 2: 'V5', 3: 'GND', 4: 'GND', 5: 'B_SDA', 6: 'B_SCL', 7: 'B_IMU_INT',
        8: 'DATA_L', 9: 'DATA_R', 10: 'DATA_H'}


def build():
    d = Design('microduck_head', 'MicroDuck head PCB (master) - ESP32-S3, servo-bus transceivers, head sensors', rev='C')

    d.block('link', '1. Body link (JST GH 10-pin, locking) and supply: 5 V from the body or USB, local 3.3 V')
    pins = dict(LINK)
    pins['MP'] = 'GND'
    d.add('J1', 'Connector_Generic_MountingPin:Conn_01x10_MountingPin', 'BODY GH-10', pins,
          'Connector_JST:JST_GH_BM10B-GHS-TBT_1x10-1MP_P1.25mm_Vertical')
    d.add('D1', 'Device:D_Schottky', 'B5819W', {'A': 'V5', 'K': 'V5_SYS'}, SOD123)
    d.add('D2', 'Device:D_Schottky', 'B5819W', {'A': 'VBUS', 'K': 'V5_SYS'}, SOD123)
    # 3.3 V: synchronous buck instead of the former AP2112K LDO, which could not shed up to 0.8 W with the radio
    # transmitting continuously (docs/head-power.md). It sits on the back, behind the module.
    d.add('U2', 'Regulator_Switching:TLV62569DBV', 'TLV62569DBVR', {'VIN': 'V5_SYS', 'EN': 'V5_SYS', 'GND': 'GND', 'SW': 'SW3V3',
          'FB': 'FB3V3'}, note='2 A buck, 1.5 MHz; VIN abs. max 6 V')
    d.add('L1', 'Device:L', '2.2u', {1: 'SW3V3', 2: '+3V3'}, 'Inductor_SMD:L_Wuerth_MAPI-2512',
          note='Isat(10%) >= 1.5 A, DCR <= 150 mR, max 1.2 mm high')
    d.C('C4', '10u 25V', 'V5_SYS', fp=C0805, note='buck input, next to U2')
    d.R('R4', '226k 1%', '+3V3', 'FB3V3', note='VOUT = 0.6 V x (1 + R4/R5) = 3.32 V')
    d.R('R5', '49.9k 1%', 'FB3V3', 'GND')
    d.C('C1', '10u 25V', 'V5_SYS', fp=C0805)
    d.add('C2', 'Device:C_Polarized', '100u 10V polymer, max 3.1 mm high', {1: 'V5_SYS', 2: 'GND'},
          'Capacitor_Tantalum_SMD:CP_EIA-7343-31_Kemet-D')
    d.C('C3', '22u', '+3V3', fp=C0805, note='buck output')
    d.add('D3', 'Diode:ESD5Zxx', 'ESD5Z5.0T1G', {'K': 'V5', 'A': 'GND'})
    # Body I2C: head-side pull-ups only. The body board isolates its IMU behind a TCA4307 that is high-impedance while
    # the body is unpowered, so these never feed an unpowered chip (docs/link.md).
    d.R('R1', '2.2k', 'B_SDA', '+3V3')
    d.R('R2', '2.2k', 'B_SCL', '+3V3')
    d.R('R3', '10k', 'B_IMU_INT', '+3V3', note='torso IMU interrupt is active LOW on the cable (open-drain 74LVC1G06 on the body)')

    d.block('mcu', '2. ESP32-S3-WROOM-1-N16R8, native USB-C, boot/reset')
    pins = {'EN': 'CHIP_EN', '3V3': '+3V3', 'GND': 'GND', 'TXD0': 'DBG_TX', 'RXD0': 'DBG_RX',
            'USB_D-': 'USB_DM', 'USB_D+': 'USB_DP'}
    for g, net in GPIO.items():
        pins['IO%d' % g] = net
    d.add('U1', 'RF_Module:ESP32-S3-WROOM-1', 'ESP32-S3-WROOM-1-N16R8', pins, lcsc='C2913202')
    d.C('C10', '22u', '+3V3', fp=C0805)
    d.C('C11', '100n', '+3V3')
    d.R('R10', '10k', 'CHIP_EN', '+3V3')
    d.C('C12', '1u', 'CHIP_EN')
    d.add('SW1', 'Switch:SW_Push', 'RESET', {1: 'CHIP_EN', 2: 'GND'}, 'Button_Switch_SMD:SW_SPST_B3U-1000P')
    d.add('SW2', 'Switch:SW_Push', 'BOOT', {1: 'BOOT', 2: 'GND'}, 'Button_Switch_SMD:SW_SPST_B3U-1000P')
    d.R('R11', '1k', 'STAT_LED', 'LED_STAT')
    d.add('D10', 'Device:LED', 'BLUE', {'A': 'LED_STAT', 'K': 'GND'}, 'LED_SMD:LED_0603_1608Metric')
    d.add('J2', 'Connector:USB_C_Receptacle_USB2.0_16P', 'USB-C',
          {'SHIELD': 'GND', 'GND': 'GND', 'VBUS': 'VBUS', 'CC1': 'CC1', 'CC2': 'CC2', 'D-': 'USB_CDM', 'D+': 'USB_CDP',
           'SBU1': None, 'SBU2': None}, 'Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12')
    d.R('R12', '5.1k', 'CC1', 'GND')
    d.R('R13', '5.1k', 'CC2', 'GND')
    d.add('U3', 'Power_Protection:USBLC6-2SC6', 'USBLC6-2SC6',
          {1: 'USB_CDM', 6: 'USB_DM', 3: 'USB_CDP', 4: 'USB_DP', 5: 'VBUS', 2: 'GND'}, lcsc='C7519')
    d.C('C13', '10u 25V', 'VBUS', fp=C0805)
    d.add('TP1', 'Connector:TestPoint', 'TX0', {1: 'DBG_TX'}, TP)
    d.add('TP2', 'Connector:TestPoint', 'RX0', {1: 'DBG_RX'}, TP)

    d.block('bus', '3. Servo buses L / R / HEAD: 74LVC2G241 half-duplex (DIR high = transmit); data lines go to the body over J1 (ESD diodes are on the body board; enable the internal pull-up on each RX pin)')
    for i, b in enumerate('LRH'):
        n = 40 + i
        d.add('U%d' % n, '74xGxx:74LVC2G241', 'SN74LVC2G241DCUR',
              {1: b + '_DIR', 7: b + '_DIR', 2: 'DATA_%s_B' % b, 6: b + '_RX', 5: b + '_TX', 3: 'DATA_%s_B' % b,
               8: '+3V3', 4: 'GND'}, 'Package_SO:VSSOP-8_2.3x2mm_P0.5mm', lcsc='C10430')
        d.C('C%d' % n, '100n', '+3V3')
        d.R('R%d' % n, '33', 'DATA_%s_B' % b, 'DATA_' + b)
        d.R('R%d' % (n + 10), '10k', 'DATA_' + b, '+3V3')
        d.R('R%d' % (n + 30), '10k', b + '_DIR', 'GND')

    d.block('imu', '4. Head IMU LSM6DSV16X (I2C 0x6A on the head bus), optional ToF VL53L1X (0x29)')
    d.add('U5', 'Sensor_Motion:LSM6DSL', 'LSM6DSV16XTR',
          {'SDO/SA0': 'GND', 'SDX': 'GND', 'SCX': 'GND', 'SDA': 'H_SDA', 'SCL': 'H_SCL', 'CS': '+3V3',
           'VDDIO': '+3V3', 'VDD': '+3V3', 'GND': 'GND', 'INT1': 'HIMU_INT', 'INT2': None}, lcsc='C5267406')
    d.C('C20', '100n', '+3V3')
    d.C('C21', '100n', '+3V3')
    d.R('R20', '2.2k', 'H_SDA', '+3V3')
    d.R('R21', '2.2k', 'H_SCL', '+3V3')
    d.add('U6', 'Sensor_Distance:VL53L1CXV0FY1', 'VL53L1CXV0FY/1',
          {'AVDD': '+3V3', 'AVDDVCSEL': '+3V3', 'GND': 'GND', 'AVSSVCSEL': 'GND', 'SDA': 'H_SDA', 'SCL': 'H_SCL',
           'XSHUT': 'TOF_XSHUT', 'GPIO1': 'TOF_INT'}, lcsc='C190004')
    d.C('C22', '100n', '+3V3')
    d.C('C23', '4.7u', '+3V3')
    d.R('R22', '10k', 'TOF_XSHUT', '+3V3')
    d.R('R23', '10k', 'TOF_INT', '+3V3')

    d.block('audio', '5. Optional audio and eye LEDs: I2S mic ICS-43434, I2S amp MAX98357A, 2 x SK6812MINI')
    d.add('U7', 'Sensor_Audio:ICS-43434', 'ICS-43434',
          {'LR': 'GND', 'VDD': '+3V3', 'GND': 'GND', 'WS': 'I2S_WS', 'SCK': 'I2S_BCLK', 'SD': 'MIC_SD'}, lcsc='C5656610')
    d.C('C30', '100n', '+3V3')
    d.R('R30', '33', 'MIC_SD', 'I2S_DIN_M')
    d.add('U8', 'Audio:MAX98357A', 'MAX98357AETE+T',
          {'DIN': 'I2S_DOUT', 'BCLK': 'I2S_BCLK', 'LRCLK': 'I2S_WS', '~{SD_MODE}': 'AMP_SD', 'GAIN_SLOT': None,
           'GND': 'GND', 'VDD': 'V5_SYS', 'PAD': 'GND', 'OUTP': 'SPK_P', 'OUTN': 'SPK_N'}, lcsc='C910544')
    d.R('R31', '100k', 'AMP_SD', 'V5_SYS')
    d.C('C31', '10u 25V', 'V5_SYS', fp=C0805)
    d.C('C32', '100n', 'V5_SYS')
    d.add('J4', 'Connector_Generic:Conn_01x02', 'SPEAKER 4-8R', {1: 'SPK_P', 2: 'SPK_N'}, PH2)
    d.R('R32', '33', 'LED_DIN_M', 'LED_DIN')
    d.add('D20', 'LED:SK6812MINI', 'SK6812MINI', {'DIN': 'LED_DIN', 'VDD': 'V5_SYS', 'VSS': 'GND', 'DOUT': 'LED_D1'},
          note='supplied after the OR diodes (about 4.6 V), so 3.3 V data meets the input threshold')
    d.add('D21', 'LED:SK6812MINI', 'SK6812MINI', {'DIN': 'LED_D1', 'VDD': 'V5_SYS', 'VSS': 'GND', 'DOUT': None})
    d.C('C33', '100n', 'V5_SYS')
    d.C('C34', '100n', 'V5_SYS')

    d.block('tp', '6. Mounting (Pi Zero pattern 58 x 23 mm, M2.5)')
    for i in range(4):
        d.add('H%d' % (i + 1), 'Mechanical:MountingHole', 'M2.5', {}, 'MountingHole:MountingHole_2.7mm_M2.5')
    d.flags(['GND', 'V5', 'VBUS', 'V5_SYS', '+3V3'])   # +3V3 comes from an inductor (passive pin) now
    d.check()
    procure(d)
    return d


# ---- procurement and assembly variants (issue #8) ----------------------------------------------------------------
# Orderable parts. Checked against manufacturer or distributor pages on 3 Dec 2026 unless the entry says
# "unverified"; check stock and lifecycle again at order time. Heights are maximum seated heights.
# Ceramic capacitance after DC bias is Murata's typical curve (SimSurfing, 25 degC), not a guaranteed value.
PART = {
    'U1': ('Espressif', 'ESP32-S3-WROOM-1-N16R8', 'C2913202', '3.25 mm; R8 version rated -40..65 degC ambient'),
    'U2': ('Texas Instruments', 'TLV62569DBVR', 'C141836', ''),
    'L1': ('Wurth Elektronik', '74438324022', '', 'WE-MAPI 2512: Isat(10%) 1.85 A, RDC 141 mR max'),
    'U3': ('STMicroelectronics', 'USBLC6-2SC6', 'C7519', ''),
    'U5': ('STMicroelectronics', 'LSM6DSV16XTR', 'C5267406', 'pinout = LSM6DSL symbol; pins 10/11 open as allowed'),
    'U6': ('STMicroelectronics', 'VL53L1CXV0FY/1', 'C190004', '1.56 mm'),
    'U7': ('TDK InvenSense', 'ICS-43434', 'C5656610', 'bottom port: keep the board hole clear'),
    'U8': ('Analog Devices', 'MAX98357AETE+T', 'C910544', ''),
    'U40': ('Texas Instruments', 'SN74LVC2G241DCUR', 'C10430', ''),
    'U41': ('Texas Instruments', 'SN74LVC2G241DCUR', 'C10430', ''),
    'U42': ('Texas Instruments', 'SN74LVC2G241DCUR', 'C10430', ''),
    'J1': ('JST', 'BM10B-GHS-TBT(LF)(SN)', 'C495732', '4.05 mm, back side'),
    'J2': ('HRO (Korean Hroparts)', 'TYPE-C-31-M-12', 'C165948', 'about 3.3 mm above the board'),
    'J4': ('JST', 'S2B-PH-K-S(LF)(SN)', 'C173752', 'about 6.0 mm above the board'),
    'SW1': ('Omron', 'B3U-1000P', 'C231329', '1.75 mm'),
    'SW2': ('Omron', 'B3U-1000P', 'C231329', '1.75 mm'),
    'D1': ('Micro Commercial Components', 'B5819W-TP', 'C84354', '40 V 1 A, Vf 0.60 V max at 1 A'),
    'D2': ('Micro Commercial Components', 'B5819W-TP', 'C84354', '40 V 1 A, Vf 0.60 V max at 1 A'),
    'D3': ('onsemi', 'ESD5Z5.0T1G', 'C82044', ''),
    'D10': ('Wurth Elektronik', '150060BS75000', '', 'Vf 3.2 V typ at 20 mA: dim from 3.3 V through 1k'),
    'C2': ('KEMET', 'T520D107M010ATE055', 'C116741', 'polymer, 55 mR, 3.1 mm; 5 V on a 10 V part'),
}
# The SK6812MINI variant is still open: OPSCO's orderable variants (-HS, -012, -E) have different pin orders and
# none has been checked against the KiCad footprint (pad 1 DOUT, 2 GND, 3 DIN, 4 VDD). Optional part.
for _r in ('D20', 'D21'):
    PART[_r] = ('OPSCO Optoelectronics', 'SK6812MINI (variant unverified)', '', 'pick a variant whose pinout matches the footprint')

CAP = {   # value -> (Murata MPN, LCSC, note)
    '100n': ('GCM188R71H104KA57D', 'C85864', '50 V X7R 0603'),
    '1u': ('GCM188R71C105KA64D', 'C161212', '16 V X7R 0603, about 0.88 uF at 3.3 V'),
    '4.7u': ('GRM188R61E475KE11D', 'C90057', '25 V X5R 0603, about 3.3 uF at 3.3 V'),
    '10u 25V': ('GRM21BR61E106KA73L', 'C84416', '25 V X5R 0805, 1.4 mm, about 4.8 uF at 5 V'),
    '22u': ('GRM21BR61A226ME44L', 'C441864', '10 V X5R 0805, 1.45 mm, about 14.6 uF at 3.3 V'),
}
RES_LCSC = {'10K': 'C98220', '226K': 'C165744', '49K9': 'C114624', '2K2': 'C114662', '5K1': 'C105580',
            '33R': 'C108661', '1K': 'C22548', '100K': 'C14675'}

# optional features: these parts are left off (DNP) in the 'base' assembly variant
OPTION = {'tof': ['U6', 'C22', 'C23', 'R22', 'R23'],
          'audio': ['U7', 'C30', 'R30', 'U8', 'R31', 'C31', 'C32', 'J4'],
          'eyes': ['D20', 'D21', 'R32', 'C33', 'C34']}
VARIANTS = {'full': ['tof', 'audio', 'eyes'], 'base': []}


def yageo(value):
    """0603 1 % thick-film resistor, Yageo RC0603FR-07<value>L (10k -> 10K, 2.2k -> 2K2, 49.9k -> 49K9, 33 -> 33R)."""
    v = value.split()[0].upper()
    if v[-1] not in 'KM':
        v += 'R'
    if '.' in v:
        a, b = v[:-1].split('.')
        v = a + v[-1] + b
    return 'RC0603FR-07%sL' % v, RES_LCSC.get(v, '')


def procure(d):
    for p in d.parts:
        if p.ref in PART:
            p.mfr, p.mpn, lcsc, note = PART[p.ref]
        elif p.name == 'R' and p.fp.endswith('R_0603_1608Metric'):
            p.mfr, (p.mpn, lcsc), note = 'Yageo', yageo(p.value), ''
        elif p.name == 'C' and p.value in CAP:
            p.mfr = 'Murata'
            p.mpn, lcsc, note = CAP[p.value]
        else:
            continue
        p.lcsc = p.lcsc or lcsc
        if note:
            p.note = (p.note + '; ' if p.note else '') + note
    for g, refs in OPTION.items():
        for r in refs:
            [p for p in d.parts if p.ref == r][0].opt = g
    d.variants = VARIANTS


if __name__ == '__main__':
    import os
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'head')
    os.makedirs(out, exist_ok=True)
    d = build()
    d.write_sch(os.path.join(out, 'microduck_head.kicad_sch'), paper='A1', width=780)
    d.write_netjson(os.path.join(out, 'microduck_head.net.json'))
    print(len(d.parts), 'parts,', len(d.nets()), 'nets')
