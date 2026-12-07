"""Auditor test (scu-2026-12 lane M, PR #1582): "formatting only" is enforced, not just stated.

The format-drift task says the change must be formatting only: no token, string,
assertion, import or behaviour may change, and no fmt: off/skip marker. Its
validations are ruff check, ruff format --check and pytest, which a formatted but
semantically changed file (or one fenced with ``# fmt: off``) also passes. Every
scoped path must be bound byte-for-byte by one validation, either:

* ``ruff format`` of the file at the declared ``expected_revision``, compared
  (``cmp``/``diff``/``--exit-code``/``--quiet``); or
* ``git diff --exit-code`` / ``--quiet`` against a pinned 40-hex output commit
  other than ``expected_revision`` (the verified formatter output), naming the path.
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[3]
SOURCE = REPO / "docs/campaigns/12-05-26/scu-2026-12/lanes/M-format-drift/CAMPAIGN_SOURCE.yaml"
_COMPARE = re.compile(r"\bcmp\b|\bdiff\b|--exit-code|--quiet")
_PINNED_DIFF = re.compile(r"\bgit diff\b.*(?:--exit-code|--quiet).*\b(?P<sha>[0-9a-f]{40})\b")


def _document() -> dict:
    return yaml.safe_load(SOURCE.read_text(encoding="utf-8"))


def _expected_revision(document: dict) -> str:
    revisions = {
        str(target.get("expected_revision") or "")
        for target in document.get("targets") or []
        if target.get("expected_revision")
    }
    assert len(revisions) == 1, revisions
    return revisions.pop()


def _binds(command: str, revision: str) -> bool:
    if (revision in command or revision[:7] in command) and "ruff format" in command:
        return bool(_COMPARE.search(command))
    pinned = _PINNED_DIFF.search(command)
    return pinned is not None and pinned.group("sha") != revision


def test_every_path_is_bound_byte_for_byte_to_the_formatter_output() -> None:
    document = _document()
    revision = _expected_revision(document)
    (task,) = document["tasks"]
    commands = [
        " ".join(str(v["command_or_inspection"]).split())
        for v in task["validation"]
        if v.get("method") == "command"
    ]
    binding = [c for c in commands if _binds(c, revision)]
    unbound = [path for path in task["paths"] if not any(path in c.split() for c in binding)]
    assert not unbound, f"formatting-only is not enforced for these paths: {unbound}"
