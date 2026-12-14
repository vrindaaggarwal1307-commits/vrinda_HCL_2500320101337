-- =====================================================================
-- Food Delivery Analysis - PL/SQL: snapshot refresh and alerts
-- The Excel brief for project 19 asks for DDL, load, queries and views.
-- This file adds the small amount of PL/SQL that an analyst would write
-- to keep a dashboard snapshot fresh and to flag problem restaurants.
-- Run after sql/04_views.sql.
-- =====================================================================
SET DEFINE OFF
SET SERVEROUTPUT ON

-- ---------------------------------------------------------------- table
BEGIN
  EXECUTE IMMEDIATE 'DROP TABLE rest_kpi_snapshot PURGE';
EXCEPTION WHEN OTHERS THEN NULL;
END;
/

CREATE TABLE rest_kpi_snapshot (
  restaurant_id      VARCHAR2(10)  NOT NULL,
  restaurant_name    VARCHAR2(80)  NOT NULL,
  city               VARCHAR2(40)  NOT NULL,
  avg_delivery_minutes NUMBER(5,2),
  avg_rating         NUMBER(3,2),
  on_time_rate_pct   NUMBER(5,2),
  valid_deliveries   NUMBER(6),
  service_flag       VARCHAR2(20),
  snapshot_ts        DATE DEFAULT SYSDATE,
  CONSTRAINT pk_rest_kpi_snapshot PRIMARY KEY (restaurant_id)
);

-- ---------------------------------------------------------------- package
CREATE OR REPLACE PACKAGE pkg_food_delivery AS
  c_max_delivery_minutes CONSTANT NUMBER := 120;
  c_top_order_threshold  CONSTANT NUMBER := 30;

  PROCEDURE refresh_snapshot;

  FUNCTION top_restaurant (p_city IN VARCHAR2 DEFAULT NULL) RETURN VARCHAR2;

  PROCEDURE show_delay_causes;

  PROCEDURE flag_slow_restaurants (p_minutes IN NUMBER DEFAULT 40);
END pkg_food_delivery;
/

CREATE OR REPLACE PACKAGE BODY pkg_food_delivery AS

  PROCEDURE refresh_snapshot IS
  BEGIN
    MERGE INTO rest_kpi_snapshot t
    USING (
      SELECT k.restaurant_id, k.restaurant_name, k.city,
             k.avg_delivery_minutes, k.avg_rating, k.on_time_rate_pct,
             k.valid_deliveries,
             CASE
               WHEN k.avg_delivery_minutes > 40 OR k.on_time_rate_pct < 55 THEN 'REVIEW'
               WHEN k.avg_delivery_minutes > 34 OR k.on_time_rate_pct < 65 THEN 'WATCH'
               ELSE 'HEALTHY'
             END AS service_flag
      FROM   vw_restaurant_kpi k
    ) s
    ON (t.restaurant_id = s.restaurant_id)
    WHEN MATCHED THEN UPDATE SET
      t.restaurant_name      = s.restaurant_name,
      t.city                 = s.city,
      t.avg_delivery_minutes = s.avg_delivery_minutes,
      t.avg_rating           = s.avg_rating,
      t.on_time_rate_pct     = s.on_time_rate_pct,
      t.valid_deliveries     = s.valid_deliveries,
      t.service_flag         = s.service_flag,
      t.snapshot_ts          = SYSDATE
    WHEN NOT MATCHED THEN INSERT
      (restaurant_id, restaurant_name, city, avg_delivery_minutes,
       avg_rating, on_time_rate_pct, valid_deliveries, service_flag, snapshot_ts)
    VALUES
      (s.restaurant_id, s.restaurant_name, s.city, s.avg_delivery_minutes,
       s.avg_rating, s.on_time_rate_pct, s.valid_deliveries, s.service_flag, SYSDATE);

    COMMIT;
    DBMS_OUTPUT.PUT_LINE('Snapshot refreshed: ' || SQL%ROWCOUNT || ' restaurants.');
  END refresh_snapshot;

  FUNCTION top_restaurant (p_city IN VARCHAR2 DEFAULT NULL) RETURN VARCHAR2 IS
    l_name VARCHAR2(80);
  BEGIN
    SELECT restaurant_name
      INTO l_name
      FROM (SELECT restaurant_name
              FROM vw_top10_restaurants
             WHERE p_city IS NULL OR city = p_city
             ORDER BY rank_no)
     WHERE ROWNUM = 1;
    RETURN l_name;
  EXCEPTION
    WHEN NO_DATA_FOUND THEN
      RETURN 'No restaurant in scope';
  END top_restaurant;

  PROCEDURE show_delay_causes IS
  BEGIN
    DBMS_OUTPUT.PUT_LINE(RPAD('Cause', 34) || RPAD('Late', 8) || RPAD('Share %', 10) || 'Extra min');
    FOR r IN (SELECT cause_name, late_orders, share_of_late_orders_pct, avg_extra_minutes
                FROM vw_delay_cause_summary
               WHERE late_orders > 0
               ORDER BY late_orders DESC)
    LOOP
      DBMS_OUTPUT.PUT_LINE(RPAD(r.cause_name, 34) ||
                           RPAD(r.late_orders, 8) ||
                           RPAD(r.share_of_late_orders_pct, 10) ||
                           r.avg_extra_minutes);
    END LOOP;
  END show_delay_causes;

  PROCEDURE flag_slow_restaurants (p_minutes IN NUMBER DEFAULT 40) IS
    l_count NUMBER := 0;
  BEGIN
    FOR r IN (SELECT restaurant_id, restaurant_name, avg_delivery_minutes, on_time_rate_pct
                FROM vw_restaurant_kpi
               WHERE avg_delivery_minutes > p_minutes
               ORDER BY avg_delivery_minutes DESC)
    LOOP
      l_count := l_count + 1;
      DBMS_OUTPUT.PUT_LINE('ALERT: ' || RPAD(r.restaurant_name, 28) ||
                           r.avg_delivery_minutes || ' min, on-time ' ||
                           r.on_time_rate_pct || '%');
    END LOOP;
    DBMS_OUTPUT.PUT_LINE(l_count || ' restaurant(s) above ' || p_minutes || ' minutes.');
  END flag_slow_restaurants;

END pkg_food_delivery;
/

-- ---------------------------------------------------------------- demo run
BEGIN
  pkg_food_delivery.refresh_snapshot;
  DBMS_OUTPUT.PUT_LINE('Top restaurant overall: ' || pkg_food_delivery.top_restaurant);
  DBMS_OUTPUT.PUT_LINE('Top restaurant in Pune: ' || pkg_food_delivery.top_restaurant('Pune'));
  pkg_food_delivery.show_delay_causes;
  pkg_food_delivery.flag_slow_restaurants(32);
END;
/

-- ---------------------------------------------------------------- snapshot
SELECT service_flag, COUNT(*) AS restaurants, ROUND(AVG(avg_delivery_minutes), 2) AS avg_minutes
FROM   rest_kpi_snapshot
GROUP  BY service_flag
ORDER  BY restaurants DESC;
