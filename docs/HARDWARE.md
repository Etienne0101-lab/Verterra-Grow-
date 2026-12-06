# Hardware

## Sensors (all variants)

| Sensor | Measures | Interface | Notes |
|---|---|---|---|
| SHT31 | Temp / RH | I2C (0x44) | ±0.3 °C; 2 per zone Farm/Plant |
| EC probe + isolated board | Nutrient EC | ADC | Two-point calibration required |
| pH probe + isolated board | Nutrient pH | ADC | Gel-filled probe; calibrate per batch |
| Water-level sensor | Tank level | ADC | Flood interlock at >95% |
| NDIR CO2 (Farm/Plant) | CO2 ppm | UART/I2C | 0–5000 ppm |
| BME280 (optional) | Temp/RH/pressure | I2C | Alternate to SHT31 |

## Actuators

| Actuator | Control | Notes |
|---|---|---|
| LED bars | Relay + 0–10 V / PWM dimming | Full-spectrum, IP65 Farm/Plant |
| Nutrient pump | Relay | 12/24 V DC, brushless |
| Dosing pumps (x3) | Relay/PWM | Stock A, stock B, pH-down; 50 mL cap |
| Fan | PWM | Ventilation + VPD control |
| Heater | Relay | With series thermal cut-out |
| CO2 valve (Farm/Plant) | Relay | From captured-air enrichment |

## ESP32 pin map (DevKitC reference)

| Signal | GPIO |
|---|---|
| Light relay | 25 |
| Pump relay | 26 |
| Fan PWM | 27 |
| Heater relay | 14 |
| EC ADC | 34 |
| pH ADC | 35 |
| Water level ADC | 32 |
| SHT31 SDA / SCL | 21 / 22 |

Full per-variant flags: `firmware/include/config.h`. Verify against your
board before energising.

## Wiring notes

- 3.3 V logic throughout; level-shift where a peripheral needs 5 V.
- EC/pH boards must be **isolated** (separate supply or isolator) — shared
  grounds corrupt readings and can damage probes.
- Keep sensor leads short and away from mains cables; shielded cable for
  EC/pH in Farm/Plant.
- See SAFETY.md before any mains work.

## Calibration (mandatory before trusting readings)

1. EC: two-point (0 and 2.84 dS/m standard) → record slope/offset.
2. pH: two-point (pH 4.0 and 7.0 buffers) → record slope/offset.
3. Water level: empty/full marks → record ADC values.
4. CO2: fresh-air baseline (420 ppm) check.
