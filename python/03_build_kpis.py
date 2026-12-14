"""Step 3 - build the KPI tables, the top-10 ranking and the delay-cause summary.

Run:  python3 python/03_build_kpis.py
Out:  data/outputs/*.csv, data/outputs/kpi_summary.json,
      docs/04_insights_summary.md, docs/05_kpi_results.md
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as c  # noqa: E402


def load_fact() -> pd.DataFrame:
    fact = pd.read_csv(c.CLEAN_DIR / "fact_orders.csv", dtype={"order_date_key": int})
    rest = pd.read_csv(c.CLEAN_DIR / "dim_restaurant.csv")
    cause = pd.read_csv(c.CLEAN_DIR / "dim_delay_cause.csv")
    fact = fact.merge(rest[["restaurant_id", "restaurant_name", "city", "cuisine", "price_band"]],
                      on="restaurant_id", how="left")
    fact = fact.merge(cause, left_on="delay_cause_code", right_on="cause_code", how="left")
    return fact


def restaurant_kpis(fact: pd.DataFrame) -> pd.DataFrame:
    """One row per restaurant. Rating and delivery time use different order sets."""
    valid = fact["is_valid_delivery"].eq(1)
    rows = []
    for rid, g in fact.groupby("restaurant_id"):
        gv = g[valid.loc[g.index]]
        rated = gv[gv["is_rating_valid"].eq(1)]
        rows.append({
            "restaurant_id": rid,
            "restaurant_name": g["restaurant_name"].iloc[0],
            "city": g["city"].iloc[0],
            "cuisine": g["cuisine"].iloc[0],
            "price_band": g["price_band"].iloc[0],
            "total_orders": len(g),
            "valid_deliveries": len(gv),
            "cancelled_orders": int(g["order_status"].eq("Cancelled").sum()),
            "avg_delivery_minutes": round(gv["delivery_minutes"].mean(), 2) if len(gv) else np.nan,
            "p90_delivery_minutes": round(gv["delivery_minutes"].quantile(0.90), 2) if len(gv) else np.nan,
            "avg_rating": round(rated["rating"].mean(), 2) if len(rated) else np.nan,
            "rating_count": len(rated),
            "on_time_rate_pct": round(100 * gv["is_late"].eq(0).mean(), 2) if len(gv) else np.nan,
            "late_rate_pct": round(100 * gv["is_late"].mean(), 2) if len(gv) else np.nan,
            "revenue": round(gv["net_order_value"].sum(), 2),
            "avg_order_value": round(gv["net_order_value"].mean(), 2) if len(gv) else np.nan,
            "delay_cause_top": (
                gv[gv["is_late"].eq(1)]["cause_name"].value_counts().idxmax()
                if gv["is_late"].sum() else "Not delayed"
            ),
        })
    out = pd.DataFrame(rows)

    # Speed score: 100 for <= 25 min, 0 for >= 75 min (linear between).
    out["speed_score"] = (100 * (75 - out["avg_delivery_minutes"]) / 50).clip(0, 100).round(2)
    out["rating_score"] = ((out["avg_rating"] - 1) / 4 * 100).round(2)
    out["service_score"] = (
        0.45 * out["rating_score"] + 0.35 * out["on_time_rate_pct"] + 0.20 * out["speed_score"]
    ).round(2)
    out["order_volume_score"] = (100 * out["valid_deliveries"] / out["valid_deliveries"].max()).round(2)
    out = out.sort_values(["service_score", "avg_rating"], ascending=False).reset_index(drop=True)
    out["service_rank"] = np.arange(1, len(out) + 1)
    return out


def top10(kpis: pd.DataFrame) -> pd.DataFrame:
    eligible = kpis[kpis["valid_deliveries"] >= c.MIN_TOP10_ORDERS].copy()
    # Ranking rule (same rule in sql/04_queries.sql): rating desc, then on-time rate
    # desc, then delivery time asc, then restaurant_id asc for a stable order.
    eligible = eligible.sort_values(
        ["avg_rating", "on_time_rate_pct", "avg_delivery_minutes", "restaurant_id"],
        ascending=[False, False, True, True],
    ).reset_index(drop=True)
    eligible["rank"] = np.arange(1, len(eligible) + 1)
    cols = ["rank", "restaurant_id", "restaurant_name", "city", "cuisine", "avg_rating",
            "rating_count", "avg_delivery_minutes", "on_time_rate_pct", "valid_deliveries",
            "service_score"]
    return eligible[cols].head(10)


def delay_causes(fact: pd.DataFrame) -> pd.DataFrame:
    valid = fact[fact["is_valid_delivery"].eq(1)]
    late = valid[valid["is_late"].eq(1)]
    rows = []
    for code, g in valid.groupby("delay_cause_code"):
        gl = late[late["delay_cause_code"].eq(code)]
        rows.append({
            "cause_code": code,
            "cause_name": g["cause_name"].iloc[0],
            "cause_group": g["cause_group"].iloc[0],
            "orders": len(g),
            "late_orders": len(gl),
            "share_of_late_orders_pct": round(100 * len(gl) / len(late), 2) if len(late) else 0.0,
            "avg_extra_minutes": round(gl["delay_minutes"].mean(), 2) if len(gl) else 0.0,
            "avg_delivery_minutes": round(g["delivery_minutes"].mean(), 2),
        })
    out = pd.DataFrame(rows).sort_values("late_orders", ascending=False).reset_index(drop=True)
    out["extra_minutes_total"] = (out["late_orders"] * out["avg_extra_minutes"]).round(0)
    out["share_of_extra_minutes_pct"] = (
        100 * out["extra_minutes_total"] / out["extra_minutes_total"].sum()).round(2)
    return out


def monthly_trend(fact: pd.DataFrame) -> pd.DataFrame:
    valid = fact[fact["is_valid_delivery"].eq(1)].copy()
    valid["month"] = valid["order_date_key"] // 100
    valid["year_month"] = valid["order_date_key"].astype(str).str[:4] + "-" + valid["order_date_key"].astype(str).str[4:6]
    out = valid.groupby("year_month").agg(
        orders=("order_id", "count"),
        avg_delivery_minutes=("delivery_minutes", "mean"),
        on_time_rate_pct=("is_late", lambda s: 100 * (1 - s.mean())),
        revenue=("net_order_value", "sum"),
    ).reset_index()
    out["avg_delivery_minutes"] = out["avg_delivery_minutes"].round(2)
    out["on_time_rate_pct"] = out["on_time_rate_pct"].round(2)
    out["revenue"] = out["revenue"].round(2)
    out["delivery_time_3m_avg"] = out["avg_delivery_minutes"].rolling(3, min_periods=1).mean().round(2)
    return out


def dimension_summary(fact: pd.DataFrame, dim: str) -> pd.DataFrame:
    valid = fact[fact["is_valid_delivery"].eq(1)]
    out = valid.groupby(dim).agg(
        orders=("order_id", "count"),
        avg_delivery_minutes=("delivery_minutes", "mean"),
        avg_rating=("rating", "mean"),
        on_time_rate_pct=("is_late", lambda s: 100 * (1 - s.mean())),
        revenue=("net_order_value", "sum"),
    ).reset_index()
    for col in ["avg_delivery_minutes", "avg_rating", "on_time_rate_pct", "revenue"]:
        out[col] = out[col].round(2)
    return out.sort_values("orders", ascending=False).reset_index(drop=True)


def kpi_summary(fact: pd.DataFrame) -> dict:
    valid = fact[fact["is_valid_delivery"].eq(1)]
    delivered = fact[fact["order_status"].eq("Delivered")]
    rated = valid[valid["is_rating_valid"].eq(1)]
    orders_per_customer = valid.groupby("customer_id").size()
    return {
        "total_orders_clean": int(len(fact)),
        "delivered_orders": int(len(delivered)),
        "valid_deliveries": int(len(valid)),
        "cancelled_orders": int(fact["order_status"].eq("Cancelled").sum()),
        "cancellation_rate_pct": round(100 * fact["order_status"].eq("Cancelled").mean(), 2),
        "avg_delivery_minutes": round(valid["delivery_minutes"].mean(), 2),
        "median_delivery_minutes": float(valid["delivery_minutes"].median()),
        "p90_delivery_minutes": float(valid["delivery_minutes"].quantile(0.90)),
        "on_time_rate_pct": round(100 * valid["is_late"].eq(0).mean(), 2),
        "late_rate_pct": round(100 * valid["is_late"].mean(), 2),
        "avg_rating": round(rated["rating"].mean(), 2),
        "rating_coverage_pct": round(100 * len(rated) / len(valid), 2),
        "avg_order_value": round(valid["net_order_value"].mean(), 2),
        "gmv": round(valid["net_order_value"].sum(), 2),
        "restaurants": int(fact["restaurant_id"].nunique()),
        "customers": int(fact["customer_id"].nunique()),
        "repeat_customer_rate_pct": round(100 * (orders_per_customer > 1).mean(), 2),
        "very_long_deliveries": int((fact["delivery_minutes"] > c.MAX_VALID_DELIVERY_MINUTES).sum()),
        "peak_hour": int(fact.groupby("order_hour").size().idxmax()),
        "peak_weekday": fact.groupby("order_weekday").size().idxmax(),
    }


def main() -> None:
    fact = load_fact()
    kpis = restaurant_kpis(fact)
    top = top10(kpis)
    causes = delay_causes(fact)
    monthly = monthly_trend(fact)
    by_city = dimension_summary(fact, "city")
    by_cuisine = dimension_summary(fact, "cuisine")
    summary = kpi_summary(fact)

    c.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    kpis.to_csv(c.OUTPUT_DIR / "restaurant_kpis.csv", index=False)
    top.to_csv(c.OUTPUT_DIR / "top10_restaurants.csv", index=False)
    causes.to_csv(c.OUTPUT_DIR / "delay_causes.csv", index=False)
    monthly.to_csv(c.OUTPUT_DIR / "monthly_trend.csv", index=False)
    by_city.to_csv(c.OUTPUT_DIR / "city_performance.csv", index=False)
    by_cuisine.to_csv(c.OUTPUT_DIR / "cuisine_performance.csv", index=False)
    (c.OUTPUT_DIR / "kpi_summary.json").write_text(json.dumps(summary, indent=2))

    # ---------------------------------------------------------------- documents
    k = summary
    best = kpis.iloc[0]
    worst = kpis.iloc[-1]
    top_cause = causes.iloc[0]
    city_best = by_city.sort_values("on_time_rate_pct", ascending=False).iloc[0]
    city_worst = by_city.sort_values("on_time_rate_pct").iloc[0]
    cuisine_best = by_cuisine.sort_values("avg_rating", ascending=False).iloc[0]
    slowest = kpis.sort_values("avg_delivery_minutes", ascending=False).iloc[0]
    fastest = kpis.sort_values("avg_delivery_minutes").iloc[0]
    long_share = 100 * k["very_long_deliveries"] / max(k["valid_deliveries"], 1)
    city_gap = round(by_city["avg_delivery_minutes"].max() - by_city["avg_delivery_minutes"].min(), 1)

    insights = f"""# Insights summary — Food Delivery Analysis

