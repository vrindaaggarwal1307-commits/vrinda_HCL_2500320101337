-- =====================================================================
-- Food Delivery Analysis - Oracle views
-- The views hold the KPI logic once, so queries, Power BI and any
-- scheduled report all read the same definition.
-- Run after sql/01_ddl.sql and sql/02_load.sql.
-- =====================================================================
SET DEFINE OFF

CREATE OR REPLACE VIEW vw_restaurant_kpi AS
SELECT r.restaurant_id,
       r.restaurant_name,
       r.city,
       r.cuisine,
       r.price_band,
       COUNT(*)                                                          AS total_orders,
       COUNT(CASE WHEN f.order_status = 'Cancelled' THEN 1 END)          AS cancelled_orders,
       COUNT(CASE WHEN f.is_valid_delivery = 1 THEN 1 END)               AS valid_deliveries,
       ROUND(AVG(CASE WHEN f.is_valid_delivery = 1 THEN f.delivery_minutes END), 2)
                                                                         AS avg_delivery_minutes,
       ROUND(AVG(CASE WHEN f.is_valid_delivery = 1 AND f.is_rating_valid = 1
                      THEN f.rating END), 2)                             AS avg_rating,
       COUNT(CASE WHEN f.is_rating_valid = 1 THEN 1 END)                 AS rating_count,
       ROUND(100 * AVG(CASE WHEN f.is_valid_delivery = 1
                            THEN CASE WHEN f.is_late = 0 THEN 1 ELSE 0 END END), 2)
                                                                         AS on_time_rate_pct,
       ROUND(100 * AVG(CASE WHEN f.is_valid_delivery = 1
                            THEN CASE WHEN f.is_late = 1 THEN 1 ELSE 0 END END), 2)
                                                                         AS late_rate_pct,
       ROUND(SUM(CASE WHEN f.is_valid_delivery = 1 THEN f.net_order_value END), 2) AS revenue,
       ROUND(AVG(CASE WHEN f.is_valid_delivery = 1 THEN f.net_order_value END), 2)
                                                                         AS avg_order_value
FROM   fact_orders f
JOIN   dim_restaurant r ON r.restaurant_id = f.restaurant_id
GROUP  BY r.restaurant_id, r.restaurant_name, r.city, r.cuisine, r.price_band;

COMMENT ON VIEW vw_restaurant_kpi IS
  'One row per restaurant: delivery time, rating, on-time rate, revenue. Delivery and rating averages use different order sets by design.';

CREATE OR REPLACE VIEW vw_top10_restaurants AS
WITH ranked AS (
  SELECT k.*,
         ROW_NUMBER() OVER (ORDER BY k.avg_rating DESC, k.on_time_rate_pct DESC,
                                     k.avg_delivery_minutes ASC, k.restaurant_id ASC) AS rank_no
  FROM   vw_restaurant_kpi k
  WHERE  k.valid_deliveries >= 30
)
SELECT rank_no, restaurant_id, restaurant_name, city, cuisine,
       avg_rating, rating_count, avg_delivery_minutes, on_time_rate_pct, valid_deliveries
FROM   ranked
WHERE  rank_no <= 10;

CREATE OR REPLACE VIEW vw_delay_cause_summary AS
WITH base AS (
  SELECT c.cause_code, c.cause_name, c.cause_group,
         COUNT(*)                                                      AS orders,
         SUM(CASE WHEN f.is_late = 1 THEN 1 ELSE 0 END)                 AS late_orders,
         ROUND(AVG(CASE WHEN f.is_late = 1 THEN f.delay_minutes END), 2) AS avg_extra_minutes,
         ROUND(AVG(f.delivery_minutes), 2)                              AS avg_delivery_minutes
  FROM   fact_orders f
  JOIN   dim_delay_cause c ON c.cause_code = f.delay_cause_code
  WHERE  f.is_valid_delivery = 1
  GROUP  BY c.cause_code, c.cause_name, c.cause_group
)
SELECT cause_code, cause_name, cause_group, orders, late_orders,
       ROUND(100 * late_orders / NULLIF(SUM(late_orders) OVER (), 0), 2) AS share_of_late_orders_pct,
       avg_extra_minutes, avg_delivery_minutes
FROM   base;

