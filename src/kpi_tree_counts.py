"""Count public items assigned to the KPI tree leaves and write report artifacts."""

from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
ITEMS_PATH = ROOT / "data" / "extracted" / "items.jsonl"
THEMES_PATH = ROOT / "data" / "extracted" / "themes.json"
THEME_DIR = ROOT / "data" / "extracted" / "themes"
MAP_PATH = ROOT / "data" / "extracted" / "kpi_tree_theme_map.csv"
JSON_OUTPUT_PATH = ROOT / "data" / "extracted" / "kpi_tree_counts.json"
MD_OUTPUT_PATH = ROOT / "evidence" / "kpi_tree_counts.md"

NODE_FIELDS = {
    "B": "alternative_used",
    "C": "unmet_need",
    "D": "reason_rebooked_or_not",
}
LEAF_ORDER = [
    "B1",
    "B2",
    "B3",
    "B4",
    "B6",
    "C1",
    "C2",
    "C3",
    "C4",
    "C5",
    "C6",
    "D1",
    "D2",
    "D3",
    "D4",
]
LOSS_LEAVES = set(LEAF_ORDER)
FIELD_LEAVES = {
    "B1": {"local_provider"},
    "B2": {"neighbour_family", "whatsapp_group"},
    "B3": {"other_app"},
    "B4": {"diy"},
}
FIELD_LEAF_NAMES = {
    "B1": "Local provider",
    "B2": "Neighbour, family or WhatsApp group",
    "B3": "Other app",
    "B4": "DIY",
    "B6": "Customer support",
    "C1": "Coverage / provider availability",
    "C2": "Unavailable time slots",
    "C3": "Missing service options",
    "C4": "Scope, workmanship or materials",
    "C5": "Pricing transparency",
    "C6": "Excessive charges",
    "D1": "Professional cancellation",
    "D2": "Non-arrival, delays or poor communication",
    "D3": "Work quality, failed repair or damage",
    "D4": "Refund or financial dispute",
}
TEXT_MATCH_FIELDS = (
    "category",
    "city",
    "need_trigger",
    "post_service_expectation",
    "alternative_used",
    "reason_rebooked_or_not",
    "unmet_need",
    "unmet_need_type",
    "evidence_quote",
)
MISSING_VALUES = {"", "not_mentioned", "none", "nan", "null", "na", "n/a"}
STAR_BANDS = ["1-2", "3", "4-5", "not_rated"]
SOURCE_TYPES = ["app_store", "play_store", "reddit", "youtube"]


def display(value: Any) -> str:
    """Return a compact string view of one value."""
    if value is None:
        return ""
    text = str(value).strip()
    return "" if text.casefold() == "nan" else text


def normalise_text(value: Any) -> str:
    """Return a comparable lowercase snake-case string."""
    text = display(value).casefold()
    return text.replace(" ", "_").replace("-", "_")


def is_present(value: Any) -> bool:
    """Return True when a field contains a labelled value."""
    return normalise_text(value) not in MISSING_VALUES


def pct(count: int, denominator: int) -> float:
    """Return a rounded percentage."""
    if not denominator:
        return 0.0
    return round(100.0 * int(count) / int(denominator), 1)


def star_band(value: Any) -> str:
    """Return the star band for one rating."""
    try:
        rating = int(value)
    except (TypeError, ValueError, OverflowError):
        return "not_rated"
    if 1 <= rating <= 2:
        return "1-2"
    if rating == 3:
        return "3"
    if 4 <= rating <= 5:
        return "4-5"
    return "not_rated"


def load_items(path: Path) -> list[dict[str, Any]]:
    """Load JSONL items, keeping the last row for each id."""
    items: dict[str, dict[str, Any]] = {}
    with path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            record = json.loads(line)
            if not isinstance(record, dict):
                raise RuntimeError(f"expected an object at {path}:{line_number}")
            item_id = display(record.get("id"))
            if item_id:
                items[item_id] = record
    return list(items.values())


