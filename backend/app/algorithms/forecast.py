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