CREATE OR REPLACE VIEW vw_monthly_trend AS
WITH m AS (
  SELECT TRUNC(f.order_ts, 'MM')                                       AS month_start,
         COUNT(*)                                                      AS orders,
         ROUND(AVG(f.delivery_minutes), 2)                              AS avg_delivery_minutes,
         ROUND(100 * AVG(CASE WHEN f.is_late = 0 THEN 1 ELSE 0 END), 2) AS on_time_rate_pct,
         ROUND(AVG(CASE WHEN f.is_rating_valid = 1 THEN f.rating END), 2) AS avg_rating,
         ROUND(SUM(f.net_order_value), 2)                               AS revenue
  FROM   fact_orders f
  WHERE  f.is_valid_delivery = 1
  GROUP  BY TRUNC(f.order_ts, 'MM')
)
SELECT TO_CHAR(month_start, 'YYYY-MM') AS year_month,
       month_start,
       orders,
       avg_delivery_minutes,
       LAG(avg_delivery_minutes) OVER (ORDER BY month_start)            AS prev_month_minutes,
       ROUND(AVG(avg_delivery_minutes) OVER (ORDER BY month_start
                                             ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2)
                                                                        AS delivery_time_3m_avg,
       on_time_rate_pct,
       avg_rating,
       revenue
FROM   m;

CREATE OR REPLACE VIEW vw_city_performance AS
SELECT r.city,
       COUNT(*)                                                         AS valid_deliveries,
       ROUND(AVG(f.delivery_minutes), 2)                                AS avg_delivery_minutes,
       ROUND(AVG(CASE WHEN f.is_rating_valid = 1 THEN f.rating END), 2) AS avg_rating,
       ROUND(100 * AVG(CASE WHEN f.is_late = 0 THEN 1 ELSE 0 END), 2)   AS on_time_rate_pct,
       ROUND(SUM(f.net_order_value), 2)                                 AS revenue
FROM   fact_orders f
JOIN   dim_restaurant r ON r.restaurant_id = f.restaurant_id
WHERE  f.is_valid_delivery = 1
GROUP  BY r.city;

CREATE OR REPLACE VIEW vw_cuisine_performance AS
SELECT r.cuisine,
       COUNT(*)                                                         AS valid_deliveries,
       ROUND(AVG(f.delivery_minutes), 2)                                AS avg_delivery_minutes,
       ROUND(AVG(CASE WHEN f.is_rating_valid = 1 THEN f.rating END), 2) AS avg_rating,
       ROUND(100 * AVG(CASE WHEN f.is_late = 0 THEN 1 ELSE 0 END), 2)   AS on_time_rate_pct
FROM   fact_orders f
JOIN   dim_restaurant r ON r.restaurant_id = f.restaurant_id
WHERE  f.is_valid_delivery = 1
GROUP  BY r.cuisine;

CREATE OR REPLACE VIEW vw_dashboard_kpi AS
SELECT COUNT(*)                                                         AS total_orders,
       COUNT(CASE WHEN order_status = 'Cancelled' THEN 1 END)           AS cancelled_orders,
       ROUND(100 * AVG(CASE WHEN order_status = 'Cancelled' THEN 1 ELSE 0 END), 2)
                                                                        AS cancellation_rate_pct,
       COUNT(CASE WHEN is_valid_delivery = 1 THEN 1 END)                AS valid_deliveries,
       ROUND(AVG(CASE WHEN is_valid_delivery = 1 THEN delivery_minutes END), 2)
                                                                        AS avg_delivery_minutes,
       ROUND(100 * AVG(CASE WHEN is_valid_delivery = 1
                            THEN CASE WHEN is_late = 0 THEN 1 ELSE 0 END END), 2)
                                                                        AS on_time_rate_pct,
       ROUND(AVG(CASE WHEN is_valid_delivery = 1 AND is_rating_valid = 1
                      THEN rating END), 2)                              AS avg_rating,
       ROUND(SUM(CASE WHEN is_valid_delivery = 1 THEN net_order_value END), 2) AS gmv
FROM   fact_orders;

CREATE OR REPLACE VIEW vw_data_quality_summary AS
SELECT 'clean fact rows'                   AS check_name, TO_CHAR(COUNT(*)) AS check_value FROM fact_orders
UNION ALL SELECT 'valid deliveries',        TO_CHAR(COUNT(*)) FROM fact_orders WHERE is_valid_delivery = 1
UNION ALL SELECT 'very long deliveries',    TO_CHAR(COUNT(*)) FROM fact_orders WHERE delivery_minutes > 120
UNION ALL SELECT 'missing ratings',         TO_CHAR(COUNT(*)) FROM fact_orders WHERE is_rating_valid = 0
UNION ALL SELECT 'cancelled orders',        TO_CHAR(COUNT(*)) FROM fact_orders WHERE order_status = 'Cancelled'
UNION ALL SELECT 'raw staging rows',        TO_CHAR(COUNT(*)) FROM stg_orders_raw
UNION ALL SELECT 'duplicate raw rows',      TO_CHAR(COUNT(*) - COUNT(DISTINCT order_id)) FROM stg_orders_raw;

PROMPT Views created: vw_restaurant_kpi, vw_top10_restaurants, vw_delay_cause_summary,
PROMPT vw_monthly_trend, vw_city_performance, vw_cuisine_performance,
PROMPT vw_dashboard_kpi, vw_data_quality_summary.