def is_instahelp(item: dict[str, Any]) -> bool:
    """Return True when public text mentions InstaHelp."""
    text = " ".join(display(item.get(field)) for field in TEXT_MATCH_FIELDS)
    text = text.casefold()
    return "instahelp" in text or "insta help" in text


def filter_items(items: list[dict[str, Any]]) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    """Apply the booking and InstaHelp filters."""
    booking = [
        item
        for item in items
        if isinstance(item.get("is_about_service_booking"), bool)
        and item["is_about_service_booking"]
    ]
    kept = [item for item in booking if not is_instahelp(item)]
    filters = {
        "is_about_service_booking": True,
        "instahelp_exclusion_method": "text",
        "n_items_raw": len(items),
        "n_booking": len(booking),
        "n_after_filters": len(kept),
        "excluded_not_booking": len(items) - len(booking),
        "excluded_instahelp": len(booking) - len(kept),
    }
    return {display(item["id"]): item for item in kept}, filters


def load_themes(path: Path) -> dict[str, dict[str, Any]]:
    """Load the final theme records keyed by field:cluster."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    return {
        f"{theme['field']}:{theme['cluster']}": theme
        for theme in payload["clusters"]
    }


def load_map(path: Path) -> list[dict[str, str]]:
    """Load the reviewed theme-to-leaf map."""
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def load_cluster_members(
    theme_dir: Path, item_ids: set[str]
) -> dict[tuple[str, int], list[dict[str, Any]]]:
    """Load cluster membership rows for filtered items."""
    members: dict[tuple[str, int], list[dict[str, Any]]] = defaultdict(list)
    for path in sorted(theme_dir.glob("*_clusters.csv")):
        field = path.name.removesuffix("_clusters.csv")
        with path.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                item_id = row.get("id", "")
                if item_id not in item_ids:
                    continue
                members[(field, int(row["cluster"]))].append(
                    {
                        "id": item_id,
                        "distance": float(row["distance_to_centroid"]),
                        "text": display(row.get("text")),
                    }
                )
    return dict(members)


def validate_map(
    map_rows: list[dict[str, str]], themes: dict[str, dict[str, Any]]
) -> list[str]:
    """Return warnings for missing or multiply-leaved map themes."""
    warnings: list[str] = []
    theme_leaves: dict[str, set[str]] = defaultdict(set)
    for row in map_rows:
        theme_id = display(row.get("theme_id"))
        leaf_id = display(row.get("leaf_id"))
        if theme_id and theme_id not in themes:
            warnings.append(f"theme_id missing from themes.json: {theme_id}")
        if theme_id and leaf_id:
            theme_leaves[theme_id].add(leaf_id)
    for theme_id, leaf_ids in theme_leaves.items():
        if len(leaf_ids) > 1:
            warnings.append(
                f"theme appears in more than one leaf: {theme_id} -> "
                + ", ".join(sorted(leaf_ids))
            )
    return warnings


def theme_items(
    map_rows: list[dict[str, str]],
    members: dict[tuple[str, int], list[dict[str, Any]]],
) -> tuple[dict[str, set[str]], dict[str, set[str]], list[dict[str, str]]]:
    """Map theme rows to leaf item ids, source fields and cleaned rows."""
    leaf_items: dict[str, set[str]] = defaultdict(set)
    leaf_fields: dict[str, set[str]] = defaultdict(set)
    clean_rows: list[dict[str, str]] = []
    for row in map_rows:
        theme_id = display(row.get("theme_id"))
        leaf_id = display(row.get("leaf_id"))
        if not theme_id or not leaf_id or ":" not in theme_id:
            continue
        field, cluster_text = theme_id.rsplit(":", 1)
        try:
            cluster = int(cluster_text)
        except ValueError:
            continue
        clean_rows.append(row)
        leaf_fields[leaf_id].add(field)
        for member in members.get((field, cluster), []):
            leaf_items[leaf_id].add(member["id"])
    return dict(leaf_items), dict(leaf_fields), clean_rows


def add_field_leaf_candidates(
    items: dict[str, dict[str, Any]],
    candidates: dict[tuple[str, str], list[dict[str, Any]]],
    leaf_items: dict[str, set[str]],
) -> None:
    """Add B1-B4 candidates from the alternative_used field."""
    reverse = {
        value: leaf_id
        for leaf_id, values in FIELD_LEAVES.items()
        for value in values
    }
    for item_id, item in items.items():
        if not is_present(item.get("alternative_used")):
            continue
        value = normalise_text(item.get("alternative_used"))
        leaf_id = reverse.get(value)
        if not leaf_id:
            continue
        leaf_items.setdefault(leaf_id, set()).add(item_id)
        candidates.setdefault(("B", item_id), []).append(
            {
                "leaf_id": leaf_id,
                "distance": 0.0,
                "field": "alternative_used",
                "text": display(item.get("alternative_used")),
                "theme_id": f"field:alternative_used:{value}",
            }
        )


def build_candidates(
    map_rows: list[dict[str, str]],
    members: dict[tuple[str, int], list[dict[str, Any]]],
    items: dict[str, dict[str, Any]],
) -> tuple[dict[tuple[str, str], list[dict[str, Any]]], dict[str, set[str]]]:
    """Build leaf candidates per item and node."""
    candidates: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    leaf_items: dict[str, set[str]] = defaultdict(set)
    for row in map_rows:
        leaf_id = display(row.get("leaf_id"))
        if leaf_id not in LOSS_LEAVES or ":" not in display(row.get("theme_id")):
            continue
        field, cluster_text = display(row["theme_id"]).rsplit(":", 1)
        try:
            cluster = int(cluster_text)
        except ValueError:
            continue
        node = leaf_id[0]
        for member in members.get((field, cluster), []):
            if member["id"] not in items:
                continue
            leaf_items[leaf_id].add(member["id"])
            candidates[(node, member["id"])].append(
                {
                    "leaf_id": leaf_id,
                    "distance": member["distance"],
                    "field": field,
                    "text": member["text"],
                    "theme_id": display(row["theme_id"]),
                }
            )
    add_field_leaf_candidates(items, candidates, leaf_items)
    return dict(candidates), dict(leaf_items)


def choose_exclusive(
    candidates: dict[tuple[str, str], list[dict[str, Any]]]
) -> dict[tuple[str, str], dict[str, Any]]:
    """Choose one leaf per item per node by closest theme distance."""
    chosen: dict[tuple[str, str], dict[str, Any]] = {}
    for key, options in candidates.items():
        chosen[key] = sorted(
            options,
            key=lambda option: (
                option["distance"],
                option["leaf_id"],
                option["theme_id"],
            ),
        )[0]
    return chosen


def field_present_ids(
    items: dict[str, dict[str, Any]], field: str
) -> set[str]:
    """Return item ids with a field present."""
    return {item_id for item_id, item in items.items() if is_present(item.get(field))}


def node_denominators(
    items: dict[str, dict[str, Any]], leaf_items: dict[str, set[str]]
) -> dict[str, dict[str, Any]]:
    """Build union denominators from field-present and reviewed node leaf items."""
    denominators: dict[str, dict[str, Any]] = {}
    for node, field in NODE_FIELDS.items():
        field_ids = field_present_ids(items, field)
        leaf_ids: set[str] = set()
        for leaf_id in LEAF_ORDER:
            if leaf_id.startswith(node):
                leaf_ids.update(leaf_items.get(leaf_id, set()))
        node_ids = field_ids | leaf_ids
        b6_ids = leaf_items.get("B6", set()) if node == "B" else set()
        denominators[node] = {
            "denominator_field": field,
            "field_present_n": len(field_ids),
            "field_present_ids": field_ids,
            "leaf_items_n": len(leaf_ids),
            "leaf_only_n": len(leaf_ids - field_ids),
            "field_only_n": len(field_ids - leaf_ids),
            "node_ids": node_ids,
            "basis": f"{field} present plus reviewed {node} leaf items",
            "b6_items_n": len(b6_ids) if node == "B" else None,
            "b6_only_n": len(b6_ids - field_ids) if node == "B" else None,
        }
    return denominators


def coverage_for_node(
    node: str,
    denominator: dict[str, Any],
    items: dict[str, dict[str, Any]],
    chosen: dict[tuple[str, str], dict[str, Any]],
    item_field_leaf: dict[tuple[str, str], str],
    positive_items: set[str],
) -> dict[str, Any]:
    """Measure covered, positive and unmapped items for one node."""
    count = denominator["node_ids"]
    covered = {item_id for item_id in count if (node, item_id) in chosen}
    positive: set[str] = set()
    none_ids: set[str] = set()
    no_leaf_ids: set[str] = set()
    canonical_field = denominator["denominator_field"]
    for item_id in count - covered:
        if node == "D" and item_id in positive_items:
            positive.add(item_id)
            continue
        canonical_leaf = item_field_leaf.get((canonical_field, item_id), "")
        if canonical_leaf == "none":
            none_ids.add(item_id)
        else:
            no_leaf_ids.add(item_id)
    unmapped = none_ids | no_leaf_ids
    return {
        "node_denominator_n": len(count),
        "covered_n": len(covered),
        "covered_pct": pct(len(covered), len(count)),
        "positive_n": len(positive),
        "positive_pct": pct(len(positive), len(count)),
        "unmapped_n": len(unmapped),
        "unmapped_pct": pct(len(unmapped), len(count)),
        "unmapped_none_n": len(none_ids),
        "unmapped_none_pct": pct(len(none_ids), len(count)),
        "unmapped_no_leaf_n": len(no_leaf_ids),
        "unmapped_no_leaf_pct": pct(len(no_leaf_ids), len(count)),
    }


def count_breakdown(
    item_ids: set[str], items: dict[str, dict[str, Any]]
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """Return source-type and star-band counts for a set of items."""
    sources = Counter(display(items[item_id].get("source_type")) or "unknown" for item_id in item_ids)
    bands = Counter(star_band(items[item_id].get("star_rating")) for item_id in item_ids)
    total = len(item_ids)
    source_counts = {
        source: {"n": sources.get(source, 0), "pct": pct(sources.get(source, 0), total)}
        for source in SOURCE_TYPES
    }
    star_counts = {
        band: {"n": bands.get(band, 0), "pct": pct(bands.get(band, 0), total)}
        for band in STAR_BANDS
    }
    return source_counts, star_counts


def example_rows(
    leaf_id: str,
    item_ids: set[str],
    items: dict[str, dict[str, Any]],
    candidates: dict[tuple[str, str], list[dict[str, Any]]],
) -> list[dict[str, str]]:
    """Return up to three examples with cluster text and evidence quote."""
    rows: list[dict[str, str]] = []
    for item_id in sorted(item_ids):
        item = items[item_id]
        quote = display(item.get("evidence_quote"))
        if not quote:
            continue
        options = candidates.get((leaf_id[0], item_id), [])
        leaf_options = [option for option in options if option["leaf_id"] == leaf_id]
        if not leaf_options:
            continue
        best = sorted(
            leaf_options,
            key=lambda option: (option["distance"], option["theme_id"]),
        )[0]
        rows.append(
            {
                "id": item_id,
                "clustered_field_text": best["text"],
                "evidence_quote": quote,
                "source_type": display(item.get("source_type")),
                "star_band": star_band(item.get("star_rating")),
            }
        )
        if len(rows) >= 3:
            break
    return rows


def build_leaf_report(
    leaf_id: str,
    denominator: dict[str, Any],
    leaf_items: dict[str, set[str]],
    leaf_fields: dict[str, set[str]],
    chosen: dict[tuple[str, str], dict[str, Any]],
    items: dict[str, dict[str, Any]],
    candidates: dict[tuple[str, str], list[dict[str, Any]]],
) -> dict[str, Any]:
    """Build the count report for one leaf."""
    unique_ids = leaf_items.get(leaf_id, set())
    exclusive_ids = {
        item_id
        for (node, item_id), option in chosen.items()
        if option["leaf_id"] == leaf_id and node == leaf_id[0]
    }
    node_n = len(denominator["node_ids"])
    source_counts, star_counts = count_breakdown(unique_ids, items)
    n_unique = len(unique_ids)
    status = "insufficient" if n_unique < 15 else "thin" if n_unique < 30 else "ok"
    return {
        "leaf_id": leaf_id,
        "leaf_name": FIELD_LEAF_NAMES.get(leaf_id, ""),
        "node": leaf_id[0],
        "source_fields": sorted(leaf_fields.get(leaf_id, set())),
        "denominator_field": denominator["denominator_field"],
        "node_denominator_n": node_n,
        "n_unique_items": n_unique,
        "n_exclusive": len(exclusive_ids),
        "share_of_node_denominator_pct": pct(len(exclusive_ids), node_n),
        "share_of_node_unique_pct": pct(n_unique, node_n),
        "status": status,
        "source_type_counts": source_counts,
        "star_band_counts": star_counts,
        "examples": example_rows(leaf_id, unique_ids, items, candidates),
    }


def non_loss_section(
    leaf_id: str,
    leaf_items: dict[str, set[str]],
    leaf_fields: dict[str, set[str]],
    map_rows: list[dict[str, str]],
    items: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Summarise positive or context themes counted outside the loss tree."""
    unique_ids = leaf_items.get(leaf_id, set())
    themes = [
        {
            "theme_id": display(row["theme_id"]),
            "field": display(row["field"]),
            "theme_name": display(row["theme_name"]),
        }
        for row in map_rows
        if display(row.get("leaf_id")) == leaf_id
    ]
    source_counts, star_counts = count_breakdown(unique_ids, items)
    return {
        "leaf_id": leaf_id,
        "n_unique_items": len(unique_ids),
        "source_fields": sorted(leaf_fields.get(leaf_id, set())),
        "themes": themes,
        "source_type_counts": source_counts,
        "star_band_counts": star_counts,
    }


