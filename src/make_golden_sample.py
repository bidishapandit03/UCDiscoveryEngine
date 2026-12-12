"""Build a deterministic blank golden-set sample for manual labelling."""

import argparse
import random
import re
from pathlib import Path

import pandas as pd

if __package__:
    from .schema import ExtractedItem
else:
    from schema import ExtractedItem

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "data" / "clean" / "all.parquet"
DEFAULT_OUTPUT = ROOT / "data" / "golden" / "golden_blank.csv"
DEFAULT_GOLDEN = ROOT / "data" / "golden" / "golden.csv"
DEFAULT_IDS = ROOT / "data" / "golden" / "ids.csv"
SEED = 42
TARGET_ROWS = 20
REVIEW_ROWS = 10
REVIEWS_PER_RATING = 2
REDDIT_ROWS = 4
YOUTUBE_ROWS = 4
HARD_ROWS = 2
MIN_WORDS = 20
MAX_WORDS = 300
SIGNAL_RE = re.compile(
    r"\b(?:again|rebook|re-book|rebooked|next time|switched|local|neighbour|neighbor|whatsapp)\b",
    re.IGNORECASE,
)
DEVANAGARI_RE = re.compile(r"[\u0900-\u097f]")
HINGLISH_RE = re.compile(
    r"\b(?:accha|acha|bahut|bhai|ghar|kal|aaj|nahi|hai|kharab|paise|paisa|seva|"
    r"didi|bhaiya|theek|thik|diya|liya|wala|wali|yaar|kya|kaise|kahan|kyunki)\b",
    re.IGNORECASE,
)
HARD_RE = re.compile(
    r"\b(?:app|crash|login|log in|otp|payment|refund|bug|glitch|website|"
    r"notification|update|install|subscription|coupon|promo|charges?)\b",
    re.IGNORECASE,
)
BLANK_SCHEMA_FIELDS = [
    name for name in ExtractedItem.model_fields if name not in {"source_type", "evidence_quote"}
]
OUTPUT_COLUMNS = ["id", "source_type", "text"] + BLANK_SCHEMA_FIELDS + [
    "evidence_quote",
    "confidence",
    "notes",
]


