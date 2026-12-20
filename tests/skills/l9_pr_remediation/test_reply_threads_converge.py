"""reply_threads under --converge closes every thread (CANONICAL_LAW §6.2.24, ADR-0060).

The 2026-12-18 l9-ci-core run left 17 threads open: decision threads were skipped by
the resolve phase and blocked fixes were replied ``deferred``. Under ``--converge`` the
remediator takes the decision itself (``decided``, naming it), every replied thread is
resolved, and a ``deferred`` reply is refused before anything is posted. Outside
Converge the old behaviour holds (pinned by test_reply_threads_cited_commits.py).
`_run_gh` is the only thing faked: it records what would have been posted.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / "skills" / "l9-pr-remediation" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import reply_threads  # noqa: E402

ENV = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.invalid",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.invalid",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_NOSYSTEM": "1",
}


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, check=True, env={**os.environ, **ENV}
    )


@pytest.fixture()
def checkout(tmp_path: Path) -> Path:
    origin = tmp_path / "origin.git"
    work = tmp_path / "work"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(work)], check=True)
    _git(work, "remote", "add", "origin", str(origin))
    (work / "a.txt").write_text("a\n", encoding="utf-8")
    _git(work, "add", "a.txt")
    _git(work, "commit", "-q", "-m", "a")
    _git(work, "push", "-q", "origin", "main")
    return work


@pytest.fixture()
def posted(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    seen: list[str] = []

    def fake(argv: list[str], *, input_text: str | None = None) -> str:
        joined = " ".join(argv)
        seen.append(joined)
        if "/resolve" in joined:
            return json.dumps({"resolved": True})
        if "ccr/review_threads" in joined:
            return json.dumps(
                [
                    {"comment_ids": [101], "resolved": True},
                    {"comment_ids": [102], "resolved": True},
                ]
            )
        if joined.rstrip().endswith("/comments") or "/comments --paginate" in joined:
            return json.dumps([{"id": 101, "node_id": "C_1"}, {"id": 102, "node_id": "C_2"}])
        if "/pulls/" in joined:
            return json.dumps({"number": 7, "head": {"sha": "a" * 40}})
        return "{}"

    monkeypatch.setattr(reply_threads, "_run_gh", fake)
    monkeypatch.setenv("GH_GRAPHQL_UNSUPPORTED", "1")
    return seen


def _ledger(tmp_path: Path, *threads: dict[str, Any]) -> Path:
    path = tmp_path / "threads.json"
    rows = [
        {"comment_id": 101 + index, "inspected": True, "path": "a.py", **thread}
        for index, thread in enumerate(threads)
    ]
    path.write_text(
        json.dumps(
            {
                "cycle": 1,
                "commit": "none",
                "local_verify": "pass",
                "prs": [{"number": 7, "threads": rows}],
            }
        ),
        encoding="utf-8",
    )
    return path


def _run(path: Path, repo_path: Path, *extra: str) -> int:
    return reply_threads.main(
        [
            "--repo",
            "o/r",
            "--input",
            str(path),
            "--repo-path",
            str(repo_path),
            "--no-summary",
            *extra,
        ]
    )


def _human(disposition: str, **fields: Any) -> dict[str, Any]:
    return {
        "disposition": disposition,
        "body": f"**{disposition.title()}**",
        "ownership": "HUMAN",
        "human_decision": True,
        **fields,
    }


def test_converge_refuses_a_deferred_thread_before_any_post(
    tmp_path: Path, checkout: Path, posted: list[str]
) -> None:
    path = _ledger(tmp_path, _human("deferred"))
    with pytest.raises(SystemExit) as exc:
        _run(path, checkout, "--converge")
    assert exc.value.code == 1
    assert posted == []


def test_converge_replies_to_and_resolves_every_thread_a_decision_included(
    tmp_path: Path, checkout: Path, posted: list[str]
) -> None:
    path = _ledger(
        tmp_path,
        _human("decided", decision="drop the preset nothing runs (AGENTS.md section 26)"),
        {"disposition": "disagreed", "body": "**Disagree** — false positive"},
    )
    assert _run(path, checkout, "--converge") == 0
    assert sum("/replies" in call for call in posted) == 2
    assert sum("/resolve" in call for call in posted) == 2


def _bare_run(path: Path, repo_path: Path, *extra: str) -> int:
    """No --no-summary: the 6.2.0 default must itself post nothing but replies."""
    return reply_threads.main(
        ["--repo", "o/r", "--input", str(path), "--repo-path", str(repo_path), *extra]
    )


def test_converge_posts_no_issue_comment_by_default(
    tmp_path: Path, checkout: Path, posted: list[str]
) -> None:
    """Thread replies and resolutions are a Converge lane's only GitHub output."""
    path = _ledger(
        tmp_path,
        _human("decided", decision="keep the bounded run until the queue is credited"),
        {"disposition": "acknowledged", "body": "**Acknowledged**"},
    )
    assert _bare_run(path, checkout, "--converge") == 0
    assert sum("/replies" in call for call in posted) == 2
    assert sum("/resolve" in call for call in posted) == 2
    assert not any("/issues/" in call for call in posted)


