"""AUTH-AUDITOR: an auditor writes tests and evidence, on every route, and never merges.

Spec: docs/campaigns/12-31-26/autonomy/lanes/AUTH-AUDITOR.md. Every session here is made up
and every repository lives in a temporary folder.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import coding_agent_binding_gate as gate  # noqa: E402
import merge_gate  # noqa: E402
import session_role  # noqa: E402
from git_guardrails import SCRATCH_ROOT_ENV  # noqa: E402
from test_gate_fx_program_feed import GIT_SIDE_EFFECT_WRITES  # noqa: E402

PATCH = "diff --git a/{0} b/{0}\n--- a/{0}\n+++ b/{0}\n@@ -1 +1 @@\n-X = 1\n+X = 2\n"


class Places(NamedTuple):
    """The checkout under audit, and the auditor's own scratchpad with a clone in it."""

    live: Path
    scratch: Path


def _git(repo: Path, *args: str) -> None:
    identity = ("-c", "user.email=a@example.invalid", "-c", "user.name=a")
    subprocess.run(["git", "-C", str(repo), *identity, *args], check=True, capture_output=True)


@pytest.fixture(scope="module")
def places(tmp_path_factory: pytest.TempPathFactory) -> Places:
    """Built once: the gate only judges, so no test changes what is in here."""
    root = tmp_path_factory.mktemp("audit")
    live, scratch = root / "live", root / "scratch"
    for folder in (live / "ops", live / "tests", live / ".l9", scratch):
        folder.mkdir(parents=True)
    _git(live, "init", "-q", "-b", "main")
    (live / "ops" / "x.py").write_text("X = 1\n", encoding="utf-8")
    (live / "tests" / "test_x.py").write_text("X = 1\n", encoding="utf-8")
    (live / ".l9" / "out").symlink_to(live / "ops")
    _git(live, "add", "ops", "tests")
    _git(live, "commit", "-q", "-m", "base")
    (scratch / "product.patch").write_text(PATCH.format("ops/x.py"), encoding="utf-8")
    (scratch / "tests.patch").write_text(PATCH.format("tests/test_x.py"), encoding="utf-8")
    (scratch / "list.txt").write_text("ops/x.py\n", encoding="utf-8")
    _git(scratch, "clone", "-q", str(live), "copy")
    return Places(live, scratch)


def _judge(
    command: str, places: Places, role: str | None = "auditor", cwd: Path | None = None
) -> gate.Decision:
    return gate.evaluate(
        "Bash",
        {"command": command.format(live=places.live, scratch=places.scratch)},
        cwd=cwd or places.live,
        env={SCRATCH_ROOT_ENV[0]: str(places.scratch)},
        session_id="made-up-auditor",
        is_child=lambda _sid: False,
        role_of=lambda _sid: role,
    )


# ---------------------------------------------------------------- product files, every route

PRODUCT_WRITES = {
    "redirection": "echo 'X = 2' > ops/x.py",
    "append": "echo 'Y = 2' >> ops/x.py",
    "heredoc": "cat > ops/new.py <<'EOF'\nX = 2\nEOF",
    "tee": "echo 'X = 2' | tee ops/x.py",
    "cp": "cp {scratch}/product.patch ops/x.py",
    "mv_over": "mv {scratch}/product.patch ops/x.py",
    "mv_away": "mv ops/x.py {scratch}/x.py",
    "rm": "rm -f ops/x.py",
    "sed_in_place": "sed -i 's/1/2/' ops/x.py",
    "git_apply_file": "git apply {scratch}/product.patch",
    "git_apply_stdin": "git apply <<'EOF'\n" + PATCH.format("ops/x.py") + "EOF",
    "git_checkout_path": "git checkout HEAD -- ops/x.py",
    "git_restore_path": "git restore ops/x.py",
    "git_checkout_everything": "git checkout .",
    "git_stash": "git stash",
    "git_dash_c": "git -C {live} restore ops/x.py",
    "git_work_tree": "cd {scratch}/copy && git --work-tree={live} checkout HEAD -- ops/x.py",
    "git_work_tree_exported": (
        "cd {scratch}/copy; export GIT_WORK_TREE={live}; git checkout -q HEAD ops"
    ),
    "python_c": "python3 -c \"open('ops/x.py', 'w').write('X = 2')\"",
    "python_stdin": (
        "python3 - <<'PY'\nfrom pathlib import Path\nPath('ops/x.py').write_text('')\nPY"
    ),
    "perl": "perl -i -pe 's/1/2/' ops/x.py",
    "xargs_rm": "git ls-files ops | xargs rm",
    "xargs_list": "xargs rm < {scratch}/list.txt",
    "bash_dash_c": "bash -c 'echo X > ops/x.py'",
    "bash_piped": "echo 'rm ops/x.py' | bash",
    "after_cd_and": "cd {live} && rm ops/x.py",
    "after_cd_semicolon": "cd {live}; rm ops/x.py",
    "after_two_cds": "cd {scratch}; cd {live}/ops; rm x.py",
    "subshell_cd": "cd {scratch}; (cd {live} && rm ops/x.py)",
    "absolute_from_scratch": "cd {scratch}; echo X > {live}/ops/x.py",
    "variable_target": "cd {scratch}; F={live}/ops/x.py; echo X > $F",
    "captured_target": "cd {scratch}; F=$(ls {live}/ops/x.py); echo X > $F",
    "captured_program": "cd {scratch}; X=$(echo rm); $X {live}/ops/x.py",
    "captured_program_behind_a_wrapper": "cd {scratch}; X=$(echo rm); timeout 5 $X ops/x.py",
    "evaluated_text": 'cd {scratch}; X=$(cat plan.txt); eval "$X"',
    "captured_cd": "cd {scratch}; D=$(echo {live}); cd $D; rm ops/x.py",
    "program_naming_it_from_scratch": (
        "cd {scratch}; python3 - <<'PY'\nimport pathlib\np = pathlib.Path('{live}/ops/x.py')\n"
        "p.write_text('')\nPY"
    ),
    "program_climbing_out": (
        "cd {scratch}; python3 - <<'PY'\nimport pathlib\np = pathlib.Path.cwd().parent\n"
        "(p / 'live' / 'ops' / 'x.py').write_text('')\nPY"
    ),
    "link_under_l9": "echo X > .l9/out/x.py",
    "role_record": "echo '{{}}' > ~/.l9/cto/roles/made-up-auditor.json",
}


