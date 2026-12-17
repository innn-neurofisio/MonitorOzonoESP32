# Calibration record — Serinus 10 analog channel → ADS1115

**Date:** 2026-12-03  
**Instrument:** Ecotech Serinus 10 (serial 10-1584)  
**Signal path:** DB25 pin 10 (signal) / pin 24 (ground) → 2:1 divider (2 × 10 kΩ, 5%) → ADS1115 A0–A1 (differential, ±4.096 V) → ESP32

## Serinus analog output settings
- Output Type: Voltage
- Range: 2.00 ppm (5.00 V = 2.00 ppm)
- Over-Ranging: Disabled
- Offset: 0 V
- Output calibration values (verified with Fluke 189): 0.5V Cal = **1656** (0.500 V); 5.0V Cal = **3105** (5.00 V)

## Two-point channel calibration
| Serinus test box | Serinus output | ADS1115 reading (board) | Uncorrected ppm | Reference ppm |
| --- | --- | --- | --- | --- |
| 0.5V Calibration | 0.500 V | 0.2481 V | 0.198 | 0.200 |
| 5.0V Calibration | 5.00 V | 2.4576 V | 1.966 | 2.000 |

Effective divider ratio: 0.4915 (nominal 0.500) → uncorrected reading 1.7% low.

**Firmware conversion:** `ppm = 0.8147 × V_board − 0.0021`

## Notes
- Repeat after any change to resistors, wiring or DB25 breakout, and monthly as routine.
- Readings settle within ~4 s after the Serinus output changes.
- Front-panel status light was not green on 2026-12-03; check Analyzer State → Status before using readings for control.
