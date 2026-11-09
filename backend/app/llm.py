"""Thin wrapper around the Google Gemini SDK (google-genai): structured Pydantic output + file parts.

Handles the free tier's per-minute limit: requests are spaced out (GEMINI_RPM) and
429 / 503 responses are retried after the delay Gemini suggests.
"""

import logging
import mimetypes
import re
import threading
import time
from functools import lru_cache
from pathlib import Path
from typing import TypeVar

from google import genai
from google.genai import errors, types
from pydantic import BaseModel, ValidationError

from .config import settings

T = TypeVar("T", bound=BaseModel)
log = logging.getLogger("llm")

SUPPORTED_TYPES = {"application/pdf", "image/png", "image/jpeg", "image/gif", "image/webp"}
RETRYABLE_CODES = {429, 500, 503}
MAX_ATTEMPTS = 5
MAX_WAIT_SECONDS = 65.0


class LLMError(RuntimeError):
    """Raised when Gemini cannot produce a usable answer."""


@lru_cache(maxsize=1)
def get_client() -> genai.Client:
    # api_key=None lets the SDK read GEMINI_API_KEY / GOOGLE_API_KEY from the environment.
    try:
        # Cap each request at 2 minutes; retries are handled below so we can honour Gemini's retry delay.
        return genai.Client(
            api_key=settings.gemini_api_key,
            http_options=types.HttpOptions(timeout=120_000, retry_options=types.HttpRetryOptions(attempts=1)),
        )
    except ValueError as e:  # no API key configured
        raise LLMError(f"Gemini client not configured: {e}") from e


# Rate limiting --------------------------------------------------------------------

_throttle_lock = threading.Lock()
_next_slot = 0.0


def _throttle() -> None:
    """Space requests evenly so we stay under GEMINI_RPM requests per minute (0 = no limit)."""
    global _next_slot
    if settings.gemini_rpm <= 0:
        return
    interval = 60.0 / settings.gemini_rpm
    with _throttle_lock:
        now = time.monotonic()
        wait = _next_slot - now
        _next_slot = max(now, _next_slot) + interval
    if wait > 0:
        time.sleep(wait)


def _retry_delay(error: errors.APIError, attempt: int) -> float:
    """Use the 'retry in Ns' hint from Gemini when present, else exponential backoff."""
    match = re.search(r"retry in ([\d.]+)s", str(error), re.IGNORECASE)
    delay = float(match.group(1)) + 1 if match else 5.0 * 2 ** (attempt - 1)
    return min(delay, MAX_WAIT_SECONDS)


def _generate(content: str | list, config: types.GenerateContentConfig) -> types.GenerateContentResponse:
    for attempt in range(1, MAX_ATTEMPTS + 1):
        _throttle()
        try:
            return get_client().models.generate_content(model=settings.model, contents=content, config=config)
        except errors.APIError as e:
            daily_quota = "per day" in str(e).lower()  # won't reset for hours - don't wait
            if e.code in RETRYABLE_CODES and not daily_quota and attempt < MAX_ATTEMPTS:
                delay = _retry_delay(e, attempt)
                log.info("Gemini %s (attempt %d/%d), retrying in %.0fs", e.code, attempt, MAX_ATTEMPTS, delay)
                time.sleep(delay)
                continue
            kind = "server error" if isinstance(e, errors.ServerError) else "API error"
            raise LLMError(f"Gemini {kind} {e.code}: {e.message}") from e
        except OSError as e:  # network problems
            raise LLMError(f"Could not reach the Gemini API: {e}") from e
    raise LLMError("Gemini request failed")  # unreachable


# Public helpers ---------------------------------------------------------------------

def file_block(path: str | Path) -> types.Part:
    """Build an inline PDF or image part from a local file."""
    path = Path(path)
    mime_type = mimetypes.guess_type(path.name)[0]
    if mime_type not in SUPPORTED_TYPES:
        raise LLMError(f"Unsupported file type for {path.name}: {mime_type}")
    return types.Part.from_bytes(data=path.read_bytes(), mime_type=mime_type)


def structured(content: str | list, output_model: type[T], system: str) -> T:
    """Ask Gemini for a JSON response that validates against `output_model`."""
    config = types.GenerateContentConfig(
        system_instruction=system,
        response_mime_type="application/json",
        response_schema=output_model,
    )
    response = _generate(content, config)

    parsed = response.parsed
    if isinstance(parsed, output_model):
        return parsed

    # No parsed object: explain why (safety block, token limit) or validate the raw text ourselves.
    candidate = response.candidates[0] if response.candidates else None
    reason = getattr(candidate, "finish_reason", None)
    if response.prompt_feedback and response.prompt_feedback.block_reason:
        raise LLMError(f"Gemini blocked the request: {response.prompt_feedback.block_reason}")
    if not response.text:
        raise LLMError(f"Gemini returned no output (finish reason: {reason})")
    try:
        return output_model.model_validate_json(response.text)
    except ValidationError as e:
        raise LLMError(f"Gemini output did not match the schema (finish reason: {reason}): {e}") from e
