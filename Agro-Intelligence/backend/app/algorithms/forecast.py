import numpy as np, pandas as pd
from xgboost import XGBRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error

def series_for(crop):
    seed=sum(map(ord,crop)); rng=np.random.default_rng(seed)
    n=60; dates=pd.date_range("2021-01-01",periods=n,freq="MS")
    vals=260+seed%80+np.linspace(0,25,n)+20*np.sin(2*np.pi*np.arange(n)/12)+rng.normal(0,7,n)
    return pd.DataFrame({"date":dates,"value":np.maximum(vals,20)})

def features(df):
    x=pd.DataFrame(index=df.index)
    x["month"]=df.date.dt.month; x["time"]=np.arange(len(df))
    for lag in [1,2,3,6,12]: x[f"lag{lag}"]=df.value.shift(lag)
    x["mean3"]=df.value.shift().rolling(3).mean()
    return x

def xgb_forecast(crop,horizon):
    df=series_for(crop); x=features(df).join(df.value).dropna(); split=int(len(x)*.8)
    model=XGBRegressor(n_estimators=150,max_depth=3,learning_rate=.04,
      objective="reg:squarederror",random_state=42,n_jobs=1)
    model.fit(x.iloc[:split].drop(columns="value"),x.iloc[:split].value)
    test=x.iloc[split:]; pred=model.predict(test.drop(columns="value"))
    mae=float(mean_absolute_error(test.value,pred))
    rmse=float(np.sqrt(mean_squared_error(test.value,pred)))
    hist=df.copy(); future=[]
    for _ in range(horizon):
        date=hist.date.iloc[-1]+pd.offsets.MonthBegin(1)
        temp=pd.concat([hist,pd.DataFrame({"date":[date],"value":[np.nan]})],ignore_index=True)
        row=features(temp).iloc[[-1]].fillna(0)
        value=float(model.predict(row)[0])
        future.append({"date":date.strftime("%Y-%m"),"value":round(value,2)})
        hist=pd.concat([hist,pd.DataFrame({"date":[date],"value":[value]})],ignore_index=True)
    return {"crop":crop,"model":"XGBoost","data_status":"DEMO_SYNTHETIC",
      "unit":"illustrative index, not a market quote","metrics":{"mae":round(mae,2),"rmse":round(rmse,2)},
      "history":[{"date":d.strftime("%Y-%m"),"value":round(float(v),2)} for d,v in zip(df.date,df.value)][-24:],
      "forecast":future}

def lstm_forecast(crop,horizon):
    try:
        from tensorflow.keras import Sequential
        from tensorflow.keras.layers import LSTM,Dense
    except Exception as e:
        raise RuntimeError("LSTM unavailable: install backend/requirements-ml.txt to add TensorFlow.") from e
    df=series_for(crop); a=df.value.to_numpy(dtype="float32")
    mu,sd=float(a.mean()),float(a.std() or 1); z=(a-mu)/sd; w=12
    X=np.array([z[i-w:i] for i in range(w,len(z))]); y=z[w:]; cut=int(.8*len(X))
    net=Sequential([LSTM(24,input_shape=(w,1)),Dense(1)]); net.compile(optimizer="adam",loss="mse")
    net.fit(X[:cut,:,None],y[:cut],epochs=15,batch_size=8,verbose=0)
    p=net.predict(X[cut:,:,None],verbose=0).ravel()*sd+mu; actual=y[cut:]*sd+mu
    seq=list(z[-w:]); date=df.date.iloc[-1]; out=[]
    for _ in range(horizon):
        v=float(net.predict(np.array(seq[-w:]).reshape(1,w,1),verbose=0)[0,0]); seq.append(v)
        date=date+pd.offsets.MonthBegin(1); out.append({"date":date.strftime("%Y-%m"),"value":round(v*sd+mu,2)})
    return {"crop":crop,"model":"LSTM","data_status":"DEMO_SYNTHETIC",
      "unit":"illustrative index, not a market quote",
      "metrics":{"mae":round(float(mean_absolute_error(actual,p)),2),
                 "rmse":round(float(np.sqrt(mean_squared_error(actual,p))),2)},"forecast":out}
