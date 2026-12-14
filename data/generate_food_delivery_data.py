"""Create the raw food-delivery extract used by project 19.

The file is deterministic (seed 42) and keeps the data-quality defects that the
project brief asks us to test: missing ratings, very long delivery times,
duplicate orders, bad amounts and bad timestamps.

Run:  python3 data/generate_food_delivery_data.py
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"

CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Pune", "Chennai"]

NAMES_BY_CUISINE = {
    "North Indian": ["Punjabi Tadka", "Delhi Darbar", "Tandoor Trail", "Masala Junction", "Curry Leaf Kitchen"],
    "South Indian": ["Dosa Plaza", "Udupi Sagar", "Idli Express", "Chettinad Corner", "Filter Coffee House"],
    "Chinese": ["Wok This Way", "Golden Dragon", "Szechuan Street", "Noodle Nest", "Chopstick Lane"],
    "Biryani": ["Hyderabad House", "Biryani Blues", "Dum Pukht", "Potful Biryani", "Nawabi Kitchen"],
    "Pizza": ["Napoli Slice", "Pizza Piazza", "Crust & Co", "Brick Oven", "Cheese Wheel"],
    "Burgers": ["Burger Barn", "Patty Palace", "Grill & Bun", "Smash Stack", "Big Bite Burgers"],
    "Desserts": ["Sweet Tooth", "Sugar Rush", "Cake Cart", "Frozen Scoop", "Mithai House"],
    "Healthy": ["Green Bowl", "Salad Studio", "Quinoa Kitchen", "Protein Plate", "Fit Meal Co"],
}

PRICE_BANDS = {"South Indian": "Budget", "Biryani": "Mid", "Chinese": "Mid",
               "North Indian": "Mid", "Pizza": "Premium", "Burgers": "Mid",
               "Desserts": "Budget", "Healthy": "Premium"}

CAUSES = ["NONE", "TRAFFIC", "WEATHER", "RESTAURANT_PREP", "RIDER_UNAVAILABLE", "ADDRESS_ISSUE", "PAYMENT_ISSUE"]
CAUSE_WEIGHTS = [0.72, 0.09, 0.045, 0.075, 0.04, 0.02, 0.01]
CAUSE_EXTRA = {
    "NONE": (0, 0),
    "TRAFFIC": (5, 20),
    "WEATHER": (8, 30),
    "RESTAURANT_PREP": (6, 25),
    "RIDER_UNAVAILABLE": (10, 40),
    "ADDRESS_ISSUE": (5, 18),
    "PAYMENT_ISSUE": (2, 8),
}

HOUR_WEIGHTS = {8: 3, 9: 4, 10: 3, 11: 5, 12: 12, 13: 13, 14: 7, 15: 4, 16: 4,
                17: 6, 18: 9, 19: 14, 20: 13, 21: 9, 22: 5, 23: 2, 7: 1, 6: 1}


def build_restaurants(rng: np.random.Generator) -> pd.DataFrame:
    rows = []
    idx = 0
    for cuisine, names in NAMES_BY_CUISINE.items():
        for name in names:
            idx += 1
            rows.append({
                "restaurant_id": f"R{idx:02d}",
                "restaurant_name": name,
                "city": CITIES[(idx - 1) % len(CITIES)],
                "cuisine": cuisine,
                "price_band": PRICE_BANDS[cuisine],
                "quality_score": round(float(rng.uniform(3.30, 4.80)), 2),
            })
    return pd.DataFrame(rows)


def build_customers(rng: np.random.Generator, n: int = 1200) -> pd.DataFrame:
    ids = [f"C{i:05d}" for i in range(1, n + 1)]
    return pd.DataFrame({
        "customer_id": ids,
        "city": rng.choice(CITIES, size=n),
        "segment": rng.choice(["New", "Returning", "Loyal"], size=n, p=[0.35, 0.40, 0.25]),
        "signup_date": pd.to_datetime("2024-01-01") + pd.to_timedelta(rng.integers(0, 700, size=n), unit="D"),
    }).assign(signup_date=lambda d: d["signup_date"].dt.strftime("%Y-%m-%d"))


def build_orders(rng: np.random.Generator, restaurants: pd.DataFrame,
                 customers: pd.DataFrame, n: int = 5000) -> pd.DataFrame:
    # Popularity follows quality, so the best restaurants also get the most orders.
    weights = restaurants["quality_score"].to_numpy() ** 2
    weights = weights / weights.sum()
    rest_idx = rng.choice(len(restaurants), size=n, p=weights)
    rest = restaurants.iloc[rest_idx].reset_index(drop=True)

    days = rng.integers(0, 365, size=n)
    # Weekend orders are more frequent.
    base_dates = pd.Timestamp("2025-01-01") + pd.to_timedelta(days, unit="D")
    weekend = base_dates.dayofweek >= 5
    keep = rng.random(n) > np.where(weekend, 0.10, 0.22)
    hours = rng.choice(list(HOUR_WEIGHTS), size=n, p=np.array(list(HOUR_WEIGHTS.values())) / sum(HOUR_WEIGHTS.values()))
    stamps = base_dates + pd.to_timedelta(hours, unit="h") + pd.to_timedelta(rng.integers(0, 60, size=n), unit="m")

    distance = np.round(rng.uniform(0.5, 8.0, size=n), 1)
    promised = np.round(20 + 2.2 * distance + rng.normal(0, 3, size=n)).clip(18, 55).astype(int)

    cause = rng.choice(CAUSES, size=n, p=CAUSE_WEIGHTS)
    extra = np.array([rng.integers(lo, hi + 1) if hi > lo else 0 for lo, hi in (CAUSE_EXTRA[c] for c in cause)])
    # Without a recorded cause of delay the order is on time, so the cause table
    # only explains orders that were actually late.
    base = promised * rng.uniform(0.80, 0.985, size=n)
    delivery = base + extra

    # 180 very long deliveries (test case: very long delivery times).
    long_idx = rng.choice(n, size=180, replace=False)
    delivery[long_idx] = rng.integers(120, 321, size=180)
    cause[long_idx] = rng.choice(["RIDER_UNAVAILABLE", "WEATHER", "TRAFFIC"], size=180)

    delivery = np.round(delivery).clip(6, None).astype(int)
    cancelled = rng.random(n) < 0.012
    status = np.where(cancelled, "Cancelled", "Delivered")

    lateness = delivery - promised
    penalty = np.where(lateness > 20, 1.60, np.where(lateness > 10, 1.00, np.where(lateness > 5, 0.35, 0.0)))
    rating = np.round(rest["quality_score"].to_numpy() - penalty + rng.normal(0, 0.45, size=n)).clip(1, 5).astype(int)

    items = rng.integers(1, 7, size=n)
    unit_price = rest["price_band"].map({"Budget": 120, "Mid": 190, "Premium": 280}).to_numpy()
    value = np.round(unit_price * items * rng.uniform(0.85, 1.35, size=n), 2)
    delivery_fee = np.round(rng.uniform(10, 45, size=n), 2)
    discount = np.round(value * rng.choice([0, 0, 0, 0.05, 0.10, 0.15, 0.20], size=n), 2)

    orders = pd.DataFrame({
        "order_id": [f"ORD{100000 + i}" for i in range(n)],
        "restaurant_id": rest["restaurant_id"],
        "customer_id": rng.choice(customers["customer_id"], size=n),
        "order_ts": stamps.strftime("%Y-%m-%d %H:%M:%S"),
        "delivered_ts": (stamps + pd.to_timedelta(delivery, unit="m")).strftime("%Y-%m-%d %H:%M:%S"),
        "promised_minutes": promised,
        "delivery_minutes": delivery,
        "rating": rating,
        "order_value": value,
        "delivery_fee": delivery_fee,
        "discount_amount": discount,
        "payment_method": rng.choice(["UPI", "Card", "Cash", "Wallet"], size=n, p=[0.55, 0.25, 0.12, 0.08]),
        "order_status": status,
        "distance_km": distance,
        "items_count": items,
        "delay_cause": cause,
    })

    # Cancelled orders have no delivery, no rating and no cause of delay.
    c = orders["order_status"] == "Cancelled"
    orders.loc[c, "delivered_ts"] = ""
    orders.loc[c, "delivery_minutes"] = np.nan
    orders.loc[c, "rating"] = np.nan
    orders.loc[c, "delay_cause"] = "CANCELLED"

    # ~11% missing ratings on delivered orders (test case: missing ratings).
    delivered = orders.index[~c]
    missing = rng.choice(delivered, size=550, replace=False)
    orders.loc[missing, "rating"] = np.nan

    # Ratings outside 1-5.
    bad_rating = rng.choice(delivered, size=15, replace=False)
    orders.loc[bad_rating, "rating"] = rng.choice([0, 6, 7], size=15)

    # Bad amounts.
    zero_value = rng.choice(n, size=40, replace=False)
    orders.loc[zero_value, "order_value"] = rng.choice([0, -199.0, -59.5], size=40)
    neg_fee = rng.choice(n, size=25, replace=False)
    orders.loc[neg_fee, "delivery_fee"] = -np.round(rng.uniform(5, 40, size=25), 2)

    # Bad timestamps and delivered-before-ordered rows.
    bad_ts = rng.choice(n, size=20, replace=False)
    orders.loc[bad_ts, "order_ts"] = rng.choice(
        ["2025-02-30 24:15:00", "not-a-date", "2025-13-05 10:00:00", "15/03/2025 19:30"], size=20)
    backwards = rng.choice(n, size=10, replace=False)
    for i in backwards:
        if orders.at[i, "delivered_ts"]:
            ts = pd.Timestamp(orders.at[i, "order_ts"])
            orders.at[i, "delivered_ts"] = (ts - pd.Timedelta(minutes=30)).strftime("%Y-%m-%d %H:%M:%S")

    # Recorded minutes that do not match the timestamps.
    mismatch = rng.choice(n, size=25, replace=False)
    orders.loc[mismatch, "delivery_minutes"] = orders.loc[mismatch, "delivery_minutes"] + 25

    # Unknown restaurants and bad item counts.
    unknown = rng.choice(n, size=10, replace=False)
    orders.loc[unknown, "restaurant_id"] = rng.choice(["R00", "R99"], size=10)
    bad_items = rng.choice(n, size=12, replace=False)
    orders.loc[bad_items, "items_count"] = rng.choice([0, -1], size=12)

    # Duplicate orders: 120 exact copies and 25 conflicting copies.
    exact = orders.sample(n=120, random_state=SEED)
    conflict = orders.sample(n=25, random_state=SEED + 1).copy()
    conflict["order_value"] = (conflict["order_value"] * 0.9).round(2)

    out = pd.concat([orders, exact, conflict], ignore_index=True)
    return out.sample(frac=1, random_state=SEED).reset_index(drop=True)


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)

    restaurants = build_restaurants(rng)
    customers = build_customers(rng)
    orders = build_orders(rng, restaurants, customers)

    restaurants.to_csv(RAW_DIR / "raw_restaurants.csv", index=False)
    customers.to_csv(RAW_DIR / "raw_customers.csv", index=False)
    orders.to_csv(RAW_DIR / "raw_orders.csv", index=False)

    print(f"raw_restaurants.csv  {len(restaurants):>5} rows")
    print(f"raw_customers.csv    {len(customers):>5} rows")
    print(f"raw_orders.csv       {len(orders):>5} rows (5,000 real orders + defects + duplicates)")


if __name__ == "__main__":
    main()
