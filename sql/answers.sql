-- Views available (built in pipeline/run_answers.py):
--   o            = cleaned DELIVERED orders (deduped, IST, flags is_night / post_launch)
--   raw_audit    = one row per RAW order row (order_id, raw_ts, is_utc)
--   assign       = experiment assignment (customer_id, grp)
--   nscc         = night store cost per city since launch

-- @Q1 Delivered orders after cleaning (all 16 weeks)
SELECT COUNT(*) AS delivered_orders FROM o;

-- @Q2 Net GMV (GMV - refunds) by city since launch, ranked
SELECT city,
       ROUND(SUM(gmv - refund), 2) AS net_gmv,
       RANK() OVER (ORDER BY SUM(gmv - refund) DESC) AS rnk
FROM o WHERE post_launch
GROUP BY city ORDER BY rnk;

-- @Q3 Night share of orders since launch (%)
SELECT ROUND(100.0 * AVG(is_night::INT), 2) AS night_share_pct,
       COUNT(*) FILTER (WHERE is_night) AS night_orders,
       COUNT(*) AS total_orders
FROM o WHERE post_launch;

-- @Q4 Average order value (GMV) night vs day since launch
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS daypart,
       ROUND(AVG(gmv), 2) AS avg_order_value, COUNT(*) AS orders
FROM o WHERE post_launch GROUP BY 1 ORDER BY 1 DESC;

-- @Q5 On-time % (delivered within promised minutes) since launch
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS daypart,
       ROUND(100.0 * AVG((actual_min <= promised_min)::INT), 2) AS on_time_pct,
       COUNT(*) AS orders
FROM o WHERE post_launch AND actual_min IS NOT NULL AND promised_min IS NOT NULL
GROUP BY 1 ORDER BY 1 DESC;

-- @Q6 Contribution margin per order, night vs day, since launch
-- CM = net revenue - rider - packaging - night store cost (night only; includes store-nights with 0 orders)
WITH g AS (
  SELECT is_night, COUNT(*) AS n, SUM(net_rev - rider_cost - pack_cost) AS pre_store
  FROM o WHERE post_launch GROUP BY is_night)
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS daypart,
       n AS orders,
       ROUND((pre_store - CASE WHEN is_night THEN (SELECT SUM(night_store_cost) FROM nscc) ELSE 0 END) / n, 2)
         AS cm_per_order
FROM g ORDER BY 1 DESC;

-- @Q7 City with the most negative CM per night order
WITH n AS (
  SELECT city, COUNT(*) AS orders, SUM(net_rev - rider_cost - pack_cost) AS pre_store
  FROM o WHERE post_launch AND is_night GROUP BY city)
SELECT s.city, COALESCE(n.orders, 0) AS night_orders,
       ROUND((COALESCE(n.pre_store, 0) - s.night_store_cost) / NULLIF(n.orders, 0), 2) AS cm_per_night_order
FROM nscc s LEFT JOIN n USING (city)
ORDER BY cm_per_night_order ASC;

-- @Q8 Night repeat rate: customers with a night order since launch who placed 2+ night orders
WITH c AS (SELECT customer_id, COUNT(*) AS k FROM o WHERE post_launch AND is_night GROUP BY 1)
SELECT ROUND(100.0 * AVG((k >= 2)::INT), 2) AS repeat_rate_pct,
       COUNT(*) AS night_customers, SUM((k >= 2)::INT) AS repeaters
FROM c;

-- @Q9 Refund rate (refunded GMV / GMV) night vs day since launch
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS daypart,
       ROUND(100.0 * SUM(refund) / SUM(gmv), 2) AS refund_rate_pct
FROM o WHERE post_launch GROUP BY 1 ORDER BY 1 DESC;

-- @Q10 Duplicate order rows removed
SELECT SUM(is_dup::INT) AS duplicate_rows_removed FROM raw_audit;

-- @Q11 Raw rows with UTC timestamps
SELECT COUNT(*) FILTER (WHERE is_utc) AS raw_rows_utc FROM raw_audit;

-- @M2a Margin build-up per order (GMV -> net revenue -> contribution), night vs day, since launch
WITH g AS (
  SELECT is_night, COUNT(*) AS n, SUM(gmv) gmv, SUM(discount) disc, SUM(refund) ref, SUM(delivery_fee) fee,
         SUM(net_rev) net_rev, SUM(rider_cost) rider, SUM(pack_cost) pack
  FROM o WHERE post_launch GROUP BY is_night)
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS daypart, n AS orders,
       ROUND(gmv / n, 2) AS gmv, ROUND(-disc / n, 2) AS discounts, ROUND(-ref / n, 2) AS refunds,
       ROUND(fee / n, 2) AS delivery_fee, ROUND(net_rev / n, 2) AS net_revenue,
       ROUND(-rider / n, 2) AS rider_cost, ROUND(-pack / n, 2) AS packaging,
       ROUND(-(CASE WHEN is_night THEN (SELECT SUM(night_store_cost) FROM nscc) ELSE 0 END) / n, 2) AS night_store_cost,
       ROUND((net_rev - rider - pack - CASE WHEN is_night THEN (SELECT SUM(night_store_cost) FROM nscc) ELSE 0 END) / n, 2)
         AS contribution_margin
FROM g ORDER BY 1 DESC;

-- @M2b Contribution margin per order by city and 4-hour band since launch (store-night cost sits in the 00-04 band)
WITH b AS (
  SELECT city, hour_band, COUNT(*) AS n, SUM(net_rev - rider_cost - pack_cost) AS pre
  FROM o WHERE post_launch GROUP BY 1, 2)
SELECT b.city, b.hour_band, b.n AS orders,
       ROUND(b.pre / b.n, 2) AS cm_before_store_cost,
       ROUND((b.pre - CASE WHEN b.hour_band = '00-04' THEN COALESCE(s.night_store_cost, 0) ELSE 0 END) / b.n, 2) AS cm_per_order
FROM b LEFT JOIN nscc s USING (city) ORDER BY 1, 2;

-- @Q12 Experiment: night orders per assigned user since launch, and % lift
WITH nights AS (SELECT customer_id, COUNT(*) AS n FROM o WHERE post_launch AND is_night GROUP BY 1),
u AS (SELECT a.grp, COALESCE(nights.n, 0) AS n FROM assign a LEFT JOIN nights USING (customer_id)),
g AS (SELECT grp, COUNT(*) AS users, SUM(n) AS night_orders, SUM(n) * 1.0 / COUNT(*) AS orders_per_user
      FROM u GROUP BY grp)
SELECT grp, users, night_orders, ROUND(orders_per_user, 4) AS night_orders_per_user,
       ROUND(100.0 * (orders_per_user - MAX(orders_per_user) FILTER (WHERE grp = 'control') OVER ())
             / MAX(orders_per_user) FILTER (WHERE grp = 'control') OVER (), 2) AS lift_pct
FROM g ORDER BY grp;
