#!/usr/bin/env python3
"""Resolve issue ownership before automation.

Unknown ownership stays UNKNOWN. Labels, title, body, comments, and paths
contribute. This module does not mutate GitHub.
"""

from __future__ import annotations

KNOWN = frozenset(
    {
        "CODEBASE",
        "CROSS_REPO",
        "CI_PIPELINE",
        "HUMAN",
        "EXTERNAL",
        "FALSE_POSITIVE",
        "UNKNOWN",
    }
)

_CI_LABELS = frozenset(
    {"ci", "ci_pipeline", "ci-pipeline", "workflow", "github-actions", "pipeline"}
)
_HUMAN_LABELS = frozenset({"human", "architecture", "product", "needs-decision"})
_EXTERNAL_LABELS = frozenset({"external", "upstream", "vendor", "third-party"})
_FALSE_LABELS = frozenset({"false-positive", "false_positive", "invalid"})
_CODEBASE_LABELS = frozenset({"bug", "defect", "regression", "codebase"})

_CI_PHRASES = (
    ".github/workflows",
    "branch protection",
    "required check",
    "github actions",
    "ci pipeline",
)
_HUMAN_PHRASES = (
    "architecture decision",
    "product decision",
    "needs product",
    "human judgment",
)
_EXTERNAL_PHRASES = (
    "third-party outage",
    "upstream package",
    "org secret provisioning",
    "vendor outage",
)
_CODEBASE_PHRASES = (
    "traceback",
    "failing test",
    "null pointer",
    "source defect",
    "unit test",
)


def _label_names(raw: object) -> list[str]:
    names: list[str] = []
    if not isinstance(raw, list):
        return names
    for item in raw:
        if isinstance(item, dict):
            names.append(str(item.get("name") or ""))
        else:
            names.append(str(item))
    return [name.strip() for name in names if str(name).strip()]


def _comment_text(issue: dict) -> str:
    parts: list[str] = []
    for row in issue.get("comments") or []:
        if isinstance(row, dict):
            parts.append(str(row.get("body") or row.get("body_excerpt") or ""))
        else:
            parts.append(str(row))
    return "\n".join(parts)


def classify_ownership(issue: dict) -> str:
    """Return a known ownership class for one issue row."""
    explicit = str(issue.get("ownership") or "").strip().upper()
    if explicit in KNOWN and explicit != "":
        return explicit

    labels = {name.lower() for name in _label_names(issue.get("labels"))}
    blob = " ".join(
        [
            str(issue.get("title") or ""),
            str(issue.get("body") or issue.get("body_excerpt") or ""),
            _comment_text(issue),
            " ".join(str(path) for path in (issue.get("paths") or [])),
        ]
    ).lower()

    if labels & _CI_LABELS or any(phrase in blob for phrase in _CI_PHRASES):
        return "CI_PIPELINE"
    if labels & _HUMAN_LABELS or any(phrase in blob for phrase in _HUMAN_PHRASES):
        return "HUMAN"
    if labels & _EXTERNAL_LABELS or any(phrase in blob for phrase in _EXTERNAL_PHRASES):
        return "EXTERNAL"
    if labels & _FALSE_LABELS:
        return "FALSE_POSITIVE"
    if labels & _CODEBASE_LABELS or any(phrase in blob for phrase in _CODEBASE_PHRASES):
        return "CODEBASE"
    return "UNKNOWN"
