"""The demo app carries a JavaScript copy of the rules: both must give the same answers."""
import dataclasses
import itertools
import json
import random
import shutil
import subprocess
from datetime import date, timedelta
from pathlib import Path

import pytest

from app import advisory, agronomy
from app.recommend import recommend

DEMO = Path(__file__).parents[2] / "demo" / "assets"
JS = """
const fs=require('fs'),vm=require('vm');
vm.runInThisContext(fs.readFileSync(process.argv[1]+'/data.js','utf8'));vm.runInThisContext(fs.readFileSync(process.argv[1]+'/rules.js','utf8'));
const q=JSON.parse(fs.readFileSync(0,'utf8'));
const slim=c=>[c.crop,c.score,c.good,c.weak];
console.log(JSON.stringify({crops:JSON.parse(JSON.stringify(D.CROPS)),
 rec:q.rec.map(a=>{const r=recommend(...a);return{best:r.crops.map(slim),all:r.all.map(slim).sort((a,b)=>a[0]<b[0]?-1:1),off:r.off.map(c=>c.crop).sort(),tips:r.tips,missing:r.missing}}),
 adv:q.adv.map(a=>{const r=advice(a);return{stage:r.stage.stage,items:r.items}})}))
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_demo_gives_the_same_answers():
    rnd = random.Random(7)
    soils = [{}, {"ph": 6.4, "n": 300, "p": 18, "k": 200}, {"ph": 5.1, "n": 150, "p": 8, "k": 90, "oc": 0.3}, {"ph": 8.8, "n": 600, "p": 30, "k": 400, "ec": 3}]
    climates = [None, {"mean_temp": 25.3, "rain_mm": 21, "year_temp": 26.5, "year_rain": 850},
                {"mean_temp": 29.2, "rain_mm": 840, "year_temp": 28, "year_rain": 1050},
                {"mean_temp": 9, "rain_mm": 250, "year_temp": 13, "year_rain": 1000},
                {"mean_temp": 27, "rain_mm": 2200, "year_temp": 27, "year_rain": 3000}]
    rec = list(itertools.product(soils, climates, ("kharif", "rabi", "zaid"), ("rainfed", "borewell", "canal", "drip"), ("black", "sandy", "unknown")))
    today, adv, want = date(2026, 7, 20), [], []
    for crop, c in agronomy.CROPS.items():
        for share in (-0.1, 0.05, 0.3, 0.6, 0.8, 1.2):
            wx = [{"date": (today + timedelta(days=i)).isoformat(), "tmax": rnd.randint(20, 42), "tmin": rnd.randint(2, 19), "rain": rnd.choice((0, 0, 0, 4, 30)),
                   "humidity": rnd.randint(30, 95), "et0": rnd.randint(2, 7)} for i in range(-14, 7)]
            a = dict(crop=crop, sow=(today - timedelta(days=round(share * c.days))).isoformat(), today=today.isoformat(), water=rnd.choice(("rainfed", "canal", "drip")),
                     type=rnd.choice(("red", "clay", "unknown")), acres=2, soil=rnd.choice(soils), wx=wx)
            adv.append(a)
            r = advisory.build_advice(crop=crop, sowing=date.fromisoformat(a["sow"]), today=today, water=a["water"], soil_type=a["type"], area_acres=2, soil=a["soil"],
                                weather={"days": wx}, last_irrigated=None, last_scan=None)
            want.append({"stage": r["stage"]["stage"], "items": r["items"]})
    out = subprocess.run(["node", "-e", JS, str(DEMO)], input=json.dumps({"rec": rec, "adv": adv}), capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-800:]
    got = json.loads(out.stdout)
    assert got["crops"] == json.loads(json.dumps({k: dataclasses.asdict(c) for k, c in agronomy.CROPS.items()})), "run demo/make_data.sh"
    slim = lambda c: [c["crop"], c["score"], c["good"], c["weak"]]  # noqa: E731
    for args, js in zip(rec, got["rec"]):
        r = recommend(*args)
        py = {"best": [slim(c) for c in r["crops"]], "all": sorted(slim(c) for g in r["groups"].values() for c in g),
              "off": sorted(c["crop"] for c in r["off_season"]), "tips": r["tips"], "missing": r["missing"]}
        assert js == json.loads(json.dumps(py)), args
    for a, js, py in zip(adv, got["adv"], json.loads(json.dumps(want))):
        assert js == py, a
