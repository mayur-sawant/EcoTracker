# EcoTracker Code Guide

This guide explains every Python file: what it is for, what is inside it, and how it
connects to the rest. Read it alongside the code when preparing to discuss the project.

---

## 1. Folder map

```
EcoTracker/
├── streamlit_app.py          Web app entry point: sidebar and page navigation
├── ecotracker/               Core package: all business logic, no UI code
│   ├── __init__.py           Package version
│   ├── config.py             Settings from environment variables
│   ├── logging_setup.py      Rotating log file setup and log reading
│   ├── iucn.py               IUCN category definitions
│   ├── schemas.py            Pydantic data models shared everywhere
│   ├── db.py                 Database engine and sessions
│   ├── models.py             Database tables (ORM)
│   ├── repository.py         Database queries
│   ├── imaging.py            Image validation, hashing, storage
│   ├── geo.py                Coordinates, EXIF GPS, distance
│   ├── conservation.py       IUCN dataset and species matching
│   ├── alerts.py             Alert rules and webhook sender
│   ├── analytics.py          Biodiversity indices and aggregates
│   ├── exporters.py          CSV, GeoJSON, HTML report
│   ├── pipeline.py           EcoTrackerService: ties everything together
│   └── detection/            Species identification backends
│       ├── __init__.py       Detector factory
│       ├── base.py           Detector interface
│       ├── gemini.py         Google Gemini detector
│       └── demo.py           Offline demo detector
├── api/
│   └── main.py               FastAPI REST API
├── app/                      Streamlit front end
│   ├── theme.py              Chart colours and chart styling
│   ├── ui.py                 Shared UI helpers and result rendering
│   └── pages/                One file per page
├── tests/                    pytest suite
├── data/iucn_red_list.csv    IUCN reference dataset (167 species)
└── docs/                     Documentation
```

**Dependency direction:** the UI and API import from `ecotracker`, never the other way round.
Inside `ecotracker`, `pipeline.py` sits on top and imports the other modules. Low-level
modules such as `iucn.py`, `geo.py` and `imaging.py` import almost nothing from the project.

---

## 2. Following one request through the code

What happens when a user clicks **Identify species**:

```
app/pages/identify.py      reads the photo and form fields
        │  service.identify(bytes, filename, latitude=..., observer=...)
        ▼
ecotracker/pipeline.py     EcoTrackerService.identify()
        ├─► imaging.prepare_image()          validate, orient, SHA-256, dHash
        ├─► geo.gps_from_exif()              location from the photo
        ├─► imaging.exif_datetime()          capture time from the photo
        ├─► repository.get_cached()          reuse an earlier answer?
        ├─► detector.identify()              Gemini or Demo (detection/)
        ├─► repository.put_cached()          remember the answer
        ├─► registry.lookup()                IUCN status (conservation.py)
        ├─► imaging.save_image()             photo to storage/images
        ├─► repository.find_similar()        duplicate check
        ├─► repository.add_sighting()        write the record
        └─► _maybe_alert()                   alerts.AlertPolicy + WebhookNotifier
        ▼
IdentificationResult      (schemas.py)
        ▼
app/ui.py                  render_result() draws cards, metrics, tabs and map
```

The REST endpoint `POST /api/v1/identify` in `api/main.py` calls the very same
`service.identify()` and returns the result as JSON.

---

## 3. Entry points

### `streamlit_app.py`

The file you run with `streamlit run`. It:

- sets the page title, icon and wide layout, and injects the shared CSS
- builds the sidebar: version, an optional Gemini API key box, demo-mode notice and an open
  alerts counter
- creates the service through `get_service()` and shows a clear error if startup fails
- registers the seven pages in four groups (Field, Records, Insights, System) with
  `st.navigation`, giving each a short URL such as `/dashboard`

### `api/main.py`

The FastAPI application, run with `uvicorn api.main:app`.

| Part | Role |
|---|---|
| `get_service()` | Dependency that creates the service once and keeps it on `app.state` |
| `require_token()` | Dependency that checks the `X-API-Key` header when `ECOTRACKER_API_TOKEN` is set. It uses `secrets.compare_digest` to avoid timing attacks |
| `sighting_filters()` | Turns query parameters into one filter dictionary reused by several endpoints |
| `create_app(service=None)` | App factory. Tests pass their own service, and production creates one lazily |
| Endpoints | health, identify, list, get, patch, delete, GeoJSON export, stats, species search, alerts, acknowledge |

