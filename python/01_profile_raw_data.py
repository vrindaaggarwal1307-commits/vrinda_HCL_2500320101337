"""Step 1 - profile the raw extract and write the data-quality report.

Run:  python3 python/01_profile_raw_data.py
Out:  docs/03_data_quality_report.md, data/quality/raw_profile.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as c  # noqa: E402


def pct(part: int, total: int) -> str:
    return f"{100 * part / total:.2f}%" if total else "0.00%"


def main() -> None:
    orders = pd.read_csv(c.RAW_DIR / "raw_orders.csv", dtype={"order_ts": str, "delivered_ts": str})
    restaurants = pd.read_csv(c.RAW_DIR / "raw_restaurants.csv")
    customers = pd.read_csv(c.RAW_DIR / "raw_customers.csv")

    total = len(orders)
    ts = pd.to_datetime(orders["order_ts"], format=c.TIMESTAMP_FORMAT, errors="coerce")
    delivered = pd.to_datetime(orders["delivered_ts"], format=c.TIMESTAMP_FORMAT, errors="coerce")

    stats: dict[str, object] = {}
    stats["raw_rows"] = total
    stats["distinct_order_ids"] = int(orders["order_id"].nunique())
    stats["exact_duplicate_rows"] = int(orders.duplicated().sum())
    stats["duplicate_order_id_rows"] = int(orders.duplicated(subset=["order_id"]).sum())
    stats["conflicting_duplicate_order_ids"] = int(
        orders.groupby("order_id")["order_value"].nunique().gt(1).sum()
    )
    stats["missing_rating"] = int(orders["rating"].isna().sum())
    stats["rating_out_of_range"] = int(orders["rating"].dropna().between(c.MIN_RATING, c.MAX_RATING).eq(False).sum())
    stats["invalid_order_ts"] = int(ts.isna().sum())
    stats["invalid_delivered_ts"] = int(delivered.isna().sum() - (orders["order_status"] == "Cancelled").sum())
    stats["delivered_before_ordered"] = int((delivered < ts).sum())
    stats["very_long_delivery"] = int((orders["delivery_minutes"] > c.MAX_VALID_DELIVERY_MINUTES).sum())
    stats["zero_or_negative_value"] = int((orders["order_value"] <= 0).sum())
    stats["negative_delivery_fee"] = int((orders["delivery_fee"] < 0).sum())
    stats["zero_or_negative_items"] = int((orders["items_count"] <= 0).sum())
    stats["cancelled_orders"] = int((orders["order_status"] == "Cancelled").sum())
    stats["missing_rating_on_cancelled"] = int(
        orders.loc[orders["order_status"] == "Cancelled", "rating"].isna().sum()
    )
    stats["unknown_restaurant_rows"] = int((~orders["restaurant_id"].isin(restaurants["restaurant_id"])).sum())
    stats["unknown_customer_rows"] = int((~orders["customer_id"].isin(customers["customer_id"])).sum())

    ts_gap = (delivered - ts).dt.total_seconds() / 60
    diff = (ts_gap - orders["delivery_minutes"]).abs()
    stats["minutes_timestamp_mismatch"] = int((diff > c.MAX_TIMESTAMP_GAP_MINUTES).sum())

    stats["null_counts"] = {col: int(orders[col].isna().sum()) for col in orders.columns}
    stats["duplicate_rows_example"] = (
        orders[orders.duplicated(subset=["order_id"], keep=False)]
        .sort_values("order_id")
        .head(4)[["order_id", "order_value", "delivery_minutes"]]
        .to_dict("records")
    )

    c.QUALITY_DIR.mkdir(parents=True, exist_ok=True)
    (c.QUALITY_DIR / "raw_profile.json").write_text(json.dumps(stats, indent=2, default=str))

    def row(label: str, key: str, note: str) -> str:
        value = stats[key]
        return f"| {label} | {value} | {pct(int(value), total)} of rows | {note} |"

    lines = [
        "# Data-quality report — Food Delivery Analysis",
        "",
        "This report profiles the raw extract before any change is made. Every defect below",
        "has a cleaning rule in `python/02_clean_food_delivery.py` and is re-checked after",
        "cleaning. Machine-readable counts: `data/quality/raw_profile.json`.",
        "",
        f"Raw rows: **{total:,}** · distinct `order_id`: **{stats['distinct_order_ids']:,}** · "
        f"restaurants: **{len(restaurants)}** · customers: **{len(customers):,}**",
        "",
        "## 1. Defect summary",
        "",
        "| Defect | Rows | Share | Effect on the analysis |",
        "| --- | ---: | ---: | --- |",
        row("Exact duplicate rows", "exact_duplicate_rows", "Removed, first copy kept"),
        row("Duplicate order_id rows", "duplicate_order_id_rows", "Removed, highest order_value kept (conflict rule)"),
        row("Order_ids with conflicting values", "conflicting_duplicate_order_ids", "Flagged, one copy kept"),
        row("Missing rating", "missing_rating", "Kept in the order, left out of every rating average"),
        row("Rating outside 1–5", "rating_out_of_range", "Set to empty, left out of rating averages"),
        row("Invalid order timestamp", "invalid_order_ts", "Row rejected, moved to rejected file"),
        row("Invalid delivered timestamp", "invalid_delivered_ts", "Delivery metrics set to empty"),
        row("Delivered before ordered", "delivered_before_ordered", "Order marked invalid, kept for audit"),
        row("Very long delivery (>120 min)", "very_long_delivery", "Flagged `LONG_DELIVERY`, not used in averages"),
        row("Zero or negative order value", "zero_or_negative_value", "Marked invalid, not used in revenue"),
        row("Negative delivery fee", "negative_delivery_fee", "Set to 0"),
        row("Zero or negative items_count", "zero_or_negative_items", "Set to empty"),
        row("Cancelled orders", "cancelled_orders", "Kept, not used in delivery time or rating"),
        row("Unknown restaurant_id", "unknown_restaurant_rows", "Rejected, referential integrity"),
        row("Unknown customer_id", "unknown_customer_rows", "Rejected, referential integrity"),
        row("Minutes do not match timestamps", "minutes_timestamp_mismatch", "Outlier flag has no bias in the average (see below)"),
        "",
        "## 2. Missing values by column",
        "",
        "| Column | Nulls |",
        "| --- | ---: |",
    ]
    lines += [f"| {col} | {n:,} |" for col, n in stats["null_counts"].items() if n]
    lines += [
        "",
        "`rating` and `delivered_ts` are empty by design for cancelled orders, so they are",
        "not imputed. A missing rating is not a zero rating: the order stays in the delivery",
        "metrics and leaves the rating metrics.",
        "",
        "## 3. Duplicate orders",
        "",
        "The extract holds two kinds of duplicate:",
        "",
        "1. **Exact copies** — the same order row twice. Rule: keep the first, drop the rest.",
        "2. **Conflicting copies** — same `order_id`, different `order_value`. Rule: keep the row",
        "   with the higher `order_value` (the recorded original) and write the dropped copy to",
        "   `data/quality/rejected_conflicting_duplicates.csv` for audit.",
        "",
        "## 4. Delivery-time outliers",
        "",
        f"Delivery time is valid between {c.MIN_VALID_DELIVERY_MINUTES} and "
        f"{c.MAX_VALID_DELIVERY_MINUTES} minutes. Orders over the limit are real (rider lost,",
        "heavy rain) but they are rare and would pull an average up by many minutes, so they",
        "are kept in the fact table with `is_valid_delivery = 0` and the reason",
        "`LONG_DELIVERY`, and they are reported separately in the delay-cause view.",
        "",
        f"Recorded `delivery_minutes` may differ from `delivered_ts - order_ts` by up to "
        f"{c.MAX_TIMESTAMP_GAP_MINUTES} minutes. Above that the timestamp difference wins, because",
        "timestamps are the source of truth for an event log.",
        "",
        "## 5. How each defect is tested",
        "",
        "| Test case from the brief | Where it is tested |",
        "| --- | --- |",
        "| Missing ratings | `verification/verification_report.md` → rating coverage check |",
        "| Very long delivery times | `verification/verification_report.md` → outlier check, `data/quality/cleaning_log.json` |",
        "| Duplicate orders | `data/quality/cleaning_log.json` → duplicates_removed, `sql/03_queries.sql` Q10 |",
        "| Average delivery time for 5 restaurants | `verification/hand_check_5_restaurants.md` |",
        "",
    ]
    (c.DOCS_DIR).mkdir(parents=True, exist_ok=True)
    (c.DOCS_DIR / "03_data_quality_report.md").write_text("\n".join(lines))
    print("Wrote docs/03_data_quality_report.md")
    print(json.dumps({k: v for k, v in stats.items() if isinstance(v, int)}, indent=2))


if __name__ == "__main__":
    main()
