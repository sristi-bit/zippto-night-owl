"""Zippto Night Owl dashboard (Streamlit). Run: streamlit run app.py"""
import json
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "pipeline"))
import llm  # noqa: E402
import sqlguard  # noqa: E402
from memo import guarded_memo  # noqa: E402
from stats import simulate  # noqa: E402

P = ROOT / "data" / "processed"
st.set_page_config(page_title="Zippto Night Owl", page_icon="🦉", layout="wide")


@st.cache_data
def load():
    ans = json.loads((P / "answers.json").read_text())
    orders = pd.read_parquet(P / "clean_orders.parquet")
    nscc = pd.read_parquet(P / "night_store_cost_city.parquet")
    assign = pd.read_parquet(P / "assign.parquet")
    o = orders[orders.is_delivered].merge(assign, on="customer_id", how="left")
    o["grp"] = o.grp.fillna("unassigned")
    o["daypart"] = np.where(o.is_night, "night", "day")
    # allocate the fixed night store cost (incl. empty store-nights) to night orders of each city since launch
    n_night = o[o.post_launch & o.is_night].groupby("city").size()
    alloc = (nscc.set_index("city").night_store_cost / n_night).rename("alloc")
    o = o.merge(alloc, left_on="city", right_index=True, how="left")
    o["store_alloc"] = np.where(o.post_launch & o.is_night, o.alloc.fillna(0), 0.0)
    o["cm"] = o.net_rev - o.rider_cost - o.pack_cost - o.store_alloc
    o["ontime"] = (o.actual_min <= o.promised_min).where(o.actual_min.notna() & o.promised_min.notna())
    return ans, o, nscc, assign


ans, o, nscc, assign = load()
rows = lambda q: pd.DataFrame(ans[q]["rows"])

# ---------------- sidebar filters (M5)
st.sidebar.header("Filters")
period = st.sidebar.radio("Period", ["Since launch (28 Sep)", "All 16 weeks"])
cities = sorted(o.city.dropna().unique())
f_city = st.sidebar.multiselect("City", cities, default=cities)
bands = sorted(o.hour_band.unique())
f_band = st.sidebar.multiselect("Hour band (IST)", bands, default=bands)
weeks = sorted(o.week_start.unique())
w_lo, w_hi = st.sidebar.select_slider("Week (starting Monday)", options=weeks, value=(weeks[0], weeks[-1]))
groups = ["free_delivery", "control", "unassigned"]
f_grp = st.sidebar.multiselect("Experiment group", groups, default=groups)

d = o[o.city.isin(f_city) & o.hour_band.isin(f_band) & o.grp.isin(f_grp) & (o.week_start >= w_lo) & (o.week_start <= w_hi)]
if period.startswith("Since"):
    d = d[d.post_launch]


def kpis(x):
    cust = x.groupby("customer_id").size()
    return {"orders": len(x), "gmv": x.gmv.sum(), "aov": x.gmv.mean() if len(x) else np.nan,
            "cm": x.cm.mean() if len(x) else np.nan, "repeat": (cust >= 2).mean() * 100 if len(cust) else np.nan,
            "ontime": x.ontime.mean() * 100 if x.ontime.notna().any() else np.nan}


st.title("🦉 Zippto Night Owl: are late-night orders making or losing money?")
k = kpis(d)
c = st.columns(6)
c[0].metric("Orders", f"{k['orders']:,}")
c[1].metric("GMV", f"₹{k['gmv']/1e7:.2f} Cr")
c[2].metric("AOV", f"₹{k['aov']:,.0f}")
c[3].metric("Margin / order", f"₹{k['cm']:,.2f}")
c[4].metric("Repeat rate", f"{k['repeat']:.1f}%")
c[5].metric("On-time", f"{k['ontime']:.1f}%")
st.caption("Margin = net revenue - rider - packaging - night store cost (fixed cost incl. empty store-nights, spread over night orders). "
           "Repeat rate = customers with 2+ orders inside the current selection.")

