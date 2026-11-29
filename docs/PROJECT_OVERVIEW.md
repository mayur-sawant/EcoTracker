# EcoTracker: Complete Project Explanation

This document explains what EcoTracker is, why it exists, how every part works, and why it
was built this way. Read it before presenting the project or discussing it in an interview.

---

## 1. The project in one paragraph

EcoTracker is an AI-assisted wildlife monitoring platform. A user photographs an animal, and
EcoTracker identifies the species with Google's Gemini vision model, looks up its
conservation status on the IUCN Red List, and saves a geotagged sighting record. Threatened
species trigger alerts that can be pushed to Slack or Discord. All sightings feed a dashboard
with biodiversity indices, trends and a map. The project ships as a Streamlit web app and a
FastAPI REST API that share one service layer, with a SQLite database, 84 automated tests,
Docker deployment and CI.

**Elevator pitch (say this in 20 seconds):**
"EcoTracker turns wildlife photos into structured conservation data. It uses Gemini to
identify the species, matches it against the IUCN Red List, stores a geotagged sighting, and
raises alerts when a threatened species is spotted. I built it as a layered Python
application with a web dashboard and a REST API on top of the same core service."

---

## 2. The problem

Rangers, researchers and citizen scientists take huge numbers of wildlife photos, but:

1. **Identification is slow** and needs expert knowledge.
2. **Conservation status is looked up by hand**, if at all.
3. **Photos rarely become data.** Location, time and species stay locked inside image files.
4. **Threatened species sightings go unnoticed** because nobody is watching in real time.
5. **There is no overview** of which species live in an area or how diverse it is.

## 3. The solution

EcoTracker automates the whole chain from photo to insight:

```
Photo ──► Identify species ──► Check IUCN status ──► Save sighting ──► Alert ──► Analytics
           (Gemini AI)          (Red List data)       (database)       (webhook)  (dashboard)
```

---

## 4. Feature tour

### Web app pages

| Page | What it does |
|---|---|
| **Identify species** | Upload a photo or take one with the camera. Shows the species, scientific name, confidence, IUCN status, population, individual count, an alert banner, and tabs for species profile, alternative species, location map and raw data |
| **Batch upload** | Processes many photos in one run with a progress bar, a results table and a CSV download. Useful for camera-trap memory cards |
| **Sightings** | Searchable, filterable table of every sighting. Select a row to view the photo, correct the species, add notes, mark it human-verified or delete it. Exports CSV, GeoJSON and an HTML report |
| **Alerts** | Feed of conservation alerts with severity levels, plus acknowledge and acknowledge-all buttons |
| **Dashboard** | Headline numbers, biodiversity indices, sightings over time, sightings by IUCN status, most recorded species, sightings by class, a map, and recent threatened sightings |
| **Species explorer** | Browse the 167-species IUCN reference dataset, filter by status and class, and see which species you have recorded |
| **Settings & logs** | Shows the active configuration and a searchable, filterable application log |

### Behind-the-scenes features

- **Demo mode** lets the whole app run without an API key.
- **Automatic GPS and time** are read from the photo's EXIF metadata.
- **Result caching** means the same photo never costs a second API call.
- **Duplicate detection** flags photos that look like an earlier one, even after resizing.
- **Corrections re-run the IUCN lookup**, so fixing a wrong species also fixes its status.
- **Webhook alerts** post to Slack or Discord.
- **Token authentication** can protect the REST API.

---

## 5. Architecture

EcoTracker uses a **layered architecture**. Two front ends sit on top of one service class,
which coordinates focused modules underneath.

```
   ┌────────────────────────┐        ┌────────────────────────┐
   │  Streamlit web app     │        │  FastAPI REST API      │   Presentation layer
   │  streamlit_app.py,app/ │        │  api/main.py           │
   └───────────┬────────────┘        └───────────┬────────────┘
               └──────────────┬──────────────────┘
                              ▼
               ┌───────────────────────────────┐
               │ EcoTrackerService             │                 Service layer
               │ ecotracker/pipeline.py        │
               └──┬──────────┬─────────┬───────┘
                  │          │         │
     ┌────────────┘          │         └──────────────┐
     ▼                       ▼                        ▼
 detection/            conservation.py          imaging.py, geo.py,        Domain layer
 Gemini or Demo        IUCN matching            alerts.py, analytics.py,
                                                exporters.py
                              │
                              ▼
               ┌───────────────────────────────┐
               │ repository.py + models.py     │                 Data layer
               │ SQLAlchemy ORM over SQLite    │
               └───────────────────────────────┘
```

**Why this matters:** every feature is written once in the service layer and is
automatically available in both the web app and the API. The UI contains no business
logic, so it can be replaced (for example by a mobile app) without touching the core.

---

## 6. How an identification works, step by step

