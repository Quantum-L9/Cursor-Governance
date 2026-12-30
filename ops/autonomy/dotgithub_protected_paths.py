#!/usr/bin/env python3
"""The one path-scoped merge refusal that holds while merge authority is switched off.

A pull request into Quantum-L9/.github that touches a path protected by L9-ORG-007 merges
only on the operator's recorded instruction for it (CANONICAL_LAW §6.2.26). The rule does
not read ``ops/config/merge-authority.json``: it holds in every mode of that switch. It
covers that one repository, asks nothing of a pull request that touches no protected path,
and adds nothing for any other repository.

Two callers ask :func:`refusal`: ``stack_safe_merge.py --queue`` before it enqueues, and
``merge_gate.py`` for the direct merge transports that never reach the merge tool.

* **Protected paths** are ``protected_paths`` of L9-ORG-007 in the organization policy at
  the repository's default-branch head, read through ``org_dotgithub.read_org_file``, plus
  the floor in ``ops/config/dotgithub-protected-paths-floor.json``. Never the pull request's
  own copy, so a pull request cannot unprotect itself.
* **Changed files** come from REST ``pulls/{n}/files``, a renamed file under both names, and
  must match the pull request's own ``changed_files`` count.
* **Doubt is protected.** An unreadable policy, floor or file list needs the instruction too.
* **The instruction** is the one the host prompt hook recorded: live, not cancelled, and
  corroborated by the host transcript. A grant file or a GitHub comment does not count: while
  the switch is off nothing stops an agent from writing either one with the operator's own
  credential.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
for _path in (str(_HERE), str(_HERE.parent / "scripts")):
    if _path not in sys.path:
        sys.path.append(_path)

import merge_authority_switch  # noqa: E402
import operator_merge_instruction as omi  # noqa: E402

OWNER = "Quantum-L9"
REPOSITORY = f"{OWNER}/.github"
INVARIANT = "L9-ORG-007"
POLICY_PATH = "policies/ORG_INVARIANTS.yaml"
FLOOR_FILE = _HERE.parent / "config" / "dotgithub-protected-paths-floor.json"
CODE = "PROTECTED_PATHS_NEED_OPERATOR_INSTRUCTION"
#: How many matched paths a reason spells out; the record carries all of them.
_NAMED = 10
#: What a failed or malformed changed-file read raises.
_READ_ERRORS = (
    RuntimeError,
    OSError,
    subprocess.SubprocessError,
    ValueError,
    LookupError,
    TypeError,
    AttributeError,
)


class Unreadable(RuntimeError):
    """A list this rule needs could not be read whole."""


def applies(repo: str) -> bool:
    """True for Quantum-L9/.github, whatever the case, quoting or ``.git`` suffix."""
    name = str(repo or "").strip().strip("'\"").strip("/").lower()
    if name.endswith(".git") and not name.endswith("/.git"):
        name = name[: -len(".git")]
    return name == REPOSITORY.lower()


def _path_list(value: Any, source: str) -> list[str]:
    if not isinstance(value, list) or not value:
        raise Unreadable(f"{source} names no protected_paths")
    if not all(isinstance(item, str) and item.strip() for item in value):
        raise Unreadable(f"{source} has a protected_paths entry that is not a path")
    return [item.strip() for item in value]


def floor_paths() -> list[str]:
    try:
        payload = json.loads(FLOOR_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise Unreadable(f"{FLOOR_FILE.name}: {exc}") from exc
    declared = payload.get("protected_paths") if isinstance(payload, dict) else None
    return _path_list(declared, FLOOR_FILE.name)


def org_paths() -> list[str]:
    """``protected_paths`` of L9-ORG-007 at the default-branch head of Quantum-L9/.github."""
    source = f"{REPOSITORY} {POLICY_PATH} {INVARIANT}"
    try:
        # Imported here, not above: the merge gate loads this module for every merge, and a
        # merge into another repository must not depend on either one.
        import org_dotgithub  # noqa: PLC0415
        import yaml  # noqa: PLC0415
    except ImportError as exc:
        raise Unreadable(f"{source}: {exc}") from exc
    try:
        policy = yaml.safe_load(org_dotgithub.read_org_file(OWNER, POLICY_PATH).text)
    except (org_dotgithub.OrgFileError, yaml.YAMLError, ValueError) as exc:
        raise Unreadable(f"{source}: {exc}") from exc
    invariants = policy.get("invariants") if isinstance(policy, dict) else None
    found = [
        item
        for item in (invariants if isinstance(invariants, list) else [])
        if isinstance(item, dict) and item.get("id") == INVARIANT
    ]
    if len(found) != 1:
        raise Unreadable(f"{source}: {len(found)} entries carry that id")
    return _path_list(found[0].get("protected_paths"), source)


def changed_paths(repo: str, pr: str) -> list[str]:
    """Every path the pull request changes, under old and new names, proven complete."""
    try:
        import org_dotgithub  # noqa: PLC0415 - see org_paths
    except ImportError as exc:
        raise Unreadable(f"changed files of {repo}#{pr}: {exc}") from exc
    try:
        view = org_dotgithub.gh_api(f"repos/{repo}/pulls/{pr}")
        count = view.get("changed_files") if isinstance(view, dict) else None
        if not isinstance(count, int) or count <= 0:
            raise Unreadable("the pull request reports no changed_files count")
        return merge_authority_switch.changed_files(repo, pr, expected=count)
    except (*_READ_ERRORS, org_dotgithub.OrgFileError) as exc:
        raise Unreadable(f"changed files of {repo}#{pr}: {exc}") from exc


def classify(repo: str, pr: str) -> tuple[list[str], list[str]]:
    """``(matched, doubts)``: the protected paths the pull request touches, and every list
    that could not be read. Only an empty pair means the pull request is unprotected."""
    if not str(pr).isdigit():
        return [], ["the command names no pull request number"]
    patterns: list[str] = []
    doubts: list[str] = []
    for read in (floor_paths, org_paths):
        try:
            patterns.extend(read())
        except Unreadable as exc:
            doubts.append(str(exc))
    try:
        files = changed_paths(repo, str(pr))
    except Unreadable as exc:
        return [], [*doubts, str(exc)]
    matched = {
        name
        for name in files
        if any(merge_authority_switch.glob_match(name, pattern) for pattern in patterns)
    }
    return sorted(matched), doubts


def operator_instruction_for(repo: str, pr: str, *, store: Path) -> tuple[bool, str]:
    """Whether a live, corroborated operator instruction covers ``repo#pr``.

    The instruction is the one the host prompt hook recorded (CANONICAL_LAW
    §6.2.13-§6.2.15, ``operator_merge_instruction.py``). A relayed or agent-written
    record is not one.
    """
    verdict = omi.instruction_verdict(repo, pr, path=store)
    entry = verdict.get("instruction")
    if not verdict.get("authorized") or not isinstance(entry, dict):
        return False, str(verdict.get("reason"))
    receipt = omi.receipt_verdict(entry)
    if not receipt.get("ok"):
        return False, f"the recorded instruction does not count: {receipt.get('reason')}"
    return True, f"operator instruction {entry.get('id')} covers {repo}#{pr}"


def refusal(repo: str, pr: str, *, store: Path) -> dict[str, Any] | None:
    """Why ``repo#pr`` may not merge or enqueue under this rule, or None.

    An instruction that covers the pull request settles it, whatever it touches. The head is
    the caller's to bind: an instruction names a pull request, never a revision.
    """
    if not applies(repo):
        return None
    covered, why = operator_instruction_for(REPOSITORY, str(pr), store=store)
    if covered:
        return None
    matched, doubts = classify(REPOSITORY, str(pr))
    if not matched and not doubts:
        return None
    parts = []
    if matched:
        more = f" and {len(matched) - _NAMED} more" if len(matched) > _NAMED else ""
        parts.append("it touches " + ", ".join(matched[:_NAMED]) + more)
    if doubts:
        parts.append("whether it touches a protected path is unknown: " + "; ".join(doubts))
    return {
        "code": CODE,
        "invariant": INVARIANT,
        "protected_paths": matched,
        "unreadable": doubts,
        "reason": (
            f"{INVARIANT} protected paths of {REPOSITORY} merge only on the operator's own "
            f"recorded instruction, and none covers #{pr or '<unnamed>'} ({why}); "
            + "; ".join(parts)
            + f'. The operator authorizes it by typing "merge {REPOSITORY}#{pr or "<n>"}" in this '
            "session's chat (CANONICAL_LAW §6.2.26; the merge-authority switch does not waive it)"
        ),
    }
