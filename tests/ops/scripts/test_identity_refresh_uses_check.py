"""The scheduled identity refresh judges staleness with the projector's --check.

CI-MAIN (FACTORY-RELIABILITY-01, 2026-12-08): the refresh job regenerated the
projection and byte-diffed it. The receipt records the authority revision, so every
Quantum-L9/.github commit changed its bytes and the job failed on every schedule
while the committed projection was provenance-equivalent. `--check` replays the
committed bytes from their recorded revision and accepts unchanged governing inputs;
it needs the authority's full history to prove that revision is an ancestor.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

REPO = Path(__file__).resolve().parents[3]
IDENTITY = REPO / ".github" / "workflows" / "l9-canonical-identity-projection.yml"
STALE_STEP = "Fail when the committed projection is stale"


def _refresh_steps() -> list[dict[str, Any]]:
    workflow = yaml.safe_load(IDENTITY.read_text(encoding="utf-8"))
    return workflow["jobs"]["refresh"]["steps"]


def test_refresh_verdict_is_the_projector_check() -> None:
    stale = next(s for s in _refresh_steps() if s["name"] == STALE_STEP)
    run = stale["run"]
    assert "project_canonical_identity.py" in run
    assert "--check" in run
    assert "git diff --quiet" not in run, "a byte diff is not the staleness verdict"


def test_refresh_authority_checkout_has_full_history() -> None:
    checkout = next(
        s for s in _refresh_steps() if s.get("with", {}).get("repository") == "Quantum-L9/.github"
    )
    assert checkout["with"]["fetch-depth"] == 0


def test_refresh_does_not_overwrite_the_committed_projection_before_the_check() -> None:
    steps = _refresh_steps()
    stale_at = next(i for i, s in enumerate(steps) if s["name"] == STALE_STEP)
    for step in steps[:stale_at]:
        run = step.get("run", "")
        if "project_canonical_identity.py" in run:
            assert "--check" in run, step["name"]