Exceptions are mapped to HTTP codes: `ImageValidationError` gives 415, `ValueError` gives
422, `DetectionError` gives 502, and missing records give 404. CORS is enabled so a browser
front end on another domain can call the API.

---

## 4. Core package: `ecotracker/`

### `__init__.py`

Holds `__version__ = "2.0.0"`, shown in the sidebar and the API.

### `config.py`

Central configuration, following the twelve-factor rule that config lives in the environment.

- Loads `.env` with python-dotenv.
- `Settings` is a Pydantic model with every option: API key, model name, detector mode,
  storage folder, dataset path, database URL, alert threshold, webhook URL, matching
  thresholds, image size limit and API token.
- Computed properties: `images_dir`, `logs_dir`, `log_file`, `resolved_database_url` (SQLite in
  the storage folder by default) and `resolved_detector` (`auto` becomes `gemini` when a key
  exists, otherwise `demo`).
- `load_settings(**overrides)` reads environment variables, applies overrides (used by tests)
  and creates the folders.
- `get_settings()` is cached with `lru_cache`, so settings are built once per process.

### `logging_setup.py`

- `configure_logging(log_file)` attaches a `RotatingFileHandler` (2 MB per file, 5 backups)
  and a console handler to the `ecotracker` logger. It remembers which files are configured,
  so repeated calls do not duplicate log lines.
- `read_log_tail(log_file, max_lines)` returns the newest lines for the Settings & logs page.

### `iucn.py`

The IUCN Red List categories as data.

- `IUCNCategory` dataclass: code, label, severity, official colour, and whether it counts as
  threatened.
- `CATEGORIES`: EX, EW, CR, EN, VU, NT, LC, DD, NE. Severity runs from 6 for Extinct down to
  0 for Least Concern, and -1 for unassessed categories.
- `normalize_status(text)` turns "EN", "Endangered" or free text like "Least concern (stable)"
  into a category. It checks longer labels first so "Critically Endangered" is not mistaken
  for "Endangered".
- `ordered_codes()` returns codes sorted by severity for menus and charts.

### `schemas.py`

Pydantic models that define the shape of data everywhere.

| Model | Purpose |
|---|---|
| `Candidate` | An alternative species with its confidence |
| `SpeciesIdentification` | Everything a detector returns. Validators turn 92, "92%" or 0.92 into 0.92 and make the individual count safe. `is_known` says whether a real species was found |
| `ConservationInfo` | IUCN status, population, which matching strategy succeeded, and the score. `is_official` is false for AI estimates |
| `SightingOut` | A sighting as returned to the UI and API, built straight from the ORM object (`from_attributes=True`) |
| `SightingUpdate` | Fields a reviewer may change. Everything is optional, for partial updates |
| `AlertOut` | An alert as returned to clients |
| `IdentificationResult` | The full pipeline output: identification, conservation data, sighting, alert, cache flag, location, time, duplicate link and warnings |

### `db.py`

- `Base`: the SQLAlchemy declarative base all tables inherit from.
- `make_engine(url)`: creates the engine. For SQLite it allows use across threads and turns on
  foreign keys and WAL journaling, so the web app and API can share the file.
- `init_db(engine)`: creates missing tables.
- `make_session_factory(engine)` and `session_scope(factory)`: a context manager that commits
  on success, rolls back on error and always closes the session.

### `models.py`

The three database tables, written with SQLAlchemy 2 typed `Mapped[...]` columns.

- `Sighting`: species, conservation, location, observer, image and provenance fields.
  `details` is a JSON column holding the full AI answer. `duplicate_of_id` points to another
  sighting. Indexed columns include time, names, status code and image hash.
- `Alert`: linked to a sighting with `ondelete="CASCADE"`, so deleting a sighting removes
  its alerts.
- `IdentificationCache`: composite primary key of image hash and detector name.
- `local_now()`: the default timestamp. It uses local time to match camera EXIF times.

### `repository.py`

