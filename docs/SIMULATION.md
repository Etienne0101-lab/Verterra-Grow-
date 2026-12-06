# Simulation & validation

## What the simulator is

`backend/verterra/twin.py` steps a zone's physics one tick at a time
(temperature relaxation, humidity, CO2, EC uptake, pH drift). It exists so
the control loops, API and dashboard can be developed and tested with no
hardware. It is **not a measurement** and its output must never be quoted
as one.

## Running it

```bash
cd backend
python simulator.py --recipe butterhead-lettuce   # 7-day simulated grow
python simulator.py --recipe tomato
```

The API also exposes `POST /api/v1/simulate/step` for interactive stepping.

## ABBA validation rule (governing)

A performance claim counts only if it beats a control **same day, same
recipe, same operator, and repeats** (ABBA: control–treatment–treatment–
control or equivalent). Until a hardware ABBA test passes:

- Yield, water and energy figures are **design targets**, not results.
- The yield forecast (`growth.py`) is a **model estimate**.
- The dashboard telemetry is labelled **SIMULATED**.

## What is validated in software (v1.0.0)

- 34 pytest tests: VPD/DLI/PID formulas against standard values, EC/pH
  dosing math, growth-stage transitions, safety interlocks, twin bounds,
  API smoke tests — all passing.
- Web dashboard JS passes `node --check`; dashboard runs with no external
  dependencies.

## What still needs hardware testing

1. Sensor accuracy vs calibrated references (EC/pH/SHT31/CO2).
2. PID tuning on a real zone (thermal mass differs from the twin).
3. Dosing accuracy (peristaltic calibration, mixing time).
4. Flood/over-temp interlocks on real faults.
5. 7-day real grow vs twin prediction, then ABBA trials per crop.
6. Firmware compile + flash on a real ESP32 (compile-checked by inspection
   only in v1.0.0).
7. Robotic scout vision model — currently a stub; needs a trained model
   and labelled dataset before any health claim.
