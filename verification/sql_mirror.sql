-- =====================================================================
-- SQL mirror of sql/03_queries.sql and sql/04_views.sql in SQLite dialect.
--
-- Purpose: this VM has no Oracle instance, so the Oracle scripts cannot be
-- executed here. These statements are the same logic in SQLite syntax, so
-- the verification run can show that the SQL side and the Python side
-- return the same numbers on the same data. The Oracle files stay the
-- deliverable; the differences are only dialect: TRUNC(date,'MM') ->
-- substr(order_ts,1,7), FETCH FIRST -> LIMIT, PERCENTILE_CONT -> not
-- supported (Q9 stays Oracle-only).
--
-- Each block starts with:  -- name: <id>
-- =====================================================================

-- name: q1_restaurant_kpi
SELECT r.restaurant_id,
       r.restaurant_name,
       r.city,
       r.cuisine,
       COUNT(*) AS valid_deliveries,
       ROUND(AVG(f.delivery_minutes), 2) AS avg_delivery_minutes,
       ROUND(AVG(CASE WHEN f.is_rating_valid = 1 THEN f.rating END), 2) AS avg_rating,
       COUNT(CASE WHEN f.is_rating_valid = 1 THEN 1 END) AS rating_count,
       ROUND(100.0 * AVG(CASE WHEN f.is_late = 0 THEN 1.0 ELSE 0.0 END), 2) AS on_time_rate_pct,
       ROUND(SUM(f.net_order_value), 2) AS revenue
FROM   fact_orders f
JOIN   dim_restaurant r ON r.restaurant_id = f.restaurant_id
WHERE  f.is_valid_delivery = 1
GROUP  BY r.restaurant_id, r.restaurant_name, r.city, r.cuisine
ORDER  BY avg_rating DESC, on_time_rate_pct DESC;

-- name: q2_top10
WITH kpi AS (
  SELECT f.restaurant_id,
         r.restaurant_name,
         r.city,
         COUNT(*) AS valid_deliveries,
         ROUND(AVG(f.delivery_minutes), 2) AS avg_delivery_minutes,
         ROUND(AVG(CASE WHEN f.is_rating_valid = 1 THEN f.rating END), 2) AS avg_rating,
         ROUND(100.0 * AVG(CASE WHEN f.is_late = 0 THEN 1.0 ELSE 0.0 END), 2) AS on_time_rate_pct
  FROM   fact_orders f
  JOIN   dim_restaurant r ON r.restaurant_id = f.restaurant_id
  WHERE  f.is_valid_delivery = 1
  GROUP  BY f.restaurant_id, r.restaurant_name, r.city
  HAVING COUNT(*) >= 30
)
SELECT ROW_NUMBER() OVER (ORDER BY avg_rating DESC, on_time_rate_pct DESC,
                                   avg_delivery_minutes ASC, restaurant_id ASC) AS rank_no,
       restaurant_id, restaurant_name, city, avg_rating,
       valid_deliveries, avg_delivery_minutes, on_time_rate_pct
FROM   kpi
ORDER  BY rank_no
LIMIT  10;

-- name: q3_delay_causes
WITH base AS (
  SELECT c.cause_code, c.cause_name, c.cause_group,
         COUNT(*) AS orders,
         SUM(CASE WHEN f.is_late = 1 THEN 1 ELSE 0 END) AS late_orders,
         ROUND(AVG(CASE WHEN f.is_late = 1 THEN f.delay_minutes END), 2) AS avg_extra_minutes,
         ROUND(AVG(f.delivery_minutes), 2) AS avg_delivery_minutes
  FROM   fact_orders f
  JOIN   dim_delay_cause c ON c.cause_code = f.delay_cause_code
  WHERE  f.is_valid_delivery = 1
  GROUP  BY c.cause_code, c.cause_name, c.cause_group
)
SELECT cause_code, cause_name, cause_group, orders, late_orders,
       ROUND(100.0 * late_orders / NULLIF(SUM(late_orders) OVER (), 0), 2) AS share_of_late_orders_pct,
       avg_extra_minutes, avg_delivery_minutes
FROM   base
ORDER  BY late_orders DESC;

