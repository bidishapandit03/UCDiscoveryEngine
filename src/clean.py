"""Merge raw sources into one deduplicated parquet table."""

import argparse
import hashlib
import json
import logging
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any, Iterator

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

if __package__:
    from .schema import SourceType
else:
    from schema import SourceType

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT_DIR = ROOT / "data" / "raw"
DEFAULT_OUTPUT = ROOT / "data" / "clean" / "all.parquet"
COLUMNS = ("id", "source_type", "date", "text", "star_rating", "url_or_ref")
MIN_WORDS = 5
MIN_CHARS = 30
MIN_ALPHA_RATIO = 0.35
NEAR_DUPLICATE_THRESHOLD = 0.94
VECTOR_CHUNK_SIZE = 256
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", re.IGNORECASE)
HANDLE_RE = re.compile(r"(?<![\w/])(?:u/|/u/|@)[A-Za-z0-9_-]{2,30}", re.IGNORECASE)
PHONE_RE = re.compile(r"(?<!\d)(?:\+?91[\s-]*)?[6-9]\d{4}[\s-]?\d{5}(?!\d)")
PLACEHOLDER_RE = re.compile(r"\[(?:email|handle|phone) redacted\]")
REPEAT_RE = re.compile(r"(.)\1{9,}")
URL_RE = re.compile(r"https?://|www\.", re.IGNORECASE)
SPAM_RE = re.compile(
    r"\b(?:buy followers|free recharge|click here|link in bio|subscribe to my channel|"
    r"dm me|whatsapp me|contact me|promo ?code|coupon code)\b",
    re.IGNORECASE,
)

logger = logging.getLogger(__name__)


def read_jsonl(path: Path) -> Iterator[dict[str, Any]]:
    """Yield JSON objects from one JSONL file, skipping malformed lines."""
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                logger.warning("Skipping malformed JSON at %s:%d", path, line_number)


def clean_text(value: Any) -> str:
    """Normalise whitespace and remove emails, handles, and phone numbers."""
    text = unicodedata.normalize("NFKC", str(value or ""))
    text = EMAIL_RE.sub("[email redacted]", text)
    text = HANDLE_RE.sub("[handle redacted]", text)
    text = PHONE_RE.sub("[phone redacted]", text)
    return " ".join(text.split())


def normalise_date(value: Any) -> str | None:
    """Return an ISO UTC timestamp for a supported date value."""
    if value is None or value == "":
        return None
    try:
        timestamp = pd.Timestamp(value)
    except (ValueError, TypeError):
        return None
    if pd.isna(timestamp):
        return None
    if timestamp.tzinfo is None:
        timestamp = timestamp.tz_localize("UTC")
    return timestamp.tz_convert("UTC").isoformat()


def normalise_rating(value: Any) -> int | None:
    """Return a 1-5 star rating or None for unrated sources."""
    try:
        rating = int(value)
    except (TypeError, ValueError):
        return None
    return rating if 1 <= rating <= 5 else None


def url_or_ref(row: dict[str, Any], source_type: str) -> str:
    """Return a public URL or stable source identifier for a row."""
    for field in ("url", "item_id"):
        value = row.get(field)
        if value:
            return clean_text(value)
    for field in ("app_id", "video_id", "subreddit", "query"):
        value = row.get(field)
        if value:
            return f"{source_type}:{clean_text(value)}"
    return source_type


def normalise_row(row: dict[str, Any]) -> dict[str, Any] | None:
    """Map one raw item to the clean schema, or drop it."""
    try:
        source_type = SourceType(str(row.get("source_type") or "")).value
    except ValueError:
        return None
    text = clean_text(row.get("text"))
    if not text:
        return None
    return {
        "id": "",
        "source_type": source_type,
        "date": normalise_date(row.get("date")),
        "text": text,
        "star_rating": normalise_rating(row.get("star_rating")),
        "url_or_ref": url_or_ref(row, source_type),
    }


