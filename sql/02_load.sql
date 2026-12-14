-- =====================================================================
-- Food Delivery Analysis - Oracle load scripts
-- Prerequisite: sql/01_ddl.sql has been run, and the cleaned CSV files
-- from python/02_clean_food_delivery.py are on the database server.
--
-- Two load routes are given. Use the external-table route (section A)
-- when the CSVs are on the DB server; use SQL*Loader (section B) when
-- you must push the files with sqlldr from the client.
-- =====================================================================
SET DEFINE OFF
SET SERVEROUTPUT ON

-- =====================================================================
-- A. External table route (no sqlldr needed, files on the DB server)
-- =====================================================================
-- One-time directory object. Ask the DBA for the CREATE ANY DIRECTORY right,
-- or use an existing directory of the project schema.
-- CREATE OR REPLACE DIRECTORY food_data_dir AS '/opt/project/data/clean';

BEGIN
  EXECUTE IMMEDIATE 'DROP TABLE ext_fact_orders';
EXCEPTION WHEN OTHERS THEN NULL;
END;
/

CREATE TABLE ext_fact_orders (
  order_id          VARCHAR2(15),
  order_ts          VARCHAR2(19),
  order_date_key    NUMBER(8),
  order_hour        NUMBER(2),
  order_weekday     VARCHAR2(10),
  is_weekend        NUMBER(1),
  customer_id       VARCHAR2(10),
  restaurant_id     VARCHAR2(10),
  order_status      VARCHAR2(15),
  promised_minutes  NUMBER(3),
  delivered_ts      VARCHAR2(19),
  delivery_minutes  NUMBER(4),
  delay_minutes     NUMBER(5),
  is_late           NUMBER(1),
  rating            NUMBER(2),
  is_rating_valid   NUMBER(1),
  order_value       NUMBER(10,2),
  delivery_fee      NUMBER(8,2),
  discount_amount   NUMBER(10,2),
  net_order_value   NUMBER(10,2),
  payment_method    VARCHAR2(10),
  distance_km       NUMBER(4,1),
  items_count       NUMBER(2),
  delay_cause_code  VARCHAR2(25),
  is_valid_delivery NUMBER(1)
)
ORGANIZATION EXTERNAL (
  TYPE ORACLE_LOADER
  DEFAULT DIRECTORY food_data_dir
  ACCESS PARAMETERS (
    RECORDS DELIMITED BY NEWLINE
    SKIP 1
    FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
    MISSING FIELD VALUES ARE NULL
  )
  LOCATION ('fact_orders.csv')
)
REJECT LIMIT UNLIMITED;

BEGIN
  EXECUTE IMMEDIATE 'DROP TABLE ext_dim_restaurant';
EXCEPTION WHEN OTHERS THEN NULL;
END;
/
CREATE TABLE ext_dim_restaurant (
  restaurant_id           VARCHAR2(10),
  restaurant_name         VARCHAR2(80),
  city                    VARCHAR2(40),
  cuisine                 VARCHAR2(40),
  price_band              VARCHAR2(20),
  quality_score_reference NUMBER(3,2),
  price_band_rank         NUMBER(1)
)
ORGANIZATION EXTERNAL (
  TYPE ORACLE_LOADER DEFAULT DIRECTORY food_data_dir
  ACCESS PARAMETERS (RECORDS DELIMITED BY NEWLINE SKIP 1
                     FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
                     MISSING FIELD VALUES ARE NULL)
  LOCATION ('dim_restaurant.csv')
) REJECT LIMIT UNLIMITED;

BEGIN
  EXECUTE IMMEDIATE 'DROP TABLE ext_dim_customer';
EXCEPTION WHEN OTHERS THEN NULL;
END;
/
CREATE TABLE ext_dim_customer (
  customer_id VARCHAR2(10), city VARCHAR2(40), segment VARCHAR2(20), signup_date VARCHAR2(10)
)
ORGANIZATION EXTERNAL (
  TYPE ORACLE_LOADER DEFAULT DIRECTORY food_data_dir
  ACCESS PARAMETERS (RECORDS DELIMITED BY NEWLINE SKIP 1
                     FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
                     MISSING FIELD VALUES ARE NULL)
  LOCATION ('dim_customer.csv')
) REJECT LIMIT UNLIMITED;

BEGIN
  EXECUTE IMMEDIATE 'DROP TABLE ext_dim_date';
