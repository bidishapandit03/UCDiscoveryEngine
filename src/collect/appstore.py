"""Collect public India App Store reviews for Urban Company."""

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
DEFAULT_OUTPUT = ROOT / "data" / "raw" / "appstore.jsonl"
APP_ID = "1032480595"
COUNTRY = "in"
FEED_URL = (
    "https://itunes.apple.com/{country}/rss/customerreviews/"
    "page={page}/id={app_id}/sortby=mostrecent/json"
)
USER_AGENT = "uc-discovery-engine/0.1 (public customer reviews; research use)"
TIMEOUT_SECONDS = 20
MAX_FETCH_ATTEMPTS = 3
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
RETRY_BASE_SECONDS = 2.0


def _label(entry: dict[str, Any], key: str) -> str:
    """Return an Atom JSON label as text."""
    return str(entry.get(key, {}).get("label", ""))


def _int_label(entry: dict[str, Any], key: str) -> int | None:
    """Return an Atom JSON label as an integer when present."""
    value = _label(entry, key)
    return int(value) if value.isdigit() else None


def _entries(feed: dict[str, Any]) -> list[dict[str, Any]]:
    """Normalise the feed's entry field to a list."""
    entries = feed.get("entry", [])
    if isinstance(entries, dict):
        return [entries]
    return entries if isinstance(entries, list) else []


def _last_page(feed: dict[str, Any]) -> int:
    """Read the feed's last-page link."""
    links = feed.get("link", [])
    if isinstance(links, dict):
        links = [links]
    for link in links:
        if link.get("attributes", {}).get("rel") == "last":
            match = re.search(r"page=(\d+)", link.get("attributes", {}).get("href", ""))
            if match:
                return int(match.group(1))
    return 1


def fetch_page(session: requests.Session, page: int) -> dict[str, Any]:
    """Fetch and return one page of the public reviews feed."""
    url = FEED_URL.format(country=COUNTRY, page=page, app_id=APP_ID)
    for attempt in range(MAX_FETCH_ATTEMPTS):
        try:
            response = session.get(url, timeout=TIMEOUT_SECONDS)
            response.raise_for_status()
            return response.json()["feed"]
        except requests.HTTPError as exc:
            status = exc.response.status_code if exc.response is not None else None
            if status not in RETRYABLE_STATUS_CODES or attempt == MAX_FETCH_ATTEMPTS - 1:
                raise
            time.sleep(RETRY_BASE_SECONDS * 2**attempt)
    raise RuntimeError("unreachable")


def normalize(entry: dict[str, Any]) -> dict[str, Any]:
    """Keep review content only, dropping reviewer names and identifiers."""
    return {
        "source_type": "app_store",
        "source": "appstore",
        "country": COUNTRY,
        "app_id": APP_ID,
        "title": _label(entry, "title"),
        "text": _label(entry, "content"),
        "star_rating": _int_label(entry, "im:rating"),
        "app_version": _label(entry, "im:version"),
        "date": _label(entry, "updated"),
        "vote_sum": _int_label(entry, "im:voteSum"),
        "vote_count": _int_label(entry, "im:voteCount"),
        "collected_at": datetime.now(timezone.utc).isoformat(),
    }


def collect(max_pages: int = 0, delay: float = 1.0, output: Path = DEFAULT_OUTPUT) -> int:
    """Write anonymised reviews to JSONL and return the number written."""
    output.parent.mkdir(parents=True, exist_ok=True)
    written = 0
    with requests.Session() as session:
        session.headers.update({"User-Agent": USER_AGENT})
        first_feed = fetch_page(session, 1)
        last_page = _last_page(first_feed)
        if max_pages > 0:
            last_page = min(last_page, max_pages)
        with output.open("w", encoding="utf-8") as handle:
            for page in range(1, last_page + 1):
                feed = first_feed if page == 1 else fetch_page(session, page)
                entries = _entries(feed)
                if not entries:
                    logger.info("No entries on page %d; stopping", page)
                    break
                for entry in entries:
                    handle.write(json.dumps(normalize(entry), ensure_ascii=False) + "\n")
                    written += 1
                logger.info("Page %d/%d: %d reviews", page, last_page, len(entries))
                if page < last_page:
                    time.sleep(delay)
    logger.info("Wrote %d reviews to %s", written, output)
    return written


def parse_args() -> argparse.Namespace:
    """Parse command line options."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--max-pages",
        type=int,
        default=0,
        help="maximum pages to fetch; 0 means all pages offered by the feed",
    )
    parser.add_argument("--delay", type=float, default=1.0, help="seconds between pages")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="JSONL output path")
    return parser.parse_args()


def main() -> None:
    """Run the collector from the command line."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    collect(max_pages=args.max_pages, delay=args.delay, output=args.output)


if __name__ == "__main__":
    main()