def test_default_run_outside_converge_posts_no_summary(
    tmp_path: Path, checkout: Path, posted: list[str]
) -> None:
    path = _ledger(tmp_path, {"disposition": "acknowledged", "body": "**Acknowledged**"})
    assert _bare_run(path, checkout) == 0
    assert not any("/issues/" in call for call in posted)


@pytest.mark.parametrize("flag", ["--with-summary", "--summary-only"])
def test_converge_refuses_a_summary_before_any_post(
    tmp_path: Path, checkout: Path, posted: list[str], flag: str
) -> None:
    path = _ledger(tmp_path, {"disposition": "acknowledged", "body": "**Acknowledged**"})
    with pytest.raises(SystemExit) as exc:
        _bare_run(path, checkout, "--converge", flag)
    assert exc.value.code == 1
    assert posted == []


def test_an_operator_summary_outside_converge_is_one_issue_comment(
    tmp_path: Path, checkout: Path, posted: list[str]
) -> None:
    path = _ledger(tmp_path, {"disposition": "acknowledged", "body": "**Acknowledged**"})
    assert _bare_run(path, checkout, "--with-summary") == 0
    assert sum("/issues/7/comments" in call for call in posted) == 1


def test_a_decided_thread_must_name_its_decision(
    tmp_path: Path, checkout: Path, posted: list[str]
) -> None:
    with pytest.raises(SystemExit) as exc:
        _run(_ledger(tmp_path, _human("decided")), checkout, "--converge")
    assert exc.value.code == 1
    assert posted == []


def test_converge_does_not_close_a_decision_thread_as_merely_fixed(
    tmp_path: Path, checkout: Path, posted: list[str]
) -> None:
    with pytest.raises(SystemExit) as exc:
        _run(_ledger(tmp_path, _human("acknowledged")), checkout, "--converge")
    assert exc.value.code == 1
    assert posted == []


def test_ci_skip_markers_are_made_inert() -> None:
    import protocol

    text = "fix: quote '[skip ci]' and [CI SKIP], [no ci], [skip actions], ***NO_CI***"
    defused = protocol.defuse_ci_skip(text)
    assert protocol.CI_SKIP_MARKERS.search(defused) is None
    assert "(skip ci)" in defused and "(CI SKIP)" in defused
    assert protocol.defuse_ci_skip("plain message") == "plain message"


def test_workflows_are_patchable_and_the_secret_plane_is_not() -> None:
    import protocol

    for path in (".github/workflows/org-ci.yml", ".github/actions/x/run.py", "tools/a.py"):
        assert protocol.may_patch(path), path
    for path in ("ops/secrets/token.yaml", ".env.local", "id.pem", ".github/CODEOWNERS", None):
        assert not protocol.may_patch(path), path
    # The edit axis still names the kind of file; it no longer decides patchability.
    assert protocol.edit_axis(".github/workflows/org-ci.yml") == "CI_PIPELINE"
