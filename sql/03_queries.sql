-- =====================================================================
-- Food Delivery Analysis - Oracle analysis queries
-- Run after sql/01_ddl.sql and sql/02_load.sql.
-- Targets Oracle 12.2+ (FETCH FIRST, VALIDATE_CONVERSION).
-- Every query below is mirrored for the verification run in
-- verification/sql_mirror.sql; the two must return the same numbers.
-- =====================================================================
SET DEFINE OFF
SET LINESIZE 200
SET PAGESIZE 100
ALTER SESSION SET NLS_DATE_FORMAT = 'YYYY-MM-DD HH24:MI:SS';

-- ---------------------------------------------------------------------
-- Q1. Average delivery time and average rating per restaurant
--     Acceptance criterion: "Average delivery time and rating per
--     restaurant correct". Restaurants sorted by rating.
-- ---------------------------------------------------------------------
SELECT r.restaurant_id,
       r.restaurant_name,
       r.city,
       r.cuisine,
       COUNT(*)                                                          AS valid_deliveries,
       ROUND(AVG(f.delivery_minutes), 2)                                 AS avg_delivery_minutes,
       ROUND(AVG(CASE WHEN f.is_rating_valid = 1 THEN f.rating END), 2)  AS avg_rating,
       COUNT(CASE WHEN f.is_rating_valid = 1 THEN 1 END)                 AS rating_count,
       ROUND(100 * AVG(CASE WHEN f.is_late = 0 THEN 1 ELSE 0 END), 2)    AS on_time_rate_pct,
       ROUND(AVG(f.net_order_value), 2)                                  AS avg_order_value
FROM   fact_orders f
JOIN   dim_restaurant r ON r.restaurant_id = f.restaurant_id
WHERE  f.is_valid_delivery = 1
GROUP  BY r.restaurant_id, r.restaurant_name, r.city, r.cuisine
ORDER  BY avg_rating DESC NULLS LAST, on_time_rate_pct DESC;

-- ---------------------------------------------------------------------
-- Q2. Top 10 restaurants
--     Rule: at least 30 valid deliveries, then rating DESC, on-time %
--     DESC, delivery time ASC, restaurant_id ASC (stable tie-break).
--     ROW_NUMBER gives exactly 10 rows; RANK shows business ties.
-- ---------------------------------------------------------------------
WITH kpi AS (
  SELECT f.restaurant_id,
         r.restaurant_name,
         r.city,
         r.cuisine,
         COUNT(*)                                                        AS valid_deliveries,
         ROUND(AVG(f.delivery_minutes), 2)                               AS avg_delivery_minutes,
         ROUND(AVG(CASE WHEN f.is_rating_valid = 1 THEN f.rating END), 2) AS avg_rating,
         ROUND(100 * AVG(CASE WHEN f.is_late = 0 THEN 1 ELSE 0 END), 2)  AS on_time_rate_pct
  FROM   fact_orders f
  JOIN   dim_restaurant r ON r.restaurant_id = f.restaurant_id
  WHERE  f.is_valid_delivery = 1
  GROUP  BY f.restaurant_id, r.restaurant_name, r.city, r.cuisine
  HAVING COUNT(*) >= 30
)
SELECT ROW_NUMBER() OVER (ORDER BY avg_rating DESC, on_time_rate_pct DESC,
                                   avg_delivery_minutes ASC, restaurant_id ASC) AS rank_no,
       RANK()       OVER (ORDER BY avg_rating DESC) AS rating_rank,
       restaurant_id, restaurant_name, city, cuisine, avg_rating,
       valid_deliveries, avg_delivery_minutes, on_time_rate_pct
FROM   kpi
ORDER  BY rank_no
FETCH FIRST 10 ROWS ONLY;

-- ---------------------------------------------------------------------
-- Q3. Delay causes
--     Acceptance criterion: "delay causes summarised".
--     Share of late orders, average extra minutes, and how much of the
--     total lost time each cause explains.
-- ---------------------------------------------------------------------
WITH base AS (
  SELECT c.cause_code, c.cause_name, c.cause_group,
         COUNT(*)                                                         AS orders,
         SUM(CASE WHEN f.is_late = 1 THEN 1 ELSE 0 END)                    AS late_orders,
         ROUND(AVG(CASE WHEN f.is_late = 1 THEN f.delay_minutes END), 2)    AS avg_extra_minutes,
         ROUND(AVG(f.delivery_minutes), 2)                                 AS avg_delivery_minutes
  FROM   fact_orders f
  JOIN   dim_delay_cause c ON c.cause_code = f.delay_cause_code
  WHERE  f.is_valid_delivery = 1
  GROUP  BY c.cause_code, c.cause_name, c.cause_group
)
SELECT cause_code, cause_name, cause_group, orders, late_orders,
       ROUND(100 * late_orders / NULLIF(SUM(late_orders) OVER (), 0), 2)  AS share_of_late_orders_pct,
       avg_extra_minutes,
       avg_delivery_minutes,
       ROUND(100 * (late_orders * avg_extra_minutes)
             / NULLIF(SUM(late_orders * avg_extra_minutes) OVER (), 0), 2) AS share_of_extra_minutes_pct
