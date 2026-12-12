"""Cluster embedded field texts with scikit-learn KMeans."""

import argparse
import json
import math
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score

if __package__:
    from .embed import FIELDS
else:
    from embed import FIELDS

ROOT = Path(__file__).resolve().parents[1]
EMBEDDINGS_DIR = ROOT / "data" / "extracted" / "embeddings"
THEMES_DIR = ROOT / "data" / "extracted" / "themes"
MIN_ROWS = 30
K_MIN = 4
K_MAX = 10
N_INIT = 10
BASE_RANDOM_STATE = 42
STABILITY_SEEDS = (0, 7, 101)
STABILITY_THRESHOLD = 0.6
REPRESENTATIVES_PER_CLUSTER = 8
EDGES_PER_CLUSTER = 4
EDGE_FRACTION = 0.3
LIMITATION = (
    "Public posts over-represent bad experiences, and silent churners leave no trace. "
    "Treat these clusters as patterns in public text, not population estimates."
)


def parse_args() -> argparse.Namespace:
    """Parse clustering paths and optional k."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--k", type=int)
    parser.add_argument("--field", action="append", dest="fields")
    parser.add_argument("--embeddings-dir", type=Path, default=EMBEDDINGS_DIR)
    parser.add_argument("--output-dir", type=Path, default=THEMES_DIR)
    return parser.parse_args()


def python_value(value: Any) -> Any:
    """Convert numpy scalars and pandas blanks to JSON-safe values."""
    if value is None:
        return ""
    if isinstance(value, np.generic):
        return value.item()
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return value


def star_bucket(value: Any) -> str:
    """Return a 1-5 star bucket or not_rated for blank values."""
    text = str(python_value(value)).strip()
    if not text or text.casefold() in {"nan", "none", "null"}:
        return "not_rated"
    try:
        rating = int(float(text))
    except (TypeError, ValueError, OverflowError):
        return "not_rated"
    return str(rating) if 1 <= rating <= 5 else "not_rated"


def load_field(
    field: str, embeddings_dir: Path
) -> tuple[np.ndarray, pd.DataFrame]:
    """Load one field's vectors and metadata rows."""
    vectors = np.load(embeddings_dir / f"{field}.npy")
    rows = pd.read_csv(embeddings_dir / f"{field}_rows.csv", dtype=str, keep_default_na=False)
    if vectors.ndim != 2 or vectors.shape[0] != len(rows):
        raise RuntimeError(f"vector/row mismatch for {field}")
    if "text" not in rows.columns or "id" not in rows.columns:
        raise RuntimeError(f"missing id/text columns for {field}")
    return vectors, rows


