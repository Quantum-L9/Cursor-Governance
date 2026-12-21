"""Local, read-only receipt and record readers for the command center.

Each reader returns ``{"state", "source_locator", "observed_at", "items", ...}``.
A missing or unreadable source is ``unavailable`` with its reason; nothing here
writes, repairs or reinterprets a record. Verdicts are copied verbatim.

Sources:

* conformance receipts — ``l9-conformance`` ``receipts/<product>/<sha256>.json``
  from a local checkout (``L9_CONFORMANCE_ROOT``);
* Foundation releases — ``.github`` ``docs/semantic-foundation/<version>/RELEASE_VALIDATION.md``
  and founder-decision candidates, from a local authority checkout
  (``L9_AUTHORITY_ROOT``);
* session debt, session handoffs and agent bindings — this repository's own files.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml

REPO = Path(__file__).resolve().parents[2]


def _git_head(root: Path) -> str | None:
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=False,
            timeout=20,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    head = proc.stdout.strip()
    return head if proc.returncode == 0 and re.fullmatch(r"[0-9a-f]{40}", head) else None


def _missing(locator: str, observed_at: str, reason: str, next_proof: str) -> dict[str, Any]:
    return {
        "state": "unavailable",
        "source_locator": locator,
        "observed_at": observed_at,
        "reason": reason,
        "next_proof": next_proof,
        "items": [],
    }


def _candidate_roots(env: str, names: tuple[str, ...]) -> list[Path]:
    roots: list[Path] = []
    if os.environ.get(env):
        roots.append(Path(os.environ[env]).expanduser())
    for name in names:
        roots += [REPO.parent / name, Path.home() / ".l9" / "authority" / name]
    return roots


def _first_root(env: str, names: tuple[str, ...], marker: str) -> Path | None:
    for root in _candidate_roots(env, names):
        if (root / marker).exists():
            return root
    return None


def _conformance_verifier(root: Path) -> Any | None:
    """Conformance's own ``verify_receipt``: the installed package, else the checkout's."""
    import importlib  # noqa: PLC0415
    import sys  # noqa: PLC0415

    try:
        return importlib.import_module("l9_conformance.receipt").verify_receipt
    except ImportError:
        pass
    sys.path.insert(0, str(root))
    try:
        return importlib.import_module("l9_conformance.receipt").verify_receipt
    except ImportError:
        return None
    finally:
        sys.path.remove(str(root))


def _verify_conformance(root: Path, receipt: dict[str, Any], verifier: Any | None = None) -> str:
    """Re-derive a receipt's digest and verdicts with Conformance's own verifier.

    Conformance owns qualification evidence, so its ``verify_receipt`` decides; this
    reader never reimplements it. When the verifier cannot be imported the receipt
    is reported ``not verified``, never as verified.
    """
    verifier = verifier or _conformance_verifier(root)
    if verifier is None:
        return "not verified (l9_conformance verifier unavailable)"
    try:
        verifier(receipt)
    except Exception as exc:  # noqa: BLE001 - the verifier's refusal is the evidence
        return f"invalid ({type(exc).__name__}: {str(exc)[:160]})"
    return "verified"


def conformance_receipts(observed_at: str) -> dict[str, Any]:
    root = _first_root("L9_CONFORMANCE_ROOT", ("l9-conformance",), "receipts")
    if root is None:
        return _missing(
            "Quantum-L9/l9-conformance:receipts/",
            observed_at,
            "no local l9-conformance checkout found",
            "set L9_CONFORMANCE_ROOT to an l9-conformance checkout",
        )
    head = _git_head(root)
    items: list[dict[str, Any]] = []
    unreadable: list[str] = []
    for path in sorted((root / "receipts").glob("*/*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            unreadable.append(str(path.relative_to(root)))
            continue
        outcome = data.get("observation_or_outcome") or {}
        subject = data.get("exact_subject_ref") or {}
        verification = _verify_conformance(root, data)
        implementation = subject.get("implementation") or {}
        rel = path.relative_to(root).as_posix()
        items.append(
            {
                "product": path.parent.name,
                "receipt_digest": data.get("receipt_digest"),
                "overall_verdict": outcome.get("overall_verdict"),
                "evidence_grade": data.get("evidence_grade"),
                "verification": verification,
                "emitted_at": data.get("emitted_at"),
                "source_revision": implementation.get("source_revision"),
                "link": f"https://github.com/Quantum-L9/l9-conformance/blob/{head or 'HEAD'}/{rel}",
            }
        )
    return {
        "state": "available" if not unreadable else "partial",
        "reason": f"unreadable receipts: {unreadable}" if unreadable else "",
        "source_locator": f"Quantum-L9/l9-conformance@{head or 'unknown'}:receipts/",
        "revision": head,
        "observed_at": observed_at,
        "items": items,
        "limitations": ["local checkout: as current as its last fetch, not a hosted feed"],
    }


_STATUS_LINE = re.compile(
    r"\*\*Status:?\*\*:?\s*(.+)|^Status:\s*(.+)", re.IGNORECASE | re.MULTILINE
)


def foundation_releases(observed_at: str) -> dict[str, Any]:
    root = _first_root("L9_AUTHORITY_ROOT", (".github",), "docs/semantic-foundation")
    if root is None:
        return _missing(
            "Quantum-L9/.github:docs/semantic-foundation/",
            observed_at,
            "no local .github authority checkout found",
            "set L9_AUTHORITY_ROOT to a Quantum-L9/.github checkout",
        )
    head = _git_head(root)
    items: list[dict[str, Any]] = []
    for path in sorted((root / "docs" / "semantic-foundation").glob("v*/RELEASE_VALIDATION.md")):
        text = path.read_text(encoding="utf-8", errors="replace")
        head_lines = "\n".join(text.splitlines()[:40])
        match = _STATUS_LINE.search(head_lines)
        status = (match.group(1) or match.group(2)).strip() if match else ""
        # The status line decides. History prose in the body names earlier
        # candidates and must not reclassify an admitted release (P0-1).
        upper = (status or head_lines).upper()
        if "NOT ADMITTED" in upper or "CANDIDATE" in upper:
            classification = "candidate"
        elif "ADMITTED" in upper:
            classification = "admitted"
        else:
            classification = "unknown"
        rel = path.relative_to(root).as_posix()
        items.append(
            {
                "version": path.parent.name,
                "classification": classification,
                "status_line": status[:200],
                "classification_source": "status_line" if status else "heading",
                "link": f"https://github.com/Quantum-L9/.github/blob/{head or 'HEAD'}/{rel}",
            }
        )
    return {
        "state": "available" if items else "unavailable",
        "reason": "" if items else "no RELEASE_VALIDATION.md found",
        "source_locator": f"Quantum-L9/.github@{head or 'unknown'}:docs/semantic-foundation/",
        "revision": head,
        "observed_at": observed_at,
        "items": items,
        "limitations": [
            "classification is read from each release record's own heading text; "
            "the admission decision itself is the ADR it names",
            "local checkout: as current as its last fetch",
        ],
    }


def founder_decisions(observed_at: str) -> dict[str, Any]:
    root = _first_root("L9_AUTHORITY_ROOT", (".github",), "docs/candidates/founder-decisions")
    if root is None:
        return _missing(
            "Quantum-L9/.github:docs/candidates/founder-decisions/",
            observed_at,
            "no local .github authority checkout with founder-decision candidates",
            "set L9_AUTHORITY_ROOT to a Quantum-L9/.github checkout",
        )
    head = _git_head(root)
    items = [
        {
            "name": path.stem,
            "link": f"https://github.com/Quantum-L9/.github/blob/{head or 'HEAD'}/"
            f"{path.relative_to(root).as_posix()}",
        }
        for path in sorted((root / "docs" / "candidates" / "founder-decisions").glob("*.md"))
        if path.name.lower() != "readme.md"
    ]
    return {
        "state": "available",
        "source_locator": (
            f"Quantum-L9/.github@{head or 'unknown'}:docs/candidates/founder-decisions/"
        ),
        "revision": head,
        "observed_at": observed_at,
        "items": items,
        "limitations": [
            "candidate documents awaiting decision; their presence is not their status"
        ],
    }


def session_debt(observed_at: str, workspace: Path = REPO) -> dict[str, Any]:
    """Read the ledger through ``ops/autonomy/session_debt.load_ledger`` (its own reader)."""
    import sys

    autonomy = str(REPO / "ops" / "autonomy")
    if autonomy not in sys.path:
        sys.path.insert(0, autonomy)
    import session_debt as ledger_module  # noqa: PLC0415

    path = workspace / ".l9" / "autonomy" / ledger_module.LEDGER_NAME
    locator = ".l9/autonomy/session-debt.json (machine-local)"
    if not path.is_file():
        return _missing(
            locator,
            observed_at,
            "no session-debt ledger on this machine (machine-local, never committed)",
            "run on the operator workstation where sessions record debt",
        )
    ledger = ledger_module.load_ledger(workspace)
    if ledger.get("unreadable"):
        return _missing(locator, observed_at, "ledger unreadable", "repair the ledger file")
    items = [
        {
            "id": finding.get("id"),
            "state": finding.get("state"),
            "detail": finding.get("detail"),
            "reason": finding.get("reason"),
        }
        for finding in ledger.get("findings") or []
        if isinstance(finding, dict)
    ]
    return {
        "state": "available",
        "source_locator": locator,
        "observed_at": observed_at,
        "items": items,
        "limitations": ["one machine's ledger, not the organization's"],
    }


def session_handoffs(observed_at: str, workspace: Path = REPO) -> dict[str, Any]:
    paths = [
        workspace / ".l9" / "memory" / "handoff.json",
        workspace / ".l9" / "memory" / "governance-handoff.json",
    ]
    found = [path for path in paths if path.exists()]
    if not found:
        return _missing(
            ".l9/memory/handoff.json",
            observed_at,
            "no session handoff on this machine",
            "a session that published work writes .l9/memory/handoff.json",
        )
    items: list[dict[str, Any]] = []
    for path in found:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        items.append(
            {
                "file": path.name,
                "schema": data.get("schema"),
                "pr_number": data.get("pr_number"),
                "objective": data.get("objective"),
                "status": data.get("status"),
                "human_actions": data.get("human_actions") or [],
                "blocked": data.get("blocked") or [],
            }
        )
    return {
        "state": "available",
        "source_locator": ".l9/memory/ (machine-local)",
        "observed_at": observed_at,
        "items": items,
        "limitations": ["the latest handoff of one workspace, not a history"],
    }


def agent_bindings(observed_at: str) -> dict[str, Any]:
    path = REPO / "environment" / "agents" / "agent_registry.yaml"
    head = _git_head(REPO)
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as exc:
        return _missing(
            "environment/agents/agent_registry.yaml",
            observed_at,
            f"unreadable: {exc}",
            "fix the registry",
        )
    agents = data.get("agents") or {}
    rows = []
    for name, binding in sorted(agents.items() if isinstance(agents, dict) else []):
        binding = binding or {}
        rows.append(
            {
                "agent": name,
                "role": binding.get("role"),
                "binding_status": binding.get("binding_status"),
                "actor_ref": binding.get("actor_ref"),
            }
        )
    return {
        "state": "available",
        "source_locator": (
            f"Quantum-L9/Cursor-Governance@{head or 'unknown'}:"
            "environment/agents/agent_registry.yaml"
        ),
        "revision": head,
        "observed_at": observed_at,
        "items": rows,
        "limitations": ["configured bindings (ADR-0039), not running sessions"],
    }


def campaign_ledger(observed_at: str) -> dict[str, Any]:
    """Program Execution campaign ledger, lifecycle and verdict copied verbatim."""
    rel = "environment/program-execution/campaigns/CAMPAIGN_STATUS.yaml"
    head = _git_head(REPO)
    try:
        data = yaml.safe_load((REPO / rel).read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as exc:
        return _missing(rel, observed_at, f"unreadable: {exc}", "restore the campaign ledger")
    items = [
        {
            "id": row.get("id"),
            "lifecycle": row.get("lifecycle"),
            "verdict": row.get("verdict"),
            "closed_at": row.get("closed_at"),
            "pull_request": (row.get("evidence") or {}).get("pull_request"),
        }
        for row in data.get("campaigns") or []
        if isinstance(row, dict)
    ]
    return {
        "state": "available",
        "source_locator": f"Quantum-L9/Cursor-Governance@{head or 'unknown'}:{rel}",
        "revision": head,
        "observed_at": observed_at,
        "ledger_updated": data.get("updated"),
        "items": items,
        "limitations": [
            f"the ledger's own 'updated' stamp is {data.get('updated')}; "
            "entries are only as current as their last edit"
        ],
    }


def cto_registry(
    observed_at: str, repos: list[str] | None, rest: Any | None = None
) -> dict[str, Any]:
    """Current CTO campaigns, read from each repository's lane registry (GET only).

    The registry issue is the live record of campaigns, lanes, decisions and
    holds; ``CAMPAIGN_STATUS.yaml`` is a historical ledger. A repository with no
    registry issue is unknown, never "no campaigns".
    """
    from ops.autonomy import cto_claims  # noqa: PLC0415 - optional reader, kept off import path

    locator = f"GitHub issues labelled {cto_claims.REGISTRY_LABEL} (GET)"
    if not repos:
        return _missing(locator, observed_at, "no repository scope to read", "refresh with a scope")
    rest = rest or cto_claims.GhRest()
    items: list[dict[str, Any]] = []
    absent: list[str] = []
    unread: dict[str, str] = {}
    for repo in repos:
        try:
            issue = cto_claims.find_registry(rest, repo)
            if issue is None:
                absent.append(repo)
                continue
            comments = cto_claims.load_comments(rest, repo, issue)
        except cto_claims.ClaimsError as exc:
            unread[repo] = str(exc)[:200]
            continue
        for comment in comments:
            link = f"https://github.com/{repo}/issues/{issue}#issuecomment-{comment.id}"
            if comment.doc is None:
                unread[f"{repo}#{comment.id}"] = str(comment.error)[:200]
                continue
            doc = comment.doc
            items.append(
                {
                    "repository": repo,
                    "campaign": doc.get("campaign"),
                    "cto_session": doc.get("cto_session"),
                    "updated_at": doc.get("updated_at"),
                    "held": bool((doc.get("hold") or {}).get("held")),
                    "lanes": [
                        {"lane": row.get("lane"), "state": row.get("state"), "pr": row.get("pr")}
                        for row in doc.get("lanes") or []
                    ],
                    "pending_decisions": [
                        {
                            "id": row.get("id"),
                            "question": row.get("question"),
                            "asked_at": row.get("asked_at"),
                            "addressee": "unknown",
                        }
                        for row in doc.get("decisions") or []
                        if row.get("state") == "pending"
                    ],
                    "link": link,
                }
            )
    read = len(repos) - len([r for r in unread if "#" not in r])
    if read == 0:
        return _missing(
            locator, observed_at, f"no registry was readable: {unread}", "GitHub issues read access"
        )
    return {
        "state": "partial" if unread else "available",
        "reason": f"unread: {unread}" if unread else "",
        "source_locator": locator,
        "observed_at": observed_at,
        "items": items,
        "no_registry_record": absent,
        "unread": unread,
        "limitations": [
            "a repository with no registry issue is unknown, not campaign-free",
            "a decision's addressee is not recorded in the registry",
        ],
    }


def state_runtime(
    observed_at: str,
    campaigns: list[str],
    resolver: Any | None = None,
    limit: int = 10,
) -> dict[str, Any]:
    """Execution-state observations read through the existing Gate-routed State port.

    State owns execution state and is reached only through Gate. This reader calls
    ``cto_state_backend`` (``state.get`` only) and never contacts State another way.
    Switch off, package absent, Gate unconfigured and a refused read are each
    reported as what they are; none of them is healthy and none is zero.
    """
    from ops.autonomy import cto_state_backend as backend  # noqa: PLC0415

    locator = "Quantum-L9/l9-state state.get via Gate (ops/autonomy/cto_state_backend.py)"
    choice = (resolver or backend.resolve_backend)()
    if choice.store is None:
        reason = (
            "; ".join(f"{name}: {why}" for name, why in choice.skipped if name == "state")
            or choice.name
        )
        return {
            **_missing(
                locator,
                observed_at,
                f"State not read ({reason})",
                f"{backend.SWITCH_ENV}=1 with the l9-state client and Gate configuration "
                "on the collector host",
            ),
            "availability": "unavailable" if choice.unavailable else "not_configured",
        }
    items: list[dict[str, Any]] = []
    errors: dict[str, str] = {}
    for campaign in campaigns[:limit]:
        try:
            found = choice.store.read(backend.campaign_scope(campaign), "campaign")
        except backend.StateUnavailable as exc:
            errors[campaign] = str(exc)[:200]
            continue
        ref = (found or {}).get("state_ref") or {}
        item: dict[str, Any] = {
            "campaign": campaign,
            "present": found is not None,
            "revision": ref.get("revision"),
            "state_digest": ref.get("state_digest"),
        }
        try:
            item["ledger"] = _ledger_summary(
                choice.store.read(backend.campaign_scope(campaign), backend.LEDGER_OBJECT)
            )
        except backend.StateUnavailable as exc:
            errors[f"{campaign}/ledger"] = str(exc)[:200]
        items.append(item)
    if campaigns and not items:
        return {
            **_missing(
                locator, observed_at, f"every State read failed: {errors}", "a reachable Gate"
            ),
            "availability": "unauthorized_or_unreachable",
        }
    return {
        "state": "partial" if errors else "available",
        "reason": f"unread: {errors}" if errors else "",
        "source_locator": locator,
        "observed_at": observed_at,
        "items": items,
        "not_read": campaigns[limit:],
        "limitations": [
            "campaign aggregate: presence and revision, never the payload",
            "master ledger (C6): presence, revision and counts only, never item content",
            "State remains the authority; this is an observation of it",
        ],
    }


_LEDGER_TERMINAL = frozenset({"done", "canceled", "superseded"})


def _ledger_summary(found: Mapping[str, Any] | None) -> dict[str, Any]:
    """Counts a fresh reader needs from a campaign's master ledger record (C6): what is open,
    what awaits a decision, and which dispatch attempts the host has not confirmed. Counts only:
    the record's content is never copied into the Command Center."""
    payload = (found or {}).get("payload")
    if not isinstance(payload, Mapping) or payload.get("kind") != "cto.ledger":
        return {"present": False}
    items = [i for i in (payload.get("ledger") or {}).get("items") or [] if isinstance(i, Mapping)]
    open_items = [i for i in items if i.get("state") not in _LEDGER_TERMINAL]
    awaiting = [
        i for i in open_items if (i.get("authorization") or {}).get("status") == "requested"
    ]
    unconfirmed = sum(
        1
        for i in open_items
        for d in i.get("dispatches") or []
        if isinstance(d, Mapping) and d.get("attempted_at_utc") and not d.get("sent_at_utc")
    )
    ref = (found or {}).get("state_ref") or {}
    return {
        "present": True,
        "revision": ref.get("revision"),
        "items": len(items),
        "open": len(open_items),
        "awaiting_approval": len(awaiting),
        "unconfirmed_dispatches": unconfirmed,
    }