This is the heart of the project. It lives in `EcoTrackerService.identify()`.

1. **Validate the image.** Pillow checks the bytes really are an image, the format is
   supported and the size is under the limit. The image is rotated according to its EXIF
   orientation and converted to RGB.
2. **Fingerprint the image twice.**
   - A **SHA-256 hash** identifies the exact file. It is the cache key.
   - A **perceptual difference hash (dHash)** describes what the image looks like. Similar
     images get similar hashes, which powers duplicate detection.
3. **Work out the location.** Manually entered coordinates win. Otherwise GPS is read from
   EXIF. Otherwise no location is stored.
4. **Work out the time.** An explicit time wins, then the camera's EXIF capture time, then now.
5. **Check the cache.** If this exact image was identified before by the same detector, the
   stored answer is reused and no API call is made.
6. **Call the detector.** The image is resized to at most 1600 px and sent to Gemini with a
   prompt and a **JSON response schema**. Location and month are added as context, because
   they help the model tell look-alike species apart.
7. **Match against the IUCN dataset** using four strategies, strictest first (section 7).
8. **Collect warnings**, such as low confidence, approximate name match, AI-estimated status,
   or demo mode.
9. **Save the sighting** if an animal was found: the photo is stored on disk, the record is
   written to the database, and the duplicate check runs against recent sightings.
10. **Evaluate the alert policy.** If the species is Vulnerable or worse (configurable), an
    alert is stored and optionally sent to the webhook.
11. **Return one result object** containing the identification, conservation data, saved
    sighting, alert and warnings.

---

## 7. IUCN matching

AI models do not always return names exactly as the dataset spells them. The matcher tries
four strategies in order, and records which one succeeded.

| Order | Strategy | Example |
|---|---|---|
| 1 | **Exact** scientific or common name, ignoring case | "red panda" matches Red Panda |
| 2 | **Binomial**: a subspecies resolves to its species | "Panthera tigris tigris" matches Tiger |
| 3 | **Fuzzy**: tolerates typos | "Ailurus fulgen" matches Ailurus fulgens |
| 4 | **AI estimate**: Gemini's own guess, labelled as unofficial | A species missing from the dataset |

**A safety rule worth mentioning in interviews.** Plain fuzzy matching is dangerous for
scientific names. "Phoenicopterus ruber" (American flamingo) is about 85% similar to
"Phoenicopterus roseus" (Greater flamingo), so a naive matcher would report the wrong
species. EcoTracker's fuzzy scientific match therefore requires the **genus to match
exactly** and the **species part to be at least 80% similar**. This allows spelling mistakes
but never swaps one species for another. A unit test protects this rule.

---

## 8. Key algorithms explained

### Perceptual difference hash (dHash)

1. Shrink the image to 9 × 8 pixels and make it grayscale.
2. For each row, compare each pixel with its right-hand neighbour: brighter gives bit 1,
   otherwise 0.
3. The 64 bits form the hash.

Two images are compared by **Hamming distance**, the number of differing bits. A distance of
6 or less is treated as a likely duplicate. Because the hash records brightness *patterns*,
it survives resizing and recompression, which an exact hash like SHA-256 does not.

### Biodiversity indices

With *pᵢ* as the share of individuals belonging to species *i*, and *S* as the number of
species:

| Index | Formula | Meaning |
|---|---|---|
| Species richness | S | How many different species were recorded |
| Shannon-Wiener H′ | −Σ pᵢ ln pᵢ | Diversity that rewards both many species and an even spread. Field values usually fall between 1.5 and 3.5 |
| Gini-Simpson | 1 − Σ pᵢ² | Probability that two random individuals are different species |
| Pielou evenness J | H′ / ln S | How evenly individuals are spread, from 0 to 1 |

These are standard ecology measures, which makes the dashboard meaningful to real
conservationists rather than just a set of counts.

### Haversine distance

Great-circle distance between two coordinates on Earth, available in the geo module for
future range checks.

---

## 9. Data model

Three tables, defined with the SQLAlchemy 2 ORM.

**sightings.** One row per identified animal photo.

| Group | Columns |
|---|---|
| Identity and time | id, created_at, observed_at |
| Species | common_name, scientific_name, taxonomic_class, confidence, individual_count |
| Conservation | status, status_code, population, match_type |
| Location | latitude, longitude, location_source (manual, exif or none) |
| People | observer, notes, verified |
| Image | image_path, image_sha256, image_dhash, duplicate_of_id |
| Provenance | detector, details (full AI answer as JSON) |

**alerts.** One row per alert: id, sighting_id, created_at, level, message, acknowledged,
delivered. Deleting a sighting deletes its alerts (cascade).

**identification_cache.** Primary key is (sha256, detector), and the stored value is the AI
answer as JSON. Including the detector in the key means switching models never returns
another model's answer.