tabs = st.tabs(["Verdict", "Overview", "Drill-down", "Unit economics", "Experiment", "12 answers",
                "Simulator", "Forecast", "Ask Zippto (AI)", "Data quality", "AI judgment"])

# ---------------- verdict
with tabs[0]:
    memo, src = guarded_memo(ans)
    st.caption(f"Memo source: {src}. Numbers come from SQL; an AI rewrite is rejected if it adds any new number.")
    st.markdown(memo)

# ---------------- overview
with tabs[1]:
    if len(d):
        wk = d.groupby(["week_start", "daypart"]).agg(orders=("order_id", "count"), cm=("cm", "mean")).reset_index()
        a1, a2 = st.columns(2)
        a1.plotly_chart(px.bar(wk, x="week_start", y="orders", color="daypart", title="Orders per week"), width="stretch")
        a2.plotly_chart(px.line(wk, x="week_start", y="cm", color="daypart", markers=True, title="Margin per order by week (₹)"),
                        width="stretch")
        h = d.groupby("hour").agg(orders=("order_id", "count"), cm=("cm", "mean")).reset_index()
        b1, b2 = st.columns(2)
        b1.plotly_chart(px.bar(h, x="hour", y="orders", title="Orders by hour (IST)"), width="stretch")
        b2.plotly_chart(px.bar(h, x="hour", y="cm", title="Margin per order by hour (₹)"), width="stretch")
        cg = d.groupby(["city", "daypart"]).agg(orders=("order_id", "count"), gmv=("gmv", "sum"), aov=("gmv", "mean"),
                                                margin=("cm", "mean"), ontime=("ontime", "mean")).reset_index().round(2)
        st.dataframe(cg, hide_index=True, width="stretch")
    else:
        st.warning("No orders match these filters.")

# ---------------- drill-down
with tabs[2]:
    st.subheader("City → store → hour")
    if len(d):
        city = st.selectbox("City", sorted(d.city.dropna().unique()))
        dc = d[d.city == city]
        sg = dc.groupby("store_id").agg(orders=("order_id", "count"), gmv=("gmv", "sum"), aov=("gmv", "mean"),
                                        margin=("cm", "mean"), ontime=("ontime", "mean"),
                                        night_share=("is_night", "mean")).reset_index().round(3)
        st.dataframe(sg.sort_values("margin"), hide_index=True, width="stretch")
        store = st.selectbox("Store", sorted(dc.store_id.unique()))
        ds = dc[dc.store_id == store].groupby("hour").agg(orders=("order_id", "count"), margin=("cm", "mean")).reset_index()
        st.plotly_chart(px.bar(ds, x="hour", y="orders", color="margin", color_continuous_scale="RdYlGn",
                               title=f"{store}: orders by hour, coloured by margin"), width="stretch")

# ---------------- unit economics (M2)
with tabs[3]:
    st.subheader("Margin build-up per order (since launch)")
    st.dataframe(rows("M2a"), hide_index=True, width="stretch")
    m = rows("M2a").set_index("daypart")
    steps = ["gmv", "discounts", "refunds", "delivery_fee", "rider_cost", "packaging", "night_store_cost"]
    for dp in ("night", "day"):
        r = m.loc[dp]
        fig = go.Figure(go.Waterfall(x=steps + ["margin"], measure=["absolute"] + ["relative"] * 6 + ["total"],
                                     y=[r[s] for s in steps] + [r["contribution_margin"]]))
        fig.update_layout(title=f"{dp.title()} order: GMV to contribution margin (₹)")
        st.plotly_chart(fig, width="stretch")
    st.subheader("Margin per order by city and hour band")
    hm = rows("M2b").pivot(index="city", columns="hour_band", values="cm_per_order")
    st.plotly_chart(px.imshow(hm, text_auto=".1f", color_continuous_scale="RdYlGn", color_continuous_midpoint=0, aspect="auto"),
                    width="stretch")
    st.subheader("Does the answer depend on my margin definition?")
    st.dataframe(pd.DataFrame(ans["_sensitivity"]), hide_index=True)

