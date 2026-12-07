from pathlib import Path
from io import StringIO
import os, pandas as pd
from fastapi import FastAPI,HTTPException,Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from app.algorithms.forecast import xgb_forecast,lstm_forecast
from app.algorithms.market import cluster
from app.algorithms.routes import route,EDGES

df=pd.read_csv(Path(__file__).parent/"data"/"markets.csv")
app=FastAPI(title="AGRO Intelligence API",version="0.1.0",
 description="Agricultural forecasting, market clustering and route optimization. Seed records are demo data.")
origins=[v.strip() for v in os.getenv("CORS_ORIGINS","*").split(",") if v.strip()]
app.add_middleware(CORSMiddleware,allow_origins=origins,allow_methods=["*"],allow_headers=["*"])
@app.get("/")
def root(): return {"name":"AGRO Intelligence API","data_status":"DEMO_DATA","docs":"/docs"}
@app.get("/health")
def health(): return {"status":"ok"}
@app.get("/api/overview")
def overview():
 return {"data_status":"DEMO_DATA","market_count":len(df),"countries":df.country.nunique(),
 "continents":df.continent.nunique(),"crops":sorted(df.crop.unique()),"markets":df.to_dict("records"),
 "notice":"All bundled records are illustrative demonstration data."}
@app.get("/api/markets")
def markets(crop:str|None=None,continent:str|None=None,search:str|None=None):
 d=df.copy()
 if crop:d=d[d.crop.str.casefold()==crop.casefold()]
 if continent:d=d[d.continent.str.casefold()==continent.casefold()]
 if search:d=d[d.astype(str).apply(lambda c:c.str.contains(search,case=False,na=False)).any(axis=1)]
 return {"data_status":"DEMO_DATA","count":len(d),"items":d.to_dict("records")}
@app.get("/api/forecast")
def forecast(crop:str="Wheat",model:str="xgboost",horizon:int=Query(6,ge=1,le=18)):
 try:
  if model.lower()=="xgboost":return xgb_forecast(crop,horizon)
  if model.lower()=="lstm":return lstm_forecast(crop,horizon)
  raise HTTPException(400,"model must be xgboost or lstm")
 except RuntimeError as e:raise HTTPException(503,str(e))
 except Exception as e:raise HTTPException(400,str(e))
@app.get("/api/clusters")
def clusters(mode:str="geographic",eps:float=Query(.8,gt=0,le=5),min_samples:int=Query(2,ge=2,le=10)):
 try:
  d=cluster(df,mode,eps,min_samples)
  return {"data_status":"DEMO_DATA","mode":mode,"cluster_count":len(set(d.cluster)-{-1}),
   "noise_count":int((d.cluster==-1).sum()),"items":d.to_dict("records")}
 except Exception as e:raise HTTPException(400,str(e))
@app.get("/api/route")
def route_api(origin:str,destination:str,weight:str="distance"):
 try:return route(origin,destination,weight)
 except Exception as e:raise HTTPException(400,str(e))
@app.get("/api/route/nodes")
def nodes():return {"nodes":sorted({n for e in EDGES for n in e[:2]}),"data_status":"DEMO_NETWORK"}
@app.get("/api/export/markets.csv")
def export():
 s=StringIO();df.to_csv(s,index=False);s.seek(0)
 return StreamingResponse(iter([s.getvalue()]),media_type="text/csv",
  headers={"Content-Disposition":"attachment; filename=agro-demo-markets.csv"})
