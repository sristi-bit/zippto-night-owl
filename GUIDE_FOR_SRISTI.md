# Your game plan (read this first)

## 0. Be honest about one thing
- I could not download the dataset (my sandbox blocks that host).
- So the code is tested on **fake data with planted answers**, not your real files.
- Real column names may differ. `make inspect` shows them. Send me that output, or the zip, and I finish the mapping in minutes.
- Never submit numbers from the fake data.

## 1. The real scoring sheet (from the brief) and where each point comes from

| Area | Pts | What gets you full marks | Where it is in the kit |
|------|-----|--------------------------|------------------------|
| Data quality | 12 | Find every planted issue, with rows affected and before/after counts | `clean.py`, report section 2, dashboard "Data quality" |
| Unit economics | 18 | Correct build-up GMV to net revenue to margin, by hour band AND city, right conclusion | queries M2a, M2b, heatmap, waterfall, sensitivity table |
| 12 questions | 20 | Match their answer key | `sql/answers.sql`, 2 methods for Q10 and Q11 |
| Experiment | 20 | Randomisation check, conversion / frequency / AOV / margin, CI, p-value, novelty over weeks | `experiment.py`, dashboard "Experiment" |
| Dashboard | 12 | Right numbers, filters: city, hour band, week, group, plus drill-down | sidebar filters, "Drill-down" tab |
| CFO memo | 10 | One clear decision, 3 evidence points, risks | `memo.py` (then rewrite in your words) |
| AI judgment | 8 | Specific and honest, with ONE real mistake the AI made | `AI_JUDGMENT.md` (you write it) |
| Bonus | +30 | Day spillover, 4-week forecast, ask-the-data chat | all three are built in |

**Where marks are lost (check each one on the real data):**
1. Refunds are **negative rows**. They share the order_id of the real order. If you drop "duplicates" by order_id you delete them. The code separates them first.
2. **Test orders** exist. The code looks for TEST in order, customer and store ids, an is_test flag, or type=test. Check the log count and look at 10 removed rows.
3. Timestamps mix **UTC and IST**. A wrong night flag changes everything.
4. City spellings: open `dq_log.json`, check the city list has exactly 4 cities.
5. Night store cost for **every** store-night since launch, even with 0 orders.
6. Wrong launch cut: 28 Sep 00:00 IST.
7. Experiment: use **all assigned users** (including users with 0 orders).

**Only you can do these (AI cannot):**
- Look at the real data and fix column names (send me `make inspect`, I do it in minutes).
- Rewrite the memo in your own voice with your real decision.
- Write `AI_JUDGMENT.md` with ONE real mistake the AI made. Do not invent one.
- Practise explaining the code out loud (section 6).

## 2. Day plan (commit every day)
- **Mon 21 Dec (today)**: download data, `make inspect`, fix column names in `clean.py`, `make clean`. Commit.
- **Tue 22**: `make answers`. Check every number by hand (see section 3). Commit.
- **Wed 23**: look at city results, margin definition, sensitivity. Commit.
- **Thu 24**: deploy app to Streamlit Cloud, add API key in Secrets, test in incognito. Commit.
- **Fri 25**: `make report`, edit the memo, publish report as Google Doc (anyone with link). Commit.
- **Sat 26**: full re-check, README, practice walkthrough. Commit.
- **Sun 27**: submit by 6 PM. Do not wait for 11:59 PM.

## 3. Manual checks (these catch the traps)
- Q1: raw rows minus duplicates minus non-delivered. Does it add up?
- Q10 and Q11: count them a second way in Excel or pandas. Must match.
- Q6: night cost must include store-nights with zero orders. Check `nights_since_launch` = days from 28 Sep to last data day.
- Q2 and others: only orders on or after 28 Sep 00:00 **IST**.
- Look at `dq_log.json`. If `unparseable_timestamps` is not 0, fix it.
- Check city names in the log (Bangalore vs Bengaluru). Merge any that are the same.
- Check promo codes: if discount is not a column, find it in the promo table and join it.

## 4. Choices you must be able to defend
- Net revenue = GMV - discount - refund + delivery fee. The sensitivity table shows the other 3 definitions.
- If night CM is negative under all 4 definitions, your verdict is solid.
- Repeat rate = 2 or more night orders since launch.
- Experiment: all assigned users are the denominator, including users with 0 orders.

## 5. To be top 5, spend the extra hours here
1. Make the memo a clear decision by city, not a summary.
2. Add one real insight from the data (for example: which hours lose the most money). Put it in the memo.
3. Test Ask Zippto on all 12 questions. Write "12/12 correct" only if it is true.
4. Polish the first screen of the dashboard. A reviewer decides in 10 seconds.

## 6. Walkthrough Q&A (20 minutes, they ask about your code)
- **Why DuckDB?** Fast SQL on 300k rows, no server, queries are readable.
- **How did you find UTC rows?** Timestamp suffix Z/UTC/+00:00 or a tz column. Others are IST. Add 5h30m to UTC.
- **Which duplicate did you keep?** The earliest by time, after trimming and uppercasing order_id. I also logged conflicting-status duplicates.
- **Why include empty store-nights?** The cost is paid even with 0 orders. Leaving them out hides the loss.
- **Why Welch t-test?** Orders per user are counts with unequal variance. Large sample, so t-test is fine.
- **What is the sample-ratio check?** Tests that the split is really 50/50. A bad split means the experiment is broken.
- **How do you stop the LLM from lying in the memo?** Numbers come from SQL. A checker rejects any number not in the original text.
- **How is Ask Zippto safe?** Only one SELECT, forbidden keywords blocked, DuckDB external access off, result limit.
- **What would you do next?** Store-night schedule optimiser, longer holdout, day-order spillover.

## 7. Submit form: 3-line summary (edit after your real numbers)
1. Cleans 300k Zippto orders, answers all 12 questions in SQL, and gives a keep/fix/cut decision by city.
2. Built with DuckDB + Streamlit; Gen AI writes read-only SQL for plain-English questions, and a number-checked CFO memo.
3. Next: store-night schedule optimiser and a longer holdout to measure habit value.

## 8. Do not
- Do not submit with the fake data.
- Do not claim things you cannot explain.
- Do not commit your API key.