@pytest.mark.parametrize("name", sorted(PRODUCT_WRITES))
def test_an_auditor_shell_command_that_writes_a_product_file_is_refused(
    places: Places, name: str
) -> None:
    decision = _judge(PRODUCT_WRITES[name], places)
    assert not decision.allow, name
    assert "auditor" in decision.reason


def test_the_refusal_says_what_to_do_instead(places: Places) -> None:
    reason = _judge("rm ops/x.py", places).reason
    assert "an auditor writes test paths" in reason and "scratchpad" in reason


# ---------------------------------------------------------------- what an auditor needs

ALLOWED = {
    "test_file": "cat > tests/test_new.py <<'EOF'\nassert True\nEOF",
    "test_file_sed": "sed -i 's/1/2/' tests/test_x.py",
    "test_patch": "git apply {scratch}/tests.patch",
    "scratch_note": "cd {scratch}; cat > probe.sh <<'EOF'\nrm -rf ops\nEOF",
    "scratch_variable": "S={scratch}; mkdir -p $S/out; echo a > $S/out/a.txt",
    "scratch_guarded_cd": "cd {scratch}/copy || exit 1; ln -sfn {live}/ops .venv; rm -f a.txt",
    "scratch_home_python": (
        'cd {scratch}/copy || exit 1; P="$HOME/py/bin/python"; ls tests | xargs "$P" -m pytest -q'
    ),
    "clone": "cd {scratch}; git clone -q {live} second; cd copy; git checkout -q --detach HEAD",
    "copy": "cp -r {live} {scratch}/rhcopy",
    "product_change_in_clone": "cd {scratch}/copy; sed -i 's/1/2/' ops/x.py; rm ops/x.py",
    "patch_in_clone": "cd {scratch}/copy && git apply ../product.patch && git checkout -- ops",
    "git_dash_c_clone": "git -C {scratch}/copy reset -q --hard HEAD",
    "merge_rehearsal": (
        "cd {scratch}/copy; A=$(git merge-tree --write-tree HEAD HEAD | head -1); "
        'C=$(git commit-tree $A -p HEAD -m x); git merge -q "$C"'
    ),
    "program_in_clone": (
        "cd {scratch}/copy; python3 - <<'PY'\nimport pathlib\np = pathlib.Path('ops/x.py')\n"
        "p.write_text(p.read_text().replace('1', '2'))\nPY"
    ),
    "verdict_text_naming_paths": (
        "cd {scratch}; python3 - <<'PY'\nimport pathlib\np = pathlib.Path('verdict.md')\n"
        "p.write_text(p.read_text() + 'Run /ff first, see /home/x/ops/x.py for the rule.')\nPY"
    ),
    "l9_note": "echo '{{}}' > .l9/note.json",
    "l9_folder": "mkdir -p .l9/auditor-mode && touch .l9/auditor-mode/a",
    "audit_tools": "python3 skills/l9-pr-audit/scripts/swarm_audit.py verify --bundle {scratch}/b",
    "audit_patch": "python3 ops/autonomy/audit_patch.py export --commit HEAD > {scratch}/p.txt",
    "audit_verdict": "python3 ops/autonomy/audit_verdict.py --repo o/r --pr 7",
    "state_note": "python3 ops/autonomy/session_state.py note --next 'audit #7'",
    "read": "git log -p -3 | head; cat ops/x.py; grep -rn X ops | sort | uniq -c; git diff --stat",
    "fetch": "git fetch -q origin refs/pull/7/head; git update-ref refs/aud/7 FETCH_HEAD",
    "worktree": "git worktree add -q --detach {scratch}/wt HEAD",
    "run_tests": "python3 -m pytest -q tests/test_x.py 2>&1 | tail -3",
    "post_verdict": "gh api repos/o/r/issues/7/comments -F body=@{scratch}/verdict.md",
    "read_loop": (
        'find . -type l | while read l; do t=$(readlink "$l"); case "$t" in *x*) echo "$l";; '
        "esac; done"
    ),
    "commit_tests": "git add -- tests/test_x.py && git commit -q -m 'test(audit): x'",
}


