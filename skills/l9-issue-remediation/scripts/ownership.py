#!/usr/bin/env python3
"""Resolve issue ownership before automation.

Unknown ownership stays UNKNOWN. Labels, title, body, comments, and paths
contribute. This module does not mutate GitHub.
"""

from __future__ import annotations

import re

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
_STANDING_LABELS = frozenset({"l9-cto-registry"})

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
_CI_EDIT_PHRASES = (
    "branch protection",
    "required check",
    "action pin",
    "runner",
    "permissions",
    "secrets wiring",
)
_SOURCE_PATH = re.compile(
    r"(?:^|[\s`'\"(])(?:scripts|tests|src|ops)/|"
    r"\b[\w./-]+\.(?:py|js|ts|tsx|json|toml|lock|yml|yaml)\b|"
    r"\b[\w./-]*pin[\w./-]*\b|"
    r"\b(?:pyproject\.toml|package\.json|requirements[\w.-]*|uv\.lock)\b",
    re.IGNORECASE,
)
_SOURCE_CLASSES = frozenset({"source", "tests", "pins", "scripts"})
_BLOCKING = re.compile(
    r"\bcannot birth\b|\bcannot activate\b|\bcannot reproduce\b|\bblocks\b",
    re.IGNORECASE,
)
_FINDING = re.compile(r"`([^`]+)`[^\n]*\bin\s+`([^`]+)`")
_ALERT = re.compile(r"\[#(\d+)\]|#(\d+)")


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


def _issue_blob(issue: dict) -> str:
    paths = " ".join(str(path) for path in (issue.get("paths") or []))
    return " ".join(
        [
            str(issue.get("title") or ""),
            str(issue.get("body") or issue.get("body_excerpt") or ""),
            paths,
        ]
    )


def is_standing_surface(issue: dict) -> bool:
    """True for CTO registries and nightly findings trackers."""
    labels = {name.lower() for name in _label_names(issue.get("labels"))}
    if labels & _STANDING_LABELS:
        return True
    title = str(issue.get("title") or "").strip()
    if title == "L9 CTO lane registry" or title.startswith("Nightly findings"):
        return True
    body = str(issue.get("body") or issue.get("body_excerpt") or "")
    return "<!-- l9-nightly-findings -->" in body


def classify_ownership(issue: dict) -> str:
    """Return a known ownership class for one issue row."""
    explicit = str(issue.get("ownership") or "").strip().upper()
    if explicit in KNOWN and explicit != "":
        return explicit

    labels = {name.lower() for name in _label_names(issue.get("labels"))}
    # Comments are occurrence evidence. They do not reclassify ownership.
    blob = _issue_blob(issue).lower()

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


def _names_source_defect(issue: dict, verification: dict) -> bool:
    source_class = str(verification.get("owning_source_class") or "").strip().lower()
    if source_class in _SOURCE_CLASSES:
        return True
    inspected = verification.get("inspected_paths") or []
    path_blob = " ".join(str(path) for path in inspected if str(path).strip())
    blob = f"{_issue_blob(issue)} {path_blob}"
    if _SOURCE_PATH.search(blob):
        return True
    lowered = blob.lower()
    return any(phrase in lowered for phrase in _CODEBASE_PHRASES)


def _requires_ci_edit(verification: dict) -> bool:
    if verification.get("repair_requires_workflow_edit") is True:
        return True
    if verification.get("repair_requires_ci_edit") is True:
        return True
    repair = str(verification.get("repair_target") or "").lower()
    if ".github/workflows" in repair:
        return True
    return any(phrase in repair for phrase in _CI_EDIT_PHRASES)


def classify_after_verification(issue: dict, verification: dict | None) -> str:
    """Classify from the live check. Verification wins over keyword hints."""
    if not isinstance(verification, dict) or not verification:
        return classify_ownership(issue)

    if is_standing_surface(issue):
        return "UNKNOWN"

    labels = {name.lower() for name in _label_names(issue.get("labels"))}
    blob = _issue_blob(issue).lower()
    if labels & _HUMAN_LABELS or any(phrase in blob for phrase in _HUMAN_PHRASES):
        return "HUMAN"
    if labels & _EXTERNAL_LABELS or any(phrase in blob for phrase in _EXTERNAL_PHRASES):
        return "EXTERNAL"
    if labels & _FALSE_LABELS:
        return "FALSE_POSITIVE"

    if _requires_ci_edit(verification):
        return "CI_PIPELINE"

    if _names_source_defect(issue, verification):
        return "CODEBASE"

    verdict = str(verification.get("verdict") or "")
    if verdict == "exists" and verification.get("cannot_edit_reason"):
        return "UNKNOWN"
    if verdict == "exists":
        return "UNKNOWN"
    return classify_ownership({**issue, "ownership": ""})


def raise_verified_severity(issue: dict) -> dict:
    """Raise low severity when verified text shows blocking impact."""
    if is_standing_surface(issue) or issue.get("standing") is True:
        return issue
    if str(issue.get("severity") or "low") != "low":
        return issue
    blob = " ".join(
        [
            str(issue.get("title") or ""),
            str(issue.get("body") or issue.get("body_excerpt") or ""),
        ]
    )
    if _BLOCKING.search(blob):
        issue["severity"] = "high"
    return issue


def candidate_findings(issue: dict) -> list[dict]:
    """Return counted nightly findings that name a source path."""
    title = str(issue.get("title") or "")
    body = str(issue.get("body") or issue.get("body_excerpt") or "")
    if not (title.startswith("Nightly findings") or "<!-- l9-nightly-findings -->" in body):
        return []
    findings: list[dict] = []
    for line in body.splitlines():
        match = _FINDING.search(line)
        if not match:
            continue
        alert = _ALERT.search(line)
        alert_id = ""
        if alert:
            alert_id = alert.group(1) or alert.group(2) or ""
        findings.append(
            {
                "rule": match.group(1),
                "path": match.group(2),
                "alert_id": alert_id,
            }
        )
    return findings


def apply_verification(issue: dict, verification: dict | None) -> dict:
    """Write the post-verification class onto the issue row."""
    if not isinstance(verification, dict) or not verification:
        return issue
    issue["verification"] = verification
    issue["ownership"] = classify_after_verification(issue, verification)
    issue["ownership_source"] = "verification"
    if is_standing_surface(issue):
        issue["standing"] = True
        issue["ownership"] = "UNKNOWN"
        findings = candidate_findings(issue)
        if findings:
            issue["candidate_findings"] = findings
    else:
        raise_verified_severity(issue)
    if verification.get("owning_repo"):
        issue["owning_repo"] = str(verification.get("owning_repo"))
    if verification.get("cannot_edit_reason"):
        issue["cannot_edit_reason"] = str(verification.get("cannot_edit_reason"))
    return issue
