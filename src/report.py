"""Generate reviewed question narratives from precomputed report data."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Iterable

from pydantic import BaseModel, ConfigDict, Field

if __package__:
    from .llm import call_json, get_stats, reset_stats
else:
    from llm import call_json, get_stats, reset_stats

ROOT = Path(__file__).resolve().parents[1]
PROMPT_PATH = ROOT / "prompts" / "report_narrative.txt"
REPORT_DATA_PATH = ROOT / "data" / "extracted" / "report_data.json"
OUTPUT_PATH = ROOT / "data" / "extracted" / "question_report.md"

QUESTION_TEXTS = {
    "Q1": "What do customers expect after a completed service?",
    "Q2": "What triggers a service need, and when does it arise?",
    "Q3": "Which alternatives do customers use, and in which service categories?",
    "Q4": "Why do customers rebook or not rebook?",
    "Q5": "Which local, social, or DIY alternatives are used?",
    "Q6": "How do rebooked and churn signals differ by reason theme?",
    "Q7": "How do findings vary by category, city, household type, and discovery channel?",
    "Q8": "Which unmet needs remain across service requests?",
}

NUMBER_RE = re.compile(r"(?<![\w.])(-?\d[\d,]*(?:\.\d+)?)(%?)")
DOUBLE_QUOTE_RE = re.compile(r'["“”]([^"“”\n]{1,300})["“”]')
SINGLE_QUOTE_RE = re.compile(r"(?<![\w'])'([^'\n]{2,300})'(?![\w'])")


class NarrativeResponse(BaseModel):
    """Validated narrative response for one research question."""

    model_config = ConfigDict(str_strip_whitespace=True)
    narrative: str = Field(min_length=1)
    limitation: str = Field(min_length=1)


NARRATIVE_SCHEMA = NarrativeResponse.model_json_schema()


def parse_args() -> argparse.Namespace:
    """Parse input, prompt, and output paths."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=REPORT_DATA_PATH)
    parser.add_argument("--prompt", type=Path, default=PROMPT_PATH)
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    return parser.parse_args()


def load_json_object(path: Path) -> dict[str, Any]:
    """Load one JSON object from disk."""
    return json.loads(path.read_text(encoding="utf-8"))


def canonical_number(token: str) -> str:
    """Return a stable canonical string for one numeric token."""
    text = token.strip().replace(",", "").rstrip("%")
    try:
        value = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"not a number: {token}") from exc
    if value == value.to_integral():
        return str(int(value))
    return format(value.normalize(), "f")


def add_number_variants(token: str, variants: set[str]) -> None:
    """Add direct and percentage-reformatted versions of one number."""
    canonical = canonical_number(token)
    variants.add(canonical)
    value = Decimal(canonical)
    if value == value.to_integral():
        variants.add(str(int(value)))
        if Decimal(0) <= value <= Decimal(100):
            variants.add(canonical_number(str(value / Decimal(100))))
    else:
        variants.add(canonical_number(str(value * Decimal(100))))


def collect_number_variants(value: Any, variants: set[str]) -> None:
    """Collect acceptable number forms from one JSON value."""
    if isinstance(value, bool) or value is None:
        return
    if isinstance(value, (int, float)):
        add_number_variants(str(value), variants)
        return
    if isinstance(value, str):
        for match in NUMBER_RE.finditer(value):
            add_number_variants(match.group(1), variants)
        return
    if isinstance(value, dict):
        for nested in value.values():
            collect_number_variants(nested, variants)
        return
    if isinstance(value, list):
        for nested in value:
            collect_number_variants(nested, variants)


def extract_numbers(text: str) -> list[str]:
    """Return every numeric token in one text string."""
    return [match.group(0) for match in NUMBER_RE.finditer(text)]


def check_numbers(narrative: str, limitation: str, data: dict[str, Any]) -> tuple[bool, list[str]]:
    """Check that all narrative and limitation numbers appear in the input."""
    allowed: set[str] = set()
    collect_number_variants(data, allowed)
    offenders = []
    for token in extract_numbers(f"{narrative} {limitation}"):
        if canonical_number(token) not in allowed:
            offenders.append(token)
    return not offenders, offenders


def collect_input_quotes(value: Any, quotes: list[str]) -> None:
    """Collect input quote strings recursively."""
    if isinstance(value, dict):
        for key, nested in value.items():
            if key in {"text", "quote", "evidence_quote"} and isinstance(nested, str):
                quotes.append(nested)
            collect_input_quotes(nested, quotes)
        return
    if isinstance(value, list):
        for nested in value:
            collect_input_quotes(nested, quotes)


def extract_quotes(text: str) -> list[str]:
    """Return quoted passages from one narrative string."""
    quotes = [
        match.group(1).strip()
        for pattern in (DOUBLE_QUOTE_RE, SINGLE_QUOTE_RE)
        for match in pattern.finditer(text)
        if match.group(1).strip()
    ]
    return quotes


