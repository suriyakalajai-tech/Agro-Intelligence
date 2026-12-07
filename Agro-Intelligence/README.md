# AGRO Intelligence

Full-stack global agricultural intelligence starter: XGBoost forecasting, optional TensorFlow LSTM, DBSCAN market clustering and Dijkstra route optimization.

**Data integrity:** bundled market records and time series are demonstration data only. They are not live prices, verified demand or official production statistics.

## Run
Backend:
```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```
Frontend:
```bash
cd frontend
npm install
# set VITE_API_BASE_URL=http://127.0.0.1:8000 in frontend/.env
npm run dev
```
API docs: http://127.0.0.1:8000/docs

Install `backend/requirements-ml.txt` to enable the optional LSTM engine. TensorFlow is intentionally excluded from the default lightweight Render install.

## Render
The root `render.yaml` defines the FastAPI API and React static site. Review the service URLs and set `VITE_API_BASE_URL` to the deployed API URL.

## Data sources to evaluate
FAOSTAT https://www.fao.org/faostat/ · USDA PSD https://apps.fas.usda.gov/psdonline/ · World Bank https://data.worldbank.org/ · UN Comtrade https://comtradeplus.un.org/ · Open-Meteo https://open-meteo.com/ · OpenStreetMap https://www.openstreetmap.org/
Check coverage, licenses, attribution and units before importing. Record source URL, retrieval date, geography, currency and measurement unit for every dataset.
