"""#1616: ``make pr`` enforces the CANONICAL_LAW §6.2.10 item 2 / ADR-0052 PR footprint.

A raw ``git push`` to an open PR's branch that adds files outside the PR was refused
(``first_publication_gate._scope_expanding_files``), but ``make pr``
(``open_pr_after_gate.sh _push_with_bounded_recover``) pushed the same update unchecked:
the only call there was A3b's auditor-only contribution check, a no-op for every other
session. Both transports now apply one decision, ``open_pr_update_decision``; the
publisher reaches it through the ``footprint`` CLI before every push attempt.

Witnesses:
* an open-PR update that adds a new file is refused, by the decision and by ``make pr``'s
  push site end to end (nothing reaches the remote);
* an in-footprint update passes, by both;
* a first publication (no open PR) is not judged;
* the raw-push verdict and the publisher read the same decision, with the same reason.
"""

from __future__ import annotations

import json
import os
import re
import stat
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
AUTONOMY = ROOT / "ops" / "autonomy"
if str(AUTONOMY) not in sys.path:
    sys.path.insert(0, str(AUTONOMY))

import first_publication_gate as fpg  # noqa: E402

SCRIPT = ROOT / "ops" / "scripts" / "open_pr_after_gate.sh"
BRANCH = "agent/x/lane"
PR_FILES = {"src/pr_file.py"}


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True
    ).stdout.strip()


@pytest.fixture
def clone(tmp_path: Path) -> Path:
    """A clone whose branch is an open PR touching only ``src/pr_file.py``."""
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    work = tmp_path / "ws"
    subprocess.run(["git", "clone", "-q", str(origin), str(work)], check=True, capture_output=True)
    _git(work, "config", "user.email", "t@example.com")
    _git(work, "config", "user.name", "t")
    (work / "base.txt").write_text("base\n", encoding="utf-8")
    _git(work, "add", "base.txt")
    _git(work, "commit", "-q", "-m", "base")
    _git(work, "push", "-q", "origin", "main")
    _git(work, "checkout", "-q", "-b", BRANCH)
    (work / "src").mkdir()
    (work / "src" / "pr_file.py").write_text("X = 1\n", encoding="utf-8")
    _git(work, "add", "src/pr_file.py")
    _git(work, "commit", "-q", "-m", "the PR")
    _git(work, "push", "-q", "origin", BRANCH)
    return work


def _commit(work: Path, rel: str, text: str) -> None:
    path = work / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    _git(work, "add", rel)
    _git(work, "commit", "-q", "-m", f"update {rel}")


def _in_footprint(work: Path) -> None:
    _commit(work, "src/pr_file.py", "X = 2\n")


def _adds_new_file(work: Path) -> None:
    _commit(work, "src/new_module.py", "Y = 1\n")


