#!/usr/bin/env python3
"""Bind a same-head /l9-pr-audit remediation-handoff to the remediator fleet.

Absent or stale packets do not fail Converge. Where an audit is required,
absent or stale same-head evidence sets ``hold_merge``. An explicit
``no_audit_required`` declaration is distinct from absence. Same-head
``mutation_eligible`` work units enter remediation first and set
``hold_merge``. Generators (``_emit*.py``) are never loaded. Secret-shaped
paths are skipped.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "l9.pr-audit.remediation-handoff.v2.0"
BIND_SCHEMA = "l9.pr-audit.bind.v1"
HANDOFF_NAME = "remediation-handoff.json"
SECRET_GLOBS = ("*secret*", "*credential*", "*.pem", "*.key")


def _is_skipped(path: Path, root: Path) -> bool:
    name = path.name.lower()
    return any(
        name.endswith(suffix.removeprefix("*")) if suffix.startswith("*.") else False
        for suffix in SECRET_GLOBS
        if suffix.startswith("*.")
    ) or any(token in name for token in ("secret", "credential"))


def discover_handoffs(root: Path) -> list[Path]:
    found: list[Path] = []
    for base in (root / ".l9" / "pr",):
        if not base.is_dir():
            continue
        for path in base.rglob(HANDOFF_NAME):
            if not path.is_file():
                continue
            if _is_skipped(path, root):
                continue
            found.append(path)
    found.sort(key=lambda p: (p.stat().st_mtime, p.as_posix()), reverse=True)
    return found


def _repo_of(doc: dict[str, Any]) -> str:
    binding = doc.get("repository_binding") or {}
    repo = str(binding.get("repository") or binding.get("github_repo") or "").strip()
    if not repo and binding.get("owner") and binding.get("name"):
        repo = f"{binding['owner']}/{binding['name']}"
    return repo.removeprefix("https://github.com/").rstrip("/")


def _schema_ok(doc: dict[str, Any]) -> bool:
    return str(doc.get("schema_version") or "") == SCHEMA_VERSION


def _load(path: Path) -> dict[str, Any] | None:
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(doc, dict) or not _schema_ok(doc):
        return None
    return doc


def fleet_heads(fleet: dict[str, Any]) -> dict[int, str]:
    out: dict[int, str] = {}
    for pr in fleet.get("prs") or []:
        if not isinstance(pr, dict) or pr.get("number") is None:
            continue
        number = int(pr["number"])
        head = pr.get("head") if isinstance(pr.get("head"), dict) else {}
        # ``pr_fleet.py plan`` writes the flat GraphQL-style ``headRefOid``;
        # the nested ``head.sha`` / ``head_sha`` forms are the REST shapes.
        sha = str(head.get("sha") or pr.get("headRefOid") or pr.get("head_sha") or "")
        out[number] = sha
    return out


def bound_head(handoff: dict[str, Any], number: int) -> str:
    for binding in handoff.get("pr_bindings") or []:
        if not isinstance(binding, dict):
            continue
        raw = binding.get("pr_number")
        if raw is None:
            raw = binding.get("number", binding.get("pr"))
        try:
            if int(raw) != number:
                continue
        except (TypeError, ValueError):
            continue
        return str(binding.get("head_sha") or binding.get("source_head_sha") or "")
    return ""


def _bind_one(
    doc: dict[str, Any],
    *,
    repo: str,
    current_heads: dict[int, str],
) -> tuple[list[int], list[int], list[dict[str, Any]], dict[str, str], list[int], list[int]]:
    """Bind one handoff to the live heads.

    Returns eligible, stale, units, bound heads, held and cleared PRs. ``held``
    names same-head PRs with a merge-blocking finding nobody may mutate (it still
    blocks merge). ``cleared`` names PRs the audit bound at their live head with
    no merge-blocking finding left: a completed clean audit, which is not the
    same thing as an audit that was never required.
    """
    eligible: list[int] = []
    stale: list[int] = []
    units: list[dict[str, Any]] = []
    bound_heads: dict[str, str] = {}
    held: list[int] = []
    seen_eligible: set[int] = set()
    seen_stale: set[int] = set()
    seen_held: set[int] = set()
    blocked: set[int] = set()
    for unit in doc.get("work_units") or []:
        if not isinstance(unit, dict):
            continue
        mutation = bool(unit.get("mutation_eligible"))
        blocking = unit.get("merge_blocking") is not False
        if not mutation and not blocking:
            continue
        finding_id = str(unit.get("finding_id") or "")
        for raw in unit.get("affected_prs") or []:
            try:
                number = int(raw)
            except (TypeError, ValueError):
                continue
            if number not in current_heads:
                continue
            blocked.add(number)
            bound = bound_head(doc, number)
            live = current_heads.get(number) or ""
            if not (bound and live and bound == live):
                if number not in seen_stale:
                    seen_stale.add(number)
                    stale.append(number)
                continue
            bound_heads[str(number)] = bound
            if not mutation:
                if number not in seen_held:
                    seen_held.add(number)
                    held.append(number)
                continue
            if number not in seen_eligible:
                seen_eligible.add(number)
                eligible.append(number)
            units.append(
                {
                    "finding_id": finding_id,
                    "pr": number,
                    "repository": repo,
                    "head_sha": bound,
                    "write_surfaces": list(unit.get("write_surfaces") or []),
                    "disposition": unit.get("disposition"),
                }
            )
    cleared: list[int] = []
    for binding in doc.get("pr_bindings") or []:
        if not isinstance(binding, dict):
            continue
        raw = binding.get("pr_number")
        if raw is None:
            raw = binding.get("number", binding.get("pr"))
        try:
            number = int(raw)
        except (TypeError, ValueError):
            continue
        if number not in current_heads or number in blocked:
            continue
        bound = bound_head(doc, number)
        live = current_heads.get(number) or ""
        if bound and live and bound == live:
            bound_heads[str(number)] = bound
            if number not in cleared:
                cleared.append(number)
        elif number not in seen_stale:
            seen_stale.add(number)
            stale.append(number)
    return eligible, stale, units, bound_heads, held, cleared


def bind(
    *,
    repo: str,
    fleet: dict[str, Any] | None = None,
    heads: dict[int, str] | None = None,
    handoff_path: Path | None = None,
    root: Path | None = None,
) -> dict[str, Any]:
    """Return an audit-bind receipt. Never raises for a missing packet."""
    root = root or Path.cwd()
    empty = {
        "schema_version": BIND_SCHEMA,
        "repo": repo,
        "path": None,
        "paths": [],
        "audit_id": None,
        "hold_merge": True,
        "hold_all": True,
        "eligible_prs": [],
        "stale_prs": [],
        "held_prs": [],
        "cleared_prs": [],
        "eligible_units": [],
        "bound_heads": {},
        "reason": "no_handoff",
    }
    current_heads = heads or (fleet_heads(fleet) if fleet else {})
    chosen: list[tuple[Path, dict[str, Any]]] = []
    if handoff_path is not None:
        try:
            raw = json.loads(handoff_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            empty["reason"] = "unreadable_handoff"
            return empty
        if not isinstance(raw, dict):
            empty["reason"] = "unreadable_handoff"
            return empty
        if isinstance(raw, dict) and raw.get("no_audit_required") is True:
            empty["path"] = str(handoff_path)
            empty["hold_merge"] = False
            empty["hold_all"] = False
            empty["reason"] = "no_audit_required"
            empty["no_audit_required"] = True
            return empty
        if not _schema_ok(raw):
            empty["path"] = str(handoff_path)
            empty["reason"] = "invalid_schema"
            empty["hold_merge"] = True
            return empty
        if _repo_of(raw) != repo:
            empty["path"] = str(handoff_path)
            empty["reason"] = "repo_mismatch"
            return empty
        chosen = [(handoff_path, raw)]
    else:
        for path in discover_handoffs(root):
            doc = _load(path)
            if doc is None:
                continue
            if _repo_of(doc) != repo:
                continue
            chosen.append((path, doc))
    if not chosen:
        return empty
    eligible: list[int] = []
    stale: list[int] = []
    held: list[int] = []
    cleared: list[int] = []
    units: list[dict[str, Any]] = []
    bound_heads: dict[str, str] = {}
    for _path, doc in chosen:
        one_eligible, one_stale, one_units, one_heads, one_held, one_cleared = _bind_one(
            doc, repo=repo, current_heads=current_heads
        )
        eligible.extend(n for n in one_eligible if n not in eligible)
        stale.extend(n for n in one_stale if n not in stale)
        held.extend(n for n in one_held if n not in held)
        cleared.extend(n for n in one_cleared if n not in cleared)
        units.extend(one_units)
        bound_heads.update(one_heads)
    # Freshness is per PR: a packet bound at the PR's live head supersedes older
    # packets for that PR, so an obsolete revision cannot hold an audited PR.
    # Among same-head packets, one that still finds work outranks one that
    # cleared it.
    fresh = set(eligible) | set(held) | set(cleared)
    stale = sorted(n for n in stale if n not in fresh)
    held = sorted(n for n in held if n not in eligible and n not in stale)
    cleared = sorted(n for n in cleared if n not in eligible and n not in stale and n not in held)
    eligible.sort()
    declared = any(
        isinstance(doc, dict) and doc.get("no_audit_required") is True for _path, doc in chosen
    )
    hold_all = False
    if eligible:
        reason, hold = "same_head_mutation_eligible", True
    elif stale:
        reason, hold = "stale_heads", True
    elif held:
        reason, hold = "merge_blocking_findings", True
    elif declared:
        reason, hold = "no_audit_required", False
    elif cleared:
        # A same-head audit that left nothing merge-blocking releases its hold.
        reason, hold = "audit_clean", False
    else:
        # The handoff binds no open PR at its live head: the held subject is
        # unknown, so every PR stays held until evidence names one.
        reason, hold, hold_all = "no_eligible_units", True, True
    path = chosen[0][0]
    doc = chosen[0][1]
    return {
        "schema_version": BIND_SCHEMA,
        "repo": repo,
        "path": str(path),
        "paths": [str(item[0]) for item in chosen],
        "audit_id": doc.get("audit_id"),
        "hold_merge": hold,
        "hold_all": hold_all,
        "eligible_prs": eligible,
        "stale_prs": stale,
        "held_prs": held,
        "cleared_prs": cleared,
        "eligible_units": units,
        "bound_heads": bound_heads,
        "reason": reason,
    }


def _parse_heads(raw: str) -> dict[int, str]:
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("--heads must be a JSON object of pr->sha")
    return {int(key): str(value) for key, value in data.items()}


def parser() -> argparse.ArgumentParser:
    out = argparse.ArgumentParser(description=__doc__)
    out.add_argument("--repo", required=True, help="owner/name")
    out.add_argument("--fleet", type=Path, help="fleet.json from pr_fleet.py plan")
    out.add_argument("--heads", help="JSON object {pr: head_sha} when no fleet receipt")
    out.add_argument("--handoff", type=Path, help="explicit remediation-handoff.json")
    out.add_argument("--root", type=Path, default=Path.cwd())
    out.add_argument("--output", type=Path, default=Path(".l9/pr/audit-bind.json"))
    return out


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    fleet: dict[str, Any] | None = None
    heads: dict[int, str] | None = None
    if args.fleet:
        if not args.fleet.is_file():
            print(f"FAIL: fleet missing: {args.fleet}", file=sys.stderr)
            return 1
        try:
            loaded = json.loads(args.fleet.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            print(f"FAIL: fleet is not JSON: {exc}", file=sys.stderr)
            return 1
        if not isinstance(loaded, dict):
            print("FAIL: fleet is not an object", file=sys.stderr)
            return 1
        fleet = loaded
    if args.heads:
        try:
            heads = _parse_heads(args.heads)
        except (json.JSONDecodeError, ValueError, TypeError) as exc:
            print(f"FAIL: heads: {exc}", file=sys.stderr)
            return 1
    receipt = bind(
        repo=args.repo,
        fleet=fleet,
        heads=heads,
        handoff_path=args.handoff,
        root=args.root,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
