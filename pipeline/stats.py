"""Experiment statistics + keep/kill simulator maths (pure functions, unit-testable)."""
import numpy as np
import pandas as pd
from scipy import stats


def experiment_stats(u: pd.DataFrame) -> dict:
    """u has columns grp ('free_delivery'/'control') and n (night orders per assigned user)."""
    a = u.loc[u.grp == "free_delivery", "n"].to_numpy(float)
    b = u.loc[u.grp == "control", "n"].to_numpy(float)
    ma, mb = a.mean(), b.mean()
    va, vb = a.var(ddof=1) / len(a), b.var(ddof=1) / len(b)
    diff = ma - mb
    t, p = stats.ttest_ind(a, b, equal_var=False)
    se_lift = np.sqrt(va / mb**2 + ma**2 * vb / mb**4)  # delta method
    lift = diff / mb
    total = len(a) + len(b)
    chi, p_srm = stats.chisquare([len(a), len(b)], [total / 2, total / 2])
    return {
        "free_users": len(a), "control_users": len(b),
        "free_rate": ma, "control_rate": mb, "lift_pct": 100 * lift,
        "lift_ci_low_pct": 100 * (lift - 1.96 * se_lift), "lift_ci_high_pct": 100 * (lift + 1.96 * se_lift),
        "p_value": float(p), "srm_p_value": float(p_srm),
        "srm_ok": bool(p_srm > 0.001), "significant": bool(p < 0.05),
    }


def simulate(city_df: pd.DataFrame, fee_delta=0.0, rider_mult=1.0, volume_mult=1.0,
             store_mult=1.0, habit_value=0.0) -> pd.DataFrame:
    """city_df columns: city, orders, net_rev, rider, pack, store_cost, stores, nights.
    Returns scenario CM per city plus break-even orders per store-night."""
    d = city_df.copy()
    d["orders_s"] = d.orders * volume_mult
    d["rev_s"] = d.net_rev * volume_mult + fee_delta * d.orders_s
    d["var_cost_s"] = (d.rider * rider_mult + d.pack) * volume_mult
    d["fixed_s"] = d.store_cost * store_mult
    d["habit_s"] = habit_value * d.orders_s
    d["cm_total"] = d.rev_s - d.var_cost_s - d.fixed_s + d.habit_s
    d["cm_per_order"] = d.cm_total / d.orders_s.replace(0, np.nan)
    unit = (d.rev_s - d.var_cost_s + d.habit_s) / d.orders_s.replace(0, np.nan)
    d["unit_margin_pre_fixed"] = unit
    store_nights = (d.stores * d.nights).replace(0, np.nan)
    d["orders_per_store_night"] = d.orders_s / store_nights
    d["breakeven_orders_per_store_night"] = np.where(unit > 0, (d.fixed_s / store_nights) / unit, np.inf)
    d["verdict"] = np.where(d.cm_total >= 0, "KEEP", np.where(unit > 0, "FIX (needs volume)", "CUT (unit loss)"))
    return d
