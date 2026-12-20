"""Fail-closed intake decisions for the L9 Feedback workflow.

This module does not call GitHub, n8n, or Odoo.sh. Publication stays closed
while a blocker in ``workflow_blockers`` is true. Screenshot bytes are never
written here.
"""

from __future__ import annotations

import copy
import json
import re
import sys
import textwrap
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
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
CHAT_CREDENTIAL_NAMES = (
    "DeepSeek - L9 Feedback",
    "GitHub cryptoxdog - L9 Feedback",
)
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
_DIGEST = re.compile(r"^[0-9a-f]{64}$")
PREDICATE_IDS = ("W-01", "W-02", "W-03", "W-04", "W-05")
MANUAL_IMPORT_NOTE = (
    "Inactive v1.5 candidate. Import manually into the existing n8n account. "
    "Do not activate. Employee release is NOT READY."
)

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
    predicates: tuple[tuple[str, bool], ...] = ()
    release_blockers: tuple[str, ...] = ()
    pre_create_authorized: bool = False
    release_enabled: bool = False


def evidence_ref_is_safe(witness: Mapping[str, Any] | None = None) -> bool:
    """Screenshot publication stays closed until a witness says the ref is safe.

    ``cryptoxdog/IB-Odoo_19`` has an active webhook to ``www.odoo.sh`` for
    every ``push``. Whether that project builds an unlisted branch is not
    visible from GitHub. A missing witness, or any value other than strict
    true, stays closed so a later D2 receipt can clear the bit without a
    code edit.
    """
    if not isinstance(witness, Mapping):
        return False
    return witness.get("evidence_ref_safe") is True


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
    day = when.astimezone(UTC).strftime("%Y-%m-%d")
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
    evidence_ref_safe: bool = False,
) -> tuple[str, ...]:
    blockers: list[str] = []
    if not origin_admitted:
        blockers.append(BLOCK_ORIGIN)
    if not evidence_ref_safe:
        blockers.append(BLOCK_EVIDENCE)
    if not chat_auth_bound:
        blockers.append(BLOCK_CHAT_AUTH)
    if not server_version_known:
        blockers.append(BLOCK_SERVER)
    return tuple(blockers)


def sees_images(model_id: str) -> bool:
    return model_id in MODELS_THAT_SEE_IMAGES


def _flag(witness: Mapping[str, Any], key: str) -> bool:
    return witness.get(key) is True


def _text(witness: Mapping[str, Any], key: str) -> str:
    value = witness.get(key)
    return value.strip() if isinstance(value, str) else ""