def build_report(
    items: dict[str, dict[str, Any]],
    filters: dict[str, Any],
    map_rows: list[dict[str, str]],
    members: dict[tuple[str, int], list[dict[str, Any]]],
    warnings: list[str],
) -> dict[str, Any]:
    """Build the complete KPI tree count report."""
    leaf_items, leaf_fields, clean_rows = theme_items(map_rows, members)
    candidates, loss_leaf_items = build_candidates(clean_rows, members, items)
    for leaf_id, item_ids in loss_leaf_items.items():
        leaf_items.setdefault(leaf_id, set()).update(item_ids)
    for leaf_id in FIELD_LEAVES:
        leaf_fields.setdefault(leaf_id, set()).add("alternative_used")
    chosen = choose_exclusive(candidates)
    denominators = node_denominators(items, leaf_items)
    item_field_leaf: dict[tuple[str, str], str] = {}
    positive_items = set(leaf_items.get("positive", set()))
    for row in clean_rows:
        theme_id = display(row["theme_id"])
        field, _ = theme_id.rsplit(":", 1)
        for item_id in leaf_items.get(display(row["leaf_id"]), set()):
            item_field_leaf[(field, item_id)] = display(row["leaf_id"])

    nodes: list[dict[str, Any]] = []
    for node in ("B", "C", "D"):
        denominator = denominators[node]
        coverage = coverage_for_node(
            node,
            denominator,
            items,
            chosen,
            item_field_leaf,
            positive_items,
        )
        leaves = [
            build_leaf_report(
                leaf_id,
                denominator,
                leaf_items,
                leaf_fields,
                chosen,
                items,
                candidates,
            )
            for leaf_id in LEAF_ORDER
            if leaf_id.startswith(node)
        ]
        nodes.append(
            {
                "node": node,
                "denominator_field": denominator["denominator_field"],
                "field_present_n": denominator["field_present_n"],
                "leaf_items_n": denominator["leaf_items_n"],
                "leaf_only_n": denominator["leaf_only_n"],
                "field_only_n": denominator["field_only_n"],
                "node_denominator_n": len(denominator["node_ids"]),
                "denominator_basis": denominator["basis"],
                "b6_items_n": denominator.get("b6_items_n"),
                "b6_only_n": denominator.get("b6_only_n"),
                "coverage": coverage,
                "leaves": leaves,
            }
        )

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "filters": filters,
        "node_fields": NODE_FIELDS,
        "nodes": nodes,
        "non_loss": {
            "positive": non_loss_section(
                "positive", leaf_items, leaf_fields, map_rows, items
            ),
            "context": non_loss_section(
                "context", leaf_items, leaf_fields, map_rows, items
            ),
        },
        "warnings": warnings,
    }


