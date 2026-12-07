# 🌿 EcoTracker 2.0

AI-assisted wildlife identification, sighting records and conservation monitoring.

Photograph an animal and EcoTracker identifies the species with LLM, checks its
IUCN Red List status, records a geotagged sighting, raises alerts for threatened species and
turns everything into biodiversity analytics. It ships as a Streamlit web app and a FastAPI
REST API that share one service layer.

## Documentation

| Guide | Read it for |
|---|---|
| [How to run](docs/HOW_TO_RUN.md) | Setup, running the app and API, Docker, tests, troubleshooting |
| [Project overview](docs/PROJECT_OVERVIEW.md) | What the project does, how it works, design decisions, resume points, interview Q&A |
| [Code guide](docs/CODE_GUIDE.md) | What every Python file does and how a request flows through the code |
| [Project outline](docs/PROJECT_OUTLINE.md) | Objectives, feature comparison, architecture and roadmap |

## Features

- **Structured AI identification.** Gemini returns validated JSON with names, confidence,
  taxonomy, habitat, diet, threats, individual count and alternative candidates.
- **Upload, camera or batch input.** Identify one photo, take a live picture, or process a
  whole camera-trap folder at once.
- **Automatic location and time.** GPS coordinates and capture time are read from photo EXIF.
- **Robust IUCN matching.** Exact, subspecies-to-species, and typo-tolerant matching, with the
  AI's own estimate as a clearly labelled fallback.
- **Sighting database.** Search, filter, verify, correct and delete records. Corrections re-run
  the conservation lookup.
- **Smart caching and duplicate detection.** Repeat photos never cost a second API call, and
  perceptual hashing flags near-duplicate images.
- **Conservation alerts.** Threatened sightings create alerts with severity levels, and can
  notify a Slack or Discord webhook.
- **Analytics dashboard.** Shannon and Simpson diversity, species richness, evenness, trends,
  status mix, top species and a sightings map.
- **Species explorer** for the bundled IUCN dataset.
- **Exports.** CSV, GeoJSON for GIS tools, and a printable HTML report.
- **REST API** with OpenAPI docs and optional token authentication.
- **Demo mode.** Runs fully without an API key, with simulated results.

## Quick start

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux
pip install -r requirements.txt

copy .env.example .env          # then add your GEMINI_API_KEY (optional)
streamlit run streamlit_app.py
```

Open http://localhost:8501. Without a key the app starts in demo mode.

Start the REST API in a second terminal:

```bash
uvicorn api.main:app --reload
```

Interactive API docs are at http://127.0.0.1:8000/docs.

### With Docker

```bash
docker compose up --build
```

The web app runs on port 8501 and the API on port 8000, sharing one data volume.

## Configuration

All settings are optional environment variables, usually placed in `.env`.

| Variable | Default | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | none | Enables real identification |
| `ECOTRACKER_GEMINI_MODEL` | `gemini-2.5-flash` | Gemini model name |
| `ECOTRACKER_DETECTOR` | `auto` | `auto`, `gemini` or `demo` |
| `ECOTRACKER_STORAGE_DIR` | `./storage` | Database, images and logs |
| `DATABASE_URL` | SQLite in storage | SQLAlchemy URL; supports local SQLite, SQLite Cloud, or PostgreSQL |
| `ECOTRACKER_ALERT_MIN_STATUS` | `VU` | Lowest IUCN category that raises an alert |
| `ECOTRACKER_ALERT_WEBHOOK_URL` | none | Slack or Discord webhook for alerts |
| `ECOTRACKER_API_TOKEN` | none | Required `X-API-Key` value for the REST API |
| `ECOTRACKER_FUZZY_CUTOFF` | `0.85` | Name-matching strictness |
| `ECOTRACKER_DUPLICATE_DISTANCE` | `6` | Perceptual-hash bits for duplicate detection |
| `ECOTRACKER_MAX_IMAGE_MB` | `15` | Upload size limit |

For Streamlit Community Cloud, add `DATABASE_URL` under **App settings → Secrets** using
the full connection string copied from your SQLite Cloud dashboard, for example
`sqlitecloud://<host>:8860/<database>.sqlite?apikey=<api-key>`. Do not commit the real
connection string. The app creates any missing tables at startup. Existing local records are
not copied automatically. Uploaded photos remain in local storage, so they need separate
persistent object storage if they must survive redeployments.

## REST API example

```bash
curl -X POST http://127.0.0.1:8000/api/v1/identify \
  -F "image=@tiger.jpg" -F "latitude=21.1" -F "longitude=79.0" -F "observer=Asha"

curl "http://127.0.0.1:8000/api/v1/sightings?status_code=EN&status_code=CR"
curl http://127.0.0.1:8000/api/v1/stats
```

## Project structure

```
ecotracker/          core package: config, schemas, database, detection, matching,
                     imaging, geo, analytics, alerts, exports, pipeline service
api/main.py          FastAPI application
app/                 Streamlit pages and shared UI helpers
streamlit_app.py     web app entry point and navigation
data/                IUCN Red List reference dataset
tests/               pytest suite, including page-render tests for the UI
docs/                run guide, project overview, code guide, outline
```

## Development

```bash
pip install -r requirements-dev.txt
ruff check .
pytest
```

Tests use a demo detector and fake Gemini client, so they need no API key or network.
GitHub Actions runs lint and tests on Python 3.11 to 3.13.

## Limitations

AI identifications can be wrong, which is why every sighting can be reviewed and verified.
The bundled IUCN dataset is a static subset of 167 species and may be out of date.