All database queries live here, so no other module writes SQL. Functions receive an open
session and never commit; the service decides transaction boundaries.

| Function | What it does |
|---|---|
| `_filtered()` | Adds search, status, class, verified, date range and observer conditions to any query. Shared by listing, counting and data frames |
| `add_sighting`, `get_sighting` | Create and fetch |
| `list_sightings`, `count_sightings` | Filtered, newest first, with paging |
| `sightings_frame` | Filtered sightings as a pandas DataFrame for analytics and exports |
| `find_similar` | Scans the latest 1,000 sightings for the closest perceptual hash within the threshold |
| `image_in_use` | Checks whether another sighting still uses an image file before it is deleted |
| `get_cached`, `put_cached` | Read and write the identification cache |
| `add_alert`, `list_alerts`, `count_open_alerts` | Alert storage |
| `distinct_values` | Distinct statuses, classes or observers for filter menus |

### `imaging.py`

| Function | What it does |
|---|---|
| `prepare_image(data, max_mb)` | Rejects empty, oversized, unreadable or unsupported files with `ImageValidationError`. Applies EXIF rotation, converts to RGB, and computes SHA-256 and dHash. Returns a `PreparedImage` |
| `difference_hash(image)` | 64-bit perceptual hash: shrink to 9 × 8 grayscale and compare neighbouring pixels |
| `hamming_distance(a, b)` | Number of differing bits between two hashes |
| `encode_jpeg(image, max_side)` | Resized JPEG bytes. Sends at most 1600 px to the AI, which saves bandwidth and cost |
| `save_image(prepared, folder)` | Saves a 1280 px copy named by its SHA-256, so identical uploads share one file |
| `exif_datetime(exif)` | The camera's original capture time, if present |

### `geo.py`

| Function | What it does |
|---|---|
| `validate_coordinates(lat, lon)` | Checks the values are numbers, not NaN, and in range. Returns `(ok, message)` |
| `gps_from_exif(exif)` | Reads the GPS block, converts degrees, minutes and seconds to decimal, applies the N/S and E/W signs, and ignores the invalid 0,0 point |
| `haversine_km(...)` | Great-circle distance between two points |
| `format_coordinates(lat, lon)` | Readable text such as "1.50000° S, 36.80000° E" |

### `conservation.py`

The `IUCNRegistry` class loads the CSV and answers "what is this species' status?".

- **Loading:** checks required columns exist, adds a `Status_Code` column, turns population
  into numbers (where "Unknown" becomes empty), and builds lowercase lookup dictionaries for
  scientific and common names.
- `lookup(scientific, common, estimated_status)` tries exact, binomial, fuzzy, then AI
  estimate, and returns a `ConservationInfo`.
- `_fuzzy_scientific()`: requires the same genus and at least 80% similarity on the species
  part, so similar species in one genus are never confused.
- `_fuzzy_common()`: uses Python's `difflib` with a stricter cutoff of at least 0.9.
- `search(query, status_codes, classes)`: filtering for the Species explorer and the API.
- `taxonomic_class(name)`: fills in the animal class when the detector did not supply one.

### `alerts.py`

- `AlertPolicy(min_status)`: decides whether a sighting deserves an alert. Severity levels are
  critical for CR, EW and EX, high for EN, medium for VU, and low for NT. The message includes
  the count, names, status and location, and says when the status is only an AI estimate.
- `WebhookNotifier(url)`: posts JSON with both a `text` field for Slack and a `content` field
  for Discord, with a 5-second timeout. Failures are logged and return `False`, so a broken
  webhook never breaks an identification.
- `LEVEL_ICONS`: emoji for each level, used by the UI.

### `analytics.py`

Pure functions on pandas DataFrames, which makes them easy to test.

| Function | Output |
|---|---|
| `species_abundance` | Individuals per species |
| `shannon_index`, `simpson_index`, `pielou_evenness` | Diversity measures |
| `summarize` | Headline numbers for the dashboard and `/stats` |
| `status_distribution` | Sightings per IUCN category, most threatened first |
| `timeline` | Sightings per day, week or month, split into threatened and other |
| `top_species`, `class_breakdown` | Rankings for charts |

### `exporters.py`