EXCEPTION WHEN OTHERS THEN NULL;
END;
/
CREATE TABLE ext_dim_date (
  date_key NUMBER(8), full_date VARCHAR2(10), year NUMBER(4), quarter VARCHAR2(2),
  month_number NUMBER(2), month_name VARCHAR2(20), month_short VARCHAR2(3),
  year_month VARCHAR2(7), day_of_month NUMBER(2), weekday_name VARCHAR2(10), is_weekend NUMBER(1)
)
ORGANIZATION EXTERNAL (
  TYPE ORACLE_LOADER DEFAULT DIRECTORY food_data_dir
  ACCESS PARAMETERS (RECORDS DELIMITED BY NEWLINE SKIP 1
                     FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"')
  LOCATION ('dim_date.csv')
) REJECT LIMIT UNLIMITED;

BEGIN
  EXECUTE IMMEDIATE 'DROP TABLE ext_dim_delay_cause';
EXCEPTION WHEN OTHERS THEN NULL;
END;
/
CREATE TABLE ext_dim_delay_cause (
  cause_code VARCHAR2(25), cause_name VARCHAR2(60), cause_group VARCHAR2(25)
)
ORGANIZATION EXTERNAL (
  TYPE ORACLE_LOADER DEFAULT DIRECTORY food_data_dir
  ACCESS PARAMETERS (RECORDS DELIMITED BY NEWLINE SKIP 1
                     FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"')
  LOCATION ('dim_delay_cause.csv')
) REJECT LIMIT UNLIMITED;

-- ---- load dimensions first, facts last (foreign keys) -----------------
INSERT INTO dim_restaurant (restaurant_id, restaurant_name, city, cuisine,
                            price_band, price_band_rank, quality_score_reference)
SELECT restaurant_id, restaurant_name, city, cuisine, price_band,
       price_band_rank, quality_score_reference
FROM   ext_dim_restaurant;

INSERT INTO dim_customer (customer_id, city, segment, signup_date)
SELECT customer_id, city, segment, TO_DATE(signup_date, 'YYYY-MM-DD')
FROM   ext_dim_customer;

INSERT INTO dim_date (date_key, full_date, year, quarter, month_number, month_name,
                      month_short, year_month, day_of_month, weekday_name, is_weekend)
SELECT date_key, TO_DATE(full_date, 'YYYY-MM-DD'), year, quarter, month_number, month_name,
       month_short, year_month, day_of_month, weekday_name, is_weekend
FROM   ext_dim_date;

INSERT INTO dim_delay_cause (cause_code, cause_name, cause_group)
SELECT cause_code, cause_name, cause_group FROM ext_dim_delay_cause;

INSERT INTO fact_orders (order_id, order_ts, order_date_key, order_hour, order_weekday,
                         is_weekend, customer_id, restaurant_id, order_status,
                         promised_minutes, delivered_ts, delivery_minutes, delay_minutes,
                         is_late, rating, is_rating_valid, order_value, delivery_fee,
                         discount_amount, net_order_value, payment_method, distance_km,
                         items_count, delay_cause_code, is_valid_delivery)
SELECT order_id,
       TO_DATE(order_ts, 'YYYY-MM-DD HH24:MI:SS'),
       order_date_key, order_hour, order_weekday, is_weekend, customer_id, restaurant_id,
       order_status, promised_minutes,
       TO_DATE(delivered_ts, 'YYYY-MM-DD HH24:MI:SS'),
       delivery_minutes, delay_minutes, is_late, rating, is_rating_valid,
       order_value, delivery_fee, discount_amount, net_order_value, payment_method,
       distance_km, items_count, delay_cause_code, is_valid_delivery
FROM   ext_fact_orders;

COMMIT;

-- ---- row-count reconciliation ----------------------------------------
SELECT 'dim_restaurant'   AS object_name, COUNT(*) AS row_count FROM dim_restaurant
UNION ALL SELECT 'dim_customer',   COUNT(*) FROM dim_customer
UNION ALL SELECT 'dim_date',       COUNT(*) FROM dim_date
UNION ALL SELECT 'dim_delay_cause', COUNT(*) FROM dim_delay_cause
UNION ALL SELECT 'fact_orders',    COUNT(*) FROM fact_orders
ORDER BY object_name;

-- =====================================================================
-- B. SQL*Loader route (files on the client)
--    sqlldr user/pass@db control=sql/load/dim_restaurant.ctl
--    sqlldr user/pass@db control=sql/load/dim_customer.ctl
--    sqlldr user/pass@db control=sql/load/dim_date.ctl
--    sqlldr user/pass@db control=sql/load/dim_delay_cause.ctl
--    sqlldr user/pass@db control=sql/load/fact_orders.ctl
--    The control files are in sql/load/, and sql/load/run_sqlldr.sh runs them
--    in the right order.
-- =====================================================================

-- =====================================================================
-- C. Load the raw extract for the data-quality queries (Q10-Q12)
-- =====================================================================
-- CREATE OR REPLACE DIRECTORY food_raw_dir AS '/opt/project/data/raw';
-- Then repeat the external-table pattern above with raw_orders.csv into
-- stg_orders_raw (see sql/load/stg_orders_raw.ctl for the sqlldr version).
