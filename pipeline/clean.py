"""Clean raw Zippto data.

Usage: python pipeline/clean.py [raw_dir] [out_dir]
Writes parquet files + dq_log.json to out_dir (default data/processed).
Every assumption is listed in ASSUME and printed, so you can defend it.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

RAW = Path(sys.argv[1] if len(sys.argv) > 1 and __name__ == "__main__" else "data/raw")
OUT = Path(sys.argv[2] if len(sys.argv) > 2 and __name__ == "__main__" else "data/processed")
OUT.mkdir(parents=True, exist_ok=True)

LAUNCH = pd.Timestamp("2026-09-28 00:00:00")  # IST, naive
IST_OFFSET = pd.Timedelta(hours=5, minutes=30)
ASSUME = {
    "night": "order hour in IST is 0,1,2,3 (00:00-03:59:59)",
    "since_launch": "order time in IST >= 2026-09-28 00:00",
    "delivered": "status (trimmed, lowercase) == 'delivered'",
    "utc_rows": "timestamp string ends with Z / UTC / +00:00, or tz column says UTC; others are IST",
    "duplicates": "same order_id after trim+upper among sale rows; first row by time is kept",
    "refund_rows": "negative-amount (or type=refund) rows are not orders; abs(amount) is attached to the parent order_id (stripping trailing -R) as refund",
    "test_orders": "order/customer/store id containing TEST, or an is_test flag, or type=test; removed",
    "weeks": "week_start = Monday of the IST week; wk = week number since launch (1..8), 0 before launch",
    "net_revenue": "gross_margin_on_goods (22%) * (gmv - discount) + delivery_fee (from cost_sheet.json)",
    "store_night_cost": "cost per night-enabled store per night (2300 INR) x every night since launch, incl. nights with 0 orders",
    "repeat": "customer has >= 2 night orders since launch",
}

CITY_ALIAS = {"bengaluru": "Bangalore", "bangalore": "Bangalore", "blr": "Bangalore",
              "hyderabad": "Hyderabad", "hyd": "Hyderabad",
              "gurgaon": "Gurugram", "gurugram": "Gurugram",
              "bombay": "Mumbai", "mumbai": "Mumbai",
              "new delhi": "Delhi", "delhi": "Delhi", "ncr": "Delhi"}


def load_all(root):
    tables = {}
    for p in sorted(Path(root).rglob("*")):
        if p.suffix.lower() == ".csv":
            tables[p.stem.lower()] = pd.read_csv(p, dtype=str)
        elif p.suffix.lower() in (".xlsx", ".xls"):
            for sheet, df in pd.read_excel(p, sheet_name=None, dtype=str).items():
                tables[f"{p.stem}::{sheet}".lower()] = df
    return tables


def get(tables, *must, none=()):
    for k, v in tables.items():
        if all(m in k for m in must) and not any(n in k for n in none):
            return v.copy()
    raise KeyError(f"No table with {must} (excluding {none}). Tables found: {list(tables)}")


def col(df, *names, required=True):
    low = {c.lower().strip().replace(" ", "_"): c for c in df.columns}
    for n in names:
        if n in low:
            return low[n]
    if required:
        raise KeyError(f"Need one of {names}. Columns present: {list(df.columns)}")
    return None


def num(s):
    return pd.to_numeric(s.astype(str).str.replace(r"[^0-9.\-]", "", regex=True), errors="coerce")


def norm_city(s):
    k = s.astype(str).str.strip().str.lower().str.replace(r"[^a-z ]", "", regex=True)
    return k.map(lambda x: CITY_ALIAS.get(x, x.title()))


def main():
    t = load_all(RAW)
    log = {"assumptions": ASSUME, "tables_found": {k: len(v) for k, v in t.items()}}

    o = get(t, "order", none=("cost", "assign", "experiment", "promo", "item"))
    n_raw = len(o)
    oid = col(o, "order_id", "orderid", "id")
    o["order_id"] = o[oid].astype(str).str.strip().str.upper()

    # ---- timestamps: detect UTC, convert to IST
    ts_c = col(o, "order_ts", "order_time", "placed_at", "created_at", "order_timestamp",
               "timestamp", "order_datetime", "ordered_at", "ts", "order_placed_at", "placed_ts")
    tz_c = col(o, "tz", "timezone", "ts_tz", "tz_flag", required=False)
    s = o[ts_c].astype(str).str.strip()
    is_utc = s.str.contains(r"(?:Z|UTC|[+-]00:?00)\s*$", case=False, regex=True)
    if tz_c:
        is_utc = is_utc | o[tz_c].astype(str).str.upper().str.contains("UTC")
    stripped = s.str.replace(r"\s*(?:Z|UTC|[+-]00:?00|[+-]05:?30|IST)\s*$", "", regex=True, case=False)
    ts = pd.to_datetime(stripped, errors="coerce", format="mixed")
    ist = ts + IST_OFFSET * is_utc.astype(int)
    log["raw_rows"] = int(n_raw)
    log["raw_rows_utc"] = int(is_utc.sum())
    log["unparseable_timestamps"] = int(ts.isna().sum())

    # ---- classify raw rows: refund rows (negative), test orders, duplicates
    gmv_raw = num(o[col(o, "gmv", "order_value", "order_amount", "basket_value", "subtotal")])
    type_c = col(o, "row_type", "type", "txn_type", "record_type", "line_type", "entry_type", required=False)
    type_s = o[type_c].astype(str).str.lower() if type_c else pd.Series("", index=o.index)
    is_refund_row = (gmv_raw < 0) | type_s.str.contains("refund")
    test_c = col(o, "is_test", "test_order", "test", required=False)
    cust_c0 = col(o, "customer_id", "user_id", "cust_id")
    store_c0 = col(o, "store_id", "dark_store_id")
    pat = r"(?:^|[_\- ])TEST(?:$|[_\- 0-9])"
    is_test = (o["order_id"].str.contains(pat) | o[cust_c0].astype(str).str.upper().str.contains(pat)
               | o[store_c0].astype(str).str.upper().str.contains(pat) | type_s.str.contains("test"))
    if test_c:
        is_test = is_test | o[test_c].astype(str).str.lower().isin(["1", "true", "t", "yes", "y"])
    o["ist"] = ist
    o["_gmv_raw"] = gmv_raw
    o["_is_refund_row"] = is_refund_row
    o["_is_test"] = is_test
    log["refund_rows_negative"] = int(is_refund_row.sum())
    log["exact_duplicate_rows"] = int(o.drop(columns=["ist"]).duplicated().sum())
    o = o.sort_values("ist", kind="stable")
    sale = o[~o["_is_refund_row"]]
    dup_mask = sale.duplicated("order_id", keep="first")
    ref = o[o["_is_refund_row"]]
    ref_dup = ref.duplicated(["order_id", "_gmv_raw"], keep="first")
    stat_col = col(o, "status", "order_status")
    conflicts = sale[sale["order_id"].isin(sale.loc[dup_mask, "order_id"])].groupby("order_id")[stat_col].nunique()
    log["duplicate_rows_removed"] = int(dup_mask.sum())
    log["duplicate_refund_rows_removed"] = int(ref_dup.sum())
    log["duplicate_ids_with_conflicting_status"] = int((conflicts > 1).sum())
    log["test_orders_removed"] = int(sale[~dup_mask]["_is_test"].sum())
    audit = pd.DataFrame({"order_id": o["order_id"], "raw_ts": s.loc[o.index], "is_utc": is_utc.loc[o.index],
                          "is_refund_row": o["_is_refund_row"], "is_test": o["_is_test"], "is_dup": False})
    audit.loc[dup_mask[dup_mask].index, "is_dup"] = True
    audit.to_parquet(OUT / "raw_audit.parquet")
    refund_from_rows = ref[~ref_dup].assign(
        parent_id=lambda d: d["order_id"].str.replace(r"-R$", "", regex=True),
        a=lambda d: d["_gmv_raw"].abs(),
    ).groupby("parent_id")["a"].sum()
    o = sale[~dup_mask].copy()
    o = o[~o["_is_test"]].copy()
    o["_refund_rows_amt"] = o["order_id"].map(refund_from_rows).fillna(0.0)

    # ---- types
    cust = col(o, "customer_id", "user_id", "cust_id")
    o["customer_id"] = o[cust].astype(str).str.strip().str.upper()
    o["status"] = o[stat_col].astype(str).str.strip().str.lower()
    log["status_counts"] = o["status"].value_counts().to_dict()
    o["gmv"] = o["_gmv_raw"]
    d = col(o, "discount", "promo_discount", "discount_amount", "promo_amount", required=False)
    f = col(o, "delivery_fee", "delivery_fee_charged", "fee", required=False)
    r = col(o, "refund_amount", "refund", "refunded_amount", "refund_value", required=False)
    o["discount"] = num(o[d]).fillna(0) if d else 0.0
    o["delivery_fee"] = num(o[f]).fillna(0) if f else 0.0
    col_refund = num(o[r]).fillna(0) if r else pd.Series(0.0, index=o.index)
    log["orders_with_refund_in_both_column_and_rows"] = int(((col_refund > 0) & (o["_refund_rows_amt"] > 0)).sum())
    o["refund"] = np.maximum(col_refund, o["_refund_rows_amt"])  # max, so a refund recorded twice is not double counted
    prom = col(o, "promised_minutes", "promised_mins", "promised_eta_min", "promised_eta_minutes",
               "promised_time_min", "promised_delivery_minutes")
    act = col(o, "delivery_minutes", "delivered_minutes", "actual_minutes", "actual_delivery_minutes",
              "delivery_time_min", "delivery_time_minutes")
    o["promised_min"] = num(o[prom])
    o["actual_min"] = num(o[act])
    store = col(o, "store_id", "dark_store_id")
    o["store_id"] = o[store].astype(str).str.strip().str.upper()
    city_c = col(o, "city", required=False)
    if city_c:
        o["city"] = norm_city(o[city_c])
    else:
        st = get(t, "store", none=("cost",))
        sc = col(st, "store_id", "dark_store_id")
        st["store_id"] = st[sc].astype(str).str.strip().str.upper()
        st["city"] = norm_city(st[col(st, "city")])
        o = o.merge(st[["store_id", "city"]].drop_duplicates("store_id"), on="store_id", how="left")
    log["cities"] = o["city"].value_counts().to_dict()
    log["negative_or_zero_gmv_rows"] = int((o["gmv"] <= 0).sum())
    log["missing_gmv_rows"] = int(o["gmv"].isna().sum())

    # ---- flags
    o = o[o["ist"].notna()].copy()
    o["hour"] = o["ist"].dt.hour
    o["is_night"] = o["hour"] < 4
    o["post_launch"] = o["ist"] >= LAUNCH
    o["is_delivered"] = o["status"] == "delivered"
    cost_sheet = json.loads((RAW / "cost_sheet.json").read_text())
    gm_rate = float(cost_sheet["gross_margin_on_goods"])
    o["net_rev"] = gm_rate * (o["gmv"] - o["discount"]) + o["delivery_fee"]
    o["hour_band"] = (o["hour"] // 4 * 4).map(lambda h: f"{h:02d}-{h + 4:02d}")
    o["week_start"] = o["ist"].dt.to_period("W-SUN").dt.start_time.dt.date.astype(str)
    o["wk"] = np.where(o["post_launch"], ((o["ist"].dt.normalize() - LAUNCH.normalize()).dt.days // 7) + 1, 0)

    # ---- costs
    rc = get(t, "rider", "cost")
    hc = col(rc, "hour", "hour_ist", "order_hour", "hr")
    vc = [c for c in rc.columns if c != hc and num(rc[c]).notna().any()][0]
    rmap = dict(zip(num(rc[hc]).astype(int), num(rc[vc])))
    o["rider_cost"] = o["hour"].map(rmap).fillna(0.0)
    log["rider_cost_hours_missing"] = [h for h in range(24) if h not in rmap]

    pack = float(cost_sheet["packaging_cost_per_order"])
    o["pack_cost"] = pack
    log["packaging_cost_used"] = pack

    store_night_rate = float(cost_sheet["night_store_cost_per_store_per_night_inr"])
    st_all = get(t, "store", none=("cost",))
    st_all["store_id"] = st_all[col(st_all, "store_id", "dark_store_id")].astype(str).str.strip().str.upper()
    st_all["city"] = norm_city(st_all[col(st_all, "city")])
    st_all["night_enabled"] = st_all["night_enabled"].astype(str).str.strip().str.lower().isin(["true", "1", "yes", "t"])
    st_night = st_all[st_all["night_enabled"]].copy()

    max_day = o["ist"].max().normalize()
    nights = int((max_day - LAUNCH.normalize()).days + 1)
    nsc = st_night.groupby("city").agg(stores=("store_id", "nunique")).reset_index()
    nsc["cost_per_night"] = nsc["stores"] * store_night_rate
    nsc["nights"] = nights
    nsc["night_store_cost"] = nsc["cost_per_night"] * nights
    nsc.to_parquet(OUT / "night_store_cost_city.parquet")
    log["nights_since_launch"] = nights
    log["night_store_cost_total"] = float(nsc["night_store_cost"].sum())

    # ---- experiment assignment
    ex = get(t, "experiment") if any("experiment" in k for k in t) else get(t, "assign")
    uc = col(ex, "customer_id", "user_id")
    gc = col(ex, "group", "variant", "arm", "assignment", "experiment_group")
    ex["customer_id"] = ex[uc].astype(str).str.strip().str.upper()
    g = ex[gc].astype(str).str.lower()
    ex["grp"] = np.where(g.str.contains("free|treat|test"), "free_delivery", "control")
    ex = ex.drop_duplicates("customer_id")
    ex[["customer_id", "grp"]].to_parquet(OUT / "assign.parquet")
    log["assigned_users"] = ex["grp"].value_counts().to_dict()

    keep = ["order_id", "customer_id", "store_id", "city", "ist", "hour", "is_night", "post_launch",
            "hour_band", "week_start", "wk", "is_delivered", "status", "gmv", "discount", "delivery_fee", "refund", "net_rev",
            "promised_min", "actual_min", "rider_cost", "pack_cost"]
    o[keep].to_parquet(OUT / "clean_orders.parquet")
    log["clean_rows"] = int(len(o))
    log["clean_delivered_rows"] = int(o["is_delivered"].sum())
    (OUT / "dq_log.json").write_text(json.dumps(log, indent=2, default=str))
    print(json.dumps({k: v for k, v in log.items() if k not in ("tables_found",)}, indent=2, default=str))


if __name__ == "__main__":
    main()
