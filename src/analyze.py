"""Aggregate cleaned and extracted data into evidence tables."""

import json
from collections import Counter
from pathlib import Path
from typing import Any, Iterator

import pandas as pd

if __package__:
    from .clean import read_jsonl
    from .schema import RebookEvidence
else:
    from clean import read_jsonl
    from schema import RebookEvidence

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
CLEAN_PATH = ROOT / "data" / "clean" / "all.parquet"
ITEMS_PATH = ROOT / "data" / "extracted" / "items.jsonl"
TABLE_DIR = ROOT / "data" / "extracted" / "analysis"
EVIDENCE_DIR = ROOT / "evidence"

NOT_RATED = "not_rated"
MISSING_VALUES = {"", "not_mentioned", "none", "nan", "null", "na", "n/a"}
SIGNAL_VALUES = {
    item.value for item in RebookEvidence if item.value != RebookEvidence.NONE.value
}
REBOOK_CATEGORIES = [item.value for item in RebookEvidence]
REBOOK_SIGNAL_CATEGORIES = [
    category for category in REBOOK_CATEGORIES if category != RebookEvidence.NONE.value
]
STAR_LABELS = [str(rating) for rating in range(1, 6)] + [NOT_RATED]
STAR_BANDS = ["1-2", "3", "4-5", NOT_RATED]
SIGNAL_FIELDS = [
    "rebook_evidence",
    "need_trigger",
    "alternative_used",
    "household_type",
    "discovery_channel",
]
SOURCE_VOLUME_COLUMNS = [
    "split",
    "group",
    "raw_n",
    "clean_n",
    "clean_of_raw",
    "clean_pct",
    "booking_n",
    "booking_of_clean",
    "booking_pct",
]
SIGNAL_COLUMNS = (
    ["split", "group", "denominator_n"]
    + [f"{field}_count" for field in SIGNAL_FIELDS]
    + [f"{field}_pct" for field in SIGNAL_FIELDS]
)
REBOOK_COLUMNS = (
    ["split", "group", "denominator_n"]
    + REBOOK_CATEGORIES
    + ["other", "has_signal", "no_signal"]
)
BIAS_COLUMNS = [
    "split",
    "group",
    "n",
    "rated",
    "one_two_star",
    "one_two_star_pct",
    "four_five_star",
    "four_five_no_signal",
    "four_five_no_signal_pct",
    "not_rated",
    "not_rated_pct",
]
BIAS_NOTE = (
    "Public posts over-represent bad experiences, and silent churners leave no trace. "
    "Treat every count as descriptive evidence from public text, not as a retention estimate."
)


def normalise_text(value: Any) -> str:
    """Return a comparable lowercase snake-case string for one value."""
    text = str(value if value is not None else "").strip().casefold()
    return text.replace(" ", "_").replace("-", "_")


def is_present(value: Any) -> bool:
    """Return True when a field contains a labelled value."""
    return normalise_text(value) not in MISSING_VALUES


def has_rebook_signal(value: Any) -> bool:
    """Return True when rebook evidence is not none."""
    return normalise_text(value) in SIGNAL_VALUES


def is_booking(value: Any) -> bool:
    """Return True when an item is about service booking."""
    if isinstance(value, bool):
        return value
    return normalise_text(value) in {"true", "1", "yes"}


def star_label(value: Any) -> str:
    """Return a 1-5 star label or the not_rated bucket."""
    try:
        if value is None or pd.isna(value):
            return NOT_RATED
    except (TypeError, ValueError):
        pass
    try:
        rating = int(value)
    except (TypeError, ValueError, OverflowError):
        return NOT_RATED
    return str(rating) if 1 <= rating <= 5 else NOT_RATED


def star_band(value: Any) -> str:
    """Return the star band used for rebook splits."""
    label = star_label(value)
    if label == NOT_RATED:
        return NOT_RATED
    rating = int(label)
    if rating <= 2:
        return "1-2"
    if rating == 3:
        return "3"
    return "4-5"


def ratio(count: int, denominator: int) -> str:
    """Render a count with its denominator."""
    return f"{int(count)} / {int(denominator)}"


def percent(count: int, denominator: int) -> str:
    """Render a percentage with a safe zero-denominator fallback."""
    if not denominator:
        return "n/a"
    return f"{100.0 * int(count) / int(denominator):.1f}%"


def display(value: Any) -> str:
    """Return a compact string view of one value."""
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    text = str(value).strip()
    return "" if text.casefold() == "nan" else text


def escape_md(value: Any) -> str:
    """Escape one value for a Markdown table cell."""
    return display(value).replace("|", "\\|").replace("\n", " ") or "_blank_"


