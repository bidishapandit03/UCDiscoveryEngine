"""Build the Q1-Q8 report data file from extracted items and themes."""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable

import pandas as pd

if __package__:
    from .analyze import (
        STAR_BANDS,
        display,
        is_present,
        load_jsonl_records,
        normalise_text,
        star_band,
        star_label,
    )
    from .schema import RebookEvidence
else:
    from analyze import (
        STAR_BANDS,
        display,
        is_present,
        load_jsonl_records,
        normalise_text,
        star_band,
        star_label,
    )
    from schema import RebookEvidence

ROOT = Path(__file__).resolve().parents[1]
ITEMS_PATH = ROOT / "data" / "extracted" / "items.jsonl"
THEMES_PATH = ROOT / "data" / "extracted" / "themes.json"
THEME_DIR = ROOT / "data" / "extracted" / "themes"
OUTPUT_PATH = ROOT / "data" / "extracted" / "report_data.json"

TOP_N = 10
QUOTES_PER_VALUE = 3
MIN_SEGMENT_N = 15
MIN_COMPARISON_N = 15
ALTERNATIVES = (
    "local_provider",
    "neighbour_family",
    "whatsapp_group",
    "other_app",
    "diy",
)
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


def parse_args() -> argparse.Namespace:
    """Parse input and output paths."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--items", type=Path, default=ITEMS_PATH)
    parser.add_argument("--themes", type=Path, default=THEMES_PATH)
    parser.add_argument("--theme-dir", type=Path, default=THEME_DIR)
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    return parser.parse_args()


def load_items(path: Path) -> list[dict[str, Any]]:
    """Load and deduplicate extracted items."""
    frame = load_jsonl_records(path)
    if "id" not in frame.columns:
        raise RuntimeError(f"missing id column in {path}")
    frame["id"] = frame["id"].map(display)
    frame = frame.drop_duplicates("id", keep="last")
    return frame.to_dict("records")


def load_themes(path: Path) -> dict[str, Any]:
    """Load the reviewed theme records."""
    return json.loads(path.read_text(encoding="utf-8"))


def pct(count: int, denominator: int) -> float:
    """Return a percentage as a rounded number."""
    if not denominator:
        return 0.0
    return round(100.0 * int(count) / int(denominator), 1)


def evidence_strength(n_items: int) -> str:
    """Return the evidence-strength band for one count."""
    if n_items >= 100:
        return "strong"
    if n_items >= 30:
        return "moderate"
    return "thin"


def is_instahelp_text(item: dict[str, Any]) -> bool:
    """Return True when an item mentions InstaHelp in public text."""
    text = " ".join(display(item.get(field)) for field in TEXT_MATCH_FIELDS).casefold()
    return "instahelp" in text or "insta help" in text


def instahelp_method(items: list[dict[str, Any]]) -> str:
    """Choose category or text matching for the InstaHelp exclusion."""
    category_hits = sum(
        normalise_text(item.get("category")) == "instahelp" for item in items
    )
    return "category" if category_hits else "text"


def is_instahelp(item: dict[str, Any], method: str) -> bool:
    """Return True when an item should be excluded as InstaHelp."""
    if method == "category":
        return normalise_text(item.get("category")) == "instahelp"
    return is_instahelp_text(item)


def filter_items(items: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Apply booking and InstaHelp filters and return filter facts."""
    booking_items = [
        item
        for item in items
        if isinstance(item.get("is_about_service_booking"), bool)
        and item["is_about_service_booking"]
    ]
    method = instahelp_method(booking_items)
    kept = [item for item in booking_items if not is_instahelp(item, method)]
    filters = {
        "is_about_service_booking": True,
        "instahelp_exclusion_method": method,
        "excluded_instahelp_count": len(booking_items) - len(kept),
        "excluded_not_booking_count": len(items) - len(booking_items),
        "n_before_filters": len(items),
        "n_after_filters": len(kept),
    }
    return kept, filters


