# Data-quality report — Food Delivery Analysis

This report profiles the raw extract before any change is made. Every defect below
has a cleaning rule in `python/02_clean_food_delivery.py` and is re-checked after
cleaning. Machine-readable counts: `data/quality/raw_profile.json`.

Raw rows: **5,145** · distinct `order_id`: **5,000** · restaurants: **40** · customers: **1,200**

## 1. Defect summary

| Defect | Rows | Share | Effect on the analysis |
| --- | ---: | ---: | --- |
| Exact duplicate rows | 120 | 2.33% of rows | Removed, first copy kept |
| Duplicate order_id rows | 145 | 2.82% of rows | Removed, highest order_value kept (conflict rule) |
| Order_ids with conflicting values | 25 | 0.49% of rows | Flagged, one copy kept |
| Missing rating | 620 | 12.05% of rows | Kept in the order, left out of every rating average |
| Rating outside 1–5 | 16 | 0.31% of rows | Set to empty, left out of rating averages |
| Invalid order timestamp | 20 | 0.39% of rows | Row rejected, moved to rejected file |
| Invalid delivered timestamp | 0 | 0.00% of rows | Delivery metrics set to empty |
| Delivered before ordered | 11 | 0.21% of rows | Order marked invalid, kept for audit |
| Very long delivery (>120 min) | 181 | 3.52% of rows | Flagged `LONG_DELIVERY`, not used in averages |
| Zero or negative order value | 41 | 0.80% of rows | Marked invalid, not used in revenue |
| Negative delivery fee | 27 | 0.52% of rows | Set to 0 |
| Zero or negative items_count | 12 | 0.23% of rows | Set to empty |
| Cancelled orders | 58 | 1.13% of rows | Kept, not used in delivery time or rating |
| Unknown restaurant_id | 10 | 0.19% of rows | Rejected, referential integrity |
| Unknown customer_id | 0 | 0.00% of rows | Rejected, referential integrity |
| Minutes do not match timestamps | 36 | 0.70% of rows | Outlier flag has no bias in the average (see below) |

## 2. Missing values by column

| Column | Nulls |
| --- | ---: |
| delivered_ts | 58 |
| delivery_minutes | 58 |
| rating | 620 |

`rating` and `delivered_ts` are empty by design for cancelled orders, so they are
not imputed. A missing rating is not a zero rating: the order stays in the delivery
metrics and leaves the rating metrics.

## 3. Duplicate orders

The extract holds two kinds of duplicate:

1. **Exact copies** — the same order row twice. Rule: keep the first, drop the rest.
2. **Conflicting copies** — same `order_id`, different `order_value`. Rule: keep the row
   with the higher `order_value` (the recorded original) and write the dropped copy to
   `data/quality/rejected_conflicting_duplicates.csv` for audit.

## 4. Delivery-time outliers

Delivery time is valid between 1 and 120 minutes. Orders over the limit are real (rider lost,
heavy rain) but they are rare and would pull an average up by many minutes, so they
are kept in the fact table with `is_valid_delivery = 0` and the reason
`LONG_DELIVERY`, and they are reported separately in the delay-cause view.

Recorded `delivery_minutes` may differ from `delivered_ts - order_ts` by up to 10 minutes. Above that the timestamp difference wins, because
timestamps are the source of truth for an event log.

## 5. How each defect is tested

| Test case from the brief | Where it is tested |
| --- | --- |
| Missing ratings | `verification/verification_report.md` → rating coverage check |
| Very long delivery times | `verification/verification_report.md` → outlier check, `data/quality/cleaning_log.json` |
| Duplicate orders | `data/quality/cleaning_log.json` → duplicates_removed, `sql/03_queries.sql` Q10 |
| Average delivery time for 5 restaurants | `verification/hand_check_5_restaurants.md` |
