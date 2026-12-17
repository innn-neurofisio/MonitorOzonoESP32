# serinus_analog_test.py - Reads the Serinus 10 analog output through the ADS1115.
# Run from the Mac:  mpremote run serinus_analog_test.py
#
# Wiring: DB25 pin 10 -> 10k -> MID -> 10k -> DB25 pin 24
#         MID -> ADS1115 A0,  pin 24 -> ADS1115 A1 and ESP32 GND
# Serinus analog output: Voltage, range 0-2 ppm, over-ranging off, offset 0 V.

from machine import Pin, I2C
import time

ADS_ADDR = 0x48
DIVIDER = 2.0          # 2 x 10k: board sees half the Serinus voltage
FULL_SCALE_V = 5.0     # Serinus output at the top of the range
RANGE_PPM = 2.0        # Serinus analog range set in its menu

i2c = I2C(0, sda=Pin(21), scl=Pin(22), freq=100000)


def read_a0_minus_a1():
    """Differential A0-A1, +/-4.096 V range, returns volts."""
    cfg = (0x8000            # start a single conversion
           | (0 << 12)       # MUX: AIN0 - AIN1 (differential)
           | (1 << 9)        # PGA +/-4.096 V
           | (1 << 8)        # single-shot
           | (4 << 5)        # 128 samples/s
           | 0x0003)         # comparator off
    i2c.writeto_mem(ADS_ADDR, 0x01, bytes([cfg >> 8, cfg & 0xFF]))
    time.sleep_ms(10)
    b = i2c.readfrom_mem(ADS_ADDR, 0x00, 2)
    raw = (b[0] << 8) | b[1]
    if raw > 32767:
        raw -= 65536
    return raw * 4.096 / 32768


def averaged(n=8):
    return sum(read_a0_minus_a1() for _ in range(n)) / n


print("\nBoard V = at ADS1115 | Serinus V = x2 | ppm = Serinus V x 0.4")
print("Compare the ppm column with the Serinus front panel.\n")
for _ in range(30):
    v_board = averaged()
    v_serinus = v_board * DIVIDER
    ppm = v_serinus * RANGE_PPM / FULL_SCALE_V
    warn = "  <-- above 2.5 V at the board: check the divider!" if v_board > 2.5 else ""
    print("Board {:.4f} V | Serinus {:.3f} V | {:.3f} ppm{}".format(v_board, v_serinus, ppm, warn))
    time.sleep(2)