def deployment_receipts(observed_at: str) -> dict[str, Any]:
    """l9-deploy deployment receipts from a readable receipts directory (verbatim).

    l9-deploy owns deployment evidence and writes receipts on its host. They are
    read only when ``L9_DEPLOY_RECEIPTS_ROOT`` names a directory this collector can
    read; a published release is never treated as a deployment.
    """
    locator = "Quantum-L9/l9-deploy receipts (l9.deployment-receipt/v1)"
    raw = os.environ.get("L9_DEPLOY_RECEIPTS_ROOT")
    if not raw:
        return _missing(
            locator,
            observed_at,
            "no l9-deploy receipts directory is readable by this collector",
            "set L9_DEPLOY_RECEIPTS_ROOT to a readable l9-deploy receipts directory",
        )
    root = Path(raw).expanduser()
    items: list[dict[str, Any]] = []
    unreadable: list[str] = []
    for path in sorted(root.glob("**/*.json"))[:200]:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            unreadable.append(path.name)
            continue
        if not isinstance(data, dict) or data.get("schema") != "l9.deployment-receipt/v1":
            continue
        items.append(
            {
                key: data.get(key)
                for key in (
                    "receipt_id",
                    "project_id",
                    "environment",
                    "status",
                    "completed_at",
                    "source_commit_sha",
                    "image_ref",
                    "receipt_digest",
                    "unknowns",
                )
            }
        )
    if not items:
        return _missing(
            f"{locator} at {root}",
            observed_at,
            "the receipts directory holds no deployment receipt"
            + (f" (unreadable: {unreadable[:5]})" if unreadable else ""),
            "a deployment executed by l9-deploy",
        )
    items.sort(key=lambda row: str(row.get("completed_at")))
    return {
        "state": "partial" if unreadable else "available",
        "reason": f"unreadable: {unreadable[:5]}" if unreadable else "",
        "source_locator": f"{locator} at {root}",
        "observed_at": observed_at,
        "items": items[-50:],
        "limitations": [
            "receipts copied verbatim; digests and the ledger are verified by "
            "`l9-deploy receipt ledger-verify`, not here"
        ],
    }


