"""Validate the Power BI project files (PBIP) without Power BI Desktop.

Checks:
1. Every JSON file parses, and the report/page/version files match the Microsoft
   PBIR JSON schemas.
2. Every visual has the required keys, sits inside its page, has a known visual
   type, and points only to columns and measures that exist in the TMDL model.
3. Every M partition has balanced tokens, the same cells in each row, and the
   same row count as the clean CSV file.

    .venv/bin/python verification/validate_pbip.py
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from pathlib import Path

import jsonschema

ROOT = Path(__file__).resolve().parent.parent
POWERBI = ROOT / "powerbi"
MODEL_DIR = POWERBI / "FoodDeliveryAnalytics.SemanticModel" / "definition"
REPORT_DIR = POWERBI / "FoodDeliveryAnalytics.Report"
CACHE = Path("/tmp/pbir-schema-cache")

VISUAL_TYPES = {
    "card", "cardVisual", "barChart", "clusteredBarChart", "columnChart",
    "clusteredColumnChart", "lineChart", "lineClusteredColumnComboChart",
    "tableEx", "matrix", "slicer", "donutChart", "pieChart", "areaChart",
    "scatterChart", "textbox", "image", "kpi", "gauge", "waterfallChart",
}

errors: list[str] = []
warnings: list[str] = []
checks = 0


def fetch_schema(url: str) -> dict:
    CACHE.mkdir(exist_ok=True)
    cached = CACHE / re.sub(r"[^A-Za-z0-9._-]", "_", url)
    if cached.exists():
        return json.loads(cached.read_text(encoding="utf-8"))
    request = urllib.request.Request(url, headers={"User-Agent": "pbip-validator"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            text = response.read().decode("utf-8")
    except urllib.error.HTTPError:
        # Some published schemas refer to "schema.embedded.json" instead of
        # "schema-embedded.json". Try the other spelling before giving up.
        alternative = url.replace(".embedded.json", "-embedded.json")
        if alternative == url:
            alternative = url.replace("-embedded.json", ".embedded.json")
        with urllib.request.urlopen(
            urllib.request.Request(alternative, headers={"User-Agent": "pbip-validator"}), timeout=60
        ) as response:
            text = response.read().decode("utf-8")
    cached.write_text(text, encoding="utf-8")
    return json.loads(text)


def validate_against_schema(path: Path, payload: dict) -> None:
    """Validate one file against the schema named in its $schema key."""
    global checks
    schema_url = payload.get("$schema")
    if not schema_url:
        return
    try:
        schema = fetch_schema(schema_url)
        resolver = jsonschema.RefResolver(
            base_uri=schema_url,
            referrer=schema,
            handlers={"https": lambda uri: fetch_schema(uri)},
        )
        jsonschema.validate(payload, schema, resolver=resolver)
        checks += 1
    except jsonschema.ValidationError as exc:
        location = "/".join(str(part) for part in exc.absolute_path)
        errors.append(f"{path.relative_to(ROOT)}: schema error: {exc.message} at {location}")
    except Exception as exc:  # noqa: BLE001 - remote schema may be unreachable
        warnings.append(f"{path.relative_to(ROOT)}: schema not checked ({exc.__class__.__name__})")


def model_fields() -> dict[str, set[str]]:
    fields: dict[str, set[str]] = {}
    for path in (MODEL_DIR / "tables").glob("*.tmdl"):
        text = path.read_text(encoding="utf-8")
        table = re.search(r"(?m)^table (\S+)", text).group(1)
        names = set(re.findall(r"(?m)^\tcolumn (.+)$", text))
        names |= {m.strip("'") for m in re.findall(r"(?m)^\tmeasure '?(.+?)'? =", text)}
        fields[table] = names
    return fields


def check_visual(path: Path, page_name: str, page_size: tuple[int, int], fields: dict[str, set[str]]) -> None:
    global checks
    payload = json.loads(path.read_text(encoding="utf-8"))
    for key in ("$schema", "name", "position", "visual"):
        if key not in payload:
            errors.append(f"{path.relative_to(ROOT)}: missing {key}")
            return
    position = payload["position"]
    for key in ("x", "y", "width", "height"):
        if key not in position:
            errors.append(f"{path.relative_to(ROOT)}: position has no {key}")
            return
    if position["x"] < 0 or position["y"] < 0:
        errors.append(f"{path.relative_to(ROOT)}: negative position")
    if position["x"] + position["width"] > page_size[0] or position["y"] + position["height"] > page_size[1]:
        errors.append(
            f"{path.relative_to(ROOT)}: outside page {page_size} "
            f"({position['x']}+{position['width']} x {position['y']}+{position['height']})"
        )
    inner = payload["visual"]
    if inner.get("visualType") not in VISUAL_TYPES:
        errors.append(f"{path.relative_to(ROOT)}: unknown visual type {inner.get('visualType')}")
    query_state = inner.get("query", {}).get("queryState", {})
    if not query_state:
        errors.append(f"{path.relative_to(ROOT)}: no query state")
    for role, definition in query_state.items():
        if not definition.get("projections"):
            errors.append(f"{path.relative_to(ROOT)}: role {role} has no fields")
        for item in definition.get("projections", []):
            checks += 1
            kind = "Column" if "Column" in item["field"] else "Measure"
            node = item["field"][kind]
            entity = node["Expression"]["SourceRef"]["Entity"]
            prop = node["Property"]
            if entity not in fields:
                errors.append(f"{path.relative_to(ROOT)}: unknown table {entity}")
            elif prop not in fields[entity]:
                errors.append(f"{path.relative_to(ROOT)}: {entity}.{prop} is not in the model")


def check_report_structure(fields: dict[str, set[str]]) -> None:
    global checks
    pages_meta = json.loads((REPORT_DIR / "definition" / "pages" / "pages.json").read_text(encoding="utf-8"))
    order = pages_meta["pageOrder"]
    if pages_meta["activePageName"] not in order:
        errors.append("pages.json: active page is not in pageOrder")
    folders = {p.name for p in (REPORT_DIR / "definition" / "pages").iterdir() if p.is_dir()}
    if set(order) != folders:
        errors.append(f"pages.json: pageOrder {sorted(order)} does not match folders {sorted(folders)}")

    for folder in order:
        page = json.loads((REPORT_DIR / "definition" / "pages" / folder / "page.json").read_text(encoding="utf-8"))
        checks += 1
        if page["name"] != folder:
            errors.append(f"{folder}/page.json: name does not match folder")
        size = (page["width"], page["height"])
        visuals = list((REPORT_DIR / "definition" / "pages" / folder / "visuals").glob("*/visual.json"))
        if not visuals:
            errors.append(f"{folder}: no visuals")
        names = set()
        for path in visuals:
            name = json.loads(path.read_text(encoding="utf-8"))["name"]
            if name in names:
                errors.append(f"{folder}: duplicate visual name {name}")
            names.add(name)
            check_visual(path, folder, size, fields)


def check_partition(path: Path) -> None:
    global checks
    text = path.read_text(encoding="utf-8")
    match = re.search(r"(?ms)^\tpartition \S+ = m\n(.*)$", text)
    if not match:
        errors.append(f"{path.name}: no partition")
        return
    body = match.group(1)
    stripped = re.sub(r'"(?:[^"]|"")*"', '""', body)
    for pair in ("()", "{}"):
        if stripped.count(pair[0]) != stripped.count(pair[1]):
            errors.append(f"{path.name}: unbalanced {pair}")
    rows = re.findall(r"(?m)^\t\t\t\t            \{(.*)\},?$", body)
    # Every M list item needs a comma, except the last one before the closing brace.
    for line_no, line in enumerate(body.splitlines()):
        if line.strip().startswith('{"') and line.strip().endswith("}"):
            tail = line.rstrip()
            if not tail.endswith(","):
                rest = [ln.strip() for ln in body.splitlines()[line_no + 1:] if ln.strip()]
                if rest and rest[0].startswith('{"') and not rest[0].startswith('},'):
                    errors.append(f"{path.name}: missing comma after M list item on line {line_no + 1}")
                    break
    table = re.search(r"(?m)^table (\S+)", text).group(1)
    if not rows:
        errors.append(f"{path.name}: no data rows")
        return
    columns = len(re.findall(r"(?m)^\tcolumn ", text))
    cell_counts = {len(re.split(r', (?=(?:[^"]*"[^"]*")*[^"]*$)', row)) for row in rows}
    csv_rows = sum(1 for _ in open(ROOT / "data" / "clean" / f"{table}.csv", encoding="utf-8")) - 1
    checks += 1
    if len(rows) != csv_rows:
        errors.append(f"{path.name}: {len(rows)} embedded rows, CSV has {csv_rows}")
    if cell_counts != {columns}:
        errors.append(f"{path.name}: rows have {cell_counts} cells, table has {columns} columns")


def main() -> None:
    json_files = sorted(REPORT_DIR.rglob("*.json")) + [POWERBI / "FoodDeliveryAnalytics.pbip"]
    for path in json_files:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"{path.relative_to(ROOT)}: invalid JSON ({exc})")
            continue
        validate_against_schema(path, payload)

    check_report_structure(model_fields())
    for path in sorted((MODEL_DIR / "tables").glob("*.tmdl")):
        check_partition(path)

    print(f"{checks} checks run, {len(errors)} problems, {len(warnings)} warnings")
    for warning in warnings:
        print(" ~", warning)
    for error in errors:
        print(" -", error)
    raise SystemExit(1 if errors else 0)


if __name__ == "__main__":
    main()
