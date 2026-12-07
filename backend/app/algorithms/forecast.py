from __future__ import annotations
import numpy as np
import pandas as pd
from xgboost import XGBRegressor

def run_forecast(crop: str = "Rice", horizon: int = 6):
    # Deterministic synthetic monthly series for a reproducible UI demonstration.
    rng = np.random.default_rng(23)
    n = 48
    t = np.arange(n)
    base = {"Rice": 390, "Wheat": 275, "Maize": 215}.get(crop, 300)
    seasonal = 11 * np.sin(2 * np.pi * t / 12)
    noise = rng.normal(0, 4, n)
    values = base + 0.34 * t + seasonal + noise
    frame = pd.DataFrame({"month": t, "lag1": pd.Series(values).shift(1), "lag2": pd.Series(values).shift(2), "lag3": pd.Series(values).shift(3), "month_sin": np.sin(2*np.pi*t/12), "month_cos": np.cos(2*np.pi*t/12), "target": values}).dropna()
    features = ["month", "lag1", "lag2", "lag3", "month_sin", "month_cos"]
    split = int(len(frame) * .8)
    model = XGBRegressor(n_estimators=160, max_depth=3, learning_rate=.035, subsample=.9, colsample_bytree=.9, objective="reg:squarederror", random_state=23)
    model.fit(frame.iloc[:split][features], frame.iloc[:split]["target"])
    test = frame.iloc[split:]
    predicted = model.predict(test[features])
    mae = float(np.mean(np.abs(predicted - test["target"].to_numpy())))
    rmse = float(np.sqrt(np.mean((predicted - test["target"].to_numpy()) ** 2)))
    # Refit on the complete available demo history before recursive projection.
    model.fit(frame[features], frame["target"])
    history = list(values)
    forecast = []
    for step in range(horizon):
        idx = n + step
        row = pd.DataFrame([{
            "month": idx, "lag1": history[-1], "lag2": history[-2], "lag3": history[-3],
            "month_sin": np.sin(2*np.pi*idx/12), "month_cos": np.cos(2*np.pi*idx/12)
        }])
        estimate = float(model.predict(row[features])[0])
        history.append(estimate)
        forecast.append({"period": f"M+{step+1}", "value": round(estimate, 2)})
    history_points = [{"period": f"M-{n-i}", "value": round(float(v), 2)} for i, v in enumerate(values[-12:])]
    return {"crop": crop, "model": "XGBoost", "unit": "illustrative USD / tonne", "history": history_points, "forecast": forecast, "metrics": {"mae": round(mae, 2), "rmse": round(rmse, 2)}, "quality": "DEMO — synthetic training series", "note": "Forecast and validation metrics are demonstrations on generated data, not market predictions."}


def run_forecast_from_records(records: list[dict], horizon: int = 5):
    """Train/evaluate XGBoost on annual FAOSTAT observations, never synthetic fallback."""
    if not 1 <= horizon <= 10:
        raise ValueError("horizon must be between 1 and 10.")
    clean = []
    for row in records:
        try:
            year = int(row.get("year"))
            value = float(row.get("value"))
        except (TypeError, ValueError):
            continue
        if np.isfinite(value) and value >= 0:
            clean.append((year, value))
    series = sorted({year: value for year, value in clean}.items())
    if len(series) < 8:
        raise ValueError("At least 8 distinct annual observations are required for a defensible time-ordered evaluation.")
    years = np.array([x[0] for x in series], dtype=float)
    values = np.array([x[1] for x in series], dtype=float)
    rows = []
    for i in range(3, len(series)):
        rows.append([years[i], values[i-1], values[i-2], values[i-3], values[i]])
    frame = pd.DataFrame(rows, columns=["year", "lag1", "lag2", "lag3", "target"])
    features = ["year", "lag1", "lag2", "lag3"]
    split = max(5, int(len(frame) * .8))
    if split >= len(frame):
        split = len(frame) - 1
    train, test = frame.iloc[:split], frame.iloc[split:]
    model = XGBRegressor(n_estimators=180, max_depth=2, learning_rate=.03,
        subsample=1, colsample_bytree=1, objective="reg:squarederror",
        random_state=42, n_jobs=1)
    model.fit(train[features], train["target"])
    predicted = model.predict(test[features])
    actual = test["target"].to_numpy()
    mae = float(np.mean(np.abs(predicted - actual)))
    rmse = float(np.sqrt(np.mean((predicted - actual) ** 2)))
    model.fit(frame[features], frame["target"])
    history = list(values)
    output = []
    for step in range(horizon):
        next_year = int(years[-1]) + step + 1
        row = pd.DataFrame([{"year": next_year, "lag1": history[-1],
            "lag2": history[-2], "lag3": history[-3]}])
        estimate = max(0.0, float(model.predict(row[features])[0]))
        history.append(estimate)
        output.append({"year": next_year, "value": round(estimate, 3)})
    return {
        "model": "XGBoost", "target": "FAOSTAT crop production",
        "unit": series and records[0].get("unit") or "provider unit",
        "history": [{"year": int(y), "value": round(float(v), 3)} for y, v in series],
        "forecast": output, "metrics": {"mae": round(mae, 3), "rmse": round(rmse, 3)},
        "evaluation": "Chronological holdout; metrics measured on historical observations",
        "quality": "TRAINED ON REAL FAOSTAT OBSERVATIONS",
        "limitations": "Annual country-level series; forecast is an analytical estimate, not an official FAO projection.",
    }