def debt_intelligence(observed_at: str) -> dict[str, Any]:
    """CI Debt Intelligence published defense-pack channels (verbatim).

    The producer has no read API: its qualified output is a signed pack referenced
    from a channel index on a storage root. This reads the index only, and only
    when ``L9_INTELLIGENCE_ROOT`` names a readable root.
    """
    locator = "Quantum-L9/l9-ci-debt-intelligence channel index (l9.defense-channel-index/v1)"
    raw = os.environ.get("L9_INTELLIGENCE_ROOT")
    if not raw:
        return _missing(
            locator,
            observed_at,
            "no published CI Debt Intelligence storage root is readable by this collector",
            "set L9_INTELLIGENCE_ROOT to the storage root that holds the channel index",
        )
    root = Path(raw).expanduser()
    items: list[dict[str, Any]] = []
    for path in sorted(root.glob("**/*.json"))[:500]:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict) or (
            data.get("schema_version") != "l9.defense-channel-index/v1"
        ):
            continue
        active = data.get("active") or {}
        items.append(
            {
                "channel": data.get("channel"),
                "active_pack_id": active.get("pack_id"),
                "active_pack_version": active.get("pack_version"),
                "archive_sha256": active.get("archive_sha256"),
                "history_count": len(data.get("history") or []),
            }
        )
    if not items:
        return _missing(
            f"{locator} at {root}",
            observed_at,
            "the storage root holds no channel index",
            "a defense pack published by l9-intelligence",
        )
    return {
        "state": "available",
        "source_locator": f"{locator} at {root}",
        "observed_at": observed_at,
        "items": items,
        "limitations": [
            "channel index copied verbatim; pack signatures are verified by "
            "`l9-intelligence verify-defense-pack`, not here",
            "candidates and recommendations are advisory, never blocking policy",
        ],
    }


