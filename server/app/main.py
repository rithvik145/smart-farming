import hashlib
import hmac
import io
import logging
import os
import threading
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta
from typing import Literal
from uuid import UUID

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from PIL import Image, ImageOps
from pydantic import AwareDatetime, BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from . import weather, worker
from .advisory import build_advice
from .agronomy import CROPS, treatment_for
from .db import Advisory, Base, Cycle, Farmer, Plot, Scan, Session, Soil, engine, now
from .recommend import recommend

logging.basicConfig(level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)  # its INFO lines contain plot coordinates
MAX_UPLOAD = 8 * 1024 * 1024


@asynccontextmanager
async def lifespan(_):
    worker.UPLOADS.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(engine)
    stop = threading.Event()
    if os.environ.get("RUN_WORKER", "1") == "1":
        worker.start(stop)
    yield
    stop.set()


app = FastAPI(title="Smart Farming API", lifespan=lifespan)
if os.environ.get("CORS_ORIGINS"):  # only needed to run the app in a browser
    app.add_middleware(CORSMiddleware, allow_origins=os.environ["CORS_ORIGINS"].split(","),
                       allow_methods=["*"], allow_headers=["*"])


@app.exception_handler(IntegrityError)
async def conflict(_, __):
    from fastapi.responses import JSONResponse
    return JSONResponse({"detail": "conflict, retry"}, status_code=409)


def get_db():
    with Session() as db:
        yield db


def _digest(secret):
    return hashlib.sha256(secret.encode()).hexdigest()


def current(authorization: str = Header(""), db=Depends(get_db)):
    farmer_id, _, secret = authorization.removeprefix("Bearer ").partition(".")
    farmer = db.get(Farmer, farmer_id) if secret else None
    if not farmer or not hmac.compare_digest(farmer.secret_hash, _digest(secret)):
        raise HTTPException(401, "unknown device")
    return farmer


def owned(db, model, id_, farmer):
    row = db.get(model, str(id_))
    if row is None or row.farmer_id != farmer.id:
        raise HTTPException(404, "not found")
    return row


def slot(db, model, id_, farmer):
    """The farmer's existing row, or None if the id is free."""
    row = db.get(model, str(id_))
    if row is not None and row.farmer_id != farmer.id:
        raise HTTPException(404, "not found")
    return row


# ---------- inputs ----------
class FarmerIn(BaseModel):
    id: UUID
    secret: str = Field(min_length=32, max_length=128)
    name: str = Field(min_length=1, max_length=80)
    phone: str | None = Field(None, max_length=20)
    language: Literal["en", "hi", "te", "ta"] = "en"


class PlotIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    area_acres: float = Field(gt=0, le=1000)
    soil_type: Literal["sandy", "loamy", "clay", "black", "red", "unknown"] = "unknown"
    water: Literal["rainfed", "borewell", "canal", "drip"]
    season: Literal["kharif", "rabi", "zaid"]


class SoilValues(BaseModel):
    ph: float | None = Field(None, ge=3, le=11)
    n: float | None = Field(None, ge=0, le=1500)
    p: float | None = Field(None, ge=0, le=300)
    k: float | None = Field(None, ge=0, le=2000)
    oc: float | None = Field(None, ge=0, le=10)
    ec: float | None = Field(None, ge=0, le=20)
    zn: float | None = Field(None, ge=0, le=50)
    fe: float | None = Field(None, ge=0, le=500)
    s: float | None = Field(None, ge=0, le=500)
    b: float | None = Field(None, ge=0, le=20)


class SoilIn(BaseModel):
    plot_id: UUID
    source: Literal["manual", "card", "photo"]
    values: SoilValues
    created_at: AwareDatetime


class CycleIn(BaseModel):
    plot_id: UUID
    crop: str
    sowing_date: date
    last_irrigated: date | None = None
    active: bool = True


# ---------- outputs ----------
def plot_out(p):
    return {k: getattr(p, k) for k in ("id", "name", "lat", "lon", "area_acres", "soil_type", "water", "season")}


