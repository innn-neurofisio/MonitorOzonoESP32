# bench_test.py - Ozone controller bench test (ESP32 + MicroPython)
# Run from the Mac:  mpremote rtc --set   then   mpremote run bench_test.py
#
# Tests, in order: I2C scan -> ADS1115 (A0..A3, NTC on A2) -> DS3231 clock
# -> microSD write/read -> red/green LEDs -> buzzer -> PWM on D27.

from machine import Pin, I2C, SDCard, PWM, RTC
import time
import os
import math

# ---- Settings ---------------------------------------------------------------
BUZZER_OK = False    # Set True ONLY when the buzzer is driven through the NPN transistor
SET_CLOCK = True    # Copy the ESP32 time (set by `mpremote rtc --set`) into the DS3231

PIN_SDA, PIN_SCL = 21, 22
PIN_SD_SCK, PIN_SD_MISO, PIN_SD_MOSI, PIN_SD_CS = 18, 19, 23, 5
PIN_RED, PIN_GREEN, PIN_BUZZER, PIN_PWM = 25, 26, 33, 27
ADS_ADDR, DS_ADDR = 0x48, 0x68
NTC_CHANNEL = 2     # KY-013 S -> ADS1115 A2

i2c = I2C(0, sda=Pin(PIN_SDA), scl=Pin(PIN_SCL), freq=100000)
results = {}


def header(title):
    print("\n=== " + title + " ===")


# ---- 1. I2C scan ------------------------------------------------------------
def test_i2c():
    header("1. I2C scan")
    found = i2c.scan()
    print("  Found:", [hex(a) for a in found])
    for addr, name in ((ADS_ADDR, "ADS1115"), (DS_ADDR, "DS3231")):
        ok = addr in found
        results[name + " on bus"] = ok
        print("  {:8s} {}".format(name, "OK" if ok else "MISSING"))
    if 0x57 in found:
        print("  0x57 = EEPROM on the RTC board (normal)")
    return found


# ---- 2. ADS1115 -------------------------------------------------------------
def ads_read(channel):
    """Single-ended read of A0..A3, +/-4.096 V range, returns volts."""
    cfg = (0x8000                       # start a single conversion
           | ((4 + channel) << 12)      # MUX: AINx vs GND
           | (1 << 9)                   # PGA +/-4.096 V (125 uV/bit)
           | (1 << 8)                   # single-shot mode
           | (4 << 5)                   # 128 samples/s
           | 0x0003)                    # comparator off
    i2c.writeto_mem(ADS_ADDR, 0x01, bytes([cfg >> 8, cfg & 0xFF]))
    time.sleep_ms(10)
    b = i2c.readfrom_mem(ADS_ADDR, 0x00, 2)
    raw = (b[0] << 8) | b[1]
    if raw > 32767:
        raw -= 65536
    return raw * 4.096 / 32768


def ntc_celsius(v, vcc=3.3, r_fixed=10000, r0=10000, beta=3950):
    """KY-013 estimate, assuming the NTC sits on the GND side of the divider."""
    if v <= 0.01 or v >= vcc - 0.01:
        return None
    r_ntc = r_fixed * v / (vcc - v)
    return 1 / (1 / 298.15 + math.log(r_ntc / r0) / beta) - 273.15


def test_ads():
    header("2. ADS1115")
    for ch in range(4):
        print("  A{}: {:.4f} V".format(ch, ads_read(ch)))
    print("  A0/A1/A3 may float (random values) until something is connected.")
    print("  NTC on A2 for 15 s - pinch the KY-013 sensor with your fingers:")
    first, vmin, vmax = None, 9.0, -9.0
    for _ in range(15):
        v = ads_read(NTC_CHANNEL)
        t = ntc_celsius(v)
        first = v if first is None else first
        vmin, vmax = min(vmin, v), max(vmax, v)
        print("    A2 = {:.4f} V   ~{} C".format(v, "--" if t is None else "{:.1f}".format(t)))
        time.sleep(1)
    span = vmax - vmin
    print("  Largest swing while warming: {:.4f} V (about 0.036 V per degree C)".format(span))
    if span < 0.02:
        print("  Almost no change: warm the black bead itself (pinch it or breathe on it).")
    elif abs(vmax - first) > abs(first - vmin):
        print("  Voltage ROSE with heat: sensor orientation is reversed (fixed in firmware).")
    else:
        print("  Voltage FELL with heat: expected orientation.")
    results["ADS1115 / NTC"] = span >= 0.02


# ---- 3. DS3231 --------------------------------------------------------------
def bcd2dec(b):
    return (b >> 4) * 10 + (b & 0x0F)


