"""Collect public India Google Play reviews for Urban Company."""

from __future__ import annotations

import argparse
import json
import logging
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = ROOT / "data" / "raw" / "playstore.jsonl"
APP_ID = "com.urbanclap.urbanclap"
COUNTRY = "IN"
LANGUAGE = "en"
RPC_ID = "oCPfdb"
PAGE_SIZE = 100
ENDPOINT = (
    f"https://play.google.com/_/PlayStoreUi/data/batchexecute?"
    f"rpcids={RPC_ID}&hl={LANGUAGE}&gl={COUNTRY}"
)
USER_AGENT = "uc-discovery-engine/0.1 (public customer reviews; research use)"
TIMEOUT_SECONDS = 30
MAX_FETCH_ATTEMPTS = 3
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
RETRY_BASE_SECONDS = 2.0
DEFAULT_MAX_PAGES = 10


def _build_body(token: str | None) -> str:
    """Build the form body for one batchexecute reviews request."""
    paging = [PAGE_SIZE] if token is None else [PAGE_SIZE, None, token]
    payload = [None, [2, 2, paging, None, [None] * 9], [APP_ID, 7]]
    envelope = [[[RPC_ID, json.dumps(payload, separators=(",", ":")), None, "generic"]]]
    return "f.req=" + urllib.parse.quote(json.dumps(envelope, separators=(",", ":")))


def _parse_response(text: str) -> tuple[list[Any], str | None]:
    """Unwrap the batchexecute envelope into reviews and a continuation token."""
    envelope = json.loads(text[text.index("[") :])
    inner = envelope[0][2] if envelope else None
    if not inner:
        return [], None
    data = json.loads(inner)
    if not data:
        return [], None
    token = None
    if len(data) > 1 and isinstance(data[1], list) and len(data[1]) > 1:
        token = data[1][1]
    return data[0] or [], token


def fetch_page(session: requests.Session, token: str | None) -> tuple[list[Any], str | None]:
    """Fetch one page of public reviews from the Play Store web RPC."""
    for attempt in range(MAX_FETCH_ATTEMPTS):
        try:
            response = session.post(
                ENDPOINT,
                data=_build_body(token),
                timeout=TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            return _parse_response(response.text)
        except requests.HTTPError as exc:
            status = exc.response.status_code if exc.response is not None else None
            if status not in RETRYABLE_STATUS_CODES or attempt == MAX_FETCH_ATTEMPTS - 1:
                raise
            time.sleep(RETRY_BASE_SECONDS * 2**attempt)
    raise RuntimeError("unreachable")


def _date_label(value: Any) -> str | None:
    """Convert Play's [seconds, millis] timestamp to ISO 8601 UTC."""
    if not isinstance(value, list) or not value or not isinstance(value[0], int):
        return None
    return datetime.fromtimestamp(value[0], tz=timezone.utc).isoformat()


def normalize(row: list[Any]) -> dict[str, Any]:
    """Keep review content only, dropping reviewer names, avatars, and IDs."""
    return {
        "source_type": "play_store",
        "source": "playstore",
        "country": COUNTRY,
        "app_id": APP_ID,
        "title": None,
        "text": str(row[4] or ""),
        "star_rating": row[2] if isinstance(row[2], int) and 1 <= row[2] <= 5 else None,
        "app_version": str(row[10]) if len(row) > 10 and row[10] else None,
        "date": _date_label(row[5] if len(row) > 5 else None),
        "thumbs_up": row[6] if len(row) > 6 and isinstance(row[6], int) else 0,
        "collected_at": datetime.now(timezone.utc).isoformat(),
    }


def collect(
    max_pages: int = DEFAULT_MAX_PAGES,
    delay: float = 1.0,
    output: Path = DEFAULT_OUTPUT,
) -> int:
    """Write anonymised Play reviews to JSONL and return the number written."""
    output.parent.mkdir(parents=True, exist_ok=True)
    written = 0
    pages = 0
    token: str | None = None
    with requests.Session() as session:
        session.headers.update(
            {
                "User-Agent": USER_AGENT,
                "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8",
            }
        )
        with output.open("w", encoding="utf-8") as handle:
            while max_pages == 0 or pages < max_pages:
                reviews, token = fetch_page(session, token)
                pages += 1
                valid = [row for row in reviews if isinstance(row, list) and len(row) >= 5]
                if not valid:
                    logger.info("No reviews on page %d; stopping", pages)
                    break
                for row in valid:
                    handle.write(json.dumps(normalize(row), ensure_ascii=False) + "\n")
                    written += 1
                logger.info("Page %d (tokenised): %d reviews", pages, len(valid))
                if not token:
                    break
                if max_pages == 0 or pages < max_pages:
                    time.sleep(delay)
    logger.info("Wrote %d reviews to %s", written, output)
    return written


def parse_args() -> argparse.Namespace:
    """Parse command line options."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--max-pages",
        type=int,
        default=DEFAULT_MAX_PAGES,
        help=f"maximum RPC pages; 0 follows the token until exhausted (default {DEFAULT_MAX_PAGES})",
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