def format_counts(counts: dict[str, dict[str, Any]]) -> str:
    """Format a count and percentage breakdown."""
    parts = [
        f"{key} {value['n']} ({value['pct']}%)"
        for key, value in counts.items()
        if value["n"]
    ]
    return ", ".join(parts) if parts else "none"


def md_escape(value: Any) -> str:
    """Escape a value for a Markdown table or list."""
    return display(value).replace("|", "\\|").replace("\n", " ") or "_blank_"


def write_markdown(report: dict[str, Any], path: Path) -> None:
    """Write the Markdown count report."""
    lines = [
        "# KPI tree counts",
        "",
        f"Generated: {report['generated_at']}",
        "",
        "## Filters",
        "",
        f"- Items kept: {report['filters']['n_after_filters']} of "
        f"{report['filters']['n_items_raw']}",
        f"- Excluded not about service booking: "
        f"{report['filters']['excluded_not_booking']}",
        f"- Excluded InstaHelp mentions: {report['filters']['excluded_instahelp']}",
        "",
        "## Summary",
        "",
        "| Node | Leaf | Field(s) | n unique | n exclusive | Share of node | Status |",
        "|---|---|---|---:|---:|---:|---|",
    ]
    for node in report["nodes"]:
        for leaf in node["leaves"]:
            fields = ", ".join(leaf["source_fields"])
            lines.append(
                f"| {leaf['node']} | {leaf['leaf_id']} | {md_escape(fields)} | "
                f"{leaf['n_unique_items']} | {leaf['n_exclusive']} | "
                f"{leaf['n_exclusive']} / {leaf['node_denominator_n']} "
                f"({leaf['share_of_node_denominator_pct']}%) | "
                f"{leaf['status']} |"
            )
    lines.extend(["", "## Node details", ""])
    for node in report["nodes"]:
        coverage = node["coverage"]
        lines.extend(
            [
                f"### {node['node']} — denominator `{node['denominator_field']}`",
                "",
                f"- Field-present items: {node['field_present_n']}",
                f"- Reviewed leaf items: {node['leaf_items_n']}",
                f"- Leaf-only items added: {node['leaf_only_n']}",
                f"- Field-only items not in a leaf: {node['field_only_n']}",
                f"- Node denominator: {node['node_denominator_n']} ({node['denominator_basis']})",
                f"- Covered: {coverage['covered_n']} / {coverage['node_denominator_n']} "
                f"({coverage['covered_pct']}%)",
                f"- Unmapped: {coverage['unmapped_n']} / {coverage['node_denominator_n']} "
                f"({coverage['unmapped_pct']}%) "
                f"[none {coverage['unmapped_none_n']} "
                f"({coverage['unmapped_none_pct']}%); "
                f"no leaf {coverage['unmapped_no_leaf_n']} "
                f"({coverage['unmapped_no_leaf_pct']}%)]",
                f"- Positive non-loss items: {coverage['positive_n']} "
                f"({coverage['positive_pct']}%)",
                "",
            ]
        )
        for leaf in node["leaves"]:
            lines.extend(
                [
                    f"#### {leaf['leaf_id']} — {leaf['leaf_name']}",
                    "",
                    f"- Source field(s): {', '.join(leaf['source_fields']) or '_none_'}",
                    f"- n unique: {leaf['n_unique_items']}",
                    f"- n exclusive: {leaf['n_exclusive']}",
                    f"- Share of node denominator: {leaf['n_exclusive']} / "
                    f"{leaf['node_denominator_n']} "
                    f"({leaf['share_of_node_denominator_pct']}%)",
                    f"- Status: {leaf['status']}",
                    f"- Source types: {format_counts(leaf['source_type_counts'])}",
                    f"- Star bands: {format_counts(leaf['star_band_counts'])}",
                    "- Examples:",
                ]
            )
            if leaf["examples"]:
                for index, example in enumerate(leaf["examples"], 1):
                    lines.append(
                        f"  {index}. `{example['id']}` — "
                        f"`{md_escape(example['clustered_field_text'])}` — "
                        f"\"{md_escape(example['evidence_quote'])}\""
                    )
            else:
                lines.append("  _No examples with evidence quotes._")
            lines.append("")
    lines.extend(["## Non-loss themes", ""])
    for label, section in report["non_loss"].items():
        lines.extend(
            [
                f"### {label.title()}",
                "",
                f"- Unique items: {section['n_unique_items']}",
                f"- Source fields: {', '.join(section['source_fields']) or '_none_'}",
                f"- Source types: {format_counts(section['source_type_counts'])}",
                f"- Star bands: {format_counts(section['star_band_counts'])}",
                "- Themes:",
            ]
        )
        for theme in section["themes"]:
            lines.append(
                f"  - `{theme['theme_id']}` — {md_escape(theme['theme_name'])}"
            )
        lines.append("")
    lines.extend(["## Warnings", ""])
    if report["warnings"]:
        for warning in report["warnings"]:
            lines.append(f"- {warning}")
    else:
        lines.append("- None")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def print_summary(report: dict[str, Any]) -> None:
    """Print the summary table and node denominators."""
    print(
        f"{'Node':<4} {'Leaf':<4} {'Field(s)':<44} {'Unique':>7} "
        f"{'Excl':>5} {'Share':>9} {'Status':<13}"
    )
    for node in report["nodes"]:
        coverage = node["coverage"]
        print(
            f"\n{node['node']} denominator={node['node_denominator_n']} "
            f"({node['denominator_basis']}); "
            f"unmapped={coverage['unmapped_n']} ({coverage['unmapped_pct']}%)"
        )
        for leaf in node["leaves"]:
            fields = ",".join(leaf["source_fields"])
            print(
                f"{leaf['node']:<4} {leaf['leaf_id']:<4} {fields[:44]:<44} "
                f"{leaf['n_unique_items']:>7} {leaf['n_exclusive']:>5} "
                f"{leaf['share_of_node_denominator_pct']:>8.1f}% "
                f"{leaf['status']:<13}"
            )
    print("\nNon-loss:")
    for label, section in report["non_loss"].items():
        print(f"- {label}: {section['n_unique_items']} unique items")
    print("\nWarnings:")
    for warning in report["warnings"]:
        print(f"- {warning}")


def main() -> None:
    """Build the KPI tree count report and write JSON plus Markdown."""
    items = load_items(ITEMS_PATH)
    filtered_items, filters = filter_items(items)
    themes = load_themes(THEMES_PATH)
    map_rows = load_map(MAP_PATH)
    warnings = validate_map(map_rows, themes)
    members = load_cluster_members(THEME_DIR, set(filtered_items))
    report = build_report(filtered_items, filters, map_rows, members, warnings)
    JSON_OUTPUT_PATH.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    write_markdown(report, MD_OUTPUT_PATH)
    print_summary(report)


if __name__ == "__main__":
    main()
