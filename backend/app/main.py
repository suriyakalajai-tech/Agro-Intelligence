from __future__ import annotations
import csv, io, os
from pathlib import Path
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, RedirectResponse
from pydantic import BaseModel, Field
from app.algorithms.forecast import run_forecast, run_forecast_from_records, run_lstm_forecast_from_records
from app.algorithms.market import cluster_markets
from app.algorithms.routes import shortest_route, NODES
from app.reporting import DataValidationError, build_market_report, parse_market_csv, render_market_pdf
from app.data_sources import DATA_SOURCES, world_bank_indicator, historical_weather, nasa_power_daily, faostat_crop_production

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "markets.csv"
app = FastAPI(title="AGRO Intelligence API", version="1.0.0", description="Agricultural forecast, market clustering and route demonstration API")
origins = os.getenv("CORS_ORIGINS", "*")
app.add_middleware(CORSMiddleware, allow_origins=["*"] if origins == "*" else origins.split(","), allow_credentials=False, allow_methods=["*"], allow_headers=["*"])

def load_markets():
    with DATA.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


@app.get("/", include_in_schema=False)
def home():
    # Send visitors who open the API host directly to the actual AGRO web application.
    return RedirectResponse(url=os.getenv("FRONTEND_URL", "https://agro-intelligence-mfoi.onrender.com"), status_code=307)

@app.get("/health")
def health():
    return {"status":"ok","service":"AGRO Intelligence API"}

@app.get("/api/overview")
def overview():
    rows=load_markets()
    surplus=sum(max(0,float(r["supply_tonnes"])-float(r["demand_tonnes"])) for r in rows)
    shortage=sum(max(0,float(r["demand_tonnes"])-float(r["supply_tonnes"])) for r in rows)
    return {"markets":len(rows),"countries":len(set(r["country"] for r in rows)),"crops":len(set(r["crop"] for r in rows)),"surplus_tonnes":round(surplus),"shortage_tonnes":round(shortage),"quality":"DEMO DATA"}

@app.get("/api/markets")
def markets(crop: str | None = None, country: str | None = None):
    rows=load_markets()
    if crop: rows=[r for r in rows if r["crop"].lower()==crop.lower()]
    if country: rows=[r for r in rows if r["country"].lower()==country.lower()]
    for r in rows:
        for k in ("latitude","longitude","supply_tonnes","demand_tonnes","price_usd_tonne"): r[k]=float(r[k])
    return {"items":rows,"quality":"DEMO DATA","count":len(rows)}

@app.get("/api/forecast")
def forecast(crop: str = "Rice", horizon: int = Query(6,ge=1,le=12)):
    try: return run_forecast(crop,horizon)
    except Exception as exc: raise HTTPException(500, f"Forecast failed: {exc}")

class ClusterAnalysisRequest(BaseModel):
    markets: list[dict] = Field(min_length=2, max_length=500)
    mode: str = Field(default="geographic", pattern="^(geographic|market)$")
    eps: float = Field(default=0.9, gt=0, le=5)
    min_samples: int = Field(default=2, ge=2, le=10)


@app.post("/api/clusters/analyze")
def analyze_uploaded_markets(req: ClusterAnalysisRequest):
    required = {"market_id", "latitude", "longitude", "supply_tonnes", "demand_tonnes", "price_usd_tonne"}
    normalized = []
    try:
        for item in req.markets:
            missing = required - set(item)
            if missing:
                raise ValueError("Missing market fields: " + ", ".join(sorted(missing)))
            row = dict(item)
            for key in ("latitude", "longitude", "supply_tonnes", "demand_tonnes", "price_usd_tonne"):
                row[key] = float(row[key])
                if not __import__("math").isfinite(row[key]):
                    raise ValueError(f"{key} must be finite.")
            if not -90 <= row["latitude"] <= 90 or not -180 <= row["longitude"] <= 180:
                raise ValueError("Coordinates are outside geographic bounds.")
            if any(row[k] < 0 for k in ("supply_tonnes", "demand_tonnes", "price_usd_tonne")):
                raise ValueError("Supply, demand and price cannot be negative.")
            normalized.append(row)
        return {"items": cluster_markets(normalized, req.mode, req.eps, req.min_samples),
                "mode": req.mode, "quality": "CURRENT WORKSPACE DATA — DEMONSTRATION OR USER-IMPORTED"}
    except (ValueError, TypeError) as exc:
        raise HTTPException(422, str(exc))


