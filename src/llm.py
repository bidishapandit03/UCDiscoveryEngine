"""Single gateway for LLM calls: JSON mode, disk cache, rate limiting."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import random
import time
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

if __package__:
    from .schema import PROMPT_VERSION, export_json_schema
else:
    from schema import PROMPT_VERSION, export_json_schema

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

CACHE_DIR = ROOT / ".cache" / "llm"
DEFAULT_PROVIDER = "gemini"
DEFAULT_MODEL = "gemini-3.5-flash-lite"
MIN_DELAY_SECONDS = float(
    os.getenv("GEMINI_MIN_DELAY_SECONDS", os.getenv("LLM_MIN_DELAY_SECONDS", "2.0"))
)
MAX_ATTEMPTS = 4
BASE_BACKOFF_SECONDS = 1.0
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}

_last_api_call = 0.0
_stats = {"cache_hits": 0, "api_calls": 0}


class LLMError(Exception):
    """Provider error with a status code for retry and fatal handling."""

    def __init__(self, provider: str, message: str, status_code: int | None = None) -> None:
        """Store provider error details for logging and classification."""
        self.provider = provider
        self.message = message
        self.status_code = status_code
        super().__init__(str(self))

    def __str__(self) -> str:
        """Return a concise provider-labelled error message."""
        if self.status_code is None:
            return f"{self.provider} error: {self.message}"
        return f"{self.provider} error {self.status_code}: {self.message}"


def reset_stats() -> None:
    """Reset call counters for one extraction run."""
    _stats["cache_hits"] = 0
    _stats["api_calls"] = 0


def get_stats() -> dict[str, int]:
    """Return a copy of the current call counters."""
    return dict(_stats)


def get_provider() -> str:
    """Return the configured LLM provider name."""
    return os.getenv("LLM_PROVIDER", DEFAULT_PROVIDER).strip().lower()


def get_default_model() -> str:
    """Return the configured default model for the selected provider."""
    return os.getenv("LLM_MODEL", DEFAULT_MODEL).strip()


def cache_key(
    provider: str,
    prompt_version: str,
    model: str,
    system_prompt: str,
    user_text: str,
    prompt_hash: str = "",
) -> str:
    """Hash every input that must invalidate a cached response."""
    payload = json.dumps(
        [provider, prompt_version, model, prompt_hash, system_prompt, user_text],
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _cache_path(key: str) -> Path:
    """Return the cache file path for a key."""
    return CACHE_DIR / f"{key}.json"


def _read_cached(path: Path) -> dict[str, Any] | None:
    """Read a cached JSON object, ignoring missing or corrupt files."""
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("Ignoring unreadable cache file %s: %s", path, exc)
        return None
    return data if isinstance(data, dict) else None


def _write_cached(path: Path, data: dict[str, Any]) -> None:
    """Write a JSON object to the cache atomically."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_suffix(".tmp")
    temp_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    temp_path.replace(path)


def _wait_for_slot() -> None:
    """Sleep as needed to keep the minimum delay between API calls."""
    global _last_api_call
    remaining = MIN_DELAY_SECONDS - (time.monotonic() - _last_api_call)
    if remaining > 0:
        time.sleep(remaining)
    _last_api_call = time.monotonic()


def _backoff_seconds(attempt: int) -> float:
    """Return exponential backoff with jitter for a retry attempt."""
    return BASE_BACKOFF_SECONDS * (2**attempt) + random.uniform(0, 0.5)


def _status_code(exc: Exception) -> int | None:
    """Extract a numeric status code from a provider exception."""
    for name in ("status_code", "code"):
        value = getattr(exc, name, None)
        if isinstance(value, int):
            return value
    return None


def _as_llm_error(provider: str, exc: Exception) -> LLMError:
    """Normalize a provider exception into an LLMError."""
    if isinstance(exc, LLMError):
        return exc
    return LLMError(provider, str(exc), _status_code(exc))


