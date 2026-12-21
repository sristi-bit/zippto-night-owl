# Zippto Night Owl: are late-night orders making or losing money?

_Auto-generated from `data/processed/answers.json` (memo source: template)._

## 1. CFO memo

**To: CFO | Subject: Zippto Night Owl - keep, fix or kill?**

**Decision:** Do not run nights everywhere as-is. No city is currently margin-positive after fixed night store costs; pause or restructure Hyderabad and Gurugram, and push Bangalore and Mumbai past break-even.

**Evidence**
1. **Unit economics.** Margin per order since launch: night Rs -21.52 vs day Rs 97.17. Empty store-nights are included. Night is 16.89% of orders (29343 orders).
2. **Where it loses.** Cities with negative night margin: Hyderabad, Gurugram, Mumbai, Bangalore. Worst: Hyderabad at Rs -52.14 per night order.
3. **Free delivery and habit.** Free delivery gave a real lift in night orders per user: 14.85% (95% CI 9.99% to 19.72%, p=0.000); the weekly lift is fading. Margin per night order before store cost: Rs 37.26 with free delivery vs Rs 61.99 control. 85.72% of 8968 night customers ordered at night 2+ times.

**Other signals:** night order value Rs 475.08 vs day Rs 575.3; on-time 80.31% vs 66.58%; refund rate 2.72% vs 1.81%.

**Actions**
1. Set a minimum orders-per-store-night target (simulator break-even) for Bangalore and Mumbai before scaling.
2. In loss-making cities, pause the weakest store-nights or add a night fee until break-even.
3. Judge the free-delivery waiver on margin, not only on order lift.

**Risks**
- Store-night cost is fixed, so a volume drop hurts margin fast.
- Only 8 weeks of data: long-term habit is not measured.
- Margin depends on the definition used; the report's sensitivity table tests it.


## 2. Data quality (M1): issue, rows affected, fix, before and after

| issue                           | rows_affected   | fix                                                          | rows_before   | rows_after   |
|:--------------------------------|:----------------|:-------------------------------------------------------------|:--------------|:-------------|
| Duplicate order rows            | 3579            | keep first row per order_id                                  | 340249        | 336670       |
| UTC timestamps mixed with IST   | 102224          | +5h30m to UTC rows, then flag night on IST hour              | -             | all IST      |
| Refunds stored as negative rows | 10128           | removed as orders; amount attached to parent order as refund | 336670        | 326542       |
| Test orders                     | 900             | removed                                                      | 326542        | 325642       |
| Non-delivered orders            | 8661            | excluded from all answers                                    | 325642        | 316981       |
| City spellings                  | see log         | mapped to 4 cities: Bangalore, Mumbai, Gurugram, Hyderabad   | -             | -            |

Full log:

```json
{
  "raw_rows": 340249,
  "raw_rows_utc": 102224,
  "unparseable_timestamps": 0,
  "refund_rows_negative": 10128,
  "exact_duplicate_rows": 1133,
  "duplicate_rows_removed": 3579,
  "duplicate_refund_rows_removed": 123,
  "duplicate_ids_with_conflicting_status": 0,
  "test_orders_removed": 900,
  "status_counts": {
    "delivered": 316981,
    "cancelled": 8661
  },
  "orders_with_refund_in_both_column_and_rows": 0,
  "cities": {
    "Bangalore": 109999,
    "Mumbai": 99664,
    "Gurugram": 58308,
    "Hyderabad": 57671
  },
  "negative_or_zero_gmv_rows": 0,
  "missing_gmv_rows": 0,
  "rider_cost_hours_missing": [],
  "packaging_cost_used": 7.0,
  "nights_since_launch": 56,
  "night_store_cost_total": 2060800.0,
  "assigned_users": {
    "free_delivery": 21098,
    "control": 20902
  },
  "clean_rows": 325642,
  "clean_delivered_rows": 316981
}
```

## 3. Unit economics (M2)

Margin build-up per order, since launch:

