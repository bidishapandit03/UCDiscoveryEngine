"""Collect public YouTube comments about home services in India."""

from __future__ import annotations

import argparse
import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = ROOT / "data" / "raw" / "youtube.jsonl"
API_BASE = "https://www.googleapis.com/youtube/v3"
QUERIES = (
    "home services India",
    "deep cleaning India",
    "maid service India",
    "plumber India",
    "electrician India",
    "AC service India",
    "pest control India",
    "appliance repair India",
)
REGION_CODE = "IN"
RELEVANCE_LANGUAGE = "en"
SEARCH_PAGE_SIZE = 50
COMMENT_PAGE_SIZE = 100
DEFAULT_MAX_SEARCH_PAGES = 1
DEFAULT_MAX_COMMENT_PAGES = 1
DEFAULT_MAX_VIDEOS_PER_QUERY = 10
DEFAULT_DELAY = 0.2
TIMEOUT_SECONDS = 30
MAX_FETCH_ATTEMPTS = 4
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
RETRY_BASE_SECONDS = 2.0

load_dotenv(ROOT / ".env")


class QuotaExceeded(RuntimeError):
    """Raised when the YouTube Data API daily quota is exhausted."""


class ApiError(RuntimeError):
    """Raised for non-retryable API errors without exposing the request URL."""

    def __init__(self, status: int | None, reason: str | None, message: str) -> None:
        """Store sanitised error details for the caller."""
        super().__init__(f"YouTube API error: HTTP {status} ({reason or message})")
        self.status = status
        self.reason = reason


def _api_key() -> str:
    """Return the YouTube API key from the environment."""
    key = os.getenv("YOUTUBE_API_KEY")
    if not key:
        raise RuntimeError("Set YOUTUBE_API_KEY in .env before running this collector")
    return key


def _error_reason(response: requests.Response | None) -> str | None:
    """Extract the first YouTube API error reason from a response."""
    if response is None:
        return None
    try:
        errors = response.json().get("error", {}).get("errors") or []
        return errors[0].get("reason") if errors else None
    except ValueError:
        return None


def _error_message(response: requests.Response | None) -> str:
    """Extract the first YouTube API error message from a response."""
    if response is None:
        return "unknown error"
    try:
        error = response.json().get("error") or {}
        return str(error.get("message") or "unknown error")
    except ValueError:
        return "unknown error"


def _retry_seconds(response: requests.Response | None, attempt: int) -> float:
    """Prefer Retry-After when longer than exponential backoff."""
    backoff = RETRY_BASE_SECONDS * 2**attempt
    if response is not None:
        value = response.headers.get("Retry-After")
        if value:
            try:
                return max(float(value), backoff)
            except ValueError:
                pass
    return backoff


def get_api(session: requests.Session, key: str, path: str, params: dict[str, Any]) -> dict[str, Any]:
    """GET one YouTube Data API resource with retries and quota handling."""
    request_params = dict(params)
    request_params["key"] = key
    url = f"{API_BASE}/{path}"
    for attempt in range(MAX_FETCH_ATTEMPTS):
        response: requests.Response | None = None
        try:
            response = session.get(url, params=request_params, timeout=TIMEOUT_SECONDS)
            response.raise_for_status()
            return response.json()
        except requests.HTTPError as exc:
            response = exc.response
            status = response.status_code if response is not None else None
            reason = _error_reason(response)
            if status == 403 and reason == "quotaExceeded":
                raise QuotaExceeded("YouTube Data API daily quota exhausted") from None
            if status not in RETRYABLE_STATUS_CODES or attempt == MAX_FETCH_ATTEMPTS - 1:
                raise ApiError(status, reason, _error_message(response)) from None
            wait = _retry_seconds(response, attempt)
            logger.warning("HTTP %s for %s; retrying in %.1fs", status, path, wait)
            time.sleep(wait)
        except (requests.RequestException, ValueError) as exc:
            logger.warning("YouTube request failed (%s): %s", path, type(exc).__name__)
            if attempt == MAX_FETCH_ATTEMPTS - 1:
                raise ApiError(None, None, type(exc).__name__) from None
            time.sleep(_retry_seconds(None, attempt))
    raise RuntimeError("unreachable")


def search_videos(
    session: requests.Session,
    key: str,
    query: str,
    max_pages: int,
    delay: float,
) -> tuple[list[str], dict[str, str]]:
    """Find public videos for a query and return IDs with titles."""
    params = {
        "part": "snippet",
        "q": query,
        "type": "video",
        "maxResults": SEARCH_PAGE_SIZE,
        "regionCode": REGION_CODE,
        "relevanceLanguage": RELEVANCE_LANGUAGE,
        "order": "relevance",
    }
    video_ids: list[str] = []
    titles: dict[str, str] = {}
    token: str | None = None
    for page in range(max_pages):
        page_params = dict(params)
        if token:
            page_params["pageToken"] = token
        payload = get_api(session, key, "search", page_params)
        for item in payload.get("items", []):
            video_id = (item.get("id") or {}).get("videoId")
            if not video_id:
                continue
            video_ids.append(video_id)
            titles[video_id] = str((item.get("snippet") or {}).get("title") or "")
        token = payload.get("nextPageToken")
        if not token:
            break
        if delay > 0:
            time.sleep(delay)
    return video_ids, titles


