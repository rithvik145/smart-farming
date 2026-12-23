"""Stage-wise advice from fixed rules. Output is codes + numbers; the app translates."""
from datetime import date, timedelta
from math import floor

from .agronomy import (ACRE_PER_HA, CROPS, IRRIGATION_EFFICIENCY, KC, LEAFY_ENDS, LEAFY_STAGES, PERENNIAL_STAGES,
                       SOIL_RAW_MM, STAGE_ENDS, STAGE_ENDS_BY_CROP, STAGES, level)

EFFECTIVE_RAIN = 0.8
LITRES_PER_MM_ACRE = 4047


def _round(x):
    return floor(x + 0.5)  # halves go up, as in the demo app


def stage_of(crop, sowing, today):
    age = (today - sowing).days
    names, ends = ((LEAFY_STAGES, LEAFY_ENDS) if CROPS[crop].leafy else (STAGES, STAGE_ENDS_BY_CROP.get(crop, STAGE_ENDS)))
    if CROPS[crop].perennial:
        names, ends = PERENNIAL_STAGES, (1.0,)
    if age < 0:
        return {"stage": "not_sown", "age": age, "days": CROPS[crop].days, "next_in": -age}
    days = CROPS[crop].days
    for name, end in zip(names, ends):
        if age < end * days:
            return {"stage": name, "age": age, "days": days, "next_in": int(end * days - age) + 1}
    return {"stage": names[-1], "age": age, "days": days, "next_in": None}


def _item(kind, code, urgent=False, **params):
    return {"kind": kind, "code": code, "urgent": urgent, "params": params}


def irrigation(crop, stage, water, soil_type, area_acres, weather, today, last_irrigated, sowing):
    if stage == "harvest":
        return _item("irrigation", "stop_before_harvest")
    if weather is None:
        return _item("irrigation", "check_soil_no_forecast")
    days = {date.fromisoformat(d["date"]): d for d in weather["days"]}
    ahead = [days[d] for d in sorted(days) if today <= d <= today + timedelta(days=2)]
    rain3 = _round(sum(d["rain"] for d in ahead))
    if crop == "rice" and water != "rainfed" and stage in ("vegetative", "flowering"):
        if rain3 >= 20:
            return _item("irrigation", "wait_for_rain", rain=rain3)
        return _item("irrigation", "rice_standing_water")
    start = max(filter(None, [last_irrigated, sowing, today - timedelta(days=14)]))
    raw = SOIL_RAW_MM.get(soil_type, SOIL_RAW_MM["unknown"])
    kc = KC[stage]
    deficit = 0.0
    for d in sorted(days):
        if start < d < today:
            deficit = max(0.0, deficit + days[d]["et0"] * kc - days[d]["rain"] * EFFECTIVE_RAIN)
    deficit = min(deficit, raw * 1.5)
    if deficit >= raw:
        if rain3 * EFFECTIVE_RAIN >= 0.6 * deficit:
            return _item("irrigation", "wait_for_rain", rain=rain3)
        if water == "rainfed":
            return _item("irrigation", "rainfed_dry", True)
        mm = deficit / IRRIGATION_EFFICIENCY[water]
        return _item("irrigation", "irrigate_now", True, mm=_round(mm),
                     litres=_round(mm * LITRES_PER_MM_ACRE * area_acres / 1000) * 1000)
    for d in sorted(days):
        if d >= today:
            deficit = max(0.0, deficit + days[d]["et0"] * kc - days[d]["rain"] * EFFECTIVE_RAIN)
            if deficit >= raw:
                if water == "rainfed":
                    return _item("irrigation", "rainfed_ok")
                return _item("irrigation", "irrigate_on", date=(d + timedelta(days=1)).isoformat())
    return _item("irrigation", "enough_water")


def adjusted_npk(crop, soil):
    """Standard dose, raised 25% where the soil is low and cut 25% where it is high."""
    factor = {"low": 1.25, "medium": 1.0, "high": 0.75, None: 1.0}
    return [d * factor[level(k, (soil or {}).get(k))] for k, d in zip("npk", CROPS[crop].npk)]


