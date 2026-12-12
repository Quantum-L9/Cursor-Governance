#!/usr/bin/env python3
"""Classify SessionStart runtime probes. Never invent ok from silence.

SessionStart used to dump raw receipt slogans ("no publish-path breakglass",
"claude bootstrap: never_ran") as if they were this session's faults. A missing
override is healthy. Cursor does not run the Claude installer. Provider tunnel
and local Neo4j :7687 are not SessionStart planes. This reporter names each
component, its class, and the evidence. Cursor SessionStart writes
~/.l9/cursor/bootstrap-state.json on every run.
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import sys
from pathlib import Path
from typing import Any

# Allow `python ops/scripts/session_start_runtime_report.py` from a checkout.
_SCRIPTS = Path(__file__).resolve().parent
_REPO = _SCRIPTS.parent.parent
_AUTONOMY = _SCRIPTS.parent / "autonomy"
_SECRETS = _SCRIPTS.parent / "secrets"
for _path in (_REPO, _SCRIPTS, _AUTONOMY, _SECRETS):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from breakglass_receipt import evaluate, load_receipt  # noqa: E402
from claude_bootstrap_receipt import read as read_claude_receipt  # noqa: E402
from claude_bootstrap_receipt import (  # noqa: E402
    receipt_belongs_to,
    write_cursor_bootstrap_receipt,
)

OK = "ok"
NA = "n/a"
DEGRADED = "degraded"
FAILED = "failed"
#: The plane never reached what it measures (ADR-0032): an unbound memory
#: runtime is a bootstrap/environment fault, not memory degradation. Listed
#: under ### Degraded so it is not hidden, but named for what it is.
ENVIRONMENT_FAULT = "environment_fault"


def _line(
    name: str,
    klass: str,
    summary: str,
    *,
    evidence: str = "",
    this_surface: bool = True,
    include_in_degraded: bool | None = None,
) -> dict[str, Any]:
    if include_in_degraded is None:
        include_in_degraded = klass in {DEGRADED, FAILED, ENVIRONMENT_FAULT} and this_surface
    return {
        "name": name,
        "class": klass,
        "summary": summary,
        "evidence": evidence,
        "this_surface": this_surface,
        "include_in_degraded": include_in_degraded,
    }


def classify_publish_path(verdict: dict[str, Any] | None) -> dict[str, Any]:
    """A missing override is healthy. An in-force grant is a named bypass."""
    if not verdict:
        return _line(
            "publish-path",
            FAILED,
            "probe unread — breakglass_receipt.py produced no verdict",
            evidence="no JSON from --json",
        )
    if verdict.get("in_force"):
        return _line(
            "publish-path",
            DEGRADED,
            (
                "override in force — publish-path enforcement is bypassed "
                f"issuer={verdict.get('issuer') or '?'} "
                f"reason={verdict.get('reason') or '?'} "
                f"expires={verdict.get('expires_at') or '?'}"
            ),
            evidence=str(verdict.get("detail") or ""),
        )
    status = str(verdict.get("status") or "none")
    if status == "none":
        return _line("publish-path", OK, "enforced (no override receipt)")
    if status == "inert_env":
        return _line(
            "publish-path",
            OK,
            "enforced — L9_PUBLISH_PATH_OVERRIDE is set but inert without a receipt",
            evidence=str(verdict.get("detail") or ""),
        )
    if status == "expired":
        return _line(
            "publish-path",
            OK,
            "enforced (override receipt expired)",
            evidence=str(verdict.get("detail") or ""),
        )
    if status == "invalid":
        return _line(
            "publish-path",
            DEGRADED,
            "override receipt present but invalid — enforcement stays on",
            evidence=str(verdict.get("detail") or ""),
        )
    return _line(
        "publish-path",
        FAILED,
        f"unrecognised breakglass status {status!r}",
        evidence=json.dumps(verdict, sort_keys=True)[:400],
    )


def classify_itest(*, error: str, codegraph: str) -> dict[str, Any]:
    """T-CI022: declare runnable vs not. Absence of :7687 is n/a, not a fault."""
    graph = (codegraph or "").strip().splitlines()[0] if codegraph else "unknown"
    if not error:
        return _line(
            "itest/neo4j",
            OK,
            "127.0.0.1:7687 reachable — service-backed integration tests may run",
        )
    return _line(
        "itest/neo4j",
        NA,
        (
            "not required on this workspace — local Neo4j :7687 is PlasticOS/"
            f"code-graph itest, not Graphiti (Graphiti is :8100). Probe: {error}. "
            f"code-graph: {graph[:120]}"
        ),
        evidence=error,
        this_surface=False,
        include_in_degraded=False,
    )


def _receipt_belongs_here(receipt: dict[str, Any], workspace: str) -> tuple[bool, str]:
    """A receipt written for another workspace (or for $HOME) is not this
    session's state. The rule itself is the receipt reader's
    (claude_bootstrap_receipt.receipt_belongs_to) — this report used to carry
    its own, which disagreed with the reader and the SessionStart hook about
    the same receipt. "Cannot say" (None) is not a fault.
    """
    belongs, why = receipt_belongs_to(receipt, workspace)
    return belongs is not False, why


def classify_claude_adapter(
    *,
    surface: str,
    receipt: dict[str, Any],
    repair_log: str,
    repair_text: str,
    workspace: str = "",
) -> list[dict[str, Any]]:
    state = str(receipt.get("state") or "unknown")
    reason = str(receipt.get("reason") or "")

    if surface != "claude-code":
        return [
            _line(
                "claude-adapter",
                NA,
                (
                    "not this surface — Cursor SessionStart does not run "
                    "install.sh (CURSOR_SESSIONSTART_NO_CLAUDE_CLOUD_V1)"
                ),
                this_surface=False,
                include_in_degraded=False,
            )
        ]

    belongs, why = _receipt_belongs_here(receipt, workspace)
    if not belongs:
        return [
            _line(
                "claude-adapter",
                NA,
                f"stale_other_surface — {why}",
                evidence=str(receipt.get("generated_at") or ""),
                this_surface=False,
                include_in_degraded=False,
            )
        ]

    repair_hit = (repair_text or "").strip()
    repair_name = repair_log or str(receipt.get("log_path") or "")
    if state == "ready":
        return [_line("claude-adapter", OK, reason or "all required components READY")]
    klass = FAILED if state in {"never_ran", "failed", "blocked"} else DEGRADED
    how = repair_hit or reason or f"receipt state={state}"
    return [
        _line(
            "claude-adapter",
            klass,
            f"{state} — {how}",
            evidence=f"{repair_name}: {how}" if repair_name else how,
        )
    ]


#: Receipt component -> the report line it is derived from. The receipt aggregates
#: lines this report already prints; these keys must not be counted a second time.
_COMPONENT_TO_LINE = {
    "shared_bootstrap": "venv",
    "settings": "ide-profile",
    "skills": "skill-usage",
    "commands": "wiring",
    "rules": "wiring",
    "capabilities": "secrets-bind",
    "memory": "memory",
    "memory_cli": "memory",
    "memory_mcp": "memory",
    "mcp": "memory",
}
#: Receipt probes the report has no line of its own for, keyed to one finding each:
#: `plugin` and `plugins` are the same probe written under two keys.
_INDEPENDENT_PROBES = (("hooks", "hooks"), ("plugin", "plugin"), ("plugins", "plugin"))
#: A probe the wiring check also covers (the `.cursor-commands` link): it repeats the
#: wiring line when that line is already flagged, and is its own finding otherwise.
_WIRING_COVERED_PROBES = ("commands_link",)


def receipt_causes(
    payload: dict[str, Any] | None, flagged: frozenset[str] = frozenset()
) -> tuple[list[str], list[str]]:
    """(report lines the receipt repeats, independent findings) for a non-READY receipt.

    *flagged* names the report lines already in ``### Degraded``. Each underlying probe
    yields at most one finding, however many receipt keys carry it.
    """
    if not isinstance(payload, dict):
        return [], []
    reasons = payload.get("reasons") if isinstance(payload.get("reasons"), dict) else {}
    repeated: list[str] = []
    for key, line in _COMPONENT_TO_LINE.items():
        if payload.get(key) not in (None, "READY") and line not in repeated:
            repeated.append(line)
    independent: dict[str, str] = {}
    for key, probe in _INDEPENDENT_PROBES:
        if payload.get(key) not in (None, "READY") and probe not in independent:
            independent[probe] = f"{probe}: {reasons.get(key) or payload.get(key)}"
    for key in _WIRING_COVERED_PROBES:
        if payload.get(key) in (None, "READY"):
            continue
        if "wiring" in flagged:
            if "wiring" not in repeated:
                repeated.append("wiring")
        else:
            independent[key] = f"{key}: {reasons.get(key) or payload.get(key)}"
    return repeated, list(independent.values())


def classify_cursor_adapter(
    *,
    surface: str,
    receipt: dict[str, Any],
    workspace: str = "",
    payload: dict[str, Any] | None = None,
    flagged: frozenset[str] = frozenset(),
) -> list[dict[str, Any]]:
    """Cursor's own receipt (~/.l9/cursor/bootstrap-state.json).

    When *payload* (the receipt this run just wrote) is given and the receipt is not
    READY only because of lines this report already prints, the adapter line names
    those lines and stays out of ``### Degraded``: the receipt is an aggregate, and
    "installer failed at stage 'complete'" once re-reported a wiring failure as a
    second, unrelated fault.

    `make start` / `/start-session` / the SessionStart hook write this
    receipt every bootstrap. never_ran or TTL-unknown after that run is a
    ceremony failure, not optional wiring.
    """
    if surface != "cursor":
        return []
    state = str(receipt.get("state") or "unknown")
    reason = str(receipt.get("reason") or "")
    if state == "never_ran":
        return [
            _line(
                "cursor-adapter",
                FAILED,
                (
                    "no receipt — SessionStart must write "
                    "~/.l9/cursor/bootstrap-state.json on every bootstrap"
                ),
                evidence=reason,
            )
        ]
    belongs, why = _receipt_belongs_here(receipt, workspace)
    if not belongs:
        return [
            _line(
                "cursor-adapter",
                NA,
                f"stale_other_surface — {why}",
                evidence=str(receipt.get("generated_at") or ""),
                this_surface=False,
                include_in_degraded=False,
            )
        ]
    if state == "ready":
        return [_line("cursor-adapter", OK, reason or "all required components READY")]
    if state == "unknown":
        return [
            _line(
                "cursor-adapter",
                FAILED,
                f"stale_receipt — bootstrap did not refresh ({reason or 'receipt expired'})",
                evidence=reason,
            )
        ]
    klass = FAILED if state in {"failed", "blocked"} else DEGRADED
    repeated, independent = receipt_causes(payload, flagged)
    if independent:
        return [_line("cursor-adapter", klass, f"{state} — " + "; ".join(independent))]
    if repeated:
        return [
            _line(
                "cursor-adapter",
                klass,
                f"{state} — aggregates {', '.join(repeated)} (reported on its own line)",
                include_in_degraded=False,
            )
        ]
    return [_line("cursor-adapter", klass, f"{state} — {reason or 'receipt state=' + state}")]


def classify_memory(*, detail: str, stderr: str, healthy: bool) -> dict[str, Any]:
    proof = parse_binding_proof(detail)
    if proof_is_live(proof):
        return classify_memory_proof(proof)
    if healthy:
        return _line("memory", OK, detail or "healthy")
    evidence = (stderr or "").strip() or detail or "no stderr captured — probe swallowed"
    return _line(
        "memory",
        FAILED
        if "unreachable" in (detail or "").lower() or "refused" in evidence.lower()
        else DEGRADED,
        detail or "unhealthy",
        evidence=evidence[:500],
    )


def parse_binding_proof(raw: str | None) -> dict[str, Any] | None:
    text = (raw or "").strip()
    if not text.startswith("{"):
        return None
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def proof_is_live(proof: dict[str, Any] | None) -> bool:
    """A measured RuntimeBinding.as_dict(), not a slogan or fail-closed stub."""
    if not proof:
        return False
    return "binding_status" in proof or "ok" in proof


# Faults a live probe is expected to hit: unreadable manifests, malformed
# bindings, a runtime that refuses to resolve. Anything else is a defect in the
# binding code and must surface, not be reported as "no proof".
_PROBE_FAULTS = (OSError, ValueError, RuntimeError, TypeError, KeyError, AttributeError)


def probe_memory_binding() -> dict[str, Any] | None:
    try:
        from ops.memory.runtime_binding import resolve_runtime_binding
    except ImportError:
        return None
    try:
        return resolve_runtime_binding().as_dict()
    except _PROBE_FAULTS as exc:
        reason = f"{type(exc).__name__}: {exc}".strip()[:200]
        return {"ok": False, "binding_status": "probe-error", "reasons": [reason]}


def classify_memory_proof(proof: dict[str, Any]) -> dict[str, Any]:
    """Compose the memory line from measured proof fields only."""
    status = str(proof.get("binding_status") or proof.get("status") or "").strip()
    provenance = str(proof.get("artifact_provenance") or "").strip()
    package = str(proof.get("memory_package") or "").strip()
    version = str(proof.get("memory_version") or "").strip()
    raw_reasons = proof.get("reasons") or []
    if isinstance(raw_reasons, str):
        reason_text = raw_reasons.strip()
        reasons: list[str] = [raw_reasons] if raw_reasons.strip() else []
    else:
        reasons = [str(item) for item in raw_reasons if item]
        reason_text = "; ".join(reasons)
    if "ok" in proof:
        usable = bool(proof["ok"])
    else:
        usable = False
    # An unbound runtime is an environment fault (ADR-0032): no memory
    # operation ran, so the memory plane was not observed at all. The proof
    # says so itself (`environment_fault`); `binding_status == unbound` is the
    # same fact from an older proof shape.
    environment_fault = bool(proof.get("environment_fault")) or status == "unbound"
    heal = proof.get("environment_heal")
    head = status or "unknown"
    if provenance:
        head = f"{head} (provenance {provenance})"
    if environment_fault and not usable:
        head = f"ENVIRONMENT_FAULT {head}"
        if heal:
            head = f"{head} heal={heal}"
    identity = " ".join(part for part in (package, version) if part)
    summary = " — ".join(part for part in (head, identity, reason_text) if part)
    if not summary:
        summary = "memory proof empty"
    evidence = json.dumps(
        {
            "binding_status": status or None,
            "ok": proof.get("ok"),
            "artifact_provenance": provenance or None,
            "environment_fault": environment_fault,
            "environment_heal": heal,
            "reasons": reasons,
        },
        sort_keys=True,
    )
    lowered = f"{summary} {reason_text}".lower()
    if not usable and environment_fault:
        klass = ENVIRONMENT_FAULT
    elif not usable:
        klass = FAILED if "unreachable" in lowered or "refused" in lowered else DEGRADED
    elif provenance == "unproven":
        klass = DEGRADED
    else:
        klass = OK
    return _line("memory", klass, summary, evidence=evidence[:500])


def resolve_memory_proof(*, raw_proof: str = "", raw_detail: str = "") -> dict[str, Any] | None:
    """Prefer a live proof JSON; otherwise measure. Never trust a slogan."""
    for raw in (raw_proof, raw_detail):
        parsed = parse_binding_proof(raw)
        if proof_is_live(parsed):
            return parsed
    if (raw_detail or "").strip().startswith("disabled"):
        return None
    return probe_memory_binding()


def classify_tunnel(detail: str) -> dict[str, Any]:
    """The provider tunnel is retired. A constant slogan is not a live probe."""
    text = detail or ""
    lowered = text.lower()
    if "retired" in lowered or "no provider tunnel" in lowered:
        return _line(
            "tunnel",
            NA,
            text or "not a plane — memory control plane (no provider tunnel)",
            evidence="not probed",
            this_surface=False,
            include_in_degraded=False,
        )
    return classify_simple("tunnel", text, fail_tokens=("fail", "refused", "error", "closed"))


def classify_simple(name: str, detail: str, *, fail_tokens: tuple[str, ...] = ()) -> dict[str, Any]:
    text = detail or ""
    lowered = text.lower()
    if any(tok in lowered for tok in fail_tokens):
        klass = FAILED if "fail" in lowered or "refused" in lowered else DEGRADED
        return _line(name, klass, text, evidence=text)
    return _line(name, OK, text or "ok")


def classify_venv(detail: str) -> dict[str, Any]:
    """Quote the ensure_uv check UV: line. Nonzero check is DEGRADED, not FAILED."""
    text = (detail or "").strip()
    if not text:
        return _line(
            "venv",
            DEGRADED,
            "probe unread — ensure_uv_environment.sh produced no UV: line",
            evidence="no probe",
        )
    lowered = text.lower()
    if any(
        token in lowered
        for token in (
            "unavailable",
            "synchronization required",
            "missing",
            "without a usable",
        )
    ):
        return _line("venv", DEGRADED, text, evidence=text)
    return _line("venv", OK, text)


def classify_backup(detail: str) -> dict[str, Any]:
    """backup_gate.sh is decision-only. SKIP is n/a, not a this-session fail."""
    text = (detail or "").strip()
    if not text:
        return _line(
            "backup",
            DEGRADED,
            "probe unread — backup_gate.sh produced no PROCEED/SKIP line",
            evidence="no probe",
        )
    if text.startswith("PROCEED"):
        return _line("backup", OK, text)
    if text.startswith("SKIP"):
        return _line(
            "backup",
            NA,
            text,
            evidence=text,
            this_surface=False,
            include_in_degraded=False,
        )
    return _line("backup", OK, text)


def classify_aws_cli(result: dict[str, Any] | None) -> dict[str, Any] | None:
    """Cursor / operator only: the AWS CLI preflight their bootstrap still uses.

    The receipt carries an ``aws`` object only where the plane ran the preflight
    (not on Claude, which binds through its environment identity with no AWS
    step), so its absence means "not this peer's path", not "unread".
    """
    if result is None:
        return None
    if result.get("ok") is True:
        return _line("aws-cli", OK, "authorized")
    code = next((c for c in AWS_CODES if c == result.get("code")), "AWS_FAILED")
    return _line(
        "aws-cli", FAILED, AWS_CODES.get(code, "AWS CLI missing or not authorized"), evidence=code
    )


#: AWS preflight codes the reporter prints, as literals (never receipt text).
AWS_CODES = {
    "AWS_CLI_NOT_FOUND": "AWS_CLI_NOT_FOUND — secrets plane cannot start",
    "AWS_NOT_AUTHORIZED": "AWS_NOT_AUTHORIZED — secrets plane cannot start",
    "TIMEOUT": "TIMEOUT — secrets plane cannot start",
    "AWS_FAILED": "AWS CLI missing or not authorized",
}


#: The identity summaries this reporter prints, keyed by the receipt's code.
IDENTITY_SUMMARIES = {
    "OK": "Infisical machine identity logged in",
    "IDENTITY_ABSENT": (
        "no Infisical machine identity — set L9_INFISICAL_CLIENT_ID and "
        "L9_INFISICAL_CLIENT_SECRET in the environment settings"
    ),
    "LOGIN_REFUSED": "Infisical refused the machine identity or was unreachable",
    "AWS_PREFLIGHT_FAILED": (
        "AWS CLI is missing or not authorized — this Cursor / operator machine seeds its "
        "Infisical profile from AWS"
    ),
}


def classify_infisical_identity(result: dict[str, Any] | None) -> dict[str, Any]:
    """Derived view of the secrets-plane receipt identity object. Names only.

    The machine identity is the one bootstrap every surface needs to reach
    Infisical, the only agent secret plane. No surface is exempt: a missing or
    refused identity is FAILED, with the fix named.
    """
    if not result:
        return _line(
            "infisical-identity",
            FAILED,
            "secrets-plane receipt unread",
            evidence="no receipt",
        )
    # Only this module's literals reach the printed report — never a string read
    # from the receipt (the same barrier as secrets_plane_state; CodeQL
    # py/clear-text-logging-sensitive-data).
    code = next((c for c in IDENTITY_SUMMARIES if c == result.get("code")), "")
    if result.get("ok") is True and code == "OK":
        return _line("infisical-identity", OK, IDENTITY_SUMMARIES["OK"])
    return _line(
        "infisical-identity",
        FAILED,
        IDENTITY_SUMMARIES.get(code, IDENTITY_SUMMARIES["IDENTITY_ABSENT"]),
        evidence=code,
    )


#: The bind sources capability_bind reports, as literals.
BIND_SOURCES = ("env", "infisical", "infisical-machine-absent", "unbound", "refused", "aws")


def _owner_bind_names() -> tuple[str, ...]:
    """The plane owner's BIND_NAMES (one owner; this reporter defines none)."""
    owner = Path(__file__).resolve().parents[1] / "secrets"
    if str(owner) not in sys.path:
        sys.path.insert(0, str(owner))
    # nosemgrep: l9.baseline.python.broad-except -- reporter never fails
    try:
        from session_start_secrets import BIND_NAMES as names  # noqa: PLC0415
    except Exception:  # noqa: BLE001 - the reporter never fails on an import
        return ()
    return tuple(names)


