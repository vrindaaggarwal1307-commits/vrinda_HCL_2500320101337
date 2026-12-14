"""Step 2 - clean the raw extract into a star schema.

Run:  python3 python/02_clean_food_delivery.py
Out:  data/clean/*.csv, data/quality/cleaning_log.json, data/quality/rejected_*.csv
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as c  # noqa: E402


def main() -> None:
    orders = pd.read_csv(c.RAW_DIR / "raw_orders.csv", dtype={"order_ts": str, "delivered_ts": str})
    restaurants = pd.read_csv(c.RAW_DIR / "raw_restaurants.csv")
    customers = pd.read_csv(c.RAW_DIR / "raw_customers.csv")

    log: dict[str, object] = {"raw_rows": len(orders)}
    c.CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    c.QUALITY_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Exact duplicates ---------------------------------------------------
    exact = orders.duplicated(keep="first")
    log["exact_duplicates_removed"] = int(exact.sum())
    orders = orders[~exact].copy()

    # 2. Conflicting duplicates (same order_id) -----------------------------
    orders = orders.sort_values(["order_id", "order_value"], ascending=[True, False])
    conflict = orders.duplicated(subset=["order_id"], keep="first")
    log["conflicting_duplicates_removed"] = int(conflict.sum())
    if conflict.any():
        orders[conflict].to_csv(c.QUALITY_DIR / "rejected_conflicting_duplicates.csv", index=False)
    orders = orders[~conflict].copy()
    log["orders_after_dedupe"] = len(orders)

    # 3. Referential integrity ---------------------------------------------
    unknown_rest = ~orders["restaurant_id"].isin(restaurants["restaurant_id"])
    unknown_cust = ~orders["customer_id"].isin(customers["customer_id"])
    log["rejected_unknown_restaurant"] = int(unknown_rest.sum())
    log["rejected_unknown_customer"] = int(unknown_cust.sum())
    orders[unknown_rest | unknown_cust].to_csv(c.QUALITY_DIR / "rejected_orphan_orders.csv", index=False)
    orders = orders[~(unknown_rest | unknown_cust)].copy()

    # 4. Timestamps ---------------------------------------------------------
    orders["order_ts_parsed"] = pd.to_datetime(orders["order_ts"], format=c.TIMESTAMP_FORMAT, errors="coerce")
    bad_ts = orders["order_ts_parsed"].isna()
    log["rejected_invalid_order_timestamp"] = int(bad_ts.sum())
    orders[bad_ts].to_csv(c.QUALITY_DIR / "rejected_invalid_timestamp.csv", index=False)
    orders = orders[~bad_ts].copy()

    orders["delivered_ts_parsed"] = pd.to_datetime(
        orders["delivered_ts"].where(orders["delivered_ts"].notna(), None),
        format=c.TIMESTAMP_FORMAT, errors="coerce")
    gap = (orders["delivered_ts_parsed"] - orders["order_ts_parsed"]).dt.total_seconds() / 60
    backwards = gap < 0
    log["delivered_before_ordered"] = int(backwards.sum())
    gap = gap.where(~backwards)
    orders.loc[backwards, "delivered_ts_parsed"] = pd.NaT

    # 5. Delivery minutes: timestamps win when they disagree ---------------
    recorded = pd.to_numeric(orders["delivery_minutes"], errors="coerce")
    disagree = (recorded - gap).abs() > c.MAX_TIMESTAMP_GAP_MINUTES
    log["minutes_corrected_from_timestamps"] = int(disagree.sum())
    delivery = recorded.copy()
    delivery = delivery.where(~disagree, gap)
    delivery = delivery.where(gap.notna(), recorded)          # cancelled rows have no timestamps
    delivery = delivery.round().where(delivery.notna())
    cancelled = orders["order_status"].eq("Cancelled")
    delivery = delivery.where(~cancelled)

    # 6. Amounts ------------------------------------------------------------
    value = pd.to_numeric(orders["order_value"], errors="coerce")
    log["zero_or_negative_order_value"] = int((value <= 0).sum())
    fee = pd.to_numeric(orders["delivery_fee"], errors="coerce").fillna(0)
    log["negative_delivery_fee_set_to_zero"] = int((fee < 0).sum())
    fee = fee.clip(lower=0)
    discount = pd.to_numeric(orders["discount_amount"], errors="coerce").fillna(0).clip(lower=0)
    items = pd.to_numeric(orders["items_count"], errors="coerce")
    log["zero_or_negative_items"] = int((items <= 0).sum())
    items = items.where(items > 0)
    distance = pd.to_numeric(orders["distance_km"], errors="coerce").clip(lower=0)
    promised = pd.to_numeric(orders["promised_minutes"], errors="coerce")
    promised = promised.where(promised.between(5, 90), promised.median())

    # 7. Ratings ------------------------------------------------------------
    rating = pd.to_numeric(orders["rating"], errors="coerce")
    invalid_rating = rating.notna() & ~rating.between(c.MIN_RATING, c.MAX_RATING)
    log["rating_out_of_range_set_to_null"] = int(invalid_rating.sum())
    rating = rating.where(~invalid_rating)
    log["missing_rating_orders"] = int(rating.isna().sum())

    # 8. Flags and derived fields ------------------------------------------
    fact = pd.DataFrame({
        "order_id": orders["order_id"],
        "order_ts": orders["order_ts_parsed"].dt.strftime(c.TIMESTAMP_FORMAT),
        "order_date_key": orders["order_ts_parsed"].dt.strftime("%Y%m%d").astype(int),
        "order_hour": orders["order_ts_parsed"].dt.hour,
        "order_weekday": orders["order_ts_parsed"].dt.day_name(),
        "is_weekend": (orders["order_ts_parsed"].dt.dayofweek >= 5).astype(int),
        "customer_id": orders["customer_id"],
        "restaurant_id": orders["restaurant_id"],
        "order_status": orders["order_status"],
        "promised_minutes": promised.round().astype("Int64"),
        "delivered_ts": orders["delivered_ts_parsed"].dt.strftime(c.TIMESTAMP_FORMAT),
        "delivery_minutes": delivery.astype("Int64"),
        "delay_minutes": (delivery - promised).round().astype("Int64"),
        "is_late": ((delivery > promised) & ~cancelled).astype(int),
        "rating": rating.astype("Int64"),
        "is_rating_valid": rating.notna().astype(int),
        "order_value": value.round(2),
        "delivery_fee": fee.round(2),
        "discount_amount": discount.round(2),
        "net_order_value": (value.fillna(0) + fee - discount).round(2),
        "payment_method": orders["payment_method"],
        "distance_km": distance,
        "items_count": items.astype("Int64"),
        "delay_cause_code": orders["delay_cause"].fillna("NONE").where(orders["delay_cause"].notna(), "NONE"),
        "is_valid_delivery": 0,
    })

    valid = (
        fact["order_status"].eq("Delivered")
        & fact["delivery_minutes"].between(c.MIN_VALID_DELIVERY_MINUTES, c.MAX_VALID_DELIVERY_MINUTES)
        & fact["order_value"].gt(0)
    )
    fact.loc[valid, "is_valid_delivery"] = 1
    log["valid_deliveries"] = int(valid.sum())
    log["very_long_deliveries_flagged"] = int(
        (fact["delivery_minutes"] > c.MAX_VALID_DELIVERY_MINUTES).sum())
    log["cancelled_orders"] = int(cancelled.sum())

    fact = fact[c.FACT_COLUMNS].sort_values(["order_date_key", "order_id"])

    # 9. Dimensions --------------------------------------------------------
    dim_restaurant = restaurants.rename(columns={"quality_score": "quality_score_reference"})
    dim_restaurant["price_band_rank"] = dim_restaurant["price_band"].map(c.PRICE_BANDS).astype(int)
    dim_restaurant["restaurant_id"] = dim_restaurant["restaurant_id"].str.strip()

    dim_customer = customers.copy()
    dim_cause = pd.DataFrame(c.CAUSES, columns=["cause_code", "cause_name", "cause_group"])

    dates = pd.date_range("2025-01-01", "2025-12-31", freq="D")
    dim_date = pd.DataFrame({
        "date_key": dates.strftime("%Y%m%d").astype(int),
        "full_date": dates.strftime("%Y-%m-%d"),
        "year": dates.year,
        "quarter": "Q" + dates.quarter.astype(str),
        "month_number": dates.month,
        "month_name": dates.strftime("%B"),
        "month_short": dates.strftime("%b"),
        "year_month": dates.strftime("%Y-%m"),
        "day_of_month": dates.day,
        "weekday_name": dates.strftime("%A"),
        "is_weekend": (dates.dayofweek >= 5).astype(int),
    })

    fact.to_csv(c.CLEAN_DIR / "fact_orders.csv", index=False)
    dim_restaurant.to_csv(c.CLEAN_DIR / "dim_restaurant.csv", index=False)
    dim_customer.to_csv(c.CLEAN_DIR / "dim_customer.csv", index=False)
    dim_date.to_csv(c.CLEAN_DIR / "dim_date.csv", index=False)
    dim_cause.to_csv(c.CLEAN_DIR / "dim_delay_cause.csv", index=False)

    log["clean_rows"] = len(fact)
    log["clean_columns"] = len(fact.columns)
    (c.QUALITY_DIR / "cleaning_log.json").write_text(json.dumps(log, indent=2))
    print(json.dumps(log, indent=2))


if __name__ == "__main__":
    main()