@pytest.fixture
def pr_open(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(fpg, "_open_pr_files", lambda root, branch, remote="origin": PR_FILES)
    monkeypatch.setattr(fpg, "holds_assignment_receipt", lambda: False)


# --- the decision -------------------------------------------------------------------------


def test_an_open_pr_update_adding_a_new_file_is_refused(clone: Path, pr_open: None) -> None:
    _adds_new_file(clone)
    decision = fpg.open_pr_update_decision(clone, BRANCH)
    assert decision["allowed"] is False
    assert decision["kind"] == "scope_expansion"
    assert decision["expanded"] == ["src/new_module.py"]
    assert "PR_STACK=auto PR_REMEDIATE=0 make pr" in decision["reason"]


def test_an_in_footprint_update_passes(clone: Path, pr_open: None) -> None:
    _in_footprint(clone)
    assert fpg.open_pr_update_decision(clone, BRANCH) == {
        "allowed": True,
        "kind": "in_footprint",
        "expanded": [],
    }


def test_an_unreadable_footprint_is_refused(clone: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(fpg, "_open_pr_files", lambda root, branch, remote="origin": None)
    _in_footprint(clone)
    decision = fpg.open_pr_update_decision(clone, BRANCH)
    assert decision["allowed"] is False and decision["kind"] == "undeterminable"


def test_an_auditor_receipt_holder_is_judged_by_the_contribution_decision(
    clone: Path, pr_open: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(fpg, "holds_assignment_receipt", lambda: True)
    seen: list[tuple[str, str]] = []

    def admission(root: Path, branch: str, remote: str = "origin") -> dict:
        seen.append((branch, remote))
        return {"admitted": True, "reasons": [], "pr": "o/r#12"}

    monkeypatch.setattr(fpg, "contribution_admission", admission)
    _adds_new_file(clone)
    decision = fpg.open_pr_update_decision(clone, BRANCH)
    assert decision["allowed"] is True and decision["kind"] == "auditor_contribution"
    assert seen == [(BRANCH, "origin")]


def test_the_raw_push_verdict_reads_the_same_decision(
    clone: Path, pr_open: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One implementation: the raw-push refusal is the decision's own reason."""
    monkeypatch.setattr(fpg, "_open_pr", lambda root, branch, remote: True)
    _adds_new_file(clone)
    verdict = fpg.first_publication_verdict(f"git push origin {BRANCH}", root=clone)
    decision = fpg.open_pr_update_decision(clone, BRANCH, label=BRANCH)
    assert verdict is not None
    assert decision["reason"] in verdict


@pytest.mark.parametrize(("change", "code"), [(_in_footprint, 0), (_adds_new_file, 1)])
def test_the_footprint_cli_exit_code(
    clone: Path, pr_open: None, capsys: pytest.CaptureFixture[str], change: object, code: int
) -> None:
    change(clone)  # type: ignore[operator]
    assert fpg.main(["footprint", "--root", str(clone), "--branch", BRANCH]) == code
    assert json.loads(capsys.readouterr().out)["allowed"] is (code == 0)


# --- make pr's push site, end to end ------------------------------------------------------

GH_STUB = """#!/bin/sh
# `gh pr view <branch> --json files` for the open PR; every other call fails.
if [ "$1" = "pr" ] && [ "$2" = "view" ]; then
  printf '%s\\n' '{"files": [{"path": "src/pr_file.py"}]}'
  exit 0
fi
exit 1
"""


def _functions() -> str:
    text = SCRIPT.read_text(encoding="utf-8")
    blocks = re.findall(r"^[A-Za-z_][A-Za-z0-9_]*\(\) \{\n.*?^\}\n", text, re.M | re.S)
    assert any(b.startswith("_push_with_bounded_recover()") for b in blocks)
    return "".join(blocks)


def _publish(tmp_path: Path, work: Path, *, pr_number: str = "12") -> dict:
    origin = tmp_path / "origin.git"
    counter = tmp_path / "pushes.txt"
    hook = origin / "hooks" / "pre-receive"
    hook.write_text(f"#!/bin/sh\necho push >> '{counter}'\nexit 0\n", encoding="utf-8")
    hook.chmod(hook.stat().st_mode | stat.S_IXUSR)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "gh").write_text(GH_STUB, encoding="utf-8")
    (bin_dir / "gh").chmod(0o755)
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
            # The real decision, from this checkout: SCRIPT_DIR/../autonomy.
            f'WS="{work}"; GOV_ROOT="{ROOT}"; SCRIPT_DIR="{ROOT / "ops" / "scripts"}"',
            f'branch="{BRANCH}"; BASE_REF=main; owner=o; name=r; repo=o/r',
            f'pr_number="{pr_number}"; pr_url="{"https://x/pull/12" if pr_number else ""}"',
            "_push_with_bounded_recover",
        ]
    )
    env = {
        **os.environ,
        "PATH": f"{bin_dir}:{Path(sys.executable).parent}:{os.environ.get('PATH', '')}",
        "L9_MERGE_QUEUE_FILE": str(queue_file),
    }
    proc = subprocess.run(
        ["bash", "-c", script],
        cwd=work,
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    return {
        "rc": proc.returncode,
        "out": proc.stdout + proc.stderr,
        "pushes": len(counter.read_text().splitlines()) if counter.exists() else 0,
    }


def test_make_pr_refuses_an_open_pr_update_that_adds_a_new_file(
    tmp_path: Path, clone: Path
) -> None:
    _adds_new_file(clone)
    result = _publish(tmp_path, clone)
    assert result["rc"] != 0, result["out"]
    assert result["pushes"] == 0, result["out"]
    assert "footprint check; nothing pushed" in result["out"]
    assert "src/new_module.py" in result["out"]
    assert "Run: PR_STACK=auto PR_REMEDIATE=0 make pr" in result["out"]


def test_make_pr_pushes_an_in_footprint_update(tmp_path: Path, clone: Path) -> None:
    _in_footprint(clone)
    result = _publish(tmp_path, clone)
    assert result["rc"] == 0, result["out"]
    assert result["pushes"] == 1, result["out"]
    assert "update to PR #12 admitted" in result["out"]


def test_make_pr_first_publication_is_unchanged(tmp_path: Path, clone: Path) -> None:
    """No open PR number: a first publication, never judged by the footprint."""
    _adds_new_file(clone)
    result = _publish(tmp_path, clone, pr_number="")
    assert result["rc"] == 0, result["out"]
    assert result["pushes"] == 1, result["out"]
    assert "footprint" not in result["out"]
