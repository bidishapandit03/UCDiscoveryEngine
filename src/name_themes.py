"""Name clustered themes with Gemini and build review outputs."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any, Literal

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, field_validator

if __package__:
    from .cluster import LIMITATION
    from .embed import FIELDS
    from .llm import call_json, get_default_model, get_provider, get_stats, reset_stats
else:
    from cluster import LIMITATION
    from embed import FIELDS
    from llm import call_json, get_default_model, get_provider, get_stats, reset_stats

ROOT = Path(__file__).resolve().parents[1]
THEMES_DIR = ROOT / "data" / "extracted" / "themes"
EMBEDDINGS_DIR = ROOT / "data" / "extracted" / "embeddings"
THEMES_JSON = ROOT / "data" / "extracted" / "themes.json"
REVIEW_CSV = THEMES_DIR / "theme_review.csv"
FAILURES_JSONL = THEMES_DIR / "naming_failures.jsonl"
PROMPT_PATH = ROOT / "prompts" / "theme_naming.txt"
MIN_ROWS = 30
SMALL_N = 15
QUOTES_PER_CLUSTER = 3
REVIEW_COLUMNS = [
    "field",
    "cluster",
    "gemini_name",
    "definition",
    "my_name",
    "verdict",
    "sample_fit_count",
    "notes",
]
STAR_BANDS = ["1-2", "3", "4-5", "not_rated"]
STOPWORDS = {
    "a",
    "about",
    "after",
    "all",
    "also",
    "am",
    "an",
    "and",
    "any",
    "are",
    "as",
    "at",
    "be",
    "because",
    "been",
    "before",
    "but",
    "by",
    "can",
    "could",
    "did",
    "do",
    "does",
    "for",
    "from",
    "get",
    "got",
    "had",
    "has",
    "have",
    "he",
    "her",
    "him",
    "his",
    "i",
    "if",
    "in",
    "is",
    "it",
    "its",
    "just",
    "me",
    "my",
    "no",
    "not",
    "of",
    "on",
    "or",
    "our",
    "she",
    "should",
    "so",
    "than",
    "that",
    "the",
    "their",
    "them",
    "then",
    "there",
    "they",
    "this",
    "to",
    "too",
    "us",
    "very",
    "was",
    "we",
    "were",
    "what",
    "when",
    "which",
    "who",
    "will",
    "with",
    "would",
    "you",
    "your",
}


class ThemeName(BaseModel):
    """Validated theme-naming response from Gemini."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1)
    definition: str = Field(min_length=1)
    coherent: bool
    split_suggestion: str = ""
    confidence: Literal["high", "medium", "low"]

    @field_validator("coherent", mode="before")
    @classmethod
    def coerce_coherent(cls, value: Any) -> Any:
        """Accept common string forms of a boolean."""
        if isinstance(value, str) and value.strip().casefold() in {"true", "false"}:
            return value.strip().casefold() == "true"
        return value

    @field_validator("split_suggestion", mode="before")
    @classmethod
    def coerce_split_suggestion(cls, value: Any) -> Any:
        """Convert null split suggestions to an empty string."""
        return "" if value is None else value

    @field_validator("confidence", mode="before")
    @classmethod
    def coerce_confidence(cls, value: Any) -> Any:
        """Normalise confidence labels to lowercase."""
        if isinstance(value, str):
            return value.strip().casefold()
        return value


THEME_SCHEMA = ThemeName.model_json_schema()


def parse_args() -> argparse.Namespace:
    """Parse input, output, prompt, and failure paths."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--themes-dir", type=Path, default=THEMES_DIR)
    parser.add_argument("--embeddings-dir", type=Path, default=EMBEDDINGS_DIR)
    parser.add_argument("--prompt", type=Path, default=PROMPT_PATH)
    parser.add_argument("--output", type=Path, default=THEMES_JSON)
    parser.add_argument("--review", type=Path, default=REVIEW_CSV)
    parser.add_argument("--failures", type=Path, default=FAILURES_JSONL)
    return parser.parse_args()


def load_prompt(path: Path) -> str:
    """Read the theme-naming system prompt."""
    return path.read_text(encoding="utf-8").strip()


def load_rows(path: Path) -> pd.DataFrame:
    """Load one field's embedding metadata rows as strings."""
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def load_json(path: Path) -> dict[str, Any]:
    """Load one JSON object from disk."""
    return json.loads(path.read_text(encoding="utf-8"))