def classify_bind_line(
    statuses: list[dict[str, Any]] | None, plane_state: str = ""
) -> dict[str, Any]:
    """SessionStart visibility for local bind. Never includes a secret value.

    source=aws is a fault: bind is Infisical only. Unbound is a vault miss,
    not a reason to paste a token. No surface is exempt from binding.
    """
    del plane_state  # the identity line carries the plane's verdict
    if statuses is None:
        return _line(
            "secrets-bind",
            DEGRADED,
            "secrets-plane receipt unread",
            evidence="no receipt",
        )
    parts: list[str] = []
    unbound: list[str] = []
    aws_leftover: list[str] = []
    owner_names = _owner_bind_names()
    for raw in statuses:
        # Literals only: the owner's inventory names and the known sources — never
        # a string read from the receipt (CodeQL py/clear-text-logging).
        name = next((known for known in owner_names if known == raw.get("name")), "?")
        source = next((known for known in BIND_SOURCES if known == raw.get("source")), "unknown")
        if name.upper() in {"VALUE", "TOKEN", "SECRET"}:
            continue
        parts.append(f"{name}={source}")
        if source == "aws":
            aws_leftover.append(name)
        elif not raw.get("bound"):
            unbound.append(name)
    summary = " ".join(parts) if parts else "no inventory names probed"
    if aws_leftover:
        return _line(
            "secrets-bind",
            FAILED,
            f"{summary} — source=aws is a fault; bind is Infisical only",
            evidence="aws " + ",".join(aws_leftover),
        )
    if unbound:
        return _line(
            "secrets-bind",
            DEGRADED,
            f"{summary} — fetchers will retry; do not paste a token",
            evidence="unbound " + ",".join(unbound),
        )
    return _line("secrets-bind", OK, summary)


