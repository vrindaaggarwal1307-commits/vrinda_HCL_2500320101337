# Hand verification — average delivery time and rating for 5 restaurants

Method: `python/04_hand_verification.py` reads `data/clean/fact_orders.csv` with the
standard-library `csv` module and recomputes the metrics with a plain loop (sum ÷ count).
It does not import pandas and it does not read the pipeline output except to compare.

Rules used, the same as in the pipeline and in the Oracle views:

1. Only rows with `is_valid_delivery = 1` count (delivered, 1–120 minutes, order value > 0).
2. The rating average uses only delivered rows that carry a rating from 1 to 5.
3. On-time means `delivery_minutes <= promised_minutes`.

| # | Restaurant | City | Valid deliveries | Avg delivery (hand) | Avg delivery (pipeline) | Match | Avg rating (hand) | Avg rating (pipeline) | Match | On-time % (hand) | On-time % (pipeline) | Match |
| ---: | --- | --- | ---: | ---: | ---: | :---: | ---: | ---: | :---: | ---: | ---: | :---: |
| 1 | Tandoor Trail (R03) | Delhi | 144 | 29.74 | 29.74 | yes | 4.4 | 4.4 | yes | 75.0 | 75.0 | yes |
| 2 | Idli Express (R08) | Mumbai | 140 | 30.65 | 30.65 | yes | 4.2 | 4.2 | yes | 73.57 | 73.57 | yes |
| 3 | Chopstick Lane (R15) | Delhi | 114 | 30.89 | 30.89 | yes | 3.69 | 3.69 | yes | 70.18 | 70.18 | yes |
| 4 | Pizza Piazza (R22) | Hyderabad | 112 | 31.65 | 31.65 | yes | 3.59 | 3.59 | yes | 70.54 | 70.54 | yes |
| 5 | Salad Studio (R37) | Bengaluru | 87 | 29.39 | 29.39 | yes | 3.36 | 3.36 | yes | 74.71 | 74.71 | yes |

**Result: all 5 restaurants match on all 3 metrics** (exact equality to 2 decimals, no tolerance needed).

Worked example — the first row, step by step:

- ~144 valid deliveries for Tandoor Trail.
- Sum of delivery minutes ÷ 144 = 29.74 minutes.
- Sum of valid ratings ÷ number of rated orders = 4.4.
- On-time orders ÷ 144 = 75.0%.
