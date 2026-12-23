"""Transparent crop ranking: each factor scores 0-1 and carries a reason code."""
from .agronomy import ACRE_PER_HA, CROPS, SOURCE_MM, level

WEIGHTS = {"ph": 25, "nutrients": 12, "temperature": 20, "water": 28, "soil": 10}
WET_FEET = ("rice", "sugarcane")  # stand in water without harm


def _range_score(value, lo, hi, tolerance):
    if lo <= value <= hi:
        return 1.0
    gap = lo - value if value < lo else value - hi
    return max(0.0, 1 - gap / tolerance)


def _nutrient_score(crop, soil):
    supply = {"low": 0.45, "medium": 0.8, "high": 1.0}
    scores = []
    for key, dose in zip(("n", "p", "k"), crop.npk):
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


def recommend(soil, climate, season, water, soil_type="unknown", limit=5):
    """soil: dict of test values (any may be None). climate: {mean_temp, rain_mm} or None."""
    missing = []
    if soil.get("ph") is None or any(soil.get(k) is None for k in "npk"):
        missing.append("soil_test")
    if climate is None:
        missing.append("climate")
    ranked = []
    for name, c in CROPS.items():
        if season not in c.seasons:
            continue
        f = {}
        if soil.get("ph") is not None:
            f["ph"] = _range_score(soil["ph"], *c.ph, 1.8)
        n = _nutrient_score(c, soil)
        if n is not None:
            f["nutrients"] = n
        if climate:
            f["temperature"] = _range_score(climate["mean_temp"], *c.temp, 8)
            # climate rain covers 120 days; scale to this crop's length (at most one monsoon).
            rain = climate["rain_mm"] * min(c.days, 150) / 120 * 0.75
            available = rain + SOURCE_MM[water]
            f["water"] = min(1.0, available / c.water_mm)
            excess = climate["rain_mm"] * min(c.days, 120) / 120 / c.water_mm
            if excess > 1.3 and name not in WET_FEET:  # rain cannot be switched off
                f["water"] = max(0.3, 1 - (excess - 1.3) * 0.6)
        elif water != "rainfed":
            f["water"] = min(1.0, SOURCE_MM[water] / c.water_mm)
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
            "crop": name, "score": round(score * 100), "good": good, "weak": weak,
            "days": c.days, "water_mm": c.water_mm, "cost": c.cost,
            "yield_kg_acre": [round(y * 1000 / ACRE_PER_HA, -1) for y in c.yield_t_ha],
        })
    ranked.sort(key=lambda r: (-r["score"], r["crop"]))
    return {"crops": ranked[:limit], "tips": soil_tips(soil), "missing": missing}
