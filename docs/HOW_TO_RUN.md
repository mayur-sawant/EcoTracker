# How to Run EcoTracker

This guide takes you from a fresh copy of the project to a running app. It covers the web
app, the REST API, Docker, tests, and common problems.

## 1. Requirements

| Need | Version / notes |
|---|---|
| Python | 3.11 or newer |
| pip | Comes with Python |
| Git | Optional, to clone the repository |
| Gemini API key | Optional. Without it the app runs in demo mode |
| Docker Desktop | Optional, only for the Docker route |

Check your Python version:

```bash
python --version
```

## 2. Get the code

```bash
git clone <your-repository-url> EcoTracker
cd EcoTracker
```

Every command below is run from the `EcoTracker` folder, the one that contains
`streamlit_app.py`.

## 3. Create a virtual environment

A virtual environment keeps this project's packages separate from everything else on your
computer.

**Windows (PowerShell or Command Prompt)**

```bash
python -m venv .venv
.venv\Scripts\activate
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Your prompt now starts with `(.venv)`. Run the activate command again whenever you open a new
terminal.

## 4. Install dependencies

```bash
python -m pip install -r requirements.txt
```

Use `python -m pip` rather than plain `pip`. It guarantees the packages go into the Python you
are actually using.

For development tools (pytest and ruff) install this file instead:

```bash
python -m pip install -r requirements-dev.txt
```

## 5. Add your Gemini API key (optional)

1. Get a free key from Google AI Studio at https://aistudio.google.com/apikey.
2. Copy the settings template:

   ```bash
   copy .env.example .env      # Windows
   cp .env.example .env        # macOS / Linux
   ```

3. Open `.env` and set the key:

   ```
   GEMINI_API_KEY=your-key-here
   ```

Never commit `.env`. It is already listed in `.gitignore`.

You can also skip the file and paste the key into the sidebar of the web app. That key lasts
for the browser session only.

**Demo mode.** With no key, EcoTracker uses a demo detector. Every feature works, but the
species it reports are simulated and not based on the photo. A blue "Demo mode" box in the
sidebar tells you when this is active.

## 6. Run the web app

```bash
streamlit run streamlit_app.py
```

Your browser opens http://localhost:8501. If it does not, open that address yourself.

| Page | Address |
|---|---|
| Identify species | http://localhost:8501/identify |
| Batch upload | http://localhost:8501/batch |
| Sightings | http://localhost:8501/sightings |
| Alerts | http://localhost:8501/alerts |
| Dashboard | http://localhost:8501/dashboard |
| Species explorer | http://localhost:8501/explorer |
| Settings & logs | http://localhost:8501/settings |

Stop the app with `Ctrl + C` in the terminal.

### A quick tour for a demo

1. Open **Identify species**, upload an animal photo, and click **Identify species**.
2. Read the species card, IUCN status, alert banner and the four result tabs.
3. Open **Sightings**, click the row you just created, mark it verified and save.
4. Upload several photos on **Batch upload**.
5. Open **Dashboard** to see diversity indices, charts and the map fill in.
6. Open **Alerts** to see threatened-species alerts and acknowledge them.

## 7. Run the REST API

Open a second terminal, activate the virtual environment, and run:

```bash
uvicorn api.main:app --reload
```

- Interactive docs: http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/health

The web app and the API share the same database, so a sighting created in one appears in
the other.

Example calls:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/identify -F "image=@tiger.jpg" -F "observer=Asha"
curl "http://127.0.0.1:8000/api/v1/sightings?status_code=EN"
curl http://127.0.0.1:8000/api/v1/stats
```

To require a password-like token for the API, set `ECOTRACKER_API_TOKEN=some-secret` in `.env`.
Clients then send it in the `X-API-Key` header:

```bash
curl -H "X-API-Key: some-secret" http://127.0.0.1:8000/api/v1/sightings
```

## 8. Run with Docker (optional)

```bash
docker compose up --build
```

This starts two containers from one image:

| Service | Address |
|---|---|
| Web app | http://localhost:8501 |
| REST API | http://localhost:8000/docs |

Both use one shared data volume. Stop them with `Ctrl + C`, or run `docker compose down`.
The containers read `.env` if it exists.

## 9. Run the tests and linter

```bash
python -m pytest
python -m ruff check .
```

The suite has 84 tests and finishes in about 15 seconds. It never calls the real Gemini API,
so it needs no key and no internet connection.

## 10. Where your data lives

Everything the app creates goes into the `storage` folder:

| Path | Contents |
|---|---|
| `storage/ecotracker.db` | SQLite database of sightings, alerts and cache |
| `storage/images/` | Saved copies of uploaded photos |
| `storage/logs/ecotracker.log` | Application log, rotated at 2 MB |

To start fresh, stop the app and delete the `storage` folder. It is recreated on the next
start.

## 11. Optional settings

All settings live in `.env`. The template `.env.example` explains each one.

| Variable | What it changes |
|---|---|
| `ECOTRACKER_DETECTOR` | Force `gemini` or `demo` instead of `auto` |
| `ECOTRACKER_GEMINI_MODEL` | Which Gemini model to call |
| `ECOTRACKER_ALERT_MIN_STATUS` | Lowest IUCN category that raises an alert, e.g. `EN` |
| `ECOTRACKER_ALERT_WEBHOOK_URL` | Slack or Discord webhook that receives alerts |
| `DATABASE_URL` | Use PostgreSQL or another database instead of SQLite |
| `ECOTRACKER_STORAGE_DIR` | Move the storage folder |

Restart the app after changing `.env`.

## 12. Troubleshooting

| Problem | Fix |
|---|---|
| `ModuleNotFoundError: No module named 'ecotracker'` | Run commands from the project root folder, not from inside a subfolder |
| `ModuleNotFoundError` for streamlit, fastapi and similar | Activate the virtual environment, then reinstall with `python -m pip install -r requirements.txt` |
| Packages install but Python cannot find them | Plain `pip` belongs to a different Python. Use `python -m pip` |
| App stays in demo mode with a key in `.env` | Check the variable is named `GEMINI_API_KEY`, has no quotes or spaces, and restart the app |
| "Identification failed" error | Check the key is valid and you are online. Gemini rate limits are retried automatically |
| "Image problem" error | The file is not a real image, is over 15 MB, or is an unsupported format |
| `Port 8501 is already in use` | Stop the other instance or run `streamlit run streamlit_app.py --server.port 8502` |
| `Port 8000 is already in use` | Run `uvicorn api.main:app --port 8001` |
| No location recorded | The photo has no GPS data. Choose "Enter manually" on the Identify page |
