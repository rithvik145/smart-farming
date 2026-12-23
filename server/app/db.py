import os
from datetime import date, datetime, timezone

from sqlalchemy import JSON, Date, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql+psycopg://farm@localhost:54329/farm")
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
Session = sessionmaker(engine, expire_on_commit=False)


def now():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    type_annotation_map = {dict: JSON, datetime: DateTime(timezone=True)}


class Farmer(Base):
    __tablename__ = "farmers"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    secret_hash: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(80))
    phone: Mapped[str | None] = mapped_column(String(20))  # not verified: never used to unlock data
    language: Mapped[str] = mapped_column(String(5), default="en")
    created_at: Mapped[datetime] = mapped_column(default=now)


class Plot(Base):
    __tablename__ = "plots"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    farmer_id: Mapped[str] = mapped_column(ForeignKey("farmers.id"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    area_acres: Mapped[float] = mapped_column(Float)
    soil_type: Mapped[str] = mapped_column(String(12), default="unknown")
    water: Mapped[str] = mapped_column(String(12))
    season: Mapped[str] = mapped_column(String(12))
    created_at: Mapped[datetime] = mapped_column(default=now)


class Job:
    """Columns shared by records whose photo the worker must analyse."""
    status: Mapped[str] = mapped_column(String(12), index=True, default="ready")  # queued|working|ready|failed
    error: Mapped[str | None] = mapped_column(String(40))
    image: Mapped[str | None] = mapped_column(String(80))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    try_after: Mapped[datetime] = mapped_column(default=now)


class Soil(Job, Base):
    __tablename__ = "soil_reports"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    farmer_id: Mapped[str] = mapped_column(ForeignKey("farmers.id"), index=True)
    plot_id: Mapped[str] = mapped_column(ForeignKey("plots.id"), index=True)
    source: Mapped[str] = mapped_column(String(8))  # manual|card|photo
    values: Mapped[dict] = mapped_column(default=dict)
    visual: Mapped[dict | None]
    confirmed: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(default=now)


class Cycle(Base):
    __tablename__ = "crop_cycles"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    farmer_id: Mapped[str] = mapped_column(ForeignKey("farmers.id"), index=True)
    plot_id: Mapped[str] = mapped_column(ForeignKey("plots.id"), index=True)
    crop: Mapped[str] = mapped_column(String(20))
    sowing_date: Mapped[date] = mapped_column(Date)
    last_irrigated: Mapped[date | None] = mapped_column(Date)
    active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(default=now)


class Scan(Job, Base):
    __tablename__ = "scans"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    farmer_id: Mapped[str] = mapped_column(ForeignKey("farmers.id"), index=True)
    cycle_id: Mapped[str] = mapped_column(ForeignKey("crop_cycles.id"), index=True)
    taken_at: Mapped[datetime]
    result: Mapped[dict | None]


class Advisory(Base):
    __tablename__ = "advisories"
    __table_args__ = (UniqueConstraint("cycle_id", "day"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    cycle_id: Mapped[str] = mapped_column(ForeignKey("crop_cycles.id"))
    day: Mapped[date] = mapped_column(Date)
    payload: Mapped[dict]


class WeatherCache(Base):
    __tablename__ = "weather_cache"
    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    payload: Mapped[dict]
    fetched_at: Mapped[datetime] = mapped_column(default=now)
