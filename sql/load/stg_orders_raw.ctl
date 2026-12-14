-- SQL*Loader control file: raw extract for the data-quality queries
-- All columns are text on purpose: the raw file has bad dates and bad numbers,
-- and the staging table must not reject them.
OPTIONS (SKIP=1, DIRECT=TRUE, ERRORS=500)
LOAD DATA
INFILE '../../data/raw/raw_orders.csv'
APPEND INTO TABLE stg_orders_raw
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
  order_id,
  restaurant_id,
  customer_id,
  order_ts_txt,
  delivered_ts_txt,
  promised_minutes,
  delivery_minutes,
  rating,
  order_value,
  delivery_fee,
  discount_amount,
  payment_method,
  order_status,
  distance_km,
  items_count,
  delay_cause
)
