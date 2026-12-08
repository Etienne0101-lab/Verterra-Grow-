"""Pydantic models for the plant database (v1.1.0).

Validation for the import endpoint: a plant JSON is accepted only if every
required field is present and every range is a [low, high] pair with
low <= high. Unknown slugs are inserted; an existing slug is rejected with
409 (use the import script with --replace for deliberate updates).
"""
from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

SYSTEMS = ("nft", "dwc", "aeroponic", "substrate", "soil-field")
SUITABILITY = ("excellent", "good", "fair", "poor", "unsuitable")
CONFIDENCE = ("high", "medium", "low")


class RangePair(BaseModel):
    lo: float
    hi: float


class PlantTraits(BaseModel):
    leaf_shape: str | None = None
    leaf_arrangement: str | None = None
    flower_colour: str | None = None
    height_cm: list[float] | None = None
    season: list[str] = []


class Plant(BaseModel):
    slug: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    common_name: str
    scientific_name: str
    family: str
    category: str
    edible_part: str
    growth_habit: str
    life_cycle: str
    systems: dict[str, str]
    dli_mol_m2_day: list[float]
    photoperiod_h: list[float]
    temp_day_c: list[float]
    temp_night_c: list[float]
    rh_pct: list[float]
    vpd_kpa_target: float
    ec_ds_m: list[float]
    ph: list[float]
    days_to_germination: list[float]
    days_to_harvest: list[float]
    spacing_cm: list[float]
    expected_yield_g_per_plant: list[float] | None = None
    water_use: str = "medium"
    common_pests: list[str] = []
    common_diseases: list[str] = []
    companions: list[str] = []
    avoid_after_family: str | None = None
    notes: str = ""
    confidence: str = "medium"
    traits: PlantTraits = PlantTraits()
    has_recipe: bool = False

    @field_validator("systems")
    @classmethod
    def _systems_complete(cls, v: dict) -> dict:
        if set(v) != set(SYSTEMS):
            raise ValueError(f"systems must have exactly {SYSTEMS}")
        bad = [k for k, val in v.items() if val not in SUITABILITY]
        if bad:
            raise ValueError(f"bad suitability for {bad}: use {SUITABILITY}")
        return v

    @field_validator("dli_mol_m2_day", "photoperiod_h", "temp_day_c",
                     "temp_night_c", "rh_pct", "ec_ds_m", "ph",
                     "days_to_germination", "days_to_harvest", "spacing_cm",
                     "expected_yield_g_per_plant")
    @classmethod
    def _range_pair(cls, v):
        if v is None:
            return v
        if len(v) != 2 or v[0] > v[1]:
            raise ValueError("range must be [low, high] with low <= high")
        return v

    @field_validator("confidence")
    @classmethod
    def _confidence(cls, v: str) -> str:
        if v not in CONFIDENCE:
            raise ValueError(f"confidence must be one of {CONFIDENCE}")
        return v

    @field_validator("water_use")
    @classmethod
    def _water(cls, v: str) -> str:
        if v not in ("low", "medium", "high"):
            raise ValueError("water_use must be low, medium or high")
        return v

    def to_doc(self) -> dict:
        d = self.model_dump()
        d["traits"] = self.traits.model_dump()
        return d
