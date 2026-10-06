from machine import I2C, Pin
import struct, time

ADDR = 0x77
i2c = I2C(0, scl=Pin(22), sda=Pin(21), freq=100000)

# Calibration coefficients (0xAA–0xBF)
cal = struct.unpack('>hhhHHHhhhhh', i2c.readfrom_mem(ADDR, 0xAA, 22))
AC1, AC2, AC3, AC4, AC5, AC6, B1, B2, MB, MC, MD = cal

def read_raw_temp():
    i2c.writeto_mem(ADDR, 0xF4, b'\x2E')
    time.sleep_ms(5)
    msb, lsb = i2c.readfrom_mem(ADDR, 0xF6, 2)
    return (msb << 8) + lsb

def read_raw_pressure(oss=0):
    i2c.writeto_mem(ADDR, 0xF4, bytes([0x34 + (oss << 6)]))
    time.sleep_ms(26)  # covers the longest oversampling mode too
    msb, lsb, xlsb = i2c.readfrom_mem(ADDR, 0xF6, 3)
    return ((msb << 16) + (lsb << 8) + xlsb) >> (8 - oss)

def measure(oss=0):
    UT = read_raw_temp()
    X1 = ((UT - AC6) * AC5) >> 15
    X2 = int((MC << 11) / (X1 + MD))
    B5 = X1 + X2
    temp_c = ((B5 + 8) >> 4) / 10

    UP = read_raw_pressure(oss)
    B6 = B5 - 4000
    X1 = (B2 * ((B6 * B6) >> 12)) >> 11
    X2 = (AC2 * B6) >> 11
    B3 = (((AC1 * 4 + X1 + X2) << oss) + 2) // 4
    X1 = (AC3 * B6) >> 13
    X2 = (B1 * ((B6 * B6) >> 12)) >> 16
    X3 = (X1 + X2 + 2) >> 2
    B4 = (AC4 * (X3 + 32768)) >> 15
    B7 = (UP - B3) * (50000 >> oss)
    p = (B7 * 2) // B4 if B7 < 0x80000000 else (B7 // B4) * 2
    X1 = ((p >> 8) * (p >> 8) * 3038) >> 16
    X2 = (-7357 * p) >> 16
    p = p + ((X1 + X2 + 3791) >> 4)
    return temp_c, p / 100  # °C, hPa

while True:
    t, p = measure()
    print("Temp: {:.1f} °C   Pressure: {:.2f} hPa".format(t, p))
    time.sleep(1)