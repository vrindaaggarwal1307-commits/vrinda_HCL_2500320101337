"""Load the clean CSVs into an in-memory SQLite database and run
verification/sql_mirror.sql (the SQLite mirror of the Oracle queries).

This VM has no Oracle instance. The SQL side of the project is therefore
checked with the same logic in SQLite, so that the SQL results and the
Python results can be compared on identical data.

Run:  python3 verification/build_sql_mirror.py
Out:  verification/sql_results.json
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
RAW = ROOT / "data" / "raw"
OUT = ROOT / "verification"


def load_db() -> sqlite3.Connection:
    con = sqlite3.connect(":memory:")
    for name in ["dim_restaurant", "dim_customer", "dim_date", "dim_delay_cause", "fact_orders"]:
        df = pd.read_csv(CLEAN / f"{name}.csv")
        df.to_sql(name, con, index=False, if_exists="replace")
    # Raw staging: keep every value as text, exactly like the Oracle staging table.
    raw = pd.read_csv(RAW / "raw_orders.csv", dtype=str, keep_default_na=False)
    raw["rating"] = raw["rating"].replace("", None)
    raw = raw.rename(columns={"order_ts": "order_ts_txt", "delivered_ts": "delivered_ts_txt",
                              "delay_cause": "delay_cause"})
    raw.to_sql("stg_orders_raw", con, index=False, if_exists="replace")
    return con


def parse_queries(sql_text: str) -> dict[str, str]:
    blocks = re.split(r"-- name:\s*(\w+)", sql_text)
    queries: dict[str, str] = {}
    for i in range(1, len(blocks), 2):
        name, body = blocks[i], blocks[i + 1]
        body = body.split("-- name:")[0].strip().rstrip(";").strip()
        queries[name] = body
    return queries


def main() -> None:
    con = load_db()
    queries = parse_queries((OUT / "sql_mirror.sql").read_text())
    results = {}
    for name, sql in queries.items():
        df = pd.read_sql_query(sql, con)
        results[name] = df.to_dict("records")
        print(f"{name:<26} {len(df):>3} rows  {list(df.columns)[:4]}")
    OUT.mkdir(exist_ok=True)
    (OUT / "sql_results.json").write_text(json.dumps(results, indent=2, default=str))
    print(f"\nWrote {OUT / 'sql_results.json'}")


if __name__ == "__main__":
    sys.exit(main())
