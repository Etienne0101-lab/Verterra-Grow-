# Verterra variants

All figures are **design targets** unless labelled otherwise. They are
internally consistent across this document, the BOMs and the dashboard.

## Verterra Home (residential)

| Item | Target |
|---|---|
| Form | 1–4 stackable grow towers, apartment-safe |
| Grow area | 0.5–2 m² |
| Capacity | 24–96 plants |
| Power | ~150–400 W |
| Water | 50 L tank, closed loop, ~80% recapture (target) |
| Noise | Whisper-quiet, <30 dBA (target) |
| Control | App + web dashboard, 1 zone |
| Cost target | ~$726 hardware (see hardware/bom-home.csv) |

## Verterra Farm (commercial)

| Item | Target |
|---|---|
| Form | 20-ft container / small warehouse |
| Grow area | 40–120 m² |
| Capacity | 2,000–8,000 plants |
| Power | ~8–25 kW |
| Water | 500 L central nutrient plant, ~85% recapture (target) |
| Systems | NFT + aeroponic racks, robotic scout, CO2 enrichment |
| Control | 4 zones, multi-cell orchestration |
| Cost target | ~$22,852 hardware (see hardware/bom-farm.csv) |

## Verterra Plant (industrial)

| Item | Target |
|---|---|
| Form | Multi-zone industrial hall |
| Grow area | 1,000+ m² |
| Capacity | 50,000+ plants |
| Power | ~150–500 kW |
| Water | 5,000 L central nutrient plant, industrial recapture + condensate recovery (target) |
| Systems | Multi-cell orchestration, central nutrient plant, CO2 + heat recovery, robotic fleet, ERP/traceability integration |
| Control | 12+ zones |
| Cost target | ~$477,600 hardware (see hardware/bom-plant.csv) |

## What changes with scale — and what does not

- **Changes:** zone count, tank volume, power, robot fleet, ERP integration.
- **Does not change:** control engine, API, recipe schema, safety interlocks,
  batch traceability format, grow-cell mechanical spec.

## Cropster lineage

Cropster (the earlier concept) described autonomous AI vertical farming
with environmental control and claimed 90% yield increase / 80% water and
energy reduction — with no architecture, recipes, hardware or software.
Verterra keeps the ambition and supplies the missing engineering. The
Cropster performance claims are **not carried over as facts**: Verterra
states its resource targets explicitly (above) and validates them only
through same-day ABBA hardware tests against a control (see SIMULATION.md).
