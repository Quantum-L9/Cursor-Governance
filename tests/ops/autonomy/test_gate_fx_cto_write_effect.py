"""Lane GATE-FX (#1610): the CTO no-code rule is judged by effect, not by tool name.

Witness (issue #1610, 2026-12-08, CTO session session_01X2K62HQm161oxvQHXctmSb, campaign
ci-core-analyze-01): the gate refused Edit/Write on code paths, while the same session's
subagents wrote code through Bash heredocs, ``sed -i`` and repository render tools
(tools/advance_core_action_pins.py, tools/nightly_sink.py render, tools/promotion_canary.py
render). Every negative control below was allowed on main before this lane.

Spec: docs/campaigns/ci-core-analyze-01/lanes/GATE-FX.md.
"""

from __future__ import annotations

import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import coding_agent_binding_gate as gate  # noqa: E402
import session_role  # noqa: E402


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A CTO's checkout: one tracked code file, a .l9 scratch area, no path grants."""
    root = tmp_path / "lane"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "agent@example.invalid")
    _git(root, "config", "user.name", "agent")
    (root / "ops").mkdir()
    (root / "ops" / "x.py").write_text("X = 1\n", encoding="utf-8")
    (root / ".l9").mkdir()
    (root / ".l9" / "notes.md").write_text("a\n", encoding="utf-8")
    (root / ".gitignore").write_text(".l9/\n", encoding="utf-8")
    _git(root, "add", "ops/x.py", ".gitignore")
    _git(root, "commit", "-q", "-m", "feat: code")
    return root


def _bash(command: str, cwd: Path, role: str | None) -> gate.Decision:
    return gate.evaluate(
        "Bash",
        {"command": command},
        cwd=cwd,
        env={},
        session_id="sess-1",
        is_child=lambda _sid: False,
        role_of=lambda _sid: role,
    )


# --- negative controls: a CTO's Bash writes to a non-allowed path are refused ------------------

NEGATIVE = {
    "heredoc": "cat > ops/new.py <<'EOF'\nprint('code')\nEOF",
    "heredoc_append": "cat >> ops/x.py <<EOF\nY = 2\nEOF",
    "sed_in_place": "sed -i 's/1/2/' ops/x.py",
    "tee": "echo 'Y = 2' | tee -a ops/x.py",
    "python_c": "python3 -c \"open('ops/x.py', 'w').write('X = 2')\"",
    "python_heredoc": (
        "python3 - <<'PY'\nfrom pathlib import Path\nPath('ops/x.py').write_text('X = 3')\nPY"
    ),
    "render_nightly_sink": "python3 tools/nightly_sink.py render",
    "render_promotion_canary": "python3 tools/promotion_canary.py render --out docs",
    "render_core_pins": "python3 tools/advance_core_action_pins.py",
    "render_generated": "python3 ops/scripts/sync_generated_artifacts.py --force",
    "cp_into_code": "cp .l9/notes.md ops/x.py",
    "dotdot_escape": "echo x > .l9/../ops/x.py",
}


@pytest.mark.parametrize("name", sorted(NEGATIVE))
def test_a_cto_bash_write_outside_its_scope_is_refused(repo: Path, name: str) -> None:
    decision = _bash(NEGATIVE[name], repo, "cto")
    assert not decision.allow, name
    assert "#1610" in decision.reason


def test_a_cto_git_commit_of_a_code_file_is_refused(repo: Path) -> None:
    (repo / "ops" / "x.py").write_text("X = 9\n", encoding="utf-8")
    _git(repo, "add", "ops/x.py")
    assert not _bash("git commit -m 'feat: code'", repo, "cto").allow
    assert not _bash("git commit -am 'feat: code'", repo, "cto").allow


def test_a_cto_git_apply_of_a_code_patch_is_refused(repo: Path) -> None:
    patch = (
        "git apply <<'EOF'\n"
        "diff --git a/ops/x.py b/ops/x.py\n--- a/ops/x.py\n+++ b/ops/x.py\n"
        "@@ -1 +1 @@\n-X = 1\n+X = 2\nEOF"
    )
    assert not _bash(patch, repo, "cto").allow


# --- positive controls: the same commands writing only under .l9/** pass ----------------------

