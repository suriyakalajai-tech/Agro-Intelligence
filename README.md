# AGRO Intelligence

A global agricultural intelligence workspace combining agricultural forecasting, market clustering, trade-route optimization and data exploration.

## Product interface
The React application uses a responsive top navigation, clickable AGRO home logo, global market search, light/dark themes, keyboard focus states, responsive chart and map layouts, and a consistent design token system. The global map uses OpenStreetMap tiles and labels the bundled market records as demonstration data.

## Core modules
- **Forecasting:** XGBoost regression API with chronological holdout metrics. The bundled training series is synthetic and is not a real market forecast.
- **Market intelligence:** DBSCAN clustering of geographic proximity or standardized market attributes.
- **Trade optimization:** Dijkstra shortest path across a small illustrative graph. Distance, time and indicative-cost weights are demonstration assumptions.
- **Data explorer:** Search and filter the bundled market records and export them as CSV.
- **Reports:** Module summaries and methodology notes.
- **Settings:** Display theme and data/API status.

## Run locally

### Backend
```bash
cd backend
python -m venv .venv
# activate the environment
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

Set `VITE_API_URL=http://127.0.0.1:8000` in `frontend/.env` for local API access. The UI includes clearly labelled demo fallbacks if the API is unavailable.

## Data integrity and current limitations
The bundled 16-market dataset is illustrative, not a live feed or verified market quote. Forecasts and validation metrics are trained on generated data. The route graph is a small demonstration network, not an operational transport network. Do not use these outputs for procurement, financial, safety or logistics decisions.

A production-grade release still requires sourced and licensed historical crop datasets, data ingestion and validation, persistent storage, real XGBoost/LSTM training and evaluation, expanded geospatial market coverage, a validated multimodal transport graph, profitability calculations, downloadable PDF reporting, authentication if multi-user access is required, and end-to-end testing.

Each imported dataset should retain source, retrieval date, geographic coverage, unit, currency, licence and quality metadata. Never relabel synthetic records as live or verified.

## Deploy
Use the included `render.yaml` Blueprint to create a FastAPI web service and Vite static site on Render. The API health endpoint is `/health`.


## Open-data catalogue and no-key provider APIs

The backend exposes:
- `GET /api/data/sources` — catalogue of source coverage, access requirements, source links, licence notes and implementation status.
- `GET /api/data/world-bank/{indicator}?country=all&start_year=2015&end_year=2024` — public World Bank indicator observations without an API key.
- `GET /api/data/weather?latitude=13.08&longitude=80.27&start_date=2020-01-01&end_date=2020-12-31` — Open-Meteo historical daily mean temperature and precipitation for a coordinate and date range.

Provider responses include retrieval/source metadata and quality warnings. They are not merged into the illustrative market dataset automatically. The catalogue also records FAOSTAT, NASA POWER, USDA PSD, UN Comtrade, OpenStreetMap and AGMARKNET, but a catalogue entry does not mean that a full ingestion adapter has been implemented.

## Free-hosting and access constraints

The initial design avoids API keys wherever practical. World Bank and Open-Meteo adapters are implemented as public no-key reads. USDA PSD, some UN Comtrade use cases and some government datasets can require registration, credentials or rate-limited access; those are not silently represented as no-key integrations.

Render free web services have ephemeral local filesystems and limited resources. The current app does not yet have durable multi-user database persistence or automated scheduled bulk ingestion. A persistent database or durable storage provider may require a separate account and may exceed a strict zero-cost hosting target. No credentials should be committed to this repository.
