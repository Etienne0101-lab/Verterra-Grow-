"""Plant identification for Verterra (v1.1.0).

REAL, and honestly bounded: two text/trait methods, both explainable.

(a) Name search — substring match plus ``difflib`` fuzzy matching over
common name, scientific name, family and category. Returns a similarity
score (0-1); anything below 0.4 is not returned, so a nonsense query
returns an empty list rather than a hallucinated match.

(b) Trait-based identification — the caller posts observed traits
(leaf_shape, leaf_arrangement, growth_habit, flower_colour, edible_part,
plant_height_cm, season). Each trait is scored against the catalog entry's
stored traits; the result lists which traits matched and which mismatched,
so a wrong ID is explainable. Scores are 0-100; candidates below 30 are
dropped. A single trait never identifies a plant — the top result is a
ranked suggestion, not a determination.

OUT OF SCOPE, by design: image identification. There is no computer-vision
model in this release and none is claimed; see docs/PLANT_DATABASE.md.
"""
from __future__ import annotations

import difflib

# Trait weights — categorical traits that discriminate well weigh more.
WEIGHTS = {
    "leaf_shape": 20, "leaf_arrangement": 15, "growth_habit": 15,
    "flower_colour": 15, "edible_part": 15, "plant_height_cm": 10, "season": 10,
}
MIN_SCORE = 30.0
MIN_NAME_SCORE = 0.4


def _name_score(query: str, *fields: str) -> float:
    """Best difflib similarity of `query` against any field (0-1).
    Substring matches score at least 0.9 so exact/partial names rank first."""
    q = query.strip().lower()
    if not q:
        return 0.0
    best = 0.0
    for f in fields:
        f = (f or "").lower()
        if not f:
            continue
        if q in f:
            return 0.9 + 0.1 * (len(q) / max(len(f), 1))
        best = max(best, difflib.SequenceMatcher(None, q, f).ratio())
        # Also try each word of a multi-word field (e.g. "tomato" in
        # "Solanum lycopersicum" is a poor match, but "basil" in "Ocimum
        # basilicum" should still find via the common name anyway).
        for word in f.split():
            best = max(best, difflib.SequenceMatcher(None, q, word).ratio())
    return best


def search_plants(plants: list[dict], query: str, limit: int = 20) -> list[dict]:
    """Fuzzy name search. Returns [{plant, score}] sorted by score desc,
    only matches >= MIN_NAME_SCORE. Empty query returns []."""
    if not query or not query.strip():
        return []
    scored = []
    for p in plants:
        s = _name_score(query, p["common_name"], p["scientific_name"],
                        p["family"], p["category"])
        if s >= MIN_NAME_SCORE:
            scored.append({"plant": p, "score": round(s, 3)})
    scored.sort(key=lambda r: (-r["score"], r["plant"]["common_name"]))
    return scored[:limit]


def identify_by_traits(plants: list[dict], traits: dict, limit: int = 5) -> list[dict]:
    """Rank catalog plants against observed traits.

    `traits` may include: leaf_shape, leaf_arrangement, growth_habit,
    flower_colour, edible_part, plant_height_cm (number), season (string).
    Each supplied trait contributes its weight when it matches, 0 when it
    does not; height scores 1.0 inside the stored range, 0.5 within 50% of
    it, else 0; season scores 1.0 on overlap. Score is 0-100 over the
    weights of the traits actually supplied. Candidates < MIN_SCORE are
    dropped; with no usable traits the result is [].
    """
    supplied = {k: v for k, v in traits.items()
                if v is not None and v != "" and k in WEIGHTS}
    if not supplied:
        return []
    total_weight = sum(WEIGHTS[k] for k in supplied)
    results = []
    for p in plants:
        t = p.get("traits", {})
        matched, mismatched, earned = [], [], 0.0
        for key, value in supplied.items():
            w = WEIGHTS[key]
            ok, detail = _trait_match(key, value, p, t)
            if ok:
                earned += w
                matched.append(detail)
            else:
                mismatched.append(detail)
        score = 100.0 * earned / total_weight if total_weight else 0.0
        if score >= MIN_SCORE:
            results.append({"plant": p, "score": round(score, 1),
                            "matched_traits": matched,
                            "mismatched_traits": mismatched})
    results.sort(key=lambda r: (-r["score"], r["plant"]["common_name"]))
    return results[:limit]


def _trait_match(key: str, value, plant: dict, traits: dict) -> tuple[bool, str]:
    v = str(value).strip().lower()
    if key == "plant_height_cm":
        try:
            h = float(value)
        except (TypeError, ValueError):
            return False, "plant_height_cm: not a number"
        lo, hi = traits.get("height_cm") or [None, None]
        if lo is None:
            return False, "plant_height_cm: no reference height"
        if lo <= h <= hi:
            return True, f"plant_height_cm {h:g} cm within {lo:g}-{hi:g} cm"
        span = max(hi - lo, 1)
        if lo - 0.5 * span <= h <= hi + 0.5 * span:
            return True, f"plant_height_cm {h:g} cm near {lo:g}-{hi:g} cm (partial)"
        return False, f"plant_height_cm {h:g} cm outside {lo:g}-{hi:g} cm"
    if key == "season":
        seasons = [s.lower() for s in traits.get("season", [])]
        if v in seasons:
            return True, f"season {v} in {seasons}"
        return False, f"season {v} not in {seasons}"
    if key == "growth_habit":
        ref = (plant.get("growth_habit") or "").lower()
        return (v == ref, f"growth_habit {v} {'=' if v == ref else '!='} {ref}")
    if key == "edible_part":
        ref = (plant.get("edible_part") or "").lower()
        return (v == ref, f"edible_part {v} {'=' if v == ref else '!='} {ref}")
    ref = str(traits.get(key) or "").lower()
    # Accept "compound/pinnate" style stored values on either side.
    ref_parts = {x.strip() for x in ref.replace("/", ",").split(",") if x.strip()}
    val_parts = {x.strip() for x in v.replace("/", ",").split(",") if x.strip()}
    ok = bool(ref_parts & val_parts)
    return ok, f"{key} {v} {'=' if ok else '!='} {ref}"
