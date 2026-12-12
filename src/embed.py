"""Embed sparse extracted fields with a local sentence-transformers model."""

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

if __package__:
    from .schema import NOT_MENTIONED
else:
    from schema import NOT_MENTIONED

ROOT = Path(__file__).resolve().parents[1]
MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"
ITEMS_PATH = ROOT / "data" / "extracted" / "items.jsonl"
EMBEDDINGS_DIR = ROOT / "data" / "extracted" / "embeddings"
CACHE_DIR = EMBEDDINGS_DIR / "cache"
FIELDS = [
    "reason_rebooked_or_not",
    "unmet_need",
    "need_trigger",
    "post_service_expectation",
]
ROW_COLUMNS = [
    "id",
    "source_type",
    "star_rating",
    "category",
    "rebooked",
    "rebook_evidence",
    "text",
]
SIMILARITY_THRESHOLD = 0.97
BATCH_SIZE = 64


def parse_args() -> argparse.Namespace:
    """Parse embedding input and output paths."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--items", type=Path, default=ITEMS_PATH)
    parser.add_argument("--output-dir", type=Path, default=EMBEDDINGS_DIR)
    parser.add_argument("--cache-dir", type=Path, default=CACHE_DIR)
    return parser.parse_args()


def flatten_record(record: dict[str, Any]) -> dict[str, Any]:
    """Flatten a nested extracted item into one row."""
    flat = dict(record)
    nested = flat.pop("extracted", None)
    if isinstance(nested, dict):
        flat.update(nested)
    return flat


def load_items(path: Path) -> list[dict[str, Any]]:
    """Read extracted items from JSONL."""
    items: list[dict[str, Any]] = []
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
            items.append(flatten_record(record))
    return items


def is_booking(item: dict[str, Any]) -> bool:
    """Return True for rows marked as being about service booking."""
    value = item.get("is_about_service_booking")
    if isinstance(value, bool):
        return value
    return str(value).strip().casefold() in {"true", "1", "yes"}


def normalise_key(value: Any) -> str:
    """Normalise whitespace and case for duplicate detection."""
    return " ".join(str(value or "").casefold().split())


def is_empty(value: Any) -> bool:
    """Return True when a field has no labelled text."""
    return normalise_key(value) in {"", NOT_MENTIONED}


def build_row(item: dict[str, Any], field: str) -> dict[str, Any]:
    """Build one rows-CSV record for a field."""
    return {
        "id": str(item.get("id") or ""),
        "source_type": str(item.get("source_type") or ""),
        "star_rating": item.get("star_rating"),
        "category": str(item.get("category") or ""),
        "rebooked": str(item.get("rebooked") or ""),
        "rebook_evidence": str(item.get("rebook_evidence") or ""),
        "text": str(item.get(field) or "").strip(),
    }


def dedupe_exact(rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    """Drop duplicate texts after normalising whitespace and case."""
    seen: set[str] = set()
    kept: list[dict[str, Any]] = []
    for row in rows:
        key = normalise_key(row["text"])
        if key in seen:
            continue
        seen.add(key)
        kept.append(row)
    return kept, len(rows) - len(kept)


def cache_key(text: str) -> str:
    """Return the cache key for a model-and-text pair."""
    payload = json.dumps([MODEL_NAME, text], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def normalise_vector(vector: np.ndarray) -> np.ndarray:
    """Return an L2-normalised float32 vector."""
    result = np.asarray(vector, dtype=np.float32).reshape(-1)
    norm = float(np.linalg.norm(result))
    if norm:
        result = result / norm
    return result.astype(np.float32, copy=False)


def load_cached_vector(path: Path) -> np.ndarray | None:
    """Load a cached vector if it is a valid one-dimensional array."""
    if not path.exists():
        return None
    try:
        vector = np.load(path)
    except (OSError, ValueError):
        return None
    if vector.ndim != 1 or vector.size == 0:
        return None
    return normalise_vector(vector)


def load_model() -> Any:
    """Load the fixed multilingual sentence-transformers model."""
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise RuntimeError(
            "sentence-transformers is required; add it to requirements.txt and install it"
        ) from exc
    return SentenceTransformer(MODEL_NAME)


def embed_texts(
    texts: list[str], model: Any, cache_dir: Path
) -> np.ndarray:
    """Embed field texts, reading and writing per-text vector caches."""
    if not texts:
        return np.zeros((0, 0), dtype=np.float32)
    cache_dir.mkdir(parents=True, exist_ok=True)
    vectors: list[np.ndarray | None] = [None] * len(texts)
    missing: dict[str, list[int]] = {}
    for index, text in enumerate(texts):
        cached = load_cached_vector(cache_dir / f"{cache_key(text)}.npy")
        if cached is not None:
            vectors[index] = cached
        else:
            missing.setdefault(text, []).append(index)
    if missing:
        missing_texts = list(missing)
        encoded = model.encode(
            missing_texts,
            batch_size=BATCH_SIZE,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        for text, raw_vector in zip(missing_texts, encoded):
            vector = normalise_vector(raw_vector)
            path = cache_dir / f"{cache_key(text)}.npy"
            np.save(path, vector)
            for index in missing[text]:
                vectors[index] = vector
    return np.stack([normalise_vector(vector) for vector in vectors if vector is not None])


def drop_near_duplicates(
    rows: list[dict[str, Any]], vectors: np.ndarray
) -> tuple[list[dict[str, Any]], np.ndarray, int]:
    """Drop rows whose vector has cosine similarity above the threshold."""
    kept_rows: list[dict[str, Any]] = []
    kept_vectors: list[np.ndarray] = []
    for row, vector in zip(rows, vectors):
        if kept_vectors:
            similarities = np.asarray(kept_vectors) @ vector
            if bool(np.any(similarities > SIMILARITY_THRESHOLD)):
                continue
        kept_rows.append(row)
        kept_vectors.append(vector)
    kept_array = (
        np.stack(kept_vectors) if kept_vectors else np.zeros((0, vectors.shape[1] if vectors.ndim == 2 else 0), dtype=np.float32)
    )
    return kept_rows, kept_array, len(rows) - len(kept_rows)


def write_outputs(
    field: str, rows: list[dict[str, Any]], vectors: np.ndarray, output_dir: Path
) -> None:
    """Write one field's vectors and metadata rows."""
    output_dir.mkdir(parents=True, exist_ok=True)
    np.save(output_dir / f"{field}.npy", np.asarray(vectors, dtype=np.float32))
    pd.DataFrame(rows, columns=ROW_COLUMNS).to_csv(output_dir / f"{field}_rows.csv", index=False)


