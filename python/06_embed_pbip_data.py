"""Embed the clean CSV data inside the Power BI semantic model (TMDL).

The Power BI project must open on any computer without a folder setting, so each
table partition carries its rows as an M `Table.FromRows` literal. Run this after
`02_clean_food_delivery.py` if the data changes.

    .venv/bin/python python/06_embed_pbip_data.py
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
MODEL_DIR = ROOT / "powerbi" / "FoodDeliveryAnalytics.SemanticModel" / "definition"
TABLE_DIR = MODEL_DIR / "tables"
CLEAN_DIR = ROOT / "data" / "clean"

TABLES = ["fact_orders", "dim_restaurant", "dim_customer", "dim_date", "dim_delay_cause"]

M_TYPE = {
    "string": "type text",
    "int64": "Int64.Type",
    "double": "type number",
    "dateTime": "type datetime",
    "date": "type date",
}


def parse_columns(tmdl: str) -> list[tuple[str, str]]:
    """Return (column name, M type) in model order, read from the TMDL column blocks."""
    columns: list[tuple[str, str]] = []
    blocks = re.split(r"(?m)^\tcolumn ", tmdl)[1:]
    for block in blocks:
        name = block.split("\n", 1)[0].strip()
        data_type = re.search(r"(?m)^\t\tdataType: (\w+)", block)
        if not data_type:
            raise ValueError(f"column without dataType: {name}")
        m_type = M_TYPE[data_type.group(1)]
        # A datetime column displayed as a plain date is a date column.
        if m_type == "type datetime" and re.search(
            r"(?m)^\t\tformatString: yyyy-mm-dd$", block
        ):
            m_type = "type date"
        columns.append((name, m_type))
    return columns


def m_value(value, m_type: str) -> str:
    """Format one cell as an M literal."""
    if value is None or (isinstance(value, float) and pd.isna(value)) or value != value:
        return "null"
    if m_type == "type text":
        text = str(value)
        if "#" in text:
            # M escapes #( inside text literals; split it out safely.
            raise ValueError(f"text value with # is not supported: {text!r}")
        return '"' + text.replace('"', '""') + '"'
    if m_type == "Int64.Type":
        return str(int(float(value)))
    if m_type == "type number":
        return repr(round(float(value), 6))
    if m_type == "type date":
        ts = pd.Timestamp(value)
        return f"#date({ts.year},{ts.month},{ts.day})"
    if m_type == "type datetime":
        ts = pd.Timestamp(value)
        return (
            f"#datetime({ts.year},{ts.month},{ts.day},"
            f"{ts.hour},{ts.minute},{ts.second})"
        )
    raise ValueError(f"unknown M type {m_type}")


def build_partition(table: str, columns: list[tuple[str, str]]) -> str:
    df = pd.read_csv(CLEAN_DIR / f"{table}.csv", dtype=str, keep_default_na=False, na_values=[""])
    missing = [name for name, _ in columns if name not in df.columns]
    if missing:
        raise ValueError(f"{table}: CSV is missing columns {missing}")

    rows = []
    for record in df[list(df.columns)].to_dict("records"):
        cells = ", ".join(m_value(record[name], m_type) for name, m_type in columns)
        # M list items need a comma after every item except the last one.
        rows.append("\t\t\t\t            {" + cells + "},")

    headers = ", ".join('"' + name + '"' for name, _ in columns)
    types = ", ".join('{"' + name + '", ' + m_type + "}" for name, m_type in columns)

    lines = [
        f"\tpartition {table} = m",
        "\t\tmode: import",
        "\t\tsource =",
        "\t\t\t\tlet",
        "\t\t\t\t    Source = Table.FromRows(",
        "\t\t\t\t        {",
        *rows[:-1],
        rows[-1].removesuffix(","),
        "\t\t\t\t        },",
        f"\t\t\t\t        {{{headers}}}",
        "\t\t\t\t    ),",
        f"\t\t\t\t    Typed = Table.TransformColumnTypes(Source, {{{types}}})",
        "\t\t\t\tin",
        "\t\t\t\t    Typed",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    total_rows = 0
    for table in TABLES:
        path = TABLE_DIR / f"{table}.tmdl"
        tmdl = path.read_text(encoding="utf-8")
        columns = parse_columns(tmdl)
        head, sep, _ = tmdl.partition("\n\tpartition ")
        if not sep:
            raise ValueError(f"{table}: no partition found")
        partition = build_partition(table, columns)
        path.write_text(head.rstrip("\n") + "\n\n" + partition, encoding="utf-8")
        total_rows += sum(1 for _ in open(CLEAN_DIR / f"{table}.csv", encoding="utf-8")) - 1
        print(f"embedded {table}: {len(columns)} columns")

    # The folder parameter is no longer used.
    expressions = MODEL_DIR / "expressions.tmdl"
    if expressions.exists():
        expressions.unlink()

    model_path = MODEL_DIR / "model.tmdl"
    model = model_path.read_text(encoding="utf-8")
    model = re.sub(r'(?m)^annotation PBI_QueryOrder = .*$',
                   'annotation PBI_QueryOrder = ["fact_orders","dim_restaurant","dim_customer","dim_date","dim_delay_cause"]',
                   model)
    model = "\n".join(line for line in model.splitlines() if line.strip() != "ref expression DataFolder") + "\n"
    model_path.write_text(model, encoding="utf-8")
    print(f"removed DataFolder parameter; rows embedded: {total_rows:,}")


if __name__ == "__main__":
    main()
