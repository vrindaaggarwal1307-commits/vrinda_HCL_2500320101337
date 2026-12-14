# Problem statement and KPI definitions

**Project 19 — Food Delivery Analysis** (II Year Data Analyst project, domain: travel,
transport and food).

## 1. Problem statement

A food-delivery platform promises a delivery time to the customer at checkout. When the
order arrives late, the customer rates the restaurant lower, but the cause of the delay
is usually not the food. The operations team cannot tell three things from the order
export:

1. Which restaurants are slow **and** poorly rated, and which are only one of the two?
2. How late are the late orders, and what causes them?
3. Whether the average hides a tail of very bad deliveries.

This project answers those questions with a cleaned dataset, SQL on a star schema in
Oracle, and a Power BI dashboard that an operations manager can filter and drill into.

**Business question:** Which restaurants, cities and delay causes drive late deliveries,
and where should the operations team act first?

**Scope:** orders from 1 Jan 2025 to 31 Dec 2025, 40 restaurants, 6 cities, 8 cuisines,
4,970 cleaned orders (5,145 raw rows with defects).

**Out of scope:** live tracking, pricing and promotion design, customer churn modelling.

## 2. Data sources

| Source | Grain | Rows | Use |
| --- | --- | ---: | --- |
| `raw_orders.csv` | one order | 5,145 | transaction extract with defects |
| `raw_restaurants.csv` | one restaurant | 40 | restaurant master |
| `raw_customers.csv` | one customer | 1,200 | customer master |

The extract is synthetic but built to the shape of a real food-delivery dataset
(Kaggle style). Defects are injected on purpose so that each test case in the brief can
be shown. The generator and the defect list are in `data/generate_food_delivery_data.py`
and `data/raw/data_dictionary.md`.

## 3. Cleaning rules (the contract between CSV, Python, SQL and Power BI)

| # | Rule | Why |
| --- | --- | --- |
| R1 | Keep the first copy of an exact duplicate row | double-loaded orders |
| R2 | For the same `order_id` with different values, keep the row with the higher `order_value`, save the other to the rejected file | conflicting copies |
| R3 | Drop orders whose restaurant or customer is not in the master | referential integrity |
| R4 | Drop orders whose `order_ts` does not parse with `YYYY-MM-DD HH24:MI:SS` | unusable event time |
| R5 | If `delivery_minutes` differs from `delivered_ts - order_ts` by more than 10 minutes, use the timestamps | the event log is the source of truth |
| R6 | Order value must be > 0, delivery fee ≥ 0, discount ≥ 0, items > 0 (else empty) | impossible amounts |
| R7 | Rating must be 1–5, else empty; a missing rating is never imputed | a missing rating is not a bad rating |
| R8 | A valid delivery = delivered, 1–120 delivery minutes, order value > 0 | removes the very long tail from averages |
| R9 | Cancelled orders keep their row but take part in no delivery or rating KPI | they have no delivery time |

## 4. KPI definitions (one definition, used everywhere)

| KPI | Formula | Filter | Acceptance target |
| --- | --- | --- | --- |
| Total orders | `COUNT(*)` on the clean fact | all rows | matches row count in CSV, Oracle and Power BI |
| Valid deliveries | `SUM(is_valid_delivery)` | R8 | matches the SQL view |
| Cancellation rate | cancelled ÷ total orders | all rows | matches SQL within 0.01 pp |
| Avg delivery time | `AVG(delivery_minutes)` | valid deliveries | correct per restaurant (hand check, 5 restaurants) |
| On-time rate | delivered within `promised_minutes` ÷ valid deliveries | valid deliveries | correct per restaurant |
| 90th percentile delivery | `PERCENTILE_CONT(0.9)` | valid deliveries | shows the tail that the average hides |
| Avg rating | `AVG(rating)` | valid deliveries with a rating | correct per restaurant (hand check, 5 restaurants) |
| Rating coverage | rated ÷ valid deliveries | valid deliveries | reported next to every rating |
| GMV | `SUM(net_order_value)` where `net = value + fee − discount` | valid deliveries | matches SQL |
| Avg order value | GMV ÷ valid deliveries | valid deliveries | matches SQL |
| Late orders | `SUM(is_late)` | valid deliveries | equals the sum of the delay causes |
| Avg extra minutes | `AVG(delay_minutes)` on late orders | late orders | correct per cause |
| Service score | 0.45 × rating score + 0.35 × on-time % + 0.20 × speed score. Rating score = (rating − 1) / 4 × 100. Speed score = (75 − avg minutes) / 50 × 100, clamped to 0–100 | ≥ 30 valid deliveries | same formula in DAX and Python |
| Top 10 restaurants | rating desc, then on-time desc, then delivery time asc, then `restaurant_id` asc | ≥ 30 valid deliveries | exactly 10 rows, same list in Python and SQL |

The thresholds (120 minutes, 10 minutes tolerance, 30 orders, score weights) are set in
`python/common.py` and repeated in the DAX and the documentation. Change them in one
place and rerun the pipeline.

## 5. Why two different order sets

The delivery average and the rating average use different rows on purpose:

- a delivery with no rating still counts for delivery time;
- a rated order with a 200-minute delivery counts for the rating only;
- a cancelled order counts for the cancellation rate only.

Mixing the two is the most common error in this project, so the flag columns
`is_valid_delivery` and `is_rating_valid` make the split explicit in the fact table.

## 6. Deliverables (mapped to the Excel brief)

| Deliverable | Where |
| --- | --- |
| Problem statement and KPI definitions | this file |
| ER / star-schema diagram | `docs/02_data_model.md`, `docs/er_diagram.svg` |
| Python cleaning script / notebook | `python/02_clean_food_delivery.py`, `python/food_delivery_analysis.ipynb` |
| Oracle SQL: DDL, load, queries, views | `sql/01_ddl.sql`, `sql/02_load.sql` + `sql/load/`, `sql/03_queries.sql`, `sql/04_views.sql`, `sql/05_plsql_snapshot.sql` |
| Power BI dashboard with slicers and drill-down | `powerbi/FoodDeliveryAnalytics.pbip`, `powerbi/report_build_guide.md`, browser preview in `dashboard/` |
| Data-quality report | `docs/03_data_quality_report.md` |
| Insights summary | `docs/04_insights_summary.md` |
| README | `README.md` |
| GitHub repository | instructions in `README.md` §8 |
| Demo video | script in `docs/06_demo_video_script.md` |
