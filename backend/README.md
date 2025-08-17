## Wildfire & Air Quality Backend (FastAPI)

This service provides wildfire hotspots (NASA FIRMS) and PM2.5/PM10 (Open-Meteo) for a PWA frontend.

### Setup

```bash
cp .env.example .env
# Edit .env and set FIRMS_MAP_KEY=your_key
```

### Run (Docker)

```bash
docker compose up --build
```

API will be available at `http://localhost:8000`.

### Local Dev

```bash
uvicorn app.main:app --reload
```

### Endpoints

- GET `/api/health` -> `{ "status": "ok" }`
- GET `/api/hotspots?hours=72&bbox=26,36,45,42` -> GeoJSON FeatureCollection of hotspots
- GET `/api/pm25?lat=41.0&lon=29.0&hours=48` -> `{ time, pm2_5, pm10 }`

### Acceptance tests (sample)

```bash
curl -s "http://localhost:8000/api/health"
# {"status":"ok"}

curl -s "http://localhost:8000/api/hotspots?hours=72" | jq '.type, (.features | length)'
# "FeatureCollection"
#  > 0

curl -s "http://localhost:8000/api/pm25?lat=41.0&lon=29.0&hours=48" | jq '{t: (.time|length), p25:(.pm2_5|length), p10:(.pm10|length)}'
# {"t":48,"p25":48,"p10":48}
```

### Notes

- Caching: 5-minute in-memory TTL cache for hotspots and pm25.
- FIRMS: We never expose your `FIRMS_MAP_KEY`; the backend proxies and unions VIIRS sources.
- Open-Meteo: Timezone from `.env` (default `Europe/Istanbul`).
