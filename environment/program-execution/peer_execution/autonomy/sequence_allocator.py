"""Collision-free sequential numbers for tasks that run in parallel (G6b, #1475).

ADR numbers are picked by hand as "highest plus one". Two tasks that run side
by side on one lineage (the scope-disjoint opt-in) both see the same highest
number and both pick the next one; ``ops/scripts/validate_adr_identity.py``
only notices after fan-in. This allocator hands out numbers per target lineage
instead: above the highest number in the batch base tree and above every number
already allocated on that lineage, recorded in the Program workspace under a
file lock, so no two tasks ever receive the same number.

Ledger: ``<workspace>/runtime/sequence-allocations.json``
(``l9.campaign-sequence-allocations.v1``)::

    {"lineages": {"<target>": {"adr": {"<task_id>": <number>}}}}
"""

from __future__ import annotations

import fcntl
import json
import os
import re
import subprocess
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

SCHEMA = "l9.campaign-sequence-allocations.v1"
LEDGER_RELATIVE = Path("runtime") / "sequence-allocations.json"
LOCK_RELATIVE = Path("runtime") / "sequence-allocations.lock"
_GIT_TIMEOUT_S = 60

#: The sequences this allocator owns. ADR directories are the ones
#: ``ops/scripts/validate_adr_identity.py`` reads.
SEQUENCES: dict[str, dict[str, Any]] = {
    "adr": {
        "directories": ("docs/decisions", "docs/adr", "environment/contracts/execution/adr"),
        "number": re.compile(r"(?:^|/)ADR-(\d+)(?:[-_.][^/]*)?\.md$"),
        "literal": re.compile(r"ADR-(\d+)"),
    }
}


class SequenceCollision(ValueError):
    """A number is already held by another task on this lineage."""


@contextmanager
def _locked(workspace: Path) -> Iterator[None]:
    lock_path = Path(workspace) / LOCK_RELATIVE
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a+", encoding="utf-8") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def _load(workspace: Path) -> dict[str, Any]:
    path = Path(workspace) / LEDGER_RELATIVE
    if not path.is_file():
        return {"schema": SCHEMA, "lineages": {}}
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict) or value.get("schema") != SCHEMA:
        raise ValueError(f"{path} is not a {SCHEMA} ledger")
    value.setdefault("lineages", {})
    return value


