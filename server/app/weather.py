"""Open-Meteo forecast and recent-years climate, cached per ~1 km cell."""
import logging
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import httpx

from .db import WeatherCache, now

log = logging.getLogger("weather")
IST = ZoneInfo("Asia/Kolkata")
FORECAST = "https://api.open-meteo.com/v1/forecast"
ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
FORECAST_FRESH, FORECAST_USABLE = timedelta(hours=3), timedelta(hours=48)


def today_local():
    return datetime.now(IST).date()


def _get(url, params):
    r = httpx.get(url, params=params, timeout=15)
    r.raise_for_status()
    return r.json()["daily"]


def fetch_forecast(lat, lon):
    d = _get(FORECAST, {
        "latitude": lat, "longitude": lon, "timezone": "Asia/Kolkata", "past_days": 14, "forecast_days": 7,
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,relative_humidity_2m_mean,et0_fao_evapotranspiration"})
    rows = zip(d["time"], d["temperature_2m_max"], d["temperature_2m_min"], d["precipitation_sum"],
               d["relative_humidity_2m_mean"], d["et0_fao_evapotranspiration"])
    days = [{"date": t, "tmax": a, "tmin": b, "rain": r, "humidity": h, "et0": e}
            for t, a, b, r, h, e in rows if None not in (a, b, r, h, e)]
    if not days:
        raise ValueError("empty forecast")
    return {"days": days}


def fetch_climate(lat, lon, start):
    """The coming 120 days and the whole year, averaged over the last three years."""
    temps, rains, year_t, year_r = [], [], [], []
    for back in (1, 2, 3):
        s = start - timedelta(days=365 * back)
        d = _get(ARCHIVE, {"latitude": lat, "longitude": lon, "timezone": "Asia/Kolkata",
                           "start_date": s.isoformat(), "end_date": (s + timedelta(days=364)).isoformat(),
                           "daily": "temperature_2m_mean,precipitation_sum"})
        t, r = d["temperature_2m_mean"], d["precipitation_sum"]
        temps += [x for x in t[:120] if x is not None]
        year_t += [x for x in t if x is not None]
        rains.append(sum(x for x in r[:120] if x is not None))
        year_r.append(sum(x for x in r if x is not None))
    return {"mean_temp": round(sum(temps) / len(temps), 1), "rain_mm": round(sum(rains) / len(rains)),
            "year_temp": round(sum(year_t) / len(year_t), 1), "year_rain": round(sum(year_r) / len(year_r))}


def _cached(db, key, fresh, usable, fetch):
    row = db.get(WeatherCache, key)
    age = now() - row.fetched_at if row else None
    if row and age < fresh:
        return row.payload, age
    try:
        payload = fetch()
    except Exception as e:  # network, HTTP or malformed reply: fall back to what we have
        log.warning("weather fetch failed: %s", type(e).__name__)
        return (row.payload, age) if row and age < usable else (None, None)
    db.merge(WeatherCache(key=key, payload=payload, fetched_at=now()))
    db.commit()
    return payload, timedelta(0)


def get_forecast(db, lat, lon):
    lat, lon = round(lat, 2), round(lon, 2)
    data, age = _cached(db, f"f:{lat}:{lon}", FORECAST_FRESH, FORECAST_USABLE, lambda: fetch_forecast(lat, lon))
    return {**data, "age_hours": round(age.total_seconds() / 3600)} if data else None


def get_climate(db, lat, lon):
    lat, lon, start = round(lat, 1), round(lon, 1), today_local().replace(day=1)
    data, _ = _cached(db, f"c2:{lat}:{lon}:{start}", timedelta(days=40), timedelta(days=90),
                      lambda: fetch_climate(lat, lon, start))
    return data
