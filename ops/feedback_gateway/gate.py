"""Fail-closed intake decisions for the L9 Feedback workflow.

This module does not call GitHub, n8n, or Odoo.sh. Publication stays closed
while a blocker in ``workflow_blockers`` is true. Screenshot bytes are never
written here.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from compose_issue_body import NO_RESPONSE, compose_issue  # noqa: E402

DESTINATION_REPO = "cryptoxdog/IB-Odoo_19"
EVIDENCE_REF = "evidence/user-intakes"
PROTECTED_REFS = frozenset({"Staging", "Production", "Development"})
MODEL_ID = "deepseek-flash"
MODELS_THAT_SEE_IMAGES = frozenset({"deepseek-flash"})
TEXT_ONLY_MODELS = frozenset({"deepseek-v4-pro"})
CHAT_BASIC_USER = "l9-feedback"
ALLOWED_MIME = {"image/png": ".png", "image/jpeg": ".jpg"}
MAX_ATTACHMENT_BYTES = 8 * 1024 * 1024
P_TO_SEVERITY_CODE = {"P1": "S2", "P2": "S3", "P3": "S4"}
P_TO_LABELS = {
    "P1": ("sev:S2", "priority:P1"),
    "P2": ("sev:S3", "priority:P2"),
    "P3": ("sev:S4", "priority:P3"),
}
_INTAKE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
_SHOT = re.compile(r"^screenshot-\d{2}\.(png|jpg)$")

BLOCK_ORIGIN = "origin:user is not an admitted label"
BLOCK_EVIDENCE = (
    "screenshot publication is blocked: odoo.sh receives every push and branch builds are unproven"
)
BLOCK_CHAT_AUTH = "hosted chat authentication is not bound"
BLOCK_SERVER = "n8n server version was not reported by the API"


@dataclass(frozen=True)
class Decision:
    publication_enabled: bool
    blockers: tuple[str, ...]
    labels: tuple[str, ...] = ()
    severity: str | None = None
    urgent: bool = False


def evidence_ref_is_safe() -> bool:
    """GitHub Actions ignore a non-deploy push. Odoo.sh does not.

    ``cryptoxdog/IB-Odoo_19`` has an active webhook to ``www.odoo.sh`` for
    every ``push``. Whether that project builds an unlisted branch is not
    visible from GitHub, so the preferred evidence ref is not safe to create.
    """
    return False


def assert_ref_allowed(ref: str) -> None:
    if ref in PROTECTED_REFS:
        msg = f"{ref} is a deployment ref; intake evidence cannot be written there"
        raise ValueError(msg)


def evidence_relpath(intake_id: str, when: datetime, filename: str) -> str:
    if not _INTAKE_ID.fullmatch(intake_id):
        msg = "intake id must be a single safe token"
        raise ValueError(msg)
    if not _SHOT.fullmatch(filename):
        msg = "screenshot filename must be screenshot-NN.png or screenshot-NN.jpg"
        raise ValueError(msg)
    if when.tzinfo is None:
        msg = "evidence date must be timezone-aware UTC"
        raise ValueError(msg)
    day = when.astimezone(tz=when.tzinfo).strftime("%Y-%m-%d")
    return f"docs/user-intakes/{day}/{intake_id}/{filename}"


def attachment_blockers(mime: str, size: int, filename: str) -> tuple[str, ...]:
    blockers: list[str] = []
    if mime not in ALLOWED_MIME:
        blockers.append(f"attachment type {mime} is not png or jpeg")
    if size <= 0 or size > MAX_ATTACHMENT_BYTES:
        blockers.append("attachment size is outside the accepted range")
    try:
        evidence_relpath("intake", _utc(), filename)
    except ValueError as exc:
        blockers.append(str(exc))
    return tuple(blockers)


def _utc() -> datetime:
    from datetime import UTC

    return datetime.now(UTC)


def workflow_blockers(
    *,
    origin_admitted: bool = False,
    chat_auth_bound: bool = False,
    server_version_known: bool = False,
) -> tuple[str, ...]:
    blockers: list[str] = []
    if not origin_admitted:
        blockers.append(BLOCK_ORIGIN)
    if not evidence_ref_is_safe():
        blockers.append(BLOCK_EVIDENCE)
    if not chat_auth_bound:
        blockers.append(BLOCK_CHAT_AUTH)
    if not server_version_known:
        blockers.append(BLOCK_SERVER)
    return tuple(blockers)


def sees_images(model_id: str) -> bool:
    return model_id in MODELS_THAT_SEE_IMAGES


def publication_decision(
    *,
    kind: str,
    impact: str | None,
    product: str,
    origin_admitted: bool = False,
    has_screenshot: bool = False,
    chat_auth_bound: bool = False,
    server_version_known: bool = False,
) -> Decision:
    blockers = list(
        workflow_blockers(
            origin_admitted=origin_admitted,
            chat_auth_bound=chat_auth_bound,
            server_version_known=server_version_known,
        )
    )
    if product.strip().lower() != "odoo":
        blockers.append("report is outside the Odoo intake")
    if kind == "improvement":
        blockers.append("improvement form binding is not admitted")
    if kind not in {"bug", "feature", "improvement"}:
        blockers.append("issue kind is not a supported intake route")
    urgent = impact == "P0"
    if urgent:
        blockers.append("P0 uses the urgent route, not routine publication")
    severity = P_TO_SEVERITY_CODE.get(impact) if kind == "bug" else None
    labels: list[str] = []
    if kind == "bug" and impact in P_TO_SEVERITY_CODE:
        labels.extend(P_TO_LABELS[impact])
    elif kind == "bug" and impact is not None and not urgent:
        blockers.append("defect impact is not a known P tier")
    if has_screenshot and not evidence_ref_is_safe():
        if BLOCK_EVIDENCE not in blockers:
            blockers.append(BLOCK_EVIDENCE)
    if origin_admitted:
        labels.append("origin:user")
    return Decision(
        publication_enabled=not blockers,
        blockers=tuple(blockers),
        labels=tuple(labels),
        severity=severity,
        urgent=urgent,
    )


def severity_choice(form_text: str, impact: str) -> str | None:
    """The form's own severity option for a known non-urgent P tier."""
    code = P_TO_SEVERITY_CODE.get(impact)
    if code is None:
        return None
    form = yaml.safe_load(form_text)
    for element in form.get("body") or []:
        if element.get("id") != "severity":
            continue
        for option in (element.get("attributes") or {}).get("options") or []:
            if str(option).startswith(code):
                return str(option)
    return None