def load_clusters(path: Path) -> pd.DataFrame:
    """Load cluster assignments for one field."""
    return pd.read_csv(path, dtype={"id": str})


def display_value(value: Any) -> str:
    """Return a compact non-empty metadata value."""
    text = str(value if value is not None else "").strip()
    return text if text and text.casefold() not in {"nan", "none", "null"} else "not_mentioned"


def star_band(value: Any) -> str:
    """Map a rating to 1-2, 3, 4-5, or not_rated."""
    text = display_value(value)
    if text == "not_mentioned":
        return "not_rated"
    try:
        rating = int(float(text))
    except (TypeError, ValueError, OverflowError):
        return "not_rated"
    if 1 <= rating <= 2:
        return "1-2"
    if rating == 3:
        return "3"
    if 4 <= rating <= 5:
        return "4-5"
    return "not_rated"


def build_split(
    values: pd.Series, denominator: int, fixed_order: list[str] | None = None
) -> dict[str, dict[str, Any]]:
    """Return count, percentage, display label, and small-n flag per split."""
    counts = Counter(str(value) for value in values)
    keys = list(fixed_order or [])
    keys.extend(key for key in sorted(counts) if key not in keys)
    result: dict[str, dict[str, Any]] = {}
    for key in keys:
        count = counts.get(key, 0)
        percent = round((100.0 * count / denominator), 1) if denominator else 0.0
        entry: dict[str, Any] = {
            "count": count,
            "percent": percent,
            "display": f"{count} ({percent:.1f}%)",
        }
        if count < SMALL_N:
            entry["flag"] = "small n"
        result[key] = entry
    return result


def quote_record(row: pd.Series) -> dict[str, str]:
    """Build a verbatim quote record from one metadata row."""
    return {
        "id": str(row.get("id", "")),
        "source_type": str(row.get("source_type", "")),
        "text": str(row.get("text", "")),
    }


def cluster_quotes(
    sample_cluster: dict[str, Any], cluster_rows: pd.DataFrame, limit: int = QUOTES_PER_CLUSTER
) -> list[dict[str, str]]:
    """Return verbatim quotes from sampled ids, then cluster rows."""
    rows_by_id = {str(row["id"]): row for _, row in cluster_rows.iterrows()}
    quotes: list[dict[str, str]] = []
    seen: set[str] = set()
    sampled = list(sample_cluster.get("representatives", [])) + list(
        sample_cluster.get("edges", [])
    )
    for sample in sampled:
        quote_id = str(sample.get("id", ""))
        if quote_id in seen or quote_id not in rows_by_id:
            continue
        seen.add(quote_id)
        quotes.append(quote_record(rows_by_id[quote_id]))
        if len(quotes) >= limit:
            return quotes
    for _, row in cluster_rows.iterrows():
        quote_id = str(row.get("id", ""))
        if quote_id in seen:
            continue
        seen.add(quote_id)
        quotes.append(quote_record(row))
        if len(quotes) >= limit:
            break
    return quotes


def build_user_payload(field: str, sample_cluster: dict[str, Any]) -> dict[str, Any]:
    """Build the quote payload sent to Gemini."""
    representatives = [
        str(quote.get("text", "")).strip()
        for quote in sample_cluster.get("representatives", [])
        if str(quote.get("text", "")).strip()
    ]
    edges = [
        str(quote.get("text", "")).strip()
        for quote in sample_cluster.get("edges", [])
        if str(quote.get("text", "")).strip()
    ]
    return {
        "field": field,
        "representative_quotes": representatives,
        "edge_quotes": edges,
    }


def name_cluster(prompt: str, payload: dict[str, Any]) -> tuple[ThemeName, dict[str, Any]]:
    """Call Gemini once and validate its theme-naming response."""
    raw = call_json(
        prompt,
        json.dumps(payload, ensure_ascii=False),
        response_schema=THEME_SCHEMA,
    )
    try:
        return ThemeName.model_validate(raw), raw
    except Exception as exc:
        setattr(exc, "raw_response", raw)
        raise