def candidate_ks(n_rows: int) -> list[int]:
    """Return valid KMeans k values under the n/8 cap."""
    cap = min(K_MAX, n_rows // 8)
    if cap < K_MIN:
        return []
    return list(range(K_MIN, cap + 1))


def requested_k_allowed(requested: int, n_rows: int) -> bool:
    """Allow explicit k overrides within a safe row-based cap."""
    return K_MIN <= requested <= max(K_MIN, n_rows // 8)


def score_ks(vectors: np.ndarray, ks: list[int]) -> dict[int, float]:
    """Score each k with KMeans and silhouette score."""
    scores: dict[int, float] = {}
    for k in ks:
        labels = KMeans(n_clusters=k, random_state=BASE_RANDOM_STATE, n_init=N_INIT).fit_predict(vectors)
        scores[k] = float(silhouette_score(vectors, labels))
    return scores


def print_score_table(scores: dict[int, float]) -> None:
    """Print one silhouette-score table."""
    print(f"{'k':>3} {'silhouette':>12}")
    for k, score in sorted(scores.items()):
        print(f"{k:>3} {score:>12.4f}")


def choose_k(scores: dict[int, float], requested: int | None, n_rows: int) -> int:
    """Return the requested k or the highest-silhouette k."""
    best = max(scores, key=lambda k: scores[k])
    if requested is None:
        print(f"Default k (highest silhouette): {best} (score={scores[best]:.4f})")
        return best
    if requested in scores:
        print(
            f"Using --k={requested}; highest silhouette was k={best} (score={scores[best]:.4f})"
        )
        return requested
    if requested_k_allowed(requested, n_rows):
        print(
            f"Using --k={requested} override; highest silhouette was k={best} "
            f"(score={scores[best]:.4f})"
        )
        return requested
    allowed = ", ".join(str(k) for k in sorted(scores))
    raise RuntimeError(f"--k={requested} is not allowed; valid k values: {allowed}")


def fit_kmeans(vectors: np.ndarray, k: int, random_state: int) -> KMeans:
    """Fit KMeans with the fixed project settings."""
    return KMeans(n_clusters=k, random_state=random_state, n_init=N_INIT).fit(vectors)


def centroid_distances(
    vectors: np.ndarray, labels: np.ndarray, centers: np.ndarray
) -> np.ndarray:
    """Return each row's distance to its assigned centroid."""
    return np.linalg.norm(vectors - centers[labels], axis=1)


def counts_map(values: pd.Series) -> dict[str, int]:
    """Return sorted string-keyed counts for one metadata column."""
    counts = Counter(str(python_value(value)) for value in values)
    return dict(sorted(counts.items()))


def sample_entry(row: pd.Series, distance: float) -> dict[str, Any]:
    """Build one JSON-safe sample entry."""
    return {
        "id": str(python_value(row.get("id", ""))),
        "source_type": str(python_value(row.get("source_type", ""))),
        "star_rating": star_bucket(row.get("star_rating", "")),
        "category": str(python_value(row.get("category", ""))),
        "rebooked": str(python_value(row.get("rebooked", ""))),
        "rebook_evidence": str(python_value(row.get("rebook_evidence", ""))),
        "text": str(python_value(row.get("text", ""))),
        "distance_to_centroid": round(float(distance), 6),
    }


def sample_indices(distances: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return closest representative indices and random edge indices."""
    order = np.argsort(distances)
    representative_indices = order[: min(REPRESENTATIVES_PER_CLUSTER, len(order))]
    edge_pool_size = max(1, math.ceil(len(order) * EDGE_FRACTION))
    edge_pool = order[::-1][:edge_pool_size]
    representative_set = set(representative_indices.tolist())
    unused_edges = np.array(
        [index for index in edge_pool if int(index) not in representative_set], dtype=int
    )
    if unused_edges.size == 0:
        unused_edges = edge_pool
    count = min(EDGES_PER_CLUSTER, len(unused_edges))
    rng = np.random.default_rng(BASE_RANDOM_STATE)
    edge_indices = rng.choice(unused_edges, size=count, replace=False)
    return representative_indices, edge_indices


def build_samples(
    field: str,
    k: int,
    rows: pd.DataFrame,
    labels: np.ndarray,
    distances: np.ndarray,
) -> dict[str, Any]:
    """Build the per-cluster representative and edge sample payload."""
    clusters: list[dict[str, Any]] = []
    for cluster in range(k):
        positions = np.flatnonzero(labels == cluster)
        cluster_rows = rows.iloc[positions]
        cluster_distances = distances[positions]
        representatives, edges = sample_indices(cluster_distances)
        clusters.append(
            {
                "cluster": int(cluster),
                "size": int(len(positions)),
                "source_counts": counts_map(cluster_rows["source_type"]),
                "star_rating_counts": counts_map(cluster_rows["star_rating"].map(star_bucket)),
                "representatives": [
                    sample_entry(cluster_rows.iloc[int(position)], cluster_distances[int(position)])
                    for position in representatives
                ],
                "edges": [
                    sample_entry(cluster_rows.iloc[int(position)], cluster_distances[int(position)])
                    for position in edges
                ],
            }
        )
    return {
        "field": field,
        "k": int(k),
        "random_state": BASE_RANDOM_STATE,
        "n_init": N_INIT,
        "limitation": LIMITATION,
        "clusters": clusters,
    }


def write_outputs(
    field: str,
    rows: pd.DataFrame,
    labels: np.ndarray,
    distances: np.ndarray,
    samples: dict[str, Any],
    output_dir: Path,
) -> None:
    """Write cluster assignments and sample JSON."""
    output_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        {
            "id": rows["id"].map(lambda value: str(python_value(value))),
            "cluster": labels.astype(int),
            "distance_to_centroid": distances,
            "text": rows["text"].map(lambda value: str(python_value(value))),
        }
    ).to_csv(output_dir / f"{field}_clusters.csv", index=False)
    (output_dir / f"{field}_samples.json").write_text(
        json.dumps(samples, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def print_stability(
    vectors: np.ndarray, base_labels: np.ndarray, k: int
) -> None:
    """Print adjusted Rand indices for three alternate random seeds."""
    scores = [
        adjusted_rand_score(base_labels, fit_kmeans(vectors, k, seed).labels_)
        for seed in STABILITY_SEEDS
    ]
    for seed, score in zip(STABILITY_SEEDS, scores):
        print(f"  seed {seed}: adjusted Rand index={score:.4f}")
    average = float(np.mean(scores))
    print(f"  average adjusted Rand index={average:.4f}")
    if average < STABILITY_THRESHOLD:
        print(f"WARNING: average adjusted Rand index below {STABILITY_THRESHOLD:.1f}; clusters are unstable")


def print_cluster_sizes(
    rows: pd.DataFrame, labels: np.ndarray
) -> None:
    """Print cluster sizes with source and star splits."""
    print("Cluster sizes:")
    for cluster in sorted(set(labels.tolist())):
        positions = np.flatnonzero(labels == cluster)
        cluster_rows = rows.iloc[positions]
        sources = counts_map(cluster_rows["source_type"])
        stars = counts_map(cluster_rows["star_rating"].map(star_bucket))
        print(f"  {cluster}: {len(positions)} rows; sources={sources}; stars={stars}")


def process_field(
    field: str,
    embeddings_dir: Path,
    output_dir: Path,
    requested_k: int | None,
) -> None:
    """Cluster one embedded field and write its outputs."""
    vectors, rows = load_field(field, embeddings_dir)
    n_rows = len(rows)
    print(f"\n=== {field} (n={n_rows}) ===")
    if n_rows < MIN_ROWS:
        print(f"Skipping: fewer than {MIN_ROWS} rows")
        return
    ks = candidate_ks(n_rows)
    if not ks:
        print(f"Skipping: no k in {K_MIN}..{K_MAX} fits the n/8 cap")
        return
    scores = score_ks(vectors, ks)
    if requested_k is not None and requested_k_allowed(requested_k, n_rows) and requested_k not in scores:
        scores[requested_k] = float(
            silhouette_score(
                vectors,
                KMeans(
                    n_clusters=requested_k, random_state=BASE_RANDOM_STATE, n_init=N_INIT
                ).fit_predict(vectors),
            )
        )
    print_score_table(scores)
    k = choose_k(scores, requested_k, n_rows)
    model = fit_kmeans(vectors, k, BASE_RANDOM_STATE)
    labels = model.labels_
    distances = centroid_distances(vectors, labels, model.cluster_centers_)
    samples = build_samples(field, k, rows, labels, distances)
    write_outputs(field, rows, labels, distances, samples, output_dir)
    print(f"Wrote {output_dir / f'{field}_clusters.csv'}")
    print(f"Wrote {output_dir / f'{field}_samples.json'}")
    print("Stability check:")
    print_stability(vectors, labels, k)
    print_cluster_sizes(rows, labels)
    print(LIMITATION)


def main() -> None:
    """Cluster all eligible embedded fields."""
    args = parse_args()
    requested_fields = args.fields or list(FIELDS)
    unknown = [field for field in requested_fields if field not in FIELDS]
    if unknown:
        raise RuntimeError(f"unknown field(s): {', '.join(unknown)}")
    for field in requested_fields:
        vector_path = args.embeddings_dir / f"{field}.npy"
        rows_path = args.embeddings_dir / f"{field}_rows.csv"
        if not vector_path.exists() or not rows_path.exists():
            print(f"\n=== {field} ===\nSkipping: embedding files not found")
            continue
        process_field(field, args.embeddings_dir, args.output_dir, args.k)


if __name__ == "__main__":
    main()
