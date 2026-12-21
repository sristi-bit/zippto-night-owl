"""Build REPORT.md from answers.json so the report numbers ALWAYS match the repo queries.
Paste REPORT.md into a Google Doc (or export to PDF), then edit the memo and the AI judgment section in your own words."""
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from memo import guarded_memo  # noqa: E402

ROOT = Path(__file__).parent.parent
P = Path(sys.argv[1] if len(sys.argv) > 1 else "data/processed")
a = json.loads((P / "answers.json").read_text())
dq, ex, fc = a["_dq"], a["_experiment"], a["_forecast"]
memo, src = guarded_memo(a)


def md(rows, nd=2):
    return pd.DataFrame(rows).round(nd).to_markdown(index=False)


raw, dup, ref, tst = dq["raw_rows"], dq["duplicate_rows_removed"], dq["refund_rows_negative"], dq["test_orders_removed"]
L = ["# Zippto Night Owl: are late-night orders making or losing money?", "",
     f"_Auto-generated from `data/processed/answers.json` (memo source: {src})._", "",
     "## 1. CFO memo", "", memo, "",
     "## 2. Data quality (M1): issue, rows affected, fix, before and after", "",
     md([
         {"issue": "Duplicate order rows", "rows_affected": dup, "fix": "keep first row per order_id", "rows_before": raw, "rows_after": raw - dup},
         {"issue": "UTC timestamps mixed with IST", "rows_affected": dq["raw_rows_utc"], "fix": "+5h30m to UTC rows, then flag night on IST hour", "rows_before": "-", "rows_after": "all IST"},
         {"issue": "Refunds stored as negative rows", "rows_affected": ref, "fix": "removed as orders; amount attached to parent order as refund", "rows_before": raw - dup, "rows_after": raw - dup - ref},
         {"issue": "Test orders", "rows_affected": tst, "fix": "removed", "rows_before": raw - dup - ref, "rows_after": dq["clean_rows"]},
         {"issue": "Non-delivered orders", "rows_affected": dq["clean_rows"] - dq["clean_delivered_rows"], "fix": "excluded from all answers", "rows_before": dq["clean_rows"], "rows_after": dq["clean_delivered_rows"]},
         {"issue": "City spellings", "rows_affected": "see log", "fix": f"mapped to {len(dq['cities'])} cities: {', '.join(dq['cities'])}", "rows_before": "-", "rows_after": "-"},
     ]), "", "Full log:", "", "```json", json.dumps({k: v for k, v in dq.items() if k not in ("tables_found", "assumptions")}, indent=2), "```", "",
     "## 3. Unit economics (M2)", "", "Margin build-up per order, since launch:", "", md(a["M2a"]["rows"]), "",
     "By city and 4-hour band (store-night cost sits in the 00-04 band):", "", md(a["M2b"]["rows"]), "",
     "Does the conclusion depend on the margin definition?", "", md(a["_sensitivity"]), "",
     "## 4. The 12 questions (M3)", ""]
for q in [f"Q{i}" for i in range(1, 13)]:
    L += [f"### {q}. {a[q]['title']}", "", md(a[q]["rows"], 4), "", "```sql", a[q]["sql"], "```", ""]
r = ex["randomisation"]
L += ["## 5. Experiment readout (M4)", "",
      f"**Randomisation.** {r['free_users']} free vs {r['control_users']} control users. Sample-ratio p = {r['srm_p_value']:.3f} "
      f"({'OK' if r['srm_ok'] else 'PROBLEM'}); city-mix p = {r['city_mix_p_value']:.3f}; pre-launch balance below.", "",
      md([{"covariate": k, **v} for k, v in r["pre_launch_balance"].items()], 4), "",
      "**Effects (night orders, since launch).** Lift is relative to control; CI is 95%.", "", md(ex["effects"], 4), "",
      f"Pre-store margin per night order: free delivery Rs {ex['night_margin_per_order']['free_delivery']:.2f} vs control Rs {ex['night_margin_per_order']['control']:.2f}.", "",
      "**Novelty effect.** Weekly lift:", "", md(ex["novelty"]["weekly"], 3), "",
      f"Trend {ex['novelty']['slope_pct_points_per_week']:.2f} points per week (p = {ex['novelty']['slope_p_value']:.3f}); "
      f"{'the lift fades, so part of it is novelty.' if ex['novelty']['fading'] else 'no statistically reliable fade.'}", "",
      "## 6. Bonus", "",
      f"**Day-order spillover (randomised):** free {ex['day_spillover']['free_delivery']:.3f} vs control {ex['day_spillover']['control']:.3f} "
      f"day orders per user, lift {ex['day_spillover']['lift_pct']:.2f}% (95% CI {ex['day_spillover']['lift_ci_low_pct']:.2f}% to "
      f"{ex['day_spillover']['lift_ci_high_pct']:.2f}%, p = {ex['day_spillover']['p_value']:.3f}).", "",
      f"**4-week night demand forecast:** backtest vs naive baseline:", "", md(fc["backtest"]), "",
      "**Ask the data:** dashboard tab 'Ask Zippto' (English to read-only SQL).", "",
      "## 7. AI judgment (M7)", ""]
j = ROOT / "AI_JUDGMENT.md"
L += [j.read_text() if j.exists() else "_Write AI_JUDGMENT.md_", "", "## 8. Assumptions", ""]
L += [f"- **{k}**: {v}" for k, v in dq["assumptions"].items()]
L += ["", "## 9. Limits and next steps", "",
      "- 8 weeks of post-launch data: habit beyond that is unobserved.",
      "- Store-night cost is allocated to night orders; a store-by-store schedule optimiser is the next step."]
Path("REPORT.md").write_text("\n".join(L))
print("Wrote REPORT.md")
