# Oracle SQL scripts

Run in this order as the project schema owner.

| File | What it does |
| --- | --- |
| `01_ddl.sql` | drops and creates `fact_orders`, the four dimensions, `stg_orders_raw`, keys, checks, indexes and comments |
| `02_load.sql` | section A: external table load from the CSVs (files on the DB server). Section B: pointer to SQL*Loader. Section C: raw staging load for the data-quality queries |
| `03_queries.sql` | 13 analysis queries: per-restaurant KPI, top 10, delay causes, monthly trend with `LAG`, city/cuisine, hour × weekday, rating distribution, worst restaurants, percentiles, raw-versus-clean reconciliation, duplicates, rating coverage, KPI cards |
| `04_views.sql` | `vw_restaurant_kpi`, `vw_top10_restaurants`, `vw_delay_cause_summary`, `vw_monthly_trend`, `vw_city_performance`, `vw_cuisine_performance`, `vw_dashboard_kpi`, `vw_data_quality_summary` |
| `05_plsql_snapshot.sql` | `rest_kpi_snapshot` table, package `pkg_food_delivery` (`MERGE` refresh, top restaurant, slow-restaurant alerts), demo block |
| `load/*.ctl` | one SQL*Loader control file per table (dimensions first, fact last) |
| `load/run_sqlldr.sh` | runs all control files in order and prints the row counts |

## Prerequisites

- Oracle 12.2 or later: the scripts use `FETCH FIRST`, `VALIDATE_CONVERSION` and
  `PERCENTILE_CONT`. On 11g, replace `FETCH FIRST n ROWS ONLY` with `WHERE ROWNUM <= n`
  in a subquery, and replace `VALIDATE_CONVERSION` with a `TO_DATE(... DEFAULT NULL ON
  CONVERSION ERROR)`.
- A directory object for the CSV files:
  `CREATE OR REPLACE DIRECTORY food_data_dir AS '/opt/project/data/clean';`
- The files from `python/02_clean_food_delivery.py` must exist before the load.
  Generated at build time in `data/clean/`.

## Quick run

```bash
sqlplus user/pass@db @sql/01_ddl.sql
sqlplus user/pass@db @sql/02_load.sql          # or: ./sql/load/run_sqlldr.sh user/pass@db
sqlplus user/pass@db @sql/03_queries.sql
sqlplus user/pass@db @sql/04_views.sql
sqlplus user/pass@db @sql/05_plsql_snapshot.sql
```

## Note on verification

This repository's verification run does not use Oracle: the workspace has no Oracle
server, so the SQL logic is exercised through the SQLite mirror in
`verification/sql_mirror.sql` (same joins, filters and window functions; different
date and row-limit syntax). See `verification/verification_report.md` for the exact
differences and for the result of the 32 acceptance checks.