def fertilizer(crop, stage, soil, area_acres, weather, today):
    if CROPS[crop].perennial:
        return _item("fertilizer", "perennial")
    n, p, k = (x / ACRE_PER_HA * area_acres for x in adjusted_npk(crop, soil))
    legume = CROPS[crop].legume
    splits = 2 if CROPS[crop].leafy else 3
    if stage in ("not_sown", "germination"):
        dap = p / 0.46
        urea = max(0.0, (n if legume else n / splits) - dap * 0.18) / 0.46
        item = _item("fertilizer", "basal", dap=_round(dap), urea=_round(urea), mop=_round(k / 0.60))
    elif stage in ("vegetative", "flowering") and not legume:
        item = _item("fertilizer", f"top_dress_{stage}", urea=_round(n / splits / 0.46))
    else:
        return _item("fertilizer", "none_now")
    item["params"]["soil_based"] = bool(soil and all(soil.get(x) is not None for x in "npk"))
    if weather:
        soon = [d["rain"] for d in weather["days"]
                if today.isoformat() <= d["date"] <= (today + timedelta(days=1)).isoformat()]
        item["params"]["hold_for_rain"] = sum(soon) >= 20
    return item


FUNGAL = {"rice": "blast", "potato": "blight", "tomato": "blight", "wheat": "rust", "groundnut": "leaf_spot",
          "pearl_millet": "downy_mildew", "mustard": "downy_mildew"}


def protection(crop, stage, weather, last_scan, today):
    items = []
    if last_scan and last_scan["severity"] not in (None, "healthy"):
        wait = {"mild": 5, "moderate": 3, "critical": 2}[last_scan["severity"]]
        due = last_scan["date"] + timedelta(days=wait)
        items.append(_item("protection", "follow_up", due <= today, issue=last_scan["issue"],
                           severity=last_scan["severity"], date=max(due, today).isoformat()))
    elif stage not in ("not_sown", "harvest") and (last_scan is None or (today - last_scan["date"]).days >= 7):
        items.append(_item("protection", "take_photo"))
    if weather:
        ahead = [d for d in weather["days"] if today.isoformat() <= d["date"] <= (today + timedelta(days=4)).isoformat()]
        if ahead:
            tmax, tmin = max(d["tmax"] for d in ahead), min(d["tmin"] for d in ahead)
            humid = [d for d in ahead if d["humidity"] >= 80 and 15 <= (d["tmax"] + d["tmin"]) / 2 <= 30]
            if len(humid) >= 2 and stage in ("vegetative", "flowering", "maturity", "bulking", "establishing", "bearing"):
                items.append(_item("protection", "fungal_risk", issue=FUNGAL.get(crop, "leaf_spot")))
            if tmax >= 35 and sum(d["humidity"] for d in ahead) / len(ahead) < 50:
                items.append(_item("protection", "hot_dry_pests"))
            if max(d["rain"] for d in ahead) >= 50:
                items.append(_item("protection", "heavy_rain", True, rain=_round(max(d["rain"] for d in ahead))))
            if tmax >= 40:
                items.append(_item("protection", "heat", True, temp=_round(tmax)))
            if tmin <= 4:
                items.append(_item("protection", "frost", True, temp=_round(tmin)))
    return items


def build_advice(*, crop, sowing, today, water, soil_type, area_acres, soil, weather, last_scan, last_irrigated=None):
    st = stage_of(crop, sowing, today)
    items = []
    if st["stage"] != "not_sown":
        items.append(irrigation(crop, st["stage"], water, soil_type, area_acres, weather, today, last_irrigated, sowing))
    items.append(fertilizer(crop, st["stage"], soil, area_acres, weather, today))
    items += protection(crop, st["stage"], weather, last_scan, today)
    if st["stage"] == "harvest":
        items.insert(0, _item("harvest", "harvest_ready", True))
    forecast = [d for d in weather["days"] if d["date"] >= today.isoformat()] if weather else None
    return {"date": today.isoformat(), "stage": st, "items": items, "forecast": forecast,
            "forecast_age_hours": weather.get("age_hours") if weather else None}
