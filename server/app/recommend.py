"""Transparent crop ranking: each factor scores 0-1 and carries a reason code."""
from .agronomy import ACRE_PER_HA, COMMON, CROPS, GROUPS, SOURCE_MM, level

WEIGHTS = {"ph": 25, "nutrients": 12, "temperature": 20, "water": 28, "soil": 10}
# Monsoon moisture (mm) a deep soil still holds for a winter crop grown without irrigation.
STORED_MM = {"black": 150, "clay": 120, "loamy": 80, "red": 50, "sandy": 30, "unknown": 60}
DEFAULT_NPK = (100, 50, 80)  # how hungry a fruit tree or other perennial is, for scoring only


def _range_score(value, lo, hi, tolerance):
    if lo <= value <= hi:
        return 1.0
    gap = lo - value if value < lo else value - hi
    return max(0.0, 1 - gap / tolerance)


def _nutrient_score(crop, soil):
    supply = {"low": 0.45, "medium": 0.8, "high": 1.0}
    scores = []
    for key, dose in zip(("n", "p", "k"), crop.npk or DEFAULT_NPK):
        lv = level(key, soil.get(key))
        if lv is None:
            continue
        s = supply[lv]
        # Crops that need little of a nutrient (legumes for N) mind a low level less.
        hunger = min(1.0, dose / {"n": 120, "p": 60, "k": 60}[key])
        scores.append(1 - (1 - s) * (0.3 + 0.7 * hunger))
    return sum(scores) / len(scores) if scores else None


def soil_tips(soil):
    tips = []
    ph, ec = soil.get("ph"), soil.get("ec")
    if ph is not None and ph < 5.5:
        tips.append("add_lime")
    if ph is not None and ph > 8.5:
        tips.append("add_gypsum")
    if level("oc", soil.get("oc")) == "low":
        tips.append("add_compost")
    if ec is not None and ec > 2:
        tips.append("salty_soil")
    if soil.get("zn") is not None and soil["zn"] < 0.6:
        tips.append("add_zinc")
    for key in ("n", "p", "k"):
        if level(key, soil.get(key)) == "low":
            tips.append(f"low_{key}")
    return tips


def _climate_factors(c, climate, water, stored):
    if c.perennial:  # lives through the whole year, so judge it on the whole year
        temp, rain, supply, limit = climate["year_temp"], climate["year_rain"], SOURCE_MM[water] * 2, 1.8
        usable = rain * 0.75
        tolerance = 6
    else:
        # climate rain covers 120 days; scale to this crop's length (at most one monsoon).
        temp, rain, supply, limit = climate["mean_temp"], climate["rain_mm"] * min(c.days, 120) / 120, SOURCE_MM[water] + stored, 1.3
        usable = climate["rain_mm"] * min(c.days, 150) / 120 * 0.75
        tolerance = 8
    fit = min(1.0, (usable + supply) / c.water_mm)
    if c.humid:
        fit = min(fit, rain / c.water_mm)
    excess = rain / c.water_mm
    if excess > limit and not c.wet:  # rain cannot be switched off
        fit = max(0.15, 1 - (excess - limit) * 0.6)
    return {"temperature": _range_score(temp, *c.temp, tolerance), "water": fit}


def best(ranked, season, water, limit, per_group=2):
    """The highest scores that can be planted now, without letting one kind of crop fill the list."""
    out, used = [], {}
    # Young trees die in the dry months unless they are watered.
    trees = water != "rainfed" or season == "kharif"
    now = [r for r in ranked if season in r["plant_in"] and (trees or not r["perennial"])]
    for r in sorted(now, key=lambda r: (-r["score"] - (4 if r["crop"] in COMMON else 0), r["crop"])):
        if used.get(r["group"], 0) < per_group:
            used[r["group"]] = used.get(r["group"], 0) + 1
            out.append(r)
        if len(out) == limit:
            break
    return sorted(out, key=lambda r: (-r["score"], r["crop"]))


def recommend(soil, climate, season, water, soil_type="unknown", limit=5):
    """soil: dict of test values (any may be None).
    climate: {mean_temp, rain_mm (next 120 days), year_temp, year_rain} or None.
    Returns the best few, every crop of the season by group, and the crops of other seasons."""
    missing = []
    if soil.get("ph") is None or any(soil.get(k) is None for k in "npk"):
        missing.append("soil_test")
    if climate is None:
        missing.append("climate")
    ranked, off = [], []
    stored = STORED_MM[soil_type] if water == "rainfed" and season == "rabi" else 0
    for name, c in CROPS.items():
        if season not in c.seasons and not c.perennial:
            off.append({"crop": name, "group": c.group, "plant_in": list(c.seasons)})
            continue
        f = {}
        if soil.get("ph") is not None:
            f["ph"] = _range_score(soil["ph"], *c.ph, 1.8)
        n = _nutrient_score(c, soil)
        if n is not None:
            f["nutrients"] = n
        if climate:
            f |= _climate_factors(c, climate, water, stored)
        elif water != "rainfed":
            f["water"] = min(1.0, SOURCE_MM[water] * (2 if c.perennial else 1) / c.water_mm)
        else:
            f["water"] = 1.0 if c.water_mm <= 400 else max(0.2, 400 / c.water_mm)
        if soil_type != "unknown":
            f["soil"] = 1.0 if soil_type in c.soils else 0.5
        total = sum(WEIGHTS[k] for k in f)
        score = sum(WEIGHTS[k] * v for k, v in f.items()) / total
        # One hopeless factor (for example paddy with no water) must sink the crop.
        score *= 0.5 + 0.5 * min(1.0, min(f.values()) / 0.5)
        good = [k for k, v in f.items() if v >= 0.85]
        weak = [k for k, v in f.items() if v < 0.6]
        ranked.append({
            "crop": name, "group": c.group, "perennial": c.perennial, "plant_in": list(c.seasons),
            "score": int(score * 100 + 0.5), "good": good, "weak": weak,
            "days": c.days, "water_mm": c.water_mm, "cost": c.cost,
            "yield_kg_acre": [round(y * 1000 / ACRE_PER_HA, -1) for y in c.yield_t_ha],
        })
    ranked.sort(key=lambda r: (-r["score"], r["crop"]))
    groups = {g: [r for r in ranked if r["group"] == g] for g in GROUPS}
    return {"crops": best(ranked, season, water, limit), "groups": {g: r for g, r in groups.items() if r}, "off_season": off,
            "tips": soil_tips(soil), "missing": missing}
