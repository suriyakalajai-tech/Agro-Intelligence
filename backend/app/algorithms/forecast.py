from __future__ import annotations

def run_forecast(crop: str = "Rice", horizon: int = 6):
    import numpy as np
    import pandas as pd
    from xgboost import XGBRegressor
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
    import numpy as np
    import pandas as pd
    from xgboost import XGBRegressor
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


def run_lstm_forecast_from_records(records: list[dict], horizon: int = 5):
    import numpy as np
    """Small NumPy LSTM trained on annual observations; no TensorFlow/PyTorch dependency."""
    if not 1 <= horizon <= 10:
        raise ValueError("horizon must be between 1 and 10.")
    clean = []
    for row in records:
        try:
            year, value = int(row.get("year")), float(row.get("value"))
        except (TypeError, ValueError):
            continue
        if np.isfinite(value) and value >= 0:
            clean.append((year, value))
    series = sorted({year: value for year, value in clean}.items())
    if len(series) < 12:
        raise ValueError("LSTM requires at least 12 distinct annual observations.")
    years = np.array([p[0] for p in series], dtype=int)
    raw = np.array([p[1] for p in series], dtype=float)
    scale = max(float(np.std(raw)), 1.0)
    mean = float(np.mean(raw))
    values = (raw - mean) / scale
    window, hidden = 5, 8
    rng = np.random.default_rng(41)
    W = rng.normal(0, .12, (4 * hidden, hidden + 1))
    b = np.zeros(4 * hidden)
    V = rng.normal(0, .12, hidden)
    bo = 0.0

    def sigmoid(z):
        return 1.0 / (1.0 + np.exp(-np.clip(z, -35, 35)))

    def forward(seq):
        h = np.zeros(hidden); cell = np.zeros(hidden); cache = []
        for x in seq:
            joined = np.concatenate([h, [x]])
            gates = W @ joined + b
            ii, ff, oo, gg = np.split(gates, 4)
            ii, ff, oo, gg = sigmoid(ii), sigmoid(ff), sigmoid(oo), np.tanh(gg)
            prev_cell = cell.copy()
            cell = ff * cell + ii * gg
            prev_h = h.copy()
            h = oo * np.tanh(cell)
            cache.append((joined, ii, ff, oo, gg, prev_cell, cell.copy(), prev_h))
        return float(V @ h + bo), cache

    split = max(window + 2, int(len(values) * .8))
    if split >= len(values):
        split = len(values) - 1
    train_pairs = [(values[i-window:i], values[i]) for i in range(window, split)]
    test_pairs = [(values[i-window:i], values[i]) for i in range(split, len(values))]
    if len(train_pairs) < 3 or not test_pairs:
        raise ValueError("Not enough observations for a chronological LSTM evaluation.")

    learning_rate = .012
    for _ in range(100):
        for seq, target in train_pairs:
            pred, cache = forward(seq)
            dy = 2.0 * (pred - target)
            dV = dy * cache[-1][3] * np.tanh(cache[-1][6])
            dbo_grad = dy
            dh_next = V * dy
            dc_next = np.zeros(hidden)
            dW = np.zeros_like(W); db = np.zeros_like(b)
            for joined, ii, ff, oo, gg, prev_cell, cell, prev_h in reversed(cache):
                tanh_cell = np.tanh(cell)
                do = dh_next * tanh_cell
                dc = dc_next + dh_next * oo * (1 - tanh_cell ** 2)
                df = dc * prev_cell
                di = dc * gg
                dg = dc * ii
                dz = np.concatenate([
                    di * ii * (1 - ii), df * ff * (1 - ff),
                    do * oo * (1 - oo), dg * (1 - gg ** 2)
                ])
                dW += np.outer(dz, joined); db += dz
                dh_next = W[:, :hidden].T @ dz
                dc_next = dc * ff
            np.clip(dW, -2, 2, out=dW); np.clip(db, -2, 2, out=db)
            np.clip(dV, -2, 2, out=dV)
            W -= learning_rate * dW; b -= learning_rate * db
            V -= learning_rate * dV; bo -= learning_rate * dbo_grad

    errors = []
    for seq, target in test_pairs:
        pred, _ = forward(seq)
        errors.append((pred * scale + mean, target * scale + mean))
    mae = float(np.mean([abs(a-b) for a,b in errors]))
    rmse = float(np.sqrt(np.mean([(a-b)**2 for a,b in errors])))
    history = list(values)
    forecast = []
    for step in range(horizon):
        pred, _ = forward(history[-window:])
        estimate = max(0.0, pred * scale + mean)
        history.append((estimate - mean) / scale)
        forecast.append({"year": int(years[-1]) + step + 1, "value": round(estimate, 3)})
    return {
        "model": "LSTM (NumPy)", "target": "FAOSTAT crop production",
        "unit": records[0].get("unit") or "provider unit",
        "history": [{"year": int(y), "value": round(float(v), 3)} for y,v in series],
        "forecast": forecast, "metrics": {"mae": round(mae, 3), "rmse": round(rmse, 3)},
        "evaluation": "Chronological holdout; one-step historical validation",
        "quality": "TRAINED ON REAL FAOSTAT OBSERVATIONS",
        "limitations": "Compact single-layer LSTM trained on annual country-level data; results depend on sample length and quality.",
    }
