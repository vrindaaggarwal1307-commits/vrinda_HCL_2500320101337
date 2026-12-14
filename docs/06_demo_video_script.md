# Demo video script (6–8 minutes)

Record with OBS or the Windows Game Bar, 1080p, microphone on. Keep the cursor slow.
Show the files, then the numbers, then the dashboard. Do not read the code line by line.

## 1. Introduction — 40 seconds

> "This is project 19, Food Delivery Analysis. The question: which restaurants, cities
> and delay causes drive late deliveries, and where should operations act first?
> The data is 5,145 raw orders from 2025 with 40 restaurants. The tools are Python for
> cleaning, Oracle SQL for the star schema, and Power BI for the dashboard."

Show the folder tree: `data/`, `python/`, `sql/`, `powerbi/`, `docs/`, `verification/`.

## 2. Problem statement and KPIs — 40 seconds

Open `docs/01_problem_statement_and_kpis.md`. Show the KPI table and the two flags
`is_valid_delivery` and `is_rating_valid`.

> "The most common mistake is to mix the two order sets. A missing rating is not a zero
> rating, and a 3-hour delivery is not part of a normal average. The flags make the rule
> visible in every tool."

## 3. Python cleaning — 70 seconds

Open `docs/03_data_quality_report.md` and scroll the defect table.

> "The raw file has 145 duplicate orders, 20 bad timestamps, 41 zero or negative
> amounts, 181 very long deliveries and 562 missing ratings on delivered orders."

Run the cleaning script in the terminal:

```
.venv/bin/python python/02_clean_food_delivery.py
```

Show the printed log: 5,145 → 4,970 rows, 4,696 valid deliveries.

## 4. Oracle — 90 seconds

Show `sql/01_ddl.sql` (fact table and primary key), then `sql/04_views.sql`
(`vw_restaurant_kpi`), then `sql/03_queries.sql` Q2 (top 10 with `ROW_NUMBER`) and Q3
(delay causes with a window function).

Show `sql/05_plsql_snapshot.sql`: the package refreshes the snapshot with `MERGE` and
flags slow restaurants.

> "The load is a SQL*Loader control file per table, in foreign-key order. The views hold
> the KPI logic once, so the report and the ad-hoc queries cannot drift apart."

## 5. Top 10 and delay causes — 50 seconds

Open `data/outputs/top10_restaurants.csv` and `data/outputs/delay_causes.csv`.

> "Sugar Rush leads with 4.57 out of 5 and 30.3 minutes. Traffic is 33% of late orders,
> restaurant preparation 30%, and rider shortage is the most expensive single cause at
> 22 extra minutes."

## 6. Hand verification — 40 seconds

Open `verification/hand_check_5_restaurants.md`.

> "Five restaurants were recomputed with a plain loop, no pandas. All three metrics
> match exactly. The full check set is 32 of 32 in the verification report."

Open `verification/verification_report.md` and show the PASS column.

## 7. Power BI dashboard — 90 seconds

Open the report (or the browser preview `dashboard/index.html` if Desktop is not on the
recording machine).

1. Overview page: point at the six KPI cards, then the monthly trend.
2. Click the city slicer → pick Mumbai → all cards and charts change.
3. Go to the ranking page, click a restaurant → the drill panel shows its monthly trend
   and its own delay mix.
4. Go to delay causes, click "Restaurant preparation delay" → the affected restaurants
   list updates.
5. Clear the filters.

> "The dashboard has three synced slicers, a City → Cuisine → Restaurant drill path, a
> month drill on the trend, and a drill-through page per restaurant."

## 8. Close — 20 seconds

> "Result: 30.6 minutes average, 72.8% on time, 3.97 rating. The recommendation is to
> add restaurant preparation time to the promise, staff riders at the 19:00 peak, and
> coach the bottom five restaurants. All code, SQL and documents are in the repository."

## Checklist before you record

- [ ] Terminal font at least 14 pt, dark theme
- [ ] No personal file paths on screen
- [ ] Runs once without errors before recording
- [ ] Video uploaded (YouTube unlisted or Drive) and the link put in the README
- [ ] `.pbix` saved and in the repository (or attached to the submission)
