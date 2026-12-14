# Insights summary — Food Delivery Analysis

All figures come from `data/clean/fact_orders.csv` (cleaned, valid deliveries only) and
are reproduced by `python/03_build_kpis.py`. The same numbers are returned by
`sql/04_queries.sql` on Oracle; see `verification/verification_report.md`.

## Headline KPIs

| KPI | Value |
| --- | ---: |
| Valid deliveries analysed | 4,696 |
| Cancellation rate | 1.15% |
| Average delivery time | 30.58 min |
| 90th percentile delivery time | 45 min |
| On-time rate | 72.83% |
| Average rating | 3.97 / 5 |
| Rating coverage | 88.56% of valid deliveries |
| Average order value | ₹723.19 |
| GMV (delivered, net) | ₹3,396,080 |
| Repeat customer rate | 92.13% |
| Peak ordering hour | 19:00 |
| Peak ordering day | Wednesday |

## 1. Delivery time is the problem, not the food

The average delivery takes **30.58 minutes** and only
**72.83%** of valid deliveries arrive within the promised time.
Ratings are still healthy at **3.97/5**, so the gap is speed and
reliability, not taste. The 90th percentile order takes **45
minutes**, 14 minutes above the average —
a small tail of orders runs far worse than the typical one.

## 2. The delay tail is driven by a few causes

**Traffic congestion** accounts for **33.23%** of late
orders and **25.16%** of all extra minutes lost, at
**+10 minutes** per late order. Fixing the top two causes
would remove the largest part of the late tail (see `data/outputs/delay_causes.csv`).

## 3. Restaurant performance varies widely

- Best overall service score: **Golden Dragon** (Chennai) —
  85.1 points, 4.52/5, 29.84 min.
- Lowest service score: **Chettinad Corner** (Delhi) —
  65.11 points, 3.19/5, 31.81 min.
- The spread between the fastest and slowest average is
  **4 minutes**
  (Noodle Nest 29.06 min vs
  Potful Biryani 32.91 min).
- **3.8%** of deliveries are very long (over 120
  minutes). They are excluded from the averages but kept in the fact table so the
  operations team can see them.

## 4. City view

**Mumbai** has the best on-time rate (73.73%) and
**Pune** the worst (70.5%), a gap of
3.2 points. Average delivery time
differs by only 0.7 minutes across cities, so the city itself is not the main driver:
the gap comes from local staffing and traffic in the peak hours, not from the promise.

## 5. Cuisine view

**Pizza** has the highest average rating (4.27/5).
Cuisines with longer preparation (biryani, North Indian) show more
`RESTAURANT_PREP` delays, so preparation time must be part of the promised time.

## Recommended actions

1. Add the measured preparation delay to the promised time per restaurant.
2. Staff riders for the traffic congestion pattern at peak hours
   (19:00 on Wednesday).
3. Coach the bottom 5 restaurants on the service score, and review the very long
   deliveries one by one.
4. Ask for a rating at delivery completion — coverage is 88.56%,
   and a low coverage weakens the ranking.
