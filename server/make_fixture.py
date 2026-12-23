"""Writes app/test/fixture.json: real answers from the rules, for the app's screen test."""
import json
from datetime import date, timedelta
from pathlib import Path

from app.advisory import build_advice
from app.agronomy import treatment_for
from app.recommend import recommend

today, soil = date(2026, 12, 23), {"ph": 5.2, "n": 188, "p": 8.6, "k": 164, "oc": 0.42}
climate = {"mean_temp": 25.3, "rain_mm": 21, "year_temp": 26.5, "year_rain": 850}
days = [{"date": (today + timedelta(days=i)).isoformat(), "tmax": 41, "tmin": 18, "rain": 0, "humidity": 85, "et0": 6} for i in range(-14, 7)]


def adv(crop, age):
    return build_advice(crop=crop, sowing=today - timedelta(days=age), today=today, water="borewell", soil_type="red", area_acres=2,
                        soil=soil, weather={"days": days, "age_hours": 1}, last_scan=None)


out = {"rec": recommend(soil, climate, "rabi", "borewell", "red"), "advice": {"tomato": adv("tomato", 45), "mango": adv("mango", 200)},
       "treatment": treatment_for("blight", "tomato", "moderate", 82)}
Path(__file__).parents[1].joinpath("app/test/fixture.json").write_text(json.dumps(out, indent=0))
