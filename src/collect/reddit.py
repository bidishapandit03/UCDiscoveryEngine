"""Collect public Reddit mentions of Urban Company from the PullPush archive."""

from __future__ import annotations

import argparse
import json
import logging
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = ROOT / "data" / "raw" / "reddit.jsonl"
BASE_URL = "https://api.pullpush.io/reddit/search"
QUERIES = ('"Urban Company"', '"UrbanClap"')
KINDS = ("comment", "submission")
PAGE_SIZE = 100
DEFAULT_MAX_PAGES = 1
DEFAULT_DELAY = 3.0
USER_AGENT = "uc-discovery-engine/0.1 (public research)"
TIMEOUT_SECONDS = 30
MAX_FETCH_ATTEMPTS = 5
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
RETRY_BASE_SECONDS = 10.0
RELEVANT_RE = re.compile(r"urban\s*company|urbanclap", re.IGNORECASE)


def _date_label(value: Any) -> str | None:
    """Convert a Reddit epoch timestamp to ISO 8601 UTC."""
    if not isinstance(value, (int, float)):
        return None
    return datetime.fromtimestamp(float(value), tz=timezone.utc).isoformat()


def _retry_seconds(response: requests.Response | None, attempt: int) -> float:
    """Use Retry-After when longer than exponential backoff."""
    backoff = RETRY_BASE_SECONDS * 2**attempt
    if response is not None:
        value = response.headers.get("Retry-After")
        if value:
            try:
                return max(float(value), backoff)
            except ValueError:
                pass
    return backoff


def fetch_page(session: requests.Session, kind: str, query: str, before: int | None) -> list[dict[str, Any]]:
    """Fetch one page of public PullPush results with retries."""
    params: dict[str, Any] = {
        "q": query,
        "size": PAGE_SIZE,
        "sort": "desc",
        "sort_type": "created_utc",
    }
    if before is not None:
        params["before"] = before
    url = f"{BASE_URL}/{kind}/"
    for attempt in range(MAX_FETCH_ATTEMPTS):
        response: requests.Response | None = None
        try:
            response = session.get(url, params=params, timeout=TIMEOUT_SECONDS)
            response.raise_for_status()
            payload = response.json()
            if payload.get("error"):
                logger.warning("PullPush error for %s/%s: %s", kind, query, payload["error"])
                return []
            return payload.get("data") or []
        except requests.HTTPError as exc:
            response = exc.response
            status = response.status_code if response is not None else None
            if status not in RETRYABLE_STATUS_CODES or attempt == MAX_FETCH_ATTEMPTS - 1:
                raise
            wait = _retry_seconds(response, attempt)
            logger.warning("HTTP %s for %s/%s; retrying in %.1fs", status, kind, query, wait)
            time.sleep(wait)
        except (requests.RequestException, ValueError) as exc:
            logger.warning("PullPush request failed (%s/%s): %s", kind, query, exc)
            if attempt == MAX_FETCH_ATTEMPTS - 1:
                raise
            time.sleep(_retry_seconds(None, attempt))
    raise RuntimeError("unreachable")


def is_relevant(row: dict[str, Any], kind: str) -> bool:
    """Confirm the item actually mentions a brand alias."""
    fields = ("title", "selftext") if kind == "submission" else ("body",)
    haystack = " ".join(str(row.get(field) or "") for field in fields)
    return bool(RELEVANT_RE.search(haystack))


def normalise(row: dict[str, Any], kind: str, query: str) -> dict[str, Any]:
    """Keep content fields only, dropping authors, IDs, permalinks, and avatars."""
    title = str(row.get("title") or "") if kind == "submission" else None
    body = str(row.get("body") or "") if kind == "comment" else str(row.get("selftext") or "")
    text = body or title or ""
    score = row.get("score")
    return {
        "source_type": "reddit",
        "source": "reddit",
        "query": query,
        "kind": kind,
        "subreddit": str(row.get("subreddit") or "unknown"),
        "title": title,
        "text": text,
        "star_rating": None,
        "score": score if isinstance(score, int) else None,
        "date": _date_label(row.get("created_utc")),
        "collected_at": datetime.now(timezone.utc).isoformat(),
    }


def collect(
    max_pages: int = DEFAULT_MAX_PAGES,
    delay: float = DEFAULT_DELAY,
    output: Path = DEFAULT_OUTPUT,
) -> int:
    """Write anonymised Reddit mentions to JSONL and return the count written."""
    output.parent.mkdir(parents=True, exist_ok=True)
    written = 0
    seen_ids: set[str] = set()
    seen_items: set[tuple[str, str, str, str | None]] = set()
    first_request = True
    with requests.Session() as session:
        session.headers.update({"User-Agent": USER_AGENT})
        with output.open("w", encoding="utf-8") as handle:
            for query in QUERIES:
                for kind in KINDS:
                    before: int | None = None
                    page = 0
                    while max_pages == 0 or page < max_pages:
                        if not first_request and delay > 0:
                            time.sleep(delay)
                        first_request = False
                        rows = fetch_page(session, kind, query, before)
                        page += 1
                        if not rows:
                            logger.info("No rows for %s/%s page %d; stopping", kind, query, page)
                            break
                        oldest: float | None = None
                        kept = 0
                        for row in rows:
                            if not isinstance(row, dict):
                                continue
                            created = row.get("created_utc")
                            if isinstance(created, (int, float)):
                                oldest = created if oldest is None else min(oldest, float(created))
                            item_id = str(row.get("id") or "")
                            if item_id and item_id in seen_ids:
                                continue
                            if not is_relevant(row, kind):
                                continue
                            item = normalise(row, kind, query)
                            key = (kind, item["subreddit"], item["text"][:200], item["date"])
                            if key in seen_items:
                                continue
                            if item_id:
                                seen_ids.add(item_id)
                            seen_items.add(key)
                            handle.write(json.dumps(item, ensure_ascii=False) + "\n")
                            written += 1
                            kept += 1
                        logger.info("%s/%s page %d: kept %d of %d", kind, query, page, kept, len(rows))
                        if oldest is None:
                            break
                        before = int(oldest)
                        if len(rows) < PAGE_SIZE:
                            break
    logger.info("Wrote %d Reddit items to %s", written, output)
    return written


def parse_args() -> argparse.Namespace:
    """Parse command line options."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--max-pages",
        type=int,
        default=DEFAULT_MAX_PAGES,
        help="maximum pages per query and kind; 0 follows all pages (default %(default)s)",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=DEFAULT_DELAY,
        help="seconds between requests (default %(default)s)",
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="JSONL output path")
    return parser.parse_args()


def main() -> None:
    """Run the collector from the command line."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    collect(max_pages=args.max_pages, delay=args.delay, output=args.output)


if __name__ == "__main__":
    main()
