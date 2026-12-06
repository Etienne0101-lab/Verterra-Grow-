# Verterra crop library

12 crops, one JSON schema (`backend/recipes/*.json`). Parameters are typical
published horticultural ranges for controlled-environment production; treat
them as recipe defaults to be tuned per cultivar and site, not guarantees.

| Crop | DLI (mol/m²/d) | Photoperiod (h) | Temp day/night (°C) | RH (%) | VPD (kPa) | EC (dS/m) | pH | Days to harvest | Nominal yield (g/plant) |
|---|---|---|---|---|---|---|---|---|---|
| Butterhead Lettuce | 14 | 16 | 22/18 | 65 | 0.9 | 1.4 | 6.0 | 35 | 180 |
| Basil | 16 | 16 | 25/21 | 65 | 1.0 | 1.8 | 6.0 | 28 | 60 |
| Kale | 15 | 16 | 21/17 | 65 | 0.9 | 1.8 | 6.0 | 40 | 220 |
| Spinach | 13 | 14 | 20/16 | 65 | 0.9 | 1.6 | 6.2 | 30 | 120 |
| Tomato | 22 | 16 | 24/19 | 65 | 1.0 | 2.4 | 5.8 | 75 | 2500 |
| Cucumber | 20 | 16 | 25/20 | 70 | 0.9 | 2.0 | 5.8 | 55 | 1800 |
| Sweet Pepper | 20 | 16 | 24/19 | 65 | 1.0 | 2.2 | 6.0 | 80 | 1200 |
| Strawberry | 18 | 16 | 22/17 | 65 | 0.9 | 1.6 | 6.0 | 70 | 350 |
| Cilantro | 13 | 14 | 21/17 | 65 | 0.9 | 1.4 | 6.0 | 28 | 45 |
| Mint | 14 | 16 | 22/18 | 65 | 0.9 | 1.6 | 6.2 | 35 | 90 |
| Arugula | 12 | 14 | 20/16 | 65 | 0.9 | 1.4 | 6.0 | 25 | 80 |
| Swiss Chard | 14 | 16 | 21/17 | 65 | 0.9 | 1.8 | 6.2 | 45 | 250 |

Notes per crop are in the recipe JSON files. "Nominal yield" is a planning
figure for the forecast model — **model estimate, not measured yield**.
Fruiting crops (tomato, cucumber, pepper, strawberry) need pollination
assist indoors and higher DLI; leafy greens and herbs are the recommended
first crops for Home.