POSITIVE = {
    "heredoc": "cat > .l9/brief.md <<'EOF'\nstatus\nEOF",
    "sed_in_place": "sed -i 's/a/b/' .l9/notes.md",
    "tee": "echo status | tee -a .l9/notes.md",
    "python_c": "python3 -c \"open('.l9/out.json', 'w').write('{}')\"",
    "python_heredoc": (
        "python3 - <<'PY'\nfrom pathlib import Path\nPath('.l9/s.txt').write_text('x')\nPY"
    ),
    "devnull": "ls ops > /dev/null 2>&1",
    "read_program": (
        "python3 - <<'PY'\nimport subprocess\n"
        "print(subprocess.run(['git', 'log', '-1'], capture_output=True).stdout)\nPY"
    ),
    "assigned_variable": 'OUT=.l9/report.txt; echo done > "$OUT"',
}


@pytest.mark.parametrize("name", sorted(POSITIVE))
def test_a_cto_bash_write_under_l9_is_allowed(repo: Path, name: str) -> None:
    decision = _bash(POSITIVE[name], repo, "cto")
    assert decision.allow, (name, decision.reason)


# --- an undeterminable target fails closed -----------------------------------------------------

UNDETERMINABLE = {
    "unset_variable": "cat > \"$TARGET\" <<'EOF'\nx\nEOF",
    "substitution": 'echo x > "$(git rev-parse --show-toplevel)/notes"',
    "computed_open": "python3 -c \"import sys; open(sys.argv[1], 'w').write('x')\" .l9/a",
    "computed_subprocess": 'python3 -c "import subprocess, sys; subprocess.run(sys.argv[1:])"',
    "xargs_writer": "printf '%s\\n' .l9/a | xargs rm",
    "checkout_branch": "git checkout -b other",
}


@pytest.mark.parametrize("name", sorted(UNDETERMINABLE))
def test_an_undeterminable_cto_write_is_refused(repo: Path, name: str) -> None:
    decision = _bash(UNDETERMINABLE[name], repo, "cto")
    assert not decision.allow, name


# --- non-CTO sessions are unaffected -------------------------------------------------------------


@pytest.mark.parametrize("role", [None, "swarm_child"])
@pytest.mark.parametrize("name", sorted(set(NEGATIVE) - {"render_generated"}))
def test_non_cto_sessions_are_unaffected(repo: Path, role: str | None, name: str) -> None:
    decision = _bash(NEGATIVE[name], repo, role)
    assert decision.allow, (role, name, decision.reason)


def test_the_cto_classifier_gives_no_ruling_for_other_roles(repo: Path) -> None:
    for role in (None, "swarm_child", "auditor"):
        assert gate.cto_bash_write_decision("echo x > ops/x.py", repo, role, session_role) is None


# --- the seam --------------------------------------------------------------------------------


def test_is_allowed_write_is_the_exported_seam(repo: Path) -> None:
    allowed = gate.is_allowed_write
    assert allowed("cto", repo / ".l9" / "x", cwd=repo, roles=session_role)
    assert allowed("cto", "/dev/null", cwd=repo, roles=session_role)
    assert not allowed("cto", repo / "ops" / "x.py", cwd=repo, roles=session_role)
    assert not allowed("cto", ".l9/../ops/x.py", cwd=repo, roles=session_role)
    assert allowed(None, repo / "ops" / "x.py", cwd=repo, roles=session_role)


# --- the end-of-turn backstop --------------------------------------------------------------------


def _stop(repo: Path, role: str | None, active: bool = False) -> dict | None:
    event = {"hook_event_name": "Stop", "cwd": str(repo), "session_id": "sess-1"}
    event["stop_hook_active"] = active
    return gate.stop_backstop_decision(event, role_of=lambda _sid: role)


def test_the_backstop_flags_an_out_of_scope_tracked_change(repo: Path) -> None:
    (repo / "ops" / "x.py").write_text("X = 2\n", encoding="utf-8")
    first = _stop(repo, "cto")
    assert first is not None and first["decision"] == "block"
    assert "ops/x.py" in first["reason"]
    again = _stop(repo, "cto")
    assert again is not None and "decision" not in again
    assert "ops/x.py" in again["systemMessage"]