# ---------------- experiment (M4)
with tabs[4]:
    ex = ans["_experiment"]
    r = ex["randomisation"]
    st.subheader("1. Was the split fair?")
    e1, e2, e3 = st.columns(3)
    e1.metric("Users (free / control)", f"{r['free_users']:,} / {r['control_users']:,}")
    e2.metric("Sample-ratio p", f"{r['srm_p_value']:.3f}", "OK" if r["srm_ok"] else "BAD")
    e3.metric("City mix p", f"{r['city_mix_p_value']:.3f}", "balanced" if r["balanced"] else "check")
    st.dataframe(pd.DataFrame(r["pre_launch_balance"]).T.round(4))
    st.subheader("2. Effect on conversion, frequency, AOV, margin (night, since launch)")
    eff = pd.DataFrame(ex["effects"]).round(4)
    eff["significant"] = eff.p_value < 0.05
    st.dataframe(eff[["metric", "free_delivery", "control", "lift_pct", "lift_ci_low_pct", "lift_ci_high_pct", "p_value",
                      "significant"]], hide_index=True, width="stretch")
    st.caption(f"Pre-store margin per night order: free delivery ₹{ex['night_margin_per_order']['free_delivery']:.2f} "
               f"vs control ₹{ex['night_margin_per_order']['control']:.2f}.")
    st.subheader("3. Novelty effect: does the lift fade over weeks?")
    nv = pd.DataFrame(ex["novelty"]["weekly"])
    fig = go.Figure(go.Scatter(x=nv.week_since_launch, y=nv.lift_pct, mode="lines+markers",
                               error_y=dict(type="data", symmetric=False, array=nv.lift_ci_high_pct - nv.lift_pct,
                                            arrayminus=nv.lift_pct - nv.lift_ci_low_pct)))
    fig.add_hline(y=0, line_dash="dot")
    fig.update_layout(xaxis_title="Week since launch", yaxis_title="Lift in night orders per user (%)")
    st.plotly_chart(fig, width="stretch")
    st.write(f"Trend: {ex['novelty']['slope_pct_points_per_week']:.2f} points/week (p={ex['novelty']['slope_p_value']:.3f}). "
             f"{'Lift is fading: likely a novelty effect.' if ex['novelty']['fading'] else 'No statistically reliable fade.'}")
    st.subheader("Bonus: do users also order more by day?")
    sp = ex["day_spillover"]
    st.write(f"Day orders per assigned user: free {sp['free_delivery']:.3f} vs control {sp['control']:.3f} "
             f"(lift {sp['lift_pct']:.2f}%, 95% CI {sp['lift_ci_low_pct']:.2f}% to {sp['lift_ci_high_pct']:.2f}%, p={sp['p_value']:.3f}).")

# ---------------- 12 answers (M3)
with tabs[5]:
    for q in [f"Q{i}" for i in range(1, 13)]:
        with st.expander(f"{q}. {ans[q]['title']}", expanded=q in ("Q1", "Q6")):
            st.dataframe(rows(q), hide_index=True, width="stretch")
            st.code(ans[q]["sql"], language="sql")

# ---------------- simulator
with tabs[6]:
    st.subheader("Keep or kill: change the levers, see every city")
    post = o[o.post_launch & o.is_night]
    n = post.groupby("city").agg(orders=("order_id", "count"), net_rev=("net_rev", "sum"),
                                 rider=("rider_cost", "sum"), pack=("pack_cost", "sum")).reset_index()
    base = n.merge(nscc.rename(columns={"night_store_cost": "store_cost"})[["city", "stores", "nights", "store_cost"]], on="city")
    s1, s2, s3 = st.columns(3)
    fee = s1.slider("Extra night fee per order (₹)", 0, 60, 0)
    vol = s2.slider("Night order volume", 0.5, 2.0, 1.0, 0.05)
    rid = s3.slider("Rider cost multiplier", 0.7, 1.5, 1.0, 0.05)
    s4, s5 = st.columns(2)
    sto = s4.slider("Store-night cost multiplier", 0.3, 1.5, 1.0, 0.05)
    hab = s5.slider("Habit value per night order (₹, assumption)", 0, 50, 0)
    sim = simulate(base, fee, rid, vol, sto, hab)
    st.dataframe(sim[["city", "orders_s", "cm_per_order", "cm_total", "orders_per_store_night",
                      "breakeven_orders_per_store_night", "verdict"]].round(2), hide_index=True, width="stretch")
    st.plotly_chart(px.bar(sim, x="city", y="cm_per_order", color="verdict", title="Scenario margin per night order (₹)"),
                    width="stretch")

