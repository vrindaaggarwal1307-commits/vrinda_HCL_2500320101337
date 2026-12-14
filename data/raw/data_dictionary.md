# Raw data dictionary

Project 19 — Food Delivery Analysis. The extract in `data/raw/` is a synthetic but
realistic stand-in for a Kaggle food-delivery dataset. It uses the same shape as the
public datasets (one order row per delivery, restaurant master, customer master) and
keeps a controlled set of data-quality defects so that every test case in the project
brief can be shown end to end.

The generator is `data/generate_food_delivery_data.py`. It is deterministic
(random seed 42), so every number in the reports can be reproduced.

## `raw_orders.csv` (5,252 rows before cleaning)

| Column | Type | Description |
| --- | --- | --- |
| order_id | text | Order key. Duplicated rows exist on purpose. |
| restaurant_id | text | Restaurant key. A few rows point to unknown restaurants. |
| customer_id | text | Customer key. |
| order_ts | text | Order placed timestamp (`YYYY-MM-DD HH24:MI:SS`). Some values are invalid. |
| delivered_ts | text | Delivered timestamp. Empty for cancelled orders. |
| promised_minutes | integer | Delivery time promised to the customer, in minutes. |
| delivery_minutes | integer | Delivery time recorded by the app, in minutes. |
| rating | integer | Customer rating, 1–5. Empty when the customer did not rate. |
| order_value | decimal | Food value before discount, in INR. |
| delivery_fee | decimal | Delivery fee, in INR. |
| discount_amount | decimal | Discount, in INR. |
| payment_method | text | UPI, Card, Cash, Wallet. |
| order_status | text | Delivered or Cancelled. |
| distance_km | decimal | Restaurant to customer distance. |
| items_count | integer | Number of items in the order. |
| delay_cause | text | Cause of delay, or `NONE`. |

## `raw_restaurants.csv` (40 rows)

`restaurant_id, restaurant_name, city, cuisine, price_band, quality_score`.

`quality_score` is the hidden "true" quality used by the generator to create the
ratings. It is **not** used by the cleaning or KPI code; it only lets the project
show that the measured rating follows the real quality.

## `raw_customers.csv` (1,200 rows)

`customer_id, city, segment (New / Returning / Loyal), signup_date`.

## Injected defects (and where they are tested)

| Defect | Rows | Test case from the brief |
| --- | --- | --- |
| Exact duplicate orders | 120 | Duplicate orders |
| Same order_id, different values (conflicting copy) | 25 | Duplicate orders |
| Missing rating on a delivered order | 80 | Missing ratings |
| Very long delivery time, over 120 minutes | 180 | Very long delivery times |
| Zero or negative order value | 40 | Cleaning rules |
| Negative delivery fee | 25 | Cleaning rules |
| Invalid order timestamp | 20 | Cleaning rules |
| Delivered before ordered | 10 | Cleaning rules |
| Rating outside 1–5 | 15 | Missing ratings / invalid values |
| Unknown restaurant_id | 10 | Referential integrity |
| Recorded minutes not equal to timestamp difference | 25 | Cleaning rules |
| Zero or negative items_count | 12 | Cleaning rules |
| Cancelled orders | 30 | Cleaning rules (excluded from delivery time) |
