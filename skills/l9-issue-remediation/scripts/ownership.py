#!/usr/bin/env python3
"""Resolve issue ownership before automation.

Unknown ownership stays UNKNOWN. Labels, title, body, comments, and paths
contribute. This module does not mutate GitHub.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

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
# Written by their producers: ops/autonomy/cto_claims.py and l9-ci-core's nightly sink.
_REGISTRY_TITLE = "L9 CTO lane registry"
_NIGHTLY_TITLE = "Nightly findings (Core central scan)"
_NIGHTLY_MARKER = "<!-- l9-nightly-findings -->"
# Written by l9-ci-core tools/remediation_items.py, which closes the issue itself on the
# next green run. It recognises an item by marker and creator, and writes the marker as the
# last line of the body. The first identity publishes everywhere, the second in l9-deploy.
_ITEM_PUBLISHER = "l9-nightly-dispatch[bot]"
_ITEM_PUBLISHER_OF = {"quantum-l9/l9-deploy": "github-actions[bot]"}
_BOT_MARKER = re.compile(
    r"^<!-- l9-remediation-item/v1 kind=(run|security) key=([0-9a-f]{64}) -->[ \t]*$"
)
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_PIPELINE_PATH = re.compile(r"(?<![\w./-])(\.github/(?:workflows|actions)/[\w./-]*\w)")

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
_BLOCKING_IMPACT = re.compile(
    r"held publication|blocked witness|blocked activation|cannot activate|cannot birth",
    re.IGNORECASE,
)
_ARCHITECTURE_HOLD = re.compile(
    r"owner_ids_are_never_promoted|ADR-082|M-ANS-MEM-02|leave the entity held|"
    r"make no change|by policy|architecture decision",
    re.IGNORECASE,
)
_CONTRACT_HOLD = re.compile(
    r"DEC-RC-093|required contract|hard-skips?\s+`?\.l9/"
    r"|skips?\s+`\[project\.optional-dependencies\]`",
    re.IGNORECASE,
)
_COUNTED_SKIP = re.compile(r"^(lint/|biome)", re.IGNORECASE)
CONTRACT_VERSION = "1.9.2"
_FINDING = re.compile(r"`([^`]+)`[^\n]*\bin\s+`([^`]+)`")
_ALERT = re.compile(r"\[#(\d+)\]|#(\d+)")
_VULNERABILITY = re.compile(r"^- `([^`=\s]+==[^`\s]+)` \[([^\]\s]+)\]\(")
# Listings the tracker itself does not count.
_UNCOUNTED_SECTION = re.compile(r"(?i)advisory|not counted|^#+ (?:waived|fixed)\b")
# The totals l9-ci-core `tools/nightly_sink.py` states above its listings.
_STATED_COUNTS = (
    re.compile(r"(?m)^- All counted tools, open in code scanning: \*\*(\d+)\*\*"),
    re.compile(r"(?m)^- pip-audit, known vulnerabilities: \*\*(\d+)\*\*"),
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


def issue_text(issue: dict) -> str:
    """Return the full redacted body when present, else body, else excerpt."""
    return str(issue.get("body_redacted") or issue.get("body") or issue.get("body_excerpt") or "")


def _comment_text(issue: dict) -> str:
    rows = issue.get("comments") or []
    if not isinstance(rows, list):
        return ""
    return "\n".join(str(row.get("body") or "") for row in rows if isinstance(row, dict))


def _issue_blob(issue: dict) -> str:
    paths = " ".join(str(path) for path in (issue.get("paths") or []))
    return " ".join(
        [
            str(issue.get("title") or ""),
            issue_text(issue),
            paths,
        ]
    )


def is_nightly_tracker(issue: dict) -> bool:
    """True for the tracker itself, never for a defect that mentions it.

    A standing surface is skipped without verification, so a loose match (a title
    prefix, or the marker quoted in prose) would skip a real defect silently.
    """
    if str(issue.get("title") or "").strip() == _NIGHTLY_TITLE:
        return True
    return issue_text(issue).lstrip().startswith(_NIGHTLY_MARKER)


def is_standing_surface(issue: dict) -> bool:
    """True for CTO registries and nightly findings trackers."""
    labels = {name.lower() for name in _label_names(issue.get("labels"))}
    if labels & _STANDING_LABELS:
        return True
    if str(issue.get("title") or "").strip() == _REGISTRY_TITLE:
        return True
    return is_nightly_tracker(issue)


def _unfenced_lines(text: str) -> list[str]:
    """Lines outside code fences. A fence ends at the same character, at least as long."""
    lines, fence = [], ""
    for line in text.splitlines():
        mark = _FENCE.match(line)
        if not fence and mark:
            fence = mark.group(1)
        elif not fence:
            lines.append(line)
        elif mark and mark.group(1).startswith(fence) and not mark.group(2).strip():
            fence = ""
    return lines


def bot_managed_item(body: str, creator: str, repo: str) -> dict | None:
    """``{kind, key}`` of a remediation item, from its body and its creator, or None.

    The last line counts even inside a fence: the publisher cuts a long body short, which
    can leave a fence open above the marker it always writes last.
    """
    if creator not in {_ITEM_PUBLISHER, _ITEM_PUBLISHER_OF.get(repo.lower())}:
        return None
    text = body or ""
    last = [line for line in text.splitlines() if line.strip()][-1:]
    for line in [*last, *_unfenced_lines(text)]:
        match = _BOT_MARKER.match(line)
        if match:
            return {"kind": match.group(1), "key": match.group(2)}
    return None


def keeps_open(issue: dict, repo: str = "") -> bool:
    """True for an issue no pull request may close, from its row or its live record.

    A registry or tracker stays open for good. A bot-managed issue is closed by its
    publisher, once it has seen the job pass.
    """
    if issue.get("standing") is True or issue.get("bot_managed"):
        return True
    if is_standing_surface(issue):
        return True
    creator = str((issue.get("user") or {}).get("login") or "")
    return bot_managed_item(str(issue.get("body") or ""), creator, repo) is not None


def pipeline_paths(verification: dict) -> list[str]:
    """Workflow and action files the verified repair would edit."""
    named = [str(path) for path in (verification.get("inspected_paths") or [])]
    blob = "\n".join([*named, str(verification.get("repair_target") or "")])
    return sorted(set(_PIPELINE_PATH.findall(blob)))


def mark_standing(issue: dict) -> dict:
    """Mark a standing surface from its own label, title or marker.

    There is no defect to verify on a registry or tracker, so this needs no
    verification record. It never unmarks a row.
    """
    if is_standing_surface(issue):
        issue["standing"] = True
        issue["ownership"] = "UNKNOWN"
    return issue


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
    inspected = verification.get("inspected_paths") or []
    path_blob = " ".join(str(path) for path in inspected if str(path).strip())
    blob = f"{_issue_blob(issue)} {path_blob}"
    if _SOURCE_PATH.search(blob):
        return True
    source_class = str(verification.get("owning_source_class") or "").strip().lower()
    if source_class in _SOURCE_CLASSES and path_blob and _SOURCE_PATH.search(path_blob):
        return True
    lowered = blob.lower()
    return any(phrase in lowered for phrase in _CODEBASE_PHRASES)


def bind_verification(issue: dict, verification: dict) -> dict:
    """Bind a verification record to tip SHA, observed facts, and existing paths."""
    record = dict(verification)
    issue_id = str(issue.get("id") or "")
    named = str(record.get("issue") or "").strip()
    number = str(issue.get("number") or "")
    if named and issue_id and named not in {issue_id, number, f"#{number}"}:
        record["verification_bound"] = False
        record["bind_error"] = "issue mismatch"
        return record
    tip = str(record.get("tip_sha") or record.get("default_branch_sha") or "").strip()
    observed = record.get("observed")
    paths = [str(path) for path in (record.get("inspected_paths") or []) if str(path).strip()]
    if not tip or not isinstance(observed, dict) or not observed or not paths:
        record["verification_bound"] = False
        record["bind_error"] = "unbound verification"
        return record
    expected = str(record.get("expected_tip_sha") or issue.get("tip_sha") or "").strip()
    if expected and tip != expected:
        record["verification_bound"] = False
        record["bind_error"] = "tip mismatch"
        return record
    missing = {str(path) for path in (record.get("missing_paths") or []) if str(path).strip()}
    if missing & set(paths) or record.get("paths_exist") is False:
        record["verification_bound"] = False
        record["bind_error"] = "missing path"
        return record
    tip_root = record.get("tip_root") or issue.get("tip_root")
    existing = record.get("existing_paths")
    if tip_root:
        root = Path(str(tip_root))
        absent = [path for path in paths if not (root / path).is_file()]
        if absent:
            record["verification_bound"] = False
            record["bind_error"] = "missing path"
            return record
    elif isinstance(existing, list):
        present = {str(path) for path in existing}
        if any(path not in present for path in paths):
            record["verification_bound"] = False
            record["bind_error"] = "missing path"
            return record
    elif record.get("paths_exist") is not True:
        record["verification_bound"] = False
        record["bind_error"] = "existing paths required"
        return record
    record["verification_bound"] = True
    record["issue"] = named or issue_id
    record["tip_sha"] = tip
    return record


_UNIT_KEY = re.compile(r"[A-Z]+-\d+")


def derive_holds(issue: dict, verification: dict, text: str | None = None) -> dict:
    """Derive architecture holds and contract holds from verified evidence.

    Only the bound verification's ``observed`` facts create a hold: an explicit
    ``architecture_hold`` / ``contract_hold`` flag, or hold language recorded in
    the observation itself. Issue body and comment prose never does. It may be
    historical, negated, or about something else, so a match there is returned
    as an advisory ``hold_hints`` entry for the verifier and restricts nothing.

    A unit-level call (``text`` given) reads only the observation keyed by that
    unit's id. An issue-level call ignores unit-keyed observations, so one held
    unit cannot hold its independently actionable siblings.
    """
    observed = (
        verification.get("observed") if isinstance(verification.get("observed"), dict) else {}
    )
    source_text = text if text is not None else issue_text(issue)
    if text is not None:
        unit_match = re.search(r"\b([A-Z]+-\d+)\b", source_text or "")
        if unit_match and isinstance(observed.get(unit_match.group(1)), dict):
            observed = dict(observed.get(unit_match.group(1)) or {})
        else:
            observed = {k: v for k, v in observed.items() if not _UNIT_KEY.fullmatch(str(k))}
    else:
        observed = {k: v for k, v in observed.items() if not _UNIT_KEY.fullmatch(str(k))}
    evidence = json.dumps(observed, sort_keys=True)
    prose = " ".join([source_text or "", _comment_text(issue)])
    paths = [str(path) for path in (verification.get("inspected_paths") or []) if str(path).strip()]
    architecture_reason = ""
    contract_holds: list[str] = []
    arch = _ARCHITECTURE_HOLD.search(evidence)
    if arch or observed.get("architecture_hold") is True:
        if "M-ANS-MEM-02" in evidence:
            architecture_reason = "M-ANS-MEM-02 leave the entity held"
        elif "owner_ids_are_never_promoted" in evidence:
            architecture_reason = "owner_ids_are_never_promoted"
        else:
            architecture_reason = str(
                observed.get("decision")
                or observed.get("invariant")
                or (arch.group(0) if arch else "architecture hold")
            )
        if paths:
            architecture_reason = f"{architecture_reason} @ {', '.join(paths)}"
    contract = _CONTRACT_HOLD.search(evidence)
    if contract or observed.get("contract_hold") is True:
        contract_holds.append(
            str(observed.get("contract") or (contract.group(0) if contract else "contract hold"))
        )
    hints = sorted(
        {
            match.group(0)
            for pattern in (_ARCHITECTURE_HOLD, _CONTRACT_HOLD)
            for match in pattern.finditer(prose)
        }
    )
    return {
        "architecture_reason": architecture_reason,
        "architecture_hold": bool(architecture_reason),
        "contract_holds": contract_holds,
        "hold_hints": hints,
    }


def _requires_ci_edit(verification: dict) -> bool:
    if verification.get("repair_requires_workflow_edit") is True:
        return True
    if verification.get("repair_requires_ci_edit") is True:
        return True
    repair = str(verification.get("repair_target") or "").lower()
    if _PIPELINE_PATH.search(repair):
        return True
    inspected = [str(path) for path in (verification.get("inspected_paths") or [])]
    if (
        inspected
        and verification.get("repair_requires_workflow_edit") is not False
        and all(_PIPELINE_PATH.fullmatch(path) for path in inspected)
    ):
        # Nothing but workflow files was inspected, so that is where the repair is.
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
    """Raise low severity when bound observed facts show blocking impact."""
    if is_standing_surface(issue) or issue.get("standing") is True:
        return issue
    if str(issue.get("severity") or "low") != "low":
        return issue
    verification = issue.get("verification") if isinstance(issue.get("verification"), dict) else {}
    if verification.get("verification_bound") is not True:
        return issue
    observed = (
        verification.get("observed") if isinstance(verification.get("observed"), dict) else {}
    )
    blob = " ".join(
        [
            json.dumps(observed, sort_keys=True),
            str(observed.get("blocking_impact") or ""),
            str(observed.get("impact") or ""),
        ]
    )
    if (
        observed.get("blocking_impact") is True
        or observed.get("held_publication") is True
        or observed.get("blocked_witness") is True
        or _BLOCKING_IMPACT.search(blob)
    ):
        issue["severity"] = "high"
    return issue


def candidate_findings(issue: dict) -> list[dict]:
    """Counted nightly findings: a rule in a source path, or an advisory in a package."""
    if not is_nightly_tracker(issue):
        return []
    lines = issue.get("alert_lines") or {}
    findings: list[dict] = []
    advisory = False
    for line in issue_text(issue).splitlines():
        if line.startswith("#"):
            advisory = bool(_UNCOUNTED_SECTION.search(line))
        if advisory:
            continue
        known = _VULNERABILITY.match(line)
        if known:
            package, vulnerability = known.groups()
            findings.append({"rule": vulnerability, "path": package, "alert_id": ""})
            continue
        match = _FINDING.search(line)
        if not match:
            continue
        rule = match.group(1)
        if _COUNTED_SKIP.search(rule) or "advisory" in line.lower():
            continue
        alert = _ALERT.search(line)
        alert_id = ""
        if alert:
            alert_id = alert.group(1) or alert.group(2) or ""
        found = {"rule": rule, "path": match.group(2), "alert_id": alert_id}
        if alert_id in lines:
            found["line"] = lines[alert_id]
        findings.append(found)
    return findings


def unread_findings(issue: dict, read: int) -> int:
    """How many counted findings the tracker states beyond the ones it lists readably.

    GitHub's body limit cuts a long listing, and a new listing shape matches nothing.
    """
    if not is_nightly_tracker(issue):
        return 0
    stated = [pattern.search(issue_text(issue)) for pattern in _STATED_COUNTS]
    return max(0, sum(int(match.group(1)) for match in stated if match) - read)


def finding_id(tracker_id: str, finding: dict) -> str:
    """Stable id of one counted tracker finding; the key of its verification record."""
    alert = str(finding.get("alert_id") or "")
    return f"{tracker_id}/{alert or finding['rule'] + '@' + finding['path']}"


def finding_row(tracker: dict, finding: dict) -> dict:
    """A counted finding as an issue-shaped row, so it is verified and routed like one."""
    return {
        "id": finding_id(str(tracker.get("id") or ""), finding),
        "repo": tracker.get("repo"),
        "title": str(finding["rule"]),
        "body": f"`{finding['rule']}` in `{finding['path']}`",
        "labels": [],
        "state": "OPEN",
        "tracker": str(tracker.get("id") or ""),
        "finding": finding,
    }


def apply_verification(issue: dict, verification: dict | None) -> dict:
    """Write the post-verification class onto the issue row."""
    if not isinstance(verification, dict) or not verification:
        return issue
    if verification.get("verdict") == "unverified":
        return issue
    bound = bind_verification(issue, verification)
    issue["verification"] = bound
    if bound.get("verification_bound") is not True:
        issue["verification_bound"] = False
        issue["bind_error"] = str(bound.get("bind_error") or "unbound verification")
        return issue
    issue["verification_bound"] = True
    issue["ownership"] = classify_after_verification(issue, bound)
    issue["ownership_source"] = "verification"
    holds = derive_holds(issue, bound)
    if holds["architecture_reason"]:
        issue["architecture_reason"] = holds["architecture_reason"]
        issue["architecture_hold"] = True
    if holds["contract_holds"]:
        issue["contract_holds"] = holds["contract_holds"]
    if issue.get("architecture") is True and not holds["architecture_reason"]:
        issue.pop("architecture_reason", None)
        issue["architecture_hold"] = False
    if is_standing_surface(issue):
        issue["standing"] = True
        issue["ownership"] = "UNKNOWN"
        findings = candidate_findings(issue)
        if findings:
            issue["candidate_findings"] = findings
    else:
        raise_verified_severity(issue)
    if bound.get("owning_repo"):
        issue["owning_repo"] = str(bound.get("owning_repo"))
    if bound.get("cannot_edit_reason"):
        issue["cannot_edit_reason"] = str(bound.get("cannot_edit_reason"))
    return issue


def pack_version(skill_text: str) -> str:
    match = re.search(r"(?m)^\s*version:\s*([0-9.]+)\s*$", skill_text or "")
    return match.group(1) if match else ""


def refuse_stale_pack(skill_path: Path, expected: str = CONTRACT_VERSION) -> None:
    """Refuse a pack whose SKILL.md version does not match this contract."""
    version = pack_version(skill_path.read_text(encoding="utf-8"))
    if version != expected:
        raise SystemExit(f"BLOCKED: stale pack version {version or 'missing'}; expected {expected}")


def split_finding_units(issue: dict) -> list[dict]:
    """Split an issue that names independent defect ids or table rows."""
    body = issue_text(issue)
    units: list[dict] = []
    for line in body.splitlines():
        match = re.match(r"^\|\s*([A-Z]+-\d+)\s*\|(.*)\|$", line.strip())
        if not match:
            continue
        cells = [cell.strip() for cell in match.group(2).split("|")]
        units.append(
            {
                "unit_id": match.group(1),
                "parent_id": str(issue.get("id") or ""),
                "text": " | ".join(cells),
                "defect": cells[0] if cells else "",
                "evidence": cells[1] if len(cells) > 1 else "",
            }
        )
    if len(units) < 2:
        return []
    return units