def soil_out(s):
    return {k: getattr(s, k) for k in ("id", "plot_id", "source", "values", "visual", "confirmed", "status", "error", "created_at")}


def cycle_out(c):
    return {k: getattr(c, k) for k in ("id", "plot_id", "crop", "sowing_date", "last_irrigated", "active")}


def scan_out(s, crop):
    out = {k: getattr(s, k) for k in ("id", "cycle_id", "taken_at", "status", "error", "result")}
    if s.result:
        out["treatment"] = treatment_for(s.result["issue"], crop, s.result["severity"], s.result["confidence"])
    return out


def store_image(upload, id_):
    data = upload.file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "photo too large")
    try:
        img = Image.open(io.BytesIO(data))
        if img.width * img.height > 50_000_000:
            raise ValueError("too many pixels")
        img = ImageOps.exif_transpose(img).convert("RGB")
    except Exception:
        raise HTTPException(422, "not a photo")
    img.thumbnail((1568, 1568))
    name = f"{id_}.jpg"
    img.save(worker.UPLOADS / name, "JPEG", quality=85)  # re-encoding also drops EXIF location
    return name


# ---------- routes ----------
@app.get("/v1/health")
def health():
    return {"ok": True, "ai": worker.ai_state["status"]}


@app.put("/v1/farmer")
def put_farmer(body: FarmerIn, db=Depends(get_db)):
    f = db.get(Farmer, str(body.id))
    if f is None:
        f = Farmer(id=str(body.id), secret_hash=_digest(body.secret))
        db.add(f)
    elif not hmac.compare_digest(f.secret_hash, _digest(body.secret)):
        raise HTTPException(401, "unknown device")
    f.name, f.phone, f.language = body.name, body.phone, body.language
    db.commit()
    return {"id": f.id}


@app.put("/v1/plots/{id}")
def put_plot(id: UUID, body: PlotIn, farmer=Depends(current), db=Depends(get_db)):
    p = slot(db, Plot, id, farmer)
    if p is None:
        p = Plot(id=str(id), farmer_id=farmer.id)
        db.add(p)
    for k, v in body.model_dump().items():
        setattr(p, k, v)
    db.commit()
    return plot_out(p)


@app.put("/v1/soil/{id}")
def put_soil(id: UUID, body: SoilIn, farmer=Depends(current), db=Depends(get_db)):
    """Values typed or checked by the farmer. This is what makes a report usable."""
    owned(db, Plot, body.plot_id, farmer)
    s = slot(db, Soil, id, farmer)
    if s is None:
        s = Soil(id=str(id), farmer_id=farmer.id, created_at=body.created_at)
        db.add(s)
    s.plot_id, s.source = str(body.plot_id), body.source
    s.values = body.values.model_dump(exclude_none=True)
    s.confirmed, s.status, s.error = True, "ready", None
    db.commit()
    return soil_out(s)


@app.put("/v1/soil/{id}/image")
def put_soil_image(id: UUID, plot_id: UUID = Form(), source: Literal["card", "photo"] = Form(),
                   created_at: AwareDatetime = Form(), image: UploadFile = File(),
                   farmer=Depends(current), db=Depends(get_db)):
    owned(db, Plot, plot_id, farmer)
    s = slot(db, Soil, id, farmer)
    if s is None:  # a repeat upload changes nothing
        s = Soil(id=str(id), farmer_id=farmer.id, plot_id=str(plot_id), source=source, created_at=created_at,
                 image=store_image(image, id), status="queued", values={})
        db.add(s)
        db.commit()
    return soil_out(s)


def latest_soil(db, plot_id):
    return db.scalars(select(Soil).where(Soil.plot_id == plot_id, Soil.confirmed)
                      .order_by(Soil.created_at.desc()).limit(1)).first()


def soil_type_of(db, plot):
    if plot.soil_type != "unknown":
        return plot.soil_type
    seen = db.scalars(select(Soil).where(Soil.plot_id == plot.id, Soil.source == "photo", Soil.status == "ready")
                      .order_by(Soil.created_at.desc()).limit(1)).first()
    return seen.visual["texture"] if seen and seen.visual and seen.visual["confidence"] >= 60 else "unknown"