@app.get("/api/clusters")
def clusters(mode: str = "geographic", eps: float = Query(.9,gt=0,le=5), min_samples: int = Query(2,ge=2,le=10)):
    if mode not in ("geographic","market"): raise HTTPException(400,"mode must be geographic or market")
    rows=load_markets()
    for r in rows:
        for k in ("latitude","longitude","supply_tonnes","demand_tonnes","price_usd_tonne"): r[k]=float(r[k])
    return {"items":cluster_markets(rows,mode,eps,min_samples),"mode":mode,"quality":"DEMO DATA"}

class ProfitRequest(BaseModel):
    quantity_tonnes: float = Field(gt=0, le=100000000)
    selling_price_per_tonne: float = Field(ge=0, le=100000000)
    production_cost_per_tonne: float = Field(ge=0, le=100000000)
    logistics_cost_total: float = Field(ge=0, le=1000000000000)
    other_cost_total: float = Field(default=0, ge=0, le=1000000000000)
    currency: str = Field(default="USD", min_length=3, max_length=3)


@app.post("/api/profitability")
def profitability(req: ProfitRequest):
    revenue = req.quantity_tonnes * req.selling_price_per_tonne
    production_cost = req.quantity_tonnes * req.production_cost_per_tonne
    total_cost = production_cost + req.logistics_cost_total + req.other_cost_total
    profit = revenue - total_cost
    return {
        "currency": req.currency.upper(), "quantity_tonnes": req.quantity_tonnes,
        "revenue": round(revenue, 2), "production_cost": round(production_cost, 2),
        "logistics_cost": round(req.logistics_cost_total, 2),
        "other_cost": round(req.other_cost_total, 2), "total_cost": round(total_cost, 2),
        "estimated_profit": round(profit, 2),
        "margin_percent": round((profit / revenue) * 100, 2) if revenue else None,
        "quality": "USER-ENTERED ASSUMPTIONS — NOT A MARKET QUOTE"
    }


class RouteRequest(BaseModel):
    source: str
    target: str
    weight: str = Field(default="distance", pattern="^(distance|time|cost)$")

@app.post("/api/route")
def route(req: RouteRequest):
    try: return shortest_route(req.source,req.target,req.weight)
    except ValueError as exc: raise HTTPException(400,str(exc))

@app.get("/api/route/nodes")
def route_nodes():
    return {"nodes":[{"name":n,"latitude":p[0],"longitude":p[1]} for n,p in NODES.items()]}


@app.get("/api/data/sources")
def data_sources():
    """Catalogue of public datasets, access requirements, coverage and licence notes."""
    return {"items": DATA_SOURCES, "count": len(DATA_SOURCES),
            "policy": "Provider data is kept separate from illustrative demo records until normalized and validated."}


@app.get("/api/data/world-bank/{indicator}")
def world_bank_data(indicator: str, country: str = "all",
                    start_year: int = Query(2000, ge=1960),
                    end_year: int = Query(2026, ge=1960)):
    try:
        return world_bank_indicator(indicator, country=country,
                                    start_year=start_year, end_year=end_year)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    except Exception as exc:
        raise HTTPException(502, f"World Bank data provider unavailable: {exc}")


@app.get("/api/data/weather")
def weather_data(latitude: float = Query(..., ge=-90, le=90),
                 longitude: float = Query(..., ge=-180, le=180),
                 start_date: str = Query(...), end_date: str = Query(...)):
    try:
        return historical_weather(latitude, longitude, start_date, end_date)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    except Exception as exc:
        raise HTTPException(502, f"Historical weather provider unavailable: {exc}")


