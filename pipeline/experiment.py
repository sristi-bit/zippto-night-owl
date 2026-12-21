"""M4 experiment readout: randomisation checks, effects on conversion / frequency / AOV / margin, novelty over weeks,
plus bonus day-order spillover. All inputs come from DuckDB views (o, assign)."""
import numpy as np
import pandas as pd
from scipy import stats

USERS_SQL = """
WITH n AS (SELECT customer_id, COUNT(*) AS night_orders, SUM(gmv) AS night_gmv,
                  SUM(net_rev - rider_cost - pack_cost) AS night_margin
           FROM o WHERE post_launch AND is_night GROUP BY 1),
d AS (SELECT customer_id, COUNT(*) AS day_orders FROM o WHERE post_launch AND NOT is_night GROUP BY 1),
p AS (SELECT customer_id, COUNT(*) AS pre_orders, SUM(gmv) AS pre_gmv, mode(city) AS city
      FROM o WHERE NOT post_launch GROUP BY 1)
SELECT a.customer_id, a.grp,
       COALESCE(n.night_orders, 0) AS night_orders, COALESCE(n.night_gmv, 0) AS night_gmv,
       COALESCE(n.night_margin, 0) AS night_margin, COALESCE(d.day_orders, 0) AS day_orders,
       COALESCE(p.pre_orders, 0) AS pre_orders, COALESCE(p.pre_gmv, 0) AS pre_gmv, p.city
FROM assign a LEFT JOIN n USING (customer_id) LEFT JOIN d USING (customer_id) LEFT JOIN p USING (customer_id)
"""

PERUSERWEEK_SQL = """
SELECT a.grp, c.wk, SUM(c.k) AS orders, SUM(c.k * c.k) AS sumsq
FROM (SELECT customer_id, wk, COUNT(*) AS k FROM o WHERE post_launch AND is_night GROUP BY 1, 2) c
JOIN assign a USING (customer_id) GROUP BY 1, 2
"""


def _lift_ci(ma, mb, va, vb):
    """delta-method CI for ratio ma/mb - 1; va, vb are variances OF THE MEANS."""
    lift = ma / mb - 1
    se = np.sqrt(va / mb**2 + ma**2 * vb / mb**4)
    return 100 * lift, 100 * (lift - 1.96 * se), 100 * (lift + 1.96 * se)


