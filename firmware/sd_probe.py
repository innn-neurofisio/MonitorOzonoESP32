# sd_probe.py - Checks whether the microSD card answers on its wires.
# Run from the Mac:  mpremote run sd_probe.py
#
# Sends the SD "reset" command (CMD0) slowly and prints the reply.
# Tries the planned wiring first, then the same wiring with MISO and MOSI swapped
# (the most common breadboard mistake).

from machine import Pin, SoftSPI
import time

D_SCK, D_MISO, D_MOSI, D_CS = 18, 19, 23, 5


def release(*pins):
    for p in pins:
        Pin(p, Pin.IN)


def probe(sck, mosi, miso, cs):
    cs_pin = Pin(cs, Pin.OUT, value=1)
    miso_idle = Pin(miso, Pin.IN, Pin.PULL_UP).value()
    spi = SoftSPI(baudrate=100000, polarity=0, phase=0,
                  sck=Pin(sck), mosi=Pin(mosi), miso=Pin(miso))
    spi.write(b"\xff" * 10)                         # 80 wake-up clocks, card deselected
    cs_pin.value(0)
    spi.write(bytes([0x40, 0, 0, 0, 0, 0x95]))      # CMD0: go to idle state
    reply = []
    for _ in range(10):
        b = spi.read(1, 0xFF)[0]
        reply.append(b)
        if b != 0xFF:
            break
    cs_pin.value(1)
    spi.write(b"\xff")
    release(sck, mosi, miso, cs)
    return miso_idle, reply


def explain(reply):
    last = reply[-1]
    if last == 0x01:
        return "CARD ANSWERED (0x01): wiring is correct for this order."
    if all(b == 0xFF for b in reply):
        return "No answer (all 0xFF): card silent - check CS row, card seated, module power."
    if all(b == 0x00 for b in reply):
        return "Stuck at 0x00: MISO held low - module unpowered or MISO/MOSI swapped."
    return "Odd reply {}: partial contact - reseat the jumpers.".format([hex(b) for b in reply])


print("\n=== microSD wiring probe ===")
tests = (
    ("Planned wiring (MISO=D19, MOSI=D23)", D_SCK, D_MOSI, D_MISO, D_CS),
    ("MISO/MOSI swapped (MISO=D23, MOSI=D19)", D_SCK, D_MISO, D_MOSI, D_CS),
)
answered = None
for name, sck, mosi, miso, cs in tests:
    idle, reply = probe(sck, mosi, miso, cs)
    print("\n" + name)
    print("  MISO idle level:", idle, "(1 is normal)")
    print("  Reply:", [hex(b) for b in reply])
    print("  ->", explain(reply))
    if reply[-1] == 0x01 and answered is None:
        answered = name
    time.sleep_ms(200)

print("\n=== Verdict ===")
if answered is None:
    print("  The card did not answer in either order.")
    print("  Next: tell me the pin labels printed on the module and which jumper goes to each.")
elif answered.startswith("Planned"):
    print("  Wiring is right. The fault is the card or its format: try another card.")
else:
    print("  MISO and MOSI are swapped on the breadboard: exchange those two jumpers.")