def check_quotes(narrative: str, data: dict[str, Any]) -> tuple[bool, list[str]]:
    """Check that narrative quotes are verbatim substrings of input quotes."""
    input_quotes: list[str] = []
    collect_input_quotes(data, input_quotes)
    offenders = []
    for quote in extract_quotes(narrative):
        if not any(quote in source for source in input_quotes):
            offenders.append(quote)
    return not offenders, offenders


def prompt_fingerprint(prompt: str, schema: dict[str, Any]) -> str:
    """Hash the narrative prompt and schema for cache invalidation."""
    payload = prompt + json.dumps(schema, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def request_narrative(
    question_id: str,
    data: dict[str, Any],
    prompt: str,
    fingerprint: str,
) -> NarrativeResponse:
    """Call the configured LLM once and validate the narrative response."""
    raw = call_json(
        prompt,
        json.dumps(data, ensure_ascii=False, sort_keys=True),
        prompt_hash=fingerprint,
        provider="gemini",
        response_schema=NARRATIVE_SCHEMA,
    )
    try:
        return NarrativeResponse.model_validate(raw)
    except Exception as exc:
        setattr(exc, "raw_response", raw)
        setattr(exc, "question_id", question_id)
        raise


def md_escape(value: Any) -> str:
    """Escape one value for a Markdown table cell."""
    return str(value if value is not None else "").replace("|", "\\|").replace("\n", " ") or "_blank_"


def primary_table(
    question_id: str, data: dict[str, Any]
) -> tuple[str, list[dict[str, Any]], str, str]:
    """Return the main top-value or top-theme table for one question."""
    if data.get("top_themes"):
        field = next(iter(data["top_themes"]))
        return f"Top themes — {field}", data["top_themes"][field], "theme", "share_of_themed_pct"
    for field in data.get("fields", []):
        if field in data.get("top_values", {}):
            return f"Top values — {field}", data["top_values"][field], "value", "share_of_present_pct"
    return "Top values", [], "value", "share_of_present_pct"


def render_top_table(
    title: str, rows: list[dict[str, Any]], label_key: str, share_key: str
) -> list[str]:
    """Render one top-value or top-theme Markdown table."""
    lines = [f"### {title}", ""]
    if not rows:
        lines.append("_No table rows._")
        return lines
    lines.append(
        f"| {label_key.title()} | Count | Share | Evidence strength |"
    )
    lines.append("|---|---:|---:|---|")
    for row in rows:
        share = row.get(share_key, row.get("share_of_present_pct", row.get("share_of_themed_pct", "")))
        lines.append(
            "| "
            + " | ".join(
                [
                    md_escape(row.get(label_key, "")),
                    md_escape(row.get("count", "")),
                    md_escape(share),
                    md_escape(row.get("evidence_strength", "")),
                ]
            )
            + " |"
        )
    return lines


def selected_quotes(rows: list[dict[str, Any]], limit: int = 3) -> list[dict[str, str]]:
    """Select up to three verbatim quotes from table rows."""
    quotes: list[dict[str, str]] = []
    seen: set[str] = set()
    for row in rows:
        label = str(row.get("theme", row.get("value", "")))
        for quote in row.get("quotes", []):
            key = f"{label}:{quote.get('id', '')}:{quote.get('text', '')}"
            if key in seen:
                continue
            seen.add(key)
            quotes.append(
                {
                    "label": label,
                    "source_type": str(quote.get("source_type", "")),
                    "id": str(quote.get("id", "")),
                    "text": str(quote.get("text", "")),
                }
            )
            if len(quotes) >= limit:
                return quotes
    return quotes


def render_quote_lines(quotes: list[dict[str, str]]) -> list[str]:
    """Render selected quotes with source and id."""
    lines = ["### Quotes", ""]
    if not quotes:
        lines.append("_No quotes available._")
        return lines
    for quote in quotes:
        lines.append(
            f"- {quote['label']} — {quote['source_type']} `{quote['id']}`: {quote['text']}"
        )
    return lines


def render_segment_tables(data: dict[str, Any]) -> list[str]:
    """Render Q7 segment tables with insufficient-data flags."""
    lines: list[str] = []
    for field, rows in data.get("segment_tables", {}).items():
        lines.extend(
            render_top_table(
                f"Segment table — {field}",
                [
                    {
                        "segment": row.get("segment", ""),
                        "count": row.get("n", ""),
                        "share_of_present_pct": row.get("share_of_n_total_pct", ""),
                        "evidence_strength": f"{row.get('evidence_strength', '')}; {row.get('status', '')}",
                    }
                    for row in rows
                ],
                "segment",
                "share_of_present_pct",
            )
        )
        lines.append("")
    return lines


def render_failure_lines(checks: dict[str, Any]) -> list[str]:
    """Render failed check markers for one question section."""
    lines: list[str] = []
    if not checks["number_ok"]:
        offenders = ", ".join(f"`{item}`" for item in checks["number_offenders"])
        lines.append(f"**NUMBER CHECK FAILED**: {offenders}")
    if not checks["quote_ok"]:
        offenders = ", ".join(f"`{item}`" for item in checks["quote_offenders"])
        lines.append(f"**QUOTE CHECK FAILED**: {offenders}")
    if lines:
        return ["### CHECK FAILURES", ""] + lines + [""]
    return []


def render_question(
    question_id: str,
    data: dict[str, Any],
    narrative: NarrativeResponse,
    checks: dict[str, Any],
) -> list[str]:
    """Render one complete question section."""
    title, rows, label_key, share_key = primary_table(question_id, data)
    lines = [f"## {question_id}: {QUESTION_TEXTS.get(question_id, question_id)}", ""]
    lines.append(f"**Evidence strength: {data.get('evidence_strength', 'unknown')}**")
    lines.append("")
    lines.extend(render_failure_lines(checks))
    lines.append("### Narrative")
    lines.append("")
    lines.append(narrative.narrative)
    lines.append("")
    lines.extend(render_top_table(title, rows, label_key, share_key))
    lines.append("")
    lines.extend(render_quote_lines(selected_quotes(rows)))
    lines.append("")
    lines.append("### Limitation")
    lines.append("")
    lines.append(narrative.limitation)
    lines.append("")
    if data.get("segment_tables"):
        lines.extend(render_segment_tables(data))
    return lines


def render_unanswerable(data: dict[str, dict[str, Any]]) -> list[str]:
    """Render the closing public-data limits section."""
    lines = ["## What public data cannot answer", ""]
    thin_questions = [
        f"- {question_id} — {QUESTION_TEXTS.get(question_id, question_id)} is marked thin."
        for question_id, question in sorted(data.items())
        if question.get("evidence_strength") == "thin"
    ]
    insufficient_segments = []
    for question_id, question in sorted(data.items()):
        for field, rows in question.get("segment_tables", {}).items():
            for row in rows:
                if row.get("status") == "insufficient public data":
                    insufficient_segments.append(
                        f"- {question_id} — {QUESTION_TEXTS.get(question_id, question_id)}: "
                        f"{field} = {row.get('segment', '')} (n={row.get('n', 0)}) "
                        "marked insufficient public data."
                    )
    lines.extend(thin_questions or ["- No full question is marked thin."])
    lines.extend(insufficient_segments or ["- No segment is marked insufficient public data."])
    return lines


def print_summary(checks: dict[str, dict[str, Any]]) -> None:
    """Print passed and failed check counts."""
    total = len(checks)
    number_passed = sum(check["number_ok"] for check in checks.values())
    quote_passed = sum(check["quote_ok"] for check in checks.values())
    number_failed = [question_id for question_id, check in checks.items() if not check["number_ok"]]
    quote_failed = [question_id for question_id, check in checks.items() if not check["quote_ok"]]
    print(f"number check: {number_passed}/{total} passed, {len(number_failed)} failed")
    print(f"quote check: {quote_passed}/{total} passed, {len(quote_failed)} failed")
    if number_failed:
        print(f"number failures: {', '.join(sorted(number_failed))}")
    if quote_failed:
        print(f"quote failures: {', '.join(sorted(quote_failed))}")


def main() -> None:
    """Generate narratives, run checks, and write the Markdown report."""
    args = parse_args()
    prompt = args.prompt.read_text(encoding="utf-8").strip()
    data = load_json_object(args.data)
    fingerprint = prompt_fingerprint(prompt, NARRATIVE_SCHEMA)
    reset_stats()
    all_checks: dict[str, dict[str, Any]] = {}
    sections: list[str] = [
        "# Home-service customer research report",
        "",
    ]
    for question_id in sorted(data):
        question_data = data[question_id]
        response = request_narrative(question_id, question_data, prompt, fingerprint)
        number_ok, number_offenders = check_numbers(
            response.narrative, response.limitation, question_data
        )
        quote_ok, quote_offenders = check_quotes(response.narrative, question_data)
        checks = {
            "number_ok": number_ok,
            "number_offenders": number_offenders,
            "quote_ok": quote_ok,
            "quote_offenders": quote_offenders,
        }
        all_checks[question_id] = checks
        sections.extend(render_question(question_id, question_data, response, checks))
        sections.append("")
    sections.extend(render_unanswerable(data))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("\n".join(sections).rstrip() + "\n", encoding="utf-8")
    print_summary(all_checks)
    stats = get_stats()
    print(f"cache_hits={stats.get('cache_hits', 0)} api_calls={stats.get('api_calls', 0)}")
    print(f"output={args.output}")


if __name__ == "__main__":
    main()