def fetch_comments(
    session: requests.Session,
    key: str,
    video_id: str,
    max_pages: int,
    delay: float,
) -> list[dict[str, Any]]:
    """Fetch top-level comment threads for one public video."""
    params = {
        "part": "snippet",
        "videoId": video_id,
        "maxResults": COMMENT_PAGE_SIZE,
        "order": "relevance",
        "textFormat": "plainText",
    }
    comments: list[dict[str, Any]] = []
    token: str | None = None
    for _page in range(max_pages):
        page_params = dict(params)
        if token:
            page_params["pageToken"] = token
        try:
            payload = get_api(session, key, "commentThreads", page_params)
        except ApiError as exc:
            if exc.reason == "commentsDisabled":
                logger.info("Comments disabled for video %s", video_id)
                return []
            raise
        comments.extend(payload.get("items", []))
        token = payload.get("nextPageToken")
        if not token:
            break
        if delay > 0:
            time.sleep(delay)
    return comments


def normalise(
    comment: dict[str, Any],
    video_id: str,
    title: str,
    query: str,
) -> dict[str, Any]:
    """Keep comment text only, dropping author identities and comment IDs."""
    snippet = comment.get("snippet") or {}
    top = snippet.get("topLevelComment") or {}
    details = top.get("snippet") or {}
    like_count = details.get("likeCount")
    return {
        "source_type": "youtube",
        "source": "youtube",
        "topic": "home_services",
        "query": query,
        "video_id": video_id,
        "title": title,
        "text": str(details.get("textDisplay") or ""),
        "star_rating": None,
        "like_count": like_count if isinstance(like_count, int) else 0,
        "date": details.get("publishedAt"),
        "collected_at": datetime.now(timezone.utc).isoformat(),
    }


def collect(
    max_search_pages: int = DEFAULT_MAX_SEARCH_PAGES,
    max_comment_pages: int = DEFAULT_MAX_COMMENT_PAGES,
    max_videos_per_query: int = DEFAULT_MAX_VIDEOS_PER_QUERY,
    delay: float = DEFAULT_DELAY,
    output: Path = DEFAULT_OUTPUT,
) -> int:
    """Write anonymised YouTube comments to JSONL and return the count."""
    key = _api_key()
    output.parent.mkdir(parents=True, exist_ok=True)
    written = 0
    seen_comments: set[str] = set()
    quota_hit = False
    with requests.Session() as session:
        session.headers.update({"User-Agent": "uc-discovery-engine/0.1 (public research)"})
        with output.open("w", encoding="utf-8") as handle:
            for query in QUERIES:
                if quota_hit:
                    break
                try:
                    video_ids, titles = search_videos(
                        session, key, query, max_search_pages, delay
                    )
                except QuotaExceeded:
                    logger.warning("Search quota exhausted before query %s", query)
                    break
                kept_videos = 0
                for video_id in video_ids[:max_videos_per_query]:
                    if quota_hit:
                        break
                    try:
                        comments = fetch_comments(
                            session, key, video_id, max_comment_pages, delay
                        )
                    except QuotaExceeded:
                        logger.warning("Comment quota exhausted at video %s", video_id)
                        quota_hit = True
                        break
                    kept_videos += 1
                    kept = 0
                    for comment in comments:
                        comment_id = str(comment.get("id") or "")
                        if comment_id and comment_id in seen_comments:
                            continue
                        item = normalise(comment, video_id, titles.get(video_id, ""), query)
                        if not item["text"].strip():
                            continue
                        if comment_id:
                            seen_comments.add(comment_id)
                        handle.write(json.dumps(item, ensure_ascii=False) + "\n")
                        written += 1
                        kept += 1
                    logger.info("%s: %s comments from %s", query, kept, video_id)
                    if delay > 0:
                        time.sleep(delay)
                logger.info("%s: %d videos checked", query, kept_videos)
    logger.info("Wrote %d YouTube comments to %s", written, output)
    return written


def parse_args() -> argparse.Namespace:
    """Parse command line options."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--max-search-pages",
        type=int,
        default=DEFAULT_MAX_SEARCH_PAGES,
        help="search pages per query (default %(default)s)",
    )
    parser.add_argument(
        "--max-comment-pages",
        type=int,
        default=DEFAULT_MAX_COMMENT_PAGES,
        help="comment pages per video (default %(default)s)",
    )
    parser.add_argument(
        "--max-videos-per-query",
        type=int,
        default=DEFAULT_MAX_VIDEOS_PER_QUERY,
        help="videos checked per query (default %(default)s)",
    )
    parser.add_argument("--delay", type=float, default=DEFAULT_DELAY, help="seconds between requests")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="JSONL output path")
    return parser.parse_args()


def main() -> None:
    """Run the collector from the command line."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    try:
        collect(
            max_search_pages=args.max_search_pages,
            max_comment_pages=args.max_comment_pages,
            max_videos_per_query=args.max_videos_per_query,
            delay=args.delay,
            output=args.output,
        )
    except RuntimeError as exc:
        raise SystemExit(str(exc)) from exc


if __name__ == "__main__":
    main()
