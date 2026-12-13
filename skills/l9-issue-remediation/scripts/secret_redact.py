#!/usr/bin/env python3
"""Thin wrapper around ops/graphiti/hydration/redaction.py for issue text.

Adds bearer and assignment-secret coverage. Never prints secret values.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

_REDACTION_PATH = (
    Path(__file__).resolve().parents[3] / "ops" / "graphiti" / "hydration" / "redaction.py"
)

_ASSIGNMENT = re.compile(r"(?i)\b(token|secret|password|api[_-]?key)\b\s*[=:]\s*\S+")
_BEARER = re.compile(r"(?i)\b(authorization\s*:\s*)?bearer\s+\S+")
_AUTH_HEADER = re.compile(r"(?i)\bauthorization\s*:\s*\S+(?:\s+\S+)?")
_HEX_REV = re.compile(r"\b[0-9a-fA-F]{7,40}\b")


def _load_redact_pii():
    spec = importlib.util.spec_from_file_location("l9_issue_redaction", _REDACTION_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("BLOCKED: redaction.py is unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.redact_pii


_REDACT_PII = _load_redact_pii()


def redact_secrets(text: str) -> str:
    """Return text with PII and secret-shaped values replaced.

    Hexadecimal revisions stay intact so phone redaction cannot rewrite a git SHA.
    """
    held: list[str] = []

    def _hold(match: re.Match[str]) -> str:
        held.append(match.group(0))
        return f"L9HEXREV{len(held) - 1}TOKEN"

    cleaned = _REDACT_PII(_HEX_REV.sub(_hold, text or ""))
    cleaned = _BEARER.sub("Bearer [REDACTED]", cleaned)
    cleaned = _AUTH_HEADER.sub("Authorization: [REDACTED]", cleaned)
    cleaned = _ASSIGNMENT.sub(r"\1=[REDACTED]", cleaned)
    for index in range(len(held) - 1, -1, -1):
        cleaned = cleaned.replace(f"L9HEXREV{index}TOKEN", held[index])
    return cleaned
