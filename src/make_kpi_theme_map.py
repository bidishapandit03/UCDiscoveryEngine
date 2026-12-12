"""Build the reviewed-theme to KPI-leaf map for manual completion."""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
THEMES_PATH = ROOT / "data" / "extracted" / "themes.json"
THEME_REVIEW_PATH = ROOT / "data" / "extracted" / "themes" / "theme_review.csv"
OPPORTUNITY_AREA_PATHS = (
    ROOT / "data" / "extracted" / "analysis" / "opportunity_areas.csv",
    ROOT / "data" / "extracted" / "opportunity_areas.csv",
)
OUTPUT_PATH = ROOT / "data" / "extracted" / "kpi_tree_theme_map.csv"

LEAF_BY_THEME_NAME = {
    "human customer support access and issue resolution": "B6",
    "unable to contact customer support": "B6",
    "poor customer support and general service dissatisfaction": "B6",
    "reliable service and after-sales support": "B6",
    "local service coverage and provider availability": "C1",
    "service or location not available": "C1",
    "unavailable time slots and booking issues": "C2",
    "missing specific cleaning and service options": "C3",
    "service scope, workmanship and missing materials": "C4",
    "transparent and reasonable pricing": "C5",
    "excessive and unreasonable service charges": "C6",
    "last-minute booking cancellations by professionals": "D1",
    "service non-arrival, unavailable slots and poor communication": "D2",
    "timely arrival and schedule updates": "D2",
    "improve communication and scheduling control": "D2",
    "expectations for thorough technical service": "D3",
    "cleaning quality and post-service cleanup": "D3",
    "failed repairs, recurring faults and poor repair quality": "D3",
    "appliance damage and broken parts": "D3",
    "refunds and cancellations processing issues": "D4",
    "demanding refunds and financial resolution": "D4",
    "financial loss and unprofessional behavior": "D4",
    "excellent and professional service quality": "positive",
}

NEED_TRIGGER_OVERRIDES = {
    "Booking Errors and Service Delays": (
        "none",
        "complaint or competitor mention, not a trigger",
    ),
    "Purchasing Native RO and services": (
        "none",
        "complaint or competitor mention, not a trigger",
    ),
}

FIELDNAMES = [
    "theme_id",
    "field",
    "theme_name",
    "size",
    "used_in_areas",
    "leaf_id",
    "prefilled",
    "note",
]


def load_themes(path: Path) -> list[dict[str, Any]]:
    """Load the final reviewed theme clusters."""
    return json.loads(path.read_text(encoding="utf-8"))["clusters"]


def load_opportunity_usage(path: Path) -> dict[str, list[str]]:
    """Map each theme id to the opportunity-area ids that reference it."""
    usage: dict[str, list[str]] = defaultdict(list)
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            area_id = (row.get("area_id") or "").strip()
            if not area_id:
                continue
            for raw_theme_id in (row.get("theme_ids") or "").split(";"):
                theme_id = raw_theme_id.strip()
                if theme_id and area_id not in usage[theme_id]:
                    usage[theme_id].append(area_id)
    return dict(usage)


def first_existing_path(paths: tuple[Path, ...]) -> Path:
    """Return the first path that exists or raise a helpful error."""
    for path in paths:
        if path.exists():
            return path
    joined = ", ".join(str(path) for path in paths)
    raise FileNotFoundError(f"Could not find opportunity areas CSV in: {joined}")


def load_review_verdicts(path: Path) -> dict[str, str]:
    """Load optional manual review verdicts keyed by field:cluster."""
    if not path.exists():
        return {}
    verdicts: dict[str, str] = {}
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            verdict = (row.get("verdict") or "").strip().lower()
            if verdict:
                verdicts[f"{row['field']}:{row['cluster']}"] = verdict
    return verdicts


def theme_id_for(theme: dict[str, Any]) -> str:
    """Return the stable field:cluster identifier for a theme."""
    return f"{theme['field']}:{theme['cluster']}"


def theme_name_for(theme: dict[str, Any]) -> str:
    """Prefer the manual name, falling back to the generated name."""
    return (theme.get("my_name") or "").strip() or (
        theme.get("gemini_name") or ""
    ).strip()


def verdict_for(theme: dict[str, Any], review_verdicts: dict[str, str]) -> str:
    """Read a review verdict from the theme or the optional review CSV."""
    for key in ("review_verdict", "verdict"):
        verdict = str(theme.get(key) or "").strip().lower()
        if verdict:
            return verdict
    return review_verdicts.get(theme_id_for(theme), "")


def assign_leaf(field: str, theme_name: str) -> tuple[str, bool, str]:
    """Assign a pre-filled leaf id, or leave the row blank for manual review."""
    if field == "need_trigger":
        override = NEED_TRIGGER_OVERRIDES.get(theme_name)
        if override:
            leaf_id, note = override
            return leaf_id, True, note
        return "context", True, ""

    leaf_id = LEAF_BY_THEME_NAME.get(theme_name.casefold())
    if leaf_id:
        return leaf_id, True, ""
    return "", False, ""


def build_rows(
    themes: list[dict[str, Any]],
    usage: dict[str, list[str]],
    review_verdicts: dict[str, str],
) -> list[dict[str, Any]]:
    """Build output rows for every final theme that was not dropped."""
    rows: list[dict[str, Any]] = []
    for theme in themes:
        if verdict_for(theme, review_verdicts) == "drop":
            continue
        theme_id = theme_id_for(theme)
        theme_name = theme_name_for(theme)
        leaf_id, prefilled, note = assign_leaf(theme["field"], theme_name)
        rows.append(
            {
                "theme_id": theme_id,
                "field": theme["field"],
                "theme_name": theme_name,
                "size": theme["size"],
                "used_in_areas": ";".join(usage.get(theme_id, [])),
                "leaf_id": leaf_id,
                "prefilled": "true" if prefilled else "false",
                "note": note,
            }
        )
    return rows


def write_rows(rows: list[dict[str, Any]], path: Path) -> None:
    """Write the KPI theme map CSV."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)


def print_summary(rows: list[dict[str, Any]]) -> None:
    """Print pre-filled count and the themes still needing a leaf."""
    prefilled = [row for row in rows if row["prefilled"] == "true"]
    blank = [row for row in rows if row["prefilled"] == "false"]
    print(f"Pre-filled {len(prefilled)} of {len(rows)} themes.")
    print(f"Left blank: {len(blank)}")
    for row in blank:
        print(
            f"- {row['theme_id']} | {row['theme_name']} | "
            f"{row['field']} | size={row['size']}"
        )


def main() -> None:
    """Load inputs, build the KPI theme map, and write the CSV."""
    themes = load_themes(THEMES_PATH)
    opportunity_path = first_existing_path(OPPORTUNITY_AREA_PATHS)
    usage = load_opportunity_usage(opportunity_path)
    review_verdicts = load_review_verdicts(THEME_REVIEW_PATH)
    rows = build_rows(themes, usage, review_verdicts)
    write_rows(rows, OUTPUT_PATH)
    print(f"Wrote {len(rows)} rows to {OUTPUT_PATH.relative_to(ROOT)}")
    print_summary(rows)


if __name__ == "__main__":
    main()
