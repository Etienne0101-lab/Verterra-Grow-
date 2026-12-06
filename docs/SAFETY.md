# Safety — electrical, water, food safety

Read this before energising anything. Hardware testing is still pending;
this document is the commissioning reference, not a post-test sign-off.

## Electrical

- Mains wiring must be done or checked by a qualified person. All mains
  loads fused; RCD/GFCI protection on every circuit; relays rated above
  the load with margin; never switch mains with an under-rated relay.
- Low-voltage (12/24 V) and mains wiring physically separated; strain
  relief on all cables; no mains connections inside the wet zone.
- UPS for the control plane (Plant) so a power cut drives a controlled
  safe state rather than a brown-out.

## Water / flood

- Water-level sensor + floor leak sensor (Farm/Plant) interlocked to pump
  cut-off (`FLOOD_RISK` in safety.py, >95% level).
- Drip trays under tanks; drain-to-waste first flush after any dosing fault.
- Nutrient tanks lidded; no standing water in electrical enclosures.

## Failsafes (implemented in code)

| Condition | Response |
|---|---|
| Air temp > 35 °C | Safe state: lights/pumps/heater off, vents open |
| EC > 4.0 dS/m | Dosing locked out |
| pH outside 5.0–7.5 | Warning; dosing review required |
| Water level > 95% | Pumps off (flood risk) |
| Single dose > 50 mL | Blocked |
| MQTT heartbeat lost 60 s (firmware) | Safe state |
| Sensor fault (NaN) | Safe state |
| Watchdog stall 30 s (firmware) | Reboot |

Safe state is defined in `backend/verterra/safety.py` (`SAFE_STATE`) and
mirrored in `firmware/src/main.cpp` (`applySafeState`).

## Food safety / traceability (HACCP-style)

- Every batch gets a unique batch ID at sowing; the ID follows the crop
  through transplant, harvest and packing (QR-ready).
- Checkpoints: water source, nutrient batch, seed lot, harvest date,
  cleaning between batches. Each is an audit-log entry
  (`GET /api/v1/audit`).
- CIP flush between batches; retain a sample and the batch record for the
  crop's shelf life.
- Live-bacteria / biological additives: none in v1.0.0 recipes. Any future
  biological input requires its own Work Plan and viability data.

## Commissioning checklist (before first live run)

1. Wiring checked against docs/HARDWARE.md with power off.
2. Relays switch unloaded; safe state verified by pulling the MQTT broker.
3. EC/pH probes calibrated with two-point standards.
4. Flood interlock tested by raising the level sensor.
5. Over-temp interlock tested with a heat source on the sensor.
6. Audit log verified end-to-end (create batch → advance → harvest).