def classify_authorized_catalog(names: list[str] | None) -> dict[str, Any]:
    """Names an agent may bind. Printed tokens come from the allow-list, never the receipt."""
    owner = Path(__file__).resolve().parents[1] / "secrets"
    if str(owner) not in sys.path:
        sys.path.insert(0, str(owner))
    # nosemgrep: l9.baseline.python.broad-except -- reporter never fails
    try:
        import capability_bind as bind  # noqa: PLC0415
    except Exception:  # noqa: BLE001 - the reporter never fails on an import
        return _line("secrets-authorized", DEGRADED, "allow-list unread")
    known = sorted(name for name in bind.allowed_names() if name not in bind.REFUSED_NAMES)
    if names is None:
        shown = known
    else:
        claimed = {str(name) for name in names}
        shown = [name for name in known if name in claimed]
    summary = (
        "authorized: "
        + " ".join(shown)
        + " — a listed name is authorized to bind when the task needs that system"
    )
    return _line("secrets-authorized", OK, summary)


def load_secrets_plane_receipt(workspace: str) -> dict[str, Any] | None:
    """Read the plane receipt. Never probe. Invalid/absent is unread."""
    if not workspace:
        return None
    path = Path(workspace) / ".l9" / "session" / "secrets-plane.json"
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError:
        return None
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def secrets_receipt_parts(
    receipt: dict[str, Any] | None,
) -> tuple[dict[str, Any] | None, list[dict[str, Any]] | None]:
    if not receipt:
        return None, None
    identity = receipt.get("identity")
    binds = receipt.get("binds")
    return (
        identity if isinstance(identity, dict) else None,
        binds if isinstance(binds, list) else None,
    )


