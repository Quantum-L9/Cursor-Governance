"""A pull_request trusted-replay run is advisory: it posts nothing any decision consumes.

Master ruling M-ANS-CG-228 (audit F03 on #2030). Under ``pull_request`` the workflow definition
comes from the pull request, so its verdict cannot be trusted. The authoritative attestation is
the push-to-main run, whose definition comes from the protected default branch. This module pins:

1. On ``pull_request`` the ``status`` job never runs, so no
   ``l9/projection-bundle-trusted-replay/*`` commit status comes from a pull-request run. The
   only job that posts statuses holds the only ``statuses: write`` grant.
2. ``ops/autonomy/merge_policy.py``, ``ops/autonomy/pr_board.py`` and every other tracked
   non-test Python module (admission and binding verifiers included) consume no
   ``l9/projection-bundle-trusted-replay`` status, so even a stray PR-run status could not feed
   merge, the PR board or admission.

It reads files only; it runs no workflow and imports no module under test.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[3]
TRUSTED = REPO / ".github/workflows/l9-projection-bundle-trusted-replay.yml"
STATUS_CONTEXT = "l9/projection-bundle-trusted-replay"
NAMED_CONSUMERS = ("ops/autonomy/merge_policy.py", "ops/autonomy/pr_board.py")
CODE_ROOTS = ("ops", "skills", "tools", "autonomy", "environment")


def _jobs() -> dict:
    return yaml.safe_load(TRUSTED.read_text(encoding="utf-8"))["jobs"]


def _flat(expression: object) -> str:
    return " ".join(str(expression or "").split())


def test_pull_request_run_posts_no_commit_status() -> None:
    jobs = _jobs()
    status_if = _flat(jobs["status"].get("if"))
    assert "github.event_name != 'pull_request'" in status_if, status_if
    writers = {
        name
        for name, job in jobs.items()
        if (job.get("permissions") or {}).get("statuses") == "write"
    }
    assert writers == {"status"}, writers
    replay_steps = " ".join(str(step) for step in jobs["replay"]["steps"])
    assert "/statuses/" not in replay_steps, "the replay job must post no commit status"


def _tracked_code() -> list[str]:
    listed = subprocess.run(
        ["git", "-C", str(REPO), "ls-files", "--", *CODE_ROOTS],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    return [
        path
        for path in listed
        if path.endswith(".py") and "/tests/" not in f"/{path}" and "/test_" not in f"/{path}"
    ]


def test_merge_policy_pr_board_and_admission_consume_no_replay_status() -> None:
    code = _tracked_code()
    for consumer in NAMED_CONSUMERS:
        assert consumer in code, f"{consumer} must exist and be scanned"
    consumers = [
        path
        for path in code
        if STATUS_CONTEXT in (REPO / path).read_text(encoding="utf-8", errors="replace")
    ]
    assert consumers == [], consumers
