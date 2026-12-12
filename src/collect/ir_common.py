"""Shared helpers for collecting Urban Company investor PDFs."""

from __future__ import annotations

import io
import json
import logging
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urljoin

import requests
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
SRC_DIR = Path(__file__).resolve().parents[1]
if __package__ and __package__.startswith("src."):
    from src.clean import clean_text
else:
    if str(SRC_DIR) not in sys.path:
        sys.path.insert(0, str(SRC_DIR))
    from clean import clean_text

IR_FINANCIALS_URL = "https://investorrelations.urbancompany.com/financials"
SOURCE = "urban_company_ir"
TOPIC = "urban_company_repeat_booking"
MAX_PASSAGE_WORDS = 140
USER_AGENT = "uc-discovery-engine/0.1 (public research)"
SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")
SPEAKER_RE = re.compile(
    r"(?m)^\s*(?:Moderator|Operator|[A-Z][A-Za-z.'-]+(?:\s+[A-Z][A-Za-z.'-]+){1,3})\s+(?=[A-Z][a-z])"
)
PERIOD_RE = re.compile(r"Q([1-4])[\s_+'-]*FY\s*'?([0-9]{2})", re.IGNORECASE)
DATE_RE = re.compile(r"(?:Transcript|Results)[_\s-]*(\d{8})", re.IGNORECASE)
VOCATIVE_RE = re.compile(r",\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?(?=[.!?])")
NAME_PHRASE_RE = re.compile(r"\b[A-Z][a-z]{2,}(?:\s+[A-Z][a-z]{2,}){1,2}\b")
SINGLE_NAME_RE = re.compile(r"\b[A-Z][a-z]{2,}\b")
NAME_WHITELIST = frozenset(
    {
        "urban company",
        "urban company limited",
        "urbanclap technologies india",
        "annual report",
        "annual general meeting",
        "india consumer services",
        "consumer services",
        "net transaction value",
        "annual transacting users",
        "adjusted ebitda",
        "earnings call",
        "shareholders letter",
        "shareholders' letter",
        "results press release",
        "united arab emirates",
        "south east asia",
        "chief executive officer",
        "chief financial officer",
        "managing director",
        "board of directors",
        "word of mouth",
        "water purifier",
        "filter attach",
        "micro market",
    }
)
ALLOWED_WORDS = frozenset(
    """
    urban company limited urbanclap technologies india consumer services net transaction value
    annual transacting users adjusted ebitda earnings call transcript shareholder shareholders
    letter letters results report reports financial quarterly quarter fiscal key performance metrics
    total cities average rating monthly active service partners word mouth tier native instahelp
    insta help management consolidated standalone board directors chief executive officer managing
    director question answer answers faqs note source assumptions crore crores million billion
    revenue operations profit contribution growth yoy qoq ntv ex p l and the this that these those
    we our us it its they their as in on at to for from by with without first second third fourth
    fifth sixth seventh eighth ninth tenth finally now so but or if then when while because however
    therefore also over under into about across within since until before after between during per
    via against among above below more less most least other another such same different both each
    every all any some no not yes one two three four five six seven eight nine ten confidence
    forward looking statements risks uncertainties participants analyst analysts moderator operator
    good evening morning afternoon thank thanks welcome hello hi congrats great clear last next
    sorry sure absolutely correct right okay got point sense market markets industry leadership
    business businesses segment segments category categories customer customers user users partner
    partners professional professionals platform platforms technology tools training quality control
    safety trust care experience experiences outcome outcomes retention repeat churn rebooking
    rebook loyalty loyal frequency fulfilment fulfillment delivery services subscription renewal
    renewals filter filters purifier purifiers water appliance repair plumbing electrical cleaning
    beauty wellness home homes salary earnings utilization utilisation density micro geographies
    geography city country countries international overseas uae singapore saudi arabia ksa
    management view track internally believe movements revenue expenses reflect normal operating
    rhythm influenced seasonality actions best assessed annual basis meaningful assessment variance
    """.split()
)
KEYWORDS = (
    "repeat",
    "retained",
    "retention",
    "rebook",
    "churn",
    "loyal",
    "rating",
    "quality",
    "complaint",
    "satisfaction",
    "word of mouth",
    "trust",
    "frequency",
    "experience",
    "customer",
    "consumer",
    "instahelp",
)
EVIDENCE_PATTERNS = (
    ("retention", ("repeat", "retained", "retention", "rebook", "churn", "loyal", "frequency")),
    ("service_quality", ("quality", "reliability", "complaint", "satisfaction", "rating", "trust", "experience")),
    ("acquisition", ("word of mouth", "acquisition", "marketing", "tier 2", "tier ii")),
    ("aggregate_metric", ("ntv", "annual transacting users", "average rating")),
)

