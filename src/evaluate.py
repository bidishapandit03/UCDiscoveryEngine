"""Evaluate model output against hand-labelled golden items."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

import pandas as pd

if __package__:
    from .schema import PROMPT_VERSION
else:
    from schema import PROMPT_VERSION

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_GOLD = ROOT / "data" / "golden" / "golden_labelled.csv"
DEFAULT_REVIEW = ROOT / "data" / "golden" / "freetext_review.csv"
EVIDENCE_DIR = ROOT / "evidence"
ENUM_FIELDS = [
    "category",
    "city",
    "household_type",
    "discovery_channel",
    "need_timing",
    "alternative_used",
    "rebooked",
    "rebook_evidence",
    "is_about_service_booking",
]
FREE_TEXT_FIELDS = [
    "need_trigger",
    "post_service_expectation",
    "reason_rebooked_or_not",
    "unmet_need",
]
BASE_REVIEW_COLUMNS = [
    "id",
    "field",
    "text",
    "my_label",
    "model_label",
    "model_evidence_quote",
    "quote_verified",
]
USER_REVIEW_COLUMNS = ["score_0_1_2", "failure_type", "notes"]
FREETEXT_REVIEW_COLUMNS = BASE_REVIEW_COLUMNS + USER_REVIEW_COLUMNS
SENTINELS = {"", "not_mentioned", "none", "nan"}


def parse_args() -> argparse.Namespace:
    """Parse evaluation paths and options."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, default=DEFAULT_GOLD)
    parser.add_argument("--pred", type=Path, required=True)
    parser.add_argument("--review", type=Path, default=DEFAULT_REVIEW)
    parser.add_argument("--report", type=Path)
    parser.add_argument(
        "--freetext-scored",
        action="store_true",
        help="read scores from the free-text review CSV and include averages",
    )
    return parser.parse_args()


def flatten_record(record: dict[str, Any]) -> dict[str, Any]:
    """Flatten a nested extracted object into one prediction row."""
    flat = dict(record)
    nested = flat.pop("extracted", None)
    if isinstance(nested, dict):
        flat.update(nested)
    return flat


def load_predictions(path: Path) -> pd.DataFrame:
    """Read prediction JSONL lines into a DataFrame."""
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise RuntimeError(f"invalid JSON at {path}:{line_number}: {exc}") from exc
            if not isinstance(record, dict):
                raise RuntimeError(f"expected a JSON object at {path}:{line_number}")
            records.append(flatten_record(record))
    return pd.DataFrame(records)


def load_gold(path: Path) -> pd.DataFrame:
    """Read hand labels from CSV without converting blanks to NaN."""
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def deduplicate(frame: pd.DataFrame, label: str) -> tuple[pd.DataFrame, int]:
    """Return one row per ID and the number of duplicate rows removed."""
    duplicates = int(frame["id"].duplicated().sum())
    if duplicates:
        print(f"Removed {duplicates} duplicate {label} ids")
    return frame.drop_duplicates("id", keep="last").copy(), duplicates


def join_rows(gold: pd.DataFrame, predictions: pd.DataFrame) -> pd.DataFrame:
    """Join hand labels to predictions on id."""
    return gold.merge(predictions, on="id", how="inner", suffixes=("_gold", "_pred"))


def warn_missing_ids(gold: pd.DataFrame, predictions: pd.DataFrame) -> None:
    """Print warnings for ids that are present on only one side of the join."""
    gold_ids = set(gold["id"].map(display))
    prediction_ids = set(predictions["id"].map(display))
    missing_in_gold = sorted(prediction_ids - gold_ids)
    missing_in_predictions = sorted(gold_ids - prediction_ids)
    if missing_in_gold:
        print(f"WARNING prediction ids missing from gold: {', '.join(missing_in_gold)}")
    if missing_in_predictions:
        print(f"WARNING gold ids missing from predictions: {', '.join(missing_in_predictions)}")


