"""Genuine l9-pr-audit evidence for tests whose PASS verdict needs an accepted bundle.

A plain module, imported by name like ``launch_record_fixture``. A cited bundle is accepted only
when the skill's own ``swarm_audit.verify`` re-derives it, so these tests cite bundles the skill
really wrote: ``run`` on a docs-only snapshot, then ``conclude`` with every owed item judged PASS.
Nothing stubs the verifier. The canonical Bind stays pending in them (no authority checkout), which
the verdict reports and which does not block (operator CIR-D1 A).
"""

from __future__ import annotations

import argparse
import functools
import importlib.util
import json
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

import pytest

SWARM = Path(__file__).resolve().parents[3] / "skills/l9-pr-audit/scripts/swarm_audit.py"
COMMIT = "9" * 40
_PATH = re.compile(r"evidence/pr-(?P<pr>[0-9]+)/(?P<head>[0-9a-f]{40})/(?P<rel>.+)")


@functools.cache
def skill() -> Any:
    spec = importlib.util.spec_from_file_location("_skill_evidence_swarm_audit", SWARM)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _snapshot(repo: str, pr: int, head: str) -> dict[str, Any]:
    return {
        "repository": repo,
        "pr_number": pr,
        "base_sha": "0" * 40,
        "head_sha": head,
        "intent": {"source_kind": "PR_BODY", "original_pr_prompt_available": False},
        "files": [
            {
                "path": "docs/guide.md",
                "previous_path": None,
                "status": "modified",
                "additions": 1,
                "deletions": 1,
                "patch": "@@ -1,1 +1,1 @@\n-old\n+new\n",
                "base_content": "old\n",
                "head_content": "new\n",
            }
        ],
        "ci_failures": [],
        "review_threads": [],
    }


@functools.cache
def bundle(repo: str, pr: int, head: str) -> dict[str, bytes]:
    """The files of one genuine NO_FINDINGS bundle for ``repo#pr@head``, by relative path."""
    with tempfile.TemporaryDirectory() as scratch:
        tmp = Path(scratch)
        snapshot, judged = tmp / "snapshot.json", tmp / "judgment.json"
        snapshot.write_text(json.dumps(_snapshot(repo, pr, head)))
        doc = skill().run(
            argparse.Namespace(
                out=tmp / "run",
                snapshot=snapshot,
                frozen_set=None,
                combined_proof=None,
                composition_evidence=[],
                base_tree=None,
                head_tree=None,
                law_file=[],
                authority_root=None,
                max_mutations=0,
                test_command=None,
                timeout=60,
                allow_shell=False,
                admitted_subjects=False,
            )
        )
        judged.write_text(
            json.dumps(
                {
                    "schema": "l9.pr-audit.swarm-judgment/v1",
                    "repository": repo,
                    "pr_number": pr,
                    "head_sha": head,
                    "dispositions": [
                        {
                            "item": f"probe:{name}",
                            "disposition": "PASS",
                            "rationale": f"the auditor judged {name} for a docs-only change",
                            "evidence": ["docs/guide.md read by the auditor"],
                        }
                        for name in doc["auditor_judgment_required"]
                    ],
                }
            )
        )
        out = tmp / "judged"
        final = skill().conclude(argparse.Namespace(bundle=tmp / "run", judgment=judged, out=out))
        assert final["conclusion"]["outcome"] == "NO_FINDINGS", final["conclusion"]
        return {
            path.relative_to(out).as_posix(): path.read_bytes()
            for path in out.rglob("*")
            if path.is_file()
        }


def digest(repo: str, pr: int, head: str) -> str:
    document = json.loads(bundle(repo, pr, head)["swarm-audit.json"])
    return document["evidence_binding"]["digest"]


def line(repo: str, pr: int, head: str) -> str:
    """The ``Audit evidence:`` line that cites that bundle."""
    return (
        f"Audit evidence: {repo}:evidence/pr-{pr}/{head}/swarm-audit.json@{COMMIT} "
        f"sha256:{digest(repo, pr, head)}"
    )


class Origin:
    """Serves the genuine bundles at ``COMMIT``; every other read goes to ``fallback``."""

    def __init__(self, fallback: Any = None) -> None:
        self.fallback = fallback if callable(getattr(fallback, "file_bytes", None)) else None

    def file_bytes(self, repo: str, sha: str, path: str) -> bytes | None:
        match = _PATH.fullmatch(path)
        if sha == COMMIT and match:
            return bundle(repo, int(match["pr"]), match["head"]).get(match["rel"])
        return None if self.fallback is None else self.fallback.file_bytes(repo, sha, path)


def install(monkeypatch: pytest.MonkeyPatch, audit_verdict: Any) -> None:
    """Make those bundles readable. The skill's verifier stays the real one."""
    monkeypatch.setattr(
        audit_verdict,
        "_reader_for",
        lambda client, reader: Origin(reader if reader is not None else client),
    )
