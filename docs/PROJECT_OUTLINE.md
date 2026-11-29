# EcoTracker 2.0 — Project Outline

AI-assisted wildlife identification, sighting records and conservation monitoring platform.

## 1. Problem statement

Field researchers, park rangers and citizen scientists photograph wildlife every day, but
those photos rarely become structured, searchable data. Identifying the species, checking
its conservation status, recording where it was seen and noticing when a threatened species
appears are all manual steps. EcoTracker automates that chain and turns each photo into a
geotagged, verifiable sighting record that feeds live biodiversity analytics.

## 2. Objectives

1. Identify the animal in a photo with a vision-language model and return structured data.
2. Match the species against the IUCN Red List dataset, tolerating naming variations.
3. Store every sighting persistently with image, location, observer and time.
4. Raise alerts automatically when threatened species are sighted.
5. Provide analytics: biodiversity indices, trends, maps and threatened-species share.
6. Expose everything through a documented REST API so other tools can integrate.
7. Ship as a tested, containerised, reproducible project.

## 3. Feature list

| Area | Version 1 (before) | Version 2 (now) |
|---|---|---|
| Identification | Free-text Gemini reply parsed line by line | Gemini structured JSON output validated by Pydantic, with alternatives, taxonomy, habitat, diet, threats and individual count |
| Input | Single upload | Upload, live camera capture, and batch upload of many images |
| Location | Manual lat/long only | Automatic GPS extraction from photo EXIF, manual entry, or none |
| Conservation lookup | Exact name match only | Exact, binomial (subspecies to species), fuzzy match, then AI estimate as a labelled fallback |
| Storage | Plain text log | SQLite database through SQLAlchemy 2 ORM (Postgres-ready), images saved to disk |
| Efficiency | Every request calls the API | SHA-256 result cache avoids repeat API calls; perceptual hash flags duplicate photos |
| Records | None | Sightings browser with search, filters, verification, correction, deletion |
| Analytics | None | Dashboard with KPIs, Shannon and Simpson diversity, species richness, trends, status mix, top species, sightings map |
| Alerts | On-screen banner only | Persistent alert feed with severity levels, acknowledgement, and optional Slack or Discord webhook |
| Reference data | Hidden CSV | Species explorer for the IUCN dataset with filters and charts |
| Export | None | CSV, GeoJSON (for GIS tools like QGIS) and a printable HTML report |
| API | None | FastAPI REST API with OpenAPI docs and optional token authentication |
| Offline/demo | Requires API key | Demo detector so the full app runs without a key |
| Config | Key typed every time | `.env` based settings, key optional in the UI |
| Logging | Custom text writer | Python `logging` with rotating log files, viewable in the app |
| Quality | No tests | Pytest suite, Ruff linting, GitHub Actions CI |
| Deployment | Manual | Dockerfile and docker-compose running the UI and API together |

## 4. Technology stack

| Layer | Technology |
|---|---|
| Language | Python 3.11+ |
| AI model | Google Gemini via `google-genai`, structured output with JSON schema |
| Data validation | Pydantic v2 |
| Database | SQLAlchemy 2 ORM on SQLite (switch `DATABASE_URL` for PostgreSQL) |
| Web UI | Streamlit multipage app (`st.navigation`) |
| Charts and maps | Plotly, PyDeck |
| REST API | FastAPI and Uvicorn |
| Image processing | Pillow (validation, EXIF, orientation, thumbnails, perceptual hashing) |
| HTTP client | httpx (webhook alerts) |
| Testing and quality | Pytest, Ruff, GitHub Actions |
| Deployment | Docker, docker-compose |

## 5. Architecture

```
            ┌──────────────────────┐      ┌────────────────────────┐
            │  Streamlit UI (app/) │      │  FastAPI REST (api/)   │
            └──────────┬───────────┘      └───────────┬────────────┘
                       │                              │
                       └──────────────┬───────────────┘
                                      ▼
                     ┌──────────────────────────────────┐
                     │ EcoTrackerService (pipeline.py)  │
                     └──┬───────┬────────┬────────┬─────┘
                        │       │        │        │
         ┌──────────────┘       │        │        └──────────────┐
         ▼                      ▼        ▼                       ▼
  detection/            conservation.py  imaging.py, geo.py   alerts.py
  Gemini | Demo         IUCN registry    hashing, EXIF GPS    policy + webhook
         │                      │                                │
         ▼                      ▼                                ▼
   Gemini API          data/iucn_red_list.csv          Slack / Discord
                                      │
                                      ▼
                     ┌──────────────────────────────────┐
                     │ repository.py + models.py (ORM)  │
                     │ SQLite: sightings, alerts, cache │
                     └──────────────────────────────────┘
```