| daypart   |   orders |    gmv |   discounts |   refunds |   delivery_fee |   net_revenue |   rider_cost |   packaging |   night_store_cost |   contribution_margin |
|:----------|---------:|-------:|------------:|----------:|---------------:|--------------:|-------------:|------------:|-------------------:|----------------------:|
| night     |    29343 | 475.08 |      -10.84 |    -12.92 |          11.58 |        113.71 |       -58    |          -7 |             -70.23 |                -21.52 |
| day       |   144383 | 575.3  |      -11.73 |    -10.42 |          15    |        138.99 |       -34.81 |          -7 |               0    |                 97.17 |

By city and 4-hour band (store-night cost sits in the 00-04 band):

| city      | hour_band   |   orders |   cm_before_store_cost |   cm_per_order |
|:----------|:------------|---------:|-----------------------:|---------------:|
| Bangalore | 00-04       |    10070 |                  49.39 |          -1.77 |
| Bangalore | 04-08       |     1432 |                 100.88 |         100.88 |
| Bangalore | 08-12       |     8835 |                  97.19 |          97.19 |
| Bangalore | 12-16       |    10203 |                  99.62 |          99.62 |
| Bangalore | 16-20       |    14848 |                  96.97 |          96.97 |
| Bangalore | 20-24       |    13361 |                  94.44 |          94.44 |
| Gurugram  | 00-04       |     5239 |                  47.68 |         -50.65 |
| Gurugram  | 04-08       |      789 |                  95.82 |          95.82 |
| Gurugram  | 08-12       |     4624 |                  98.52 |          98.52 |
| Gurugram  | 12-16       |     5479 |                  98.96 |          98.96 |
| Gurugram  | 16-20       |     7915 |                  98.29 |          98.29 |
| Gurugram  | 20-24       |     6963 |                  95.43 |          95.43 |
| Hyderabad | 00-04       |     5061 |                  49.65 |         -52.14 |
| Hyderabad | 04-08       |      768 |                  99.9  |          99.9  |
| Hyderabad | 08-12       |     4755 |                  96.47 |          96.47 |
| Hyderabad | 12-16       |     5435 |                  98.05 |          98.05 |
| Hyderabad | 16-20       |     7749 |                  97.89 |          97.89 |
| Hyderabad | 20-24       |     6874 |                  95.72 |          95.72 |
| Mumbai    | 00-04       |     8973 |                  48.01 |          -9.41 |
| Mumbai    | 04-08       |     1340 |                  96.56 |          96.56 |
| Mumbai    | 08-12       |     8002 |                  97.8  |          97.8  |
| Mumbai    | 12-16       |     9387 |                  98.52 |          98.52 |
| Mumbai    | 16-20       |    13445 |                  97.32 |          97.32 |
| Mumbai    | 20-24       |    12179 |                  95.52 |          95.52 |

Does the conclusion depend on the margin definition?

| includes_delivery_fee   | subtracts_refunds   |   night_cm |   day_cm |
|:------------------------|:--------------------|-----------:|---------:|
| True                    | True                |     327.67 |   526.35 |
| True                    | False               |     340.58 |   536.76 |
| False                   | True                |     316.09 |   511.35 |
| False                   | False               |     329    |   521.76 |

## 4. The 12 questions (M3)

### Q1. Delivered orders after cleaning (all 16 weeks)

|   delivered_orders |
|-------------------:|
|             316981 |

```sql
SELECT COUNT(*) AS delivered_orders FROM o;
```

### Q2. Net GMV (GMV - refunds) by city since launch, ranked

| city      |     net_gmv |   rnk |
|:----------|------------:|------:|
| Bangalore | 3.21238e+07 |     1 |
| Mumbai    | 2.9164e+07  |     2 |
| Gurugram  | 1.70174e+07 |     3 |
| Hyderabad | 1.68159e+07 |     4 |

```sql
SELECT city,
       ROUND(SUM(gmv - refund), 2) AS net_gmv,
       RANK() OVER (ORDER BY SUM(gmv - refund) DESC) AS rnk
FROM o WHERE post_launch
GROUP BY city ORDER BY rnk;
```

### Q3. Night share of orders since launch (%)