def markdown_table(table: pd.DataFrame) -> list[str]:
    """Render a DataFrame as Markdown table lines."""
    headers = [display(column) for column in table.columns]
    lines = [
        "| " + " | ".join(headers) + " |",
        "|" + "|".join(["---"] * len(headers)) + "|",
    ]
    for row in table.astype(str).itertuples(index=False, name=None):
        lines.append("| " + " | ".join(escape_md(cell) for cell in row) + " |")
    return lines


def build_markdown(title: str, table: pd.DataFrame, notes: list[str]) -> str:
    """Build a Markdown snippet for one evidence table."""
    lines = [f"# {title}", ""]
    lines.extend(notes)
    lines.append("")
    lines.extend(markdown_table(table))
    return "\n".join(lines) + "\n"


def save_outputs(
    stem: str,
    table: pd.DataFrame,
    markdown: str,
    output_dir: Path,
    evidence_dir: Path,
) -> None:
    """Write one analysis CSV and its Markdown evidence snippet."""
    output_dir.mkdir(parents=True, exist_ok=True)
    evidence_dir.mkdir(parents=True, exist_ok=True)
    table.to_csv(output_dir / f"{stem}.csv", index=False)
    (evidence_dir / f"{stem}.md").write_text(markdown, encoding="utf-8")


def flatten_record(record: dict[str, Any]) -> dict[str, Any]:
    """Flatten a nested extracted item into one row."""
    flat = dict(record)
    nested = flat.pop("extracted", None)
    if isinstance(nested, dict):
        flat.update(nested)
    return flat


def load_jsonl_records(path: Path) -> pd.DataFrame:
    """Load JSONL records into a DataFrame."""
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


def load_analysis_frame(items_path: Path, clean_path: Path) -> pd.DataFrame:
    """Join extracted items to cleaned source metadata by id."""
    items = load_jsonl_records(items_path)
    if "id" not in items.columns:
        raise RuntimeError(f"missing id column in {items_path}")
    items["id"] = items["id"].map(display)
    items = items.drop_duplicates("id", keep="last").copy()
    clean = pd.read_parquet(clean_path, columns=["id", "source_type", "star_rating"])
    clean["id"] = clean["id"].map(display)
    clean = clean.rename(
        columns={"source_type": "clean_source_type", "star_rating": "clean_star_rating"}
    )
    merged = items.merge(clean, on="id", how="inner")
    merged["source_type"] = merged["clean_source_type"].map(display)
    merged["star_rating"] = merged["clean_star_rating"]
    merged["_star_label"] = merged["star_rating"].map(star_label)
    merged["_star_band"] = merged["star_rating"].map(star_band)
    if "is_about_service_booking" in merged.columns:
        merged["_booking"] = merged["is_about_service_booking"].map(is_booking)
    else:
        merged["_booking"] = False
    return merged


def relevant_items(frame: pd.DataFrame) -> pd.DataFrame:
    """Return extracted items marked as being about service booking."""
    return frame[frame["_booking"]].copy()


def count_raw_rows(raw_dir: Path) -> tuple[Counter[str], Counter[str]]:
    """Count raw rows by source and star label."""
    source_counts: Counter[str] = Counter()
    star_counts: Counter[str] = Counter()
    for path in sorted(raw_dir.glob("*.jsonl")):
        for row in read_jsonl(path):
            source_counts[display(row.get("source_type")) or "unknown"] += 1
            star_counts[star_label(row.get("star_rating"))] += 1
    return source_counts, star_counts


def count_clean_rows(clean_path: Path) -> tuple[Counter[str], Counter[str]]:
    """Count cleaned rows by source and star label."""
    frame = pd.read_parquet(clean_path, columns=["source_type", "star_rating"])
    source_counts = Counter(frame["source_type"].map(display))
    star_counts = Counter(frame["star_rating"].map(star_label))
    return source_counts, star_counts


def iter_source_groups(frame: pd.DataFrame) -> Iterator[tuple[str, str, pd.DataFrame]]:
    """Yield one booking-relevant group per source."""
    for source in sorted(frame["source_type"].map(display).unique()):
        yield "source", source, frame[frame["source_type"].map(display) == source]


def iter_star_groups(frame: pd.DataFrame) -> Iterator[tuple[str, str, pd.DataFrame]]:
    """Yield one booking-relevant group per exact star label."""
    for label in STAR_LABELS:
        yield "star_rating", label, frame[frame["_star_label"] == label]


def iter_band_groups(frame: pd.DataFrame) -> Iterator[tuple[str, str, pd.DataFrame]]:
    """Yield one booking-relevant group per star band."""
    for band in STAR_BANDS:
        yield "star_band", band, frame[frame["_star_band"] == band]


