"""Every bundle the trusted replay attests is also published as a commit status.

Lane REPLAY-STARTUP-FAILURE (campaign cg-consolidation-12-11). The ``status`` job's
matrix omitted ``auditor_execution`` after #1419 added it to the ``replay`` matrix, so that
bundle's verdict was computed and uploaded but never reached the subject commit as
``l9/projection-bundle-trusted-replay/auditor_execution``. This test keeps the two matrices
in step.
"""

from __future__ import annotations

from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
TRUSTED = REPO / ".github/workflows/l9-projection-bundle-trusted-replay.yml"


def _jobs() -> dict:
    return yaml.safe_load(TRUSTED.read_text(encoding="utf-8"))["jobs"]


def test_status_matrix_publishes_every_replayed_bundle_exactly_once() -> None:
    jobs = _jobs()
    replayed = [row["bundle"] for row in jobs["replay"]["strategy"]["matrix"]["include"]]
    published = list(jobs["status"]["strategy"]["matrix"]["bundle"])
    assert len(published) == len(set(published)), published
    assert len(replayed) == len(set(replayed)), replayed
    assert set(published) == set(replayed), sorted(set(published) ^ set(replayed))


def test_auditor_execution_verdict_is_published() -> None:
    assert "auditor_execution" in _jobs()["status"]["strategy"]["matrix"]["bundle"]