|   night_share_pct |   night_orders |   total_orders |
|------------------:|---------------:|---------------:|
|             16.89 |          29343 |         173726 |

```sql
SELECT ROUND(100.0 * AVG(is_night::INT), 2) AS night_share_pct,
       COUNT(*) FILTER (WHERE is_night) AS night_orders,
       COUNT(*) AS total_orders
FROM o WHERE post_launch;
```

### Q4. Average order value (GMV) night vs day since launch

| daypart   |   avg_order_value |   orders |
|:----------|------------------:|---------:|
| night     |            475.08 |    29343 |
| day       |            575.3  |   144383 |

```sql
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS daypart,
       ROUND(AVG(gmv), 2) AS avg_order_value, COUNT(*) AS orders
FROM o WHERE post_launch GROUP BY 1 ORDER BY 1 DESC;
```

### Q5. On-time % (delivered within promised minutes) since launch

| daypart   |   on_time_pct |   orders |
|:----------|--------------:|---------:|
| night     |         80.31 |    29343 |
| day       |         66.58 |   144383 |

```sql
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS daypart,
       ROUND(100.0 * AVG((actual_min <= promised_min)::INT), 2) AS on_time_pct,
       COUNT(*) AS orders
FROM o WHERE post_launch AND actual_min IS NOT NULL AND promised_min IS NOT NULL
GROUP BY 1 ORDER BY 1 DESC;
```

### Q6. Contribution margin per order, night vs day, since launch

| daypart   |   orders |   cm_per_order |
|:----------|---------:|---------------:|
| night     |    29343 |         -21.52 |
| day       |   144383 |          97.17 |

```sql
-- CM = net revenue - rider - packaging - night store cost (night only; includes store-nights with 0 orders)
WITH g AS (
  SELECT is_night, COUNT(*) AS n, SUM(net_rev - rider_cost - pack_cost) AS pre_store
  FROM o WHERE post_launch GROUP BY is_night)
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS daypart,
       n AS orders,
       ROUND((pre_store - CASE WHEN is_night THEN (SELECT SUM(night_store_cost) FROM nscc) ELSE 0 END) / n, 2)
         AS cm_per_order
FROM g ORDER BY 1 DESC;
```

### Q7. City with the most negative CM per night order

| city      |   night_orders |   cm_per_night_order |
|:----------|---------------:|---------------------:|
| Hyderabad |           5061 |               -52.14 |
| Gurugram  |           5239 |               -50.65 |
| Mumbai    |           8973 |                -9.41 |
| Bangalore |          10070 |                -1.77 |

```sql
WITH n AS (
  SELECT city, COUNT(*) AS orders, SUM(net_rev - rider_cost - pack_cost) AS pre_store
  FROM o WHERE post_launch AND is_night GROUP BY city)
SELECT s.city, COALESCE(n.orders, 0) AS night_orders,
       ROUND((COALESCE(n.pre_store, 0) - s.night_store_cost) / NULLIF(n.orders, 0), 2) AS cm_per_night_order
FROM nscc s LEFT JOIN n USING (city)
ORDER BY cm_per_night_order ASC;
```

### Q8. Night repeat rate: customers with a night order since launch who placed 2+ night orders

|   repeat_rate_pct |   night_customers |   repeaters |
|------------------:|------------------:|------------:|
|             85.72 |              8968 |        7687 |

```sql
WITH c AS (SELECT customer_id, COUNT(*) AS k FROM o WHERE post_launch AND is_night GROUP BY 1)
SELECT ROUND(100.0 * AVG((k >= 2)::INT), 2) AS repeat_rate_pct,
       COUNT(*) AS night_customers, SUM((k >= 2)::INT) AS repeaters
FROM c;
```

### Q9. Refund rate (refunded GMV / GMV) night vs day since launch

| daypart   |   refund_rate_pct |
|:----------|------------------:|
| night     |              2.72 |
| day       |              1.81 |

```sql
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS daypart,
       ROUND(100.0 * SUM(refund) / SUM(gmv), 2) AS refund_rate_pct
FROM o WHERE post_launch GROUP BY 1 ORDER BY 1 DESC;
```

