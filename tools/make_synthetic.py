"""Synthetic raw data with PLANTED truths, used only to test the pipeline (never submit its numbers)."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(7)
cities = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad"]
stores = pd.DataFrame({"store_id": [f"S{i:02d}" for i in range(12)], "city": np.repeat(cities, 3)})
users = pd.DataFrame({"customer_id": [f"C{i:05d}" for i in range(4000)]})
users["group"] = rng.choice(["free_delivery", "control"], len(users))

N = 20000
start, end = pd.Timestamp("2026-08-03"), pd.Timestamp("2026-11-22 23:59")
t = start + pd.to_timedelta(rng.integers(0, int((end - start).total_seconds()), N), unit="s")
night = rng.random(N) < 0.12
t = pd.Series(t)
t[night] = t[night].dt.normalize() + pd.to_timedelta(rng.integers(0, 4 * 3600, night.sum()), unit="s")
cust = rng.choice(users.customer_id, N)
free = users.set_index("customer_id").loc[cust, "group"].eq("free_delivery").to_numpy()
gmv = rng.gamma(4, 120, N).round(2)
o = pd.DataFrame({
    "order_id": [f"o{i:06d}" for i in range(N)], "customer_id": cust,
    "store_id": rng.choice(stores.store_id, N), "ts": t,
    "status": rng.choice(["delivered", "Delivered ", "cancelled"], N, p=[.85, .1, .05]),
    "gmv": gmv, "promo_discount": np.where(rng.random(N) < .2, (gmv * .1).round(2), 0),
    "delivery_fee": np.where(free, 0, 25), "refund_amount": np.where(rng.random(N) < .05, (gmv * .5).round(2), 0),
    "promised_minutes": 10, "delivery_minutes": rng.normal(11, 3, N).round(1),
})
utc = rng.random(N) < 0.15
o["ts"] = o["ts"].astype(str)
o.loc[utc, "ts"] = pd.to_datetime(o.loc[utc, "ts"]).sub(pd.Timedelta(hours=5, minutes=30)).dt.strftime("%Y-%m-%dT%H:%M:%SZ")
dups = o.sample(137, random_state=1)
refunds = o.sample(80, random_state=3).copy()
refunds["gmv"] = -(refunds["gmv"] * 0.5).round(2)
refunds["refund_amount"] = 0
refunds["promo_discount"] = 0
tests = o.sample(40, random_state=4).copy()
tests["order_id"] = "TEST-" + tests["order_id"]
tests["customer_id"] = "TEST_USER"
parts = [o, dups, refunds, tests]
o_all = pd.concat(parts).sample(frac=1, random_state=2)

o_all.to_csv(out / "orders.csv", index=False)
users.to_csv(out / "customers.csv", index=False)
stores.to_csv(out / "stores.csv", index=False)
users[["customer_id", "group"]].to_csv(out / "experiment_assignment.csv", index=False)
pd.DataFrame({"hour": range(24), "rider_cost": [38] * 4 + [22] * 20}).to_csv(out / "cost_rider_by_hour.csv", index=False)
pd.DataFrame({"store_id": stores.store_id, "night_cost": 1500}).to_csv(out / "cost_night_store.csv", index=False)
pd.DataFrame({"packaging_cost": [6]}).to_csv(out / "cost_packaging.csv", index=False)
idx = pd.concat(parts).index.to_numpy()
json.dump({"dups": 137, "utc_raw_rows": int(utc[idx].sum()), "refund_rows": 80, "test_orders": 40}, open(out / "truth.json", "w"))
print(open(out / "truth.json").read())
