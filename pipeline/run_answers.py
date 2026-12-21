"""Run sql/answers.sql on the cleaned data -> data/processed/answers.json (answer + the exact query)."""
import json
import re
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import experiment  # noqa: E402
import forecast  # noqa: E402

P = Path(sys.argv[1] if len(sys.argv) > 1 else "data/processed")
SQL = Path(__file__).parent.parent / "sql" / "answers.sql"


def connect(p=P):
    con = duckdb.connect()
    con.execute(f"CREATE VIEW all_orders AS SELECT * FROM read_parquet('{p/'clean_orders.parquet'}')")
    con.execute("CREATE VIEW o AS SELECT * FROM all_orders WHERE is_delivered")
    con.execute(f"CREATE VIEW raw_audit AS SELECT * FROM read_parquet('{p/'raw_audit.parquet'}')")
    con.execute(f"CREATE VIEW assign AS SELECT * FROM read_parquet('{p/'assign.parquet'}')")
    con.execute(f"CREATE VIEW nscc AS SELECT * FROM read_parquet('{p/'night_store_cost_city.parquet'}')")
    return con


def split_queries(text):
    parts = re.split(r"^-- @(Q\d+|M\d\w*)\s*(.*)$", text, flags=re.M)
    out = []
    for i in range(1, len(parts), 3):
        out.append((parts[i], parts[i + 1].strip(), parts[i + 2].strip()))
    return out


def sensitivity(con):
    """CM per order under alternative definitions - shows whether the conclusion depends on an assumption."""
    o = con.execute("SELECT * FROM o WHERE post_launch").df()
    store_total = con.execute("SELECT SUM(night_store_cost) FROM nscc").fetchone()[0]
    rows = []
    for fee in (True, False):
        for refund in (True, False):
            rev = o.gmv - o.discount - (o.refund if refund else 0) + (o.delivery_fee if fee else 0)
            m = rev - o.rider_cost - o.pack_cost
            night = (m[o.is_night].sum() - store_total) / o.is_night.sum()
            day = m[~o.is_night].mean()
            rows.append({"includes_delivery_fee": fee, "subtracts_refunds": refund,
                         "night_cm": round(night, 2), "day_cm": round(day, 2)})
    return rows


def main():
    con = connect()
    answers = {}
    for qid, title, sql in split_queries(SQL.read_text()):
        df = con.execute(sql).df()
        answers[qid] = {"title": title, "sql": sql, "rows": json.loads(df.to_json(orient="records"))}
        print(f"\n{qid} {title}\n{df.to_string(index=False)}")

    ex = experiment.run(con)
    answers["_experiment"] = ex
    answers["_experiment_stats"] = next(e for e in ex["effects"] if e["metric"].startswith("Night orders per assigned"))
    answers["_experiment_stats"].update({"srm_p_value": ex["randomisation"]["srm_p_value"], "srm_ok": ex["randomisation"]["srm_ok"],
                                         "significant": ex["effects"][1]["p_value"] < 0.05})
    answers["_sensitivity"] = sensitivity(con)
    answers["_dq"] = json.loads((P / "dq_log.json").read_text())
    answers["_forecast"] = forecast.run(con)

    # extra: does free delivery pay for itself at night? CM per night order by group
    answers["_free_delivery_cm"] = json.loads(con.execute("""
        SELECT a.grp, COUNT(*) AS night_orders,
               ROUND(AVG(o.net_rev - o.rider_cost - o.pack_cost), 2) AS pre_store_cm_per_night_order
        FROM o JOIN assign a USING (customer_id) WHERE o.post_launch AND o.is_night GROUP BY a.grp
    """).df().to_json(orient="records"))
    (P / "answers.json").write_text(json.dumps(answers, indent=2, default=str))
    print("\nSaved", P / "answers.json")


if __name__ == "__main__":
    main()