SQLite runs in WAL mode so the web app and the API can use the same file at once. Changing
one setting, `DATABASE_URL`, moves everything to PostgreSQL.

---

## 10. REST API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Status, version, detector and dataset size |
| POST | `/api/v1/identify` | Upload a photo and create a sighting |
| GET | `/api/v1/sightings` | List with search, filters and paging |
| GET | `/api/v1/sightings/{id}` | One sighting |
| PATCH | `/api/v1/sightings/{id}` | Correct or verify a sighting |
| DELETE | `/api/v1/sightings/{id}` | Delete a sighting |
| GET | `/api/v1/sightings/export/geojson` | GeoJSON for GIS tools |
| GET | `/api/v1/stats` | Dashboard statistics |
| GET | `/api/v1/species` | Search the IUCN dataset |
| GET | `/api/v1/alerts` | Alert feed |
| POST | `/api/v1/alerts/{id}/ack` | Acknowledge an alert |

Errors use correct HTTP codes: 415 for a bad image, 422 for invalid input, 404 for missing
records, 401 for a bad token, and 502 when Gemini fails.

---

## 11. Technology choices and why

| Technology | Why it was chosen |
|---|---|
| **Python** | Strong ecosystem for AI, data and web |
| **Google Gemini** (`google-genai`) | Multimodal model that identifies species well and supports **structured JSON output** against a schema |
| **Pydantic v2** | Validates the AI's answer and defines shared data shapes for UI, API and database |
| **SQLAlchemy 2** | Typed ORM, and database-agnostic, so SQLite now and PostgreSQL later |
| **SQLite** | Zero setup, a single file, ideal for a single-site deployment |
| **Streamlit** | Fast to build data-heavy interactive UIs in pure Python, with multipage navigation |
| **FastAPI** | Modern, fast, automatic OpenAPI docs, dependency injection |
| **Plotly and PyDeck** | Interactive charts with tooltips, and a WebGL map |
| **Pillow** | Image validation, EXIF reading, orientation, resizing, hashing |
| **httpx** | HTTP client for webhooks with timeouts |
| **pytest and ruff** | Testing and fast linting |
| **Docker and GitHub Actions** | Reproducible deployment and automatic testing on every push |

---

## 12. Design decisions and trade-offs

1. **One service layer for two front ends.** The web app and the API cannot drift apart, and
   each feature is written once.
2. **Detector interface (Strategy pattern).** Gemini and Demo detectors share one interface,
   so an offline model can be added later without changing the pipeline. It also makes
   testing easy with a fake detector.
3. **Structured output instead of text parsing.** Version 1 parsed free text line by line,
   which breaks easily. Version 2 sends a JSON schema to Gemini and validates the reply with
   Pydantic. A fallback parser still accepts the old format.
4. **Cache before calling the API.** It saves money and time on repeated photos.
5. **Duplicates are flagged, not rejected.** The same animal can legitimately be photographed
   twice, so the reviewer decides.
6. **AI-estimated status is labelled.** Conservation data must be trustworthy, so unofficial
   estimates are never shown as official.
7. **Human verification workflow.** AI can be wrong, so every record can be reviewed and
   corrected.
8. **Settings from environment variables.** This follows the twelve-factor app approach:
   secrets stay out of code, and the same image runs anywhere.
9. **Images stored by content hash.** Identical uploads share one file on disk, and a file is
   deleted only when no sighting uses it any more.
10. **Accessible chart colours.** The official IUCN colours were tested with a colour-blindness
    validator and failed, because Vulnerable (yellow) and Near Threatened (yellow-green) look
    the same to many people. The dashboard uses a validated single-hue scale instead, where
    darker means more threatened, and every bar is also labelled with text.

**Trade-offs accepted:**

- SQLite suits one site but not many simultaneous writers. PostgreSQL is one setting away.
- The IUCN dataset is a static CSV of 167 species. A live IUCN API sync is on the roadmap.
- Identification depends on an external API. Demo mode and the detector interface reduce
  that risk.

---

## 13. Challenges solved during development

These are real problems that came up while building the project. They make good interview
stories.

| Challenge | Solution |
|---|---|
| The original app pointed at a dataset file that did not exist, so every identification crashed | Settings point at the real file, and the registry raises a clear error if it is missing |
| Gemini's schema format rejects fields with default values | A separate schema model with all fields required is sent to Gemini, then converted into the app's model |
| The model sometimes returns confidence as 92 or "92%" instead of 0.92 | A validator normalises all three forms to 0–1 |
| Fuzzy matching could swap similar species in the same genus | The genus must match exactly and the species name must be very close |
| Leftover temporary upload files were never deleted | The pipeline works on bytes in memory, so no temp files are created |
| Charts used colours that colour-blind users could not tell apart | Palettes were run through a validator and replaced |
| FastAPI could not resolve dependency types defined inside a function | Dependencies were moved to module level |
| Tests needed to run without an API key or internet | A fake Gemini client and a demo detector are used in tests |