FROM   base
ORDER  BY late_orders DESC;

-- ---------------------------------------------------------------------
-- Q4. Monthly trend with LAG and a 3-month moving average
--     Acceptance criterion: monthly trend correct (dashboard trend line).
-- ---------------------------------------------------------------------
WITH m AS (
  SELECT TRUNC(f.order_ts, 'MM')                                          AS month_start,
         COUNT(*)                                                         AS orders,
         ROUND(AVG(f.delivery_minutes), 2)                                 AS avg_delivery_minutes,
         ROUND(100 * AVG(CASE WHEN f.is_late = 0 THEN 1 ELSE 0 END), 2)    AS on_time_rate_pct,
         ROUND(SUM(f.net_order_value), 2)                                  AS revenue
  FROM   fact_orders f
  WHERE  f.is_valid_delivery = 1
  GROUP  BY TRUNC(f.order_ts, 'MM')
)
SELECT TO_CHAR(month_start, 'YYYY-MM')                                    AS year_month,
       orders,
       avg_delivery_minutes,
       LAG(avg_delivery_minutes) OVER (ORDER BY month_start)               AS prev_month_minutes,
       ROUND(avg_delivery_minutes
             - LAG(avg_delivery_minutes) OVER (ORDER BY month_start), 2)   AS change_vs_prev,
       ROUND(AVG(avg_delivery_minutes) OVER (ORDER BY month_start
                                             ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2)
                                                                           AS delivery_time_3m_avg,
       on_time_rate_pct,
       revenue
FROM   m
ORDER  BY month_start;

-- ---------------------------------------------------------------------
-- Q5. City and cuisine performance (slicer sources)
-- ---------------------------------------------------------------------
SELECT 'City' AS dimension, r.city AS value,
       COUNT(*) AS orders,
       ROUND(AVG(f.delivery_minutes), 2) AS avg_delivery_minutes,
       ROUND(AVG(CASE WHEN f.is_rating_valid = 1 THEN f.rating END), 2) AS avg_rating,
       ROUND(100 * AVG(CASE WHEN f.is_late = 0 THEN 1 ELSE 0 END), 2) AS on_time_rate_pct
FROM   fact_orders f JOIN dim_restaurant r ON r.restaurant_id = f.restaurant_id
WHERE  f.is_valid_delivery = 1
GROUP  BY r.city
UNION ALL
SELECT 'Cuisine', r.cuisine, COUNT(*),
       ROUND(AVG(f.delivery_minutes), 2),
       ROUND(AVG(CASE WHEN f.is_rating_valid = 1 THEN f.rating END), 2),
       ROUND(100 * AVG(CASE WHEN f.is_late = 0 THEN 1 ELSE 0 END), 2)
FROM   fact_orders f JOIN dim_restaurant r ON r.restaurant_id = f.restaurant_id
WHERE  f.is_valid_delivery = 1
GROUP  BY r.cuisine
ORDER  BY dimension, on_time_rate_pct DESC;

-- ---------------------------------------------------------------------
-- Q6. Hour x weekday heatmap (peak load)
-- ---------------------------------------------------------------------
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

-- ---------------------------------------------------------------------
-- Q7. Rating distribution with cumulative share
-- ---------------------------------------------------------------------
SELECT f.rating,
       COUNT(*) AS orders,
       ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS share_pct,
       ROUND(100 * SUM(COUNT(*)) OVER (ORDER BY f.rating) / SUM(COUNT(*)) OVER (), 2) AS cumulative_pct
FROM   fact_orders f
WHERE  f.is_valid_delivery = 1 AND f.is_rating_valid = 1
GROUP  BY f.rating
ORDER  BY f.rating;

-- ---------------------------------------------------------------------
-- Q8. Worst 10 restaurants by late-delivery rate (at least 30 deliveries)
--     Used by the Power BI "problem restaurants" table and drill-through.
-- ---------------------------------------------------------------------
SELECT r.restaurant_name, r.city,
       COUNT(*) AS valid_deliveries,
       SUM(CASE WHEN f.is_late = 1 THEN 1 ELSE 0 END) AS late_orders,
       ROUND(100 * AVG(CASE WHEN f.is_late = 1 THEN 1 ELSE 0 END), 2) AS late_rate_pct,
       ROUND(AVG(CASE WHEN f.is_late = 1 THEN f.delay_minutes END), 2) AS avg_delay_when_late,
       ROUND(AVG(f.delivery_minutes), 2) AS avg_delivery_minutes
FROM   fact_orders f JOIN dim_restaurant r ON r.restaurant_id = f.restaurant_id
WHERE  f.is_valid_delivery = 1
GROUP  BY r.restaurant_name, r.city
HAVING COUNT(*) >= 30
ORDER  BY late_rate_pct DESC, avg_delay_when_late DESC
FETCH FIRST 10 ROWS ONLY;

-- ---------------------------------------------------------------------
-- Q9. Delivery-time percentiles per city (p50, p90)
-- ---------------------------------------------------------------------
SELECT r.city,
       COUNT(*) AS valid_deliveries,
       ROUND(PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY f.delivery_minutes), 1) AS p50_minutes,
       ROUND(PERCENTILE_CONT(0.90) WITHIN GROUP (ORDER BY f.delivery_minutes), 1) AS p90_minutes,
       ROUND(AVG(f.delivery_minutes), 2) AS avg_minutes