@pytest.mark.parametrize("name", sorted(ALLOWED))
def test_an_auditor_keeps_its_evidence_and_its_tests(places: Places, name: str) -> None:
    decision = _judge(ALLOWED[name], places)
    assert decision.allow, (name, decision.reason)


@pytest.mark.parametrize("name", sorted(GIT_SIDE_EFFECT_WRITES))
def test_a_git_side_effect_is_for_the_auditors_own_clone_only(places: Places, name: str) -> None:
    clone = places.scratch / "copy"
    on_live = _judge(GIT_SIDE_EFFECT_WRITES[name].format(repo=places.live), places)
    assert not on_live.allow, name
    assert "auditor" in on_live.reason
    in_clone = _judge(GIT_SIDE_EFFECT_WRITES[name].format(repo=clone), places, cwd=clone)
    assert in_clone.allow, (name, in_clone.reason)


def test_another_sessions_scratchpad_is_not_the_auditors(places: Places) -> None:
    other = Places(places.live, places.scratch.parent / "other")
    other.scratch.mkdir(exist_ok=True)
    command = f"echo x > {other.scratch}/a.txt"
    assert not _judge(command, places).allow


# ---------------------------------------------------------------- nobody else


@pytest.mark.parametrize("role", ["swarm_child", None])
@pytest.mark.parametrize("name", ["redirection", "rm", "python_stdin", "after_cd_semicolon"])
def test_builders_and_sessions_without_a_role_are_not_judged_by_this_rule(
    places: Places, role: str | None, name: str
) -> None:
    assert _judge(PRODUCT_WRITES[name], places, role).allow


@pytest.mark.parametrize("name", ["scratch_guarded_cd", "product_change_in_clone", "clone"])
def test_a_cto_gets_no_throwaway_clones(places: Places, name: str) -> None:
    assert not _judge(ALLOWED[name], places, "cto").allow


# ---------------------------------------------------------------- merging

MERGES = [
    ("Bash", {"command": "gh pr merge 12 --merge"}),
    ("Bash", {"command": "gh api -X PUT repos/o/r/pulls/12/merge -f merge_method=merge"}),
    ("Bash", {"command": "gh api -X PUT repos/o/r/pulls/12/ccr/auto_merge -f merge_method=merge"}),
    ("Bash", {"command": "python3 ops/autonomy/stack_safe_merge.py --repo o/r --pr 1 --run"}),
    ("Bash", {"command": "python3 ops/autonomy/authorize_merge.py --repo o/r --pr 1"}),
    ("mcp__github__merge_pull_request", {"owner": "o", "repo": "r", "pullNumber": 12}),
    ("mcp__github__enable_pr_auto_merge", {"owner": "o", "repo": "r", "pullNumber": 12}),
]


@pytest.fixture
def auditor(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    session_role.register_auditor("session_cto", session_id="made-up-auditor")
    return "made-up-auditor"


@pytest.mark.parametrize("mode", ["disabled", "chat", "scoped", "strict"])
@pytest.mark.parametrize(("tool", "tool_input"), MERGES)
def test_an_auditor_is_denied_every_merge_transport(
    auditor: str, monkeypatch: pytest.MonkeyPatch, mode: str, tool: str, tool_input: dict
) -> None:
    monkeypatch.setenv("L9_MERGE_AUTHORITY_MODE", mode)
    event = {"session_id": auditor}
    assert merge_gate.evaluate(tool, tool_input, event=event) == merge_gate.AUDITOR_MERGE_REASON
    direct = merge_gate._evaluate_authority(tool, tool_input, event=event)
    assert direct == merge_gate.AUDITOR_MERGE_REASON


def test_the_merge_refusal_names_the_role_and_what_to_do() -> None:
    assert "auditor" in merge_gate.AUDITOR_MERGE_REASON
    assert "post the verdict" in merge_gate.AUDITOR_MERGE_REASON


def test_other_sessions_and_other_commands_are_unaffected(
    auditor: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    queues = tmp_path / "merge-queue.json"  # a base without a merge queue
    queues.write_text('{"schema": "l9.merge-queue.v1", "queues": []}\n', encoding="utf-8")
    monkeypatch.setenv("L9_MERGE_QUEUE_FILE", str(queues))
    monkeypatch.setenv("L9_MERGE_AUTHORITY_MODE", "disabled")
    merge = {"command": "gh pr merge 12 --merge"}
    assert merge_gate.evaluate("Bash", merge, event={"session_id": "the-cto"}) is None
    for command in ("git status", "gh api repos/o/r/pulls/12", ALLOWED["post_verdict"]):
        event = {"session_id": auditor}
        assert merge_gate.evaluate("Bash", {"command": command}, event=event) is None
