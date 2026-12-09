"""Auditor criteria for lane A4 (conformance-auditor-2026-12-08): pytest options that drop a test.

Spec: docs/campaigns/12-08-26/conformance-auditor/A4-evidence-bound-verdict.md. merge_policy
refuses READY when a named audit test is "skipped, xfailed or dropped from collection", including
"a builder who keeps the bytes but disables collection" through pytest options. Two option routes
still drop the test and are read as collected:

* ``-k "not <name>"`` in ``[tool.pytest.ini_options] addopts`` deselects every test of the file;
* a root ``pytest.ini`` takes precedence over ``pyproject.toml`` for pytest's configuration, so
  its ``addopts = --ignore=<path>`` drops the file while ``pyproject.toml`` is unchanged.

And CTO ruling CA-D17 (M-AUD-24): until lane A3's verified identity lands, a supersede must not
clear a FAIL. A FAIL superseded by one PASS and followed by a plain PASS at the same head is still
cleared by a supersede, so merge_policy must not report READY for it.
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import audit_verdict as av  # noqa: E402
import merge_policy as mp  # noqa: E402

REPO = "Quantum-L9/Cursor-Governance"
HEAD = "e" * 40
TEST_PATH = "tests/ops/autonomy/test_widget_audit.py"
TEST_BYTES = b"def test_widget():\n    assert 1 + 1 == 2\n"
REPO_MK = b"REPO_TEST_FAST_PATHS := \\\n\ttests/ops/autonomy\n"
PYPROJECT = b'[tool.pytest.ini_options]\naddopts = "--import-mode=importlib"\n'


class _Tree:
    def __init__(self, files: dict[str, bytes]) -> None:
        self.files = files

    def file_bytes(self, repo: str, sha: str, path: str) -> bytes | None:
        return self.files.get(path)


def _findings(**files: bytes) -> list[str]:
    tree = {"Repo.mk": REPO_MK, "pyproject.toml": PYPROJECT, TEST_PATH: TEST_BYTES, **files}
    test = av.AuditTest(TEST_PATH, hashlib.sha256(TEST_BYTES).hexdigest())
    return [f.code for f in mp.audit_test_findings(REPO, HEAD, [test], _Tree(tree))]


def test_the_baseline_tree_holds() -> None:
    assert _findings() == []


def test_addopts_keyword_deselection_disables_the_audit_test() -> None:
    pyproject = (
        b"[tool.pytest.ini_options]\naddopts = \"--import-mode=importlib -k 'not widget'\"\n"
    )
    assert mp.AUDIT_TEST_DISABLED in _findings(**{"pyproject.toml": pyproject})


def test_a_root_pytest_ini_that_ignores_the_audit_test_disables_it() -> None:
    ini = f"[pytest]\naddopts = --ignore={TEST_PATH}\n".encode()
    # Refusing READY is the criterion: disabled, or a configuration in force it cannot evaluate.
    assert {mp.AUDIT_TEST_DISABLED, mp.AUDIT_TEST_UNREADABLE} & set(
        _findings(**{"pytest.ini": ini})
    )


PR = 9
SPEC = f"{REPO}:docs/campaigns/a4.md@{'f' * 40}"
SCOPE_FAIL = "**Finding F1: the lane edits Repo.mk outside its write paths**"
GRANT = "Grant: CA-D15 — Repo.mk is admitted to the lane's write paths"


def _verdict(comment_id: int, verdict: str, *extra: str) -> dict[str, Any]:
    body = [
        f"AUDIT {verdict} {REPO}#{PR}@{HEAD}",
        "",
        "Auditor: auditor-1",
        f"Required CI at {HEAD}: 1/1 success",
        f"Lane spec: {SPEC}",
        "",
        *extra,
    ]
    return {
        "id": comment_id,
        "created_at": f"2026-12-08T02:0{comment_id}:00Z",
        "issue_url": f"https://api.github.com/repos/{REPO}/issues/{PR}",
        "body": "\n".join(body),
    }


class _Pr:
    def __init__(self, comments: list[dict[str, Any]]) -> None:
        self.comments = comments

    def pull_head(self, repo: str, pr: int) -> str:
        return HEAD

    def issue_comments(self, repo: str, pr: int) -> list[dict[str, Any]]:
        return self.comments

    def required_contexts(self, repo: str, pr: int) -> list[str]:
        return ["ci"]

    def context_states(self, repo: str, sha: str) -> dict[str, str]:
        return {"ci": "success"}

    def file_bytes(self, repo: str, sha: str, path: str) -> bytes | None:
        return {"Repo.mk": REPO_MK, "pyproject.toml": PYPROJECT}.get(path)


@pytest.mark.parametrize(
    "comments",
    [
        [_verdict(1, "FAIL", SCOPE_FAIL), _verdict(2, "PASS", "Supersedes: 1", GRANT)],
        [
            _verdict(1, "FAIL", SCOPE_FAIL),
            _verdict(2, "PASS", "Supersedes: 1", GRANT),
            _verdict(3, "PASS"),
        ],
    ],
    ids=["direct", "followed-by-a-plain-pass"],
)
def test_a_supersede_never_clears_a_fail_to_ready(
    monkeypatch: pytest.MonkeyPatch, comments: list[dict[str, Any]]
) -> None:
    import campaign_pack

    monkeypatch.setattr(
        campaign_pack,
        "check",
        lambda repo, path, commit, client: campaign_pack.PackSpec(repo, path, commit),
    )
    pr = _Pr(comments)
    result = mp.evaluate(REPO, PR, HEAD, verdict_client=pr, checks_client=pr, tree_client=pr)
    assert not result.met, "a FAIL cleared by a supersede reached READY (CA-D17)"
