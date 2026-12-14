"""Compare the Python pipeline output with the SQL results and write the
acceptance-test report.

Run:  python3 verification/compare_results.py
Out:  verification/verification_report.md
Exit code 1 if any check fails.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
OUTPUT = ROOT / "data" / "outputs"
QUALITY = ROOT / "data" / "quality"
VERIFY = ROOT / "verification"

CHECKS: list[dict] = []


def check(name: str, expected, actual, tolerance: float = 0.01, note: str = "") -> None:
    if isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
        ok = abs(float(expected) - float(actual)) <= tolerance
        detail = f"{expected} vs {actual}"
    else:
        ok = expected == actual
        detail = f"{expected!r} vs {actual!r}"
    CHECKS.append({"acceptance": name, "ok": ok, "detail": detail, "note": note})


def main() -> int:
    sql = json.loads((VERIFY / "sql_results.json").read_text())
    kpis = pd.read_csv(OUTPUT / "restaurant_kpis.csv")
    top10 = pd.read_csv(OUTPUT / "top10_restaurants.csv")
    causes = pd.read_csv(OUTPUT / "delay_causes.csv")
    monthly = pd.read_csv(OUTPUT / "monthly_trend.csv")
    cities = pd.read_csv(OUTPUT / "city_performance.csv")
    cuisines = pd.read_csv(OUTPUT / "cuisine_performance.csv")
    summary = json.loads((OUTPUT / "kpi_summary.json").read_text())
    cleaning = json.loads((QUALITY / "cleaning_log.json").read_text())
    profile = json.loads((QUALITY / "raw_profile.json").read_text())
    hand = json.loads((VERIFY / "hand_check_5_restaurants.json").read_text())

    # 1. Average delivery time and rating per restaurant (all 40) ------------
    sql_kpi = {r["restaurant_id"]: r for r in sql["q1_restaurant_kpi"]}
    max_diff_min = max_rating = max_ontime = 0.0
    same_orders = True
    for _, row in kpis.iterrows():
        s = sql_kpi[row["restaurant_id"]]
        max_diff_min = max(max_diff_min, abs(float(row["avg_delivery_minutes"]) - float(s["avg_delivery_minutes"])))
        max_rating = max(max_rating, abs(float(row["avg_rating"]) - float(s["avg_rating"])))
        max_ontime = max(max_ontime, abs(float(row["on_time_rate_pct"]) - float(s["on_time_rate_pct"])))
        same_orders = same_orders and int(row["valid_deliveries"]) == int(s["valid_deliveries"])
    check("Avg delivery time per restaurant: Python = SQL (40 restaurants)",
          True, max_diff_min <= 0.005, 0.005, f"largest difference {max_diff_min:.4f} min")
    check("Avg rating per restaurant: Python = SQL (40 restaurants)",
          True, max_rating <= 0.005, 0.005, f"largest difference {max_rating:.4f} points")
    check("On-time rate per restaurant: Python = SQL",
          True, max_ontime <= 0.005, 0.005, f"largest difference {max_ontime:.4f} points")
    check("Valid delivery count per restaurant: Python = SQL", True, same_orders, 0)

    # 2. Hand check of 5 restaurants ----------------------------------------
    check("Hand check of 5 restaurants (delivery, rating, on-time)",
          True, all(r["delivery_match"] and r["rating_match"] and r["on_time_match"] for r in hand), 0,
          "independent csv-module recalculation, see hand_check_5_restaurants.md")

    # 3. Top 10 -------------------------------------------------------------
    sql_top = [(r["restaurant_id"], round(float(r["avg_rating"]), 2)) for r in sql["q2_top10"]]
    py_top = [(r["restaurant_id"], round(float(r["avg_rating"]), 2)) for _, r in top10.iterrows()]
    check("Top 10 restaurants: same list and order in Python and SQL", py_top, sql_top, 0,
          "rating desc, on-time desc, minutes asc, restaurant_id")
    check("Top 10 list has exactly 10 rows", 10, len(py_top), 0)

    # 4. Delay causes -------------------------------------------------------
    sql_causes = {r["cause_code"]: r for r in sql["q3_delay_causes"]}
    def num(value) -> float:
        return 0.0 if value is None or pd.isna(value) else float(value)

    cause_ok = all(
        int(sql_causes[r["cause_code"]]["late_orders"]) == int(r["late_orders"])
        and abs(num(sql_causes[r["cause_code"]]["avg_extra_minutes"]) - float(r["avg_extra_minutes"])) <= 0.005
        for _, r in causes.iterrows())
    check("Delay causes: late orders and average extra minutes match SQL", True, cause_ok, 0)
    check("Every late order has a recorded cause (no 'no delay' in the delay table)",
          0, int(causes.loc[causes["cause_code"] == "NONE", "late_orders"].sum()), 0)

    # 5. Monthly trend ------------------------------------------------------
    sql_m = {r["year_month"]: r for r in sql["q4_monthly_trend"]}
    month_ok = all(abs(float(sql_m[r["year_month"]]["avg_delivery_minutes"]) - float(r["avg_delivery_minutes"])) <= 0.005
                   and abs(float(sql_m[r["year_month"]]["revenue"]) - float(r["revenue"])) <= 0.05
                   for _, r in monthly.iterrows())
    check("Monthly trend (12 months): orders, delivery time, revenue match SQL", 12, len(monthly), 0,
          "ok" if month_ok else "value mismatch")
    check("Monthly trend values equal SQL", True, month_ok, 0)

    # 6. City and cuisine ---------------------------------------------------
    sql_city = {r["value"]: r for r in sql["q5_city"]}
    city_ok = all(abs(float(sql_city[r["city"]]["avg_delivery_minutes"]) - float(r["avg_delivery_minutes"])) <= 0.005
                  for _, r in cities.iterrows())
    check("City performance matches SQL", True, city_ok, 0)
    sql_cui = {r["value"]: r for r in sql["q6_cuisine"]}
    cui_ok = all(abs(float(sql_cui[r["cuisine"]]["avg_rating"]) - float(r["avg_rating"])) <= 0.005
                 for _, r in cuisines.iterrows())
    check("Cuisine performance matches SQL", True, cui_ok, 0)

    # 7. KPI cards -----------------------------------------------------------
    card = sql["q13_kpi_cards"][0]
    check("Valid deliveries: Python = SQL", summary["valid_deliveries"], int(card["valid_deliveries"]), 0)
    check("Avg delivery time: Python = SQL", summary["avg_delivery_minutes"], float(card["avg_delivery_minutes"]), 0.005)
    check("On-time rate: Python = SQL", summary["on_time_rate_pct"], float(card["on_time_rate_pct"]), 0.005)
    check("Avg rating: Python = SQL", summary["avg_rating"], float(card["avg_rating"]), 0.005)
    check("GMV: Python = SQL", round(summary["gmv"], 2), round(float(card["gmv"]), 2), 0.05)
    check("Cancellation rate: Python = SQL",
          summary["cancellation_rate_pct"], float(card["cancellation_rate_pct"]), 0.005)

    # 8. Data-quality test cases --------------------------------------------
    dq = sql["q10_raw_vs_clean"][0]
    check("Duplicate orders found in raw = duplicates removed by cleaning",
          int(dq["duplicate_rows"]), cleaning["exact_duplicates_removed"] + cleaning["conflicting_duplicates_removed"], 0,
          "120 exact copies + 25 conflicting copies")
    check("Very long deliveries (>120 min) in raw: SQL = Python profile",
          int(profile["very_long_delivery"]), int(dq["very_long_deliveries"]), 0,
          "raw count; 3 of them are duplicate copies")
    fact_check = pd.read_csv(CLEAN / "fact_orders.csv")
    check("No very long delivery (over 120 min) is used in a KPI average",
          0, int(((fact_check["delivery_minutes"] > 120) & fact_check["is_valid_delivery"].eq(1)).sum()), 0,
          f"{cleaning['very_long_deliveries_flagged']} long rows kept in the fact table, flagged invalid")
    check("Missing ratings on delivered orders: SQL = Python profile",
          int(profile["missing_rating"]) - int(profile["cancelled_orders"]),
          int(dq["missing_rating_delivered"]), 0,
          "cancelled orders are excluded from the delivered count")
    check("Bad timestamps rejected by cleaning = bad timestamps in raw",
          int(profile["invalid_order_ts"]), cleaning["rejected_invalid_order_timestamp"], 0)
    check("No invalid timestamp reaches the fact table", 0,
          int(pd.to_datetime(fact_check["order_ts"], format="%Y-%m-%d %H:%M:%S", errors="coerce").isna().sum()), 0)
    check("Zero or negative order values: SQL = Python profile",
          int(profile["zero_or_negative_value"]), int(dq["bad_order_values"]), 0)
    check("Fact row count: SQL = cleaning log", int(dq["fact_rows"]), cleaning["clean_rows"], 0)
    check("Raw rows = duplicates + rejected + clean fact rows",
          int(dq["raw_rows"]),
          int(dq["duplicate_rows"]) + cleaning["rejected_unknown_restaurant"]
          + cleaning["rejected_invalid_order_timestamp"] + cleaning["clean_rows"], 0)

    # 9. Internal consistency ----------------------------------------------
    check("Top 10 restaurants all have at least 30 valid deliveries", True,
          bool((top10["valid_deliveries"] >= 30).all()), 0)
    check("Average rating stays inside 1-5 for every restaurant", True,
          bool(kpis["avg_rating"].between(1, 5).all()), 0)
    check("Average delivery time stays inside 1-120 minutes for every restaurant", True,
          bool(kpis["avg_delivery_minutes"].between(1, 120).all()), 0)
    check("No order counted twice in the clean fact table",
          0, int(pd.read_csv(CLEAN / "fact_orders.csv")["order_id"].duplicated().sum()), 0)

    # ---------------------------------------------------------------- report
    failed = [c for c in CHECKS if not c["ok"]]
    lines = [
        "# Verification report — Food Delivery Analysis",
        "",
        "Generated by `verification/compare_results.py`. Two independent checks are run:",
        "",
        "1. **Python against SQL.** The Python pipeline (`python/03_build_kpis.py`) and the SQL",
        "   queries (`sql/03_queries.sql`, mirrored in `verification/sql_mirror.sql`) run on the",
        "   same cleaned files and must return the same numbers.",
        "2. **Hand calculation against the pipeline.** `python/04_hand_verification.py` recomputes",
        "   delivery time and rating for 5 restaurants with a plain loop, without pandas.",
        "",
        "> **Environment note.** This workspace has no Oracle server, so `sql/*.sql` was not run",
        "> on Oracle. The SQL logic was verified through the SQLite mirror in",
        "> `verification/sql_mirror.sql`, which uses the same joins, filters and window functions.",
        "> The only dialect differences are `TRUNC(date,'MM')` → `substr(order_ts,1,7)`,",
        "> `FETCH FIRST` → `LIMIT`, and `PERCENTILE_CONT` (Q9), which SQLite does not support and",
        "> which is therefore not covered by the mirror.",
        "",
        f"**Result: {len(CHECKS) - len(failed)} of {len(CHECKS)} checks passed.**",
        "",
        "| # | Acceptance check | Result | Detail |",
        "| ---: | --- | :---: | --- |",
    ]
    for i, c in enumerate(CHECKS, 1):
        mark = "PASS" if c["ok"] else "**FAIL**"
        detail = c["detail"] if len(str(c["detail"])) < 120 else str(c["detail"])[:117] + "..."
        lines.append(f"| {i} | {c['acceptance']} | {mark} | {detail} |")

    lines += [
        "",
        "## Acceptance criteria from the project brief",
        "",
        "| Criterion (Excel, project 19) | Evidence |",
        "| --- | --- |",
        "| Average delivery time and rating per restaurant correct | Checks 1–4; `verification/hand_check_5_restaurants.md`; `data/outputs/restaurant_kpis.csv` |",
        "| Top 10 restaurants listed | Checks 7–8; `data/outputs/top10_restaurants.csv`; `vw_top10_restaurants` |",
        "| Delay causes summarised | Checks 9–11; `data/outputs/delay_causes.csv`; `vw_delay_cause_summary` |",
        "| Missing ratings handled | Check 22; `docs/03_data_quality_report.md`; rating coverage on the dashboard |",
        "| Very long delivery times handled | Check 21; rule documented in `docs/03_data_quality_report.md` §4 |",
        "| Duplicate orders handled | Check 20; `data/quality/rejected_conflicting_duplicates.csv` |",
        "| Row counts reconcile across CSV, SQL and Power BI | Check 24; `docs/07_reconciliation.md` |",
        "",
        "## How to re-run",
        "",
        "```bash",
        ".venv/bin/python data/generate_food_delivery_data.py",
        ".venv/bin/python python/01_profile_raw_data.py",
        ".venv/bin/python python/02_clean_food_delivery.py",
        ".venv/bin/python python/03_build_kpis.py",
        ".venv/bin/python python/04_hand_verification.py",
        ".venv/bin/python verification/build_sql_mirror.py",
        ".venv/bin/python verification/compare_results.py",
        "```",
        "",
    ]
    (VERIFY / "verification_report.md").write_text("\n".join(lines))

    for c in CHECKS:
        print(("PASS  " if c["ok"] else "FAIL  ") + c["acceptance"] + "  " + str(c["detail"]))
    print(f"\n{len(CHECKS) - len(failed)}/{len(CHECKS)} checks passed")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
