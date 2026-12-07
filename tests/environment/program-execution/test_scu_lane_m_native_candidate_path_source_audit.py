"""Auditor test (scu-2026-12 lane M, PR #1584): the candidate move is bound byte-for-byte.

The task moves the facts-v10 candidate, rewrites exactly two header lines and the
M4 path references, "then stop". Its validations only check that the new path is
non-empty, the old path is gone and two strings are absent, so a run that also
alters the candidate's projection body (a render field, a target) or the M4 text
passes them. Every path the task writes, other than the one it deletes, must be
bound by ``git diff --exit-code``/``--quiet`` against a pinned 40-hex commit that
is not the declared ``expected_revision`` (the verified output of the move).
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[3]
SOURCE = (
    REPO / "docs/campaigns/12-05-26/scu-2026-12/lanes/M-native-candidate-path/CAMPAIGN_SOURCE.yaml"
)
DELETED = "config/projections/facts-v10.candidate.yaml"
_PINNED_DIFF = re.compile(r"\bgit diff\b.*(?:--exit-code|--quiet).*\b(?P<sha>[0-9a-f]{40})\b")


def test_every_written_path_is_bound_to_the_verified_output() -> None:
    document = yaml.safe_load(SOURCE.read_text(encoding="utf-8"))
    revisions = {
        str(target.get("expected_revision") or "")
        for target in document.get("targets") or []
        if target.get("expected_revision")
    }
    assert len(revisions) == 1, revisions
    revision = revisions.pop()
    (task,) = document["tasks"]
    binding = []
    for validation in task["validation"]:
        if validation.get("method") != "command":
            continue
        command = " ".join(str(validation["command_or_inspection"]).split())
        pinned = _PINNED_DIFF.search(command)
        if pinned is not None and pinned.group("sha") != revision:
            binding.append(command.split())
    written = [path for path in task["paths"] if path != DELETED]
    unbound = [path for path in written if not any(path in words for words in binding)]
    assert written, task["paths"]
    assert not unbound, f"these written paths are not bound byte-for-byte: {unbound}"