def source_volume_row(
    split: str, group: str, raw_n: int, clean_n: int, booking_n: int
) -> dict[str, Any]:
    """Build one source-volume table row."""
    return {
        "split": split,
        "group": group,
        "raw_n": int(raw_n),
        "clean_n": int(clean_n),
        "clean_of_raw": ratio(clean_n, raw_n),
        "clean_pct": percent(clean_n, raw_n),
        "booking_n": int(booking_n),
        "booking_of_clean": ratio(booking_n, clean_n),
        "booking_pct": percent(booking_n, clean_n),
    }


def source_volume(
    raw_dir: Path = RAW_DIR,
    clean_path: Path = CLEAN_PATH,
    items_path: Path = ITEMS_PATH,
    output_dir: Path = TABLE_DIR,
    evidence_dir: Path = EVIDENCE_DIR,
) -> pd.DataFrame:
    """Report raw, cleaned, and booking-relevant row counts by source and star."""
    frame = load_analysis_frame(items_path, clean_path)
    relevant = relevant_items(frame)
    raw_sources, raw_stars = count_raw_rows(raw_dir)
    clean_sources, clean_stars = count_clean_rows(clean_path)
    booking_sources = Counter(relevant["source_type"].map(display))
    booking_stars = Counter(relevant["_star_label"])
    rows = [
        source_volume_row(
            "overall",
            "all",
            sum(raw_sources.values()),
            sum(clean_sources.values()),
            len(relevant),
        )
    ]
    for source in sorted(set(raw_sources) | set(clean_sources) | set(booking_sources)):
        rows.append(
            source_volume_row(
                "source",
                source,
                raw_sources[source],
                clean_sources[source],
                booking_sources[source],
            )
        )
    for label in STAR_LABELS:
        rows.append(
            source_volume_row(
                "star_rating",
                label,
                raw_stars[label],
                clean_stars[label],
                booking_stars[label],
            )
        )
    table = pd.DataFrame(rows, columns=SOURCE_VOLUME_COLUMNS)
    notes = [
        "Raw rows come from JSONL files currently present in `data/raw`; `raw_n=0` means no current raw file for that source.",
        "Booking rows use extracted items after dropping `is_about_service_booking=false`; counts are shown as `numerator / denominator`.",
        BIAS_NOTE,
    ]
    save_outputs("source_volume", table, build_markdown("Source volume", table, notes), output_dir, evidence_dir)
    return table


def signal_row(split: str, group: str, subset: pd.DataFrame) -> dict[str, Any]:
    """Build one signal-rate table row."""
    denominator = len(subset)
    counts = {
        "rebook_evidence": int(subset["rebook_evidence"].map(has_rebook_signal).sum()),
        "need_trigger": int(subset["need_trigger"].map(is_present).sum()),
        "alternative_used": int(subset["alternative_used"].map(is_present).sum()),
        "household_type": int(subset["household_type"].map(is_present).sum()),
        "discovery_channel": int(subset["discovery_channel"].map(is_present).sum()),
    }
    row: dict[str, Any] = {"split": split, "group": group, "denominator_n": denominator}
    for field in SIGNAL_FIELDS:
        row[f"{field}_count"] = ratio(counts[field], denominator)
        row[f"{field}_pct"] = percent(counts[field], denominator)
    return row


def signal_rate(
    clean_path: Path = CLEAN_PATH,
    items_path: Path = ITEMS_PATH,
    output_dir: Path = TABLE_DIR,
    evidence_dir: Path = EVIDENCE_DIR,
) -> pd.DataFrame:
    """Report signal presence per source and per star rating."""
    relevant = relevant_items(load_analysis_frame(items_path, clean_path))
    groups: list[tuple[str, str, pd.DataFrame]] = [("overall", "all", relevant)]
    groups.extend(iter_source_groups(relevant))
    groups.extend(iter_star_groups(relevant))
    table = pd.DataFrame(
        [signal_row(split, group, subset) for split, group, subset in groups],
        columns=SIGNAL_COLUMNS,
    )
    notes = [
        "Denominator is booking-relevant items in the group after dropping `is_about_service_booking=false`; raw scraped rows are excluded.",
        "Each numerator is the number of items where that field is present, shown as `present / denominator`; rare fields are not described as shares of all collected items.",
        BIAS_NOTE,
    ]
    save_outputs("signal_rate", table, build_markdown("Signal rate", table, notes), output_dir, evidence_dir)
    return table


def rebook_row(split: str, group: str, subset: pd.DataFrame) -> dict[str, Any]:
    """Build one rebook-evidence split row."""
    denominator = len(subset)
    values = subset["rebook_evidence"].map(normalise_text)
    row: dict[str, Any] = {"split": split, "group": group, "denominator_n": denominator}
    for category in REBOOK_CATEGORIES + ["other"]:
        row[category] = ratio(int((values == category).sum()), denominator)
    signal_count = int(values.isin(REBOOK_SIGNAL_CATEGORIES).sum())
    row["has_signal"] = ratio(signal_count, denominator)
    row["no_signal"] = ratio(denominator - signal_count, denominator)
    return row