def build_cluster_record(
    field: str,
    field_size: int,
    sample_cluster: dict[str, Any],
    cluster_rows: pd.DataFrame,
    response: ThemeName,
) -> dict[str, Any]:
    """Build one reviewed cluster record for themes.json."""
    size = len(cluster_rows)
    share_percent = round((100.0 * size / field_size), 1) if field_size else 0.0
    return {
        "field": field,
        "cluster": int(sample_cluster["cluster"]),
        "gemini_name": response.name,
        "definition": response.definition,
        "coherent": response.coherent,
        "split_suggestion": response.split_suggestion,
        "confidence": response.confidence,
        "size": size,
        "field_items": field_size,
        "share_percent": share_percent,
        "share": f"{size}/{field_size} ({share_percent:.1f}%)",
        "quotes": cluster_quotes(sample_cluster, cluster_rows),
        "splits": {
            "source_type": build_split(
                cluster_rows["source_type"].map(display_value), size
            ),
            "star_band": build_split(
                cluster_rows["star_rating"].map(star_band), size, STAR_BANDS
            ),
            "category": build_split(cluster_rows["category"].map(display_value), size),
            "rebooked": build_split(cluster_rows["rebooked"].map(display_value), size),
            "rebook_evidence": build_split(
                cluster_rows["rebook_evidence"].map(display_value), size
            ),
        },
    }


def failure_record(
    field: str,
    sample_cluster: dict[str, Any],
    payload: dict[str, Any],
    raw: dict[str, Any] | None,
    exc: Exception,
) -> dict[str, Any]:
    """Build one JSONL failure record for a cluster."""
    return {
        "field": field,
        "cluster": int(sample_cluster["cluster"]),
        "size": int(sample_cluster.get("size", 0)),
        "error_type": type(exc).__name__,
        "error": str(exc),
        "representative_quotes": payload.get("representative_quotes", []),
        "edge_quotes": payload.get("edge_quotes", []),
        "cluster_data": sample_cluster,
        "raw_response": raw,
    }


def append_failure(path: Path, record: dict[str, Any]) -> None:
    """Append one failure record to a JSONL file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")


def load_field_frame(
    rows_path: Path, clusters_path: Path
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Join cluster assignments to metadata rows for one field."""
    rows = load_rows(rows_path)
    clusters = load_clusters(clusters_path)
    clusters["cluster"] = clusters["cluster"].astype(int)
    missing = ~clusters["id"].isin(rows["id"])
    if missing.any():
        raise RuntimeError(f"{int(missing.sum())} cluster ids are missing from {rows_path}")
    joined = clusters[["id", "cluster"]].merge(
        rows, on="id", how="left", validate="one_to_one"
    )
    return rows, joined


def process_field(
    field: str,
    rows: pd.DataFrame,
    samples: dict[str, Any],
    joined: pd.DataFrame,
    prompt: str,
    failures_path: Path,
) -> tuple[list[dict[str, Any]], int]:
    """Name every sampled cluster for one field."""
    field_size = len(rows)
    groups = {int(cluster): group for cluster, group in joined.groupby("cluster", sort=True)}
    records: list[dict[str, Any]] = []
    failures = 0
    for sample_cluster in samples.get("clusters", []):
        cluster_id = int(sample_cluster["cluster"])
        cluster_rows = groups.get(cluster_id)
        if cluster_rows is None or cluster_rows.empty:
            print(f"  cluster {cluster_id}: skipped, no metadata rows")
            continue
        payload = build_user_payload(field, sample_cluster)
        raw: dict[str, Any] | None = None
        try:
            response, raw = name_cluster(prompt, payload)
        except Exception as exc:
            raw = getattr(exc, "raw_response", raw)
            append_failure(
                failures_path,
                failure_record(field, sample_cluster, payload, raw, exc),
            )
            failures += 1
            print(f"  cluster {cluster_id}: FAILED {type(exc).__name__}")
            continue
        record = build_cluster_record(field, field_size, sample_cluster, cluster_rows, response)
        records.append(record)
        print(
            f"  cluster {cluster_id} n={record['size']}: "
            f"{record['gemini_name']} ({record['confidence']})"
        )
    return records, failures


def normalise_phrase(text: str) -> str:
    """Lowercase and strip punctuation from a phrase."""
    cleaned = re.sub(r"[^a-z0-9\s]", " ", text.casefold())
    return re.sub(r"\s+", " ", cleaned).strip()