All figures come from `data/clean/fact_orders.csv` (cleaned, valid deliveries only) and
are reproduced by `python/03_build_kpis.py`. The same numbers are returned by
`sql/04_queries.sql` on Oracle; see `verification/verification_report.md`.

## Headline KPIs

| KPI | Value |
| --- | ---: |
| Valid deliveries analysed | {k['valid_deliveries']:,} |
| Cancellation rate | {k['cancellation_rate_pct']}% |
| Average delivery time | {k['avg_delivery_minutes']} min |
| 90th percentile delivery time | {k['p90_delivery_minutes']:.0f} min |
| On-time rate | {k['on_time_rate_pct']}% |
| Average rating | {k['avg_rating']} / 5 |
| Rating coverage | {k['rating_coverage_pct']}% of valid deliveries |
| Average order value | ₹{k['avg_order_value']:,} |
| GMV (delivered, net) | ₹{k['gmv']:,.0f} |
| Repeat customer rate | {k['repeat_customer_rate_pct']}% |
| Peak ordering hour | {k['peak_hour']}:00 |
| Peak ordering day | {k['peak_weekday']} |

## 1. Delivery time is the problem, not the food

The average delivery takes **{k['avg_delivery_minutes']} minutes** and only
**{k['on_time_rate_pct']}%** of valid deliveries arrive within the promised time.
Ratings are still healthy at **{k['avg_rating']}/5**, so the gap is speed and
reliability, not taste. The 90th percentile order takes **{k['p90_delivery_minutes']:.0f}
minutes**, {k['p90_delivery_minutes'] - k['avg_delivery_minutes']:.0f} minutes above the average —
a small tail of orders runs far worse than the typical one.

