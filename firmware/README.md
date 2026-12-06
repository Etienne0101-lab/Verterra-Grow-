# Verterra firmware

ESP32 node firmware (Arduino framework, PlatformIO). One codebase, three
build environments — the variant is a compile-time flag.

## Build / flash

```bash
pio run -e home        # or -e farm / -e plant
pio run -e home -t upload
pio device monitor -b 115200
```

Set Wi-Fi / MQTT credentials in `include/config.h` (never commit real
credentials) or via build flags.

## Wiring (ESP32 DevKitC reference)

| Signal | Pin | Notes |
|---|---|---|
| Light relay | GPIO 25 | Relay module, mains side fused, see docs/SAFETY.md |
| Pump relay | GPIO 26 | 12/24 V DC pump via relay |
| Fan PWM | GPIO 27 | PWM fan / fan controller |
| Heater relay | GPIO 14 | Only with thermal cut-out in series |
| EC probe ADC | GPIO 34 | Analog, input-only pin |
| pH probe ADC | GPIO 35 | Analog, input-only pin; needs isolated probe board |
| Water level | GPIO 32 | Analog level sensor |
| SHT31 SDA/SCL | GPIO 21/22 | I2C, 3.3 V |

Calibrate EC/pH ADC slopes per probe before trusting readings — the
defaults in `main.cpp` are explicitly uncalibrated placeholders.

## Failsafes

- MQTT heartbeat lost for 60 s → safe state (lights/pumps/heater off, fan 100%).
- SHT31 fault, over-temp (>35 °C), EC > 4.0, water level > 95% → safe state locally.
- Hardware watchdog (30 s) reboots a stalled loop.

Status: code is plausible, compile-checked by inspection. **Hardware test
pending** — do not energise mains loads until the wiring has been checked
against docs/SAFETY.md.
