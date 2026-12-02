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
    # module pins 4-14 (one long edge)
    4: 'L_TX', 5: 'L_RX', 6: 'L_DIR',
    7: 'R_TX', 15: 'R_RX', 16: 'R_DIR',
    17: 'H_TX', 18: 'H_RX', 8: 'H_DIR',
    # module pins 15-26 (short edge opposite the antenna)
    9: 'B_SDA', 10: 'B_SCL', 11: 'B_IMU_INT', 12: 'SERVO_EN_M', 13: 'FAULT_N', 14: 'TOF_INT',
    21: 'LED_DIN_M', 47: 'I2S_DOUT', 48: 'I2S_DIN_M',
    # module pins 27-40 (other long edge)
    38: 'H_SDA', 39: 'H_SCL', 40: 'HIMU_INT', 41: 'I2S_BCLK', 42: 'I2S_WS',
    1: 'IO1_TP', 2: 'IO2_TP',
    0: 'BOOT', 46: 'STAT_LED', 3: None, 45: None, 35: None, 36: None, 37: None,
}

# 12-pin JST GH link to the body board (1:1 cable). Same table in body.py.
LINK = {1: 'V5', 2: 'V5', 3: 'GND', 4: 'GND', 5: 'B_SDA', 6: 'B_SCL', 7: 'B_IMU_INT',
        8: 'DATA_L', 9: 'DATA_R', 10: 'DATA_H', 11: 'SERVO_EN', 12: 'FAULT_N'}


def build():
    d = Design('microduck_head', 'MicroDuck head PCB (master) - ESP32-S3, servo-bus transceivers, head sensors', rev='B')

    d.block('link', '1. Body link (JST GH 12-pin, locking) and supply: 5 V from the body or USB, local 3.3 V')
    pins = dict(LINK)
    pins['MP'] = 'GND'
    d.add('J1', 'Connector_Generic_MountingPin:Conn_01x12_MountingPin', 'BODY GH-12', pins,
          'Connector_JST:JST_GH_SM12B-GHS-TB_1x12-1MP_P1.25mm_Horizontal')
    d.add('D1', 'Device:D_Schottky', 'B5819W', {'A': 'V5', 'K': 'V5_SYS'}, SOD123)
    d.add('D2', 'Device:D_Schottky', 'B5819W', {'A': 'VBUS', 'K': 'V5_SYS'}, SOD123)
    d.add('U2', 'Regulator_Linear:AP2112K-3.3', 'AP2112K-3.3TRG1', {'VIN': 'V5_SYS', 'EN': 'V5_SYS', 'GND': 'GND', 'VOUT': '+3V3'},
          lcsc='C51118')
    d.C('C1', '10u 25V', 'V5_SYS', fp=C0805)
    d.add('C2', 'Device:C_Polarized', '100u 10V polymer, max 3.1 mm high', {1: 'V5_SYS', 2: 'GND'},
          'Capacitor_Tantalum_SMD:CP_EIA-7343-31_Kemet-D')
    d.C('C3', '22u', '+3V3', fp=C0805)
    d.add('D3', 'Diode:ESD5Zxx', 'ESD5Z5.0T1G', {'K': 'V5', 'A': 'GND'})
    d.R('R1', '2.2k', 'B_SDA', '+3V3')
    d.R('R2', '2.2k', 'B_SCL', '+3V3')
    d.R('R3', '100k', 'B_IMU_INT', 'GND')
    d.R('R4', '1k', 'SERVO_EN_M', 'SERVO_EN', note='series protection; the pull-down that keeps servo power off is on the body board')
    d.R('R5', '10k', 'FAULT_N', '+3V3')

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
    d.add('TP3', 'Connector:TestPoint', 'IO1', {1: 'IO1_TP'}, TP)
    d.add('TP4', 'Connector:TestPoint', 'IO2', {1: 'IO2_TP'}, TP)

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

    d.block('imu', '4. Head IMU LSM6DSV16X (I2C 0x6A on the head bus), optional ToF VL53L1X (0x29), Qwiic')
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
    d.add('TP5', 'Connector:TestPoint', 'XSHUT', {1: 'TOF_XSHUT'}, TP)
    d.add('J3', 'Connector_Generic_MountingPin:Conn_01x04_MountingPin', 'QWIIC',
          {1: 'GND', 2: '+3V3', 3: 'H_SDA', 4: 'H_SCL', 'MP': 'GND'},
          'Connector_JST:JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal')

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
    d.flags(['GND', 'V5', 'VBUS', 'V5_SYS'])
    d.check()
    return d


if __name__ == '__main__':
    import os
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'head')
    os.makedirs(out, exist_ok=True)
    d = build()
    d.write_sch(os.path.join(out, 'microduck_head.kicad_sch'), paper='A1', width=780)
    d.write_netjson(os.path.join(out, 'microduck_head.net.json'))
    print(len(d.parts), 'parts,', len(d.nets()), 'nets')
