# Power BI report guide — Food Delivery Analysis

The project ships as a Power BI Project file, `FoodDeliveryAnalytics.pbip`. It holds two
parts:

| Part | Folder | Content |
| --- | --- | --- |
| Semantic model | `FoodDeliveryAnalytics.SemanticModel/` | 5 tables, 4 relationships, 2 hierarchies, 24 DAX measures, all rows embedded |
| Report | `FoodDeliveryAnalytics.Report/` | 5 pages, 42 visuals, 5 slicers, theme |

The data is stored **inside the model** as M `Table.FromRows` tables. There is no folder
path to set and no refresh to run. The file opens with data on any computer.

> **Tested where?** This workspace has no Power BI Desktop (it needs Windows). The project
> files were written by `python/06_embed_pbip_data.py` and
> `python/07_build_pbip_report.py`, then checked by `verification/validate_pbip.py`:
> 135 checks pass, including the Microsoft JSON schemas for the `.pbip` file and for
> every report file, every field reference against the model, and the embedded row counts
> against the CSVs. The first open in Desktop is still the real test. If Desktop reports a
> problem, use §1.1.

## 1. Open the report

1. Install Power BI Desktop (free, current version) on Windows.
2. Copy the whole project folder to Windows, for example `C:\FoodDeliveryProject`.
   Do not open it from inside the `.zip`, and keep the path short.
3. Open `powerbi\FoodDeliveryAnalytics.pbip` (double-click, or **File → Open**).
4. The report opens on page 1. The model loads from the embedded tables — no data source
   prompt appears and no refresh is needed.

### 1.1 If Desktop shows an error

1. **A message about a preview feature:** turn on **File → Options and settings → Options →
   Preview features → Power BI Project (.pbip)** and **Store reports using enhanced
   metadata format (PBIR)**, then restart Desktop and open the file again.
2. **A message that names the `.pbip` file:** open
   `powerbi\FoodDeliveryAnalytics.Report\definition.pbir` instead. It opens the same report
   and model.
3. **A message that names another file:** the message says which file and line to fix.
   Send me that text and I will correct the file.
4. **A broken visual** ("Something's wrong with one or more fields") is not a blocking
   error. The rest of the report still works; the message names the missing field.

Row counts to expect in the model (**Data view**):

| Table | Rows |
| --- | ---: |
| `fact_orders` | 4,970 |
| `dim_restaurant` | 40 |
| `dim_customer` | 1,200 |
| `dim_date` | 365 |
| `dim_delay_cause` | 8 |

## 2. Pages

| # | Page | Visuals |
| --- | --- | --- |
| 1 | Executive summary | 6 KPI cards (orders, valid deliveries, avg delivery minutes, on-time %, avg rating, GMV), orders-and-time line chart by month, delivery minutes by city, late orders by cause, 4 slicers (city, cuisine, month, price band) |
| 2 | Restaurant ranking | Bar chart by average rating, restaurant scorecard table (rating, delivery minutes, on-time %, service score), bar chart by service score, city → cuisine → restaurant table, city and cuisine slicers |
| 3 | Delivery performance | 5 cards (avg, median, P90, late rate, extra minutes when late), time and on-time trend by month, delivery minutes by order hour, by weekday, slowest restaurants table |
| 4 | Delay causes | Late orders by cause, donut of cause share, cause summary table with extra minutes and late rate, late orders by city, cause-group slicer |
| 5 | Data quality check | 6 cards (orders, cancelled, cancellation rate, rated orders, rating coverage, very long deliveries), coverage table per restaurant, very long deliveries per restaurant |

The theme (deep navy and amber) is applied by the report file. Its file is
`FoodDeliveryAnalytics.Report/StaticResources/RegisteredResources/theme.json`.

## 3. Filters and drill

- Slicers work on their own page. To make a slicer follow the user to other pages, use
  **View → Sync slicers** and tick the pages.
- The model holds two hierarchies: `dim_restaurant` **Restaurant levels**
  (City → Cuisine → Restaurant) and `dim_date` **Calendar levels**
  (Year → Month → Day). Put a hierarchy on a visual axis to get the drill arrows in the
  visual header.
- The "City, cuisine, restaurant" table on page 2 expands that way: drag the
  **Restaurant levels** hierarchy into its Rows to turn it into a drilling matrix.

## 4. Measure rules (already in the model)

| Rule | How it is enforced |
| --- | --- |
| Delivery time uses valid deliveries only | every time measure filters `is_valid_delivery = 1` |
| Rating ignores blank ratings | rating measures filter `is_rating_valid = 1`; `Rating Coverage %` shows how many are left |
| Cancelled orders are not deliveries | `Cancelled Orders` and `Cancellation Rate %` are separate measures |
| Long deliveries are visible, not deleted | `Very Long Deliveries` counts `delivery_minutes > 120`; those rows are excluded from averages by the cleaning rule |
| Ranking needs volume | `Rating Rank` is blank below 30 valid deliveries |

## 5. Save as `.pbix`

**File → Save as → Power BI files (*.pbix)**. Only Power BI Desktop can write a `.pbix`,
so it is not in the repository. Publish with **Home → Publish** if you want a share link.

## 6. Rebuild from the CSVs

If Desktop reports a problem on open, the model and pages can be rebuilt:

1. **Get data → Text/CSV** → `data/clean/fact_orders.csv`, `dim_restaurant.csv`,
   `dim_customer.csv`, `dim_date.csv`, `dim_delay_cause.csv`, import mode.
2. Set the column types shown in the CSV lead columns. `order_ts`, `delivered_ts` and
   `signup_date` are Date/Time; `full_date` is Date.
3. Create the 4 relationships: `fact_orders[order_date_key]` → `dim_date[date_key]`,
   `fact_orders[restaurant_id]` → `dim_restaurant[restaurant_id]`,
   `fact_orders[customer_id]` → `dim_customer[customer_id]`,
   `fact_orders[delay_cause_code]` → `dim_delay_cause[cause_code]`.
4. Mark `dim_date` as the date table on `full_date`.
5. Copy the measures from the TMDL files in
   `FoodDeliveryAnalytics.SemanticModel/definition/tables/fact_orders.tmdl`, or from
   `docs/01_problem_statement_and_kpis.md`.
6. Rebuild the pages with the field lists in §2.

To change the data and regenerate everything:

```bash
.venv/bin/python python/06_embed_pbip_data.py      # embed the clean CSVs in the model
.venv/bin/python python/07_build_pbip_report.py    # write the report pages
.venv/bin/python verification/validate_pbip.py     # check the project files
```

## 7. Check the dashboard against SQL

Compare the cards with `verification/verification_report.md`:

| Check | Value from the pipeline |
| --- | --- |
| Valid Deliveries | 4,696 |
| Avg Delivery Minutes | 30.58 |
| On-Time Rate % | 72.83% |
| Avg Rating | 3.97 |
| GMV | 3,396,080.26 |

If a card differs, the cause is almost always a filter: a missing
`is_valid_delivery = 1` (delivery time), a missing `is_rating_valid = 1` (rating), or a
slicer that is not "All".