def _is_retryable(exc: Exception) -> bool:
    """Return True for rate limits and server errors."""
    return isinstance(exc, LLMError) and exc.status_code in RETRYABLE_STATUS_CODES


def _gemini_schema(response_schema: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return the requested or default extraction schema for Gemini output."""
    return response_schema or export_json_schema()


def _complete_json_gemini(
    system_prompt: str,
    user_text: str,
    model: str,
    provider: str,
    response_schema: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Send one Gemini structured-output request and parse its JSON."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise LLMError(provider, "GEMINI_API_KEY is missing from the environment or .env")
    try:
        from google import genai
    except ImportError as exc:
        raise LLMError(provider, "google-genai is not installed") from exc
    client = genai.Client(api_key=api_key)
    try:
        interaction = client.interactions.create(
            model=model,
            system_instruction=system_prompt,
            input=user_text,
            generation_config={
                "temperature": 0,
                "thinking_level": "low",
                "max_output_tokens": 2048,
            },
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": _gemini_schema(response_schema),
            },
            store=False,
        )
    except Exception as exc:
        raise _as_llm_error(provider, exc) from exc
    content = getattr(interaction, "output_text", None)
    if not content:
        raise LLMError(provider, "Gemini returned an empty response")
    try:
        parsed = json.loads(content)
    except json.JSONDecodeError as exc:
        raise LLMError(provider, f"Gemini returned invalid JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise LLMError(provider, "Gemini JSON response was not an object")
    return parsed


def _complete_json(
    provider: str,
    system_prompt: str,
    user_text: str,
    model: str,
    response_schema: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Route one JSON completion to the configured provider."""
    if provider == "gemini":
        return _complete_json_gemini(system_prompt, user_text, model, provider, response_schema)
    raise LLMError(provider, f"Unsupported LLM provider: {provider}")


def _schema_hash(response_schema: dict[str, Any] | None) -> str:
    """Return a stable cache marker for a non-default response schema."""
    if response_schema is None:
        return ""
    payload = json.dumps(response_schema, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def call_json(
    system_prompt: str,
    user_text: str,
    model: str | None = None,
    provider: str | None = None,
    prompt_hash: str | None = None,
    response_schema: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return parsed JSON from the configured LLM, using the disk cache."""
    provider_name = (provider or get_provider()).strip().lower()
    model_name = (model or get_default_model()).strip()
    schema_hash = _schema_hash(response_schema)
    cache_prompt_hash = prompt_hash or ""
    if schema_hash:
        cache_prompt_hash = f"{cache_prompt_hash}:{schema_hash}" if cache_prompt_hash else schema_hash
    key = cache_key(
        provider_name,
        PROMPT_VERSION,
        model_name,
        system_prompt,
        user_text,
        cache_prompt_hash,
    )
    path = _cache_path(key)
    cached = _read_cached(path)
    if cached is not None:
        _stats["cache_hits"] += 1
        logger.info("LLM cache hit (key=%s)", key[:12])
        return cached

    logger.info("LLM cache miss (key=%s); calling %s/%s", key[:12], provider_name, model_name)
    _wait_for_slot()
    for attempt in range(MAX_ATTEMPTS):
        _stats["api_calls"] += 1
        try:
            result = _complete_json(
                provider_name, system_prompt, user_text, model_name, response_schema
            )
            break
        except Exception as exc:
            error = _as_llm_error(provider_name, exc)
            if not _is_retryable(error) or attempt == MAX_ATTEMPTS - 1:
                raise error from exc
            delay = _backoff_seconds(attempt)
            logger.warning(
                "%s error %s on attempt %d/%d; retrying in %.1fs",
                provider_name,
                error.status_code,
                attempt + 1,
                MAX_ATTEMPTS,
                delay,
            )
            time.sleep(delay)

    _write_cached(path, result)
    logger.info("LLM API call succeeded (provider=%s model=%s); cached at %s", provider_name, model_name, path)
    return result