def common_phrases(texts: pd.Series, limit: int = 10) -> list[tuple[str, int]]:
    """Return common normalized full texts or word phrases."""
    normalised = [normalise_phrase(str(text)) for text in texts]
    full_counts = Counter(text for text in normalised if text)
    counts = Counter(full_counts)
    ngram_counts: Counter[str] = Counter()
    for text in normalised:
        words = text.split()
        for width in range(2, min(5, len(words)) + 1):
            for start in range(len(words) - width + 1):
                phrase_words = words[start : start + width]
                if phrase_words[0] in STOPWORDS or phrase_words[-1] in STOPWORDS:
                    continue
                ngram_counts[" ".join(phrase_words)] += 1
    for phrase, count in ngram_counts.items():
        counts[phrase] = max(counts[phrase], count)
    return counts.most_common(limit)


def process_small_field(field: str, rows: pd.DataFrame) -> dict[str, Any]:
    """Summarize a field that is too small to cluster without an LLM call."""
    phrases = [{"phrase": phrase, "count": count} for phrase, count in common_phrases(rows["text"])]
    quotes = [quote_record(row) for _, row in rows.head(QUOTES_PER_CLUSTER).iterrows()]
    return {
        "field": field,
        "n": int(len(rows)),
        "top_phrases": phrases,
        "example_quotes": quotes,
    }


def write_outputs(
    output_path: Path,
    review_path: Path,
    clusters: list[dict[str, Any]],
    unclustered: list[dict[str, Any]],
) -> None:
    """Write themes.json and the manual-review CSV."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    review_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "limitation": LIMITATION,
        "clusters": clusters,
        "unclustered_fields": unclustered,
    }
    output_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    review_rows = [
        {
            "field": record["field"],
            "cluster": record["cluster"],
            "gemini_name": record["gemini_name"],
            "definition": record["definition"],
            "my_name": "",
            "verdict": "",
            "sample_fit_count": "",
            "notes": "",
        }
        for record in clusters
    ]
    pd.DataFrame(review_rows, columns=REVIEW_COLUMNS).to_csv(review_path, index=False)


def print_summary(
    cluster_count: int,
    unclustered_count: int,
    failures: int,
    stats: dict[str, int],
    output_path: Path,
    review_path: Path,
    failures_path: Path,
) -> None:
    """Print a concise naming-run summary."""
    print("Theme naming summary")
    print(f"provider={get_provider()}")
    print(f"model={get_default_model()}")
    print(f"clusters_named={cluster_count}")
    print(f"unclustered_fields={unclustered_count}")
    print(f"failures={failures}")
    print(f"cache_hits={stats.get('cache_hits', 0)}")
    print(f"api_calls={stats.get('api_calls', 0)}")
    print(f"themes={output_path}")
    print(f"review={review_path}")
    print(f"failures_file={failures_path}")


def main() -> None:
    """Name all clustered fields and write theme review artifacts."""
    args = parse_args()
    prompt = load_prompt(args.prompt)
    reset_stats()
    clusters: list[dict[str, Any]] = []
    unclustered: list[dict[str, Any]] = []
    failures = 0
    for field in FIELDS:
        rows_path = args.embeddings_dir / f"{field}_rows.csv"
        print(f"\n=== {field} ===")
        if not rows_path.exists():
            print("Skipping: metadata rows not found")
            continue
        rows = load_rows(rows_path)
        print(f"field_items={len(rows)}")
        if len(rows) < MIN_ROWS:
            unclustered.append(process_small_field(field, rows))
            print("Not clustered: listed top phrases and examples")
            continue
        samples_path = args.themes_dir / f"{field}_samples.json"
        clusters_path = args.themes_dir / f"{field}_clusters.csv"
        if not samples_path.exists() or not clusters_path.exists():
            print("Skipping: cluster outputs not found")
            continue
        samples = load_json(samples_path)
        field_rows, joined = load_field_frame(rows_path, clusters_path)
        records, field_failures = process_field(
            field, field_rows, samples, joined, prompt, args.failures
        )
        clusters.extend(records)
        failures += field_failures
    write_outputs(args.output, args.review, clusters, unclustered)
    print_summary(
        len(clusters),
        len(unclustered),
        failures,
        get_stats(),
        args.output,
        args.review,
        args.failures,
    )


if __name__ == "__main__":
    main()
