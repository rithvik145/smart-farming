import io
import json
import os
import threading
import uuid
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer

os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://farm@127.0.0.1:54329/farm_test")
os.environ["RUN_WORKER"] = "0"

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import update

from app import vision, weather, worker
from app.db import Base, Scan, Session, engine, now
from app.main import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    assert engine.url.database == "farm_test"
    monkeypatch.setattr(worker, "UPLOADS", tmp_path)
    monkeypatch.setattr(weather, "_get", lambda *a: (_ for _ in ()).throw(OSError("offline")))
    Base.metadata.drop_all(engine)
    with TestClient(app) as c:
        yield c


def uid():
    return str(uuid.uuid4())


def photo(size=(2000, 1200)):
    b = io.BytesIO()
    Image.new("RGB", size, "green").save(b, "JPEG")
    return {"image": ("x.jpg", b.getvalue(), "image/jpeg")}


class Farm:
    def __init__(self, c):
        self.c, self.id, self.secret = c, uid(), "s" * 40
        assert c.put("/v1/farmer", json={"id": self.id, "secret": self.secret, "name": "Ravi"}).status_code == 200
        self.h = {"Authorization": f"Bearer {self.id}.{self.secret}"}

    def put(self, path, **kw):
        return self.c.put("/v1" + path, headers=self.h, **kw)

    def get(self, path):
        return self.c.get("/v1" + path, headers=self.h)

    def setup(self):
        self.plot, self.cycle = uid(), uid()
        assert self.put(f"/plots/{self.plot}", json=PLOT).status_code == 200
        sown = (weather.today_local() - timedelta(days=40)).isoformat()
        assert self.put(f"/cycles/{self.cycle}", json={"plot_id": self.plot, "crop": "tomato", "sowing_date": sown}).status_code == 200
        return self

    def scan(self, days_ago=0, id=None):
        id = id or uid()
        r = self.put(f"/scans/{id}", data={"cycle_id": self.cycle, "taken_at": (now() - timedelta(days=days_ago)).isoformat()}, files=photo())
        assert r.status_code == 200, r.text
        return id


PLOT = {"name": "North", "lat": 17.4, "lon": 78.5, "area_acres": 2, "water": "borewell", "season": "rabi"}


def test_manual_soil_to_ranking_with_weather_down(client):
    f = Farm(client).setup()
    body = {"plot_id": f.plot, "source": "manual", "values": {"ph": 6.5, "n": 200, "p": 15, "k": 150}, "created_at": now().isoformat()}
    sid = uid()
    assert f.put(f"/soil/{sid}", json=body).status_code == 200
    r = f.get(f"/plots/{f.plot}/recommendations").json()
    assert len(r["crops"]) >= 3 and r["missing"] == ["climate"] and r["soil_id"] == sid
    assert "check_soil_no_forecast" in [i["code"] for i in f.get(f"/cycles/{f.cycle}/advice").json()["items"]]
    for bad in ({"ph": 0}, {"n": 99999}):
        assert f.put(f"/soil/{uid()}", json={**body, "values": bad}).status_code == 422


def test_repeat_sync_makes_one_row(client):
    f = Farm(client).setup()
    s = f.scan()
    f.scan(id=s)
    f.put(f"/plots/{f.plot}", json={**PLOT, "name": "Renamed"})
    d = f.get("/sync").json()
    assert (len(d["plots"]), len(d["scans"]), d["plots"][0]["name"]) == (1, 1, "Renamed")


def test_farmers_cannot_touch_each_other(client):
    a, b = Farm(client).setup(), Farm(client).setup()
    assert b.put(f"/plots/{a.plot}", json=PLOT).status_code == 404
    assert b.get(f"/cycles/{a.cycle}/advice").status_code == 404
    assert b.put(f"/scans/{uid()}", data={"cycle_id": a.cycle, "taken_at": now().isoformat()}, files=photo()).status_code == 404
    assert client.put("/v1/farmer", json={"id": a.id, "secret": "x" * 40, "name": "Thief"}).status_code == 401
    assert client.get("/v1/sync", headers={"Authorization": f"Bearer {a.id}."}).status_code == 401


def test_not_a_photo(client):
    f = Farm(client).setup()
    r = f.put(f"/scans/{uid()}", data={"cycle_id": f.cycle, "taken_at": now().isoformat()}, files={"image": ("x.jpg", b"hello", "image/jpeg")})
    assert r.status_code == 422


