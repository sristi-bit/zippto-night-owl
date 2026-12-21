"""Bonus: 4-week night demand forecast per city + total, with a backtest against a naive baseline.
Model: weekly level with linear trend (fit on weekly totals) x day-of-week shape. Simple on purpose, easy to explain."""
import numpy as np
import pandas as pd


def _fit_predict(daily: pd.Series, horizon_days: int):
    """daily: night orders per day (DatetimeIndex, complete days). Returns forecast Series for next horizon_days."""
    dow = daily.groupby(daily.index.dayofweek).mean()
    dow = dow / dow.mean()
    wk = daily.groupby(((daily.index - daily.index[0]).days // 7)).sum()
    wk = wk[wk.index < wk.index.max()] if len(daily) % 7 else wk  # drop a partial last week
    x = np.arange(len(wk))
    slope, icpt = np.polyfit(x, wk.values, 1) if len(wk) >= 3 else (0.0, wk.mean())
    idx = pd.date_range(daily.index[0] + pd.Timedelta(days=7 * len(wk)), periods=horizon_days)
    out = []
    for d in idx:
        wk_i = (d - daily.index[0]).days // 7
        weekly = max(slope * wk_i + icpt, 0)
        out.append(weekly / 7 * dow[d.dayofweek])
    return pd.Series(out, index=idx)


def run(con, horizon_days=28):
    df = con.execute("""SELECT city, CAST(ist AS DATE) AS d, COUNT(*) AS n FROM o
                        WHERE post_launch AND is_night GROUP BY 1, 2""").df()
    df["d"] = pd.to_datetime(df["d"])
    full = pd.date_range(df.d.min(), df.d.max())
    res = {"horizon_days": horizon_days, "series": [], "backtest": []}
    groups = {"ALL": df.groupby("d").n.sum().reindex(full, fill_value=0)}
    for c, g in df.groupby("city"):
        groups[c] = g.set_index("d").n.reindex(full, fill_value=0)
    for name, s in groups.items():
        err_sd = float(s.std()) * 0.5  # fallback if backtest impossible
        # backtest: train on all but last 14 days (whole weeks), predict last 14
        cut = len(s) - 14
        cut -= cut % 7
        train, test = s.iloc[:cut], s.iloc[cut:cut + 14]
        if len(train) >= 21 and len(test):
            pred = _fit_predict(train, len(test)).reindex(test.index)
            naive = pd.Series(np.tile(train.iloc[-7:].values, 3)[:len(test)], index=test.index)
            err_sd = float((pred - test).std(ddof=1)) if len(test) > 2 else err_sd
            mape = lambda p: float(np.mean(np.abs(p - test) / test.replace(0, np.nan)) * 100)
            res["backtest"].append({"series": name, "model_mape_pct": round(mape(pred), 2),
                                    "naive_last_week_mape_pct": round(mape(naive), 2)})
        fc = _fit_predict(s, horizon_days)
        resid = err_sd
        for d, v in fc.items():
            res["series"].append({"series": name, "date": str(d.date()), "forecast": round(float(v), 1),
                                  "low": round(max(float(v) - 1.64 * resid, 0), 1), "high": round(float(v) + 1.64 * resid, 1)})
    hist = [{"series": n, "date": str(d.date()), "actual": int(v)} for n, s in groups.items() for d, v in s.items()]
    res["history"] = hist
    return res