-- name: q4_monthly_trend
WITH m AS (
  SELECT substr(f.order_ts, 1, 7) AS year_month,
         COUNT(*) AS orders,
         ROUND(AVG(f.delivery_minutes), 2) AS avg_delivery_minutes,
         ROUND(100.0 * AVG(CASE WHEN f.is_late = 0 THEN 1.0 ELSE 0.0 END), 2) AS on_time_rate_pct,
         ROUND(SUM(f.net_order_value), 2) AS revenue
  FROM   fact_orders f
  WHERE  f.is_valid_delivery = 1
  GROUP  BY substr(f.order_ts, 1, 7)
)
SELECT year_month, orders, avg_delivery_minutes, on_time_rate_pct, revenue,
       LAG(avg_delivery_minutes) OVER (ORDER BY year_month) AS prev_month_minutes,
       ROUND(avg_delivery_minutes - LAG(avg_delivery_minutes) OVER (ORDER BY year_month), 2)
         AS change_vs_prev,
       ROUND(AVG(avg_delivery_minutes) OVER (ORDER BY year_month
             ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS delivery_time_3m_avg
FROM   m
ORDER  BY year_month;

-- name: q5_city
SELECT r.city AS value,
       COUNT(*) AS valid_deliveries,
       ROUND(AVG(f.delivery_minutes), 2) AS avg_delivery_minutes,
       ROUND(AVG(CASE WHEN f.is_rating_valid = 1 THEN f.rating END), 2) AS avg_rating,
       ROUND(100.0 * AVG(CASE WHEN f.is_late = 0 THEN 1.0 ELSE 0.0 END), 2) AS on_time_rate_pct,
       ROUND(SUM(f.net_order_value), 2) AS revenue
FROM   fact_orders f
JOIN   dim_restaurant r ON r.restaurant_id = f.restaurant_id
WHERE  f.is_valid_delivery = 1
GROUP  BY r.city
ORDER  BY valid_deliveries DESC;

-- name: q6_cuisine
SELECT r.cuisine AS value,
       COUNT(*) AS valid_deliveries,
       ROUND(AVG(f.delivery_minutes), 2) AS avg_delivery_minutes,
       ROUND(AVG(CASE WHEN f.is_rating_valid = 1 THEN f.rating END), 2) AS avg_rating,
       ROUND(100.0 * AVG(CASE WHEN f.is_late = 0 THEN 1.0 ELSE 0.0 END), 2) AS on_time_rate_pct
FROM   fact_orders f
JOIN   dim_restaurant r ON r.restaurant_id = f.restaurant_id
WHERE  f.is_valid_delivery = 1
GROUP  BY r.cuisine
ORDER  BY valid_deliveries DESC;

-- name: q7_hour_weekday
SELECT f.order_hour,
       SUM(CASE WHEN f.order_weekday = 'Monday'    THEN 1 ELSE 0 END) AS mon,
       SUM(CASE WHEN f.order_weekday = 'Tuesday'   THEN 1 ELSE 0 END) AS tue,
       SUM(CASE WHEN f.order_weekday = 'Wednesday' THEN 1 ELSE 0 END) AS wed,
       SUM(CASE WHEN f.order_weekday = 'Thursday'  THEN 1 ELSE 0 END) AS thu,
       SUM(CASE WHEN f.order_weekday = 'Friday'    THEN 1 ELSE 0 END) AS fri,
       SUM(CASE WHEN f.order_weekday = 'Saturday'  THEN 1 ELSE 0 END) AS sat,
       SUM(CASE WHEN f.order_weekday = 'Sunday'    THEN 1 ELSE 0 END) AS sun,
       COUNT(*) AS total_orders
FROM   fact_orders f
WHERE  f.is_valid_delivery = 1
GROUP  BY f.order_hour
ORDER  BY f.order_hour;

-- name: q8_worst_restaurants
SELECT r.restaurant_name, r.city,
       COUNT(*) AS valid_deliveries,
       SUM(CASE WHEN f.is_late = 1 THEN 1 ELSE 0 END) AS late_orders,
       ROUND(100.0 * AVG(CASE WHEN f.is_late = 1 THEN 1.0 ELSE 0.0 END), 2) AS late_rate_pct,
       ROUND(AVG(CASE WHEN f.is_late = 1 THEN f.delay_minutes END), 2) AS avg_delay_when_late,
       ROUND(AVG(f.delivery_minutes), 2) AS avg_delivery_minutes
FROM   fact_orders f
JOIN   dim_restaurant r ON r.restaurant_id = f.restaurant_id
WHERE  f.is_valid_delivery = 1
GROUP  BY r.restaurant_name, r.city
HAVING COUNT(*) >= 30
ORDER  BY late_rate_pct DESC, avg_delay_when_late DESC
LIMIT  10;

-- name: q13_kpi_cards
SELECT COUNT(*) AS total_orders,
       COUNT(CASE WHEN order_status = 'Cancelled' THEN 1 END) AS cancelled_orders,
       ROUND(100.0 * AVG(CASE WHEN order_status = 'Cancelled' THEN 1.0 ELSE 0.0 END), 2)
         AS cancellation_rate_pct,
       COUNT(CASE WHEN is_valid_delivery = 1 THEN 1 END) AS valid_deliveries,
       ROUND(AVG(CASE WHEN is_valid_delivery = 1 THEN delivery_minutes END), 2) AS avg_delivery_minutes,
       ROUND(100.0 * AVG(CASE WHEN is_valid_delivery = 1
                              THEN CASE WHEN is_late = 0 THEN 1.0 ELSE 0.0 END END), 2) AS on_time_rate_pct,
       ROUND(AVG(CASE WHEN is_valid_delivery = 1 AND is_rating_valid = 1 THEN rating END), 2) AS avg_rating,
       ROUND(SUM(CASE WHEN is_valid_delivery = 1 THEN net_order_value END), 2) AS gmv
FROM   fact_orders;

-- name: q10_raw_vs_clean
SELECT (SELECT COUNT(*) FROM stg_orders_raw) AS raw_rows,
       (SELECT COUNT(DISTINCT order_id) FROM stg_orders_raw) AS raw_distinct_order_id,
       (SELECT COUNT(*) FROM stg_orders_raw)
         - (SELECT COUNT(DISTINCT order_id) FROM stg_orders_raw) AS duplicate_rows,
       (SELECT COUNT(*) FROM stg_orders_raw WHERE datetime(order_ts_txt) IS NULL) AS bad_timestamps,
       (SELECT COUNT(*) FROM stg_orders_raw WHERE CAST(delivery_minutes AS REAL) > 120) AS very_long_deliveries,
       (SELECT COUNT(*) FROM stg_orders_raw WHERE CAST(order_value AS REAL) <= 0) AS bad_order_values,
       (SELECT COUNT(*) FROM stg_orders_raw
         WHERE order_status = 'Delivered' AND (rating IS NULL OR rating = '')) AS missing_rating_delivered,
       (SELECT COUNT(*) FROM fact_orders) AS fact_rows,
       (SELECT COUNT(*) FROM fact_orders WHERE is_valid_delivery = 1) AS valid_deliveries,
       (SELECT COUNT(*) FROM fact_orders WHERE is_rating_valid = 1) AS rated_orders;

-- name: q11_duplicate_detail
SELECT order_id, COUNT(*) AS copies,
       MIN(CAST(order_value AS REAL)) AS min_value,
       MAX(CAST(order_value AS REAL)) AS max_value,
       CASE WHEN MIN(CAST(order_value AS REAL)) = MAX(CAST(order_value AS REAL))
            THEN 'exact copy' ELSE 'conflicting copy' END AS duplicate_type
FROM   stg_orders_raw
GROUP  BY order_id
HAVING COUNT(*) > 1
ORDER  BY copies DESC
LIMIT  20;

-- name: q12_rating_coverage
SELECT r.restaurant_name,
       COUNT(*) AS valid_deliveries,
       COUNT(CASE WHEN f.is_rating_valid = 1 THEN 1 END) AS rated_orders,
       ROUND(100.0 * COUNT(CASE WHEN f.is_rating_valid = 1 THEN 1 END) / COUNT(*), 2) AS rating_coverage_pct
FROM   fact_orders f
JOIN   dim_restaurant r ON r.restaurant_id = f.restaurant_id
WHERE  f.is_valid_delivery = 1
GROUP  BY r.restaurant_name
ORDER  BY rating_coverage_pct ASC
LIMIT  10;
