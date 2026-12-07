from sklearn.cluster import DBSCAN
from sklearn.preprocessing import StandardScaler
import numpy as np
def cluster(df,mode="geographic",eps=.8,min_samples=2):
    if mode=="geographic":
        lat=np.radians(df.lat.to_numpy()); lon=np.radians(df.lon.to_numpy())
        lat0=float(np.mean(lat)); km=np.c_[lon*np.cos(lat0)*6371,lat*6371]
        x=StandardScaler().fit_transform(km)
    elif mode=="market":
        x=StandardScaler().fit_transform(df[["lat","lon","price_usd_tonne","demand_tonnes","supply_tonnes"]])
    else: raise ValueError("mode must be geographic or market")
    out=df.copy(); out["cluster"]=DBSCAN(eps=eps,min_samples=min_samples).fit_predict(x)
    return out