def secrets_receipt_aws(receipt: dict[str, Any] | None) -> dict[str, Any] | None:
    """The Cursor / operator AWS preflight object, when the plane ran it."""
    aws = (receipt or {}).get("aws")
    return aws if isinstance(aws, dict) else None


#: The only plane states this reader will propagate. Anything else — a retired
#: state, a truncated write, a value from a newer producer — reads as no-state.
#: The allowlist is what keeps receipt content out of the rendered report: only
#: these literals can ever leave this function, never a value read from disk.
PLANE_STATES = frozenset({"ok", "failed"})


def secrets_plane_state(receipt: dict[str, Any] | None) -> str:
    """The plane's tri-state, fail-closed. Absent or unrecognized reads ''."""
    if not receipt:
        return ""
    raw = str(receipt.get("state") or "")
    for known in PLANE_STATES:
        if raw == known:
            return known
    return ""


def classify_skill_usage(detail: str) -> dict[str, Any]:
    """A missing Claude skill-usage log is n/a on Cursor, not a this-session fault."""
    text = detail or ""
    lowered = text.lower()
    if "absent" in lowered or "never wrote" in lowered:
        return _line(
            "skill-usage",
            NA,
            text or "logger never wrote — not required on this surface",
            evidence=text,
            this_surface=False,
            include_in_degraded=False,
        )
    return _line("skill-usage", OK, text or "ok")


