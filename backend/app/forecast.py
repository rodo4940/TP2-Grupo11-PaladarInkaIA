"""Demanda diaria de pizzas según los pedidos del restaurante en horario de Lima."""
from datetime import timedelta
from functools import lru_cache
import numpy as np, pandas as pd
from sqlalchemy import select, func
from .db import Order, OrderLine, Product, restaurant_day_start
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

def restaurant_forecast(db):
    today = restaurant_day_start()
    local_day = (func.date(Order.created, "-5 hours") if db.get_bind().dialect.name == "sqlite"
                 else func.date(func.subtime(Order.created, "05:00:00")))
    rows = db.execute(select(local_day, func.sum(OrderLine.qty)).join_from(Order, OrderLine)
        .join(Product, Product.id == OrderLine.product_id).where(
            func.lower(Product.category).in_(["pizza", "pizzas"]), Order.status != "CANCELADO",
            Order.created >= today - timedelta(days=90), Order.created < today).group_by(local_day).order_by(local_day))
    daily = tuple((str(day), int(qty)) for day, qty in rows)
    source = "Pedidos de pizzas registrados en el restaurante, excluidos los cancelados y el día en curso."
    meta = {"origen": source, "dias_con_pedidos": len(daily)}
    if len(daily) < 28:
        return {**meta, "disponible": False, "proyeccion_7d": [], "n_train": 0, "n_test": 0,
                "mensaje": f"Hay {len(daily)} de los 28 días con pedidos de pizzas requeridos en los últimos 90 días completos."}
    return {**fit_daily(daily, today.date()), **meta, "disponible": True}

@lru_cache(maxsize=8)
def fit_daily(daily, today):
    quantities = dict(daily)
    days = pd.date_range(daily[0][0], today - timedelta(days=1))
    frame = pd.DataFrame({"fecha": days, "unidades": [quantities.get(str(d.date()), 0) for d in days]})
    return run(frame)

def features(df):
    f = pd.DataFrame(index=df.index)
    f["tendencia"] = np.arange(len(df))
    for k in range(7): f[f"dow{k}"] = (df["fecha"].dt.day_of_week == k).astype(float)
    f["lag1"] = df["unidades"].shift(1); f["lag7"] = df["unidades"].shift(7)
    f["ma7"] = df["unidades"].shift(1).rolling(7).mean()  # solo pasado
    return f

def metrics(y, p):
    e = p - y; s = float(np.abs(y).sum())
    return {"MAE": float(np.abs(e).mean()), "RMSE": float(np.sqrt((e**2).mean())),
            "WAPE": float(np.abs(e).sum() / s) if s else None, "sesgo": float(e.mean())}

def run(df, alpha=1.0):
    X = features(df); ok = X.dropna().index
    X, y = X.loc[ok], df.loc[ok, "unidades"]
    cut = int(len(X) * 0.8)  # división cronológica
    Xtr, Xte, ytr, yte = X.iloc[:cut], X.iloc[cut:], y.iloc[:cut], y.iloc[cut:]
    base = Xte["lag7"].values  # mismo día de la semana anterior
    pipe = Pipeline([("sc", StandardScaler()), ("m", Ridge(alpha=alpha))]).fit(Xtr, ytr)
    pr = np.clip(pipe.predict(Xte), 0, None)
    mb, mr = metrics(yte.values, base), metrics(yte.values, pr)
    use = "ridge" if mr["MAE"] < mb["MAE"] else "baseline"
    if use == "ridge":
        pipe.fit(X, y)
    hist = df[["fecha", "unidades"]].copy(); out = []
    for _ in range(7):
        nxt = pd.DataFrame({"fecha": [hist["fecha"].iloc[-1] + pd.Timedelta(days=1)], "unidades": [np.nan]})
        tmp = pd.concat([hist, nxt], ignore_index=True)
        row = features(tmp).iloc[[-1]]
        v = float(max(0, pipe.predict(row)[0])) if use == "ridge" else float(tmp["unidades"].iloc[-8])
        tmp.loc[tmp.index[-1], "unidades"] = v; hist = tmp
        out.append({"fecha": str(nxt["fecha"].iloc[0].date()), "estimado": round(v, 1)})
    return {"n_train": int(len(Xtr)), "n_test": int(len(Xte)), "alpha": alpha,
            "baseline": mb, "ridge": mr, "modelo_usado": use, "proyeccion_7d": out}