### Q10. Duplicate order rows removed

|   duplicate_rows_removed |
|-------------------------:|
|                     3579 |

```sql
SELECT SUM(is_dup::INT) AS duplicate_rows_removed FROM raw_audit;
```

### Q11. Raw rows with UTC timestamps

|   raw_rows_utc |
|---------------:|
|         102224 |

```sql
SELECT COUNT(*) FILTER (WHERE is_utc) AS raw_rows_utc FROM raw_audit;
```

### Q12. Experiment: night orders per assigned user since launch, and % lift

| grp           |   users |   night_orders |   night_orders_per_user |   lift_pct |
|:--------------|--------:|---------------:|------------------------:|-----------:|
| control       |   20902 |          13589 |                  0.6501 |       0    |
| free_delivery |   21098 |          15754 |                  0.7467 |      14.85 |

```sql
WITH nights AS (SELECT customer_id, COUNT(*) AS n FROM o WHERE post_launch AND is_night GROUP BY 1),
u AS (SELECT a.grp, COALESCE(nights.n, 0) AS n FROM assign a LEFT JOIN nights USING (customer_id)),
g AS (SELECT grp, COUNT(*) AS users, SUM(n) AS night_orders, SUM(n) * 1.0 / COUNT(*) AS orders_per_user
      FROM u GROUP BY grp)
SELECT grp, users, night_orders, ROUND(orders_per_user, 4) AS night_orders_per_user,
       ROUND(100.0 * (orders_per_user - MAX(orders_per_user) FILTER (WHERE grp = 'control') OVER ())
             / MAX(orders_per_user) FILTER (WHERE grp = 'control') OVER (), 2) AS lift_pct
FROM g ORDER BY grp;
```

## 5. Experiment readout (M4)

**Randomisation.** 21098 free vs 20902 control users. Sample-ratio p = 0.339 (OK); city-mix p = 0.008; pre-launch balance below.

| covariate   |   free_mean |   control_mean |   std_mean_diff |   p_value |
|:------------|------------:|---------------:|----------------:|----------:|
| pre_orders  |      3.4076 |         3.4141 |         -0.0021 |    0.8257 |
| pre_gmv     |   1961.78   |      1972.91   |         -0.0061 |    0.5337 |

**Effects (night orders, since launch).** Lift is relative to control; CI is 95%.

| metric                                           |   free_delivery |   control |     diff |   diff_ci_low |   diff_ci_high |   lift_pct |   lift_ci_low_pct |   lift_ci_high_pct |   p_value |   srm_p_value |   srm_ok |   significant |
|:-------------------------------------------------|----------------:|----------:|---------:|--------------:|---------------:|-----------:|------------------:|-------------------:|----------:|--------------:|---------:|--------------:|
| Conversion: share of users with a night order    |          0.2153 |    0.2118 |   0.0035 |       -0.0043 |         0.0114 |     1.6675 |           -2.065  |             5.4001 |    0.3773 |      nan      |      nan |           nan |
| Night orders per assigned user                   |          0.7467 |    0.6501 |   0.0966 |        0.067  |         0.1262 |    14.855  |            9.9865 |            19.7235 |    0      |        0.3389 |        1 |             1 |
| Frequency: night orders per ordering user        |          3.4685 |    3.0703 |   0.3982 |        0.3291 |         0.4674 |    12.9712 |           10.5777 |            15.3646 |    0      |      nan      |      nan |           nan |
| AOV: GMV per night order (user level)            |        473.893  |  474.338  |  -0.445  |       -6.4473 |         5.5572 |    -0.0938 |           -1.3586 |             1.1709 |    0.8845 |      nan      |      nan |           nan |
| Margin per assigned user (before store cost, Rs) |         27.8211 |   40.2984 | -12.4774 |      -14.1554 |       -10.7993 |   -30.9625 |          -34.363  |           -27.5619 |    0      |      nan      |      nan |           nan |

Pre-store margin per night order: free delivery Rs 37.26 vs control Rs 61.99.

**Novelty effect.** Weekly lift:

