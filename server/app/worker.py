"""Background thread that analyses queued photos."""
import logging
import os
import threading
from datetime import timedelta
from pathlib import Path

from sqlalchemy import select

from . import vision
from .db import Cycle, Farmer, Scan, Session, Soil, now
from .weather import IST

log = logging.getLogger("worker")
UPLOADS = Path(os.environ.get("UPLOAD_DIR", "uploads"))
MAX_ATTEMPTS = 8
STALE = timedelta(minutes=10)
ai_state = {"status": "unknown"}  # unknown | ok | not_configured


def _claim(db, model):
    row = db.scalars(select(model).where(model.status.in_(("queued", "working")), model.try_after <= now())
                     .order_by(model.try_after).limit(1).with_for_update(skip_locked=True)).first()
    if row:
        row.status, row.try_after = "working", now() + STALE  # a crashed worker's job comes back after STALE
        row.attempts += 1
        db.commit()
    return row


def _previous(db, scan):
    rows = db.scalars(select(Scan).where(Scan.cycle_id == scan.cycle_id, Scan.id != scan.id, Scan.status == "ready",
                                         Scan.taken_at < scan.taken_at).order_by(Scan.taken_at.desc()).limit(6)).all()
    usable = [s for s in rows if s.result and s.result["issue"] != "unclear" and (UPLOADS / s.image).exists()][:2]
    return [{"jpeg": (UPLOADS / s.image).read_bytes(), "days_ago": (scan.taken_at - s.taken_at).days,
             "issue": s.result["issue"], "severity": s.result["severity"]} for s in reversed(usable)]


def _older_scan_pending(db, scan):
    return db.scalars(select(Scan.id).where(Scan.cycle_id == scan.cycle_id, Scan.taken_at < scan.taken_at,
                                            Scan.status.in_(("queued", "working"))).limit(1)).first()


def _analyse(db, row):
    jpeg = (UPLOADS / row.image).read_bytes()
    if isinstance(row, Scan):
        cycle = db.get(Cycle, row.cycle_id)
        lang = db.get(Farmer, row.farmer_id).language
        age = (row.taken_at.astimezone(IST).date() - cycle.sowing_date).days
        row.result = vision.analyse_scan(jpeg, cycle.crop, age, _previous(db, row), lang)
    elif row.source == "card":
        row.values = vision.read_soil_card(jpeg)
    else:
        row.visual = vision.assess_soil_photo(jpeg)


def step():
    """Handle at most one job of each kind. Returns True if anything was finished."""
    done = False
    for model in (Soil, Scan):
        with Session() as db:
            row = _claim(db, model)
            if row is None:
                continue
            if model is Scan and _older_scan_pending(db, row):
                # Photos synced together must be read in order, or the trend is wrong.
                row.status, row.attempts, row.try_after = "queued", row.attempts - 1, now() + timedelta(seconds=5)
                db.commit()
                continue
            try:
                _analyse(db, row)
                row.status, row.error = "ready", None
                ai_state["status"] = "ok"
                done = True
            except vision.NotConfigured:
                ai_state["status"] = "not_configured"
                row.status, row.attempts, row.try_after = "queued", 0, now() + timedelta(seconds=30)
            except vision.Rejected as e:
                row.status, row.error = "failed", str(e)
            except Exception as e:
                log.warning("analysis of %s failed: %s", row.id, e if isinstance(e, vision.Retry) else repr(e))
                if row.attempts >= MAX_ATTEMPTS:
                    row.status, row.error = "failed", "ai_unavailable"
                else:
                    row.status = "queued"
                    row.try_after = now() + timedelta(seconds=min(900, 15 * 2 ** row.attempts))
            db.commit()
    return done


def start(stop: threading.Event):
    def loop():
        while not stop.is_set():
            try:
                if step():
                    continue
            except Exception:
                log.exception("worker step failed")
            stop.wait(2)
    t = threading.Thread(target=loop, daemon=True)
    t.start()
    return t
