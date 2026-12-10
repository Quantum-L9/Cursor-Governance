"""B5 CTO-BRIEFS-PUBLISH (FACTORY-RELIABILITY-01; #1610 line): a CTO publishes its own briefs.

A CTO writes only ``.l9/**``, its granted paths and its own
``docs/roadmap/end-session-briefs/<own-session-id>/**``. Creating that directory was refused:
``_own_brief_path`` required a path *under* the session directory, so ``mkdir`` of the
session's own brief directory failed while every file in it passed. ``mkdir`` of exactly that
directory is admitted now, for the session's own id only. A file written at the directory's
path (``touch``/``cp``/a file tool, which would replace it), another session's directory, the
shared parent and ``..`` escapes stay refused. Branch creation for
the briefs PR goes through the sanctioned worktree start, which the gate already admits;
``git switch -c`` / ``git checkout -b`` stay refused because they rewrite work-tree files the
command does not name.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
AUTONOMY = REPO_ROOT / "ops" / "autonomy"
if str(AUTONOMY) not in sys.path:
    sys.path.insert(0, str(AUTONOMY))

import coding_agent_binding_gate as gate  # noqa: E402
import session_role as roles  # noqa: E402

OWN = "session_01OWNBRIEFS"
OTHER = "session_01OTHERBRIEF"
BRIEFS = gate.END_SESSION_BRIEFS


def _bash(command: str) -> bool:
    decision = gate.cto_bash_write_decision(
        command, REPO_ROOT, roles.ROLE_CTO, roles, (OWN,), env={}
    )
    return decision is None or decision.allow


def _file(rel: str) -> bool:
    return (
        gate.role_scope_decision(REPO_ROOT / rel, roles.ROLE_CTO, roles, REPO_ROOT, (OWN,)) is None
    )


@pytest.mark.parametrize(
    "command",
    [
        f"mkdir {BRIEFS}/{OWN}",
        f"mkdir -p {BRIEFS}/{OWN}",
        f"mkdir -p {BRIEFS}/{OWN}/sub",
        f"cp /dev/null {BRIEFS}/{OWN}/01-repository-handoff.md",
    ],
)
def test_a_cto_creates_and_writes_its_own_brief_directory(command: str) -> None:
    assert _bash(command), command


def test_a_file_tool_writes_inside_its_own_directory_never_the_directory_path() -> None:
    assert _file(f"{BRIEFS}/{OWN}/02-governance-friction-handoff.md")
    # A file written at the directory's own path would replace the directory (PR-G).
    assert not _file(f"{BRIEFS}/{OWN}")


@pytest.mark.parametrize(
    "command",
    [
        f"mkdir {BRIEFS}/{OTHER}",
        f"mkdir -p {BRIEFS}/{OTHER}/sub",
        f"cp /dev/null {BRIEFS}/{OTHER}/01.md",
        f"mkdir -p {BRIEFS}",
        f"cp /dev/null {BRIEFS}/{OWN}",
        f"touch {BRIEFS}/{OWN}",
        f"cp /dev/null {BRIEFS}/README.md",
        f"cp /dev/null {BRIEFS}/{OWN}/../{OTHER}/01.md",
        f"cp /dev/null {BRIEFS}/{OWN}/../../../../ops/autonomy/x.py",
    ],
)
def test_another_sessions_briefs_and_escapes_stay_refused(command: str) -> None:
    assert not _bash(command), command


@pytest.mark.parametrize(
    "rel",
    [
        f"{BRIEFS}/{OTHER}",
        f"{BRIEFS}/{OTHER}/01.md",
        BRIEFS,
        f"{BRIEFS}/README.md",
        f"{BRIEFS}/{OWN}/../{OTHER}/01.md",
    ],
)
def test_a_file_tool_on_anything_but_its_own_directory_is_refused(rel: str) -> None:
    assert not _file(rel), rel


def test_the_briefs_branch_starts_through_the_sanctioned_worktree_path() -> None:
    assert _bash("bash ops/scripts/agent_worktree_start.sh --agent-id cto --task-id briefs")
    assert not _bash("git switch -c cto/briefs")  # rewrites work-tree files it does not name