@app.get("/v1/plots/{id}/recommendations")
def get_recommendations(id: UUID, farmer=Depends(current), db=Depends(get_db)):
    p = owned(db, Plot, id, farmer)
    s = latest_soil(db, p.id)
    climate = weather.get_climate(db, p.lat, p.lon)
    out = recommend(s.values if s else {}, climate, p.season, p.water, soil_type_of(db, p))
    return {**out, "climate": climate, "soil_id": s.id if s else None}


@app.put("/v1/cycles/{id}")
def put_cycle(id: UUID, body: CycleIn, farmer=Depends(current), db=Depends(get_db)):
    owned(db, Plot, body.plot_id, farmer)
    if body.crop not in CROPS:
        raise HTTPException(422, "unknown crop")
    if not date(2020, 1, 1) <= body.sowing_date <= weather.today_local() + timedelta(days=120):
        raise HTTPException(422, "sowing date out of range")
    c = slot(db, Cycle, id, farmer)
    if c is None:
        c = Cycle(id=str(id), farmer_id=farmer.id)
        db.add(c)
    for k, v in body.model_dump().items():
        setattr(c, k, str(v) if k == "plot_id" else v)
    db.commit()
    return cycle_out(c)


@app.put("/v1/scans/{id}")
def put_scan(id: UUID, cycle_id: UUID = Form(), taken_at: AwareDatetime = Form(), image: UploadFile = File(),
             farmer=Depends(current), db=Depends(get_db)):
    c = owned(db, Cycle, cycle_id, farmer)
    s = slot(db, Scan, id, farmer)
    if s is None:
        s = Scan(id=str(id), farmer_id=farmer.id, cycle_id=c.id, taken_at=min(taken_at, now()),
                 image=store_image(image, id), status="queued")
        db.add(s)
        db.commit()
    return scan_out(s, c.crop)


@app.get("/v1/cycles/{id}/advice")
def get_advice(id: UUID, farmer=Depends(current), db=Depends(get_db)):
    c = owned(db, Cycle, id, farmer)
    p = db.get(Plot, c.plot_id)
    s = latest_soil(db, p.id)
    last = next((x for x in db.scalars(select(Scan).where(Scan.cycle_id == c.id, Scan.status == "ready")
                                       .order_by(Scan.taken_at.desc()).limit(10)) if x.result["issue"] != "unclear"), None)
    today = weather.today_local()
    out = build_advice(
        crop=c.crop, sowing=c.sowing_date, today=today, water=p.water, soil_type=soil_type_of(db, p),
        area_acres=p.area_acres, soil=s.values if s else None, weather=weather.get_forecast(db, p.lat, p.lon),
        last_irrigated=c.last_irrigated,
        last_scan={"date": last.taken_at.astimezone(weather.IST).date(), "issue": last.result["issue"],
                   "severity": last.result["severity"]} if last else None)
    row = db.scalars(select(Advisory).where(Advisory.cycle_id == c.id, Advisory.day == today)).first()
    if row is None:
        db.add(Advisory(cycle_id=c.id, day=today, payload=out))
    else:
        row.payload = out
    db.commit()
    return out


@app.get("/v1/sync")
def sync(farmer=Depends(current), db=Depends(get_db)):
    """Everything the phone caches for offline use, except advice and rankings."""
    def rows(model):
        return db.scalars(select(model).where(model.farmer_id == farmer.id)).all()
    cycles = rows(Cycle)
    crops = {c.id: c.crop for c in cycles}
    return {"plots": [plot_out(p) for p in rows(Plot)], "soil": [soil_out(s) for s in rows(Soil)],
            "cycles": [cycle_out(c) for c in cycles], "scans": [scan_out(s, crops[s.cycle_id]) for s in rows(Scan)],
            "ai": worker.ai_state["status"], "server_time": datetime.now(weather.IST)}