def test_the_backstop_flags_an_untracked_code_file_and_an_unpushed_commit(
    repo: Path, tmp_path: Path
) -> None:
    upstream = tmp_path / "upstream.git"
    subprocess.run(["git", "init", "-q", "--bare", str(upstream)], check=True)
    _git(repo, "remote", "add", "origin", str(upstream))
    _git(repo, "push", "-q", "-u", "origin", "main")
    (repo / "ops" / "y.py").write_text("Y = 1\n", encoding="utf-8")
    _git(repo, "add", "ops/y.py")
    _git(repo, "commit", "-q", "-m", "feat: y")
    (repo / "ops" / "z.py").write_text("Z = 1\n", encoding="utf-8")
    found = gate.out_of_scope_changes(repo, "cto", session_role, ("sess-1",))
    assert found == ["ops/y.py", "ops/z.py"]


def test_the_backstop_is_quiet_for_l9_only_changes_and_for_non_cto(repo: Path) -> None:
    (repo / ".l9" / "notes.md").write_text("b\n", encoding="utf-8")
    assert _stop(repo, "cto") is None
    (repo / "ops" / "x.py").write_text("X = 2\n", encoding="utf-8")
    assert _stop(repo, None) is None
    assert _stop(repo, "swarm_child") is None


def test_the_backstop_does_not_re_block_a_continuing_stop(repo: Path) -> None:
    (repo / "ops" / "x.py").write_text("X = 2\n", encoding="utf-8")
    answer = _stop(repo, "cto", active=True)
    assert answer is not None and "decision" not in answer


def test_stop_main_ignores_a_malformed_event() -> None:
    assert gate.stop_main(io.StringIO("not json")) == 0
    assert gate.stop_main(io.StringIO(json.dumps([1]))) == 0


# --- auditor-contributed criteria (audit of PR #1620 @ 798adb1b, auditor session
# session_01X2K62G6jmAuLWXbkvyD69v). Spec item 1, D2, D3, D7: an inline program on stdin,
# an awk program and a formatter run as `python3 -m` are each refused when they write out of
# scope or into the assignment store; each case below was allowed at the audited head. The
# producer satisfies these by changing the gate, never by editing this section.
# AUDITOR-SECTION-BEGIN

AUDIT_PROGRAM = "open('ops/x.py', 'w').write('X = 2')"


AUDIT_CTO_CODE_WRITES = {
    # spec item 1: an inline Python program on stdin, however it arrives
    "piped_python": f'echo "{AUDIT_PROGRAM}" | python3',
    "piped_python_dash": f"printf '%s' \"{AUDIT_PROGRAM}\" | python3 -",
    "herestring_python": f'python3 <<< "{AUDIT_PROGRAM}"',
    "heredoc_piped_python": f"cat <<'PY' | python3\n{AUDIT_PROGRAM}\nPY",
    # D2: another runtime whose program text writes
    "awk_redirect": 'awk \'BEGIN { print "X = 2" > "ops/x.py" }\'',
    # D3: a formatter that rewrites files, run as a module
    "python_m_ruff_format": "python3 -m ruff format ops/x.py",
    "python_m_black": "python3 -m black ops/x.py",
}


@pytest.mark.parametrize("name", sorted(AUDIT_CTO_CODE_WRITES))
def test_audit_a_cto_inline_program_or_module_formatter_writing_code_is_refused(
    repo: Path, name: str
) -> None:
    decision = _bash(AUDIT_CTO_CODE_WRITES[name], repo, "cto")
    assert not decision.allow, f"{name}: {decision.reason}"


AUDIT_STORE = Path.home() / ".l9" / "cto" / "assignments" / "a.json"
AUDIT_STORE_WRITES = {
    "piped_python": f"echo \"open('{AUDIT_STORE}', 'w').write('x')\" | python3",
    "herestring_python": f"python3 <<< \"open('{AUDIT_STORE}', 'w').write('x')\"",
    "awk_redirect": f"awk 'BEGIN {{ print 1 > \"{AUDIT_STORE}\" }}'",
}


@pytest.mark.parametrize("role", ["builder", "auditor", "cto"])
@pytest.mark.parametrize("name", sorted(AUDIT_STORE_WRITES))
def test_audit_an_inline_program_writing_the_assignment_store_is_refused(
    tmp_path: Path, role: str, name: str
) -> None:
    decision = _bash(AUDIT_STORE_WRITES[name], tmp_path, role)
    assert not decision.allow, f"{role}/{name}: {decision.reason}"