---

## 14. Testing

84 automated tests across 7 files cover:

- name matching strategies, including the same-genus safety rule
- coordinate validation, EXIF GPS round trips, image validation and perceptual hashing
- the diversity formulas against known values, exports, and HTML escaping
- AI reply parsing, the demo detector, and the Gemini detector with a fake client
- the full pipeline: saving, caching, duplicates, alerts, corrections, deletion and filters
- every REST endpoint, including errors and token authentication
- rendering every web page against a seeded database

No test calls the real API, so the suite runs offline in about 15 seconds. GitHub Actions
runs lint and tests on Python 3.11, 3.12 and 3.13 on every push.

---

## 15. Limitations and future work

**Current limitations:** AI can misidentify animals, the dataset is a 167-species subset, there
are no user accounts, and SQLite limits heavy concurrent use.

**Roadmap:**

1. User accounts with observer, reviewer and admin roles.
2. An offline on-device model, such as BioCLIP or a fine-tuned EfficientNet, as a second detector.
3. Live sync with the official IUCN Red List API.
4. PostgreSQL with PostGIS for spatial queries, such as "is this species outside its known range?"
5. A mobile-friendly progressive web app with an offline sighting queue.
6. Camera-trap video processing by sampling frames.

---

## 16. Resume bullet points

Pick three or four of these and adjust them to your own words.

- Built **EcoTracker**, an AI wildlife-monitoring platform that identifies species from photos
  using **Google Gemini** structured output, matches them against the **IUCN Red List**, and
  stores geotagged sightings in a **SQLAlchemy** database.
- Designed a **layered architecture** with a shared service layer powering both a
  **Streamlit** multipage dashboard and a **FastAPI** REST API with 11 endpoints and OpenAPI docs.
- Implemented a **four-stage species matcher** (exact, subspecies, genus-safe fuzzy, AI
  fallback) and **perceptual image hashing** for duplicate detection, with SHA-256 caching to
  avoid repeat API calls.
- Added **automatic conservation alerts** with Slack and Discord webhooks, and a dashboard
  computing **Shannon and Simpson biodiversity indices**, trends and sighting maps.
- Wrote **84 pytest tests** that run offline with mocked AI, and set up **Docker Compose**
  and **GitHub Actions CI**.

**Tech line:** Python, Google Gemini API, FastAPI, Streamlit, SQLAlchemy, SQLite, Pydantic,
Pandas, Plotly, PyDeck, Pillow, pytest, Docker, GitHub Actions.

---

## 17. Likely interview questions and answers

**Q: Why use Gemini instead of training your own model?**
A pre-trained multimodal model recognises thousands of species out of the box, while
training my own would need a large labelled dataset and GPUs. I kept the detector behind an
interface, so an offline model can be plugged in later. That is on the roadmap.

**Q: How do you know the AI's answer is correct?**
I don't assume it is. Every result carries a confidence score and alternatives, low
confidence produces a warning, and the Sightings page has a human verification workflow.
Corrections automatically re-run the IUCN lookup.

**Q: How do you make sure the AI returns usable data?**
I send a JSON schema with the request so Gemini must answer in that structure, then validate
the reply with Pydantic. Validators clean up inconsistent values such as confidence given as
a percentage.

**Q: What happens when the same photo is uploaded twice?**
The SHA-256 hash hits the cache, so no API call is made. The perceptual hash then marks the
new sighting as a possible duplicate of the earlier one.

**Q: Why do you need two different hashes?**
SHA-256 changes completely if a single byte changes, so it is right for exact caching.
A perceptual hash stays similar when an image is resized or recompressed, so it is right for
spotting near-duplicates.

**Q: Why both Streamlit and FastAPI?**
Streamlit gives people a dashboard, and FastAPI lets other systems integrate, such as a
mobile app or camera-trap software. Both call the same service class, so behaviour is
identical.

**Q: How would you scale this?**
Switch `DATABASE_URL` to PostgreSQL, store images in object storage like S3, run several API
instances behind a load balancer, and move identification into a background job queue so
uploads return immediately.

**Q: How did you test code that depends on an external AI API?**
Through dependency injection. The service accepts any detector, so tests pass a fake
detector or a fake Gemini client. The suite runs offline and in CI without secrets.

**Q: What was the hardest bug?**
Good candidates: the fuzzy matcher that could swap similar species in the same genus, or
Gemini rejecting a schema that contained default values. Section 13 has the details.

**Q: What does the Shannon index tell a conservationist?**
How diverse an area is, taking into account both how many species there are and how evenly
individuals are spread. One dominant species gives a low value even if many others appear
occasionally.
