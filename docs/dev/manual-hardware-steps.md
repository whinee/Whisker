---
name: manual-hardware-steps
description: Manual hardware assembly, wiring pinouts, and PlatformIO configuration for Whisker cyberdeck.
metadata:
  category: dev
  tags:
    - hardware
    - wiring
    - cyberdeck
    - platformio
---

# Manual Hardware Setup & Reproducible Wiring Steps

This document records the physical hardware steps, wiring pinouts, and PlatformIO flashing configurations for the Whiskerframe cyberdeck and associated microcontroller peripherals.

## 1. Microcontroller Hardware Targets

- **Host SBC:** Raspberry Pi Zero 2W (Whiskerframe Host)
- **Display Peripheral:** ESP32-2432S028R (CYD - Cheap Yellow Display, 2.8" SPI TFT + Resistive Touch)
- **Audio Sink:** USB audio codec / I2S audio interface

## 2. Pinout Specifications & Bus Wiring

### I2C Bus Pinout (Pi Zero 2W Header)
- Pin 3: `SDA` (GPIO 2, I2C1)
- Pin 5: `SCL` (GPIO 3, I2C1)
- Pin 1: `3V3` Power
- Pin 9: `GND` Ground

### ESP32 CYD Serial Telemetry Interface
- Host TX (GPIO 14, Pin 8) -> CYD RX (GPIO 3)
- Host RX (GPIO 15, Pin 10) -> CYD TX (GPIO 1)
- Common Ground -> CYD GND
- Baud rate: 115200 bps (8N1)

## 3. PlatformIO Flashing & Firmware Reproduction

1. Connect ESP32 CYD via USB-C to programming workstation.
2. Verify serial device enumeration (`ls /dev/ttyUSB*` or `ls /dev/ttyACM*`).
3. Flash target firmware using PlatformIO CLI:
```bash
pio run -e esp32-2432S028R -t upload
```
4. Verify display boot sequence and UART serial heartbeat (`WATCHDOG=1`).
