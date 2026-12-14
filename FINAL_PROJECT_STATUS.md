# Final project status and handoff checklist

## Completed and reproduced in this workspace

- [x] Inspected the uploaded project archive and retained the existing five-page PBIP report.
- [x] Ran raw-data profiling.
- [x] Ran data cleaning and rebuilt the clean star-schema CSVs.
- [x] Rebuilt KPI outputs, restaurant ranking, delay-cause summary and business insights.
- [x] Ran the independent five-restaurant hand verification.
- [x] Rebuilt the SQLite SQL mirror results.
- [x] Ran the Python-vs-SQL acceptance comparison: **32/32 checks passed**.
- [x] Reconciled the 181 raw vs 178 cleaned very-long-delivery counts and documented why both are correct.
- [x] Confirmed the PBIP manifest references the report artifact and the report points to the semantic model by relative path.
- [x] Preserved the browser dashboard and regenerated its data payload.

## Requires the user's Windows / external environment

- [ ] Open `powerbi/FoodDeliveryAnalytics.pbip` in Power BI Desktop and confirm all five pages render after the latest package is opened.
- [ ] Save a `.pbix` and/or `.pbit` from Power BI Desktop if the submission requires those formats.
- [ ] Execute `sql/01_ddl.sql`, `sql/02_load.sql`, `sql/03_queries.sql`, `sql/04_views.sql` and `sql/05_plsql_snapshot.sql` on an Oracle instance. The SQLite mirror is not proof of Oracle execution.
- [ ] Publish the repository to the user's GitHub account (requires account access and explicit user action).

## Important KPI definition

The dashboard's Very Long Deliveries measure is expected to show **178** because it counts the cleaned `fact_orders` rows. The raw source quality profile shows **181** before deduplication and rejection. See `docs/07_reconciliation.md`.

## Re-run commands

From the repository root:

```bash
python -m pip install -r requirements.txt
python python/01_profile_raw_data.py
python python/02_clean_food_delivery.py
python python/03_build_kpis.py
python python/04_hand_verification.py
python python/05_build_dashboard_data.py
python verification/build_sql_mirror.py
python verification/compare_results.py
```

`python/06_embed_pbip_data.py` is included to embed the cleaned CSV tables into the PBIP semantic model when rebuilding that model. The report-builder script is included for reproducible regeneration; do not run it over a report that has been manually edited unless you intend to regenerate its visuals.