- `to_csv(frame)`: a fixed set of columns as CSV bytes.
- `to_geojson(frame)`: a GeoJSON FeatureCollection of sightings that have coordinates, ready
  for QGIS or web maps. `_json_value` converts pandas and numpy values to plain JSON values.
- `html_report(summary, frame)`: a self-contained, printable HTML report with headline
  numbers and a sightings table. All text is HTML-escaped, so species names cannot inject
  markup.

### `pipeline.py`

`EcoTrackerService`, the most important class in the project.

| Method | Responsibility |
|---|---|
| `create(...)` | Factory that builds settings, logging, engine, tables, registry and detector. Any part can be passed in, which is how tests inject fakes |
| `identify(...)` | The full pipeline described in section 2 |
| `_identify_cached` | Cache lookup, detector call, cache write |
| `_store` | Saves the image, checks duplicates, writes the sighting, triggers alerts |
| `_maybe_alert` | Applies the policy, sends the webhook and stores the alert |
| `list_sightings`, `count_sightings`, `get_sighting`, `sightings_frame` | Reading data |
| `update_sighting` | Applies a correction. If the species name changed, it re-runs the IUCN lookup and records that a correction happened |
| `delete_sighting` | Deletes the record, its alerts, and the image file if nothing else uses it |
| `stats`, `filter_options` | Data for the dashboard and filter menus |
| `list_alerts`, `acknowledge_alert`, `open_alert_count` | Alert management |

Every method opens its own short database session through `session_scope`, so a failure
rolls back cleanly.

---

## 5. Detection package: `ecotracker/detection/`

This package uses the **Strategy pattern**: several interchangeable implementations behind
one interface.

### `base.py`

- `Detector`: a `Protocol` (structural interface). Any class with a `name` and an
  `identify(image_bytes, mime_type, context)` method qualifies.
- `DetectionContext`: optional latitude, longitude and time. `describe()` turns them into a
  sentence for the prompt, because location helps tell look-alike species apart.
- `DetectionError`: raised when identification fails.

### `gemini.py`

- `PROMPT`: instructions written like a field biologist's brief, with rules for confidence,
  naming, class, count, alternatives and threats.
- `_GeminiSchema`: the response schema sent to Gemini. Every field is required with no
  default, because Gemini's schema format rejects default values.
- `GeminiDetector.identify()`: sends the image and prompt with
  `response_mime_type="application/json"` and the schema at a low temperature of 0.2 for
  consistent answers. Rate-limit and server errors (408, 429, 500, 502, 503, 504) are retried
  with exponential backoff of 1 s, then 2 s.
- `_to_identification()`: uses the SDK's parsed object when available, otherwise parses the
  text, and raises a clear error for empty or blocked replies.
- `parse_identification_text()`: accepts JSON, JSON wrapped in code fences, or the old
  "Common Name: …" line format from version 1.

### `demo.py`

`DemoDetector` picks a species from the dataset using bytes of the image's SHA-256 hash. The
same photo always gives the same answer, and every result is labelled as simulated. This lets
the whole app be demonstrated and tested without a key.

### `__init__.py`

`build_detector(settings, registry, api_key)` is a factory that returns the right detector.
A key typed in the sidebar overrides the one in `.env`.

---

## 6. Web front end: `app/`

### `app/theme.py`

- Colour sets checked with a colour-blindness validator: a single-hue blue scale for IUCN
  severity, and three distinct colours for groups such as Threatened and Other.
- `mode()`: light or dark, reading the theme pinned in `.streamlit/config.toml` first.
- `style_figure(fig)`: shared Plotly styling with thin rounded bars, a top-right legend and
  quiet gridlines.
- `integer_axis(fig)`: stops count axes showing fractional ticks such as 0.5.

### `app/ui.py`

Shared helpers used by every page.

| Function | What it does |
|---|---|
| `get_service()` | Returns a cached service. `st.cache_resource` keeps one database engine, one registry and one service per API key, so they are not rebuilt on every click |
| `inject_css()`, `hero()` | Shared styling and the green page header |
| `status_badge(code)` | Coloured IUCN pill with text that stays readable on every background |
| `sightings_map(frame)` | PyDeck scatter map with points coloured by threat group, a legend and tooltips |
| `render_result(result, image)` | Draws the whole identification result: warnings, species card, metrics, alert banner, and the profile, alternatives, location and raw-data tabs |

