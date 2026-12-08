# AGRO Intelligence — Faculty Demonstration Release

A browser-based agricultural intelligence demonstration that connects three project modules:

1. **Agricultural forecasting** — XGBoost and a compact NumPy LSTM, trained and evaluated on a deterministic generated annual series for repeatable classroom demonstrations.
2. **Market intelligence** — DBSCAN clustering using geographic proximity or standardized market attributes, plus supply-surplus and demand-shortage analysis.
3. **Trade optimization** — Dijkstra shortest-path calculation over an explicitly illustrative transport graph.

The Reports workspace includes an integrated workflow runner that executes market clustering, supply-gap analysis, route optimization and a profitability estimate in one action.

## Demonstration data policy

This release is optimized for a reliable faculty demonstration and does not depend on external data-provider availability for its core features. Bundled market records and generated forecast/sample catalogue series are **demonstration data**, not official FAOSTAT, World Bank, market-price or logistics observations. Generated forecast metrics demonstrate the modelling pipeline and must not be described as real-world predictive accuracy.

Live no-key data adapters remain available as optional experiments:
- World Bank indicator API
- Open-Meteo historical weather
- NASA POWER daily agroclimatology
- Legacy FAOSTAT QCL adapter (provider availability may change)

A provider outage does not prevent the main demo workflow from running.

## Main features

- Responsive global market map with selectable market details and supply/shortage signals.
- Overview KPIs and supply-versus-demand chart.
- XGBoost and LSTM demonstration forecasts with chronological holdout MAE/RMSE.
- DBSCAN clustering by geography or market attributes.
- Dijkstra route calculation by distance, time or indicative cost.
- Profitability calculator using editable quantity, price and cost assumptions.
- Integrated end-to-end analysis runner.
- CSV validation, duplicate detection, geographic validation, import into the active browser workspace, CSV export and reset-to-demo action.
- PDF market report generated from the active dataset, including executive summary, KPIs, chart, detail rows, data-quality labels and audit notes.
- Light/dark theme and responsive navigation.

## Dataset import behaviour

Upload a UTF-8 CSV containing these required columns:

`market_id,country,region,city,crop,latitude,longitude,supply_tonnes,demand_tonnes,price_usd_tonne`

A successful import replaces the active dataset in the current browser workspace and is saved in that browser's local storage. It is not a shared server database and does not sync between devices. Use **Reset demo dataset** to restore the bundled 16-market sample.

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

Set `VITE_API_URL=http://127.0.0.1:8000` in `frontend/.env` for local API access.

## Key API routes

| Route | Purpose |
|---|---|
| `GET /health` | Backend health |
| `GET /api/overview` | Market overview |
| `GET /api/markets` | Bundled market records |
| `GET /api/demo/forecast?crop=Rice&model=xgboost` | Reproducible XGBoost/LSTM demo forecast |
| `POST /api/clusters/analyze` | DBSCAN on active supplied records |
| `POST /api/route` | Dijkstra route |
| `POST /api/profitability` | Revenue, costs, profit and margin |
| `POST /api/workflow/integrated-analysis` | Combined clustering, supply gaps, route and profitability |
| `POST /api/data/validate` | Validate and normalize CSV records |
| `POST /api/reports/markets.pdf` | Downloadable PDF report for submitted records |
| `GET /api/demo/data/population` | Deterministic sample population series |
| `GET /api/demo/data/production` | Deterministic sample production series |

## Quality and scope notes

- The route graph is a compact teaching graph with a small set of named nodes. Distance/time/cost values are illustrative and are not live route or shipping estimates.
- Profitability is arithmetic over user-entered assumptions, not a verified quotation or financial recommendation.
- Browser-local dataset persistence is not a multi-user database.
- External map tiles require internet access; algorithm outputs and bundled sample data do not depend on live provider feeds.
- No credentials or API keys are required for the core faculty demonstration.
- Do not use this prototype for procurement, commercial forecasting, safety or operational logistics decisions.

## Deploy

The included Render Blueprint defines the FastAPI backend and Vite frontend. The API health endpoint is `/health`. After a GitHub push, confirm that Render has deployed the matching latest commit before presenting the public URL.
