# Ozone Exposure Controller

ESP32-based monitoring and control system for controlled ozone (O₃) exposure of laboratory rats
(target: 1 ppm for 4 h, three chambers), built at the Neurophysiology Laboratory,
Instituto Nacional de Neurología y Neurocirugía (INNN), Mexico City.

> **Status: work in progress.** The build was restarted in December 2026. The bench-test
> scripts and the Serinus analog-input calibration are done; the closed-loop control firmware
> and the mains relay box are not in this repository yet.

## System overview

| Part | Role |
| --- | --- |
| Ecotech Serinus 10 | Reference O₃ analyzer; analog output (0–5 V = 0–2 ppm) read by the ESP32 |
| Triozon 1990 | Corona-discharge ozone generator, powered through a fixed-setting Variac |
| ESP32 (MicroPython) | Reads the analyzer, logs data, switches the Triozon on/off through a relay |
| ADS1115 (16-bit ADC) | Differential read of the Serinus signal after a 2:1 divider |
| DS3231 RTC, microSD | Timestamps and local logging |

Control strategy (current plan): the Variac stays at a fixed setting and the ESP32 switches the
Triozon on/off with a relay. The full design (mass balance, chambers, safety, validation
protocol) is in [`docs/proposal`](docs/proposal) (Spanish).

## Signal path (Serinus → ESP32)

```
Serinus DB25 pin 10 ── 10 kΩ ──┬── 10 kΩ ── DB25 pin 24 (GND)
                               │                  │
                          ADS1115 A0         ADS1115 A1 + ESP32 GND
```

Serinus settings: output type Voltage, range 2.00 ppm (5.00 V = 2.00 ppm), over-ranging
disabled, offset 0 V. The ADS1115 runs differential (A0–A1) at ±4.096 V.

Calibrated conversion from the board voltage (see [`docs/calibration`](docs/calibration)):

```
ppm = 0.8147 × V_board − 0.0021
```

`firmware/serinus_analog_test.py` uses the *nominal* divider ratio, not this calibrated
conversion, so its ppm column reads about 1.7 % low.

## ESP32 pin map (bench-test wiring)

| Function | GPIO |
| --- | --- |
| I²C SDA / SCL (ADS1115 at 0x48, DS3231 at 0x68) | 21 / 22 |
| microSD SCK / MISO / MOSI / CS | 18 / 19 / 23 / 5 |
| Red LED / green LED | 25 / 26 |
| Buzzer | 33 |
| Control output (PWM in the bench test) | 27 |

Breadboard layout: [`docs/hardware/ozone_controller_breadboard_layout.png`](docs/hardware/ozone_controller_breadboard_layout.png)

## Firmware (`firmware/`)

All scripts are MicroPython and run from a computer with [`mpremote`](https://docs.micropython.org/en/latest/reference/mpremote.html):

| Script | What it does |
| --- | --- |
| `bench_test.py` | Full bench test: I²C scan, ADS1115 (NTC on A2), DS3231, microSD, LEDs, buzzer, PWM |
| `sd_probe.py` | Sends the SD reset command and reports whether the card answers; also tries MISO/MOSI swapped |
| `serinus_analog_test.py` | Reads the Serinus analog output through the ADS1115 and prints ppm for 60 s |

```bash
mpremote rtc --set                       # sync the ESP32 clock first (used by bench_test.py)
mpremote run firmware/bench_test.py
mpremote run firmware/sd_probe.py
mpremote run firmware/serinus_analog_test.py
```

## Safety

This system switches mains voltage and controls an oxidant gas. Mains wiring must be done and
checked by trained people, and ozone effluent must be vented outside the laboratory
(see section 8 of the proposal).

## Repository layout

```
firmware/        MicroPython test scripts
docs/
  hardware/      breadboard layout
  calibration/   Serinus → ADS1115 calibration record
  proposal/      technical project proposal (Spanish)
```

## Not included

The Ecotech Serinus 10 user manual (M010026) is copyrighted and is not distributed here;
get it from Ecotech.