@app.post("/api/data/validate")
async def validate_uploaded_data(request: Request):
    raw = await request.body()
    try:
        result = parse_market_csv(raw)
    except DataValidationError as exc:
        raise HTTPException(422, {"valid": False, "errors": exc.errors})
    return {"valid": not result["errors"], "row_count": result["row_count"],
            "duplicate_count": result["duplicate_count"], "warnings": result["warnings"],
            "errors": result["errors"], "preview": result["records"][:10],
            "records": result["records"],
            "quality": "USER-SUPPLIED — VALIDATED; import applies to this browser workspace only"}


@app.post("/api/reports/markets")
def market_report(payload: dict | None = None):
    payload = payload or {}
    rows = payload.get("records") if isinstance(payload.get("records"), list) else load_markets()
    try:
        report = build_market_report(rows, start_date=payload.get("start_date"),
            end_date=payload.get("end_date"), filters=payload.get("filters", {}),
            source=payload.get("source", "Bundled illustrative demo dataset"), status=payload.get("status", "DRAFT"),
            organization=payload.get("organization", "AGRO Intelligence"),
            confidentiality=payload.get("confidentiality", "INTERNAL USE ONLY"))
        return report
    except DataValidationError as exc:
        raise HTTPException(422, {"valid": False, "errors": exc.errors})


@app.post("/api/reports/markets.pdf")
def market_report_pdf(payload: dict | None = None):
    payload = payload or {}
    rows = payload.get("records") if isinstance(payload.get("records"), list) else load_markets()
    try:
        report = build_market_report(rows, start_date=payload.get("start_date"),
            end_date=payload.get("end_date"), filters=payload.get("filters", {}),
            source=payload.get("source", "Bundled illustrative demo dataset"), status=payload.get("status", "DRAFT"),
            organization=payload.get("organization", "AGRO Intelligence"),
            confidentiality=payload.get("confidentiality", "INTERNAL USE ONLY"))
        pdf = render_market_pdf(report)
        return StreamingResponse(io.BytesIO(pdf), media_type="application/pdf",
            headers={"Content-Disposition": 'attachment; filename="agro-market-report.pdf"'})
    except DataValidationError as exc:
        raise HTTPException(422, {"valid": False, "errors": exc.errors})


@app.get("/api/export/markets.csv")
def export_markets():
    output=io.StringIO()
    rows=load_markets()
    writer=csv.DictWriter(output,fieldnames=rows[0].keys()); writer.writeheader(); writer.writerows(rows)
    output.seek(0)
    return StreamingResponse(iter([output.getvalue()]),media_type="text/csv",headers={"Content-Disposition":"attachment; filename=agro-demo-markets.csv"})


@app.get("/api/data/nasa-power")
def nasa_power_data(latitude: float = Query(..., ge=-90, le=90),
                    longitude: float = Query(..., ge=-180, le=180),
                    start_date: str = Query(...), end_date: str = Query(...),
                    parameters: str = Query("T2M,PRECTOTCORR")):
    try:
        return nasa_power_daily(latitude, longitude, start_date, end_date, parameters)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    except Exception as exc:
        raise HTTPException(502, f"NASA POWER provider unavailable: {exc}")


@app.get("/api/data/faostat/production")
def faostat_production_data(area_code: str = Query("5000"),
                            item_code: str = Query("27"),
                            element_code: str = Query("5510"),
                            start_year: int = Query(2000, ge=1961),
                            end_year: int = Query(2026, ge=1961),
                            limit: int = Query(1000, ge=1, le=10000)):
    try:
        return faostat_crop_production(area_code, item_code, start_year=start_year,
            end_year=end_year, element_code=element_code, limit=limit)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    except Exception as exc:
        raise HTTPException(502, f"FAOSTAT provider unavailable: {exc}")



