"""Auditor test (scu-2026-12 lane M, PR #1566): the evidence correction refuses a kept stale sentence.

The task must replace "No deployment of 3.4.x exists." in REMAINING_PRODUCTION_PROOF.md.
Its validations bind the corrected lines exactly, but only by presence: a worker that
adds the new sentence and keeps the old one leaves the document contradicting itself
and still passes. The source's own shell validations must refuse that output, and
must still accept the intended correction.
"""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[3]
SOURCE = (
    REPO
    / "docs/campaigns/12-05-26/scu-2026-12/lanes/M-evidence-correction/CAMPAIGN_SOURCE.yaml"
)
RECEIPT = "docs/receipts/l9-memory-release-3.4.5.md"
PROOF = "docs/REMAINING_PRODUCTION_PROOF.md"
OLD = "No deployment of 3.4.x exists."
NEW = (
    "3.4.5 was deployed to production by l9-deploy run 47231333997 on 2026-12-04 "
    "(CI evidence, not observed); it is deployed, not service-admitted."
)
BULLET = (
    "- Evidence correction (2026-12-06, CI evidence, not observed): l9-deploy Deploy "
    "Dispatch run 47231333997 deployed 3.4.5 (source "
    "e2784039bdd65c998af249dea46c3f91cd7ee08f, image "
    "ghcr.io/quantum-l9/l9-graphiti-memory@sha256:"
    "fa2124e4d63ad3ba14c50022269c536c2c259e2dd3d51b609392149ecd9e2daf, deployment "
    "request 84317e37-a3b3-43b4-89b7-ae1b8179a5ff) to production on 2026-12-04T00:09Z "
    "after a protected production approval. Deployment is not service admission: the "
    "running service is deployed but not service-admitted."
)


def _shell_validations() -> list[str]:
    document = yaml.safe_load(SOURCE.read_text(encoding="utf-8"))
    (task,) = document["tasks"]
    commands = [
        " ".join(str(v["command_or_inspection"]).split())
        for v in task["validation"]
        if v.get("method") == "command"
    ]
    return [c for c in commands if "pytest" not in c.split()]


def _results(scope_sentence: str) -> list[int]:
    with tempfile.TemporaryDirectory() as raw:
        root = Path(raw)
        (root / "docs/receipts").mkdir(parents=True)
        (root / RECEIPT).write_text(
            "## What this record does not claim\n\n"
            "- The hosted service still runs 3.0.0.\n" + BULLET + "\n",
            encoding="utf-8",
        )
        (root / PROOF).write_text(
            "## 3.4.5 classification (2026-12-03)\n\n**Scope.** " + scope_sentence + "\n",
            encoding="utf-8",
        )
        return [
            subprocess.run(["bash", "-c", command], cwd=root, check=False).returncode
            for command in _shell_validations()
        ]


def test_the_intended_correction_passes_every_shell_validation() -> None:
    results = _results(NEW)
    assert results, "the source declares no shell validation"
    assert all(code == 0 for code in results), results


def test_keeping_the_stale_sentence_is_refused() -> None:
    results = _results(OLD + " " + NEW)
    assert any(code != 0 for code in results), (
        "every validation passes while REMAINING_PRODUCTION_PROOF.md still says "
        f"{OLD!r}: the replacement is not enforced"
    )