logger = logging.getLogger(__name__)


def fetch_index(url: str) -> str:
    """Fetch the official investor-relations financials page."""
    response = requests.get(
        url,
        timeout=30,
        headers={"User-Agent": USER_AGENT},
    )
    response.raise_for_status()
    return response.text


def period_from_url(url: str) -> str:
    """Infer the reporting quarter from an explicit quarter marker in a URL."""
    match = PERIOD_RE.search(unquote(url))
    if match:
        return f"Q{match.group(1)} FY{match.group(2)}"
    return "unknown"


def period_from_html(html: str, start: int, end: int) -> str | None:
    """Infer the reporting quarter from the IR page markup around a link."""
    after = html[end : end + 200]
    quarter_match = re.search(r">Q([1-4])</a>", after)
    if not quarter_match:
        before = html[max(0, start - 800) : start]
        quarters = re.findall(r'data-framer-name="Q([1-4])"', before)
        quarter_match = re.search(r"Q([1-4])", quarters[-1]) if quarters else None
    if not quarter_match:
        return None
    fiscal_years = re.findall(r"FY\s*(?:20)?([0-9]{2})", html[:start], re.IGNORECASE)
    if not fiscal_years:
        return None
    return f"Q{quarter_match.group(1)} FY{fiscal_years[-1]}"


def date_from_url(url: str) -> str | None:
    """Return a document date when the URL encodes one."""
    match = DATE_RE.search(unquote(url))
    if not match:
        return None
    try:
        return datetime.strptime(match.group(1), "%d%m%Y").date().isoformat()
    except ValueError:
        return None


def document_metadata(
    url: str,
    source_type: str,
    period: str | None = None,
) -> dict[str, Any]:
    """Build provenance fields for one official PDF."""
    decoded = unquote(url)
    title = Path(decoded).name
    title = re.sub(r"\.(pdf|m4a|mp3|mp4)$", "", title, flags=re.IGNORECASE)
    title = re.sub(r"[+_]+", " ", title).strip()
    return {
        "source_type": source_type,
        "source": SOURCE,
        "topic": TOPIC,
        "url": url,
        "document_title": title,
        "period": period or period_from_url(decoded),
        "document_date": date_from_url(decoded),
    }


def discover_documents(index_url: str, source_type: str) -> list[dict[str, Any]]:
    """Discover shareholder-letter or earnings-transcript PDFs from the IR page."""
    html = fetch_index(index_url)
    documents: list[dict[str, Any]] = []
    seen: set[str] = set()
    for match in re.finditer(r"href=[\"']([^\"']+)", html):
        url = urljoin(index_url, match.group(1))
        decoded = unquote(url).casefold()
        if source_type == "shareholder_letter" and "shareholder" not in decoded:
            continue
        if source_type == "earnings_call" and "transcript" not in decoded:
            continue
        if not decoded.endswith(".pdf") and "amazonaws.com" not in decoded:
            continue
        if url in seen:
            continue
        seen.add(url)
        period = period_from_html(html, match.start(), match.end())
        documents.append(document_metadata(url, source_type, period))
    return documents


def download_pdf(url: str) -> bytes:
    """Download one public PDF with short retries."""
    for attempt in range(3):
        try:
            response = requests.get(
                url,
                timeout=60,
                headers={"User-Agent": USER_AGENT},
            )
            response.raise_for_status()
            content_type = response.headers.get("Content-Type", "").casefold()
            if "pdf" not in content_type and not response.content.startswith(b"%PDF"):
                raise ValueError("document is not a PDF")
            return response.content
        except (requests.RequestException, ValueError):
            if attempt == 2:
                raise
            time.sleep(2**attempt)
    raise RuntimeError("unreachable")


def extract_pages(pdf_bytes: bytes) -> list[tuple[int, str]]:
    """Return non-empty page text from a PDF."""
    reader = PdfReader(io.BytesIO(pdf_bytes))
    pages: list[tuple[int, str]] = []
    for number, page in enumerate(reader.pages, 1):
        text = page.extract_text() or ""
        if text.strip():
            pages.append((number, text))
    return pages


