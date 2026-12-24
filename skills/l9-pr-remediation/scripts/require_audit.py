#!/usr/bin/env python3
"""What the audit says about each open PR, read from the PR first.

Founder rule, 2026-12-24: the audit's findings usually appear as comments on the open
pull request and there is not always an audit file; with no comment and no file, resolve
the CI failure; with none of those either, the PR is unaudited, which does not block.

One state per PR, the first that applies:

=====================  ==============================================================
``unknown``            its comments could not be read: held (L9-UNKNOWN-001)
``findings_open``      an open audit comment, or a merge-blocking finding of an audit
                       file that no resolved comment answers: held, remediated first
``findings_resolved``  audit comments, every one resolved: not held
``audit_clean``        no comment, and a clean audit file for this code: not held
``unaudited``          none of these: not held; its board verdict still applies, so a
                       failing check is fixed first
=====================  ==============================================================

"This code" is the audited head, or that head followed only by merges from the base
(``protocol.published_head_matches``): a catch-up does not make an audit old. A hold names
its PRs, so it never holds the rest of the fleet.

:func:`bind` without ``comments`` judges audit files alone and says so: nobody read the
pull requests, so a missing or stale file holds. The command always reads them.
Generators (``_emit*.py``) are never loaded. Secret-shaped paths are skipped.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

_SCRIPTS = Path(__file__).resolve().parent
for _path in (str(_SCRIPTS), str(_SCRIPTS.parents[2] / "ops" / "autonomy")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

SCHEMA_VERSION = "l9.pr-audit.remediation-handoff.v2.0"
BIND_SCHEMA = "l9.pr-audit.bind.v1"
READ_WORKERS = 8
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


UNKNOWN = "unknown"
FINDINGS_OPEN = "findings_open"
FINDINGS_RESOLVED = "findings_resolved"
AUDIT_CLEAN = "audit_clean"
UNAUDITED = "unaudited"
#: The states that hold a merge, and the order the receipt's one-word reason is picked in.
HOLDING = (UNKNOWN, FINDINGS_OPEN)
REASONS = (FINDINGS_OPEN, UNKNOWN, FINDINGS_RESOLVED, AUDIT_CLEAN, UNAUDITED)
SameCode = Callable[[int, str, str], bool]


def comment_findings(repo: str, number: int) -> dict[str, Any]:
    """The audit findings on one PR's review threads: ``{"open", "resolved"}`` or ``{"error"}``.

    ``ingest_signals`` reads the threads with their bodies and ``finding_threads`` parses the
    marker. The count is checked against ``pr_board``'s explicitly paged listing, because a
    listing that stopped early would read as a PR without findings.
    """
    import ingest_signals  # noqa: PLC0415
    import pr_board  # noqa: PLC0415

    owner, _, name = repo.partition("/")
    try:
        nodes = ingest_signals._paginate_threads(owner, name, number)
        listed = pr_board.fetch_review_threads(repo, str(number))["nodes"]
    except (Exception, SystemExit) as exc:  # noqa: BLE001 - unread is unknown, never clean
        return {"error": f"review threads of #{number} could not be read: {exc}"}
    if len(nodes) != len(listed):
        return {"error": f"#{number}: read {len(nodes)} of {len(listed)} review threads"}
    found: dict[str, dict[str, dict[str, Any]]] = {"open": {}, "resolved": {}}
    for node in nodes:
        comments = (node.get("comments") or {}).get("nodes") or []
        first = comments[0] if comments and isinstance(comments[0], dict) else {}
        parsed = ingest_signals._finding_threads.parse_finding_body(str(first.get("body") or ""))
        if parsed is None:
            continue
        side = "resolved" if node.get("isResolved") is True else "open"
        found[side][parsed["id"]] = {
            "id": parsed["id"],
            "p": parsed["p"],
            "path": first.get("path"),
        }
    # One finding with an open thread is open, whatever another thread of it says.
    resolved = [value for key, value in found["resolved"].items() if key not in found["open"]]
    return {"open": list(found["open"].values()), "resolved": resolved}


def same_code_on(repo: str) -> SameCode:
    """``(pr, audited head, live head)``: only base merges sit between the two."""

    def judge(number: int, bound: str, live: str) -> bool:
        if not bound or not live:
            return False
        if bound == live:
            return True
        import protocol  # noqa: PLC0415
        import reply_threads  # noqa: PLC0415

        try:
            commits = reply_threads._pr_commits(repo, number)
            doc = {"commit_sha": bound, "head_before": ""}
            files = reply_threads._merge_files(repo, doc, live, commits)
        except (Exception, SystemExit):  # noqa: BLE001 - unproven is a different code
            return False
        return protocol.published_head_matches(bound, live, commits, files)

    return judge


def _file_view(
    docs: list[dict[str, Any]], number: int, live: str, same: SameCode
) -> tuple[list[dict[str, Any]], bool]:
    """(findings that hold or need work, whether a clean audit covers this code)."""
    named: list[tuple[bool, dict[str, Any]]] = []
    for doc in docs:
        bound = bound_head(doc, number)
        if bound:
            named.append((same(number, bound, live), doc))
    # An audit of this code supersedes audits of older code.
    current = [doc for is_current, doc in named if is_current]
    findings: list[dict[str, Any]] = []
    for doc in current or [doc for _, doc in named]:
        for unit in doc.get("work_units") or []:
            if not isinstance(unit, dict):
                continue
            mutation = bool(unit.get("mutation_eligible"))
            if not mutation and unit.get("merge_blocking") is False:
                continue
            if str(number) not in {str(raw) for raw in unit.get("affected_prs") or []}:
                continue
            findings.append(
                {
                    "id": str(unit.get("finding_id") or ""),
                    "eligible": mutation and bool(current),
                    "write_surfaces": list(unit.get("write_surfaces") or []),
                    "disposition": unit.get("disposition"),
                }
            )
    return findings, bool(current)


def _pr_state(
    comments: dict[str, Any] | None, findings: list[dict[str, Any]], clean: bool
) -> tuple[str, list[dict[str, Any]], str]:
    """(state, the findings behind it, why) for one PR."""
    if not isinstance(comments, dict) or comments.get("error"):
        why = str((comments or {}).get("error") or "its comments were not read")
        return UNKNOWN, [], why
    answered = {item["id"] for item in comments.get("resolved") or []}
    on_pr = [
        {
            "id": item["id"],
            "eligible": True,
            "write_surfaces": [item["path"]] if item.get("path") else [],
            "disposition": None,
        }
        for item in comments.get("open") or []
    ]
    seen = {item["id"] for item in on_pr}
    in_file = [f for f in findings if f["id"] not in answered and f["id"] not in seen]
    if on_pr or in_file:
        return FINDINGS_OPEN, [*on_pr, *in_file], ""
    if answered:
        return FINDINGS_RESOLVED, [], ""
    return (AUDIT_CLEAN if clean else UNAUDITED), [], ""


def _bind_pull_requests(
    files: dict[str, Any],
    docs: list[dict[str, Any]],
    heads: dict[int, str],
    comments: dict[int, dict[str, Any]],
    same: SameCode,
    repo: str,
) -> dict[str, Any]:
    """The receipt when the pull requests themselves were read."""
    states: dict[str, dict[str, Any]] = {}
    units: list[dict[str, Any]] = []
    eligible: list[int] = []
    for number, live in sorted(heads.items()):
        findings, clean = _file_view(docs, number, live, same)
        state, behind, why = _pr_state(comments.get(number), findings, clean)
        states[str(number)] = {"state": state, "findings": [f["id"] for f in behind]}
        if why:
            states[str(number)]["why"] = why
        work = [f for f in behind if f["eligible"]]
        if work:
            eligible.append(number)
        units.extend(
            {
                "finding_id": f["id"],
                "pr": number,
                "repository": repo,
                "head_sha": live,
                "write_surfaces": f["write_surfaces"],
                "disposition": f["disposition"],
            }
            for f in work
        )

    def in_state(*wanted: str) -> list[int]:
        return [int(key) for key, value in states.items() if value["state"] in wanted]

    holding = in_state(*HOLDING)
    present = {value["state"] for value in states.values()}
    return {
        **files,
        # The declaration stands in for a missing audit file; it never outranks a finding.
        "no_audit_required": False,
        "hold_merge": bool(holding),
        "hold_all": False,
        "eligible_prs": eligible,
        "stale_prs": [],
        "held_prs": [n for n in holding if n not in eligible],
        "cleared_prs": in_state(FINDINGS_RESOLVED, AUDIT_CLEAN),
        "unaudited_prs": in_state(UNAUDITED),
        "states": states,
        "eligible_units": units,
        "bound_heads": {key: heads[int(key)] for key in states},
        "reason": next((name for name in REASONS if name in present), UNAUDITED),
    }


def bind(
    *,
    repo: str,
    fleet: dict[str, Any] | None = None,
    heads: dict[int, str] | None = None,
    handoff_path: Path | None = None,
    root: Path | None = None,
    comments: dict[int, dict[str, Any]] | None = None,
    same_code: SameCode | None = None,
) -> dict[str, Any]:
    """Return an audit-bind receipt. Never raises for a missing packet.

    ``comments`` maps each PR to :func:`comment_findings`. Without it only audit files are
    judged. An audit file named by hand that cannot be used still holds everything.
    """
    root = root or Path.cwd()
    files = _bind_files(repo=repo, fleet=fleet, heads=heads, handoff_path=handoff_path, root=root)
    if comments is None or files["reason"] in {
        "unreadable_handoff",
        "invalid_schema",
        "repo_mismatch",
    }:
        return files
    docs = [doc for raw in files["paths"] if (doc := _load(Path(raw))) is not None]
    return _bind_pull_requests(
        files,
        docs,
        heads or (fleet_heads(fleet) if fleet else {}),
        comments,
        same_code or (lambda _number, bound, live: bool(bound) and bound == live),
        repo,
    )


def _bind_files(
    *,
    repo: str,
    fleet: dict[str, Any] | None,
    heads: dict[int, str] | None,
    handoff_path: Path | None,
    root: Path,
) -> dict[str, Any]:
    """The receipt from audit files alone."""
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
    out.add_argument(
        "--files-only",
        action="store_true",
        help="do not read the pull requests; a missing or stale audit file then holds",
    )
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
    comments: dict[int, dict[str, Any]] | None = None
    if not args.files_only:
        numbers = sorted(heads or (fleet_heads(fleet) if fleet else {}))
        with ThreadPoolExecutor(max_workers=READ_WORKERS) as pool:
            found = pool.map(lambda number: comment_findings(args.repo, number), numbers)
            comments = dict(zip(numbers, found, strict=True))
    receipt = bind(
        repo=args.repo,
        fleet=fleet,
        heads=heads,
        handoff_path=args.handoff,
        root=args.root,
        comments=comments,
        same_code=same_code_on(args.repo),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
