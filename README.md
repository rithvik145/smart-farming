# Smart Farming Assistant

## Install on an Android phone

### [Download the app (APK)](https://github.com/rithvik145/smart-farming/releases/latest/download/SmartFarming-demo.apk)

1. Open this page on the phone and tap the link above.
2. Open the downloaded file and tap **Install**.
3. If Android asks, allow your browser to install apps, then go back and tap **Install** again. Play Protect may warn about an unknown developer, because the app is not on the Play Store.

Needs Android 8 or newer. This is the demo version: it works without a server, and its photo result is a labelled sample, not a real diagnosis.

![How the app works](docs/app-flowchart.png)

## About

Flutter app + FastAPI server: soil test -> crop choice -> photo health checks -> stage-wise advice, offline first, in English, Hindi, Telugu and Tamil.

## Before real farmers use it
- `server/app/agronomy.py` (crop needs, fertiliser and spray doses) is a draft. **An agronomist must check it**, including current Indian pesticide approvals.
- Hindi, Telugu and Tamil texts in `app/lib/core/strings.dart` need review by native speakers.
- Phone numbers are not verified (no SMS service). Data belongs to the device; reinstalling the app starts afresh.
- Photo diagnosis accuracy has not been measured on real field photos.

## Run the server
Needs PostgreSQL tools and [uv](https://docs.astral.sh/uv/).
```bash
cd server
uv sync
./dev-db.sh start
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000
```
Photo analysis uses Claude. Sign in before starting the server:
```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```
Without it everything else works and photos wait in the queue.

| Variable | Default |
|---|---|
| `DATABASE_URL` | `postgresql+psycopg://farm@localhost:54329/farm` |
| `UPLOAD_DIR` | `uploads` |
| `VISION_MODEL` | `claude-opus-5-6` |
| `CORS_ORIGINS` | unset; only for running the app in a browser |

## Run the app
```bash
cd app
flutter run --dart-define=API_URL=http://YOUR-COMPUTER-IP:8000
```
The address can also be changed in the app: Settings -> Server address. Debug builds allow plain HTTP; release builds need an HTTPS server and your own signing key.

## Tests
```bash
cd server && ./dev-db.sh start && uv run pytest
cd app && flutter test
```

## Outside services
Open-Meteo gets rounded plot coordinates (its free tier is for non-commercial use). OpenStreetMap serves map tiles. Claude receives the photos; Opus 5.6 requires 30-day data retention.

## Crops

`server/app/crops.py` holds 115 crops in 11 groups. The figures are drafts from general knowledge: an agronomist must check them before real farmers rely on them.
After changing crops, rules or texts, run `bash demo/make_data.sh`; `server/tests/test_demo_rules.py` checks that the demo still gives the same answers as the server.
