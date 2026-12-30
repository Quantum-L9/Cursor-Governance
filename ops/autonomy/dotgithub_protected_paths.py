#!/usr/bin/env python3
"""The one path-scoped merge refusal that holds while merge authority is switched off.

A pull request into Quantum-L9/.github that touches an owner-authorized path merges only on
the operator's recorded instruction for it (CANONICAL_LAW §6.2.26). The rule does not read
``ops/config/merge-authority.json``: it holds in every mode of that switch. It covers that
one repository, asks nothing of a pull request that touches no listed path, and adds nothing
for any other repository.

Two callers ask :func:`refusal`: ``stack_safe_merge.py --queue`` before it enqueues, and
``merge_gate.py`` for the direct merge transports that never reach the merge tool.

* **The list** is ``ops/config/dotgithub-owner-authorized-paths.json`` and nothing else. It is
  narrower than ``protected_paths`` of L9-ORG-007 on purpose, and it lives here, so a pull
  request it judges cannot change it.
* **Changed files** come from REST ``pulls/{n}/files``, a renamed file under both names, and
  must match the pull request's own ``changed_files`` count.
* **Doubt is protected.** An unreadable list or file list needs the instruction too.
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

REPOSITORY = "Quantum-L9/.github"
INVARIANT = "L9-ORG-007"
PATHS_FILE = _HERE.parent / "config" / "dotgithub-owner-authorized-paths.json"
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


def owner_authorized_paths() -> list[str]:
    """The declared list, whole, or :class:`Unreadable`."""
    try:
        payload = json.loads(PATHS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise Unreadable(f"{PATHS_FILE.name}: {exc}") from exc
    paths = payload.get("paths") if isinstance(payload, dict) else None
    if not isinstance(paths, list) or not paths:
        raise Unreadable(f"{PATHS_FILE.name} names no paths")
    if not all(isinstance(path, str) and path.strip() for path in paths):
        raise Unreadable(f"{PATHS_FILE.name} has an entry that is not a path")
    return paths


def changed_paths(repo: str, pr: str) -> list[str]:
    """Every path the pull request changes, under old and new names, proven complete."""
    try:
        # Imported here, not above: the merge gate loads this module for every merge, and a
        # merge into another repository must not depend on it.
        import org_dotgithub  # noqa: PLC0415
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


def _covers(pattern: str, name: str) -> bool:
    """``dir/**`` also covers ``dir`` itself: a symlink committed there replaces all under it."""
    return merge_authority_switch.glob_match(name, pattern) or (
        pattern.endswith("/**") and name == pattern.removesuffix("/**")
    )


def classify(repo: str, pr: str) -> tuple[list[str], list[str]]:
    """``(matched, doubts)``: the listed paths the pull request touches, and every list that
    could not be read. Only an empty pair means the pull request needs no instruction."""
    if not str(pr).isdigit():
        return [], ["the command names no pull request number"]
    patterns: list[str] = []
    doubts: list[str] = []
    try:
        patterns = owner_authorized_paths()
    except Unreadable as exc:
        doubts.append(str(exc))
    try:
        files = changed_paths(repo, str(pr))
    except Unreadable as exc:
        return [], [*doubts, str(exc)]
    matched = {name for name in files if any(_covers(pattern, name) for pattern in patterns)}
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
        parts.append("whether it touches one is unknown: " + "; ".join(doubts))
    return {
        "code": CODE,
        "invariant": INVARIANT,
        "protected_paths": matched,
        "unreadable": doubts,
        "reason": (
            f"owner-authorized paths of {REPOSITORY} ({INVARIANT}) merge only on the operator's "
            f"own recorded instruction, and none covers #{pr or '<unnamed>'} ({why}); "
            + "; ".join(parts)
            + f'. The operator authorizes it by typing "merge {REPOSITORY}#{pr or "<n>"}" in this '
            "session's chat (CANONICAL_LAW §6.2.26; the merge-authority switch does not waive it)"
        ),
    }