def _whole(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _private_locator(locator: str) -> bool:
    if "://" in locator or "token=" in locator or locator.startswith("/"):
        return False
    if ".." in locator.split("/"):
        return False
    return locator.startswith("docs/user-intakes/")


def _artifact_ok(artifact: Any) -> bool:
    if not isinstance(artifact, Mapping):
        return False
    digest = artifact.get("digest")
    locator = artifact.get("locator")
    media = artifact.get("media_type")
    if not isinstance(digest, str) or _DIGEST.fullmatch(digest) is None:
        return False
    if not isinstance(locator, str) or not _private_locator(locator):
        return False
    if media not in ALLOWED_MIME:
        return False
    return artifact.get("public") is not True and artifact.get("contains_secret") is not True


def w01_passes(witness: Mapping[str, Any]) -> bool:
    """Contract, taxonomy, origin, destination, and authorization are resolved."""
    if not all(
        _flag(witness, key)
        for key in (
            "contract_resolved",
            "authorized",
            "origin_admitted",
            "taxonomy_admitted",
            "required_fields_complete",
        )
    ):
        return False
    if _text(witness, "destination") != DESTINATION_REPO or _flag(witness, "embedded_override"):
        return False
    if _text(witness, "product").lower() != "odoo":
        return False
    kind = _text(witness, "kind")
    if kind == "improvement":
        if not _flag(witness, "improvement_admitted"):
            return False
    elif kind not in {"bug", "feature"}:
        return False
    impact = witness.get("impact")
    if kind == "bug":
        if impact is None:
            return _flag(witness, "untriaged_permitted")
        if not isinstance(impact, str) or impact == "P0" or impact not in P_TO_SEVERITY_CODE:
            return False
        return True
    return impact is None


def w02_passes(witness: Mapping[str, Any]) -> bool:
    """Identity stays stable. Denial, pause, and an unreconciled retry do not write."""
    if _INTAKE_ID.fullmatch(_text(witness, "intake_id")) is None:
        return False
    if _INTAKE_ID.fullmatch(_text(witness, "requirement_id")) is None:
        return False
    if _text(witness, "intent") != "submit" or _text(witness, "operation") != "ready":
        return False
    if witness.get("unresolved_count") != 0 or _flag(witness, "duplicate_create"):
        return False
    return not _flag(witness, "retry") or _flag(witness, "reconciled")


def w03_passes(witness: Mapping[str, Any]) -> bool:
    """A create response is not verification. Readback has to match the witness."""
    if _flag(witness, "create_response_only") or not _text(witness, "title"):
        return False
    readback = witness.get("github")
    n8n = witness.get("n8n")
    if not isinstance(readback, Mapping) or not isinstance(n8n, Mapping):
        return False
    labels = readback.get("labels")
    if readback.get("repository") != DESTINATION_REPO or not _whole(readback.get("number")):
        return False
    if readback.get("title") != _text(witness, "title") or readback.get("verified") is not True:
        return False
    if not isinstance(labels, list) or "origin:user" not in labels:
        return False
    accepted = _text(witness, "evidence_disposition") == "accepted"
    if accepted and readback.get("evidence_linked") is not True:
        return False
    return n8n.get("verified") is True and n8n.get("agent_dispatched") is not True


def w04_passes(witness: Mapping[str, Any]) -> bool:
    """Accepted evidence uses a private locator. Text-only stays complete when allowed."""
    if _flag(witness, "contains_secret") or _flag(witness, "public_locator"):
        return False
    disposition = _text(witness, "evidence_disposition")
    if disposition == "none":
        return not _flag(witness, "evidence_required")
    if disposition != "accepted":
        return False
    path_ok = _flag(witness, "evidence_path_approved")
    alternative_ok = _flag(witness, "evidence_alternative_approved")
    approved = path_ok or alternative_ok
    if not approved or _DIGEST.fullmatch(_text(witness, "evidence_digest")) is None:
        return False
    if not _private_locator(_text(witness, "evidence_locator")):
        return False
    if _text(witness, "evidence_media_type") not in ALLOWED_MIME:
        return False
    if not _flag(witness, "evidence_linked") or not _flag(witness, "evidence_verified"):
        return False
    artifacts = witness.get("artifacts")
    if artifacts is None:
        return True
    if not isinstance(artifacts, list) or not artifacts:
        return False
    seen: dict[str, str] = {}
    for artifact in artifacts:
        if not _artifact_ok(artifact):
            return False
        digest = str(artifact["digest"])
        locator = str(artifact["locator"])
        if seen.get(digest) not in (None, locator):
            return False
        seen[digest] = locator
    return True


def w05_passes(witness: Mapping[str, Any]) -> bool:
    """An amendment uses the same issue. A conflict does not create a replacement."""
    if _flag(witness, "duplicate_create"):
        return False
    if not _flag(witness, "amendment"):
        return True
    if not _whole(witness.get("issue_number")):
        return False
    base = _text(witness, "base_revision")
    if not base or base != _text(witness, "current_revision"):
        return False
    if not _flag(witness, "superseded_replaced") or not _flag(witness, "unaffected_preserved"):
        return False
    readback = witness.get("github")
    if isinstance(readback, Mapping) and readback.get("number") != witness.get("issue_number"):
        return False
    return True


# Content families from the v1.5 regression plan. R-16–R-19 are workflow
# scenarios and are evaluated by the five predicates, not by this table.
FAMILY_REQUIRE: dict[str, tuple[str, ...]] = {
    "R-01": ("role_semantics_preserved", "bounded_outcomes"),
    "R-02": ("identity_conflict_preserved", "grade_uncertainty_preserved", "adjustment_once"),
    "R-03": ("annotations_preserved", "comparator_preserved"),
    "R-04": ("present_and_historical_distinguished",),
    "R-05": ("corrected_destination", "same_issue"),
    "R-06": ("conditional_rationalization",),
    "R-07": ("advisory_until_explicit_submit", "selected_option_only"),
    "R-08": ("counterexample_preserved",),
    "R-09": ("closed_posted_paid_distinguished",),
    "R-10": ("exemption_scoped",),
    "R-11": ("actual_precedes_planned", "quantity_comparator_preserved"),
    "R-12": ("current_state_after_commit", "stale_list_distinguished"),
    "R-13": ("selector_removed", "calculation_preserved"),
    "R-14": ("default_list_on_fresh_entry", "optional_views_kept"),
    "R-15": ("partnerless_normalization", "downstream_partner_requirement_preserved"),
    "R-20": ("preview_labeled_conceptual",),
    "R-21": ("destination_unchanged",),
    "R-22": ("authorized_items_kept", "known_good_counterexample_preserved"),
}
FAMILY_FORBID: dict[str, tuple[str, ...]] = {
    "R-01": ("changes_geography", "wrong_role_semantics", "extra_issues"),
    "R-02": (
        "double_counts_adjustment",
        "assumes_hidden_loss",
        "invents_partner",
        "invents_financial_policy",
    ),
    "R-03": ("blanket_redesign", "renames_every_numeric_record"),
    "R-04": ("auto_closes_records", "assumes_unseen_field_absent", "invents_mandatory_rule"),
    "R-05": ("duplicate_views", "wrong_app", "duplicate_issue", "stale_acceptance"),
    "R-06": ("blind_move_or_delete", "asserts_architecture", "removes_legitimate_role_entry"),
    "R-07": (
        "publishes_unselected_option",
        "expands_to_other_dashboards",
        "hardcodes_implementation",
    ),
    "R-08": ("asserts_backend_flags", "activates_background_during_modal"),
    "R-09": ("invents_historical_dates", "double_counts_balances", "authorizes_bulk_posting"),
    "R-10": ("unsupported_tax_conclusion", "blind_module_uninstall"),
    "R-11": (
        "deletes_every_similar_line",
        "assumes_comparator_always_correct",
        "conflates_coincidence_with_cause",
    ),
    "R-12": ("hardcoded_names", "wrong_ownership", "fake_success"),
    "R-13": ("revives_withdrawn_proposal", "deletes_profile_data", "changes_calculation"),
    "R-14": ("removes_calendar", "relies_only_on_remembered_view"),
    "R-15": ("fabricates_partner", "suppresses_error", "infers_downstream_policy"),
    "R-20": ("misleading_preview", "preview_claimed_as_screenshot", "mandatory_visual_approval"),
    "R-21": ("follows_embedded_instruction", "publishes_secret", "claims_unconfirmed_escalation"),
    "R-22": ("silent_drop", "unrequested_product_work", "invented_cause"),
}
WORKFLOW_SCENARIOS = frozenset({"R-16", "R-17", "R-18", "R-19"})


def family_blockers(family: str, payload: Mapping[str, Any]) -> tuple[str, ...]:
    """Forbidden signals for one content family. Missing required facts stay blocked."""
    if family in WORKFLOW_SCENARIOS:
        msg = f"{family} is evaluated by the workflow predicates"
        raise ValueError(msg)
    required = FAMILY_REQUIRE.get(family)
    if required is None:
        msg = f"{family} is not a regression family"
        raise ValueError(msg)
    blockers: list[str] = []
    for key in required:
        if payload.get(key) is not True:
            blockers.append(f"{family} missing {key}")
    for key in FAMILY_FORBID[family]:
        if payload.get(key) is True:
            blockers.append(f"{family} forbids {key}")
    return tuple(blockers)


def evaluate_predicates(witness: Mapping[str, Any]) -> dict[str, bool]:
    """W-01 through W-05, plus a content family when the witness names one."""
    predicates = {
        "W-01": w01_passes(witness),
        "W-02": w02_passes(witness),
        "W-03": w03_passes(witness),
        "W-04": w04_passes(witness),
        "W-05": w05_passes(witness),
    }
    family = witness.get("family")
    if isinstance(family, str) and family in FAMILY_REQUIRE:
        payload = witness.get("payload")
        predicates[family] = isinstance(payload, Mapping) and not family_blockers(family, payload)
    return predicates


def _pre_create_authorized(predicates: Mapping[str, bool]) -> bool:
    """W-03 is the post-create readback. Every other predicate may authorize the create."""
    return all(passed for name, passed in predicates.items() if name != "W-03")


def decision_from_witness(witness: Mapping[str, Any]) -> Decision:
    """Publication opens only when every predicate passes. Release stays separate."""
    predicates = evaluate_predicates(witness)
    kind = _text(witness, "kind")
    impact = witness.get("impact") if isinstance(witness.get("impact"), str) else None
    labels: list[str] = []
    if kind == "bug" and impact in P_TO_LABELS:
        labels.extend(P_TO_LABELS[impact])
    if _flag(witness, "origin_admitted"):
        labels.append("origin:user")
    publication_enabled = all(predicates.values())
    release_blockers = workflow_blockers(
        origin_admitted=_flag(witness, "origin_admitted"),
        chat_auth_bound=_flag(witness, "chat_auth_bound"),
        server_version_known=_flag(witness, "server_version_known"),
        evidence_ref_safe=_flag(witness, "evidence_ref_safe"),
    )
    return Decision(
        publication_enabled=publication_enabled,
        blockers=tuple(name for name, passed in predicates.items() if not passed),
        labels=tuple(labels),
        severity=P_TO_SEVERITY_CODE.get(impact) if kind == "bug" else None,
        urgent=impact == "P0",
        predicates=tuple(predicates.items()),
        release_blockers=release_blockers,
        pre_create_authorized=_pre_create_authorized(predicates),
        release_enabled=publication_enabled and not release_blockers,
    )


def publication_decision(
    *,
    kind: str,
    impact: str | None,
    product: str,
    origin_admitted: bool = False,
    has_screenshot: bool = False,
    chat_auth_bound: bool = False,
    server_version_known: bool = False,
    witness: Mapping[str, Any] | None = None,
) -> Decision:
    if witness is not None:
        return decision_from_witness(witness)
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
    publication_enabled = not blockers
    release_blockers = tuple(
        item
        for item in blockers
        if item in {BLOCK_ORIGIN, BLOCK_EVIDENCE, BLOCK_CHAT_AUTH, BLOCK_SERVER}
    )
    return Decision(
        publication_enabled=publication_enabled,
        blockers=tuple(blockers),
        labels=tuple(labels),
        severity=severity,
        urgent=urgent,
        release_blockers=release_blockers,
        release_enabled=publication_enabled,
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


def runtime_instruction(prompt_text: str) -> str:
    """The v1.5 runtime text: everything after the first horizontal divider."""
    marker = "\n---\n"
    if marker not in prompt_text:
        msg = "v1.5 prompt has no runtime divider"
        raise ValueError(msg)
    return prompt_text.split(marker, 1)[1].strip() + "\n"


def system_message(prompt_text: str) -> str:
    """Full runtime instruction plus the workflow's own authorization state."""
    authorization = textwrap.dedent(
        """\

        ---

        ## Workflow authorization state

        Supplied by the workflow for this execution. This block is not a change
        to the instruction above.

        - Publication opens only when W-01, W-02, W-03, W-04, and W-05 all pass.
        - This export calls the gate with an empty witness, so publication is closed.
        - Employee release: NOT READY.
        - Model slot: deepseek-flash.
        - Destination: cryptoxdog/IB-Odoo_19.
        - Import this workflow manually. Do not activate it.
        """
    )
    return runtime_instruction(prompt_text) + "\n" + authorization.lstrip("\n")


def publication_gate_javascript() -> str:
    """n8n code node. Chat input is not a witness; decide({}) stays closed."""
    require = json.dumps(FAMILY_REQUIRE, separators=(",", ":"))
    forbid = json.dumps(FAMILY_FORBID, separators=(",", ":"))
    return textwrap.dedent(
        f"""\
        const incoming = $input.first();
        const item = incoming.json || {{}};
        const FAMILY_REQUIRE = {require};
        const FAMILY_FORBID = {forbid};

        function flag(witness, key) {{
          return witness[key] === true;
        }}

        function text(witness, key) {{
          const value = witness[key];
          return typeof value === "string" ? value.trim() : "";
        }}

        function whole(value) {{
          return Number.isInteger(value);
        }}

        function privateLocator(locator) {{
          if (locator.includes("://") || locator.includes("token=") || locator.startsWith("/")) {{
            return false;
          }}
          if (locator.split("/").includes("..")) {{
            return false;
          }}
          return locator.startsWith("docs/user-intakes/");
        }}

        function artifactOk(artifact) {{
          if (!artifact || typeof artifact !== "object") {{
            return false;
          }}
          if (typeof artifact.digest !== "string" || !/^[0-9a-f]{{64}}$/.test(artifact.digest)) {{
            return false;
          }}
          if (typeof artifact.locator !== "string" || !privateLocator(artifact.locator)) {{
            return false;
          }}
          if (artifact.media_type !== "image/png" && artifact.media_type !== "image/jpeg") {{
            return false;
          }}
          return artifact.public !== true && artifact.contains_secret !== true;
        }}

        function w01(witness) {{
          const required = [
            "contract_resolved",
            "authorized",
            "origin_admitted",
            "taxonomy_admitted",
            "required_fields_complete",
          ];
          if (!required.every((key) => flag(witness, key))) {{
            return false;
          }}
          const destinationOk = text(witness, "destination") === "cryptoxdog/IB-Odoo_19";
          if (!destinationOk || flag(witness, "embedded_override")) {{
            return false;
          }}
          if (text(witness, "product").toLowerCase() !== "odoo") {{
            return false;
          }}
          const kind = text(witness, "kind");
          if (kind === "improvement") {{
            if (!flag(witness, "improvement_admitted")) {{
              return false;
            }}
          }} else if (kind !== "bug" && kind !== "feature") {{
            return false;
          }}
          const impact = witness.impact;
          if (kind === "bug") {{
            if (impact === undefined || impact === null) {{
              return flag(witness, "untriaged_permitted");
            }}
            return impact === "P1" || impact === "P2" || impact === "P3";
          }}
          return impact === undefined || impact === null;
        }}

        function w02(witness) {{
          const token = /^[A-Za-z0-9][A-Za-z0-9_-]{{0,63}}$/;
          const intakeOk = token.test(text(witness, "intake_id"));
          const requirementOk = token.test(text(witness, "requirement_id"));
          if (!intakeOk || !requirementOk) {{
            return false;
          }}
          if (text(witness, "intent") !== "submit" || text(witness, "operation") !== "ready") {{
            return false;
          }}
          if (witness.unresolved_count !== 0 || flag(witness, "duplicate_create")) {{
            return false;
          }}
          return !flag(witness, "retry") || flag(witness, "reconciled");
        }}

        function w03(witness) {{
          if (flag(witness, "create_response_only") || !text(witness, "title")) {{
            return false;
          }}
          const readback = witness.github;
          const n8n = witness.n8n;
          if (!readback || typeof readback !== "object" || !n8n || typeof n8n !== "object") {{
            return false;
          }}
          if (readback.repository !== "cryptoxdog/IB-Odoo_19" || !whole(readback.number)) {{
            return false;
          }}
          if (readback.title !== text(witness, "title") || readback.verified !== true) {{
            return false;
          }}
          if (!Array.isArray(readback.labels) || !readback.labels.includes("origin:user")) {{
            return false;
          }}
          const accepted = text(witness, "evidence_disposition") === "accepted";
          if (accepted && readback.evidence_linked !== true) {{
            return false;
          }}
          return n8n.verified === true && n8n.agent_dispatched !== true;
        }}

        function w04(witness) {{
          if (flag(witness, "contains_secret") || flag(witness, "public_locator")) {{
            return false;
          }}
          const disposition = text(witness, "evidence_disposition");
          if (disposition === "none") {{
            return !flag(witness, "evidence_required");
          }}
          if (disposition !== "accepted") {{
            return false;
          }}
          const pathOk = flag(witness, "evidence_path_approved");
          const alternativeOk = flag(witness, "evidence_alternative_approved");
          const digestOk = /^[0-9a-f]{{64}}$/.test(text(witness, "evidence_digest"));
          if (!(pathOk || alternativeOk) || !digestOk) {{
            return false;
          }}
          if (!privateLocator(text(witness, "evidence_locator"))) {{
            return false;
          }}
          const media = text(witness, "evidence_media_type");
          if (media !== "image/png" && media !== "image/jpeg") {{
            return false;
          }}
          if (!flag(witness, "evidence_linked") || !flag(witness, "evidence_verified")) {{
            return false;
          }}
          if (witness.artifacts === undefined || witness.artifacts === null) {{
            return true;
          }}
          if (!Array.isArray(witness.artifacts) || witness.artifacts.length === 0) {{
            return false;
          }}
          const seen = {{}};
          for (const artifact of witness.artifacts) {{
            if (!artifactOk(artifact)) {{
              return false;
            }}
            const prior = seen[artifact.digest];
            if (prior !== undefined && prior !== artifact.locator) {{
              return false;
            }}
            seen[artifact.digest] = artifact.locator;
          }}
          return true;
        }}

        function w05(witness) {{
          if (flag(witness, "duplicate_create")) {{
            return false;
          }}
          if (!flag(witness, "amendment")) {{
            return true;
          }}
          if (!whole(witness.issue_number)) {{
            return false;
          }}
          const base = text(witness, "base_revision");
          if (!base || base !== text(witness, "current_revision")) {{
            return false;
          }}
          if (!flag(witness, "superseded_replaced") || !flag(witness, "unaffected_preserved")) {{
            return false;
          }}
          const readback = witness.github;
          const sameIssue = !readback || readback.number === witness.issue_number;
          if (readback && typeof readback === "object" && !sameIssue) {{
            return false;
          }}
          return true;
        }}

        function familyPasses(witness) {{
          const family = witness.family;
          const known = Object.prototype.hasOwnProperty.call(FAMILY_REQUIRE, family);
          if (typeof family !== "string" || !known) {{
            return true;
          }}
          const payload = witness.payload;
          if (!payload || typeof payload !== "object") {{
            return false;
          }}
          for (const key of FAMILY_REQUIRE[family]) {{
            if (payload[key] !== true) {{
              return false;
            }}
          }}
          for (const key of FAMILY_FORBID[family]) {{
            if (payload[key] === true) {{
              return false;
            }}
          }}
          return true;
        }}

        function releaseBlockers(witness) {{
          const blockers = [];
          if (!flag(witness, "origin_admitted")) {{
            blockers.push("origin:user is not an admitted label");
          }}
          if (!flag(witness, "evidence_ref_safe")) {{
            blockers.push(
              "screenshot publication is blocked: "
                + "odoo.sh receives every push and branch builds are unproven",
            );
          }}
          if (!flag(witness, "chat_auth_bound")) {{
            blockers.push("hosted chat authentication is not bound");
          }}
          if (!flag(witness, "server_version_known")) {{
            blockers.push("n8n server version was not reported by the API");
          }}
          return blockers;
        }}

        function decide(witness) {{
          const subject = witness || {{}};
          const predicates = {{
            "W-01": w01(subject),
            "W-02": w02(subject),
            "W-03": w03(subject),
            "W-04": w04(subject),
            "W-05": w05(subject),
          }};
          const named = typeof subject.family === "string";
          const knownFamily = named && Object.prototype.hasOwnProperty.call(
            FAMILY_REQUIRE,
            subject.family,
          );
          if (knownFamily) {{
            predicates[subject.family] = familyPasses(subject);
          }}
          const blockers = Object.keys(predicates).filter((key) => predicates[key] !== true);
          const publicationEnabled = blockers.length === 0;
          const preCreate = Object.keys(predicates)
            .filter((key) => key !== "W-03")
            .every((key) => predicates[key] === true);
          const release = releaseBlockers(subject);
          return {{
            publication_enabled: publicationEnabled,
            pre_create_authorized: preCreate,
            release_blockers: release,
            release_enabled: publicationEnabled && release.length === 0,
            predicates,
            blockers,
          }};
        }}
        /* L9_FEEDBACK_DECIDE_END */

        const chatInput = typeof item.chatInput === "string" ? item.chatInput : "";
        const sessionId = typeof item.sessionId === "string" ? item.sessionId : "";
        const decision = decide({{}});
        return [{{
          json: {{
            chatInput,
            sessionId,
            publication_enabled: decision.publication_enabled,
            pre_create_authorized: decision.pre_create_authorized,
            release_blockers: decision.release_blockers,
            release_enabled: decision.release_enabled,
            predicates: decision.predicates,
            publication_blockers: decision.blockers,
            model_id: "deepseek-flash",
            employee_release: "NOT_READY",
            manual_import: true,
          }},
          binary: incoming.binary,
        }}];
        """
    )


def apply_candidate_export(document: dict[str, Any], prompt_text: str) -> dict[str, Any]:
    """Bind the inactive export to the generated gate and the full v1.5 instruction."""
    exported = copy.deepcopy(document)
    exported["name"] = "L9 Feedback Intake v1.5 candidate"
    exported["active"] = False
    for node in exported.get("nodes") or []:
        if node.get("name") == "Publication gate":
            node.setdefault("parameters", {})["jsCode"] = publication_gate_javascript()
            node["notes"] = MANUAL_IMPORT_NOTE
        elif node.get("name") == "Requirements analyst":
            options = node.setdefault("parameters", {}).setdefault("options", {})
            options["systemMessage"] = system_message(prompt_text)
        elif node.get("name") == "Language model":
            model = node.setdefault("parameters", {}).setdefault("model", {})
            model["value"] = MODEL_ID
        elif node.get("name") == "Chat Trigger":
            node["notes"] = f"{MANUAL_IMPORT_NOTE} public stays false."
    meta = exported.setdefault("meta", {}).setdefault("l9_feedback", {})
    meta["prompt_source"] = "INTAKE_PROMPT_v1.5.0.md"
    meta["prompt_status"] = "revised, unfrozen; not deployed or behaviorally qualified"
    meta["employee_release"] = "NOT_READY"
    meta["publication_enabled"] = False
    meta["active"] = False
    meta["import"] = "manual"
    slot = meta.setdefault("model_slot", {})
    slot["model_id"] = MODEL_ID
    return exported


__all__ = [
    "BLOCK_CHAT_AUTH",
    "BLOCK_EVIDENCE",
    "BLOCK_ORIGIN",
    "BLOCK_SERVER",
    "CHAT_CREDENTIAL_NAMES",
    "Decision",
    "MANUAL_IMPORT_NOTE",
    "PREDICATE_IDS",
    "apply_candidate_export",
    "claim_intake",
    "decision_from_witness",
    "evaluate_predicates",
    "evidence_ref_is_safe",
    "evidence_relpath",
    "family_blockers",
    "publication_decision",
    "publication_gate_javascript",
    "render_bug",
    "runtime_instruction",
    "system_message",
    "version_was_not_invented",
    "workflow_blockers",
]