def compare_mean(name, a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    ma, mb = a.mean(), b.mean()
    va, vb = a.var(ddof=1) / len(a), b.var(ddof=1) / len(b)
    t, p = stats.ttest_ind(a, b, equal_var=False)
    se = np.sqrt(va + vb)
    lift, lo, hi = _lift_ci(ma, mb, va, vb) if mb else (np.nan,) * 3
    return {"metric": name, "free_delivery": ma, "control": mb, "diff": ma - mb,
            "diff_ci_low": ma - mb - 1.96 * se, "diff_ci_high": ma - mb + 1.96 * se,
            "lift_pct": lift, "lift_ci_low_pct": lo, "lift_ci_high_pct": hi, "p_value": float(p)}


def compare_prop(name, a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    p1, p2, n1, n2 = a.mean(), b.mean(), len(a), len(b)
    pp = (a.sum() + b.sum()) / (n1 + n2)
    z = (p1 - p2) / np.sqrt(pp * (1 - pp) * (1 / n1 + 1 / n2))
    p = 2 * (1 - stats.norm.cdf(abs(z)))
    v1, v2 = p1 * (1 - p1) / n1, p2 * (1 - p2) / n2
    se = np.sqrt(v1 + v2)
    lift, lo, hi = _lift_ci(p1, p2, v1, v2)
    return {"metric": name, "free_delivery": p1, "control": p2, "diff": p1 - p2,
            "diff_ci_low": p1 - p2 - 1.96 * se, "diff_ci_high": p1 - p2 + 1.96 * se,
            "lift_pct": lift, "lift_ci_low_pct": lo, "lift_ci_high_pct": hi, "p_value": float(p)}


def run(con) -> dict:
    u = con.execute(USERS_SQL).df()
    f, c = u[u.grp == "free_delivery"], u[u.grp == "control"]
    out = {}

    # ---- randomisation checks
    tot = len(f) + len(c)
    _, p_srm = stats.chisquare([len(f), len(c)], [tot / 2, tot / 2])
    bal = {}
    for col in ("pre_orders", "pre_gmv"):
        sd = np.sqrt((f[col].var(ddof=1) + c[col].var(ddof=1)) / 2)
        bal[col] = {"free_mean": f[col].mean(), "control_mean": c[col].mean(),
                    "std_mean_diff": (f[col].mean() - c[col].mean()) / sd if sd else 0.0,
                    "p_value": float(stats.ttest_ind(f[col], c[col], equal_var=False).pvalue)}
    ct = pd.crosstab(u.city.fillna("unknown"), u.grp)
    chi, p_city, _, _ = stats.chi2_contingency(ct)
    out["randomisation"] = {"free_users": len(f), "control_users": len(c), "srm_p_value": float(p_srm),
                            "srm_ok": bool(p_srm > 0.001), "pre_launch_balance": bal,
                            "city_mix_p_value": float(p_city), "balanced": bool(p_srm > 0.001 and p_city > 0.01
                            and all(abs(v["std_mean_diff"]) < 0.1 for v in bal.values()))}

    # ---- effects (night orders, since launch)
    fc, cc = f[f.night_orders > 0], c[c.night_orders > 0]
    rows = [
        compare_prop("Conversion: share of users with a night order", f.night_orders > 0, c.night_orders > 0),
        compare_mean("Night orders per assigned user", f.night_orders, c.night_orders),
        compare_mean("Frequency: night orders per ordering user", fc.night_orders, cc.night_orders),
        compare_mean("AOV: GMV per night order (user level)", fc.night_gmv / fc.night_orders, cc.night_gmv / cc.night_orders),
        compare_mean("Margin per assigned user (before store cost, Rs)", f.night_margin, c.night_margin),
    ]
    out["effects"] = rows
    out["night_margin_per_order"] = {
        "free_delivery": float(f.night_margin.sum() / max(f.night_orders.sum(), 1)),
        "control": float(c.night_margin.sum() / max(c.night_orders.sum(), 1))}

    # ---- novelty effect: weekly lift
    w = con.execute(PERUSERWEEK_SQL).df()
    ng = u.grp.value_counts().to_dict()
    recs = []
    for wk, g in w.groupby("wk"):
        d = {}
        for grp in ("free_delivery", "control"):
            r = g[g.grp == grp]
            N = ng[grp]
            s1 = float(r.orders.sum()); s2 = float(r.sumsq.sum())
            m = s1 / N
            var = max((s2 / N - m * m) * N / (N - 1), 0)
            d[grp] = (m, var / N)
        lift, lo, hi = _lift_ci(d["free_delivery"][0], d["control"][0], d["free_delivery"][1], d["control"][1])
        recs.append({"week_since_launch": int(wk), "free_rate": d["free_delivery"][0], "control_rate": d["control"][0],
                     "lift_pct": lift, "lift_ci_low_pct": lo, "lift_ci_high_pct": hi})
    wk_df = pd.DataFrame(recs).sort_values("week_since_launch")
    if len(wk_df) >= 3:
        lr = stats.linregress(wk_df.week_since_launch, wk_df.lift_pct)
        slope, p_slope = float(lr.slope), float(lr.pvalue)
    else:
        slope, p_slope = np.nan, np.nan
    first, last = wk_df.lift_pct.iloc[:2].mean(), wk_df.lift_pct.iloc[-2:].mean()
    out["novelty"] = {"weekly": wk_df.round(4).to_dict("records"), "slope_pct_points_per_week": slope,
                      "slope_p_value": p_slope, "first2_avg_lift_pct": float(first), "last2_avg_lift_pct": float(last),
                      "fading": bool(slope < 0 and p_slope < 0.05)}

    # ---- bonus: do free-delivery / night users also order more by day?
    out["day_spillover"] = compare_mean("Day orders per assigned user", f.day_orders, c.day_orders)
    nu = u[u.night_orders > 0]
    out["night_users_vs_rest_day_orders"] = {
        "night_users_day_orders": float(nu.day_orders.mean()), "other_users_day_orders": float(u[u.night_orders == 0].day_orders.mean()),
        "note": "descriptive only (self-selected); the randomised comparison above is the causal one"}
    return out
