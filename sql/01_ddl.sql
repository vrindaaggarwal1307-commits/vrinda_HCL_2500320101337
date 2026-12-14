-- =====================================================================
-- Food Delivery Analysis - Oracle DDL (star schema)
-- Project 19, II Year Data Analyst project
-- Run as the project schema owner:  sqlplus user/pass@db @01_ddl.sql
-- =====================================================================
SET DEFINE OFF
SET SERVEROUTPUT ON

-- ---------------------------------------------------------------- clean run
BEGIN
  FOR t IN (SELECT table_name FROM user_tables
            WHERE table_name IN ('FACT_ORDERS','DIM_RESTAURANT','DIM_CUSTOMER',
                                 'DIM_DATE','DIM_DELAY_CAUSE','STG_ORDERS_RAW'))
  LOOP
    EXECUTE IMMEDIATE 'DROP TABLE ' || t.table_name || ' CASCADE CONSTRAINTS PURGE';
  END LOOP;
END;
/

-- ---------------------------------------------------------------- dimensions
CREATE TABLE dim_restaurant (
  restaurant_id           VARCHAR2(10)   NOT NULL,
  restaurant_name         VARCHAR2(80)   NOT NULL,
  city                    VARCHAR2(40)   NOT NULL,
  cuisine                 VARCHAR2(40)   NOT NULL,
  price_band              VARCHAR2(20)   NOT NULL,
  price_band_rank         NUMBER(1)      NOT NULL,
  quality_score_reference NUMBER(3,2),
  CONSTRAINT pk_dim_restaurant PRIMARY KEY (restaurant_id),
  CONSTRAINT ck_price_band CHECK (price_band IN ('Budget','Mid','Premium'))
);

CREATE TABLE dim_customer (
  customer_id  VARCHAR2(10) NOT NULL,
  city         VARCHAR2(40) NOT NULL,
  segment      VARCHAR2(20) NOT NULL,
  signup_date  DATE,
  CONSTRAINT pk_dim_customer PRIMARY KEY (customer_id),
  CONSTRAINT ck_segment CHECK (segment IN ('New','Returning','Loyal'))
);

CREATE TABLE dim_date (
  date_key     NUMBER(8)    NOT NULL,
  full_date    DATE         NOT NULL,
  year         NUMBER(4)    NOT NULL,
  quarter      VARCHAR2(2)  NOT NULL,
  month_number NUMBER(2)    NOT NULL,
  month_name   VARCHAR2(20) NOT NULL,
  month_short  VARCHAR2(3)  NOT NULL,
  year_month   VARCHAR2(7)  NOT NULL,
  day_of_month NUMBER(2)    NOT NULL,
  weekday_name VARCHAR2(10) NOT NULL,
  is_weekend   NUMBER(1)    NOT NULL,
  CONSTRAINT pk_dim_date PRIMARY KEY (date_key)
);

CREATE TABLE dim_delay_cause (
  cause_code  VARCHAR2(25) NOT NULL,
  cause_name  VARCHAR2(60) NOT NULL,
  cause_group VARCHAR2(25) NOT NULL,
  CONSTRAINT pk_dim_delay_cause PRIMARY KEY (cause_code)
);

-- ---------------------------------------------------------------- fact
CREATE TABLE fact_orders (
  order_id          VARCHAR2(15)  NOT NULL,
  order_ts          DATE          NOT NULL,
  order_date_key    NUMBER(8)     NOT NULL,
  order_hour        NUMBER(2)     NOT NULL,
  order_weekday     VARCHAR2(10)  NOT NULL,
  is_weekend        NUMBER(1)     NOT NULL,
  customer_id       VARCHAR2(10)  NOT NULL,
  restaurant_id     VARCHAR2(10)  NOT NULL,
  order_status      VARCHAR2(15)  NOT NULL,
  promised_minutes  NUMBER(3),
  delivered_ts      DATE,
  delivery_minutes  NUMBER(4),
  delay_minutes     NUMBER(5),
  is_late           NUMBER(1)     NOT NULL,
  rating            NUMBER(2),
  is_rating_valid   NUMBER(1)     NOT NULL,
  order_value       NUMBER(10,2),
  delivery_fee      NUMBER(8,2),
  discount_amount   NUMBER(10,2),
  net_order_value   NUMBER(10,2),
  payment_method    VARCHAR2(10),
  distance_km       NUMBER(4,1),
  items_count       NUMBER(2),
  delay_cause_code  VARCHAR2(25)  NOT NULL,
  is_valid_delivery NUMBER(1)     NOT NULL,
  CONSTRAINT pk_fact_orders PRIMARY KEY (order_id),
  CONSTRAINT fk_fact_restaurant FOREIGN KEY (restaurant_id) REFERENCES dim_restaurant (restaurant_id),
  CONSTRAINT fk_fact_customer   FOREIGN KEY (customer_id)   REFERENCES dim_customer (customer_id),
  CONSTRAINT fk_fact_date       FOREIGN KEY (order_date_key) REFERENCES dim_date (date_key),
  CONSTRAINT fk_fact_cause      FOREIGN KEY (delay_cause_code) REFERENCES dim_delay_cause (cause_code),
  CONSTRAINT ck_order_status    CHECK (order_status IN ('Delivered','Cancelled')),
  CONSTRAINT ck_is_valid        CHECK (is_valid_delivery IN (0,1)),
  CONSTRAINT ck_rating_range    CHECK (rating IS NULL OR rating BETWEEN 1 AND 5)
);

CREATE INDEX ix_fact_restaurant ON fact_orders (restaurant_id);
CREATE INDEX ix_fact_date       ON fact_orders (order_date_key);
CREATE INDEX ix_fact_cause      ON fact_orders (delay_cause_code);
CREATE INDEX ix_fact_valid      ON fact_orders (is_valid_delivery, is_late);

-- ---------------------------------------------------------------- staging
-- Raw copy, exactly as delivered by the source file. Kept so that the
-- data-quality queries can compare raw against clean.
CREATE TABLE stg_orders_raw (
  order_id          VARCHAR2(15),
  restaurant_id     VARCHAR2(10),
  customer_id       VARCHAR2(10),
  order_ts_txt      VARCHAR2(30),
  delivered_ts_txt  VARCHAR2(30),
  promised_minutes  NUMBER(3),
  delivery_minutes  NUMBER(4),
  rating            NUMBER(2),
  order_value       NUMBER(10,2),
  delivery_fee      NUMBER(8,2),
  discount_amount   NUMBER(10,2),
  payment_method    VARCHAR2(10),
  order_status      VARCHAR2(15),
  distance_km       NUMBER(4,1),
  items_count       NUMBER(2),
  delay_cause       VARCHAR2(25)
);

COMMENT ON TABLE  fact_orders            IS 'One row per order. Grain: order_id.';
COMMENT ON COLUMN fact_orders.is_valid_delivery IS '1 = delivered, 1-120 minutes, order value > 0. Used by every delivery KPI.';
COMMENT ON COLUMN fact_orders.is_rating_valid   IS '1 = rating present and between 1 and 5. Used by every rating KPI.';
COMMENT ON COLUMN fact_orders.is_late           IS '1 = delivered after the promised time.';
COMMENT ON COLUMN fact_orders.delay_minutes     IS 'delivery_minutes - promised_minutes (negative = early).';
COMMENT ON COLUMN fact_orders.net_order_value   IS 'order_value + delivery_fee - discount_amount.';
COMMENT ON COLUMN fact_orders.order_weekday     IS 'Day name of order_ts, for hour x weekday views.';

PROMPT DDL complete: 4 dimensions, 1 fact table, 1 staging table.
