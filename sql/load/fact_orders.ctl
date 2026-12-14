-- SQL*Loader control file: fact table
-- Load this file last, after the four dimensions.
OPTIONS (SKIP=1, DIRECT=TRUE, ERRORS=50)
LOAD DATA
INFILE '../../data/clean/fact_orders.csv'
APPEND INTO TABLE fact_orders
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
  order_id,
  order_ts "TO_DATE(:order_ts, 'YYYY-MM-DD HH24:MI:SS')",
  order_date_key,
  order_hour,
  order_weekday,
  is_weekend,
  customer_id,
  restaurant_id,
  order_status,
  promised_minutes,
  delivered_ts "TO_DATE(:delivered_ts, 'YYYY-MM-DD HH24:MI:SS')",
  delivery_minutes,
  delay_minutes,
  is_late,
  rating,
  is_rating_valid,
  order_value,
  delivery_fee,
  discount_amount,
  net_order_value,
  payment_method,
  distance_km,
  items_count,
  delay_cause_code,
  is_valid_delivery
)
