"""Auditor test (scu-2026-12 lane M8, PR #1589): every M8 source is bound byte-for-byte.

Both lane M8 sources prescribe their output exactly: the reference_time fix
(exact transport and projection edits, named tests, the corrected M3 finding)
and the declared removals (three entries with reasons "copied byte for byte",
"change no existing entry"). Their validations check presence (ruff, a pytest
set that includes the worker's own tests, node_id greps), so an omitted
required test, a reverted M3 finding, a rewritten reason or an edited existing
removal passes them. In every ``CAMPAIGN_SOURCE*.yaml`` of the lane, every
written path must be bound by ``git diff --exit-code``/``--quiet`` against a
pinned 40-hex commit that is not that source's ``expected_revision``.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
LANE = REPO / "docs/campaigns/12-05-26/scu-2026-12/lanes/M8-reftime"
SOURCES = sorted(LANE.glob("CAMPAIGN_SOURCE*.yaml"))
_PINNED_DIFF = re.compile(r"\bgit diff\b.*(?:--exit-code|--quiet).*\b(?P<sha>[0-9a-f]{40})\b")


def test_the_lane_has_sources() -> None:
    assert SOURCES, LANE


@pytest.mark.parametrize("source", SOURCES, ids=[path.name for path in SOURCES])
def test_every_written_path_is_bound_to_the_verified_output(source: Path) -> None:
    document = yaml.safe_load(source.read_text(encoding="utf-8"))
    revisions = {
        str(target.get("expected_revision") or "")
        for target in document.get("targets") or []
        if target.get("expected_revision")
    }
    assert len(revisions) == 1, revisions
    revision = revisions.pop()
    for task in document["tasks"]:
        binding = []
        for validation in task["validation"]:
            if validation.get("method") != "command":
                continue
            command = " ".join(str(validation["command_or_inspection"]).split())
            pinned = _PINNED_DIFF.search(command)
            if pinned is not None and pinned.group("sha") != revision:
                binding.append(command.split())
        unbound = [path for path in task["paths"] if not any(path in w for w in binding)]
        assert task["paths"], task
        assert not unbound, f"{source.name} {task['id']}: not bound byte-for-byte: {unbound}"