Both front ends share one service layer, so every feature works identically in the UI and API.

### Identification pipeline

1. Validate the image (format, size, decodability) and fix its orientation.
2. Compute a SHA-256 digest for caching and a perceptual hash for duplicate detection.
3. Read EXIF GPS coordinates and capture time when present.
4. Return a cached identification if this exact image was seen before; otherwise call the detector.
5. Match the species in the IUCN registry with progressively looser strategies.
6. Save the image and the sighting record.
7. Evaluate the alert policy and notify the webhook for threatened species.

## 6. Module map

```
ecotracker/
  config.py          settings from environment / .env
  logging_setup.py   rotating file logging
  schemas.py         Pydantic models shared by UI, API and detector
  iucn.py            IUCN status enum, severity, colours
  db.py, models.py   SQLAlchemy engine and ORM tables
  repository.py      queries: sightings, alerts, cache, stats
  detection/         detector interface, Gemini detector, demo detector
  conservation.py    IUCN registry with multi-strategy matching
  imaging.py         validation, hashing, thumbnails, EXIF time
  geo.py             coordinate validation, EXIF GPS, distance
  analytics.py       biodiversity indices and aggregates
  alerts.py          alert policy and webhook notifier
  exporters.py       CSV, GeoJSON, HTML report
  pipeline.py        EcoTrackerService orchestrating everything
api/main.py          FastAPI application
app/                 Streamlit pages and shared UI helpers
tests/               pytest suite
```

## 7. Database design

| Table | Key columns |
|---|---|
| `sightings` | id, observed_at, created_at, common_name, scientific_name, taxonomic_class, confidence, individual_count, status, status_code, population, match_type, latitude, longitude, location_source, observer, notes, image_path, image_sha256, image_dhash, duplicate_of_id, verified, detector, details (JSON) |
| `alerts` | id, sighting_id, created_at, level, message, acknowledged, delivered |
| `identification_cache` | sha256, detector, payload (JSON), created_at |

## 8. REST API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Liveness and configuration summary |
| POST | `/api/v1/identify` | Upload an image and create a sighting |
| GET | `/api/v1/sightings` | List with search, status, class, verified filters and paging |
| GET / PATCH / DELETE | `/api/v1/sightings/{id}` | Read, correct or verify, delete |
| GET | `/api/v1/sightings/export/geojson` | GeoJSON feature collection |
| GET | `/api/v1/stats` | Dashboard statistics and biodiversity indices |
| GET | `/api/v1/species` | Search the IUCN dataset |
| GET | `/api/v1/alerts` | Alert feed |
| POST | `/api/v1/alerts/{id}/ack` | Acknowledge an alert |

Interactive docs are served at `/docs`.

## 9. Testing strategy

- Unit tests for matching, geo, imaging, analytics and response parsing.
- Pipeline tests using the demo detector and a temporary database.
- API tests through FastAPI's `TestClient`.
- No test calls the real Gemini API, so CI needs no secrets.

## 10. Roadmap

| Phase | Scope | Status |
|---|---|---|
| 1 | Core pipeline, structured AI output, database, fuzzy IUCN matching | Done |
| 2 | Multipage UI, batch and camera input, sightings browser, dashboard, explorer | Done |
| 3 | Alerts with webhooks, exports, REST API | Done |
| 4 | Tests, CI, Docker | Done |
| 5 | User accounts and roles (observer, reviewer, admin) | Planned |
| 6 | Offline on-device model (e.g. a fine-tuned EfficientNet or BioCLIP) as a second detector | Planned |
| 7 | Live IUCN Red List API sync instead of a static CSV | Planned |
| 8 | PostgreSQL with PostGIS for spatial queries and habitat range checks | Planned |
| 9 | Mobile-friendly PWA and offline sighting queue | Planned |
| 10 | Camera-trap video ingestion and frame sampling | Planned |

## 11. Limitations

- AI identifications can be wrong; the verification workflow exists so humans confirm records.
- The bundled IUCN dataset is a static subset and may be out of date.
- AI-estimated statuses are labelled as estimates and never presented as official data.
