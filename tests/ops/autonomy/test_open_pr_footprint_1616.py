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
import open_pr_probe  # noqa: E402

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


# --- an unreadable footprint whose PR has merged or closed is named, not "undeterminable" --


def _pr_state(monkeypatch: pytest.MonkeyPatch, answer: object) -> list[tuple[str, str]]:
    """Pin ``open_pr_probe.pr_state_for_branch``; returns the (branch, remote) calls seen."""
    seen: list[tuple[str, str]] = []

    def state(root: Path, branch: str, *, remote: str = "origin") -> object:
        seen.append((branch, remote))
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(open_pr_probe, "pr_state_for_branch", state)
    return seen


def _unreadable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(fpg, "_open_pr_files", lambda root, branch, remote="origin": None)
    monkeypatch.setattr(fpg, "holds_assignment_receipt", lambda: False)


MERGED = {
    "number": 2207,
    "state": "merged",
    "merged_at": "2026-12-17T21:04:11Z",
    "merged_by": "founder",
    "closed_at": "2026-12-17T21:04:11Z",
}
CLOSED = {
    "number": 2207,
    "state": "closed",
    "merged_at": "",
    "merged_by": "",
    "closed_at": "2026-12-17T20:00:00Z",
}


def test_an_unreadable_footprint_of_a_merged_pr_reports_merged(
    clone: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _unreadable(monkeypatch)
    seen = _pr_state(monkeypatch, dict(MERGED))
    _in_footprint(clone)
    decision = fpg.open_pr_update_decision(clone, BRANCH)
    assert decision["allowed"] is False
    assert decision["kind"] == "merged"
    assert decision["pr"] == 2207
    assert decision["reason"].startswith(
        "stop: PR #2207 merged at 2026-12-17T21:04:11Z by founder; its branch is gone"
    )
    assert "undeterminable" not in decision["reason"]
    assert seen == [(BRANCH, "origin")], "one lookup, for the pushed branch"


def test_a_merged_pr_with_no_recorded_merger_still_reports_merged(
    clone: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _unreadable(monkeypatch)
    _pr_state(monkeypatch, {**MERGED, "merged_by": ""})
    decision = fpg.open_pr_update_decision(clone, BRANCH)
    assert decision["kind"] == "merged"
    assert decision["reason"].startswith(
        "stop: PR #2207 merged at 2026-12-17T21:04:11Z; its branch is gone"
    )


def test_an_unreadable_footprint_of_a_closed_pr_reports_closed(
    clone: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _unreadable(monkeypatch)
    _pr_state(monkeypatch, dict(CLOSED))
    decision = fpg.open_pr_update_decision(clone, BRANCH)
    assert decision["allowed"] is False
    assert decision["kind"] == "closed"
    assert decision["reason"].startswith("stop: PR #2207 was closed at 2026-12-17T20:00:00Z")
    assert "without merging" in decision["reason"]


@pytest.mark.parametrize(
    "answer",
    [
        None,
        {"number": 2207, "state": "open", "merged_at": "", "merged_by": "", "closed_at": ""},
        RuntimeError("gh exploded"),
    ],
    ids=["state-unreadable", "still-open", "probe-fault"],
)
def test_an_unreadable_footprint_stays_undeterminable_when_the_pr_is_not_shown_spent(
    clone: Path, monkeypatch: pytest.MonkeyPatch, answer: object
) -> None:
    _unreadable(monkeypatch)
    _pr_state(monkeypatch, answer)
    _in_footprint(clone)
    decision = fpg.open_pr_update_decision(clone, BRANCH)
    assert decision["allowed"] is False and decision["kind"] == "undeterminable"
    assert "(E6)" in decision["reason"]


def test_a_readable_footprint_never_asks_for_the_pr_state(
    clone: Path, pr_open: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = _pr_state(monkeypatch, dict(MERGED))
    _in_footprint(clone)
    assert fpg.open_pr_update_decision(clone, BRANCH)["kind"] == "in_footprint"
    _adds_new_file(clone)
    assert fpg.open_pr_update_decision(clone, BRANCH)["kind"] == "scope_expansion"
    assert seen == []


def test_the_raw_push_verdict_carries_the_merged_stop(
    clone: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _unreadable(monkeypatch)
    _pr_state(monkeypatch, dict(MERGED))
    monkeypatch.setattr(fpg, "_open_pr", lambda root, branch, remote: True)
    verdict = fpg.first_publication_verdict(f"git push origin {BRANCH}", root=clone)
    assert verdict is not None
    assert "stop: PR #2207 merged at 2026-12-17T21:04:11Z by founder" in verdict
    assert "undeterminable" not in verdict


def test_the_footprint_cli_refuses_a_merged_pr(
    clone: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _unreadable(monkeypatch)
    _pr_state(monkeypatch, dict(MERGED))
    assert fpg.main(["footprint", "--root", str(clone), "--branch", BRANCH]) == 1
    printed = json.loads(capsys.readouterr().out)
    assert printed["allowed"] is False and printed["kind"] == "merged"


# --- the shared lookup: open_pr_probe.pr_state_for_branch ---------------------------------


def _probe(monkeypatch: pytest.MonkeyPatch, answers: dict[str, str | None]) -> list[str]:
    """Pin the probe's ``gh api`` transport by URL suffix; returns the URLs asked."""
    asked: list[str] = []

    def gh(args: list[str], cwd: Path) -> str | None:
        assert args[0] == "api", "REST only"
        asked.append(args[1])
        for suffix, answer in answers.items():
            if args[1].endswith(suffix):
                return answer
        return None

    monkeypatch.setattr(open_pr_probe, "_gh", gh)
    monkeypatch.setattr(open_pr_probe, "repo_slug", lambda root, remote="origin": "o/r")
    return asked


LIST_URL = "repos/o/r/pulls?head=o:feat&state=all&per_page=1"
OPEN_URL = "repos/o/r/pulls?head=o:feat&state=open&per_page=1"


def test_the_lookup_reads_a_merged_pr_and_its_merger(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    row = {"number": 7, "state": "closed", "merged_at": "T1", "closed_at": "T1"}
    asked = _probe(
        monkeypatch,
        {
            LIST_URL: json.dumps([row]),
            "repos/o/r/pulls/7": json.dumps({**row, "merged_by": {"login": "founder"}}),
        },
    )
    assert open_pr_probe.pr_state_for_branch(tmp_path, "feat") == {
        "number": 7,
        "state": "merged",
        "merged_at": "T1",
        "merged_by": "founder",
        "closed_at": "T1",
    }
    assert asked == [LIST_URL, OPEN_URL, "repos/o/r/pulls/7"]


def test_the_lookup_reports_merged_when_the_merger_cannot_be_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    row = {"number": 7, "state": "closed", "merged_at": "T1", "closed_at": "T1"}
    _probe(monkeypatch, {LIST_URL: json.dumps([row])})
    state = open_pr_probe.pr_state_for_branch(tmp_path, "feat")
    assert state is not None
    assert state["state"] == "merged" and state["merged_by"] == ""


def test_the_lookup_reads_an_open_pr_in_one_call(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    row = {"number": 7, "state": "open", "merged_at": None, "closed_at": None}
    asked = _probe(monkeypatch, {LIST_URL: json.dumps([row])})
    state = open_pr_probe.pr_state_for_branch(tmp_path, "feat")
    assert state is not None and state["state"] == "open"
    assert state["merged_at"] == "" and state["merged_by"] == ""
    assert asked == [LIST_URL]


def test_the_lookup_reads_a_closed_pr(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    row = {"number": 7, "state": "closed", "merged_at": None, "closed_at": "T2"}
    asked = _probe(monkeypatch, {LIST_URL: json.dumps([row]), OPEN_URL: "[]"})
    state = open_pr_probe.pr_state_for_branch(tmp_path, "feat")
    assert state is not None and state["state"] == "closed"
    assert state["closed_at"] == "T2" and state["merged_at"] == ""
    assert asked == [LIST_URL, OPEN_URL]


@pytest.mark.parametrize("merged_at", ["T1", None])
def test_a_spent_newest_pr_beside_a_still_open_one_is_not_reported_spent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, merged_at: str | None
) -> None:
    """Two PRs from one branch: the newest landed, an older one is open. Not spent."""
    row = {"number": 9, "state": "closed", "merged_at": merged_at, "closed_at": "T1"}
    _probe(
        monkeypatch,
        {
            LIST_URL: json.dumps([row]),
            OPEN_URL: json.dumps([{"number": 7, "state": "open"}]),
        },
    )
    assert open_pr_probe.pr_state_for_branch(tmp_path, "feat") is None


@pytest.mark.parametrize(
    "answer",
    [
        None,
        "not json",
        "{}",
        "[]",
        '["x"]',
        '[{"number": "7", "state": "closed"}]',
        '[{"number": 7, "state": "draft"}]',
    ],
)
def test_the_lookup_is_none_when_github_does_not_answer_usably(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, answer: str | None
) -> None:
    _probe(monkeypatch, {LIST_URL: answer})
    assert open_pr_probe.pr_state_for_branch(tmp_path, "feat") is None


def test_the_lookup_is_none_without_a_branch_or_a_github_remote(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked = _probe(monkeypatch, {})
    assert open_pr_probe.pr_state_for_branch(tmp_path, "") is None
    assert open_pr_probe.pr_state_for_branch(tmp_path, "HEAD") is None
    monkeypatch.setattr(open_pr_probe, "repo_slug", lambda root, remote="origin": None)
    assert open_pr_probe.pr_state_for_branch(tmp_path, "feat") is None
    assert asked == []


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


def _publish(
    tmp_path: Path, work: Path, *, pr_number: str = "12", script_dir: Path | None = None
) -> dict:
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
    scripts = script_dir or ROOT / "ops" / "scripts"
    script = "\n".join(
        [
            "set -u",
            _functions(),
            'fetch_origin_branch() { git -C "$1" fetch -q origin '
            '"+refs/heads/$2:refs/remotes/origin/$2"; }',
            "_reattest_recovered_head() { return 0; }",
            "_prove_template() { return 0; }",
            # The real decision, from this checkout: SCRIPT_DIR/../autonomy.
            f'WS="{work}"; GOV_ROOT="{ROOT}"; SCRIPT_DIR="{scripts}"',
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


# --- make pr re-reads the PR's state before every push attempt ----------------------------

OPEN = {"number": 12, "state": "open", "merged_at": "", "merged_by": "", "closed_at": ""}
PR12_MERGED = {**MERGED, "number": 12}
PR12_CLOSED = {**CLOSED, "number": 12}


def _gate_with_pr_states(tmp_path: Path, states: list[dict]) -> Path:
    """A scripts directory whose ``../autonomy/first_publication_gate.py`` is the real
    gate with only GitHub's answer about the PR's state pinned: ``states`` in turn, the
    last one repeating. These clones have a local origin, so the real lookup has no
    repository to ask. Every decision is the real one."""
    fake = tmp_path / "gov-ops"
    (fake / "scripts").mkdir(parents=True)
    (fake / "autonomy").mkdir()
    (tmp_path / "pr-states.json").write_text(json.dumps(states), encoding="utf-8")
    (fake / "autonomy" / "first_publication_gate.py").write_text(
        "\n".join(
            [
                "import importlib.util",
                "import json",
                "import sys",
                "from pathlib import Path",
                f"AUTONOMY = Path({str(AUTONOMY)!r})",
                f"STATES = Path({str(tmp_path / 'pr-states.json')!r})",
                f"CALLS = Path({str(tmp_path / 'pr-state-calls')!r})",
                "sys.path.insert(0, str(AUTONOMY))",
                "import open_pr_probe",
                "",
                "",
                "def state(root, branch, *, remote='origin'):",
                "    with CALLS.open('a', encoding='utf-8') as handle:",
                "        handle.write(branch + '\\n')",
                "    states = json.loads(STATES.read_text(encoding='utf-8'))",
                "    seen = len(CALLS.read_text(encoding='utf-8').splitlines())",
                "    return states[min(seen, len(states)) - 1]",
                "",
                "",
                "open_pr_probe.pr_state_for_branch = state",
                "spec = importlib.util.spec_from_file_location(",
                "    'first_publication_gate', AUTONOMY / 'first_publication_gate.py'",
                ")",
                "real = importlib.util.module_from_spec(spec)",
                "sys.modules['first_publication_gate'] = real",
                "spec.loader.exec_module(real)",
                "sys.exit(real.main())",
                "",
            ]
        ),
        encoding="utf-8",
    )
    return fake / "scripts"


def _state_calls(tmp_path: Path) -> int:
    count = tmp_path / "pr-state-calls"
    return len(count.read_text().splitlines()) if count.exists() else 0


def test_make_pr_refuses_to_push_onto_a_pr_that_merged(tmp_path: Path, clone: Path) -> None:
    """The branch and the PR's files still read cleanly; the merge alone stops the push."""
    _in_footprint(clone)
    result = _publish(tmp_path, clone, script_dir=_gate_with_pr_states(tmp_path, [PR12_MERGED]))
    assert result["rc"] != 0, result["out"]
    assert result["pushes"] == 0, result["out"]
    assert "stop: PR #12 merged at 2026-12-17T21:04:11Z by founder" in result["out"]
    assert f"Run: git switch -c {BRANCH}-followup" in result["out"]
    assert "PR_STACK=auto" not in result["out"], "a stacked child is not the remedy"


def test_make_pr_refuses_to_push_onto_a_pr_that_closed(tmp_path: Path, clone: Path) -> None:
    _in_footprint(clone)
    result = _publish(tmp_path, clone, script_dir=_gate_with_pr_states(tmp_path, [PR12_CLOSED]))
    assert result["rc"] != 0, result["out"]
    assert result["pushes"] == 0, result["out"]
    assert "stop: PR #12 was closed at 2026-12-17T20:00:00Z without merging" in result["out"]
    assert "Re-run make pr" in result["out"]
    assert "PR_STACK=auto" not in result["out"]


def test_make_pr_still_pushes_when_the_pr_state_reads_open(tmp_path: Path, clone: Path) -> None:
    _in_footprint(clone)
    result = _publish(tmp_path, clone, script_dir=_gate_with_pr_states(tmp_path, [OPEN]))
    assert result["rc"] == 0, result["out"]
    assert result["pushes"] == 1, result["out"]
    assert _state_calls(tmp_path) == 1


def test_make_pr_rereads_the_pr_state_on_the_retry_attempt(tmp_path: Path, clone: Path) -> None:
    """The PR is open at the first attempt and merges before the retry: the retry stops."""
    other = tmp_path / "other"
    subprocess.run(
        ["git", "clone", "-q", "-b", BRANCH, str(tmp_path / "origin.git"), str(other)],
        check=True,
        capture_output=True,
    )
    _git(other, "config", "user.email", "o@example.com")
    _git(other, "config", "user.name", "o")
    _commit(other, "src/concurrent.py", "Z = 1\n")
    _git(other, "push", "-q", "origin", BRANCH)
    remote_tip = _git(other, "rev-parse", "HEAD")
    _in_footprint(clone)
    result = _publish(
        tmp_path, clone, script_dir=_gate_with_pr_states(tmp_path, [OPEN, PR12_MERGED])
    )
    assert result["rc"] != 0, result["out"]
    assert "push rejected" in result["out"], result["out"]
    assert "stop: PR #12 merged at 2026-12-17T21:04:11Z by founder" in result["out"]
    assert _state_calls(tmp_path) == 2, "one read per attempt"
    assert _git(tmp_path / "origin.git", "rev-parse", f"refs/heads/{BRANCH}") == remote_tip


def test_the_decision_rechecks_the_state_only_when_asked(
    clone: Path, pr_open: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The raw-push plane reads the state only for an unreadable footprint; the publisher
    asks first, every time."""
    seen = _pr_state(monkeypatch, dict(MERGED))
    _in_footprint(clone)
    assert fpg.open_pr_update_decision(clone, BRANCH)["kind"] == "in_footprint"
    assert seen == []
    decision = fpg.open_pr_update_decision(clone, BRANCH, recheck_state=True)
    assert decision["allowed"] is False and decision["kind"] == "merged"
    assert seen == [(BRANCH, "origin")]


def test_a_recheck_of_an_unreadable_footprint_reads_the_state_once(
    clone: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _unreadable(monkeypatch)
    seen = _pr_state(monkeypatch, None)
    decision = fpg.open_pr_update_decision(clone, BRANCH, recheck_state=True)
    assert decision["allowed"] is False and decision["kind"] == "undeterminable"
    assert seen == [(BRANCH, "origin")]