def redact_names(text: str) -> str:
    """Replace likely personal names while keeping whitelisted business phrases."""
    text = VOCATIVE_RE.sub("", text)

    def replace_phrase(match: re.Match[str]) -> str:
        phrase = match.group(0)
        return phrase if phrase.casefold() in NAME_WHITELIST else "[name redacted]"

    def replace_word(match: re.Match[str]) -> str:
        word = match.group(0)
        return word if word.casefold() in ALLOWED_WORDS else "[name redacted]"

    text = NAME_PHRASE_RE.sub(replace_phrase, text)
    return SINGLE_NAME_RE.sub(replace_word, text)


def strip_speaker_labels(text: str) -> str:
    """Remove leading speaker labels while preserving the utterance text."""
    return redact_names(clean_text(SPEAKER_RE.sub("", text)))


def split_sentences(text: str) -> list[str]:
    """Split cleaned page text into sentence-like units."""
    return [sentence.strip() for sentence in SENTENCE_RE.split(text) if sentence.strip()]


def has_keyword(sentence: str) -> bool:
    """Return True when a sentence is relevant to repeat booking."""
    lowered = sentence.casefold()
    return any(keyword in lowered for keyword in KEYWORDS)


def classify_evidence(sentence: str) -> str:
    """Assign a deterministic evidence kind from a sentence."""
    lowered = sentence.casefold()
    for kind, needles in EVIDENCE_PATTERNS:
        if any(needle in lowered for needle in needles):
            return kind
    return "other"


def passages_from_pages(
    pages: list[tuple[int, str]],
    metadata: dict[str, Any],
    context_sentences: int,
) -> list[dict[str, Any]]:
    """Build whitelisted passage rows from relevant PDF sentences."""
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    window = max(0, context_sentences)
    for page_number, page_text in pages:
        sentences = split_sentences(strip_speaker_labels(page_text))
        for index, sentence in enumerate(sentences):
            if not has_keyword(sentence):
                continue
            start = max(0, index - window)
            end = min(len(sentences), index + window + 1)
            passage = clean_text(" ".join(sentences[start:end]))
            words = passage.split()
            if len(words) < 8 or len(words) > MAX_PASSAGE_WORDS:
                continue
            key = passage.casefold()
            if key in seen:
                continue
            seen.add(key)
            rows.append(
                {
                    **metadata,
                    "page": page_number,
                    "text": passage,
                    "star_rating": None,
                    "evidence_kind": classify_evidence(sentence),
                    "is_customer_voice": False,
                    "collected_at": datetime.now(timezone.utc).isoformat(),
                }
            )
    return rows


def collect(
    source_type: str,
    output: Path,
    index_url: str = IR_FINANCIALS_URL,
    delay: float = 0.5,
    context_sentences: int = 1,
    max_documents: int = 0,
) -> int:
    """Write investor-evidence passages from official PDFs to JSONL."""
    documents = discover_documents(index_url, source_type)
    if max_documents > 0:
        documents = documents[:max_documents]
    output.parent.mkdir(parents=True, exist_ok=True)
    written = 0
    with output.open("w", encoding="utf-8") as handle:
        for document in documents:
            try:
                pages = extract_pages(download_pdf(document["url"]))
            except Exception as exc:
                logger.warning("Skipping %s: %s", document["url"], type(exc).__name__)
                continue
            rows = passages_from_pages(pages, document, context_sentences)
            for row in rows:
                handle.write(json_line(row))
                written += 1
            logger.info(
                "%s %s: %d passages",
                document["source_type"],
                document["period"],
                len(rows),
            )
            if delay > 0:
                time.sleep(delay)
    logger.info("Wrote %d passages to %s", written, output)
    return written


def json_line(row: dict[str, Any]) -> str:
    """Serialise one passage as a JSONL line."""
    return json.dumps(row, ensure_ascii=False) + "\n"


def add_common_args(parser: Any) -> None:
    """Add shared command line options to a collector parser."""
    parser.add_argument("--index-url", default=IR_FINANCIALS_URL)
    parser.add_argument("--delay", type=float, default=0.5)
    parser.add_argument("--context-sentences", type=int, default=1)
    parser.add_argument("--max-documents", type=int, default=0)