def load_rows(input_dir: Path) -> list[dict[str, Any]]:
    """Load and normalise all JSONL files in a directory."""
    rows: list[dict[str, Any]] = []
    for path in sorted(input_dir.glob("*.jsonl")):
        kept = 0
        for raw in read_jsonl(path):
            normalised = normalise_row(raw)
            if normalised is not None:
                rows.append(normalised)
                kept += 1
        logger.info("Loaded %d rows from %s", kept, path.name)
    return rows


def is_short_or_spam(text: str) -> bool:
    """Return True for short, placeholder-heavy, URL-only, or promotional text."""
    if len(text) < MIN_CHARS or len(text.split()) < MIN_WORDS:
        return True
    if REPEAT_RE.search(text) or URL_RE.search(text) or SPAM_RE.search(text):
        return True
    if len(PLACEHOLDER_RE.findall(text)) > 2:
        return True
    alpha_ratio = sum(character.isalpha() for character in text) / len(text)
    return alpha_ratio < MIN_ALPHA_RATIO


def fingerprint(text: str) -> str:
    """Return a stable lowercase fingerprint for duplicate detection."""
    return " ".join(text.casefold().split())


def drop_exact_duplicates(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Drop rows with identical cleaned text."""
    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    for row in rows:
        key = fingerprint(row["text"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(row)
    return unique


def near_duplicate_indices(texts: list[str]) -> set[int]:
    """Return indices of texts that closely match an earlier text."""
    if len(texts) < 2:
        return set()
    vectorizer = TfidfVectorizer(
        analyzer="char_wb",
        ngram_range=(3, 5),
        min_df=1,
        sublinear_tf=True,
        dtype=np.float32,
    )
    try:
        matrix = vectorizer.fit_transform(texts)
    except ValueError:
        return set()
    duplicates: set[int] = set()
    for start in range(0, len(texts), VECTOR_CHUNK_SIZE):
        stop = min(start + VECTOR_CHUNK_SIZE, len(texts))
        scores = (matrix[start:stop] @ matrix.T).toarray()
        for local, index in enumerate(range(start, stop)):
            if index in duplicates:
                continue
            for candidate in np.flatnonzero(scores[local] >= NEAR_DUPLICATE_THRESHOLD):
                candidate_index = int(candidate)
                if candidate_index > index:
                    duplicates.add(candidate_index)
    return duplicates


def drop_near_duplicates(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Drop near-duplicate rows using character TF-IDF similarity."""
    duplicates = near_duplicate_indices([row["text"] for row in rows])
    return [row for index, row in enumerate(rows) if index not in duplicates]


def assign_ids(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Assign deterministic IDs to the final rows."""
    for row in rows:
        payload = json.dumps(
            [row["source_type"], row["date"], row["text"], row["url_or_ref"]],
            ensure_ascii=False,
            separators=(",", ":"),
        )
        row["id"] = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]
    return rows


def print_counts(rows: list[dict[str, Any]], label: str) -> None:
    """Print row counts per source for a processing stage."""
    counts = Counter(row["source_type"] for row in rows)
    print(f"{label}:")
    for source, count in sorted(counts.items()):
        print(f"  {source}: {count}")
    print(f"  TOTAL: {len(rows)}")


def write_parquet(rows: list[dict[str, Any]], output: Path) -> pd.DataFrame:
    """Write the final rows to parquet and return the written frame."""
    frame = pd.DataFrame(rows, columns=list(COLUMNS))
    frame["star_rating"] = frame["star_rating"].astype("Int64")
    output.parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(output, index=False, engine="pyarrow")
    return frame


def parse_args() -> argparse.Namespace:
    """Parse command line options."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def main() -> None:
    """Run the cleaner from the command line."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    rows = load_rows(args.input_dir)
    print_counts(rows, "BEFORE")
    kept = [row for row in rows if not is_short_or_spam(row["text"])]
    kept = drop_exact_duplicates(kept)
    kept = drop_near_duplicates(kept)
    frame = write_parquet(assign_ids(kept), args.output)
    print_counts(frame.to_dict("records"), "AFTER")
    print(f"WROTE: {args.output}")


if __name__ == "__main__":
    main()