def side_column(frame: pd.DataFrame, field: str, side: str) -> str:
    """Return the merged column name for a gold or prediction field."""
    suffixed = f"{field}_{side}"
    return suffixed if suffixed in frame.columns else field


def display(value: Any) -> str:
    """Return a compact string view of a cell."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    text = str(value).strip()
    return "" if text.lower() == "nan" else text


def resolved_group_values(frame: pd.DataFrame, field: str) -> pd.Series:
    """Return gold group values with prediction values as fallback."""
    gold_column = side_column(frame, field, "gold")
    pred_column = side_column(frame, field, "pred")
    gold = (
        frame[gold_column].map(display)
        if gold_column in frame.columns
        else pd.Series("", index=frame.index)
    )
    pred = (
        frame[pred_column].map(display)
        if pred_column in frame.columns
        else pd.Series("", index=frame.index)
    )
    return gold.where(gold != "", pred)


def canonical(value: Any) -> str:
    """Return a lowercase value for exact comparison."""
    return display(value).lower()


def is_sentinel(value: Any) -> bool:
    """Return True when an answer means no labelled value."""
    return canonical(value) in SENTINELS


def is_not_mentioned(value: Any) -> bool:
    """Return True for not-mentioned labels, including spaced variants."""
    return canonical(value).replace(" ", "_").replace("-", "_") == "not_mentioned"


def field_values(frame: pd.DataFrame, field: str) -> tuple[pd.Series, pd.Series]:
    """Return displayed gold and prediction values for one field."""
    gold_column = side_column(frame, field, "gold")
    pred_column = side_column(frame, field, "pred")
    gold = frame[gold_column] if gold_column in frame.columns else pd.Series("", index=frame.index)
    pred = frame[pred_column] if pred_column in frame.columns else pd.Series("", index=frame.index)
    return gold.map(display), pred.map(display)


def agreement_stats(frame: pd.DataFrame, field: str) -> dict[str, Any]:
    """Compute exact agreement, mismatches, and sentinel errors for one field."""
    gold, pred = field_values(frame, field)
    pairs = list(zip(gold, pred))
    matches = sum(canonical(left) == canonical(right) for left, right in pairs)
    total = len(pairs)
    if field == "is_about_service_booking":
        false_positives = sum(left == "false" and right == "true" for left, right in pairs)
        false_negatives = sum(left == "true" and right == "false" for left, right in pairs)
    else:
        false_positives = sum(is_sentinel(left) and not is_sentinel(right) for left, right in pairs)
        false_negatives = sum(not is_sentinel(left) and is_sentinel(right) for left, right in pairs)
    confusion = Counter(
        (left, right) for left, right in pairs if canonical(left) != canonical(right)
    )
    return {
        "n": total,
        "matches": matches,
        "percent": 100.0 * matches / total if total else 0.0,
        "false_positives": false_positives,
        "false_negatives": false_negatives,
        "confusion": confusion,
    }


def group_agreement(
    frame: pd.DataFrame, field: str, group_field: str
) -> list[tuple[str, int, int, float]]:
    """Compute agreement for one field split by source or star rating."""
    group_values = resolved_group_values(frame, group_field)
    if group_values.eq("").all():
        return []
    working = frame.copy()
    working["_group_value"] = group_values
    rows: list[tuple[str, int, int, float]] = []
    for group, subset in working.groupby("_group_value", dropna=False, sort=True):
        stats = agreement_stats(subset, field)
        label = display(group) or "(missing)"
        rows.append((label, stats["n"], stats["matches"], stats["percent"]))
    return rows


def escape_md(value: Any) -> str:
    """Escape one value for a Markdown table cell."""
    text = display(value).replace("|", "\\|").replace("\n", " ")
    return text or "_blank_"


def markdown_table(headers: list[str], rows: list[list[Any]]) -> list[str]:
    """Render a Markdown table from headers and rows."""
    lines = [
        "| " + " | ".join(headers) + " |",
        "|" + "|".join(["---"] * len(headers)) + "|",
    ]
    for row in rows:
        lines.append("| " + " | ".join(escape_md(cell) for cell in row) + " |")
    return lines


def quote_check(frame: pd.DataFrame) -> list[dict[str, Any]]:
    """Check whether each predicted quote is a verbatim substring of gold text."""
    text_column = side_column(frame, "text", "gold")
    quote_column = side_column(frame, "evidence_quote", "pred")
    id_column = side_column(frame, "id", "gold")
    results: list[dict[str, Any]] = []
    for _, row in frame.iterrows():
        text = display(row.get(text_column, ""))
        quote = display(row.get(quote_column, ""))
        results.append(
            {
                "id": display(row.get(id_column, "")),
                "quote": quote,
                "ok": bool(quote and quote in text),
            }
        )
    return results


def build_freetext_review(frame: pd.DataFrame, review_path: Path) -> pd.DataFrame:
    """Build a sorted one-row-per-id/field free-text grading sheet."""
    id_column = side_column(frame, "id", "gold")
    text_column = side_column(frame, "text", "gold")
    quote_column = side_column(frame, "evidence_quote", "pred")
    rows: list[dict[str, Any]] = []
    for _, row in frame.iterrows():
        item_id = display(row.get(id_column, ""))
        text = display(row.get(text_column, ""))
        quote = display(row.get(quote_column, ""))
        quote_verified = "true" if quote and quote in text else "false"
        for field in FREE_TEXT_FIELDS:
            gold_column = side_column(frame, field, "gold")
            pred_column = side_column(frame, field, "pred")
            my_label = display(row.get(gold_column, ""))
            model_label = display(row.get(pred_column, ""))
            if is_not_mentioned(my_label) and is_not_mentioned(model_label):
                continue
            rows.append(
                {
                    "id": item_id,
                    "field": field,
                    "text": text,
                    "my_label": my_label,
                    "model_label": model_label,
                    "model_evidence_quote": quote,
                    "quote_verified": quote_verified,
                }
            )
    review = pd.DataFrame(rows, columns=BASE_REVIEW_COLUMNS)
    if review_path.exists() and not review.empty:
        existing = pd.read_csv(review_path, dtype=str, keep_default_na=False)
        keep_columns = [
            column for column in USER_REVIEW_COLUMNS if column in existing.columns
        ]
        if keep_columns:
            keep = existing[["id", "field"] + keep_columns].drop_duplicates(
                ["id", "field"], keep="last"
            )
            review = review.merge(keep, on=["id", "field"], how="left")
    for column in USER_REVIEW_COLUMNS:
        if column not in review.columns:
            review[column] = ""
        review[column] = review[column].fillna("")
    return (
        review[FREETEXT_REVIEW_COLUMNS]
        .sort_values(["id", "field"])
        .reset_index(drop=True)
    )


def validate_freetext_scores(review: pd.DataFrame) -> None:
    """Fail when scored mode is used but included rows have blank scores."""
    blank = review[review["score_0_1_2"].map(display) == ""]
    if blank.empty:
        return
    pairs = [f"{row['id']}/{row['field']}" for _, row in blank.head(10).iterrows()]
    suffix = " ..." if len(blank) > 10 else ""
    raise RuntimeError(
        "--freetext-scored requires score_0_1_2 for every included row; "
        f"{len(blank)} blank: {', '.join(pairs)}{suffix}"
    )


def freetext_summaries(
    review: pd.DataFrame,
) -> tuple[list[tuple[str, int, float | None]], float | None, Counter[tuple[str, str]]]:
    """Summarise manual free-text scores and failure types."""
    rows: list[tuple[str, int, float | None]] = []
    all_scores: list[float] = []
    for field in FREE_TEXT_FIELDS:
        subset = review[review["field"] == field]
        scores = pd.to_numeric(subset["score_0_1_2"], errors="coerce")
        valid = [float(value) for value in scores if 0 <= value <= 2]
        all_scores.extend(valid)
        average = sum(valid) / len(valid) if valid else None
        rows.append((field, len(valid), average))
    overall = sum(all_scores) / len(all_scores) if all_scores else None
    failures = Counter(
        (row["field"], row["failure_type"])
        for _, row in review.iterrows()
        if display(row["failure_type"])
    )
    return rows, overall, failures


def get_prompt_version(predictions: pd.DataFrame) -> str:
    """Return the most common prediction prompt version."""
    if "prompt_version" in predictions.columns:
        values = predictions["prompt_version"].map(display)
        values = values[values != ""]
        counts = Counter(values)
        if counts:
            return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[0][0]
    return PROMPT_VERSION


def safe_filename(value: str) -> str:
    """Return a filesystem-safe prompt version for report filenames."""
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", value).strip("_")
    return cleaned or "unknown"


def build_report(
    gold_rows: int,
    prediction_rows: int,
    joined: pd.DataFrame,
    gold_duplicates: int,
    prediction_duplicates: int,
    stats: dict[str, dict[str, Any]],
    source_groups: dict[str, list[tuple[str, int, int, float]]],
    rating_groups: dict[str, list[tuple[str, int, int, float]]],
    quotes: list[dict[str, Any]],
    review: pd.DataFrame,
    freetext_scored: bool,
    prompt_version: str,
    review_path: Path,
) -> str:
    """Render the full Markdown evaluation report."""
    lines = [
        "# Golden evaluation",
        "",
        f"- prompt_version: `{prompt_version}`",
        f"- gold rows: {gold_rows}",
        f"- prediction rows: {prediction_rows}",
        f"- joined rows: {len(joined)}",
        f"- duplicate gold ids removed: {gold_duplicates}",
        f"- duplicate prediction ids removed: {prediction_duplicates}",
        "",
        "> Public posts over-represent bad experiences, and silent churners leave no trace. "
        "Treat these scores as labelling agreement on this golden set, not as population estimates.",
        "",
        "## Exact-match agreement",
        "",
        "False positives mean the model gave a value where the gold label is "
        "`not_mentioned`/`none` (for `is_about_service_booking`, gold false vs prediction true). "
        "False negatives are the reverse.",
        "",
    ]
    summary_rows = [
        [
            field,
            stats[field]["n"],
            stats[field]["matches"],
            f"{stats[field]['percent']:.1f}%",
            stats[field]["false_positives"],
            stats[field]["false_negatives"],
        ]
        for field in ENUM_FIELDS
    ]
    lines.extend(
        markdown_table(
            ["Field", "N", "Matches", "Agreement %", "False positives", "False negatives"],
            summary_rows,
        )
    )
    lines.extend(["", "## Mismatch confusion by field", ""])
    for field in ENUM_FIELDS:
        lines.extend([f"### {field}", ""])
        confusion = stats[field]["confusion"]
        if not confusion:
            lines.extend(["_No mismatches._", ""])
            continue
        rows = [
            [gold, pred, count]
            for (gold, pred), count in sorted(
                confusion.items(), key=lambda item: (-item[1], item[0])
            )
        ]
        lines.extend(markdown_table(["Gold", "Prediction", "Count"], rows))
        lines.append("")
    lines.extend(["## Agreement by source", ""])
    source_rows = [
        [field, group, total, matches, f"{percent:.1f}%"]
        for field in ENUM_FIELDS
        for group, total, matches, percent in source_groups.get(field, [])
    ]
    lines.extend(markdown_table(["Field", "Source", "N", "Matches", "Agreement %"], source_rows))
    lines.extend(
        [
            "",
            "## Agreement by star rating",
            "",
            "Star-rating splits use the gold rating when present and fall back to the cleaned prediction rating.",
            "",
        ]
    )
    star_rows = [
        [field, group, total, matches, f"{percent:.1f}%"]
        for field in ENUM_FIELDS
        for group, total, matches, percent in rating_groups.get(field, [])
    ]
    lines.extend(markdown_table(["Field", "Star rating", "N", "Matches", "Agreement %"], star_rows))
    lines.extend(["", "## Evidence quote verbatim check", ""])
    quote_ok = sum(result["ok"] for result in quotes)
    quote_percent = 100.0 * quote_ok / len(quotes) if quotes else 0.0
    lines.extend(
        markdown_table(
            ["Metric", "Value"],
            [
                ["Checked", len(quotes)],
                ["Verbatim", quote_ok],
                ["Verbatim %", f"{quote_percent:.1f}%"],
                ["Not verbatim", len(quotes) - quote_ok],
            ],
        )
    )
    lines.append("")
    failures = [result for result in quotes if not result["ok"]]
    if failures:
        lines.extend(markdown_table(["ID", "Prediction quote"], [[r["id"], r["quote"]] for r in failures]))
    else:
        lines.append("_All prediction quotes were verbatim substrings._")
    lines.extend(["", "## Free-text review", ""])
    if not freetext_scored:
        lines.append(
            f"Not scored yet. Fill `{review_path}` and rerun with `--freetext-scored`."
        )
    else:
        summary, overall, failure_counts = freetext_summaries(review)
        rows = [
            [field, count, "n/a" if average is None else f"{average:.2f}"]
            for field, count, average in summary
        ]
        rows.append(
            ["overall", sum(count for _, count, _ in summary), "n/a" if overall is None else f"{overall:.2f}"]
        )
        lines.extend(markdown_table(["Field", "Scored N", "Average 0-2"], rows))
        lines.append("")
        if failure_counts:
            failure_rows = [[field, label, count] for (field, label), count in sorted(failure_counts.items())]
            lines.extend(markdown_table(["Field", "Failure type", "Count"], failure_rows))
        else:
            lines.append("_No failure types recorded yet._")
    return "\n".join(lines) + "\n"


def main() -> None:
    """Run golden-set evaluation and write the review CSV and report."""
    args = parse_args()
    gold, gold_duplicates = deduplicate(load_gold(args.gold), "gold")
    predictions, prediction_duplicates = deduplicate(load_predictions(args.pred), "prediction")
    warn_missing_ids(gold, predictions)
    joined = join_rows(gold, predictions)
    if joined.empty:
        raise RuntimeError("no joined rows; check that gold and prediction ids match")
    review = build_freetext_review(joined, args.review)
    if args.freetext_scored:
        validate_freetext_scores(review)
    args.review.parent.mkdir(parents=True, exist_ok=True)
    review.to_csv(args.review, index=False)
    stats = {field: agreement_stats(joined, field) for field in ENUM_FIELDS}
    source_groups = {field: group_agreement(joined, field, "source_type") for field in ENUM_FIELDS}
    rating_groups = {field: group_agreement(joined, field, "star_rating") for field in ENUM_FIELDS}
    quotes = quote_check(joined)
    version = get_prompt_version(predictions)
    report_path = args.report or EVIDENCE_DIR / f"golden_report_{safe_filename(version)}.md"
    report = build_report(
        len(gold),
        len(predictions),
        joined,
        gold_duplicates,
        prediction_duplicates,
        stats,
        source_groups,
        rating_groups,
        quotes,
        review,
        args.freetext_scored,
        version,
        args.review,
    )
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(report, encoding="utf-8")
    print(f"Wrote {args.review}")
    print(f"Wrote {len(review)} review rows")
    print("First 3 review rows:")
    for record in review.head(3).to_dict("records"):
        print(json.dumps(record, ensure_ascii=False))
    print(f"Wrote {report_path}")
    print(f"Joined {len(joined)} rows")


if __name__ == "__main__":
    main()
