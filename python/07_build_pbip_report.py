"""Build the Power BI report pages of the PBIP project.

Power BI Desktop stores a report as JSON files (PBIR format). This script writes
them, so the `.pbip` opens with 5 finished pages instead of an empty report.

    .venv/bin/python python/07_build_pbip_report.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POWERBI = ROOT / "powerbi"
MODEL_DIR = POWERBI / "FoodDeliveryAnalytics.SemanticModel" / "definition"
REPORT_DIR = POWERBI / "FoodDeliveryAnalytics.Report"
DEF_DIR = REPORT_DIR / "definition"

SCHEMA_PAGE = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/1.3.0/schema.json"
SCHEMA_VISUAL = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.7.0/schema.json"
SCHEMA_PAGES = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.0.0/schema.json"
SCHEMA_REPORT = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/1.2.0/schema.json"
SCHEMA_VERSION = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/versionMetadata/1.0.0/schema.json"


# --------------------------------------------------------------------------
# field helpers
# --------------------------------------------------------------------------
def col(entity: str, prop: str) -> dict:
    return {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def meas(entity: str, prop: str) -> dict:
    return {"Measure": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def proj(field: dict, active: bool = False) -> dict:
    ref = field["Column"]["Property"] if "Column" in field else field["Measure"]["Property"]
    entity = (field["Column"] if "Column" in field else field["Measure"])["Expression"]["SourceRef"]["Entity"]
    item = {"field": field, "queryRef": f"{entity}.{ref}", "nativeQueryRef": ref}
    if active:
        item["active"] = True
    return item


def state(**roles: list[dict]) -> dict:
    return {name: {"projections": items} for name, items in roles.items()}


# --------------------------------------------------------------------------
# visual helpers
# --------------------------------------------------------------------------
_z = [0]


def visual(
    name: str,
    vtype: str,
    x: int,
    y: int,
    w: int,
    h: int,
    query_state: dict,
    title: str | None = None,
    sort_field: dict | None = None,
    sort_dir: str = "Descending",
) -> dict:
    _z[0] += 1
    inner: dict = {
        "visualType": vtype,
        "query": {"queryState": query_state},
        "drillFilterOtherVisuals": True,
    }
    if sort_field is not None:
        inner["query"]["sortDefinition"] = {
            "sort": [{"field": sort_field, "direction": sort_dir}],
            "isDefaultSort": True,
        }
    if title:
        inner["visualContainerObjects"] = {
            "title": [{"properties": {"text": {"expr": {"Literal": {"Value": "'" + title + "'"}}}}}]
        }
    return {
        "$schema": SCHEMA_VISUAL,
        "name": name,
        "position": {"x": x, "y": y, "z": _z[0] * 1000, "width": w, "height": h, "tabOrder": _z[0] * 1000},
        "visual": inner,
    }


def card(name: str, x: int, y: int, w: int, h: int, title: str, measure: str, entity: str = "fact_orders") -> dict:
    return visual(name, "card", x, y, w, h, state(Values=[proj(meas(entity, measure))]), title)


def bar(
    name: str, x: int, y: int, w: int, h: int, title: str,
    category: tuple[str, str], values: tuple[str, str],
    vtype: str = "barChart", sort_by_value: bool = True,
) -> dict:
    sort_field = meas(values[0], values[1]) if sort_by_value else None
    return visual(
        name, vtype, x, y, w, h,
        state(Category=[proj(col(*category), active=True)], Y=[proj(meas(*values))]),
        title, sort_field,
    )


def line(
    name: str, x: int, y: int, w: int, h: int, title: str,
    category: tuple[str, str], measures: list[tuple[str, str]],
) -> dict:
    return visual(
        name, "lineChart", x, y, w, h,
        state(Category=[proj(col(*category), active=True)], Y=[proj(meas(*m)) for m in measures]),
        title,
    )


def table(
    name: str, x: int, y: int, w: int, h: int, title: str,
    fields: list[tuple[str, str, bool]],
) -> dict:
    items = [proj(meas(e, p) if is_measure else col(e, p)) for e, p, is_measure in fields]
    return visual(name, "tableEx", x, y, w, h, state(Values=items), title)


def slicer(name: str, x: int, y: int, w: int, h: int, title: str, entity: str, field: str) -> dict:
    return visual(name, "slicer", x, y, w, h, state(Values=[proj(col(entity, field), active=True)]), title)


def donut(name: str, x: int, y: int, w: int, h: int, title: str,
          category: tuple[str, str], values: tuple[str, str]) -> dict:
    return visual(
        name, "donutChart", x, y, w, h,
        state(Category=[proj(col(*category), active=True)], Y=[proj(meas(*values))]),
        title,
    )


# --------------------------------------------------------------------------
# pages
# --------------------------------------------------------------------------
def page_definition(folder: str, display: str) -> dict:
    return {
        "$schema": SCHEMA_PAGE,
        "name": folder,
        "displayName": display,
        "displayOption": "FitToPage",
        "height": 720,
        "width": 1280,
    }


def build_pages() -> dict[str, tuple[str, list[dict]]]:
    pages: dict[str, tuple[str, list[dict]]] = {}

    # ---- page 1: executive summary -------------------------------------
    v: list[dict] = []
    kpis = [
        ("Total Orders", "Total Orders"),
        ("Valid Deliveries", "Valid Deliveries"),
        ("Avg Delivery Minutes", "Avg Delivery Minutes"),
        ("On-Time Rate %", "On-Time Rate %"),
        ("Avg Rating", "Avg Rating"),
        ("GMV", "GMV"),
    ]
    for i, (title, measure) in enumerate(kpis):
        v.append(card(f"kpi_{i}_{re.sub(r'[^a-z0-9]', '', title.lower())}", 25 + i * 200, 20, 190, 96, title, measure))

    v.append(line("chart_orders_month", 20, 130, 820, 290, "Orders and delivery time by month",
                  ("dim_date", "year_month"), [("fact_orders", "Total Orders"), ("fact_orders", "Avg Delivery Minutes")]))
    v.append(bar("chart_city_delivery", 20, 430, 610, 270, "Average delivery minutes by city",
                 ("dim_restaurant", "city"), ("fact_orders", "Avg Delivery Minutes"), vtype="clusteredColumnChart"))
    v.append(bar("chart_delay_cause", 640, 430, 620, 270, "Late orders by delay cause",
                 ("dim_delay_cause", "cause_name"), ("fact_orders", "Late Orders")))
    v.append(slicer("slicer_city", 860, 130, 190, 140, "City", "dim_restaurant", "city"))
    v.append(slicer("slicer_cuisine", 1060, 130, 190, 140, "Cuisine", "dim_restaurant", "cuisine"))
    v.append(slicer("slicer_month", 860, 285, 190, 130, "Month", "dim_date", "year_month"))
    v.append(slicer("slicer_price", 1060, 285, 190, 130, "Price band", "dim_restaurant", "price_band"))
    pages["page_exec_summary"] = ("1. Executive summary", v)

    # ---- page 2: restaurant ranking ------------------------------------
    v = []
    v.append(bar("rank_rating", 20, 20, 600, 330, "Restaurants by average rating",
                 ("dim_restaurant", "restaurant_name"), ("fact_orders", "Avg Rating")))
    v.append(table("rank_table", 640, 20, 620, 330, "Restaurant scorecard", [
        ("dim_restaurant", "restaurant_name", False),
        ("dim_restaurant", "city", False),
        ("fact_orders", "Avg Rating", True),
        ("fact_orders", "Avg Delivery Minutes", True),
        ("fact_orders", "On-Time Rate %", True),
        ("fact_orders", "Service Score", True),
    ]))
    v.append(bar("rank_service", 20, 360, 600, 340, "Restaurants by service score",
                 ("dim_restaurant", "restaurant_name"), ("fact_orders", "Service Score")))
    v.append(table("rank_drill", 640, 360, 340, 340, "City, cuisine, restaurant drill-down", [
        ("dim_restaurant", "city", False),
        ("dim_restaurant", "cuisine", False),
        ("dim_restaurant", "restaurant_name", False),
        ("fact_orders", "Valid Deliveries", True),
    ]))
    v.append(slicer("rank_slicer_city", 990, 360, 130, 160, "City", "dim_restaurant", "city"))
    v.append(slicer("rank_slicer_cuisine", 1130, 360, 130, 160, "Cuisine", "dim_restaurant", "cuisine"))
    pages["page_restaurant_ranking"] = ("2. Restaurant ranking", v)

    # ---- page 3: delivery performance ----------------------------------
    v = []
    kpis = [
        ("Avg Delivery Minutes", "Avg Delivery Minutes"),
        ("Median Delivery Minutes", "Median Delivery Minutes"),
        ("P90 Delivery Minutes", "P90 Delivery Minutes"),
        ("Late Rate %", "Late Rate %"),
        ("Avg Extra Minutes When Late", "Avg Extra Minutes When Late"),
    ]
    for i, (title, measure) in enumerate(kpis):
        v.append(card(f"perf_kpi_{i}", 16 + i * 252, 20, 240, 96, title, measure))
    v.append(line("perf_month", 20, 130, 620, 300, "Delivery time and on-time rate by month",
                  ("dim_date", "year_month"), [("fact_orders", "Avg Delivery Minutes"), ("fact_orders", "On-Time Rate %")]))
    v.append(bar("perf_hour", 660, 130, 600, 300, "Average delivery minutes by order hour",
                 ("fact_orders", "order_hour"), ("fact_orders", "Avg Delivery Minutes"),
                 vtype="clusteredColumnChart", sort_by_value=False))
    v.append(bar("perf_weekday", 20, 440, 620, 260, "Average delivery minutes by weekday",
                 ("fact_orders", "order_weekday"), ("fact_orders", "Avg Delivery Minutes"),
                 vtype="clusteredColumnChart", sort_by_value=False))
    v.append(table("perf_table", 660, 440, 600, 260, "Slowest restaurants (P90)", [
        ("dim_restaurant", "restaurant_name", False),
        ("fact_orders", "Avg Delivery Minutes", True),
        ("fact_orders", "P90 Delivery Minutes", True),
        ("fact_orders", "Late Orders", True),
    ]))
    pages["page_delivery_performance"] = ("3. Delivery performance", v)

    # ---- page 4: delay analysis ----------------------------------------
    v = []
    v.append(bar("delay_bar", 20, 20, 620, 330, "Late orders by cause",
                 ("dim_delay_cause", "cause_name"), ("fact_orders", "Late Orders")))
    v.append(donut("delay_donut", 660, 20, 300, 330, "Share of delay causes",
                   ("dim_delay_cause", "cause_name"), ("fact_orders", "Late Orders")))
    v.append(slicer("delay_slicer_group", 980, 20, 280, 160, "Cause group", "dim_delay_cause", "cause_group"))
    v.append(card("delay_kpi_extra", 980, 200, 280, 150, "Avg extra minutes when late",
                  "Avg Extra Minutes When Late"))
    v.append(table("delay_table", 20, 360, 940, 340, "Delay cause summary", [
        ("dim_delay_cause", "cause_name", False),
        ("dim_delay_cause", "cause_group", False),
        ("fact_orders", "Late Orders", True),
        ("fact_orders", "Avg Extra Minutes When Late", True),
        ("fact_orders", "Late Rate %", True),
    ]))
    v.append(bar("delay_city", 980, 360, 280, 340, "Late orders by city",
                 ("dim_restaurant", "city"), ("fact_orders", "Late Orders")))
    pages["page_delay_analysis"] = ("4. Delay causes", v)

    # ---- page 5: data quality ------------------------------------------
    v = []
    kpis = [
        ("Total Orders", "Total Orders"),
        ("Cancelled Orders", "Cancelled Orders"),
        ("Cancellation Rate %", "Cancellation Rate %"),
        ("Rated Orders", "Rated Orders"),
        ("Rating Coverage %", "Rating Coverage %"),
        ("Very Long Deliveries", "Very Long Deliveries"),
    ]
    for i, (title, measure) in enumerate(kpis):
        v.append(card(f"dq_kpi_{i}", 25 + i * 200, 20, 190, 96, title, measure))
    v.append(table("dq_table", 20, 130, 620, 570, "Restaurant coverage check", [
        ("dim_restaurant", "restaurant_name", False),
        ("fact_orders", "Valid Deliveries", True),
        ("fact_orders", "Rated Orders", True),
        ("fact_orders", "Rating Coverage %", True),
    ]))
    v.append(bar("dq_long", 660, 130, 600, 570, "Very long deliveries by restaurant",
                 ("dim_restaurant", "restaurant_name"), ("fact_orders", "Very Long Deliveries")))
    pages["page_data_quality"] = ("5. Data quality check", v)

    return pages


# --------------------------------------------------------------------------
# writing
# --------------------------------------------------------------------------
def model_fields() -> dict[str, set[str]]:
    """Table name -> column and measure names, read from the TMDL model."""
    fields: dict[str, set[str]] = {}
    for path in (MODEL_DIR / "tables").glob("*.tmdl"):
        text = path.read_text(encoding="utf-8")
        table = re.search(r"(?m)^table (\S+)", text).group(1)
        names = set(re.findall(r"(?m)^\tcolumn (.+)$", text))
        names |= {m.strip("'") for m in re.findall(r"(?m)^\tmeasure '?(.+?)'? =", text)}
        fields[table] = names
    return fields


def check_visuals(pages: dict[str, tuple[str, list[dict]]], fields: dict[str, set[str]]) -> int:
    checked = 0
    for display, visuals in pages.values():
        for vis in visuals:
            query_state = vis["visual"]["query"]["queryState"]
            for role in query_state.values():
                for item in role["projections"]:
                    kind = "Column" if "Column" in item["field"] else "Measure"
                    node = item["field"][kind]
                    entity = node["Expression"]["SourceRef"]["Entity"]
                    prop = node["Property"]
                    if entity not in fields:
                        raise ValueError(f"{display}: unknown table {entity}")
                    if prop not in fields[entity]:
                        raise ValueError(f"{display}: {entity}.{prop} is not in the model")
                    checked += 1
    return checked


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    pages = build_pages()
    checked = check_visuals(pages, model_fields())

    if DEF_DIR.exists():
        for child in sorted(DEF_DIR.rglob("*"), reverse=True):
            child.unlink() if child.is_file() else child.rmdir()
        DEF_DIR.rmdir()

    write_json(DEF_DIR / "version.json", {"$schema": SCHEMA_VERSION, "version": "2.0.0"})
    write_json(DEF_DIR / "report.json", {
        "$schema": SCHEMA_REPORT,
        "themeCollection": {
            "baseTheme": {"name": "CY24SU10", "reportVersionAtImport": "5.61", "type": "SharedResources"},
            "customTheme": {"name": "theme.json", "reportVersionAtImport": "5.61", "type": "RegisteredResources"},
        },
        "layoutOptimization": "None",
        "resourcePackages": [{
            "name": "RegisteredResources",
            "type": "RegisteredResources",
            "items": [{"name": "theme.json", "path": "theme.json", "type": "CustomTheme"}],
        }],
        "settings": {
            "useStylableVisualContainerHeader": True,
            "defaultDrillFilterOtherVisuals": True,
            "allowChangeFilterTypes": True,
            "useEnhancedTooltips": True,
            "useDefaultAggregateDisplayName": True,
        },
        "slowDataSourceSettings": {
            "isCrossHighlightingDisabled": False,
            "isSlicerSelectionsButtonEnabled": False,
            "isFilterSelectionsButtonEnabled": False,
            "isFieldWellButtonEnabled": False,
            "isApplyAllButtonEnabled": False,
        },
    })
    write_json(DEF_DIR / "pages" / "pages.json", {
        "$schema": SCHEMA_PAGES,
        "pageOrder": list(pages),
        "activePageName": next(iter(pages)),
    })
    for folder, (display, visuals) in pages.items():
        write_json(DEF_DIR / "pages" / folder / "page.json", page_definition(folder, display))
        for vis in visuals:
            write_json(DEF_DIR / "pages" / folder / "visuals" / vis["name"] / "visual.json", vis)

    # A custom theme must sit in StaticResources/RegisteredResources; Desktop
    # ignores it anywhere else.
    resources = REPORT_DIR / "StaticResources" / "RegisteredResources"
    resources.mkdir(parents=True, exist_ok=True)
    (resources / "theme.json").write_text(
        (POWERBI / "theme.json").read_text(encoding="utf-8"), encoding="utf-8"
    )
    stray = REPORT_DIR / "theme.json"
    if stray.exists():
        stray.unlink()
    write_json(REPORT_DIR / "definition.pbir", {
        "version": "4.0",
        "datasetReference": {"byPath": {"path": "../FoodDeliveryAnalytics.SemanticModel"}},
    })
    write_json(REPORT_DIR / ".platform", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": "Report", "displayName": "FoodDeliveryAnalytics"},
        "config": {"version": "2.0", "logicalId": "a4c1e7b2-5d38-4f60-8c1e-2b7d9a0f3c55"},
    })
    write_json(POWERBI / "FoodDeliveryAnalytics.pbip", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0",
        "artifacts": [{"report": {"path": "FoodDeliveryAnalytics.Report"}}],
        "settings": {"enableAutoRecovery": True},
    })

    visuals = sum(len(v) for _, v in pages.values())
    print(f"report written: {len(pages)} pages, {visuals} visuals, {checked} field references checked")


if __name__ == "__main__":
    main()