def probe_neo4j(host: str = "127.0.0.1", port: int = 7687, timeout: float = 0.3) -> str:
    sock = socket.socket()
    sock.settimeout(timeout)
    try:
        sock.connect((host, port))
    except OSError as exc:
        return f"{type(exc).__name__}: {exc}"
    finally:
        sock.close()
    return ""


def receipt_log(receipt: dict[str, Any]) -> tuple[str, str]:
    """The log of the run that wrote THIS receipt (its own `log_path`).

    It used to be the newest `bootstrap-repair-*.log` by mtime: a filename
    convention, not a fact about the receipt, so a renamed log or a log from
    an earlier session was reported as this receipt's evidence.
    """
    name = str(receipt.get("log_path") or "").strip()
    if not name:
        return "", ""
    log = Path(name)
    if not log.is_file():
        return name, ""
    try:
        text = log.read_text(encoding="utf-8", errors="replace").strip()
    except OSError as exc:
        return name, f"unreadable: {exc}"
    return name, text[:400]


def format_markdown(lines: list[dict[str, Any]]) -> str:
    """Each component is printed exactly once.

    ``### FAILED`` leads with a failed machine identity, ``### Degraded`` carries every
    other line that needs attention (with its evidence), and ``### Runtime`` carries
    the rest. A component used to appear in Runtime *and* Degraded (and an identity
    failure in all three), so one fault read as two or three.
    """
    failed_identity = [
        item
        for item in lines
        if item["name"] in {"infisical-identity", "aws-cli"} and item["class"] == FAILED
    ]
    leading = {id(item) for item in failed_identity}
    degraded = [
        item for item in lines if item.get("include_in_degraded") and id(item) not in leading
    ]
    flagged = leading | {id(item) for item in degraded}
    parts: list[str] = []
    if failed_identity:
        parts.append("### FAILED")
        for item in failed_identity:
            parts.append(f"- {item['name']}: {item['class']} — {item['summary']}")
        parts.append("")
    parts.append("### Runtime")
    healthy = [item for item in lines if id(item) not in flagged]
    if not healthy:
        parts.append("- none healthy (see below)")
    for item in healthy:
        parts.append(f"- {item['name']}: {item['class']} — {item['summary']}")
    parts.append("### Degraded")
    if not degraded:
        parts.append("- none")
        return "\n".join(parts)
    for item in degraded:
        ev = item.get("evidence") or ""
        extra = f" Evidence: {ev}" if ev and ev not in item["summary"] else ""
        parts.append(f"- {item['name']}: {item['class']} — {item['summary']}.{extra}".rstrip("."))
    return "\n".join(parts)


