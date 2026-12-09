#!/usr/bin/env python3
"""Keep a provider's refusal as evidence, with secret material removed.

A refusal that drops the provider's error body loses the only fact that tells
"revoked identity" from "wrong project", "missing permission" or "rate limited"
(L9-UNKNOWN-001: an unexplained ``unbound`` is coerced evidence). A refusal that
prints it raw can carry a token the provider echoed back. This module is the one
place that turns a provider error body into something safe to report:

* every caller-known secret value is replaced;
* bearer / token / basic credentials, JWTs and long opaque runs are replaced;
* control characters are dropped and whitespace collapsed;
* the result is capped at ``MAX_CHARS``.

Redaction is best effort over material the provider chose to echo. The caller
still never puts the request's own credential into the body it passes here.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

MAX_CHARS = 300
MASK = "[REDACTED]"

#: Ordered: the specific shapes first, then the generic opaque-run catch-all.
_PATTERNS: tuple[re.Pattern[str], ...] = (
    # A scheme word followed by a credential-shaped value (it carries a digit or
    # punctuation), so prose such as "Token expired" survives; an all-letter
    # credential of 32+ characters falls to the opaque-run pattern below.
    re.compile(
        r"(?i)\b(bearer|token|basic)\s+(?=[A-Za-z0-9._~+/=-]*[0-9._~+/=-])[A-Za-z0-9._~+/=-]{6,}"
    ),
    re.compile(r"eyJ[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]*"),
    re.compile(r"[A-Za-z0-9_+/=-]{32,}"),
)
_CONTROL = re.compile(r"\x1b\[[0-9;]*[A-Za-z]|[\x00-\x1f\x7f]")


def redact(body: object, secrets: Iterable[str] = ()) -> str:
    """The provider's error body, safe to print. Empty for an empty body."""
    text = body if isinstance(body, str) else ("" if body is None else str(body))
    if not text:
        return ""
    for value in sorted({s for s in secrets if s and len(s) >= 4}, key=len, reverse=True):
        text = text.replace(value, MASK)
    text = _CONTROL.sub(" ", text)
    for pattern in _PATTERNS:
        text = pattern.sub(MASK, text)
    text = " ".join(text.split())
    if len(text) > MAX_CHARS:
        text = text[: MAX_CHARS - 3] + "..."
    return text


__all__ = ["MASK", "MAX_CHARS", "redact"]
