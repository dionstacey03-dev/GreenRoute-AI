# GreenRoute AI 🌿

An eco-conscious route comparison prototype for Sri Lanka. GreenRoute V3 combines OpenStreetMap Nominatim geocoding, OSRM driving-road data, an interactive Leaflet map, and clearly labelled illustrative comparisons of travel time, cost, reliability and CO₂.

> **Data transparency:** Road distance, duration and geometry are live responses from OSRM. Geocoding is provided by OpenStreetMap Nominatim. Public-transport itineraries, fares, reliability and emissions are illustrative model estimates—not live bus schedules, confirmed fares, traffic-aware multimodal directions, or measured carbon data.
> Route ranking is a deterministic preference-weighted model; it is not a generative AI prediction.

## V3 foundation

- Versioned FastAPI API (`3.0.0`) with a source-transparency metadata endpoint.
- Consistent 0–100 multi-criteria route scoring, including normalized reliability.
- Explicit request validation for complete coordinate pairs and geographic ranges.
- Configurable geocoding and routing provider endpoints, HTTP timeouts and User-Agent.
- Defensive handling of malformed upstream route and geocoding responses.
- Exact-origin CORS configuration; wildcard origins are rejected.
- Automated API, validation, metadata and ranking tests.
- Existing React/Leaflet planner retained; authenticated cloud journey history is owner-scoped. Legacy browser-local records are not automatically imported.

## Features

- Search Sri Lankan origin and destination locations.
- Compare fastest, cheapest, greenest and balanced preferences.
- View an OSRM driving route on a Leaflet map with street, satellite, and hybrid layers.
- Sign in with Clerk, save journey estimates to your Neon-backed account, review analytics and export CSV.
- FastAPI health, database-readiness, metadata, geocoding, route comparison and road-route endpoints.
- PostgreSQL/Neon-ready SQLAlchemy models for users and owner-scoped saved journeys, managed through Alembic migrations.

## Architecture

- Frontend: React 19, Vite, React Leaflet, Leaflet, Lucide.
- Backend: Python, FastAPI, Pydantic, HTTPX.
- Geocoding: OpenStreetMap Nominatim.
- Road routing: configurable OSRM endpoint (public demo by default).
- Saved journeys: Clerk-authenticated FastAPI endpoints backed by PostgreSQL/Neon. Legacy browser-only history remains in localStorage and is not automatically uploaded.

## Run locally

### Backend

Python 3.10+ recommended.

```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.venv\\Scripts\\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate
pip install -r requirements.txt
pip install -r requirements-dev.txt
uvicorn main:app --reload --port 8000
```

- API health: http://127.0.0.1:8000/api/health
- API metadata: http://127.0.0.1:8000/api/meta
- Database readiness: http://127.0.0.1:8000/api/health/database
- Interactive API docs: http://127.0.0.1:8000/docs

### Frontend

```bash
npm ci
npm run dev
```

Vite normally serves the app at http://localhost:5173.

## Configuration

### Frontend

- `VITE_API_URL`: absolute HTTPS URL of the deployed FastAPI backend, without a trailing slash. Leave empty only when frontend and API share an origin behind a reverse proxy.

### Backend

- `DATABASE_URL`: PostgreSQL/Neon connection string. Use the provider's SSL-enabled connection string; never commit credentials.
- `CORS_ORIGINS`: comma-separated exact frontend origins. Do not include paths, trailing slashes or wildcard origins.
- `NOMINATIM_URL`: optional Nominatim-compatible search endpoint.
- `OSRM_URL`: optional OSRM-compatible routing base URL.
- `GREENROUTE_USER_AGENT`: descriptive User-Agent for geocoding requests.

The API must be deployed separately from a static Vite frontend unless the hosting platform is configured to run Python and proxy API requests.

## API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | Service status and version |
| GET | `/api/health` | API health check |
| GET | `/api/health/database` | Database readiness (does not expose credentials) |
| GET | `/api/meta` | Provider and data-confidence metadata |
| GET | `/api/geocode?q=...` | Sri Lankan location lookup |
| POST | `/api/road-route` | OSRM driving route geometry |
| POST | `/api/routes` | Preference-ranked route estimates |
| GET | `/api/me` | Provision and return the authenticated application user |
| GET | `/api/journeys` | List only the signed-in user’s saved journeys |
| POST | `/api/journeys` | Save a journey for the signed-in user |
| DELETE | `/api/journeys/{journey_id}` | Delete only a journey owned by the signed-in user |

## PostgreSQL setup and migrations

1. Create a PostgreSQL database (Neon is supported).
2. Copy `backend/.env.example` to `backend/.env` and set `DATABASE_URL` to your provider's SSL-enabled connection string. Do not commit `.env`.
3. From the `backend` directory, install dependencies and apply the schema:

```bash
pip install -r requirements.txt
alembic upgrade head
```

The migrations create `users` and `saved_journeys`, including Clerk identity mapping and comparison metrics. Apply all migrations with `alembic upgrade head`. Saved journey endpoints require a verified Clerk session and always scope reads and deletes to the authenticated application user.

## Tests

From the `backend` directory:

```bash
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q
```

Frontend production build:

```bash
npm ci
npm run lint
npm run build
```

## Known limitations and next steps

- Older browser-local journey history is retained in that browser and is not automatically migrated to the cloud; export it before clearing browser data.
- Public transit is not connected to a verified Sri Lankan GTFS, operator or timetable feed.
- Fares and emissions are illustrative models; no measured carbon or confirmed fare feed is connected.
- Nominatim requests are cached and serialized per API process. A multi-worker or horizontally scaled deployment needs a shared limiter or a self-hosted/contracted geocoding provider. Public OSRM/Nominatim endpoints remain subject to provider policies and availability.
- AI route advice is not connected to a model or grounded transport knowledge source.
- Production end-to-end checks still require the deployed API URL, Clerk credentials/origins, and a migrated PostgreSQL/Neon database.

Next, configure and verify the production services, add verified transit and reproducible emissions data, and add observability before scaling. Do not run production migrations until the database connection is confirmed and a backup is available.

## License

No license has been declared yet. All rights remain with the repository owner unless a license is added.


## Clerk authentication and saved journeys (V3 Phase 3)

The FastAPI authentication layer verifies Clerk session tokens with the official `clerk-backend-api` SDK. The React app uses Clerk’s session token for authenticated API requests. Neon stores only the application user mapping and saved journey data; passwords and Clerk session tokens are never stored in the application database.

Configure `backend/.env` from `backend/.env.example` with:
- `DATABASE_URL`: Neon connection string.
- `CLERK_SECRET_KEY`: Clerk development secret key (backend only).
- `CLERK_JWT_KEY`: optional PEM JWT public key from Clerk Dashboard; recommended for networkless token verification.
- `CORS_ORIGINS`: exact frontend origins. These are also the Clerk authorized-party allow-list.

Authenticated API:
- `GET /api/me`: provision or return the application user mapped to the verified Clerk subject.
- `GET /api/journeys`: list only the current user’s saved journeys.
- `POST /api/journeys`: save a journey and its estimated comparison differences for the current user.
- `DELETE /api/journeys/{journey_id}`: delete only a journey owned by the current user.

The frontend loads the signed-in user’s cloud history and writes new saved journeys to the API. Existing browser-only history is left untouched and is not silently uploaded.

Run `python -m alembic upgrade head` after updating the backend. Never expose Clerk secret or JWT keys through `VITE_*` variables or commit real credentials.
