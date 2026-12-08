# Verterra plant database (v1.1.0)

A real, extensible plant database backend for identification and growing
optimisation. The honest scope: **no one can ship literally every known
plant with validated data in one release.** What v1.1.0 ships is the
database, the import path and the schema — the "all known plants" answer:
any further species can be added via the documented JSON/CSV import with
no code change.

## Catalog (seeded)

- **151 species** in `backend/verterra/plants_catalog.json` (canonical seed
  file; regenerate with `scripts/generate_catalog.py`).
- Categories: leafy-greens 20, herbs 26, fruiting-vegetables 12,
  roots-tubers 18, brassicas 11, alliums 7, legumes 12, cucurbits 12,
  berries 13, other 20 (incl. field grains, hemp, hops).
- The catalog is alphabetical. The 12 v1.0.0 recipes are present in it
  (same values, expressed as ranges around the recipe point values)
  and are flagged `has_recipe: true`.
- Confidence distribution: high 12 (the recipe crops), medium 114,
  low 25. Confidence means: **high** — matches the v1.0.0 recipe values;
  **medium** — typical published ranges, plausible for the crop;
  **low** — wide ranges, uncertain or highly variable by cultivar/region.

## Schema

One plant record (JSON document in SQLite, see below):

| Field | Type | Meaning |
|---|---|---|
| `slug` | string (PK) | URL-safe id, e.g. `butterhead-lettuce` |
| `common_name`, `scientific_name`, `family` | string | Identity |
| `category` | string | leafy-greens / herbs / fruiting-vegetables / roots-tubers / brassicas / alliums / legumes / cucurbits / berries / other |
| `edible_part`, `growth_habit`, `life_cycle` | string | e.g. leaf / rosette / annual |
| `systems` | object | suitability per system: nft, dwc, aeroponic, substrate, soil-field — one of excellent / good / fair / poor / unsuitable |
| `dli_mol_m2_day`, `photoperiod_h`, `temp_day_c`, `temp_night_c`, `rh_pct`, `ec_ds_m`, `ph`, `days_to_germination`, `days_to_harvest`, `spacing_cm` | [low, high] | Typical published ranges |
| `vpd_kpa_target` | number | Target VPD (single value; gap analysis uses ±20%) |
| `expected_yield_g_per_plant` | [low, high] or null | Nominal yield range; null where no credible per-plant figure exists |
| `water_use` | low / medium / high | Planning band, not a measurement |
| `common_pests`, `common_diseases`, `companions` | lists | Typical pressures / companion crops |
| `avoid_after_family` | string | Rotation note (usually the plant's own family) |
| `notes`, `confidence` | string | Free note; high / medium / low |
| `traits` | object | `leaf_shape`, `leaf_arrangement`, `flower_colour`, `height_cm` [low, high], `season` — for trait-based identification |
| `has_recipe` | bool | Has a Verterra recipe (12 crops) |

### SQLite layout (`data/verterra.db`, gitignored)

```
plants(slug PK, common_name, scientific_name, family, category,
       nft, dwc, aeroponic, substrate, soil_field, confidence,
       has_recipe, doc JSON)
  └─ plant_traits(slug PK/FK, leaf_shape, leaf_arrangement,
                  flower_colour, height_min_cm, height_max_cm, season)
zones(zone_id PK, setpoint_temp_c, target_ec, state_json, updated_ts)
batches(batch_id PK, crop, zone_id, day, stage, events_json, created_ts)
readings(id, zone_id, ts, temp_c, rh_pct, co2_ppm, ec, ph,
         water_level_pct, vpd_kpa)      -- reserved for gateway ingestion
tasks(id PK, kind, zone_id, detail, status, created_ts)
audit_log(id, ts, action, detail)
```

`backend/verterra/store.py` creates the schema on first open
(`PRAGMA user_version` for additive migrations). Zones, batches, tasks
and audit entries are written to the DB on every create/advance and
restored into memory at startup; if the DB cannot be opened the app logs
the failure and keeps the v1.0.0 in-memory behaviour. The DB is created
and seeded on first run — never commit `data/verterra.db`.

## Identification

Two methods, both explainable; **no image identification** (no
computer-vision model exists in this release and none is claimed).

### Name search — `GET /api/v1/plants/search?q=`

Substring match (score ≥ 0.9) plus `difflib.SequenceMatcher` fuzzy
matching over common name, scientific name, family and category.
Matches below 0.4 are dropped, so nonsense queries return `[]`, not a
hallucinated plant.

### Trait identification — `POST /api/v1/identify`

Post observed traits (`leaf_shape`, `leaf_arrangement`, `growth_habit`,
`flower_colour`, `edible_part`, `plant_height_cm`, `season`). Scoring:

- Each supplied trait has a weight: leaf_shape 20, leaf_arrangement 15,
  growth_habit 15, flower_colour 15, edible_part 15, height 10, season 10.
- Categorical traits score their full weight on exact match, 0 otherwise.
- Height scores full weight inside the stored range, 0 outside
  (a 50% margin scores as a partial match in the local dashboard scorer).
- Season scores on overlap with the plant's season list.
- Score = 100 × earned weight / supplied weight. Candidates below 30
  are dropped; top 5 returned with `matched_traits` /
  `mismatched_traits`, so a wrong ID is explainable.
- A single trait never identifies a plant. The result is a ranked
  suggestion — confirm against a reference before acting on it.

## Optimiser math

All in `backend/verterra/optimize.py`; every output is a labelled
recommendation/estimate, never a measured result.

- **Gap analysis** (`POST /api/v1/optimize/crop`): each measured
  parameter outside the crop's range yields one recommendation
  (`action`, `change`, `expected_effect`, priority high/medium/low).
  Priority is by gap size relative to the range width
  (>50% high, >20% medium, else low). VPD is computed from temp + RH
  (Magnus formula, `climate.py`) when not supplied; the VPD band is
  target ±20%.
- **Zone compatibility** (`POST /api/v1/optimize/zone`): for each
  parameter, overlap = intersection of all crops' ranges, union =
  min–max span. Per-parameter score = overlap / union; overall score =
  100 × mean. Where ranges do not overlap the compromise is the union
  midpoint and the parameter is listed as a conflict with per-crop
  ranges. ≥70 compatible, 40–69 workable with compromises, <40 poor
  match — consider separate zones.
- **Rotation** (`POST /api/v1/optimize/rotation`): crops from a
  different family than `previous_family` rank first (confidence, then
  name); same-family crops are listed separately and flagged (soil-borne
  disease / nutrient-depletion risk).
- **Yield/water estimate** (`POST /api/v1/optimize/estimate`): reuses
  `growth.forecast_yield_g_per_plant` — yield = midpoint of the
  expected-yield range × min(1.1, DLI/target DLI) × temperature
  suitability (1 at the day-temp midpoint, 0 at day-min − 4 °C /
  day-max + 6 °C). Water = band L/plant/day (low 0.3, medium 0.8,
  high 1.8) × plant count. Labelled `MODEL ESTIMATE`.

## Adding a species (no code change)

1. Write one plant JSON matching the schema above (validate locally:
   `python -c "from verterra.plants import Plant; Plant(**json.load(open('x.json')))"`
   from `backend/`), or a CSV row (see `scripts/import_plants.py --help`).
2. `python scripts/import_plants.py new-plants.json` — invalid rows are
   reported and skipped; existing slugs are skipped unless `--replace`.
3. Or `POST /api/v1/plants/import` with one plant JSON (409 on duplicate
   slug, 422 on invalid data).
4. Regenerate the offline catalog: `python scripts/export_catalog.py`
   (writes `web/plants.json`, 153 KB for 151 species).
5. To change the seed itself, edit `scripts/generate_catalog.py` and
   re-run it, then re-seed (`python backend/seed_db.py`).

## Data-confidence policy

- Ranges are typical published horticultural ranges, not Verterra
  measurements. Where a value is uncertain it is a wide range with
  `confidence: low` — never false precision.
- Sources (general reference types; no specific paper is cited because
  no single paper covers the catalog): university extension guides
  (e.g. Cornell, UC Davis, RHS), FAO crop production data, standard
  controlled-environment agriculture references (DLI/EC/pH tables for
  hydroponic crops), and seed-supplier cultural guides.
- Cultivar-level data is NOT included: ranges are species-level; a
  specific cultivar (e.g. a named tomato variety) can differ materially.
- The v1.0.0 ABBA rule still governs: a claim counts only if it beats a
  control same day / same recipe / same operator — and repeats. Catalog
  values are starting points for a grow, not validated Verterra results.

## What is NOT included

- Image identification / computer vision (explicitly out of scope).
- Cultivar-level data, disease diagnosis, or pest identification.
- Measured yields or water use — all figures are ranges/estimates.
- Any species beyond the 151 seeded; the import path is the extension
  mechanism, not a claim of completeness.
