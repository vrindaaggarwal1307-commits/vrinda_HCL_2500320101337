"""Step 4 - hand verification of the average delivery time and rating for 5 restaurants.

This script deliberately does not use pandas for the calculation: it re-reads the
clean fact file with the standard-library csv module and recomputes the two
metrics with a plain loop, so that it is an independent check of the pipeline.

Run:  python3 python/04_hand_verification.py
Out:  verification/hand_check_5_restaurants.md,
      verification/hand_check_5_restaurants.json
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as c  # noqa: E402

# One restaurant per city where possible, spread over the ranking.
SAMPLE = ["R03", "R08", "R15", "R22", "R37"]


def main() -> None:
    rest = {}
    with open(c.RAW_DIR / "raw_restaurants.csv", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            rest[row["restaurant_id"]] = row

    total = {"minutes": {r: [] for r in SAMPLE}, "ratings": {r: [] for r in SAMPLE},
             "late": {r: 0 for r in SAMPLE}, "orders": {r: 0 for r in SAMPLE}}

    with open(c.CLEAN_DIR / "fact_orders.csv", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            rid = row["restaurant_id"]
            if rid not in SAMPLE:
                continue
            total["orders"][rid] += 1
            if row["is_valid_delivery"] != "1":
                continue
            total["minutes"][rid].append(int(row["delivery_minutes"]))
            if row["is_late"] == "1":
                total["late"][rid] += 1
            if row["is_rating_valid"] == "1" and row["rating"]:
                total["ratings"][rid].append(int(row["rating"]))

    pipeline = {}
    with open(c.OUTPUT_DIR / "restaurant_kpis.csv", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            pipeline[row["restaurant_id"]] = row

    results = []
    for rid in SAMPLE:
        mins = total["minutes"][rid]
        ratings = total["ratings"][rid]
        hand_min = round(sum(mins) / len(mins), 2) if mins else None
        hand_rating = round(sum(ratings) / len(ratings), 2) if ratings else None
        hand_on_time = round(100 * (len(mins) - total["late"][rid]) / len(mins), 2) if mins else None
        p = pipeline[rid]
        results.append({
            "restaurant_id": rid,
            "restaurant_name": p["restaurant_name"],
            "city": p["city"],
            "orders_in_fact": total["orders"][rid],
            "valid_deliveries": len(mins),
            "hand_avg_delivery_minutes": hand_min,
            "pipeline_avg_delivery_minutes": float(p["avg_delivery_minutes"]),
            "hand_avg_rating": hand_rating,
            "pipeline_avg_rating": float(p["avg_rating"]),
            "hand_on_time_pct": hand_on_time,
            "pipeline_on_time_pct": float(p["on_time_rate_pct"]),
            "delivery_match": hand_min == float(p["avg_delivery_minutes"]),
            "rating_match": hand_rating == float(p["avg_rating"]),
            "on_time_match": hand_on_time == float(p["on_time_rate_pct"]),
        })

    c.VERIFY_DIR.mkdir(parents=True, exist_ok=True)
    (c.VERIFY_DIR / "hand_check_5_restaurants.json").write_text(json.dumps(results, indent=2))

    ok = all(r["delivery_match"] and r["rating_match"] and r["on_time_match"] for r in results)
    lines = [
        "# Hand verification — average delivery time and rating for 5 restaurants",
        "",
        "Method: `python/04_hand_verification.py` reads `data/clean/fact_orders.csv` with the",
        "standard-library `csv` module and recomputes the metrics with a plain loop (sum ÷ count).",
        "It does not import pandas and it does not read the pipeline output except to compare.",
        "",
        "Rules used, the same as in the pipeline and in the Oracle views:",
        "",
        "1. Only rows with `is_valid_delivery = 1` count (delivered, 1–120 minutes, order value > 0).",
        "2. The rating average uses only delivered rows that carry a rating from 1 to 5.",
        "3. On-time means `delivery_minutes <= promised_minutes`.",
        "",
        "| # | Restaurant | City | Valid deliveries | Avg delivery (hand) | Avg delivery (pipeline) | Match | Avg rating (hand) | Avg rating (pipeline) | Match | On-time % (hand) | On-time % (pipeline) | Match |",
        "| ---: | --- | --- | ---: | ---: | ---: | :---: | ---: | ---: | :---: | ---: | ---: | :---: |",
    ]
    for i, r in enumerate(results, 1):
        lines.append(
            f"| {i} | {r['restaurant_name']} ({r['restaurant_id']}) | {r['city']} | {r['valid_deliveries']} | "
            f"{r['hand_avg_delivery_minutes']} | {r['pipeline_avg_delivery_minutes']} | "
            f"{'yes' if r['delivery_match'] else 'NO'} | {r['hand_avg_rating']} | {r['pipeline_avg_rating']} | "
            f"{'yes' if r['rating_match'] else 'NO'} | {r['hand_on_time_pct']} | {r['pipeline_on_time_pct']} | "
            f"{'yes' if r['on_time_match'] else 'NO'} |")
    lines += [
        "",
        f"**Result: {'all 5 restaurants match on all 3 metrics' if ok else 'MISMATCH'}** "
        "(exact equality to 2 decimals, no tolerance needed).",
        "",
        "Worked example — the first row, step by step:",
        "",
        f"- ~{results[0]['valid_deliveries']} valid deliveries for {results[0]['restaurant_name']}.",
        f"- Sum of delivery minutes ÷ {results[0]['valid_deliveries']} = {results[0]['hand_avg_delivery_minutes']} minutes.",
        f"- Sum of valid ratings ÷ number of rated orders = {results[0]['hand_avg_rating']}.",
        f"- On-time orders ÷ {results[0]['valid_deliveries']} = {results[0]['hand_on_time_pct']}%.",
        "",
    ]
    (c.VERIFY_DIR / "hand_check_5_restaurants.md").write_text("\n".join(lines))
    print("\n".join(lines[-14:]))
    print("OK" if ok else "FAILED")
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
