"""Auditor test (scu-2026-12 lane M, PEC-14 / PR #1576): same-default campaigns keep the guard.

The lease guard refuses an integration branch that does not descend from the
reconciled repository record ("reconcile before leasing"). PEC-14 detaches the
target checkout at ``campaign/<id>`` before reconcile so a branch started at a
declared ``expected_revision`` passes it. Without a declared revision, a
same-default campaign whose branch lags a moved default must not be detached:
otherwise the record always equals the branch tip, the guard can never fire,
and leases run on a base that lacks the default's newer commits.
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]


def _load():
    spec = importlib.util.spec_from_file_location(
        "run_campaign_same_default_guard_audit", SCRIPTS / "run_campaign.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


rc = _load()
_ENV = {
    **os.environ,
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "audit",
    "GIT_AUTHOR_EMAIL": "audit@example.invalid",
    "GIT_COMMITTER_NAME": "audit",
    "GIT_COMMITTER_EMAIL": "audit@example.invalid",
}


def _git(*args: str, cwd: Path) -> str:
    return subprocess.run(
        ["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True, env=_ENV
    ).stdout.strip()


def _commit(repo: Path, name: str) -> str:
    (repo / name).write_text(name, encoding="utf-8")
    _git("add", name, cwd=repo)
    _git("commit", "-qm", name, cwd=repo)
    return _git("rev-parse", "HEAD", cwd=repo)


def test_a_lagging_same_default_branch_is_not_detached() -> None:
    with tempfile.TemporaryDirectory() as raw:
        clone = Path(raw) / "clone"
        clone.mkdir()
        _git("init", "-q", "-b", "main", cwd=clone)
        _commit(clone, "base.txt")
        # Run 1: campaign/<id> starts on the default; a worker integrates a commit.
        branch = rc.ensure_integration_branch(clone, "same-default")
        _git("checkout", "-q", branch, cwd=clone)
        _commit(clone, "worker.txt")
        # The default moves on; the exclusive checkout is re-bound to it.
        _git("checkout", "-q", "main", cwd=clone)
        moved = _commit(clone, "later.txt")
        tip = _git("rev-parse", branch, cwd=clone)
        assert (
            subprocess.run(
                ["git", "-C", str(clone), "merge-base", "--is-ancestor", moved, tip],
                env=_ENV,
                check=False,
            ).returncode
            != 0
        )

        recorded = rc.align_checkout_with_integration_branch(clone, branch)

        assert _git("rev-parse", "HEAD", cwd=clone) == moved, (
            "a same-default campaign was detached at its lagging branch tip; the "
            "'reconcile before leasing' guard can no longer refuse it"
        )
        assert _git("symbolic-ref", "--short", "HEAD", cwd=clone) == "main"
        assert recorded == moved
