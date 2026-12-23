from datetime import date, timedelta

import pytest

from app import vision
from app.advisory import build_advice, fertilizer, stage_of
from app.agronomy import CROPS, ISSUES, TREATMENTS, treatment_for
from app.recommend import recommend

T = date(2026, 7, 20)
GOOD = {"ph": 6.8, "n": 300, "p": 18, "k": 200, "oc": 0.6}
WET = {"mean_temp": 27, "rain_mm": 800}


def wx(rain=0.0, et0=5.0, humidity=60, tmax=32, tmin=24, future_rain=None):
    out = []
    for i in range(-14, 7):
        r = rain if i < 0 or future_rain is None else future_rain
        out.append({"date": (T + timedelta(days=i)).isoformat(), "rain": r, "et0": et0, "humidity": humidity, "tmax": tmax, "tmin": tmin})
    return {"days": out, "age_hours": 0}


def advice(**kw):
    base = dict(crop="maize", sowing=T - timedelta(days=30), today=T, water="borewell", soil_type="loamy",
                area_acres=2, soil=GOOD, weather=wx(), last_scan=None)
    return build_advice(**{**base, **kw})


def codes(a):
    return [i["code"] for i in a["items"]]


def test_tables_are_complete():
    assert set(TREATMENTS) == set(ISSUES)
    for t in TREATMENTS.values():
        assert set(t.get("chemical", {}).get("crops", ())) <= set(CROPS) | {"*"}


@pytest.mark.parametrize("season", ["kharif", "rabi", "zaid"])
def test_ranking_respects_season(season):
    r = recommend(GOOD, WET, season, "borewell", "loamy")["crops"]
    assert 3 <= len(r) <= 5
    assert all(season in CROPS[c["crop"]].seasons for c in r)
    assert [c["score"] for c in r] == sorted((c["score"] for c in r), reverse=True)


def test_dry_rainfed_land_never_gets_paddy_or_cane():
    r = recommend(GOOD, {"mean_temp": 28, "rain_mm": 250}, "kharif", "rainfed", "red")["crops"]
    assert not {"rice", "sugarcane"} & {c["crop"] for c in r}


def test_wet_canal_land_offers_rice():
    r = recommend({"ph": 7, "n": 250, "p": 15, "k": 200}, {"mean_temp": 29.2, "rain_mm": 840}, "kharif", "canal", "clay")["crops"]
    assert r[0]["crop"] == "rice"


def test_acid_soil_gets_lime_and_missing_data_is_reported():
    assert "add_lime" in recommend({"ph": 4.8}, WET, "kharif", "canal")["tips"]
    assert recommend({}, None, "rabi", "rainfed")["missing"] == ["soil_test", "climate"]


def test_stage_boundaries():
    assert stage_of("maize", T, T)["stage"] == "germination"
    assert stage_of("maize", T - timedelta(days=30), T)["stage"] == "vegetative"
    assert stage_of("maize", T - timedelta(days=300), T)["stage"] == "harvest"
    assert stage_of("maize", T + timedelta(days=3), T)["stage"] == "not_sown"


def test_irrigation_waits_for_forecast_rain():
    assert "irrigate_now" in codes(advice())
    assert "wait_for_rain" in codes(advice(weather=wx(future_rain=20)))
    assert "irrigate_now" not in codes(advice(last_irrigated=T - timedelta(days=1)))
    assert "rainfed_dry" in codes(advice(water="rainfed"))


def test_no_forecast_is_said_not_assumed_dry():
    a = advice(weather=None)
    assert "check_soil_no_forecast" in codes(a) and a["forecast"] is None


def test_poor_soil_gets_more_fertiliser_and_rain_holds_it():
    def urea(n):
        return fertilizer("maize", "vegetative", {**GOOD, "n": n}, 1, None, T)["params"]["urea"]
    assert urea(100) > urea(300) > urea(700)
    assert fertilizer("maize", "vegetative", GOOD, 1, wx(future_rain=15), T)["params"]["hold_for_rain"]
    # 120 kg N/ha, one third, on one acre: 120/2.471/3/0.46
    assert urea(300) == 35


def test_scan_follow_up_and_weather_alerts():
    a = advice(last_scan={"date": T - timedelta(days=4), "issue": "blight", "severity": "moderate"})
    f = next(i for i in a["items"] if i["code"] == "follow_up")
    assert f["urgent"] and f["params"]["issue"] == "blight"
    assert "fungal_risk" in codes(advice(weather=wx(humidity=90, tmax=30)))
    assert "heavy_rain" in codes(advice(weather=wx(future_rain=60)))


def test_chemical_only_for_listed_crop_and_confident_result():
    assert treatment_for("blight", "tomato", "moderate", 80)["chemical"]["name"].startswith("Mancozeb")
    for t in (treatment_for("blight", "onion", "moderate", 80), treatment_for("blight", "tomato", "moderate", 40)):
        assert t["chemical"] is None and t["ask_kvk"]
    assert treatment_for("unclear", "tomato", None, 90)["chemical"] is None


def raw(**kw):
    return {"photo_usable": True, "issue": "blight", "severity": "mild", "confidence": 80, "trend": "worsening", "symptoms": "x", **kw}


def test_scan_answers_are_made_consistent():
    r = vision.clean_scan(raw(photo_usable=False), True)
    assert (r["issue"], r["severity"], r["trend"]) == ("unclear", None, "cannot_compare")
    assert vision.clean_scan(raw(issue="healthy", severity="critical"), True)["severity"] == "healthy"
    assert vision.clean_scan(raw(confidence=400), False) == {"issue": "blight", "severity": "mild", "confidence": 100, "trend": "first", "symptoms": "x"}


def test_card_units_and_nonsense():
    c = vision.clean_card({"ph": {"value": 7.1, "unit": "ph"}, "n": {"value": 100, "unit": "mg_per_kg"},
                           "p": {"value": 99999, "unit": "kg_per_ha"}, "k": {"value": 9, "unit": "other"}, "oc": None})
    assert c == {"ph": 7.1, "n": 224.0}
    with pytest.raises(vision.Rejected):
        vision.clean_card({})