def collect(
    *,
    surface: str,
    venv: str,
    ide_profile: str,
    tunnel: str = "",
    memory_detail: str,
    memory_stderr: str,
    memory_healthy: bool,
    memory_proof: dict[str, Any] | None = None,
    wiring: str,
    backup: str,
    skill_note: str,
    codegraph: str = "",
    hydrate_degraded: bool,
    hydrate_reason: str,
    hydrate_condition: str = "",
    home: Path | None = None,
    workspace: str = "",
    identity: dict[str, Any] | None = None,
    aws_cli: dict[str, Any] | None = None,
    secrets_bind: list[dict[str, Any]] | None = None,
    authorized_names: list[str] | None = None,
    write_receipt: bool = True,
    plane_state: str = "",
) -> list[dict[str, Any]]:
    del tunnel, codegraph  # retired SessionStart planes (tunnel + Neo4j itest)
    root = home or Path.home()
    lines: list[dict[str, Any]] = [
        classify_venv(venv),
        classify_simple("ide-profile", ide_profile, fail_tokens=("fail", "error")),
        classify_memory_proof(memory_proof)
        if memory_proof is not None
        else classify_memory(detail=memory_detail, stderr=memory_stderr, healthy=memory_healthy),
        classify_publish_path(evaluate(load_receipt())),
        classify_infisical_identity(identity),
        *([line] if (line := classify_aws_cli(aws_cli)) is not None else []),
        classify_bind_line(secrets_bind, plane_state),
        classify_authorized_catalog(authorized_names),
        classify_skill_usage(skill_note),
    ]
    receipt = read_claude_receipt(path=root / ".l9" / "claude" / "bootstrap-state.json")
    repair_log, repair_text = receipt_log(receipt)
    lines.extend(
        classify_claude_adapter(
            surface=surface,
            receipt=receipt,
            repair_log=repair_log,
            repair_text=repair_text,
            workspace=workspace,
        )
    )
    lines.append(classify_simple("wiring", wiring, fail_tokens=("fail",)))
    lines.append(classify_backup(backup))
    if surface == "cursor" and write_receipt:
        try:
            written = write_cursor_bootstrap_receipt(home=root, workspace=workspace, lines=lines)
            cursor_receipt = read_claude_receipt(path=written, surface="cursor")
            try:
                written_payload = json.loads(written.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                written_payload = None
        except OSError as exc:
            lines.append(
                _line(
                    "cursor-adapter",
                    FAILED,
                    f"receipt write failed — {type(exc).__name__}: {exc}",
                    evidence=str(exc),
                )
            )
        else:
            lines.extend(
                classify_cursor_adapter(
                    surface=surface,
                    receipt=cursor_receipt,
                    workspace=workspace,
                    payload=written_payload,
                    flagged=frozenset(
                        item["name"] for item in lines if item.get("include_in_degraded")
                    ),
                )
            )
    else:
        lines.extend(
            classify_cursor_adapter(
                surface=surface,
                receipt=read_claude_receipt(
                    path=root / ".l9" / "cursor" / "bootstrap-state.json",
                    surface="cursor",
                ),
                workspace=workspace,
            )
        )
    if hydrate_degraded:
        lines.append(
            _line(
                "memory-hydrate",
                DEGRADED,
                hydrate_reason or "hydrate reported degraded",
                evidence=hydrate_reason,
            )
        )
    elif hydrate_condition.strip():
        lines.append(classify_hydrate_condition(hydrate_condition))
    return lines


def classify_hydrate_condition(condition: str) -> dict[str, Any]:
    """Render the classifier's typed non-degraded condition (ADR-0032).

    ``ENVIRONMENT_FAULT`` is a fault to repair and lands in ``### Degraded``
    under its own name; ``CLOSE_GAP`` and ``STALE`` are lifecycle facts and
    stay informational. None of the three is memory degradation.
    """

    text = condition.strip()
    name, _, detail = text.partition(":")
    name = name.strip().upper()
    detail = detail.strip()
    if name == "ENVIRONMENT_FAULT":
        return _line(
            "memory-hydrate",
            ENVIRONMENT_FAULT,
            f"ENVIRONMENT_FAULT — {detail or 'memory runtime unbound'}",
            evidence=text,
        )
    if name == "CLOSE_GAP":
        return _line(
            "memory-hydrate",
            OK,
            f"CLOSE_GAP — {detail or 'prior session did not close'} — REPAIR: /end-session",
            evidence=text,
        )
    if name == "STALE":
        return _line(
            "memory-hydrate",
            OK,
            "STALE — continuation predates the current repository state; git wins",
            evidence=text,
        )
    return _line("memory-hydrate", OK, text, evidence=text)


def resolve_reporter_path(
    *,
    override: str | None = None,
    project_dir: str | None = None,
    gc: str | None = None,
) -> Path | None:
    """Load order: L9_SESSION_RUNTIME_REPORT, then worktree, then $GC."""
    candidates: list[Path] = []
    if override:
        candidates.append(Path(override))
    if project_dir:
        candidates.append(Path(project_dir) / "ops" / "scripts" / "session_start_runtime_report.py")
    if gc:
        candidates.append(Path(gc) / "ops" / "scripts" / "session_start_runtime_report.py")
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def _truthy(raw: str) -> bool:
    return raw.strip().lower() in {"1", "true", "yes", "degraded"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--surface", default=os.environ.get("L9_GOVERNANCE_SURFACE", "cursor"))
    parser.add_argument("--venv", default="")
    parser.add_argument("--ide-profile", default="")
    parser.add_argument("--tunnel", default="")
    parser.add_argument("--memory-detail", default="")
    parser.add_argument("--memory-stderr", default="")
    parser.add_argument("--memory-healthy", default="false")
    parser.add_argument(
        "--memory-proof",
        default="",
        help="RuntimeBinding.as_dict() JSON; when absent the reporter re-probes",
    )
    parser.add_argument("--wiring", default="")
    parser.add_argument("--backup", default="")
    parser.add_argument("--skill-note", default="")
    parser.add_argument("--codegraph", default="skipped")
    parser.add_argument("--hydrate-degraded", default="false")
    parser.add_argument("--hydrate-reason", default="")
    parser.add_argument(
        "--hydrate-condition",
        default="",
        help="classifier line 3: ENVIRONMENT_FAULT / CLOSE_GAP / STALE[: detail] (ADR-0032)",
    )
    parser.add_argument(
        "--workspace",
        default=os.environ.get("CURSOR_PROJECT_DIR", os.getcwd()),
        help="session git root; receipts recorded for another workspace are stale_other_surface",
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    memory_proof = resolve_memory_proof(
        raw_proof=args.memory_proof,
        raw_detail=args.memory_detail,
    )
    plane_receipt = load_secrets_plane_receipt(args.workspace)
    identity, secrets_bind = secrets_receipt_parts(plane_receipt)
    lines = collect(
        surface=args.surface,
        venv=args.venv,
        ide_profile=args.ide_profile,
        tunnel=args.tunnel,
        memory_detail=args.memory_detail,
        memory_stderr=args.memory_stderr,
        memory_healthy=_truthy(args.memory_healthy),
        memory_proof=memory_proof,
        wiring=args.wiring,
        backup=args.backup,
        skill_note=args.skill_note,
        codegraph=args.codegraph,
        hydrate_degraded=_truthy(args.hydrate_degraded),
        hydrate_reason=args.hydrate_reason,
        hydrate_condition=args.hydrate_condition,
        workspace=args.workspace,
        identity=identity,
        aws_cli=secrets_receipt_aws(plane_receipt),
        secrets_bind=secrets_bind,
        authorized_names=(
            plane_receipt.get("authorized_names")
            if isinstance(plane_receipt, dict)
            and isinstance(plane_receipt.get("authorized_names"), list)
            else None
        ),
        plane_state=secrets_plane_state(plane_receipt),
    )
    identity_failed = any(
        item["name"] in {"infisical-identity", "aws-cli"} and item["class"] == FAILED
        for item in lines
    )
    if args.json:
        print(json.dumps({"lines": lines}, indent=2, sort_keys=True))
        return 1 if identity_failed else 0
    print(format_markdown(lines))
    return 1 if identity_failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