def dec2bcd(d):
    return ((d // 10) << 4) | (d % 10)


def ds_read():
    b = i2c.readfrom_mem(DS_ADDR, 0x00, 7)
    return (2000 + bcd2dec(b[6]), bcd2dec(b[5] & 0x1F), bcd2dec(b[4]),
            bcd2dec(b[2] & 0x3F), bcd2dec(b[1]), bcd2dec(b[0] & 0x7F))


def test_ds3231():
    header("3. DS3231 clock")
    y, mo, d, wd, h, mi, s, _ = RTC().datetime()
    if SET_CLOCK and y >= 2025:
        i2c.writeto_mem(DS_ADDR, 0x00, bytes([
            dec2bcd(s), dec2bcd(mi), dec2bcd(h), dec2bcd(wd + 1),
            dec2bcd(d), dec2bcd(mo), dec2bcd(y - 2000)]))
        print("  Clock set from the Mac time.")
    elif SET_CLOCK:
        print("  ESP32 clock not set - run `mpremote rtc --set` first.")
    t1 = ds_read()
    time.sleep(3)
    t2 = ds_read()
    fmt = "{:04d}-{:02d}-{:02d} {:02d}:{:02d}:{:02d}"
    print("  Read 1:", fmt.format(*t1))
    print("  Read 2:", fmt.format(*t2), "(should be ~3 s later)")
    ticking = t1 != t2
    print("  Clock is ticking" if ticking else "  Clock NOT ticking: check battery / wiring")
    results["DS3231"] = ticking


# ---- 4. microSD -------------------------------------------------------------
def test_sd():
    header("4. microSD")
    try:
        # 1 MHz instead of the 20 MHz default: breadboard jumpers are too long for full speed
        sd = SDCard(slot=2, sck=Pin(PIN_SD_SCK), miso=Pin(PIN_SD_MISO),
                    mosi=Pin(PIN_SD_MOSI), cs=Pin(PIN_SD_CS), freq=1000000)
        os.mount(sd, "/sd")
        with open("/sd/bench_test.csv", "a") as f:
            f.write("{},bench_ok\n".format(time.time()))
        with open("/sd/bench_test.csv") as f:
            last = f.read().splitlines()[-1]
        print("  Files on card:", os.listdir("/sd"))
        print("  Last line written:", last)
        os.umount("/sd")
        results["microSD"] = True
        print("  microSD OK")
    except Exception as e:
        results["microSD"] = False
        print("  microSD FAILED:", e)
        print("  Check: FAT32 card inserted, VCC on 5V, CS/SCK/MISO/MOSI rows.")


# ---- 5. LEDs and 6. buzzer --------------------------------------------------
def test_outputs():
    header("5. LEDs")
    red, green = Pin(PIN_RED, Pin.OUT), Pin(PIN_GREEN, Pin.OUT)
    for _ in range(3):
        red.on(); time.sleep_ms(400); red.off()
        green.on(); time.sleep_ms(400); green.off()
    print("  Red and green should have blinked 3 times each, alternating.")

    header("6. Buzzer")
    if not BUZZER_OK:
        print("  Skipped (BUZZER_OK = False).")
        return
    bz = Pin(PIN_BUZZER, Pin.OUT)
    bz.on(); time.sleep_ms(300); bz.off()
    print("  Steady signal sent (an active buzzer beeps).")
    time.sleep_ms(300)
    p = PWM(Pin(PIN_BUZZER), freq=2000, duty_u16=32768)
    time.sleep_ms(300)
    p.deinit(); Pin(PIN_BUZZER, Pin.OUT).off()
    print("  2 kHz tone sent (a passive buzzer only sounds here).")


# ---- 7. PWM on D27 ----------------------------------------------------------
def test_pwm():
    header("7. PWM on D27 (no load expected)")
    p = PWM(Pin(PIN_PWM), freq=1000, duty_u16=0)
    for pct in range(0, 101, 20):
        p.duty_u16(int(pct * 65535 / 100))
        print("  duty {:3d}%".format(pct))
        time.sleep_ms(500)
    p.deinit()
    Pin(PIN_PWM, Pin.OUT).off()
    print("  With a multimeter on D27 (DC volts) you would see ~0 -> 3.3 V.")


# ---- Run --------------------------------------------------------------------
found = test_i2c()
if ADS_ADDR in found:
    test_ads()
if DS_ADDR in found:
    test_ds3231()
test_sd()
test_outputs()
test_pwm()

header("Summary")
for name, ok in results.items():
    print("  {:16s} {}".format(name, "PASS" if ok else "FAIL"))
print("  LEDs / buzzer / PWM: check by eye and ear.")