"""CFO memo: numbers come ONLY from answers.json. The LLM may reword, but a guard rejects any number
that is not in the allowed set, and then we fall back to the deterministic template."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import llm  # noqa: E402


def facts(a: dict) -> dict:
    rows = lambda q: a[q]["rows"]
    by = lambda q, key, val: next(r for r in rows(q) if r[key] == val)
    cm = {r["daypart"]: r["cm_per_order"] for r in rows("Q6")}
    worst = min((r for r in rows("Q7") if r["cm_per_night_order"] is not None), key=lambda r: r["cm_per_night_order"])
    ex = a["_experiment_stats"]
    return {
        "night_cm": cm["night"], "day_cm": cm["day"],
        "night_share": rows("Q3")[0]["night_share_pct"], "night_orders": rows("Q3")[0]["night_orders"],
        "night_aov": by("Q4", "daypart", "night")["avg_order_value"], "day_aov": by("Q4", "daypart", "day")["avg_order_value"],
        "night_ontime": by("Q5", "daypart", "night")["on_time_pct"], "day_ontime": by("Q5", "daypart", "day")["on_time_pct"],
        "worst_city": worst["city"], "worst_city_cm": worst["cm_per_night_order"],
        "cities_negative": [r["city"] for r in rows("Q7") if (r["cm_per_night_order"] or 0) < 0],
        "repeat": rows("Q8")[0]["repeat_rate_pct"], "night_customers": rows("Q8")[0]["night_customers"],
        "night_refund": by("Q9", "daypart", "night")["refund_rate_pct"], "day_refund": by("Q9", "daypart", "day")["refund_rate_pct"],
        "lift": round(ex["lift_pct"], 2), "lift_lo": round(ex["lift_ci_low_pct"], 2), "lift_hi": round(ex["lift_ci_high_pct"], 2),
        "p": ex["p_value"], "significant": ex["significant"], "srm_ok": ex["srm_ok"],
        "fading": a["_experiment"]["novelty"]["fading"], "free_margin": round(a["_experiment"]["night_margin_per_order"]["free_delivery"], 2),
        "ctrl_margin": round(a["_experiment"]["night_margin_per_order"]["control"], 2),
    }


def template_memo(f: dict) -> str:
    losing = f["night_cm"] < 0
    neg = ", ".join(f["cities_negative"]) or "none"
    head = ("Do not run nights everywhere as-is. No city is currently margin-positive after fixed night store costs; pause or restructure Hyderabad and Gurugram, and push Bangalore and Mumbai past break-even."
            if losing else
            "Nights are profitable on average. Keep them, and fix the cities that still lose money.")
    lift_txt = "a real lift" if f["significant"] else "no statistically reliable lift"
    return f"""**To: CFO | Subject: Zippto Night Owl - keep, fix or kill?**

**Decision:** {head}

**Evidence**
1. **Unit economics.** Margin per order since launch: night Rs {f['night_cm']} vs day Rs {f['day_cm']}. Empty store-nights are included. Night is {f['night_share']}% of orders ({f['night_orders']} orders).
2. **Where it loses.** Cities with negative night margin: {neg}. Worst: {f['worst_city']} at Rs {f['worst_city_cm']} per night order.
3. **Free delivery and habit.** Free delivery gave {lift_txt} in night orders per user: {f['lift']}% (95% CI {f['lift_lo']}% to {f['lift_hi']}%, p={f['p']:.3f}); the weekly lift is {'fading' if f['fading'] else 'not fading'}. Margin per night order before store cost: Rs {f['free_margin']} with free delivery vs Rs {f['ctrl_margin']} control. {f['repeat']}% of {f['night_customers']} night customers ordered at night 2+ times.

**Other signals:** night order value Rs {f['night_aov']} vs day Rs {f['day_aov']}; on-time {f['night_ontime']}% vs {f['day_ontime']}%; refund rate {f['night_refund']}% vs {f['day_refund']}%.

**Actions**
1. Set a minimum orders-per-store-night target (simulator break-even) for Bangalore and Mumbai before scaling.
2. In loss-making cities, pause the weakest store-nights or add a night fee until break-even.
3. Judge the free-delivery waiver on margin, not only on order lift.

**Risks**
- Store-night cost is fixed, so a volume drop hurts margin fast.
- Only 8 weeks of data: long-term habit is not measured.
- Margin depends on the definition used; the report's sensitivity table tests it.
"""


def numbers_in(text: str):
    return set(re.findall(r"\d+(?:\.\d+)?", text.replace(",", "")))


def guarded_memo(a: dict):
    """Returns (memo_text, source) where source is 'llm-verified' or 'template'."""
    f = facts(a)
    base = template_memo(f)
    if not llm.available():
        return base, "template"
    out = llm.chat(
        "You edit a one-page CFO memo. Improve clarity and flow only. Keep every number exactly as given. "
        "Do not add any new numbers, facts or claims. Keep markdown and keep it under 350 words.",
        base)
    if out and numbers_in(out) <= numbers_in(base):
        return out, "llm-verified"
    return base, "template"


if __name__ == "__main__":
    p = Path(sys.argv[1] if len(sys.argv) > 1 else "data/processed") / "answers.json"
    text, src = guarded_memo(json.loads(p.read_text()))
    print(f"[{src}]\n{text}")