FROM   fact_orders f JOIN dim_restaurant r ON r.restaurant_id = f.restaurant_id
WHERE  f.is_valid_delivery = 1
GROUP  BY r.city
ORDER  BY p90_minutes DESC;

-- ---------------------------------------------------------------------
-- Q10. Data-quality reconciliation: raw staging against the fact table
--      Test cases: duplicate orders, missing ratings, very long deliveries
-- ---------------------------------------------------------------------
SELECT (SELECT COUNT(*) FROM stg_orders_raw)                                AS raw_rows,
       (SELECT COUNT(DISTINCT order_id) FROM stg_orders_raw)                AS raw_distinct_order_id,
       (SELECT COUNT(*) FROM stg_orders_raw) -
         (SELECT COUNT(DISTINCT order_id) FROM stg_orders_raw)              AS duplicate_rows,
       (SELECT COUNT(*) FROM stg_orders_raw s
        WHERE VALIDATE_CONVERSION(s.order_ts_txt AS DATE,
                                  'YYYY-MM-DD HH24:MI:SS', 'NLS_DATE_LANGUAGE=English') = 0)
                                                                            AS bad_timestamps,
       (SELECT COUNT(*) FROM stg_orders_raw s WHERE s.delivery_minutes > 120) AS very_long_deliveries,
       (SELECT COUNT(*) FROM stg_orders_raw s WHERE s.order_value <= 0)      AS bad_order_values,
       (SELECT COUNT(*) FROM stg_orders_raw s
        WHERE s.rating IS NULL AND s.order_status = 'Delivered')            AS missing_rating_delivered,
       (SELECT COUNT(*) FROM fact_orders)                                   AS fact_rows,
       (SELECT COUNT(*) FROM fact_orders WHERE is_valid_delivery = 1)        AS valid_deliveries,
       (SELECT COUNT(*) FROM fact_orders WHERE is_rating_valid = 1)          AS rated_orders
FROM   dual;

-- ---------------------------------------------------------------------
-- Q11. Duplicate order detail on the raw staging table
-- ---------------------------------------------------------------------
SELECT order_id, COUNT(*) AS copies,
       MIN(order_value) AS min_value, MAX(order_value) AS max_value,
       CASE WHEN MIN(order_value) = MAX(order_value) THEN 'exact copy'
            ELSE 'conflicting copy' END AS duplicate_type
FROM   stg_orders_raw
GROUP  BY order_id
HAVING COUNT(*) > 1
ORDER  BY copies DESC, order_id
FETCH FIRST 20 ROWS ONLY;

-- ---------------------------------------------------------------------
-- Q12. Missing-rating share per restaurant (data-quality view)
-- ---------------------------------------------------------------------
SELECT r.restaurant_name,
       COUNT(*) AS valid_deliveries,
       COUNT(CASE WHEN f.is_rating_valid = 1 THEN 1 END) AS rated_orders,
       ROUND(100 * COUNT(CASE WHEN f.is_rating_valid = 1 THEN 1 END) / COUNT(*), 2) AS rating_coverage_pct
FROM   fact_orders f JOIN dim_restaurant r ON r.restaurant_id = f.restaurant_id
WHERE  f.is_valid_delivery = 1
GROUP  BY r.restaurant_name
ORDER  BY rating_coverage_pct ASC
FETCH FIRST 10 ROWS ONLY;

-- ---------------------------------------------------------------------
-- Q13. Single-row KPI card set for the dashboard header
-- ---------------------------------------------------------------------
SELECT COUNT(*)                                                             AS total_orders,
       COUNT(CASE WHEN f.order_status = 'Cancelled' THEN 1 END)             AS cancelled_orders,
       ROUND(100 * AVG(CASE WHEN f.order_status = 'Cancelled' THEN 1 ELSE 0 END), 2)
                                                                            AS cancellation_rate_pct,
       COUNT(CASE WHEN f.is_valid_delivery = 1 THEN 1 END)                  AS valid_deliveries,
       ROUND(AVG(CASE WHEN f.is_valid_delivery = 1 THEN f.delivery_minutes END), 2)
                                                                            AS avg_delivery_minutes,
       ROUND(100 * AVG(CASE WHEN f.is_valid_delivery = 1
                            THEN CASE WHEN f.is_late = 0 THEN 1 ELSE 0 END END), 2)
                                                                            AS on_time_rate_pct,
       ROUND(AVG(CASE WHEN f.is_valid_delivery = 1 AND f.is_rating_valid = 1
                      THEN f.rating END), 2)                                AS avg_rating,
       ROUND(SUM(CASE WHEN f.is_valid_delivery = 1 THEN f.net_order_value END), 2) AS gmv
FROM   fact_orders f;
