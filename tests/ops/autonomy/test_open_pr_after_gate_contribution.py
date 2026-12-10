"""A3b SPEC §2.3: the publisher asks the contribution decision before every push attempt.

``_push_with_bounded_recover`` (the one push site of ``open_pr_after_gate.sh``, first push and
retry alike) runs against a local bare origin whose pre-receive hook counts pushes, as in
``tests/ops/scripts/test_open_pr_after_gate_queue.py``. The decision CLI is a stand-in at
``$SCRIPT_DIR/../autonomy/first_publication_gate.py`` that records each call and exits with a
chosen code; the decision itself is tested in ``test_auditor_contribution_publication.py``.

Since #1616 the publisher calls the decision's general form, ``footprint`` (CANONICAL_LAW
§6.2.10 item 2 / ADR-0052 for every session; an auditor receipt holder is still judged by
``contribution_admission`` inside it). 0 admits; any other exit, 3 included, refuses with
nothing pushed; a retry is judged again; no open PR number means no decision.
"""

from __future__ import annotations

import json
import os
import re
import stat
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "ops" / "scripts" / "open_pr_after_gate.sh"
BRANCH = "agent/x/lane"
REJECT = "Updates were rejected because the tip of your current branch is behind."


def _functions() -> str:
    text = SCRIPT.read_text(encoding="utf-8")
    blocks = re.findall(r"^[A-Za-z_][A-Za-z0-9_]*\(\) \{\n.*?^\}\n", text, re.M | re.S)
    assert any(b.startswith("_push_with_bounded_recover()") for b in blocks)
    return "".join(blocks)


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True
    ).stdout.strip()


def _run(tmp_path: Path, *, decision_rc: int, pr_number: str = "12", reject: bool = False) -> dict:
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    work = tmp_path / "ws"
    subprocess.run(["git", "clone", "-q", str(origin), str(work)], check=True, capture_output=True)
    _git(work, "config", "user.email", "t@example.com")
    _git(work, "config", "user.name", "t")
    (work / "a.txt").write_text("a\n", encoding="utf-8")
    _git(work, "add", "a.txt")
    _git(work, "commit", "-q", "-m", "base")
    _git(work, "push", "-q", "origin", "main")
    _git(work, "checkout", "-q", "-b", BRANCH)
    (work / "b.txt").write_text("b\n", encoding="utf-8")
    _git(work, "add", "b.txt")
    _git(work, "commit", "-q", "-m", "published")
    _git(work, "push", "-q", "origin", BRANCH)
    (work / "tests").mkdir()
    (work / "tests" / "test_audit.py").write_text("def test_x():\n    assert 0\n", "utf-8")
    _git(work, "add", "tests/test_audit.py")
    _git(work, "commit", "-q", "-m", "audit: criterion")

    counter = tmp_path / "pushes.txt"
    hook = origin / "hooks" / "pre-receive"
    hook.write_text(
        f"#!/bin/sh\necho push >> '{counter}'\n"
        + (f"echo 'error: {REJECT}' >&2\nexit 1\n" if reject else "exit 0\n"),
        encoding="utf-8",
    )
    hook.chmod(hook.stat().st_mode | stat.S_IXUSR)

    gov = tmp_path / "gov"
    (gov / "ops" / "scripts").mkdir(parents=True)
    for rel in ("ops/autonomy", "ops/scripts/lib", "ops/config", "skills", ".venv"):
        if (ROOT / rel).exists():
            (gov / rel).symlink_to(ROOT / rel)
    # SCRIPT_DIR/../autonomy/first_publication_gate.py: the decision stand-in.
    fake = tmp_path / "fake"
    (fake / "scripts").mkdir(parents=True)
    (fake / "autonomy").mkdir()
    calls = tmp_path / "decision-calls.txt"
    (fake / "autonomy" / "first_publication_gate.py").write_text(
        "import json, sys\n"
        f"open({str(calls)!r}, 'a').write(' '.join(sys.argv[1:]) + '\\n')\n"
        f"print(json.dumps({{'admitted': {decision_rc == 0}, 'reasons': ['stand-in']}}))\n"
        f"sys.exit({decision_rc})\n",
        encoding="utf-8",
    )
    queue_file = tmp_path / "merge-queue.json"
    queue_file.write_text(json.dumps({"queues": []}), encoding="utf-8")

    script = "\n".join(
        [
            "set -u",
            _functions(),
            'fetch_origin_branch() { git -C "$1" fetch -q origin '
            '"+refs/heads/$2:refs/remotes/origin/$2"; }',
            "_reattest_recovered_head() { return 0; }",
            "_prove_template() { return 0; }",
            f'WS="{work}"; GOV_ROOT="{gov}"; SCRIPT_DIR="{fake}/scripts"',
            f'branch="{BRANCH}"; BASE_REF=main; owner=o; name=r; repo=o/r',
            f'pr_number="{pr_number}"; pr_url="{"https://x/pull/12" if pr_number else ""}"',
            "_push_with_bounded_recover",
        ]
    )
    env = {**os.environ, "L9_MERGE_QUEUE_FILE": str(queue_file)}
    proc = subprocess.run(
        ["bash", "-c", script],
        cwd=work,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    return {
        "rc": proc.returncode,
        "out": proc.stdout + proc.stderr,
        "pushes": len(counter.read_text().splitlines()) if counter.exists() else 0,
        "calls": calls.read_text().splitlines() if calls.exists() else [],
    }


def test_every_session_asks_the_footprint_decision(tmp_path: Path) -> None:
    """#1616: one call, for every session; no receipt-only shortcut."""
    result = _run(tmp_path, decision_rc=0)
    assert result["rc"] == 0 and result["pushes"] == 1, result["out"]
    assert result["calls"] == [
        f"footprint --root {tmp_path / 'ws'} --branch {BRANCH} --remote origin"
    ]


def test_an_admitted_update_is_pushed(tmp_path: Path) -> None:
    # An in-footprint update, or an admitted auditor contribution: the decision says 0.
    result = _run(tmp_path, decision_rc=0)
    assert result["rc"] == 0 and result["pushes"] == 1, result["out"]
    assert "update to PR #12 admitted" in result["out"]


@pytest.mark.parametrize("decision_rc", [1, 2, 3, 127])
def test_a_refused_or_failed_decision_pushes_nothing(tmp_path: Path, decision_rc: int) -> None:
    # 3 used to mean "no receipt, publish unchanged"; since #1616 it refuses like any other.
    result = _run(tmp_path, decision_rc=decision_rc)
    assert result["rc"] != 0 and result["pushes"] == 0, result["out"]
    assert "footprint check; nothing pushed" in result["out"]


def test_a_retry_after_a_rejected_push_is_judged_again(tmp_path: Path) -> None:
    # The remote moved (non-fast-forward): the recover path fetches and merges, and the
    # decision runs again on the new tree before the second attempt (L9-ADMISSION-001).
    result = _run(tmp_path, decision_rc=0, reject=True)
    assert result["pushes"] == 2, result["out"]
    assert len(result["calls"]) == 2


def test_no_open_pr_number_means_no_decision(tmp_path: Path) -> None:
    result = _run(tmp_path, decision_rc=1, pr_number="")
    assert result["calls"] == [] and result["pushes"] == 1, result["out"]