def present_items(items: Iterable[dict[str, Any]], field: str) -> list[dict[str, Any]]:
    """Return items where one extracted field is present."""
    return [item for item in items if is_present(item.get(field))]


def allowed_items(
    items: Iterable[dict[str, Any]], field: str, allowed: Iterable[str]
) -> list[dict[str, Any]]:
    """Return items whose field value is in an allowed set."""
    allowed_set = set(allowed)
    return [item for item in items if normalise_text(item.get(field)) in allowed_set]


def pick_quotes(items: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Select verbatim quotes with ids and source types."""
    quotes: list[dict[str, str]] = []
    for item in items:
        text = str(item.get("evidence_quote", "") or "")
        if not text.strip():
            continue
        quotes.append(
            {
                "id": display(item.get("id")),
                "source_type": display(item.get("source_type")) or "unknown",
                "text": text,
            }
        )
        if len(quotes) >= QUOTES_PER_VALUE:
            break
    return quotes


def top_values(
    items: Iterable[dict[str, Any]],
    field: str,
    allowed: Iterable[str] | None = None,
    include_allowed_zeros: bool = False,
    limit: int = TOP_N,
) -> list[dict[str, Any]]:
    """Build top field-value counts with quotes."""
    allowed_set = set(allowed) if allowed is not None else None
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    labels: dict[str, str] = {}
    for item in items:
        key = normalise_text(item.get(field))
        if allowed_set is not None and key not in allowed_set:
            continue
        if allowed_set is None and not is_present(item.get(field)):
            continue
        groups[key].append(item)
        labels.setdefault(key, display(item.get(field)) or key)
    if include_allowed_zeros and allowed_set is not None:
        for key in allowed_set:
            groups.setdefault(key, [])
            labels.setdefault(key, key)
    denominator = sum(len(group) for group in groups.values())
    rows = []
    for key, group in sorted(groups.items(), key=lambda pair: (-len(pair[1]), pair[0]))[:limit]:
        rows.append(
            {
                "value": labels[key],
                "count": len(group),
                "share_of_present_pct": pct(len(group), denominator),
                "evidence_strength": evidence_strength(len(group)),
                "quotes": pick_quotes(group),
            }
        )
    return rows


def theme_name_maps(
    themes: dict[str, Any], field: str
) -> tuple[dict[int, str], dict[str, list[int]]]:
    """Map cluster ids to preferred theme names and names to ids."""
    source_to_name: dict[int, str] = {}
    name_to_ids: dict[str, set[int]] = defaultdict(set)
    for record in themes.get("clusters", []):
        if record.get("field") != field:
            continue
        cluster = int(record["cluster"])
        name = display(record.get("my_name")) or display(record.get("gemini_name"))
        source_to_name[cluster] = name
        name_to_ids[name].add(cluster)
        for source in record.get("merged_from") or []:
            source_to_name[int(source)] = name
    return source_to_name, {name: sorted(ids) for name, ids in name_to_ids.items()}


def theme_item_map(field: str, theme_dir: Path, source_to_name: dict[int, str]) -> dict[str, str]:
    """Map item ids to reviewed theme names from cluster assignments."""
    path = theme_dir / f"{field}_clusters.csv"
    frame = pd.read_csv(path, dtype={"id": str})
    mapping: dict[str, str] = {}
    for row in frame.to_dict("records"):
        name = source_to_name.get(int(row["cluster"]))
        if name:
            mapping[display(row["id"])] = name
    return mapping


def top_themes(
    items: Iterable[dict[str, Any]],
    field: str,
    themes: dict[str, Any],
    theme_dir: Path,
    limit: int = TOP_N,
) -> tuple[list[dict[str, Any]], int]:
    """Build top reviewed-theme counts with quotes."""
    source_to_name, name_to_ids = theme_name_maps(themes, field)
    item_map = theme_item_map(field, theme_dir, source_to_name)
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    unmapped = 0
    for item in items:
        if not is_present(item.get(field)):
            continue
        name = item_map.get(display(item.get("id")))
        if not name:
            unmapped += 1
            continue
        groups[name].append(item)
    denominator = sum(len(group) for group in groups.values())
    rows = []
    for name, group in sorted(groups.items(), key=lambda pair: (-len(pair[1]), pair[0]))[:limit]:
        rows.append(
            {
                "theme": name,
                "cluster_ids": name_to_ids.get(name, []),
                "count": len(group),
                "share_of_themed_pct": pct(len(group), denominator),
                "evidence_strength": evidence_strength(len(group)),
                "quotes": pick_quotes(group),
            }
        )
    return rows, unmapped


def theme_rebook_counts(
    items: Iterable[dict[str, Any]],
    field: str,
    themes: dict[str, Any],
    theme_dir: Path,
) -> list[dict[str, Any]]:
    """Count loyal and churn evidence within each reason theme."""
    source_to_name, name_to_ids = theme_name_maps(themes, field)
    item_map = theme_item_map(field, theme_dir, source_to_name)
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in items:
        if not is_present(item.get(field)):
            continue
        name = item_map.get(display(item.get("id")))
        if name:
            groups[name].append(item)
    rows = []
    for name, group in groups.items():
        rebooked = [normalise_text(item.get("rebooked")) for item in group]
        evidence = [normalise_text(item.get("rebook_evidence")) for item in group]
        loyal = sum(
            rebooked_value == "yes"
            or evidence_value
            in {RebookEvidence.EXPLICIT_YES.value, RebookEvidence.IMPLIED_LOYAL.value}
            for rebooked_value, evidence_value in zip(rebooked, evidence)
        )
        churn = sum(
            rebooked_value == "no"
            or evidence_value
            in {RebookEvidence.EXPLICIT_NO.value, RebookEvidence.IMPLIED_CHURN.value}
            for rebooked_value, evidence_value in zip(rebooked, evidence)
        )
        rows.append(
            {
                "theme": name,
                "cluster_ids": name_to_ids.get(name, []),
                "rebooked_yes_or_implied_loyal_count": loyal,
                "rebooked_no_or_implied_churn_count": churn,
                "rebooked_yes_count": rebooked.count("yes"),
                "implied_loyal_count": evidence.count(RebookEvidence.IMPLIED_LOYAL.value),
                "explicit_yes_count": evidence.count(RebookEvidence.EXPLICIT_YES.value),
                "rebooked_no_count": rebooked.count("no"),
                "implied_churn_count": evidence.count(RebookEvidence.IMPLIED_CHURN.value),
                "explicit_no_count": evidence.count(RebookEvidence.EXPLICIT_NO.value),
                "other_count": len(group) - loyal - churn,
                "loyal_share_of_group_pct": pct(loyal, len(group)),
                "churn_share_of_group_pct": pct(churn, len(group)),
                "eligible_for_comparison": loyal >= MIN_COMPARISON_N
                and churn >= MIN_COMPARISON_N,
            }
        )
    return sorted(
        rows,
        key=lambda row: -(
            row["rebooked_yes_or_implied_loyal_count"] + row["rebooked_no_or_implied_churn_count"]
        ),
    )


def theme_rebook_comparison(
    items: Iterable[dict[str, Any]],
    field: str,
    themes: dict[str, Any],
    theme_dir: Path,
) -> list[dict[str, Any]]:
    """Return only reason themes eligible for loyal-versus-churn comparison."""
    return [
        row
        for row in theme_rebook_counts(items, field, themes, theme_dir)
        if row["eligible_for_comparison"]
    ]


def bias_facts(items: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """Build source and star-rating bias facts for one evidence subset."""
    item_list = list(items)
    labels = [star_label(item.get("star_rating")) for item in item_list]
    bands = [star_band(item.get("star_rating")) for item in item_list]
    rated = sum(label != "not_rated" for label in labels)
    one_two = sum(label in {"1", "2"} for label in labels)
    band_counts = Counter(bands)
    source_counts = Counter(display(item.get("source_type")) or "unknown" for item in item_list)
    return {
        "n": len(item_list),
        "rated_n": rated,
        "one_two_star_count": one_two,
        "one_two_star_share_of_rated_pct": pct(one_two, rated),
        "one_two_star_share_of_all_pct": pct(one_two, len(item_list)),
        "star_band_counts": {band: band_counts.get(band, 0) for band in STAR_BANDS},
        "source_type_counts": dict(sorted(source_counts.items())),
    }


def base_question(
    question_id: str,
    fields: list[str],
    filtered: list[dict[str, Any]],
    present: list[dict[str, Any]],
    filters: dict[str, Any],
    themes: dict[str, Any],
    bias_items: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build the common fields for one question object."""
    return {
        "question_id": question_id,
        "fields": fields,
        "n_present": len(present),
        "n_total": len(filtered),
        "evidence_strength": evidence_strength(len(present)),
        "n_present_by_field": {
            field: len(present_items(filtered, field)) for field in fields
        },
        "filters": filters,
        "bias_facts": bias_facts(present if bias_items is None else bias_items),
        "limitation": themes.get("limitation", ""),
    }


def segment_tables(items: list[dict[str, Any]], fields: list[str]) -> dict[str, list[dict[str, Any]]]:
    """Build one public-data segment table per Q7 segment variable."""
    tables: dict[str, list[dict[str, Any]]] = {}
    for field in fields:
        groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
        labels: dict[str, str] = {}
        for item in items:
            key = normalise_text(item.get(field))
            groups[key].append(item)
            labels.setdefault(key, display(item.get(field)) or key)
        rows = []
        for key, group in sorted(groups.items(), key=lambda pair: (-len(pair[1]), pair[0])):
            rows.append(
                {
                    "segment": labels[key],
                    "n": len(group),
                    "share_of_n_total_pct": pct(len(group), len(items)),
                    "evidence_strength": evidence_strength(len(group)),
                    "status": (
                        "insufficient public data"
                        if len(group) < MIN_SEGMENT_N
                        else "sufficient public data"
                    ),
                    "bias_facts": bias_facts(group),
                }
            )
        tables[field] = rows
    return tables


def add_themed_sections(
    question: dict[str, Any],
    field: str,
    filtered: list[dict[str, Any]],
    themes: dict[str, Any],
    theme_dir: Path,
) -> None:
    """Add raw-value and reviewed-theme sections for one theme field."""
    question["top_values"][field] = top_values(filtered, field)
    rows, unmapped = top_themes(filtered, field, themes, theme_dir)
    question["top_themes"][field] = rows
    question.setdefault("n_unmapped_by_theme_field", {})[field] = unmapped


def build_questions(
    filtered: list[dict[str, Any]],
    filters: dict[str, Any],
    themes: dict[str, Any],
    theme_dir: Path,
) -> dict[str, dict[str, Any]]:
    """Build all eight question objects."""
    answers: dict[str, dict[str, Any]] = {}

    q1_present = present_items(filtered, "post_service_expectation")
    q1 = base_question("Q1", ["post_service_expectation"], filtered, q1_present, filters, themes)
    q1["top_values"] = {}
    q1["top_themes"] = {}
    add_themed_sections(q1, "post_service_expectation", filtered, themes, theme_dir)
    answers["Q1"] = q1

    q2_present = [
        item
        for item in filtered
        if is_present(item.get("need_trigger")) or is_present(item.get("need_timing"))
    ]
    q2 = base_question("Q2", ["need_trigger", "need_timing"], filtered, q2_present, filters, themes)
    q2["top_values"] = {
        "need_trigger": top_values(filtered, "need_trigger"),
        "need_timing": top_values(filtered, "need_timing"),
    }
    q2["top_themes"] = {}
    add_themed_sections(q2, "need_trigger", filtered, themes, theme_dir)
    answers["Q2"] = q2

    q3_present = present_items(filtered, "alternative_used")
    q3 = base_question("Q3", ["alternative_used", "category"], filtered, q3_present, filters, themes)
    q3["top_values"] = {
        "alternative_used": top_values(filtered, "alternative_used"),
        "category": top_values(filtered, "category"),
    }
    answers["Q3"] = q3

    q4_present = present_items(filtered, "reason_rebooked_or_not")
    q4 = base_question(
        "Q4",
        ["reason_rebooked_or_not", "rebooked", "rebook_evidence"],
        filtered,
        q4_present,
        filters,
        themes,
    )
    q4["top_values"] = {
        "reason_rebooked_or_not": top_values(filtered, "reason_rebooked_or_not"),
        "rebooked": top_values(filtered, "rebooked"),
        "rebook_evidence": top_values(filtered, "rebook_evidence"),
    }
    q4["top_themes"] = {}
    add_themed_sections(q4, "reason_rebooked_or_not", filtered, themes, theme_dir)
    answers["Q4"] = q4

    q5_present = allowed_items(filtered, "alternative_used", ALTERNATIVES)
    q5 = base_question("Q5", ["alternative_used"], filtered, q5_present, filters, themes)
    q5["n_present_by_field"] = {"alternative_used": len(q5_present)}
    q5["top_values"] = {
        "alternative_used": top_values(
            filtered,
            "alternative_used",
            allowed=ALTERNATIVES,
            include_allowed_zeros=True,
            limit=len(ALTERNATIVES),
        )
    }
    answers["Q5"] = q5

    q6_present = present_items(filtered, "reason_rebooked_or_not")
    q6 = base_question(
        "Q6",
        ["rebooked", "rebook_evidence", "reason_rebooked_or_not"],
        filtered,
        q6_present,
        filters,
        themes,
    )
    q6["top_values"] = {
        "rebooked": top_values(filtered, "rebooked"),
        "rebook_evidence": top_values(filtered, "rebook_evidence"),
    }
    q6["top_themes"] = {}
    add_themed_sections(q6, "reason_rebooked_or_not", filtered, themes, theme_dir)
    q6["theme_rebook_comparison"] = theme_rebook_comparison(
        filtered, "reason_rebooked_or_not", themes, theme_dir
    )
    q6["all_theme_rebook_counts"] = theme_rebook_counts(
        filtered, "reason_rebooked_or_not", themes, theme_dir
    )
    q6["comparison_threshold_n_per_group"] = MIN_COMPARISON_N
    answers["Q6"] = q6

    q7_fields = ["category", "city", "household_type", "discovery_channel"]
    q7 = base_question("Q7", q7_fields, filtered, filtered, filters, themes)
    q7["top_values"] = {field: top_values(filtered, field) for field in q7_fields}
    q7["segment_tables"] = segment_tables(filtered, q7_fields)
    q7["minimum_segment_n"] = MIN_SEGMENT_N
    answers["Q7"] = q7

    q8_present = present_items(filtered, "unmet_need")
    q8 = base_question("Q8", ["unmet_need", "unmet_need_type"], filtered, q8_present, filters, themes)
    q8["top_values"] = {
        "unmet_need": top_values(filtered, "unmet_need"),
        "unmet_need_type": top_values(filtered, "unmet_need_type"),
    }
    q8["top_themes"] = {}
    add_themed_sections(q8, "unmet_need", filtered, themes, theme_dir)
    answers["Q8"] = q8

    return answers


def main() -> None:
    """Write the report data JSON and print question coverage."""
    args = parse_args()
    items = load_items(args.items)
    themes = load_themes(args.themes)
    filtered, filters = filter_items(items)
    answers = build_questions(filtered, filters, themes, args.theme_dir)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(answers, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    for question_id in sorted(answers):
        question = answers[question_id]
        print(
            f"{question_id}: n_present={question['n_present']} "
            f"evidence_strength={question['evidence_strength']}"
        )
    print(f"excluded_instahelp_count={filters['excluded_instahelp_count']}")
    print(f"output={args.output}")


if __name__ == "__main__":
    main()
