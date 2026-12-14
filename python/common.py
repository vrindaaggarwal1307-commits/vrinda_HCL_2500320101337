"""Shared paths and KPI rules for the food-delivery pipeline.

All cleaning rules and KPI definitions live here so that the Python script, the
verification script and the written report use one source of truth.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
CLEAN_DIR = ROOT / "data" / "clean"
OUTPUT_DIR = ROOT / "data" / "outputs"
QUALITY_DIR = ROOT / "data" / "quality"
DOCS_DIR = ROOT / "docs"
VERIFY_DIR = ROOT / "verification"

# ---------------------------------------------------------------- cleaning rules
MAX_VALID_DELIVERY_MINUTES = 120   # over this is a very long delivery; flagged and kept, not used in averages
MIN_VALID_DELIVERY_MINUTES = 1
MAX_TIMESTAMP_GAP_MINUTES = 10     # recorded minutes may differ from timestamps by this much
MIN_RATING = 1
MAX_RATING = 5
MIN_ORDER_VALUE = 0.01
MIN_TOP10_ORDERS = 30              # a restaurant needs this many valid deliveries to enter the top 10

TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"

PRICE_BANDS = {"Budget": 1, "Mid": 2, "Premium": 3}

CAUSES = [
    ("NONE", "No delay", "Not delayed"),
    ("TRAFFIC", "Traffic congestion", "Rider side"),
    ("WEATHER", "Weather (rain, heat)", "Rider side"),
    ("RESTAURANT_PREP", "Restaurant preparation delay", "Restaurant side"),
    ("RIDER_UNAVAILABLE", "Rider not available", "Rider side"),
    ("ADDRESS_ISSUE", "Wrong or hard-to-find address", "Customer side"),
    ("PAYMENT_ISSUE", "Payment or app issue", "Platform side"),
    ("CANCELLED", "Order cancelled", "Cancelled"),
]

# Columns of the cleaned fact table, in file order.
FACT_COLUMNS = [
    "order_id", "order_ts", "order_date_key", "order_hour", "order_weekday",
    "is_weekend", "customer_id", "restaurant_id", "order_status",
    "promised_minutes", "delivered_ts", "delivery_minutes", "delay_minutes",
    "is_late", "rating", "is_rating_valid", "order_value", "delivery_fee",
    "discount_amount", "net_order_value", "payment_method", "distance_km",
    "items_count", "delay_cause_code", "is_valid_delivery",
]