|   week_since_launch |   free_rate |   control_rate |   lift_pct |   lift_ci_low_pct |   lift_ci_high_pct |
|--------------------:|------------:|---------------:|-----------:|------------------:|-------------------:|
|                   1 |       0.108 |          0.079 |     36.574 |            26.611 |             46.536 |
|                   2 |       0.1   |          0.079 |     27.188 |            17.883 |             36.494 |
|                   3 |       0.095 |          0.085 |     12.047 |             3.847 |             20.246 |
|                   4 |       0.09  |          0.079 |     14.423 |             5.927 |             22.92  |
|                   5 |       0.088 |          0.08  |     10.191 |             1.927 |             18.455 |
|                   6 |       0.092 |          0.082 |     12.509 |             4.209 |             20.809 |
|                   7 |       0.088 |          0.082 |      7.467 |            -0.661 |             15.595 |
|                   8 |       0.084 |          0.084 |     -0.029 |            -7.496 |              7.439 |

Trend -4.26 points per week (p = 0.002); the lift fades, so part of it is novelty.

## 6. Bonus

**Day-order spillover (randomised):** free 3.454 vs control 3.421 day orders per user, lift 0.95% (95% CI -0.77% to 2.67%, p = 0.275).

**4-week night demand forecast:** backtest vs naive baseline:

| series    |   model_mape_pct |   naive_last_week_mape_pct |
|:----------|-----------------:|---------------------------:|
| ALL       |             4.6  |                       3.91 |
| Bangalore |             7.59 |                       6.29 |
| Gurugram  |             7.08 |                       7.56 |
| Hyderabad |             6.7  |                       9.47 |
| Mumbai    |            10.89 |                       9.08 |

**Ask the data:** dashboard tab 'Ask Zippto' (English to read-only SQL).

## 7. AI judgment (M7)

> TEMPLATE. Replace every line with what REALLY happened to you. Reviewers (M7, 8 points) look for specific and honest. Delete this note.

### Where AI helped
- Example: Claude wrote the first cleaning script and the SQL for the 12 queries; I read every line before using it.
- Example: it suggested the sample-ratio check and the novelty-effect check for the experiment.
- Example: it drafted the Ask Zippto SQL guard; I added tests for it.

### How I checked it
- I recomputed Q10 (duplicates) and Q11 (UTC rows) a second way in pandas/Excel. They matched.
- I tested the pipeline on synthetic data with planted answers (`tests/`), then on the real data.
- I spot-checked 20 random orders by hand: timestamp to IST, night flag, margin.
- I compared Ask Zippto's SQL against my reference answers for all 12 questions.

### One place the AI was wrong (write YOUR real one)
- What it did: (describe the wrong output, for example: "it treated refunds as a column; in the real data they were negative rows, so it dropped them as duplicate order_ids").
- How I caught it: (the check that failed).
- The fix: (what you changed, and the test that now prevents it).


## 8. Assumptions

- **night**: order hour in IST is 0,1,2,3 (00:00-03:59:59)
- **since_launch**: order time in IST >= 2026-09-28 00:00
- **delivered**: status (trimmed, lowercase) == 'delivered'
- **utc_rows**: timestamp string ends with Z / UTC / +00:00, or tz column says UTC; others are IST
- **duplicates**: same order_id after trim+upper among sale rows; first row by time is kept
- **refund_rows**: negative-amount (or type=refund) rows are not orders; abs(amount) is attached to the parent order_id (stripping trailing -R) as refund
- **test_orders**: order/customer/store id containing TEST, or an is_test flag, or type=test; removed
- **weeks**: week_start = Monday of the IST week; wk = week number since launch (1..8), 0 before launch
- **net_revenue**: gross_margin_on_goods (22%) * (gmv - discount) + delivery_fee (from cost_sheet.json)
- **store_night_cost**: cost per night-enabled store per night (2300 INR) x every night since launch, incl. nights with 0 orders
- **repeat**: customer has >= 2 night orders since launch

## 9. Limits and next steps

- 8 weeks of post-launch data: habit beyond that is unobserved.
- Store-night cost is allocated to night orders; a store-by-store schedule optimiser is the next step.