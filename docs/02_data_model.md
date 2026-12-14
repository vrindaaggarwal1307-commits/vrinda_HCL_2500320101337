# Data model — star schema

One fact table, four dimensions. The grain of the fact is **one order** (primary key
`order_id`, 4,970 rows after cleaning).

```
                    dim_date                    dim_restaurant
                 (365 rows)                      (40 rows)
                 date_key  ◄──────┐         ┌──► restaurant_id
                 year, quarter,   │         │    restaurant_name, city,
                 month, weekday   │         │    cuisine, price_band
                                  │         │
                              ┌───┴─────────┴────┐
                              │   fact_orders    │
                              │  (4,970 rows)    │
                              │  order_id (PK)   │
                              │  order_date_key  │
                              │  restaurant_id   │
                              │  customer_id     │
                              │  delay_cause_code│
                              │  promised_minutes│
                              │  delivery_minutes│
                              │  delay_minutes   │
                              │  is_late         │
                              │  rating          │
                              │  is_rating_valid │
                              │  net_order_value │
                              │  is_valid_delivery│
                              └───┬─────────┬────┘
                                  │         │
                 dim_customer ◄───┘         └───► dim_delay_cause
                  (1,200 rows)                    (8 rows)
```

## Tables

| Table | Keys | Rows | Notes |
| --- | --- | ---: | --- |
| `fact_orders` | PK `order_id` | 4,970 | one row per order, no duplicate `order_id` |
| `dim_restaurant` | PK `restaurant_id` | 40 | city, cuisine, price band, hidden reference quality score |
| `dim_customer` | PK `customer_id` | 1,200 | city, segment, signup date |
| `dim_date` | PK `date_key` (YYYYMMDD) | 365 | 2025 calendar, marked as the date table |
| `dim_delay_cause` | PK `cause_code` | 8 | delay cause names and side of the business |

## Relationships (all many-to-one, single direction)

| From | To | Filter |
| --- | --- | --- |
| `fact_orders.order_date_key` | `dim_date.date_key` | one to many |
| `fact_orders.restaurant_id` | `dim_restaurant.restaurant_id` | one to many |
| `fact_orders.customer_id` | `dim_customer.customer_id` | one to many |
| `fact_orders.delay_cause_code` | `dim_delay_cause.cause_code` | one to many |

## Why a star schema and not one flat file

- The same restaurant name must be spelled the same way in every report → the dimension
  holds it once.
- City and cuisine filters (slicers) come from the dimension, so a new city does not
  need a change in the fact load.
- Ambiguity between "customer city" and "restaurant city" is avoided: the customer city
  belongs to `dim_customer`, the restaurant city to `dim_restaurant`.
- The dashboard needs hierarchies for drill-down: `dim_restaurant` has
  City → Cuisine → Restaurant, and `dim_date` has Year → Month → Day.

## Hierarchy for drill-down

| Dimension | Levels |
| --- | --- |
| `dim_restaurant` | City → Cuisine → Restaurant |
| `dim_date` | Year → Month → Day |

## Degenerate and flag columns in the fact

`order_id` is a degenerate dimension. The flags `is_valid_delivery`, `is_rating_valid`
and `is_late` are stored, not computed in DAX, so that Python, Oracle and Power BI all
use the same rule (rules R8 and R9 in `docs/01_problem_statement_and_kpis.md`).

A diagram image is in `docs/er_diagram.svg`.