def rebook_split(
    clean_path: Path = CLEAN_PATH,
    items_path: Path = ITEMS_PATH,
    output_dir: Path = TABLE_DIR,
    evidence_dir: Path = EVIDENCE_DIR,
) -> pd.DataFrame:
    """Report rebook-evidence categories per star band and source."""
    relevant = relevant_items(load_analysis_frame(items_path, clean_path))
    groups: list[tuple[str, str, pd.DataFrame]] = [("overall", "all", relevant)]
    groups.extend(iter_band_groups(relevant))
    groups.extend(iter_source_groups(relevant))
    table = pd.DataFrame(
        [rebook_row(split, group, subset) for split, group, subset in groups],
        columns=REBOOK_COLUMNS,
    )
    notes = [
        "Star bands are `1-2`, `3`, `4-5`, and `not_rated`; not-rated sources include Reddit, YouTube, and investor documents.",
        "Every category is shown as `category_count / denominator_n`; `has_signal` combines explicit and implied categories.",
        BIAS_NOTE,
    ]
    save_outputs("rebook_split", table, build_markdown("Rebook split", table, notes), output_dir, evidence_dir)
    return table


def bias_row(split: str, group: str, subset: pd.DataFrame) -> dict[str, Any]:
    """Build one public-data bias table row."""
    denominator = len(subset)
    rated = subset[subset["_star_label"] != NOT_RATED]
    rated_n = len(rated)
    one_two_n = int(rated["_star_label"].isin(["1", "2"]).sum())
    four_five = rated[rated["_star_label"].isin(["4", "5"])]
    four_five_n = len(four_five)
    silent_n = int((~four_five["rebook_evidence"].map(has_rebook_signal).astype(bool)).sum())
    not_rated_n = denominator - rated_n
    return {
        "split": split,
        "group": group,
        "n": int(denominator),
        "rated": ratio(rated_n, denominator),
        "one_two_star": ratio(one_two_n, rated_n),
        "one_two_star_pct": percent(one_two_n, rated_n),
        "four_five_star": ratio(four_five_n, denominator),
        "four_five_no_signal": ratio(silent_n, four_five_n),
        "four_five_no_signal_pct": percent(silent_n, four_five_n),
        "not_rated": ratio(not_rated_n, denominator),
        "not_rated_pct": percent(not_rated_n, denominator),
    }


def build_bias_text(row: dict[str, Any]) -> str:
    """Write the short bias note from one overall row."""
    return (
        f"Negativity bias: {row['one_two_star']} rated booking-relevant items are 1-2 star "
        f"({row['one_two_star_pct']}). Silent-churner gap: {row['four_five_no_signal']} "
        f"4-5 star items have no rebook signal ({row['four_five_no_signal_pct']}), and "
        f"{row['not_rated']} booking-relevant items are not rated ({row['not_rated_pct']}). "
        "Public posts over-represent complaints and customers who churn quietly leave no trace."
    )


def bias_note(
    clean_path: Path = CLEAN_PATH,
    items_path: Path = ITEMS_PATH,
    output_dir: Path = TABLE_DIR,
    evidence_dir: Path = EVIDENCE_DIR,
) -> pd.DataFrame:
    """Report negativity bias and the silent-churner gap with source splits."""
    relevant = relevant_items(load_analysis_frame(items_path, clean_path))
    groups: list[tuple[str, str, pd.DataFrame]] = [("overall", "all", relevant)]
    groups.extend(iter_source_groups(relevant))
    table = pd.DataFrame(
        [bias_row(split, group, subset) for split, group, subset in groups],
        columns=BIAS_COLUMNS,
    )
    notes = [
        build_bias_text(table.iloc[0].to_dict()),
        "`one_two_star` uses rated items as the denominator; `four_five_no_signal` uses 4-5 star items; `not_rated` uses booking-relevant items.",
        BIAS_NOTE,
    ]
    save_outputs("bias_note", table, build_markdown("Bias note", table, notes), output_dir, evidence_dir)
    return table


def main() -> None:
    """Run all analysis functions and print their output shapes."""
    tables = {
        "source_volume": source_volume(),
        "signal_rate": signal_rate(),
        "rebook_split": rebook_split(),
        "bias_note": bias_note(),
    }
    for name, table in tables.items():
        print(f"{name}: {len(table)} rows")
        print(f"  table: {TABLE_DIR / f'{name}.csv'}")
        print(f"  evidence: {EVIDENCE_DIR / f'{name}.md'}")


if __name__ == "__main__":
    main()