def consumer_bindings(observed_at: str) -> dict[str, Any]:
    """The Foundation revision each admitted projection bundle here is bound to."""
    rel = "generated/governance"
    head = _git_head(REPO)
    items: list[dict[str, Any]] = []
    unreadable: list[str] = []
    for path in sorted((REPO / rel).glob("*/bundle.lock.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            unreadable.append(path.parent.name)
            continue
        authority = data.get("authority") or {}
        profile = data.get("projection_profile") or {}
        items.append(
            {
                "domain": path.parent.name,
                "authority_repository": authority.get("repository"),
                "authority_revision": authority.get("revision") or authority.get("commit"),
                "projection_profile": profile.get("ref") or profile.get("id"),
                "components": len(data.get("components") or []),
            }
        )
    if not items:
        return _missing(rel, observed_at, "no projection bundle lock found", "a bound projection")
    return {
        "state": "partial" if unreadable else "available",
        "reason": f"unreadable: {unreadable}" if unreadable else "",
        "source_locator": (
            f"Quantum-L9/Cursor-Governance@{head or 'unknown'}:{rel}/*/bundle.lock.json"
        ),
        "revision": head,
        "observed_at": observed_at,
        "items": items,
        "limitations": [
            "the revision a bundle was produced from; admission is Foundation's decision"
        ],
    }


ANALYZE_RECEIPT_PREFIX = "l9-core-analyze-receipt-"
ANALYZE_RECEIPT_FILE = "l9-core-analyze-receipt.json"
MAX_RECEIPT_ARCHIVE_BYTES = 2_000_000


def analyze_receipts(
    observed_at: str,
    repos: list[str],
    get: Any,
    download: Any,
    per_repo: int = 3,
) -> dict[str, Any]:
    """CI Core Analyze receipts (``l9.core-analyze-receipt/v4``), verdicts verbatim.

    Core publishes one receipt artifact per Analyze run. ``get(path)`` returns the
    decoded JSON body or ``None``; ``download(path)`` returns archive bytes or
    ``None``. Both are GET only. A repository whose artifacts cannot be listed is
    unread, never receipt-free.
    """
    import io  # noqa: PLC0415
    import zipfile  # noqa: PLC0415

    items: list[dict[str, Any]] = []
    unread: dict[str, str] = {}
    without: list[str] = []
    for repo in repos:
        listing = get(f"repos/{repo}/actions/artifacts?per_page=100")
        if not isinstance(listing, dict):
            unread[repo] = "artifact list not readable"
            continue
        rows = [
            row
            for row in listing.get("artifacts") or []
            if str(row.get("name", "")).startswith(ANALYZE_RECEIPT_PREFIX)
        ]
        if not rows:
            without.append(repo)
            continue
        for row in rows[:per_repo]:
            run = row.get("workflow_run") or {}
            item: dict[str, Any] = {
                "repository": repo,
                "artifact": row.get("name"),
                "created_at": row.get("created_at"),
                "head_sha": run.get("head_sha"),
                "head_branch": run.get("head_branch"),
                "link": f"https://github.com/{repo}/actions/runs/{run.get('id')}",
                "receipt": "not read",
            }
            size = int(row.get("size_in_bytes") or 0)
            if row.get("expired"):
                item["receipt"] = "expired"
            elif size > MAX_RECEIPT_ARCHIVE_BYTES:
                item["receipt"] = f"not read (archive {size} bytes exceeds the bound)"
            else:
                blob = download(f"repos/{repo}/actions/artifacts/{row.get('id')}/zip")
                try:
                    with zipfile.ZipFile(io.BytesIO(blob or b"")) as archive:
                        data = json.loads(archive.read(ANALYZE_RECEIPT_FILE))
                except (zipfile.BadZipFile, KeyError, json.JSONDecodeError, OSError):
                    item["receipt"] = "not readable"
                else:
                    verdict = data.get("verdict") or {}
                    item.update(
                        {
                            "receipt": "read",
                            "schema": data.get("schema"),
                            "mode": data.get("mode"),
                            "core_sha": data.get("core_sha"),
                            "tested_revision": data.get("tested_revision"),
                            "result": verdict.get("result"),
                            "failure_kind": verdict.get("failure_kind"),
                            "contract_mode": verdict.get("contract_mode"),
                            "errors": len(data.get("errors") or []),
                        }
                    )
            items.append(item)
    locator = "GitHub Actions artifacts l9-core-analyze-receipt-* (GET)"
    if repos and len(unread) == len(repos):
        return _missing(
            locator, observed_at, f"no artifact list was readable: {unread}", "actions read access"
        )
    return {
        "state": "partial" if unread else "available",
        "reason": f"unread: {unread}" if unread else "",
        "source_locator": locator,
        "observed_at": observed_at,
        "items": items,
        "repositories_without_receipt": without,
        "limitations": [
            f"the newest {per_repo} receipts on each repository's first artifact page",
            "verdict fields copied verbatim; `tools/analyze_receipt.py validate` is Core's check",
        ],
    }


def core_bindings(observed_at: str, repos: list[str], get: Any) -> dict[str, Any]:
    """Each repository's declared ``.l9/bindings.yaml`` (``l9.bindings/v1``), verbatim."""
    import base64  # noqa: PLC0415

    items: list[dict[str, Any]] = []
    absent: list[str] = []
    for repo in repos:
        body = get(f"repos/{repo}/contents/.l9/bindings.yaml")
        if not isinstance(body, dict) or "content" not in body:
            absent.append(repo)
            continue
        try:
            data = yaml.safe_load(base64.b64decode(body["content"])) or {}
        except (ValueError, yaml.YAMLError):
            absent.append(repo)
            continue
        for row in data.get("bindings") or []:
            if not isinstance(row, dict):
                continue
            pin = row.get("pin") or {}
            items.append(
                {
                    "consumer": repo,
                    "id": row.get("id"),
                    "producer": row.get("producer"),
                    "channel": row.get("channel"),
                    "class": row.get("class"),
                    "auto_merge": row.get("auto_merge"),
                    "version": pin.get("version") if isinstance(pin, dict) else None,
                }
            )
    locator = "repository .l9/bindings.yaml (l9.bindings/v1, GET)"
    if not items:
        return _missing(
            locator, observed_at, "no bindings declaration was readable", "contents read"
        )
    return {
        "state": "available",
        "source_locator": locator,
        "observed_at": observed_at,
        "items": items,
        "no_declaration_read": absent,
        "limitations": [
            "declared bindings; whether a pin is current is Core's `l9_bindings plan` verdict"
        ],
    }


def collect_local(
    observed_at: str,
    workspace: Path = REPO,
    *,
    repos: list[str] | None = None,
    registry_rest: Any | None = None,
    state_resolver: Any | None = None,
) -> dict[str, Any]:
    registry = cto_registry(observed_at, repos, registry_rest)
    campaigns = sorted({str(i["campaign"]) for i in registry.get("items") or []})
    return {
        "cto_registry": registry,
        "state": state_runtime(observed_at, campaigns, state_resolver),
        "deployments": deployment_receipts(observed_at),
        "debt_intelligence": debt_intelligence(observed_at),
        "consumer_bindings": consumer_bindings(observed_at),
        "conformance": conformance_receipts(observed_at),
        "foundation": foundation_releases(observed_at),
        "founder_decisions": founder_decisions(observed_at),
        "session_debt": session_debt(observed_at, workspace),
        "handoffs": session_handoffs(observed_at, workspace),
        "agents": agent_bindings(observed_at),
        "campaigns": campaign_ledger(observed_at),
    }
