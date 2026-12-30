"""Top-level switch for the merge-authority system (CANONICAL_LAW §6.2.16).

``ops/config/merge-authority.json`` names the enforcement mode:

- ``strict``   — §6.2.12–§6.2.15 as written: a human grant, a GitHub record or a
                 recorded operator instruction per repo, PR and head.
- ``disabled`` — no merge-permission check on any surface (Cursor and Claude
                 Code alike); the never-waive set (``--admin``, force-push, hard
                 reset) and stack ordering still apply.
- ``scoped``   — L9-ORG-007 class boundary (CG-ARC-01 D-02, R1). A human is
                 required iff the PR's changed files match a governance class in
                 the file's ``governance_classes`` map; every other merge is
                 routine: required CI green at the head plus an audit PASS,
                 through ``stack_safe_merge.py``, with no human step. An unreadable
                 map or changed-file list fails closed (human required).
- ``chat``     — reserved for agent-attested grants; reads as ``strict`` until
                 implemented.

``L9_MERGE_AUTHORITY_MODE`` overrides the file when it names a known mode (tests
pin ``strict``). A missing, unreadable or unknown value is ``strict``, so
deleting the file restores the full system.

The class map is read in ONE place, :func:`human_required`; ``merge_gate``,
``authorize_merge`` and ``stack_safe_merge`` all ask it through :func:`routine`.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

STRICT = "strict"
DISABLED = "disabled"
SCOPED = "scoped"
MODES = (STRICT, DISABLED, SCOPED)
ENV_OVERRIDE = "L9_MERGE_AUTHORITY_MODE"
SWITCH_FILE = Path(__file__).resolve().parents[2] / "ops" / "config" / "merge-authority.json"
CLASSES_KEY = "governance_classes"
#: GitHub's pulls/{n}/files endpoint lists at most this many files; a full list may be cut.
PR_FILES_LIMIT = 3000
_PAGE = 100


def _payload(path: Path | None) -> dict[str, Any] | None:
    try:
        payload = json.loads((path or SWITCH_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return payload if isinstance(payload, dict) else None


def mode(path: Path | None = None) -> str:
    override = os.environ.get(ENV_OVERRIDE, "").strip().lower()
    if override in MODES:
        return override
    payload = _payload(path)
    if payload is None:
        return STRICT
    value = str(payload.get("enforcement") or "").strip().lower()
    return value if value in MODES else STRICT


def disabled(path: Path | None = None) -> bool:
    return mode(path) == DISABLED


# --------------------------------------------------------------------------
# scoped mode: the governance class map


@lru_cache(maxsize=256)
def _glob_regex(pattern: str) -> re.Pattern[str]:
    """``**`` spans directories, ``*`` and ``?`` stay inside one path segment."""
    out: list[str] = []
    index = 0
    while index < len(pattern):
        char = pattern[index]
        if pattern.startswith("**/", index):
            out.append("(?:[^/]+/)*")
            index += 3
        elif pattern.startswith("**", index):
            out.append(".*")
            index += 2
        elif char == "*":
            out.append("[^/]*")
            index += 1
        elif char == "?":
            out.append("[^/]")
            index += 1
        else:
            out.append(re.escape(char))
            index += 1
    return re.compile("".join(out) + r"\Z")


def glob_match(path: str, pattern: str) -> bool:
    return bool(_glob_regex(pattern).match(path.lstrip("/")))


def load_class_map(path: Path | None = None) -> list[dict[str, Any]] | None:
    """The ``governance_classes`` entries, or None when absent or malformed (fail closed).

    A class with an empty ``paths`` list is platform-only (ruleset bindings): it is
    recorded and matches no file.
    """
    payload = _payload(path)
    raw = payload.get(CLASSES_KEY) if payload else None
    if not isinstance(raw, list) or not raw:
        return None
    entries: list[dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict) or not isinstance(item.get("class"), str):
            return None
        globs = item.get("paths")
        if not isinstance(globs, list) or not all(isinstance(g, str) and g for g in globs):
            return None
        entries.append({"class": item["class"], "paths": list(globs)})
    return entries


def match_classes(
    files: Sequence[str], class_map: Sequence[dict[str, Any]]
) -> dict[str, list[str]]:
    """class -> the changed files that fall in it (only classes with a match)."""
    found: dict[str, list[str]] = {}
    for entry in class_map:
        hits = [f for f in files if any(glob_match(f, g) for g in entry["paths"])]
        if hits:
            found[entry["class"]] = hits
    return found


def changed_files(repo: str, pr: int | str, *, expected: int | None = None) -> list[str]:
    """Every file the PR changes (renames by both names), over REST.

    Raises when the list cannot be read in full, so the caller fails closed. ``expected``
    is the pull request's own ``changed_files`` count: a list of any other length is not
    the whole list (a page that comes back short looks like the last one).
    """
    files: list[str] = []
    rows = 0
    page = 1
    while True:
        done = subprocess.run(
            ["gh", "api", f"repos/{repo}/pulls/{pr}/files?per_page={_PAGE}&page={page}"],
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
        if done.returncode != 0:
            raise RuntimeError(f"cannot read {repo}#{pr} files: {done.stderr.strip()[:300]}")
        batch = json.loads(done.stdout or "[]")
        if not isinstance(batch, list):
            raise RuntimeError(f"{repo}#{pr} files: unexpected payload")
        rows += len(batch)
        for row in batch:
            files.append(str(row["filename"]))
            if row.get("previous_filename"):
                files.append(str(row["previous_filename"]))
        if len(files) >= PR_FILES_LIMIT:
            raise RuntimeError(f"{repo}#{pr} lists {len(files)} files; the list may be cut")
        if len(batch) < _PAGE:
            break
        page += 1
    if expected is not None and rows != expected:
        raise RuntimeError(f"{repo}#{pr} lists {rows} files, but it changes {expected}")
    return files


@dataclass(frozen=True)
class Decision:
    """Whether a merge of one PR needs a human, and why."""

    mode: str
    human_required: bool
    reason: str
    classes: dict[str, list[str]] = field(default_factory=dict)


def human_required(
    repo: str,
    pr: int | str,
    *,
    path: Path | None = None,
    files_reader: Callable[[str, int | str], Sequence[str]] | None = None,
) -> Decision:
    """The one class-boundary evaluation every merge tool uses (L9-ORG-007)."""
    current = mode(path)
    if current == DISABLED:
        return Decision(current, False, "merge-authority enforcement disabled (§6.2.16)")
    if current != SCOPED:
        return Decision(current, True, "strict: every merge needs a human authorization")
    class_map = load_class_map(path)
    if class_map is None:
        return Decision(current, True, "scoped: governance class map unreadable (fail closed)")
    try:
        files = list((files_reader or changed_files)(repo, pr))
    except Exception as exc:  # noqa: BLE001 - unknown is never routine
        return Decision(current, True, f"scoped: changed files unreadable ({exc}) (fail closed)")
    if not files:
        return Decision(current, True, "scoped: the PR lists no changed files (fail closed)")
    classes = match_classes(files, class_map)
    if classes:
        return Decision(
            current,
            True,
            "scoped: governance-sensitive (" + ", ".join(sorted(classes)) + ")",
            classes,
        )
    return Decision(current, False, "scoped: routine (no governance class touched)")


def routine(
    repo: str,
    pr: int | str,
    *,
    path: Path | None = None,
    files_reader: Callable[[str, int | str], Sequence[str]] | None = None,
) -> bool:
    """True only in scoped mode for a PR that touches no governance class.

    ``disabled`` keeps its own unchanged branch in each caller, so this never
    reports True for it; ``strict`` never waives. A repo or PR that cannot be
    named is never routine.
    """
    if mode(path) != SCOPED or not repo or not str(pr).strip().isdigit():
        return False
    return not human_required(repo, pr, path=path, files_reader=files_reader).human_required
