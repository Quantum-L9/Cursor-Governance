"""Auditor test for PEC-GENERATORS-2 (#1691) item (b): a refused run restores byte-identically.

Spec (docs/campaigns/ci-core-analyze-01/lanes/PEC-GENERATORS-2.md): "A refused generator run
restores every worktree output it wrote to the pre-run state", and the CTO's check "after a
refused run, the worktree is byte-identical to its pre-run state". ``_restore_refused_run``
restores a path that was clean before the run with ``git checkout -- <path>``, which copies
the INDEX, not HEAD. A refused generator that staged its edit (``git add``) therefore keeps
it: the tracked, clean file stays rewritten and staged after the restore. The same happens
through the real ``pec run-generator`` CLI (see the audit verdict on #1691).

It lives outside ``environment/program-execution/`` so the PE MANIFEST.json digests stay
the builder's.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / "environment/program-execution/core/program-execution-controller-template/scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from pec import controller  # noqa: E402

GIT = "g" + "it"
ORIGINAL = "# authority\nbyte exact é\n".encode()


def _git(repo: Path, *args: str) -> str:
    done = subprocess.run([GIT, "-C", str(repo), *args], check=True, capture_output=True)
    return done.stdout.decode()


# AUDITOR-SECTION-BEGIN (auditor session_01X2K62G6jmAuLWXbkvyD69v, PR #1691 @f3113fbb)
def test_audit_a_refused_run_that_staged_its_edit_is_restored_byte_identical(
    tmp_path: Path,
) -> None:
    worktree = tmp_path / "wt"
    worktree.mkdir()
    _git(worktree, "init", "-q", "-b", "main")
    _git(worktree, "config", "user.email", "a@example.invalid")
    _git(worktree, "config", "user.name", "a")
    (worktree / "authority").mkdir()
    (worktree / "authority/spec.md").write_bytes(ORIGINAL)
    _git(worktree, "add", "authority/spec.md")
    _git(worktree, "commit", "-qm", "base")
    status_before = _git(worktree, "status", "--porcelain=v1", "--untracked-files=all")

    before = controller._worktree_fingerprint(worktree)
    saved = controller._snapshot_dirty(worktree, before)
    dirs_before = controller._worktree_directories(worktree)
    # The refused generator: rewrites a tracked, clean, out-of-scope file and stages it.
    (worktree / "authority/spec.md").write_text("rewritten by a refused generator\n")
    _git(worktree, "add", "authority/spec.md")
    after = controller._worktree_fingerprint(worktree)
    outputs = sorted(rel for rel in after if after.get(rel) != before.get(rel, None))
    assert outputs == ["authority/spec.md"]

    unrestorable = controller._restore_refused_run(worktree, before, saved, dirs_before, outputs)

    assert unrestorable == []
    assert (worktree / "authority/spec.md").read_bytes() == ORIGINAL
    assert _git(worktree, "status", "--porcelain=v1", "--untracked-files=all") == status_before


# AUDITOR-SECTION-END
