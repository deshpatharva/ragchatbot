"""Groq chat-completions client using only the standard library.

Groq exposes an OpenAI-compatible endpoint, so this is a plain HTTPS POST. Using urllib rather
than an SDK keeps the whole prototype installable with zero `pip install` steps, which matters
when several teammates need to run it on different machines before a presentation.
"""

import json
import time
import urllib.error
import urllib.request

from . import config

MAX_RETRIES = 3


class LLMError(RuntimeError):
    """Raised when the model cannot be reached or returns an unusable response."""


def _rate_limit_message(detail: str) -> str:
    """Turn a Groq 429 body into something a presenter can act on.

    Groq enforces two separate limits and they need different responses. Tokens-per-minute
    clears in seconds. Tokens-per-day does not — on the free tier that is 100,000 tokens, and
    a morning of rehearsal can exhaust it, at which point the demo is down for the reset
    window. That is worth saying out loud rather than hiding behind "try again".
    """
    try:
        message = json.loads(detail)["error"]["message"]
    except (ValueError, KeyError, TypeError):
        message = detail

    if "per day" in message or "TPD" in message:
        return (
            "Groq's daily token limit for this key is used up (free tier: 100,000 tokens/day). "
            "It resets on a rolling window — see the wait time below. Use a different key, or "
            f"upgrade at console.groq.com. Groq says: {message}"
        )
    return f"Groq rate limit reached. {message}"


def complete(system_prompt: str, user_prompt: str, *, temperature: float | None = None) -> str:
    """Send one chat completion to Groq and return the assistant's message text."""
    if not config.GROQ_API_KEY:
        raise LLMError(
            "No GROQ_API_KEY found. Copy .env.example to .env and add your key "
            "from https://console.groq.com/keys"
        )

    payload = {
        "model": config.GROQ_MODEL,
        "temperature": config.LLM_TEMPERATURE if temperature is None else temperature,
        "max_tokens": config.LLM_MAX_TOKENS,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }

    request = urllib.request.Request(
        config.GROQ_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {config.GROQ_API_KEY}",
            "Content-Type": "application/json",
            # Required: Groq sits behind Cloudflare, which rejects urllib's default
            # "Python-urllib/3.x" agent with HTTP 403 (error 1010).
            "User-Agent": f"CareGuideAI/{config.PROJECT_CODE}",
        },
        method="POST",
    )

    # Groq's free tier rate-limits readily. Retrying quietly matters here: a 429 during a live
    # executive demo would otherwise surface to the audience as a broken product.
    last_error: Exception | None = None
    for attempt in range(MAX_RETRIES):
        try:
            with urllib.request.urlopen(request, timeout=config.LLM_TIMEOUT_SECONDS) as response:
                body = json.loads(response.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "ignore")[:500]
            if exc.code == 401:
                raise LLMError("Groq rejected the API key (401). Check GROQ_API_KEY in .env.") from exc

            # Groq says outright when a limit cannot be waited out inside a request — the
            # daily token cap, for instance, resets in tens of minutes. Retrying then just
            # stalls the page for 20 seconds before failing anyway.
            should_retry = exc.headers.get("x-should-retry", "").lower() != "false"

            if exc.code in (429, 500, 502, 503) and should_retry and attempt < MAX_RETRIES - 1:
                try:
                    delay = float(exc.headers.get("Retry-After", ""))
                except (TypeError, ValueError):
                    delay = 2.0**attempt  # 1s, 2s, 4s
                time.sleep(min(delay, 10.0))
                last_error = exc
                continue

            if exc.code == 429:
                raise LLMError(_rate_limit_message(detail)) from exc
            raise LLMError(f"Groq returned HTTP {exc.code}: {detail}") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            if attempt < MAX_RETRIES - 1:
                time.sleep(2.0**attempt)
                last_error = exc
                continue
            if isinstance(exc, TimeoutError):
                raise LLMError("Groq request timed out. Try again.") from exc
            raise LLMError(
                f"Could not reach Groq — check your internet connection. ({exc.reason})"
            ) from exc
    else:
        raise LLMError(f"Groq did not respond after {MAX_RETRIES} attempts. ({last_error})")

    try:
        choice = body["choices"][0]
        text = (choice["message"].get("content") or "").strip()
    except (KeyError, IndexError, AttributeError) as exc:
        raise LLMError(f"Unexpected response shape from Groq: {str(body)[:300]}") from exc

    if not text:
        # Reasoning models (the gpt-oss family) bill their private reasoning against
        # max_tokens and return it in a separate `reasoning` field. If the budget runs out
        # before any visible answer is produced, `content` comes back empty. Treat that as a
        # failure so the caller degrades to showing the source passages — returning "" would
        # render a blank reply to a patient, which is the worst possible outcome here.
        reasoning_tokens = (
            body.get("usage", {}).get("completion_tokens_details", {}).get("reasoning_tokens", 0)
        )
        raise LLMError(
            f"The model returned no answer text (finish_reason="
            f"{choice.get('finish_reason')}, reasoning_tokens={reasoning_tokens}). "
            f"If this persists, raise LLM_MAX_TOKENS in careguide/config.py."
        )
    return text


def health_check() -> tuple[bool, str]:
    """Cheap round-trip used by the server's /api/health endpoint."""
    try:
        complete("Reply with the single word: ok", "ping", temperature=0.0)
        return True, f"Connected to Groq ({config.GROQ_MODEL})"
    except LLMError as exc:
        return False, str(exc)