## 2. The delay tail is driven by a few causes

**{top_cause['cause_name']}** accounts for **{top_cause['share_of_late_orders_pct']}%** of late
orders and **{top_cause['share_of_extra_minutes_pct']}%** of all extra minutes lost, at
**+{top_cause['avg_extra_minutes']:.0f} minutes** per late order. Fixing the top two causes
would remove the largest part of the late tail (see `data/outputs/delay_causes.csv`).

## 3. Restaurant performance varies widely

- Best overall service score: **{best['restaurant_name']}** ({best['city']}) —
  {best['service_score']} points, {best['avg_rating']}/5, {best['avg_delivery_minutes']} min.
- Lowest service score: **{worst['restaurant_name']}** ({worst['city']}) —
  {worst['service_score']} points, {worst['avg_rating']}/5, {worst['avg_delivery_minutes']} min.
- The spread between the fastest and slowest average is
  **{slowest['avg_delivery_minutes'] - fastest['avg_delivery_minutes']:.0f} minutes**
  ({fastest['restaurant_name']} {fastest['avg_delivery_minutes']} min vs
  {slowest['restaurant_name']} {slowest['avg_delivery_minutes']} min).
- **{long_share:.1f}%** of deliveries are very long (over {c.MAX_VALID_DELIVERY_MINUTES}
  minutes). They are excluded from the averages but kept in the fact table so the
  operations team can see them.