# ---------------- forecast (bonus)
with tabs[7]:
    fc = ans["_forecast"]
    ser = st.selectbox("Series", sorted({r["series"] for r in fc["series"]}))
    hist = pd.DataFrame([r for r in fc["history"] if r["series"] == ser]).tail(56)
    pred = pd.DataFrame([r for r in fc["series"] if r["series"] == ser])
    fig = go.Figure()
    fig.add_scatter(x=hist.date, y=hist.actual, name="actual")
    fig.add_scatter(x=pred.date, y=pred.forecast, name="forecast")
    fig.add_scatter(x=pred.date, y=pred.high, name="upper", line=dict(dash="dot"))
    fig.add_scatter(x=pred.date, y=pred.low, name="lower", line=dict(dash="dot"))
    fig.update_layout(title=f"Night orders per day, next {fc['horizon_days']} days: {ser}")
    st.plotly_chart(fig, width="stretch")
    st.caption("Model: weekly trend x day-of-week shape. Backtest on the last 2 weeks vs a naive 'same as last week' baseline:")
    st.dataframe(pd.DataFrame(fc["backtest"]), hide_index=True)

# ---------------- ask zippto (bonus)
with tabs[8]:
    st.subheader("Ask Zippto: plain English to SQL, read-only")
    SCHEMA = """Table o (DuckDB view of cleaned delivered orders): order_id, customer_id, store_id, city, ist (timestamp IST),
hour, hour_band (e.g. '00-04'), week_start, wk (week since launch, 0 before), is_night (bool), post_launch (bool, on/after 2026-09-28),
gmv, discount, delivery_fee, refund, net_rev, promised_min, actual_min, rider_cost, pack_cost, grp ('free_delivery','control','unassigned').
Contribution margin per order = net_rev - rider_cost - pack_cost (night orders also bear a fixed store cost; use table nscc(city, stores,
nights, night_store_cost) for that)."""
    con = duckdb.connect()
    con.register("o", o.drop(columns=["alloc"]))
    con.register("assign", assign)
    con.register("nscc", nscc)
    con.execute("SET enable_external_access=false")
    q = st.text_input("Question", placeholder="Which city has the lowest on-time % at night?")
    if q:
        if not llm.available():
            st.info("AI key not set on this deployment. See the '12 answers' tab for pre-computed answers.")
        else:
            try:
                sql = llm.chat("You write ONE read-only DuckDB SELECT query for this schema. Return only SQL, no prose, "
                               "no markdown fences.\n" + SCHEMA, q)
                sql = sql.strip().strip("`").removeprefix("sql").strip()
                st.code(sql, language="sql")
                st.dataframe(sqlguard.run_safe(con, sql), hide_index=True, width="stretch")
            except Exception as ex_:
                st.error(f"Could not run that: {ex_}")

# ---------------- data quality (M1)
with tabs[9]:
    dq = ans["_dq"]
    x = st.columns(5)
    x[0].metric("Raw rows", f"{dq['raw_rows']:,}")
    x[1].metric("Duplicates removed", f"{dq['duplicate_rows_removed']:,}")
    x[2].metric("UTC raw rows", f"{dq['raw_rows_utc']:,}")
    x[3].metric("Refund rows (negative)", f"{dq['refund_rows_negative']:,}")
    x[4].metric("Test orders removed", f"{dq['test_orders_removed']:,}")
    st.json({k_: v for k_, v in dq.items() if k_ != "tables_found"})

# ---------------- AI judgment (M7)
with tabs[10]:
    f = ROOT / "AI_JUDGMENT.md"
    st.markdown(f.read_text() if f.exists() else "Write AI_JUDGMENT.md (see the template).")
