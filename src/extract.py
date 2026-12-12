"""Label clean conversation items with the configured LLM through the shared gateway."""

import argparse
import hashlib
import json
import logging
import os
import re
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable

import pandas as pd
from pydantic import ValidationError
from tqdm import tqdm

if __package__:
    from .llm import call_json, get_default_model, get_provider, get_stats, reset_stats
    from .schema import (
        NOT_MENTIONED,
        PROMPT_VERSION,
        AlternativeUsed,
        DiscoveryChannel,
        ExtractedItem,
        HouseholdType,
        NeedTiming,
        Rebooked,
        RebookEvidence,
        ServiceCategory,
        SourceType,
    )
else:
    from llm import call_json, get_default_model, get_provider, get_stats, reset_stats
    from schema import (
        NOT_MENTIONED,
        PROMPT_VERSION,
        AlternativeUsed,
        DiscoveryChannel,
        ExtractedItem,
        HouseholdType,
        NeedTiming,
        Rebooked,
        RebookEvidence,
        ServiceCategory,
        SourceType,
    )

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "data" / "clean" / "all.parquet"
DEFAULT_OUTPUT = ROOT / "data" / "extracted" / "items.jsonl"
DEFAULT_FAILURES = ROOT / "data" / "extracted" / "failures.jsonl"
DEFAULT_PROMPT = ROOT / "prompts" / "extract_system.txt"
DEFAULT_GUIDELINES = ROOT / "prompts" / "guidelines.md"
DEFAULT_EXAMPLES = ROOT / "prompts" / "examples.json"
DEFAULT_MODEL = get_default_model()
DEFAULT_PROVIDER = get_provider()
REQUIRED_COLUMNS = {"id", "source_type", "date", "text", "star_rating", "url_or_ref"}
FATAL_STATUS_CODES = {401, 402, 403}
EXCLUDED_SOURCE_TYPES = frozenset(
    {SourceType.EARNINGS_CALL.value, SourceType.SHAREHOLDER_LETTER.value}
)
NULL_STRINGS = frozenset({"", "none", "null", "nan"})
PASCAL_NULL_STRINGS = frozenset({"", "None", "Null", "NULL"})
TEXT_FIELDS = (
    "city",
    "need_trigger",
    "post_service_expectation",
    "reason_rebooked_or_not",
    "unmet_need",
    "unmet_need_type",
)
REQUIRED_DEFAULTS = {
    "category": ServiceCategory.UNKNOWN.value,
    "rebooked": Rebooked.UNCLEAR.value,
    "rebook_evidence": RebookEvidence.NONE.value,
}
OPTIONAL_ENUM_DEFAULTS = {
    "alternative_used": AlternativeUsed.NOT_MENTIONED.value,
    "household_type": HouseholdType.NOT_MENTIONED.value,
    "discovery_channel": DiscoveryChannel.NOT_MENTIONED.value,
    "need_timing": NeedTiming.NOT_MENTIONED.value,
}
IRRELEVANT_FALLBACKS = {
    **OPTIONAL_ENUM_DEFAULTS,
    **REQUIRED_DEFAULTS,
    **{field: NOT_MENTIONED for field in TEXT_FIELDS},
}
REBOOK_POLARITY = {
    RebookEvidence.EXPLICIT_YES.value: Rebooked.YES.value,
    RebookEvidence.IMPLIED_LOYAL.value: Rebooked.YES.value,
    RebookEvidence.EXPLICIT_NO.value: Rebooked.NO.value,
    RebookEvidence.IMPLIED_CHURN.value: Rebooked.NO.value,
}

logger = logging.getLogger(__name__)


def json_ready(value: Any) -> Any:
    """Convert pandas scalar values to JSON-safe Python values."""
    if value is None or value is pd.NA:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, (pd.Timestamp, datetime, date)):
        return value.isoformat()
    return value.item() if hasattr(value, "item") else value


def redact_secrets(value: Any) -> str:
    """Remove provider keys from an error or raw response string."""
    text = str(value)
    for name in ("GEMINI_API_KEY", "MISTRAL_API_KEY", "GROQ_API_KEY"):
        api_key = os.getenv(name)
        if api_key:
            text = text.replace(api_key, "[redacted]")
    return text


def is_fatal_error(exc: Exception) -> bool:
    """Return True for auth or billing errors that should stop the run."""
    return getattr(exc, "status_code", None) in FATAL_STATUS_CODES


def is_excluded_source_type(value: Any) -> bool:
    """Return True when a row source type must not be extracted."""
    return json_ready(value) in EXCLUDED_SOURCE_TYPES


