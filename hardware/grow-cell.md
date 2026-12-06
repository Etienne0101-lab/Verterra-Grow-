# Verterra grow-cell mechanical specification (all variants)

The grow cell is the single modular building block. Home uses 1–4 cells,
Farm uses ~18 cells, Plant uses 40+ cells — same cell, different counts.

## Cell envelope (standard)

- External: 1200 mm (W) x 600 mm (D) x 2000 mm (H), 4 tiers.
- Frame: 30 x 30 mm aluminium extrusion, anodised; corner brackets, M8 feet.
- Trays: food-grade HDPE, 1100 x 550 mm, 40 mm deep, drain slope 2%.
- Channels: NFT PVC channels, 110 mm wide, 8 per tier (Home/Farm);
  aeroponic manifold optional per tier (Farm/Plant).
- Lighting: LED bars mounted 300 mm above canopy, adjustable height on
  extrusion slots; IP65 in Farm/Plant.
- Materials in the wet path: HDPE, PVC-U, silicone, stainless 304 only —
  no mild steel, no copper in nutrient contact.
- Load: 25 kg per tier (plants + water) — verify against extrusion data
  sheet before loading; first article load test is a hardware gate.

## Modularity

- Cells connect side-by-side with a shared nutrient manifold (quick-connect
  camlock, food-grade) and a shared 24 V DC / mains bus with per-cell RCD.
- A cell can be swapped in <30 minutes with two people (target).
- Sensor/actuator harness is a single plug per cell (JST + relay pigtail),
  pinned to the firmware pin map in `firmware/include/config.h`.

## Hygiene (food safety)

- Smooth, crevice-free wet surfaces; CIP (clean-in-place) flush between
  batches; drain-to-waste first flush after any dosing fault.
- Batch QR label holder on each cell door; see docs/SAFETY.md.
