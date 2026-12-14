#!/usr/bin/env bash
# Load the star schema into Oracle with SQL*Loader, in foreign-key order.
# Usage:  ./sql/load/run_sqlldr.sh user/pass@host:port/service
set -euo pipefail

if [ $# -ne 1 ]; then
  echo "Usage: $0 <user>/<pass>@<host>:<port>/<service>"
  exit 1
fi

TARGET="$1"
HERE="$(cd "$(dirname "$0")" && pwd)"

for ctl in dim_restaurant dim_customer dim_date dim_delay_cause fact_orders stg_orders_raw; do
  echo "== loading $ctl"
  sqlldr "$TARGET" control="$HERE/$ctl.ctl" log="$HERE/$ctl.log" bad="$HERE/$ctl.bad" || {
    echo "Load failed for $ctl. See $HERE/$ctl.log and $HERE/$ctl.bad"
    exit 1
  }
done

echo "== row counts"
sqlplus -s "$TARGET" <<'SQL'
SET PAGESIZE 100
SELECT 'dim_restaurant' AS object_name, COUNT(*) AS rows FROM dim_restaurant
UNION ALL SELECT 'dim_customer', COUNT(*) FROM dim_customer
UNION ALL SELECT 'dim_date', COUNT(*) FROM dim_date
UNION ALL SELECT 'dim_delay_cause', COUNT(*) FROM dim_delay_cause
UNION ALL SELECT 'fact_orders', COUNT(*) FROM fact_orders
UNION ALL SELECT 'stg_orders_raw', COUNT(*) FROM stg_orders_raw
ORDER BY object_name;
EXIT
SQL