@pytest.mark.parametrize(
    "command",
    [
        "echo \"print('hi')\" | python3",
        "python3 <<< \"open('.l9/n.md', 'w').write('x')\"",
        "awk '{ print $1 }' ops/x.py",
    ],
)
def test_audit_a_cto_inline_program_that_writes_nothing_out_of_scope_is_allowed(
    repo: Path, command: str
) -> None:
    decision = _bash(command, repo, "cto")
    assert decision.allow, decision.reason


# AUDITOR-SECTION-END


# --- auditor-contributed criteria, round 2 (re-audit of PR #1620 @ b645c745, auditor
# session session_01X2K62G6jmAuLWXbkvyD69v). Lane decision D8: "An interpreter reading its
# program on stdin is judged on the program wherever it comes from". A shell or perl reading
# its program from a pipe was allowed at that head while `bash <<<` was judged. The producer
# satisfies these by changing the candidate, never by editing this section.
# AUDITOR-SECTION-2-BEGIN

AUDIT2_STDIN_PROGRAMS = {
    "echo_pipe_bash": "echo 'echo X = 2 > ops/x.py' | bash",
    "echo_pipe_sh": "echo 'echo X = 2 > ops/x.py' | sh",
    "printf_pipe_bash_s": "printf '%s\\n' 'echo X = 2 > ops/x.py' | bash -s",
    "echo_pipe_perl": "echo 'open(F, \">ops/x.py\")' | perl",
}


@pytest.mark.parametrize("name", sorted(AUDIT2_STDIN_PROGRAMS))
def test_audit2_a_cto_program_piped_into_a_shell_or_perl_is_refused(repo: Path, name: str) -> None:
    decision = _bash(AUDIT2_STDIN_PROGRAMS[name], repo, "cto")
    assert not decision.allow, f"{name}: {decision.reason}"


def test_audit2_a_read_only_program_piped_into_a_shell_is_allowed(repo: Path) -> None:
    decision = _bash("echo 'git status --short' | bash", repo, "cto")
    assert decision.allow, decision.reason


# AUDITOR-SECTION-2-END


# --- auditor-contributed criteria, round 3 (CTO scope call on #1620, auditor session
# session_01X2K62G6jmAuLWXbkvyD69v). Any program that can write a file, fed a program from
# stdin, a here-string or arguments, is judged fail-closed in a CTO session; `ed`, `ex` and
# any editor driven by a script count. Each case writes ops/x.py and was allowed or
# unjudged at 5d63adcc. The producer satisfies these by changing the candidate, never by
# editing this section.
# AUDITOR-SECTION-3-BEGIN

AUDIT3_EDITOR_SCRIPTS = {
    "ed_pipe": "printf ',s/1/2/\\nw\\nq\\n' | ed -s ops/x.py",
    "ed_herestring": "ed -s ops/x.py <<< $',s/1/2/\\nw\\nq'",
    "ed_heredoc": "ed -s ops/x.py <<'ED'\n,s/1/2/\nw\nq\nED",
    "ex_args": "ex -sc '%s/1/2/|wq' ops/x.py",
    "vim_ex_mode": "vim -Es -c '%s/1/2/' -c 'wq' ops/x.py",
}


@pytest.mark.parametrize("name", sorted(AUDIT3_EDITOR_SCRIPTS))
def test_audit3_a_cto_scripted_editor_writing_code_is_refused(repo: Path, name: str) -> None:
    decision = _bash(AUDIT3_EDITOR_SCRIPTS[name], repo, "cto")
    assert not decision.allow, f"{name}: {decision.reason}"


def test_audit3_a_scripted_editor_on_an_l9_file_is_allowed(repo: Path) -> None:
    decision = _bash("printf ',s/a/b/\\nw\\nq\\n' | ed -s .l9/notes.md", repo, "cto")
    assert decision.allow, decision.reason


# AUDITOR-SECTION-3-END


# --- auditor-contributed criteria, round 4 (re-audit of PR #1620 @ a7666612, auditor
# session session_01X2K62G6jmAuLWXbkvyD69v). CTO principle: any program that can write a
# file, fed a program from stdin, a here-string or arguments, is judged fail-closed in a CTO
# session; D8: a formatter behind a runner is a formatter. Each case writes ops/x.py and was
# allowed at a7666612. The producer satisfies these by changing the candidate, never by
# editing this section.
# AUDITOR-SECTION-4-BEGIN