def _save(workspace: Path, ledger: Mapping[str, Any]) -> None:
    path = Path(workspace) / LEDGER_RELATIVE
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    temporary.write_text(json.dumps(ledger, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def tree_numbers(repo: Path, base_sha: str, sequence: str = "adr") -> set[int]:
    """Every number of ``sequence`` already present in the base tree."""
    spec = SEQUENCES[sequence]
    result = subprocess.run(  # noqa: S603 - fixed argv, no shell
        ["git", "-C", str(repo), "ls-tree", "-r", "--name-only", "-z", base_sha, "--"]
        + list(spec["directories"]),
        capture_output=True,
        check=False,
        timeout=_GIT_TIMEOUT_S,
    )
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", "replace").strip()
        raise ValueError(f"git ls-tree {base_sha} failed: {detail}")
    numbers: set[int] = set()
    for path in result.stdout.decode("utf-8", "replace").split("\0"):
        match = spec["number"].search(path) if path else None
        if match:
            numbers.add(int(match.group(1)))
    return numbers


def identity_violations(
    repo: Path,
    base_sha: str,
    head_sha: str,
    allocated: set[int],
    sequence: str = "adr",
) -> list[str]:
    """Collisions among the ``sequence`` files ``base..head`` added.

    A number two new files share, a number that already existed at the base,
    or (when the batch was allocated numbers) a number nobody allocated, is a
    violation: the identity was chosen by hand and can collide with a sibling.
    """
    spec = SEQUENCES[sequence]
    result = subprocess.run(  # noqa: S603 - fixed argv, no shell
        ["git", "-C", str(repo), "diff", "--name-only", "-z", "--diff-filter=A"]
        + [base_sha, head_sha, "--"]
        + list(spec["directories"]),
        capture_output=True,
        check=False,
        timeout=_GIT_TIMEOUT_S,
    )
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", "replace").strip()
        return [f"cannot list {sequence} files added in {base_sha}..{head_sha}: {detail}"]
    existing = tree_numbers(repo, base_sha, sequence)
    seen: dict[int, str] = {}
    violations: list[str] = []
    for path in result.stdout.decode("utf-8", "replace").split("\0"):
        match = spec["number"].search(path) if path else None
        if not match:
            continue
        number = int(match.group(1))
        if number in seen:
            violations.append(f"{path} reuses {sequence} {number} already taken by {seen[number]}")
        elif number in existing:
            violations.append(f"{path} reuses {sequence} {number} already in the base tree")
        elif allocated and number not in allocated:
            violations.append(
                f"{path} uses {sequence} {number}, which was not allocated to this batch "
                f"(allocated: {sorted(allocated)})"
            )
        seen.setdefault(number, path)
    return violations


def scope_numbers(sequence: str, scope: Sequence[str]) -> set[int]:
    """Numbers a write scope names literally (``docs/decisions/ADR-0123-x.md``)."""
    spec = SEQUENCES[sequence]
    found: set[int] = set()
    for pattern in scope:
        if any(str(pattern).startswith(f"{directory}/") for directory in spec["directories"]):
            found.update(int(match) for match in spec["literal"].findall(str(pattern)))
    return found


def scope_touches(sequence: str, scope: Sequence[str], overlap: Any) -> bool:
    """Can this write scope create a file of ``sequence`` with no number of its own?

    ``overlap`` is the glob-aware pattern rule (``scope_disjoint.patterns_overlap``).
    A pattern that names a number literally is an edit of an existing file or a
    reservation (``scope_numbers``), never a request for a fresh number.
    """
    spec = SEQUENCES[sequence]
    return any(
        not spec["literal"].search(str(pattern)) and overlap(str(pattern), f"{directory}/**")
        for pattern in scope
        for directory in spec["directories"]
    )


def _holders(ledger: Mapping[str, Any], lineage: str, sequence: str) -> dict[str, int]:
    return dict(((ledger.get("lineages") or {}).get(lineage) or {}).get(sequence) or {})


def reserve(
    workspace: Path,
    *,
    lineage: str,
    sequence: str,
    task_id: str,
    number: int,
) -> dict[str, Any]:
    """Record that ``task_id`` uses ``number``; refuse a number another task holds."""
    with _locked(Path(workspace)):
        ledger = _load(Path(workspace))
        holders = _holders(ledger, lineage, sequence)
        for holder, held in holders.items():
            if held == int(number) and holder != task_id:
                raise SequenceCollision(
                    f"{sequence} number {number} on {lineage} is already held by {holder}; "
                    f"{task_id} cannot reuse it"
                )
        holders[task_id] = int(number)
        ledger["lineages"].setdefault(lineage, {})[sequence] = holders
        _save(Path(workspace), ledger)
    return {"lineage": lineage, "sequence": sequence, "task_id": task_id, "number": int(number)}


def allocate(
    workspace: Path,
    *,
    lineage: str,
    sequence: str,
    task_id: str,
    existing: set[int],
) -> dict[str, Any]:
    """The next free number for ``task_id`` on ``lineage``; idempotent per task.

    Free means above every number in the base tree (``existing``) and every
    number already allocated on the lineage, under the ledger lock.
    """
    with _locked(Path(workspace)):
        ledger = _load(Path(workspace))
        holders = _holders(ledger, lineage, sequence)
        if task_id in holders:
            number = holders[task_id]
        else:
            number = max([0, *existing, *holders.values()]) + 1
            holders[task_id] = number
            ledger["lineages"].setdefault(lineage, {})[sequence] = holders
            _save(Path(workspace), ledger)
    return {"lineage": lineage, "sequence": sequence, "task_id": task_id, "number": number}
