# Implementation plan
Spec: docs/design.md. Execution: inline, tests with each task.

1. **Server core** - `db.py`, `models.py`, `main.py`: devices/auth, plots, soil reports, cycles, scans; PUT by client UUID; ownership checks.
2. **Rules** - `agronomy.py` (data), `recommend.py: recommend(soil, climate, season, water)`, `advisory.py: build_advice(...)`.
3. **AI + weather** - `vision.py: read_soil_card, assess_soil_photo, analyse_scan`, `weather.py: get_weather`, background worker.
4. **App data layer** - `local_db.dart`, `api.dart`, `sync.dart`, providers.
5. **App screens** - language, profile, home, plot form, soil, recommendations, cycle, scan timeline, advice; TTS; 4 languages.
6. **Verify** - server tests on PostgreSQL, Flutter tests, browser run of full flow, APK.

## Review focus
- Same record synced twice -> one row.
- Another device's record id -> 404, never overwritten.
- Weather down -> advice still returned, no false "no rain".
- Blurry/non-plant photo -> "unclear", no treatment.
- pH 0 / N 99999 -> rejected with a clear message.