def process_field(
    field: str,
    items: list[dict[str, Any]],
    model: Any,
    output_dir: Path,
    cache_dir: Path,
) -> dict[str, int]:
    """Build, deduplicate, embed, and save one field."""
    rows: list[dict[str, Any]] = []
    dropped_empty = 0
    for item in items:
        if not is_booking(item):
            continue
        if is_empty(item.get(field)):
            dropped_empty += 1
            continue
        rows.append(build_row(item, field))
    exact_rows, dropped_exact = dedupe_exact(rows)
    vectors = embed_texts([row["text"] for row in exact_rows], model, cache_dir)
    kept_rows, kept_vectors, dropped_near = drop_near_duplicates(exact_rows, vectors)
    write_outputs(field, kept_rows, kept_vectors, output_dir)
    return {
        "rows_kept": len(kept_rows),
        "dropped_duplicates": dropped_exact + dropped_near,
        "dropped_exact": dropped_exact,
        "dropped_near": dropped_near,
        "dropped_empty": dropped_empty,
    }


def main() -> None:
    """Embed all configured fields and print per-field counts."""
    args = parse_args()
    items = load_items(args.items)
    model = load_model()
    for field in FIELDS:
        stats = process_field(field, items, model, args.output_dir, args.cache_dir)
        print(
            f"{field}: rows kept={stats['rows_kept']}, "
            f"dropped as duplicates={stats['dropped_duplicates']} "
            f"(exact={stats['dropped_exact']}, near={stats['dropped_near']}), "
            f"dropped as empty={stats['dropped_empty']}"
        )


if __name__ == "__main__":
    main()
