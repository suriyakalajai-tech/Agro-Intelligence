# AGRO Intelligence

Global agricultural forecasting, market intelligence and trade-route optimization.

## Modules
- **Forecasting:** XGBoost regression API for monthly crop-price/supply trends. Demo series is explicitly synthetic.
- **Market intelligence:** DBSCAN clustering of market coordinates and supply/demand attributes.
- **Trade optimization:** Dijkstra shortest-path routing across a sample logistics network, with transparent distance/cost assumptions.
- **Data explorer:** searchable market records with CSV export.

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
Set `VITE_API_URL=http://127.0.0.1:8000` in `frontend/.env` if you want the UI to use the local API. The UI also has client-side demo fallbacks.

## Data integrity
The bundled market dataset is illustrative demonstration data, not a live feed or verified market quote. Forecasts trained on it are demonstrations only. Replace it with sourced, licensed historical data before drawing real-world conclusions. Each dataset should retain source, retrieval date, unit, currency and quality metadata.

## Deploy
Use the included `render.yaml` Blueprint. Render creates a FastAPI web service and a Vite static site. See [Render's Vite static-site guide](https://render.com/tutorials/web-service-vs-static-site/static-sites) and [FastAPI deployment guide](https://render.com/docs/deploy-fastapi).

## Limitations
The included route graph and sample markets are demonstration fixtures. Dijkstra optimizes the selected edge weight; it does not guarantee a safe, available or operational transport route. Forecast accuracy metrics are meaningful only with representative historical data and chronological holdout evaluation.