def load_prompt_text(path: Path) -> str:
    """Read one prompt source file as UTF-8 text."""
    return path.read_text(encoding="utf-8")


def load_examples(text: str) -> list[dict[str, Any]]:
    """Parse the worked examples JSON and check its shape."""
    examples = json.loads(text)
    if not isinstance(examples, list):
        raise ValueError("examples.json must contain a JSON array")
    for entry in examples:
        if not isinstance(entry, dict):
            raise ValueError("each example must be a JSON object")
        if "input_text" not in entry or "expected_output" not in entry:
            raise ValueError("each example needs input_text and expected_output")
    return examples


def load_prompt_bundle(
    prompt_path: Path,
    guidelines_path: Path,
    examples_path: Path,
) -> tuple[str, str]:
    """Build the runtime system prompt and hash all prompt sources."""
    parts = [
        (prompt_path.name, load_prompt_text(prompt_path)),
        (guidelines_path.name, load_prompt_text(guidelines_path)),
        (examples_path.name, load_prompt_text(examples_path)),
    ]
    fingerprint = hashlib.sha256(
        json.dumps(parts, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    examples = load_examples(parts[2][1])
    examples_text = json.dumps(examples, ensure_ascii=False, separators=(",", ":"))
    system_prompt = "\n\n".join(
        [
            parts[0][1],
            parts[1][1],
            "Worked examples as input_text with expected_output:\n" + examples_text,
        ]
    )
    return system_prompt, fingerprint


def load_ids(path: Path) -> set[str]:
    """Read item IDs from a CSV with an id column or a single first column."""
    frame = pd.read_csv(path, dtype=str)
    if frame.empty:
        return set()
    column = next((name for name in ("id", "item_id") if name in frame.columns), None)
    series = frame[column] if column else frame.iloc[:, 0]
    values = (str(value).strip() for value in series.dropna())
    return {value for value in values if value}


def load_done_ids(path: Path) -> set[str]:
    """Return IDs already present in an extraction output file."""
    if not path.exists():
        return set()
    done: set[str] = set()
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                logger.warning("Skipping malformed JSON at %s:%d", path, line_number)
                continue
            item_id = record.get("id") or record.get("item_id")
            if isinstance(item_id, str):
                done.add(item_id)
    return done


def load_clean_rows(
    path: Path,
    limit: int,
    source_types: Iterable[str] | None,
    done_ids: set[str],
    skip_existing: bool,
    ids: set[str] | None = None,
    exclude_source_types: Iterable[str] | None = None,
) -> list[dict[str, Any]]:
    """Load clean rows to extract, applying source filters and resume logic."""
    frame = pd.read_parquet(path)
    missing = REQUIRED_COLUMNS - set(frame.columns)
    if missing:
        raise RuntimeError(f"clean parquet is missing columns: {sorted(missing)}")
    if ids is not None:
        frame = frame[frame["id"].isin(list(ids))]
    if source_types:
        frame = frame[frame["source_type"].isin(list(source_types))]
    excluded = set(EXCLUDED_SOURCE_TYPES)
    if exclude_source_types:
        excluded.update(str(value) for value in exclude_source_types)
    if excluded:
        frame = frame[~frame["source_type"].map(lambda value: json_ready(value) in excluded)]
    if skip_existing and done_ids:
        frame = frame[~frame["id"].isin(done_ids)]
    if limit > 0:
        frame = frame.head(limit)
    return frame.to_dict("records")


def build_user_text(row: dict[str, Any]) -> str:
    """Build the compact JSON payload sent to the labeler."""
    payload = {
        "id": json_ready(row.get("id")),
        "source_type": json_ready(row.get("source_type")),
        "date": json_ready(row.get("date")),
        "text": json_ready(row.get("text")),
        "star_rating": json_ready(row.get("star_rating")),
        "url_or_ref": json_ready(row.get("url_or_ref")),
    }
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def is_null_like(value: Any, strings: frozenset[str] = NULL_STRINGS) -> bool:
    """Return True for values that represent a missing field."""
    return value is None or (isinstance(value, str) and value.strip().casefold() in strings)


def normalise_nullish(value: Any, default: Any, strings: frozenset[str] = NULL_STRINGS) -> Any:
    """Replace missing values with a schema default before validation."""
    return default if is_null_like(value, strings) else value


def normalise_bool(value: Any) -> Any:
    """Convert common string booleans to real booleans before validation."""
    if isinstance(value, str):
        lowered = value.strip().casefold()
        if lowered in {"true", "yes"}:
            return True
        if lowered in {"false", "no"}:
            return False
    return normalise_nullish(value, False, PASCAL_NULL_STRINGS)


def normalise_text(value: Any) -> Any:
    """Replace missing or blank text with the schema not-mentioned value."""
    return normalise_nullish(value, NOT_MENTIONED, PASCAL_NULL_STRINGS)


def normalise_tag(value: Any) -> Any:
    """Convert a free-form tag to short snake_case before validation."""
    if is_null_like(value, PASCAL_NULL_STRINGS):
        return NOT_MENTIONED
    if not isinstance(value, str) or value == NOT_MENTIONED:
        return value
    tag = re.sub(r"[^a-z0-9]+", "_", value.strip().lower()).strip("_")
    return tag or NOT_MENTIONED


def normalise_evidence_quote(value: Any) -> Any:
    """Trim an overlong quote to a short verbatim snippet before validation."""
    if is_null_like(value):
        return ""
    if not isinstance(value, str):
        return value
    match = re.search(r"\S+(?:\s+\S+){0,23}", value)
    return match.group(0) if match else value


def apply_irrelevant_fallbacks(payload: dict[str, Any]) -> None:
    """Force irrelevant items to the strict schema fallbacks."""
    if payload.get("is_about_service_booking") is not False:
        return
    payload.update(IRRELEVANT_FALLBACKS)
    payload["evidence_quote"] = ""


def repair_rebook_consistency(payload: dict[str, Any]) -> None:
    """Resolve rebooking label/evidence contradictions deterministically."""
    payload["rebooked"] = normalise_nullish(
        payload.get("rebooked"), Rebooked.UNCLEAR.value, NULL_STRINGS
    )
    payload["rebook_evidence"] = normalise_nullish(
        payload.get("rebook_evidence"), RebookEvidence.NONE.value, NULL_STRINGS
    )
    evidence = payload["rebook_evidence"]
    valid_evidence = set(REBOOK_POLARITY) | {RebookEvidence.NONE.value}
    if evidence not in valid_evidence:
        evidence = RebookEvidence.NONE.value
        payload["rebook_evidence"] = evidence
    rebooked = payload["rebooked"]
    if rebooked == Rebooked.UNCLEAR.value and evidence in REBOOK_POLARITY:
        rebooked = REBOOK_POLARITY[evidence]
        payload["rebooked"] = rebooked
    if rebooked == Rebooked.YES.value and evidence not in {
        RebookEvidence.EXPLICIT_YES.value,
        RebookEvidence.IMPLIED_LOYAL.value,
    }:
        payload["rebook_evidence"] = RebookEvidence.IMPLIED_LOYAL.value
    elif rebooked == Rebooked.NO.value and evidence not in {
        RebookEvidence.EXPLICIT_NO.value,
        RebookEvidence.IMPLIED_CHURN.value,
    }:
        payload["rebook_evidence"] = RebookEvidence.IMPLIED_CHURN.value
    elif rebooked not in {Rebooked.YES.value, Rebooked.NO.value, Rebooked.UNCLEAR.value}:
        payload["rebooked"] = Rebooked.UNCLEAR.value
        payload["rebook_evidence"] = RebookEvidence.NONE.value


def quote_key(value: Any) -> str:
    """Normalize text for whitespace- and case-insensitive quote comparison."""
    return re.sub(r"\s+", "", str(value or "")).casefold()


def quote_is_verified(quote: str, text: Any) -> bool:
    """Return True when a non-empty quote appears verbatim in the original text."""
    return bool(quote) and quote_key(quote) in quote_key(text)


def validate_extracted(raw: dict[str, Any], row: dict[str, Any]) -> dict[str, Any]:
    """Validate a raw response, restore source fields, and verify the quote."""
    payload = dict(raw) if isinstance(raw, dict) else {}
    payload["source_type"] = json_ready(row.get("source_type"))
    payload["star_rating"] = json_ready(row.get("star_rating"))
    payload["is_about_service_booking"] = normalise_bool(
        payload.get("is_about_service_booking")
    )
    for field in TEXT_FIELDS:
        payload[field] = normalise_text(payload.get(field))
    for field, default in REQUIRED_DEFAULTS.items():
        payload[field] = normalise_nullish(payload.get(field), default, NULL_STRINGS)
    for field, default in OPTIONAL_ENUM_DEFAULTS.items():
        payload[field] = normalise_nullish(payload.get(field), default, PASCAL_NULL_STRINGS)
    payload["unmet_need_type"] = normalise_tag(payload.get("unmet_need_type"))
    payload["evidence_quote"] = normalise_evidence_quote(payload.get("evidence_quote"))
    apply_irrelevant_fallbacks(payload)
    repair_rebook_consistency(payload)
    extracted = ExtractedItem(**payload).model_dump(mode="json")
    extracted["quote_verified"] = quote_is_verified(
        str(extracted.get("evidence_quote") or ""), row.get("text")
    )
    return extracted


def extract_one(
    row: dict[str, Any],
    system_prompt: str,
    model: str,
    provider: str = DEFAULT_PROVIDER,
    prompt_hash: str = "",
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Call the configured LLM once and return raw and validated responses."""
    raw = call_json(
        system_prompt,
        build_user_text(row),
        model=model,
        provider=provider,
        prompt_hash=prompt_hash,
    )
    try:
        return raw, validate_extracted(raw, row)
    except Exception as exc:
        setattr(exc, "raw_response", raw)
        raise


def output_record(
    row: dict[str, Any],
    extracted: dict[str, Any],
    prompt_version: str = PROMPT_VERSION,
    model: str = DEFAULT_MODEL,
    provider: str = DEFAULT_PROVIDER,
) -> dict[str, Any]:
    """Combine extraction results with provenance fields for analysis."""
    record = {
        "id": json_ready(row.get("id")),
        "source_type": extracted["source_type"],
        "date": json_ready(row.get("date")),
        "url_or_ref": json_ready(row.get("url_or_ref")),
    }
    record.update(extracted)
    record["prompt_version"] = prompt_version
    record["provider"] = provider
    record["model"] = model
    return record


def failure_record(
    row: dict[str, Any],
    raw: dict[str, Any] | None,
    exc: Exception,
    model: str,
    provider: str = DEFAULT_PROVIDER,
) -> dict[str, Any]:
    """Build a review record for a failed or invalid extraction."""
    safe_raw: Any = None
    if raw is not None:
        encoded = redact_secrets(json.dumps(raw, ensure_ascii=False))
        try:
            safe_raw = json.loads(encoded)
        except json.JSONDecodeError:
            safe_raw = encoded
    return {
        "id": json_ready(row.get("id")),
        "source_type": json_ready(row.get("source_type")),
        "date": json_ready(row.get("date")),
        "url_or_ref": json_ready(row.get("url_or_ref")),
        "text": json_ready(row.get("text")),
        "provider": provider,
        "model": model,
        "error_type": type(exc).__name__,
        "error": redact_secrets(exc),
        "reason": redact_secrets(exc),
        "raw_response": safe_raw,
    }


def write_line(handle: Any, record: dict[str, Any]) -> None:
    """Append one JSON object to an open JSONL handle."""
    handle.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
    handle.flush()


def print_summary(
    processed: int,
    written: int,
    failed: int,
    validation_failures: int,
    stats: dict[str, int],
    rebook_counts: Counter[str],
    provider: str = DEFAULT_PROVIDER,
    model: str = DEFAULT_MODEL,
) -> None:
    """Print extraction run statistics."""
    print("Extraction summary")
    print(f"provider={provider}")
    print(f"model={model}")
    print(f"items_processed={processed}")
    print(f"cache_hits={stats.get('cache_hits', 0)}")
    print(f"api_calls={stats.get('api_calls', 0)}")
    print(f"validation_failures={validation_failures}")
    print(f"written={written}")
    print(f"failed={failed}")
    for value in RebookEvidence:
        print(f"rebook_evidence.{value.value}={rebook_counts.get(value.value, 0)}")


def run(
    input_path: Path,
    output_path: Path,
    failures_path: Path,
    prompt_path: Path,
    guidelines_path: Path,
    examples_path: Path,
    model: str,
    limit: int,
    source_types: Iterable[str] | None,
    skip_existing: bool,
    ids: set[str] | None = None,
    exclude_source_types: Iterable[str] | None = None,
    provider: str = DEFAULT_PROVIDER,
) -> tuple[int, int, int]:
    """Extract labels for selected rows and record failures separately."""
    system_prompt, prompt_hash = load_prompt_bundle(prompt_path, guidelines_path, examples_path)
    logger.info("Prompt bundle hash=%s", prompt_hash[:12])
    reset_stats()
    done_ids = load_done_ids(output_path) if skip_existing else set()
    if done_ids:
        logger.info("Resuming; skipping %d ids already in output", len(done_ids))
    rows = load_clean_rows(
        input_path,
        limit,
        source_types,
        done_ids,
        skip_existing,
        ids,
        exclude_source_types,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    failures_path.parent.mkdir(parents=True, exist_ok=True)
    written = 0
    failed = 0
    skipped = len(done_ids)
    processed = 0
    validation_failures = 0
    rebook_counts: Counter[str] = Counter()
    try:
        with output_path.open("a", encoding="utf-8") as output_handle, failures_path.open(
            "a", encoding="utf-8"
        ) as failure_handle:
            with tqdm(
                rows,
                desc="Extracting",
                unit="item",
                postfix={"written": written, "failed": failed},
            ) as progress:
                for row in progress:
                    if is_excluded_source_type(row.get("source_type")):
                        continue
                    processed += 1
                    raw: dict[str, Any] | None = None
                    try:
                        raw, extracted = extract_one(row, system_prompt, model, provider, prompt_hash)
                    except Exception as exc:
                        failed += 1
                        raw = getattr(exc, "raw_response", raw)
                        if isinstance(exc, ValidationError):
                            validation_failures += 1
                        write_line(failure_handle, failure_record(row, raw, exc, model, provider))
                        logger.warning("Failed extraction for %s: %s", row.get("id"), type(exc).__name__)
                        progress.set_postfix(written=written, failed=failed, refresh=False)
                        if is_fatal_error(exc):
                            raise RuntimeError(
                                f"LLM API status {getattr(exc, 'status_code')}: {redact_secrets(exc)}"
                            ) from exc
                        continue
                    write_line(output_handle, output_record(row, extracted, PROMPT_VERSION, model, provider))
                    rebook_counts[str(extracted.get("rebook_evidence", "none"))] += 1
                    written += 1
                    progress.set_postfix(written=written, failed=failed, refresh=False)
                    if processed % 25 == 0:
                        logger.info("Processed %d/%d rows", processed, len(rows))
    finally:
        print_summary(
            processed,
            written,
            failed,
            validation_failures,
            get_stats(),
            rebook_counts,
            provider,
            model,
        )
        logger.info(
            "Extraction finished: wrote=%d failed=%d already_done=%d output=%s failures=%s",
            written,
            failed,
            skipped,
            output_path,
            failures_path,
        )
    return written, failed, skipped


def parse_args() -> argparse.Namespace:
    """Parse command line options."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument(
        "--out",
        "--output",
        dest="out",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="JSONL path for successful extractions",
    )
    parser.add_argument(
        "--failures",
        type=Path,
        default=DEFAULT_FAILURES,
        help="JSONL path for extraction and validation failures",
    )
    parser.add_argument("--prompt", type=Path, default=DEFAULT_PROMPT)
    parser.add_argument("--guidelines", type=Path, default=DEFAULT_GUIDELINES)
    parser.add_argument("--examples", type=Path, default=DEFAULT_EXAMPLES)
    parser.add_argument("--provider", default=DEFAULT_PROVIDER, help="LLM provider name")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument(
        "--ids-file",
        type=Path,
        help="CSV of item ids to process; use an id column or a single first column",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="process at most N rows; 0 means all, use 20 for a test run",
    )
    parser.add_argument(
        "--source-type",
        action="append",
        choices=[item.value for item in SourceType],
        help="only process these source types; repeat for multiple",
    )
    parser.add_argument(
        "--exclude-source-type",
        action="append",
        choices=[item.value for item in SourceType],
        help=(
            "skip these source types; earnings_call and shareholder_letter "
            "are always skipped"
        ),
    )
    parser.add_argument(
        "--skip-existing",
        action="store_true",
        default=True,
        help="skip ids already in output (default, enables resume)",
    )
    parser.add_argument(
        "--no-skip-existing",
        dest="skip_existing",
        action="store_false",
        help="reprocess ids already in output",
    )
    return parser.parse_args()


def main() -> None:
    """Run extraction from the command line."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    try:
        ids = load_ids(args.ids_file) if args.ids_file else None
        run(
            input_path=args.input,
            output_path=args.out,
            failures_path=args.failures,
            prompt_path=args.prompt,
            guidelines_path=args.guidelines,
            examples_path=args.examples,
            model=args.model,
            limit=args.limit,
            source_types=args.source_type,
            skip_existing=args.skip_existing,
            ids=ids,
            exclude_source_types=args.exclude_source_type,
            provider=args.provider,
        )
    except KeyboardInterrupt:
        raise SystemExit("Interrupted; rerun the same command to resume") from None
    except (RuntimeError, OSError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc


if __name__ == "__main__":
    main()