### `app/pages/`

| File | Page | Highlights |
|---|---|---|
| `identify.py` | Identify species | Upload and camera tabs, observer and notes, three location modes, save toggle. Keeps the last result in `st.session_state` so it survives reruns |
| `batch.py` | Batch upload | Loops over files with a progress bar, collects per-file results or errors, shows summary metrics and offers a CSV download |
| `sightings.py` | Sightings | Filter panel, selectable table, three export buttons, and a detail view with photo, facts, an edit form and delete confirmation |
| `alerts.py` | Alerts | Open or all filter, per-alert acknowledge, acknowledge all |
| `dashboard.py` | Dashboard | Filters in one row above the charts, headline and diversity metrics, four charts each with a "View data" table, a map and the latest threatened sightings |
| `explorer.py` | Species explorer | Searches the dataset, counts threatened species, a status chart, and a table showing how often you recorded each species |
| `system.py` | Settings & logs | Configuration table, and a log viewer with level and text filters plus a download button |

---

## 7. Tests: `tests/`

| File | Tests | What it covers |
|---|---|---|
| `conftest.py` | — | Shared fixtures: temporary settings and database, the registry, a sample tiger identification, a service factory, `make_image()` for synthetic photos with optional GPS, and `FixedDetector`, a fake that counts calls |
| `test_conservation.py` | 17 | Every matching strategy, the same-genus safety rule, unknown populations, search filters, bad CSV files, status normalisation |
| `test_geo_imaging.py` | 16 | Coordinate validation, EXIF GPS round trip, distance, image validation and size limits, transparent PNGs, duplicate hashing |
| `test_analytics_exports.py` | 5 | Diversity formulas against known answers, summaries, charts data, GeoJSON, CSV, HTML report escaping |
| `test_detection.py` | 9 | Parsing all reply formats, demo determinism, prompt context, the Gemini detector with a fake client, detector factory modes |
| `test_pipeline.py` | 22 | End-to-end pipeline: saving, EXIF location, cache, duplicates, unidentifiable images, warnings, alerts, corrections, deletion, filters, webhooks |
| `test_api.py` | 7 | Every endpoint through FastAPI's `TestClient`, error codes, token authentication |
| `test_ui.py` | 8 | Renders all seven pages against a seeded database with Streamlit's `AppTest`, and tests acknowledge-all |

---

## 8. Configuration and deployment files

| File | Purpose |
|---|---|
| `requirements.txt` | Runtime dependencies |
| `requirements-dev.txt` | Adds pytest and ruff |
| `pyproject.toml` | Project metadata, ruff lint rules and pytest settings |
| `.env.example` | Template for every setting |
| `.streamlit/config.toml` | Light theme, green primary colour, 20 MB upload limit |
| `Dockerfile` | Python 3.12 slim image, runs as a non-root user, data in `/data` |
| `docker-compose.yml` | Runs the web app and API together with a shared volume |
| `.github/workflows/ci.yml` | Lint and tests on Python 3.11, 3.12 and 3.13 for every push and pull request |
| `.gitignore`, `.dockerignore` | Keep secrets, data and caches out of Git and images |
| `data/iucn_red_list.csv` | 167 species with scientific name, common name, status, population and class |

---

## 9. Design patterns used

Naming these in an interview shows you understand the structure, not just the features.

| Pattern | Where |
|---|---|
| **Layered architecture** | Presentation (app, api), service (pipeline), domain modules, data (repository, models) |
| **Service layer / facade** | `EcoTrackerService` hides all modules behind one class |
| **Strategy** | Interchangeable detectors behind the `Detector` protocol |
| **Factory** | `EcoTrackerService.create`, `build_detector`, `create_app` |
| **Repository** | `repository.py` keeps all queries in one place |
| **Dependency injection** | Detector, registry and engine are passed in; FastAPI `Depends`; test fakes |
| **Unit of work** | `session_scope` commits or rolls back one transaction |
| **DTOs** | Pydantic schemas separate API and UI data from database rows |
| **Cache-aside** | Check the cache, call the detector on a miss, then store the result |
