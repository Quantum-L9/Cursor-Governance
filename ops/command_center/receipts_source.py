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
        implementation = subject.get("implementation") or {}
        rel = path.relative_to(root).as_posix()
        items.append(
            {
                "product": path.parent.name,
                "receipt_digest": data.get("receipt_digest"),
                "overall_verdict": outcome.get("overall_verdict"),
                "evidence_grade": data.get("evidence_grade"),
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


def collect_local(
    observed_at: str,
    workspace: Path = REPO,
    *,
    repos: list[str] | None = None,
    registry_rest: Any | None = None,
) -> dict[str, Any]:
    return {
        "cto_registry": cto_registry(observed_at, repos, registry_rest),
        "conformance": conformance_receipts(observed_at),
        "foundation": foundation_releases(observed_at),
        "founder_decisions": founder_decisions(observed_at),
        "session_debt": session_debt(observed_at, workspace),
        "handoffs": session_handoffs(observed_at, workspace),
        "agents": agent_bindings(observed_at),
        "campaigns": campaign_ledger(observed_at),
    }