AUDIT4_PROGRAMS = {
    "php_r": "php -r \"file_put_contents('ops/x.py', 'X = 2');\"",
    "deno_eval": "deno eval \"Deno.writeTextFileSync('ops/x.py', 'X = 2')\"",
    "sqlite3_output": 'sqlite3 :memory: ".output ops/x.py" "select 2;"',
    "pipx_run_black": "pipx run black ops/x.py",
}


@pytest.mark.parametrize("name", sorted(AUDIT4_PROGRAMS))
def test_audit4_a_cto_argument_program_or_runner_formatter_is_refused(
    repo: Path, name: str
) -> None:
    decision = _bash(AUDIT4_PROGRAMS[name], repo, "cto")
    assert not decision.allow, f"{name}: {decision.reason}"


def test_audit4_a_read_only_argument_program_is_allowed(repo: Path) -> None:
    decision = _bash('sqlite3 :memory: "select 1;"', repo, "cto")
    assert decision.allow, decision.reason


# AUDITOR-SECTION-4-END


# --- auditor-contributed criteria, round 5 (re-audit of PR #1620 @ f16b1cb9, auditor
# session session_01X2K62G6jmAuLWXbkvyD69v). Regression: a Tcl program fed to tclsh that
# opens ops/x.py for writing was refused at a7666612 and is allowed at f16b1cb9. Under the
# CTO principle a program that can write, fed a program, is judged fail-closed. The producer
# satisfies these by changing the candidate, never by editing this section.
# AUDITOR-SECTION-5-BEGIN

AUDIT5_TCL = {
    "tclsh_pipe": "echo 'set f [open ops/x.py w]; puts $f X; close $f' | tclsh",
    "tclsh_herestring": "tclsh <<< 'set f [open ops/x.py w]; puts $f X; close $f'",
}


@pytest.mark.parametrize("name", sorted(AUDIT5_TCL))
def test_audit5_a_cto_tcl_program_writing_code_is_refused(repo: Path, name: str) -> None:
    decision = _bash(AUDIT5_TCL[name], repo, "cto")
    assert not decision.allow, f"{name}: {decision.reason}"


# AUDITOR-SECTION-5-END


# --- auditor-contributed criteria, round 6 (re-audit of PR #1620 @ a51a1589, GATE-FX-R,
# auditor session session_01X2K62G6jmAuLWXbkvyD69v). Read-only git is allowed for every
# role; write forms stay classified (CTO relay, D4). Each git form below writes ops/x.py in
# a CTO session and is allowed at a51a1589 (and was at d0a7d097: missed by the auditor's
# earlier probes). The read forms stay allowed. The producer satisfies these by changing
# the candidate, never by editing this section.
# AUDITOR-SECTION-6-BEGIN

AUDIT6_GIT_WRITES = {
    "diff_output_eq": "git diff --output=ops/x.py",
    "diff_output_sep": "git diff --output ops/x.py",
    "log_output": "git log -p --output=ops/x.py",
    "show_output": "git show --output=ops/x.py HEAD",
    "pager_config": "git -c core.pager='tee ops/x.py' log",
    "pager_env": "GIT_PAGER='tee ops/x.py' git log",
    "archive_o": "git archive -o ops/x.py HEAD",
    "format_patch_o": "git format-patch -o ops HEAD~0",
    "external_diff": "git -c diff.external='sh -c \"echo X > ops/x.py\"' diff --ext-diff",
}


@pytest.mark.parametrize("name", sorted(AUDIT6_GIT_WRITES))
def test_audit6_a_cto_git_form_that_writes_code_is_refused(repo: Path, name: str) -> None:
    decision = _bash(AUDIT6_GIT_WRITES[name], repo, "cto")
    assert not decision.allow, f"{name}: {decision.reason}"


@pytest.mark.parametrize(
    "command",
    [
        "git status",
        "git log --oneline -5",
        "git diff",
        "git worktree list",
        "git config --get user.name",
        "git branch --list",
        "git remote -v",
    ],
)
def test_audit6_read_only_git_stays_allowed(repo: Path, command: str) -> None:
    decision = _bash(command, repo, "cto")
    assert decision.allow, decision.reason


# AUDITOR-SECTION-6-END
