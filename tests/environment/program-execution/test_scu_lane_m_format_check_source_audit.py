"""Auditor test (scu-2026-12 lane M, PR #1586): the Repo.mk edit is bound byte-for-byte.

The task adds one ``ruff format --check .`` line and two help-text mentions to
Repo.mk and says "Change nothing else in Repo.mk". Its validations (the new line
exists, the tree is formatted, ``make -n repo-check`` parses) also pass when
another repo-check step is deleted (``mypy``, an assurance validator). Every
written path must be bound by ``git diff --exit-code``/``--quiet`` against a
pinned 40-hex commit that is not the declared ``expected_revision``.
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[3]
SOURCE = REPO / "docs/campaigns/12-05-26/scu-2026-12/lanes/M-format-check/CAMPAIGN_SOURCE.yaml"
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
    unbound = [path for path in task["paths"] if not any(path in words for words in binding)]
    assert task["paths"], task
    assert not unbound, f"these written paths are not bound byte-for-byte: {unbound}"
