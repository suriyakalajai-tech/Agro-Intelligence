from __future__ import annotations

def cluster_markets(records: list[dict], mode: str = "geographic", eps: float = .9, min_samples: int = 2):
    import pandas as pd
    from sklearn.cluster import DBSCAN
    from sklearn.preprocessing import StandardScaler
    frame = pd.DataFrame(records)
    if frame.empty:
        return []
    if mode == "market":
        cols = ["latitude", "longitude", "supply_tonnes", "demand_tonnes", "price_usd_tonne"]
        x = frame[cols].astype(float).copy()
        x[["supply_tonnes", "demand_tonnes", "price_usd_tonne"]] = StandardScaler().fit_transform(x[["supply_tonnes", "demand_tonnes", "price_usd_tonne"]])
        x[["latitude", "longitude"]] = x[["latitude", "longitude"]] / 20
    else:
        x = frame[["latitude", "longitude"]].astype(float).copy()
        x[["latitude", "longitude"]] = x[["latitude", "longitude"]] / 20
    labels = DBSCAN(eps=eps, min_samples=min_samples).fit_predict(x)
    output = []
    for row, label in zip(records, labels):
        output.append({**row, "cluster": int(label), "balance_tonnes": round(float(row["supply_tonnes"]) - float(row["demand_tonnes"]), 1), "status": "Surplus" if float(row["supply_tonnes"]) >= float(row["demand_tonnes"]) else "Shortage"})
    return output