@app.get("/api/demo/forecast")
def demo_forecast(crop: str = "Rice", model: str = "xgboost",
                  horizon: int = Query(5, ge=1, le=10)):
    """Reproducible model demonstration using explicitly generated annual sample observations."""
    if crop not in ("Rice", "Wheat", "Maize"):
        raise HTTPException(422, "crop must be Rice, Wheat or Maize")
    if model not in ("xgboost", "lstm"):
        raise HTTPException(422, "model must be xgboost or lstm")
    base = {"Rice": 480000000, "Wheat": 760000000, "Maize": 1100000000}[crop]
    factor = {"Rice": 1.0, "Wheat": 1.6, "Maize": 2.2}[crop]
    records = []
    for index, year in enumerate(range(2000, 2025)):
        value = base * (1 + 0.018 * index + 0.025 * __import__("math").sin(index * 0.72)
                        + 0.008 * __import__("math").cos(index * 0.31)) * factor
        records.append({"year": year, "value": round(value, 2), "unit": "tonnes"})
    try:
        result = (run_lstm_forecast_from_records(records, horizon) if model == "lstm"
                  else run_forecast_from_records(records, horizon))
        result["crop"] = crop
        result["quality"] = "DEMONSTRATION DATA — GENERATED OBSERVATIONS; NOT OFFICIAL FAOSTAT DATA"
        result["source"] = "Deterministic AGRO demonstration dataset"
        result["note"] = ("This run demonstrates the " + result["model"] +
                          " pipeline using generated annual observations. Metrics are for demonstration only.")
        result["limitations"] = "Generated sample history is not a real-world crop production series or official forecast."
        return result
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@app.get("/api/demo/data/population")
def demo_population_data():
    countries = [
        ("India", 1320000000), ("China", 1370000000), ("United States", 320000000),
        ("Brazil", 205000000), ("Indonesia", 258000000), ("Nigeria", 181000000),
    ]
    items = [{"country": name, "year": year,
              "value": round(base * (1 + 0.012 * (year - 2015)), 0)}
             for name, base in countries for year in range(2015, 2025)]
    return {"source": "AGRO generated demonstration population series", "items": items,
            "count": len(items), "quality": "DEMO ONLY — NOT WORLD BANK OBSERVATIONS",
            "unit": "people", "retrieved_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat()}


@app.get("/api/demo/data/production")
def demo_production_data(crop: str = "Rice"):
    if crop not in ("Rice", "Wheat", "Maize"):
        raise HTTPException(422, "crop must be Rice, Wheat or Maize")
    base = {"Rice": 480000000, "Wheat": 760000000, "Maize": 1100000000}[crop]
    items = [{"year": year, "crop": crop,
              "value": round(base * (1 + .018 * (year - 2000)
                         + .025 * __import__("math").sin((year - 2000) * .72)), 2),
              "unit": "tonnes"} for year in range(2000, 2025)]
    return {"source": "AGRO generated demonstration production series", "items": items,
            "count": len(items), "quality": "DEMO ONLY — NOT FAOSTAT OBSERVATIONS",
            "retrieved_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat()}


@app.get("/api/forecast/faostat")
def faostat_forecast(area_code: str = Query("5000"),
                     item_code: str = Query("27"),
                     element_code: str = Query("5510"),
                     start_year: int = Query(1990, ge=1961),
                     end_year: int = Query(2026, ge=1961),
                     horizon: int = Query(5, ge=1, le=10)):
    try:
        dataset = faostat_crop_production(area_code, item_code, start_year=start_year,
            end_year=end_year, element_code=element_code, limit=10000)
        result = run_forecast_from_records(dataset["items"], horizon)
        result["dataset"] = {"source": dataset["source"], "source_url": dataset["source_url"],
            "retrieved_at": dataset["retrieved_at"], "filters": dataset["filters"]}
        return result
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    except Exception as exc:
        raise HTTPException(502, f"FAOSTAT forecasting unavailable: {exc}")


class IntegratedAnalysisRequest(BaseModel):
    markets: list[dict] = Field(min_length=2, max_length=500)
    source: str
    target: str
    cluster_mode: str = Field(default="market", pattern="^(geographic|market)$")
    cluster_eps: float = Field(default=0.9, gt=0, le=5)
    min_samples: int = Field(default=2, ge=2, le=10)
    quantity_tonnes: float = Field(default=0, ge=0, le=100000000)
    selling_price_per_tonne: float = Field(default=0, ge=0, le=100000000)
    production_cost_per_tonne: float = Field(default=0, ge=0, le=100000000)
    logistics_cost_total: float = Field(default=0, ge=0, le=1000000000000)


@app.post("/api/workflow/integrated-analysis")
def integrated_analysis(req: IntegratedAnalysisRequest):
    """Run market clustering, supply-gap analysis, route optimization and optional margin calculation.

    Market inputs must come from a validated real dataset or be explicitly labelled demo.
    """
    required = {"market_id", "latitude", "longitude", "supply_tonnes", "demand_tonnes", "price_usd_tonne"}
    normalized = []
    try:
        for item in req.markets:
            missing = required - set(item)
            if missing:
                raise ValueError(f"Market record missing fields: {', '.join(sorted(missing))}")
            row = dict(item)
            for key in ("latitude", "longitude", "supply_tonnes", "demand_tonnes", "price_usd_tonne"):
                row[key] = float(row[key])
                if not __import__("math").isfinite(row[key]):
                    raise ValueError(f"{key} must be finite.")
            if not -90 <= row["latitude"] <= 90 or not -180 <= row["longitude"] <= 180:
                raise ValueError("Market coordinates are outside geographic bounds.")
            if row["supply_tonnes"] < 0 or row["demand_tonnes"] < 0 or row["price_usd_tonne"] < 0:
                raise ValueError("Supply, demand and price cannot be negative.")
            normalized.append(row)
        clustered = cluster_markets(normalized, req.cluster_mode, req.cluster_eps, req.min_samples)
        surplus = sorted(
            [{"market_id": r["market_id"], "surplus_tonnes": round(r["supply_tonnes"]-r["demand_tonnes"], 2)}
             for r in normalized if r["supply_tonnes"] > r["demand_tonnes"]],
            key=lambda x: x["surplus_tonnes"], reverse=True)
        shortages = sorted(
            [{"market_id": r["market_id"], "shortage_tonnes": round(r["demand_tonnes"]-r["supply_tonnes"], 2)}
             for r in normalized if r["demand_tonnes"] > r["supply_tonnes"]],
            key=lambda x: x["shortage_tonnes"], reverse=True)
        route_result = shortest_route(req.source, req.target, "distance")
        profitability_result = None
        if req.quantity_tonnes > 0:
            revenue = req.quantity_tonnes * req.selling_price_per_tonne
            cost = req.quantity_tonnes * req.production_cost_per_tonne + req.logistics_cost_total
            profitability_result = {
                "currency": "USD", "revenue": round(revenue, 2),
                "total_cost": round(cost, 2), "estimated_profit": round(revenue-cost, 2),
                "margin_percent": round((revenue-cost)/revenue*100, 2) if revenue else None,
                "quality": "USER-SUPPLIED ASSUMPTIONS — NOT A VERIFIED MARKET QUOTE",
            }
        return {
            "workflow": ["validated_market_input", "DBSCAN_market_clusters",
                         "supply_surplus_shortage", "Dijkstra_route", "optional_profitability"],
            "clusters": clustered, "surplus_markets": surplus, "shortage_markets": shortages,
            "route": route_result, "profitability": profitability_result,
            "quality": "INPUT-DEPENDENT; route graph remains illustrative; do not interpret demo inputs as live market intelligence",
        }
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@app.get("/api/forecast/faostat/lstm")
def faostat_lstm_forecast(area_code: str = Query("5000"),
                          item_code: str = Query("27"),
                          element_code: str = Query("5510"),
                          start_year: int = Query(1990, ge=1961),
                          end_year: int = Query(2026, ge=1961),
                          horizon: int = Query(5, ge=1, le=10)):
    try:
        dataset = faostat_crop_production(area_code, item_code, start_year=start_year,
            end_year=end_year, element_code=element_code, limit=10000)
        result = run_lstm_forecast_from_records(dataset["items"], horizon)
        result["dataset"] = {"source": dataset["source"], "source_url": dataset["source_url"],
            "retrieved_at": dataset["retrieved_at"], "filters": dataset["filters"]}
        return result
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    except Exception as exc:
        raise HTTPException(502, f"FAOSTAT LSTM forecasting unavailable: {exc}")