def parse_args() -> argparse.Namespace:
    """Parse input and output paths."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--golden", type=Path, default=DEFAULT_GOLDEN)
    parser.add_argument("--ids", type=Path, default=DEFAULT_IDS)
    return parser.parse_args()


def add_flags(frame: pd.DataFrame) -> pd.DataFrame:
    """Add sampling flags using a fixed seed for deterministic tie-breaking."""
    flagged = frame.copy()
    text = flagged["text"].astype(str)
    flagged["_words"] = text.str.split().str.len()
    flagged["_preferred"] = flagged["_words"].between(MIN_WORDS, MAX_WORDS)
    flagged["_signal"] = text.str.contains(SIGNAL_RE)
    flagged["_hinglish"] = text.str.contains(DEVANAGARI_RE) | text.str.contains(HINGLISH_RE)
    flagged["_hard"] = text.str.contains(HARD_RE) | ~flagged["_preferred"]
    flagged["_score"] = (
        flagged["_preferred"].astype(int) * 4
        + flagged["_signal"].astype(int) * 3
        + flagged["_hinglish"].astype(int) * 2
    )
    flagged["_hard_score"] = (
        flagged["_hard"].astype(int) * 3
        + (~flagged["_preferred"]).astype(int) * 2
        + flagged["_signal"].astype(int)
        + flagged["_hinglish"].astype(int)
    )
    rng = random.Random(SEED)
    flagged["_random"] = [rng.random() for _ in range(len(flagged))]
    return flagged


def rank_rows(frame: pd.DataFrame, score_column: str = "_score") -> pd.DataFrame:
    """Order candidates by quality and seeded randomness."""
    return frame.sort_values(
        ["_preferred", score_column, "_random"], ascending=[False, False, True]
    )


def take_rows(frame: pd.DataFrame, count: int, require_column: str | None = None) -> pd.DataFrame:
    """Take the best rows, preferring a required flag when available."""
    ranked = rank_rows(frame)
    if require_column:
        required = ranked[ranked[require_column]]
        if len(required) >= count:
            return required.head(count)
    return ranked.head(count)


def without_ids(frame: pd.DataFrame, used: set[str]) -> pd.DataFrame:
    """Return rows whose IDs are not already selected."""
    return frame[~frame["id"].isin(used)]


def pick_reviews(frame: pd.DataFrame) -> pd.DataFrame:
    """Pick ten app/play reviews spread across star ratings."""
    reviews = frame[frame["source_type"].isin(["app_store", "play_store"])]
    chosen: list[pd.DataFrame] = []
    used: set[str] = set()
    for rating in (1, 2, 3, 4, 5):
        group = reviews[(reviews["star_rating"] == rating) & ~reviews["id"].isin(used)]
        if group.empty:
            continue
        picked = take_rows(group, REVIEWS_PER_RATING, require_column="_signal")
        chosen.append(picked)
        used.update(picked["id"].astype(str))
    remaining = without_ids(reviews, used)
    needed = REVIEW_ROWS - sum(piece.shape[0] for piece in chosen)
    if needed > 0:
        chosen.append(take_rows(remaining, needed))
    return pd.concat(chosen).head(REVIEW_ROWS)


def pick_reddit(frame: pd.DataFrame) -> pd.DataFrame:
    """Pick four Reddit rows with explicit rebooking signals."""
    reddit = frame[frame["source_type"] == "reddit"]
    chosen: list[pd.DataFrame] = []
    used: set[str] = set()
    signaled = take_rows(reddit[reddit["_signal"]], 2)
    chosen.append(signaled)
    used.update(signaled["id"].astype(str))
    needed = REDDIT_ROWS - len(signaled)
    chosen.append(take_rows(without_ids(reddit, used), needed))
    return pd.concat(chosen).head(REDDIT_ROWS)


def pick_youtube(frame: pd.DataFrame) -> pd.DataFrame:
    """Pick four YouTube rows with at least two Hinglish examples."""
    youtube = frame[frame["source_type"] == "youtube"]
    chosen: list[pd.DataFrame] = []
    used: set[str] = set()
    hinglish = take_rows(youtube[youtube["_hinglish"]], 2)
    chosen.append(hinglish)
    used.update(hinglish["id"].astype(str))
    needed = YOUTUBE_ROWS - len(hinglish)
    chosen.append(take_rows(without_ids(youtube, used), needed))
    return pd.concat(chosen).head(YOUTUBE_ROWS)


def pick_hard_cases(frame: pd.DataFrame, used: set[str]) -> pd.DataFrame:
    """Pick two ambiguous, bug-like, or out-of-band hard cases."""
    remaining = without_ids(frame, used)
    non_reviews = remaining[~remaining["source_type"].isin(["app_store", "play_store"])]
    candidates = non_reviews[non_reviews["_hard"]]
    if len(candidates) < HARD_ROWS:
        candidates = remaining[remaining["_hard"]]
    chosen = rank_rows(candidates, "_hard_score").head(HARD_ROWS)
    if len(chosen) < HARD_ROWS:
        chosen = take_rows(remaining, HARD_ROWS)
    return chosen


def build_sample(frame: pd.DataFrame) -> pd.DataFrame:
    """Build the final 20-row sample and validate its sampling constraints."""
    flagged = add_flags(frame)
    pieces = [
        pick_reviews(flagged),
        pick_reddit(flagged),
        pick_youtube(flagged),
    ]
    used = set().union(*(set(piece["id"].astype(str)) for piece in pieces))
    pieces.append(pick_hard_cases(flagged, used))
    sample = pd.concat(pieces).drop_duplicates("id").head(TARGET_ROWS)
    if len(sample) != TARGET_ROWS:
        raise RuntimeError(f"expected {TARGET_ROWS} rows, got {len(sample)}")
    if int(sample["_signal"].sum()) < 4:
        raise RuntimeError("sample has fewer than 4 rebooking-signal rows")
    if int(sample["_hinglish"].sum()) < 2:
        raise RuntimeError("sample has fewer than 2 Hinglish rows")
    reviews = sample[sample["source_type"].isin(["app_store", "play_store"])]
    if len(reviews) != REVIEW_ROWS:
        raise RuntimeError(f"expected {REVIEW_ROWS} reviews, got {len(reviews)}")
    rating_counts = reviews.groupby("star_rating").size()
    if set(rating_counts.index.astype(int)) != {1, 2, 3, 4, 5}:
        raise RuntimeError("sample does not spread across all five star ratings")
    if int(rating_counts.min()) < REVIEWS_PER_RATING:
        raise RuntimeError("sample does not include two reviews per star rating")
    return sample


def blank_output(sample: pd.DataFrame) -> pd.DataFrame:
    """Return the golden CSV with only provenance text and empty label fields."""
    output = pd.DataFrame({column: "" for column in OUTPUT_COLUMNS}, index=range(len(sample)))
    output["id"] = sample["id"].astype(str).to_numpy()
    output["source_type"] = sample["source_type"].astype(str).to_numpy()
    output["text"] = sample["text"].astype(str).to_numpy()
    return output[OUTPUT_COLUMNS]


def main() -> None:
    """Create the blank golden sample and its ID list."""
    args = parse_args()
    frame = pd.read_parquet(args.input)
    sample = build_sample(frame)
    output = blank_output(sample)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.golden.parent.mkdir(parents=True, exist_ok=True)
    args.ids.parent.mkdir(parents=True, exist_ok=True)
    output.to_csv(args.output, index=False)
    output.to_csv(args.golden, index=False)
    pd.DataFrame({"id": sample["id"].astype(str)}).to_csv(args.ids, index=False)
    for source, count in sample["source_type"].value_counts().sort_index().items():
        print(f"{source}: {int(count)}")


if __name__ == "__main__":
    main()