def render_bug(
    form_text: str,
    *,
    title: str,
    problem: str,
    evidence: str,
    impact: str | None,
    reproduce: str | None = None,
) -> Any:
    """Render a bug body. Unknown impact leaves severity unanswered.

    ``mechanical`` is empty so the composer cannot stamp this checkout's SHA
    onto the Odoo version field.
    """
    answers: dict[str, Any] = {"problem": problem, "evidence": evidence}
    if reproduce:
        answers["reproduce"] = reproduce
    if impact is not None:
        choice = severity_choice(form_text, impact)
        if choice is not None:
            answers["severity"] = choice
    return compose_issue(
        form_text,
        answers,
        title=title,
        form_file="1-bug.yml",
        form_source="feedback-gateway",
        mechanical={},
    )


def claim_intake(ledger: dict[str, dict[str, Any]], intake_id: str) -> dict[str, Any]:
    """One slot per intake id. A retry sees the same slot and creates nothing new."""
    if not _INTAKE_ID.fullmatch(intake_id):
        msg = "intake id must be a single safe token"
        raise ValueError(msg)
    existing = ledger.get(intake_id)
    if existing is not None:
        return {
            "intake_id": intake_id,
            "duplicate": True,
            "issue_number": existing.get("issue_number"),
        }
    slot = {"intake_id": intake_id, "duplicate": False, "issue_number": None}
    ledger[intake_id] = slot
    return dict(slot)


def version_was_not_invented(body: str) -> bool:
    return f"### Version / commit\n\n{NO_RESPONSE}" in body


__all__ = [
    "BLOCK_CHAT_AUTH",
    "BLOCK_EVIDENCE",
    "BLOCK_ORIGIN",
    "BLOCK_SERVER",
    "Decision",
    "claim_intake",
    "evidence_ref_is_safe",
    "evidence_relpath",
    "publication_decision",
    "render_bug",
    "version_was_not_invented",
    "workflow_blockers",
]
