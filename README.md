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