def test_no_ai_key_keeps_photo_queued(client, monkeypatch):
    f = Farm(client).setup()
    f.scan()
    monkeypatch.setattr(vision, "_ask", lambda *a: (_ for _ in ()).throw(vision.NotConfigured()))
    worker.step()
    d = f.get("/sync").json()
    assert d["scans"][0]["status"] == "queued" and d["scans"][0]["result"] is None and d["ai"] == "not_configured"


class Fake(BaseHTTPRequestHandler):
    """Stands in for the Claude API; records requests and answers in turn."""
    answers, seen = [], []

    def do_POST(self):
        self.seen.append((dict(self.headers), json.loads(self.rfile.read(int(self.headers["content-length"])))))
        a = self.answers.pop(0)
        if a == "no_credit":
            body = json.dumps({"type": "error", "error": {"type": "invalid_request_error", "message": "Your credit balance is too low"}}).encode()
            self.send_response(400)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        body = json.dumps({"id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-6",
                           "content": [{"type": "text", "text": json.dumps(a)}] if isinstance(a, dict) else [],
                           "stop_reason": "end_turn" if isinstance(a, dict) else a, "stop_sequence": None,
                           "usage": {"input_tokens": 1, "output_tokens": 1}}).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture()
def claude(monkeypatch):
    srv = HTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("ANTHROPIC_BASE_URL", f"http://127.0.0.1:{srv.server_port}")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-only")
    Fake.answers, Fake.seen = [], []
    yield Fake
    srv.shutdown()


def ans(**kw):
    return {"photo_usable": True, "issue": "blight", "severity": "mild", "confidence": 85, "trend": "first", "symptoms": "Brown spots.", **kw}


def test_scans_compare_in_order(client, claude):
    f = Farm(client).setup()
    new, old = f.scan(0), f.scan(6)   # the newer photo was uploaded first
    claude.answers += [ans(), ans(severity="critical", trend="worsening")]
    for _ in range(4):
        worker.step()
        with Session() as db:
            db.execute(update(Scan).where(Scan.status == "queued").values(try_after=now()))
            db.commit()
    scans = {s["id"]: s for s in f.get("/sync").json()["scans"]}
    assert scans[old]["result"]["trend"] == "first"
    assert scans[new]["result"]["trend"] == "worsening"
    assert scans[new]["treatment"]["chemical"]["dose"] == "2 g / L" and scans[new]["treatment"]["ask_kvk"]
    headers, second = claude.seen[1]
    assert sum(b["type"] == "image" for b in second["messages"][0]["content"]) == 2
    assert second["fallbacks"] == "default" and second["output_config"]["format"]["type"] == "json_schema"
    follow = [i for i in f.get(f"/cycles/{f.cycle}/advice").json()["items"] if i["code"] == "follow_up"]
    assert follow[0]["params"]["severity"] == "critical"


def test_refusal_fails_and_bad_schema_retries(client, claude):
    f = Farm(client).setup()
    a = f.scan(1)
    claude.answers.append("refusal")
    worker.step()
    b = f.scan(0)
    claude.answers.append("schema_enforcement_failed")
    worker.step()
    st = {s["id"]: (s["status"], s["error"]) for s in f.get("/sync").json()["scans"]}
    assert st == {a: ("failed", "ai_declined"), b: ("queued", None)}


def test_no_credit_keeps_photo_queued(client, claude):
    f = Farm(client).setup()
    f.scan()
    claude.answers.append("no_credit")
    worker.step()
    d = f.get("/sync").json()
    assert (d["scans"][0]["status"], d["ai"]) == ("queued", "not_configured")
    with Session() as db:
        assert db.get(Scan, d["scans"][0]["id"]).attempts == 0


def test_soil_card_needs_farmer_confirmation(client, claude):
    f = Farm(client).setup()
    sid = uid()
    r = f.put(f"/soil/{sid}/image", data={"plot_id": f.plot, "source": "card", "created_at": now().isoformat()}, files=photo())
    assert r.json()["status"] == "queued"
    claude.answers.append({"is_soil_report": True, "readable": True, "ph": {"value": 5.1, "unit": "ph"},
                           **{k: None for k in vision.CARD_KEYS if k != "ph"}})
    worker.step()
    s = f.get("/sync").json()["soil"][0]
    assert s["values"] == {"ph": 5.1} and not s["confirmed"]
    assert f.get(f"/plots/{f.plot}/recommendations").json()["soil_id"] is None
    f.put(f"/soil/{sid}", json={"plot_id": f.plot, "source": "card", "values": {"ph": 5.2}, "created_at": now().isoformat()})
    r = f.get(f"/plots/{f.plot}/recommendations").json()
    assert r["soil_id"] == sid and "add_lime" in r["tips"]