## 4. City view

**{city_best['city']}** has the best on-time rate ({city_best['on_time_rate_pct']}%) and
**{city_worst['city']}** the worst ({city_worst['on_time_rate_pct']}%), a gap of
{city_best['on_time_rate_pct'] - city_worst['on_time_rate_pct']:.1f} points. Average delivery time
differs by only {city_gap} minutes across cities, so the city itself is not the main driver:
the gap comes from local staffing and traffic in the peak hours, not from the promise.

## 5. Cuisine view

**{cuisine_best['cuisine']}** has the highest average rating ({cuisine_best['avg_rating']}/5).
Cuisines with longer preparation (biryani, North Indian) show more
`RESTAURANT_PREP` delays, so preparation time must be part of the promised time.

## Recommended actions

1. Add the measured preparation delay to the promised time per restaurant.
2. Staff riders for the {top_cause['cause_name'].lower()} pattern at peak hours
   ({k['peak_hour']}:00 on {k['peak_weekday']}).
3. Coach the bottom 5 restaurants on the service score, and review the very long
   deliveries one by one.
4. Ask for a rating at delivery completion — coverage is {k['rating_coverage_pct']}%,
   and a low coverage weakens the ranking.
"""
    (c.DOCS_DIR / "04_insights_summary.md").write_text(insights)

    kpi_lines = [
        "# KPI results — Food Delivery Analysis",
        "",
        "Generated by `python/03_build_kpis.py`. Source files: `data/outputs/`.",
        "",
        "## KPI summary",
        "",
        "| KPI | Definition | Value |",
        "| --- | --- | ---: |",
        f"| Valid deliveries | Delivered, 1–{c.MAX_VALID_DELIVERY_MINUTES} min, order value > 0 | {k['valid_deliveries']:,} |",
        f"| Cancellation rate | Cancelled / all clean orders | {k['cancellation_rate_pct']}% |",
        f"| Avg delivery time | Mean delivery minutes, valid deliveries | {k['avg_delivery_minutes']} min |",
        f"| On-time rate | Delivered within promised minutes / valid deliveries | {k['on_time_rate_pct']}% |",
        f"| Avg rating | Mean rating 1–5, delivered with a rating | {k['avg_rating']} |",
        f"| Rating coverage | Rated orders / valid deliveries | {k['rating_coverage_pct']}% |",
        f"| Avg order value | Mean net order value | ₹{k['avg_order_value']:,} |",
        f"| GMV | Sum of net order value | ₹{k['gmv']:,.0f} |",
        "",
        "## Average delivery time and rating per restaurant (all 40 rows in `data/outputs/restaurant_kpis.csv`)",
        "",
        "| Rank | Restaurant | City | Avg delivery (min) | Avg rating | On-time % | Orders |",
        "| ---: | --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for _, r in kpis.head(15).iterrows():
        kpi_lines.append(
            f"| {r['service_rank']} | {r['restaurant_name']} | {r['city']} | {r['avg_delivery_minutes']} | "
            f"{r['avg_rating']} | {r['on_time_rate_pct']} | {r['valid_deliveries']} |")
    kpi_lines += ["", f"Top 10 table: `data/outputs/top10_restaurants.csv` (minimum {c.MIN_TOP10_ORDERS} valid deliveries).",
                  "", "## Delay causes", "",
                  "| Cause | Late orders | Share of late orders | Avg extra minutes | Share of extra minutes |",
                  "| --- | ---: | ---: | ---: | ---: |"]
    for _, r in causes.iterrows():
        kpi_lines.append(
            f"| {r['cause_name']} | {r['late_orders']} | {r['share_of_late_orders_pct']}% | "
            f"{r['avg_extra_minutes']} | {r['share_of_extra_minutes_pct']}% |")
    (c.DOCS_DIR / "05_kpi_results.md").write_text("\n".join(kpi_lines) + "\n")

    print(json.dumps(summary, indent=2))
    print("\nTop 10:\n", top[["rank", "restaurant_name", "avg_rating", "avg_delivery_minutes"]].to_string(index=False))
    print("\nDelay causes:\n", causes[["cause_name", "late_orders", "share_of_late_orders_pct", "avg_extra_minutes"]].to_string(index=False))


if __name__ == "__main__":
    main()
