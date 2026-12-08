"""Lane GATE-FX, CTO ANSWER round 2: a program fed a program is judged by one general rule.

Ruling (CTO REMEDIATE 1620 round 2, 2026-12-08): any program that can write a file, fed a
program from stdin, a here-string or its arguments, is judged fail-closed in a CTO session,
by a generic rule rather than a per-tool list (shells, perl, ruby, node, ed/ex and the
next interpreter alike). Spec: docs/campaigns/ci-core-analyze-01/lanes/GATE-FX.md (D9).
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import coding_agent_binding_gate as gate  # noqa: E402


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "lane"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    (root / "ops").mkdir()
    (root / "ops" / "x.py").write_text("X = 1\n", encoding="utf-8")
    (root / ".l9").mkdir()
    (root / ".l9" / "data.txt").write_text("a\n", encoding="utf-8")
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


FED_PROGRAMS = {
    # an unlisted program fed on a pipe, a heredoc, a here-string or an input file
    "ed_pipe": "printf 'a\\nX = 2\\n.\\nw\\n' | ed -s ops/x.py",
    "ed_heredoc": "ed -s ops/x.py <<'ED'\n1d\nw\nED",
    "ex_herestring": "ex -s ops/x.py <<< 'wq'",
    "ed_input_file": "ed -s ops/x.py < .l9/data.txt",
    "dc_pipe": "echo '!touch ops/y.py' | dc",
    "unknown_runtime_pipe": "echo 'write ops/x.py' | newlang",
    # an unlisted program given a program in its arguments
    "vim_c": "vim -c 'wq' ops/x.py",
    "ex_c": "ex -c '%d|wq' ops/x.py",
    # interpreters fed on stdin the command does not show
    "ruby_pipe_unseen": "cat .l9/data.txt | ruby",
    "node_pipe_unseen": "gh api x | node",
    "ruby_herestring_writes": 'ruby <<< \'File.write("ops/x.py", "X")\'',
    "node_herestring_writes": "node <<< \"require('fs').writeFileSync('ops/x.py','X')\"",
    "shell_pipe_unseen": "gh api x | bash",
    # a fed program in an unknown language that opens a file it computes is fail-closed,
    # even when its only file argument is under .l9 (auditor round 5 regression class)
    "tcl_open_with_l9_arg": "echo 'set f [open ops/x.py w]' | tclsh .l9/data.txt",
    "fed_mutation_word": "echo 'save ops/x.py' | newlang .l9/data.txt",
    # writes a data consumer makes through its own options
    "sed_w_command": "sed -n 'w ops/x.py' .l9/data.txt",
    "sort_o": "sort -o ops/x.py .l9/data.txt",
    "uniq_output": "uniq .l9/data.txt ops/x.py",
}


@pytest.mark.parametrize("name", sorted(FED_PROGRAMS))
def test_a_cto_program_fed_a_program_is_refused(repo: Path, name: str) -> None:
    assert not _bash(FED_PROGRAMS[name], repo, "cto").allow, name


DATA_FEEDS = {
    "jq": "gh api repos/o/r/pulls/1 | jq -r .title",
    "grep_head": "git log --oneline | grep fix | head -3",
    "sort_uniq": "cat .l9/data.txt | sort | uniq -c",
    "while_read": 'git status --short | while read -r f; do echo "$f"; done',
    "python_c_reads_stdin": "gh api x | python3 -c 'import json,sys; print(json.load(sys.stdin))'",
    "python_script_reads_stdin": "gh api x | python3 ops/autonomy/cto_campaign.py pool show",
    "sed_print": "sed -n '1,5p' .l9/data.txt",
    "sort_into_l9": "sort -o .l9/sorted.txt .l9/data.txt",
    "visible_shell_read": "echo 'git status --short' | bash",
    "tee_l9": "gh api x | tee .l9/out.json",
}


@pytest.mark.parametrize("name", sorted(DATA_FEEDS))
def test_a_cto_data_feed_stays_allowed(repo: Path, name: str) -> None:
    decision = _bash(DATA_FEEDS[name], repo, "cto")
    assert decision.allow, (name, decision.reason)


@pytest.mark.parametrize("role", [None, "swarm_child"])
@pytest.mark.parametrize("name", ["ed_pipe", "vim_c", "dc_pipe"])
def test_the_general_rule_binds_only_a_cto(repo: Path, role: str | None, name: str) -> None:
    assert _bash(FED_PROGRAMS[name], repo, role).allow


def test_only_a_pipe_feeds_a_segment(repo: Path) -> None:
    fed = gate._pipe_fed_segments("echo a && vim -c q x; git log | head -1")
    assert fed == {"head -1"}
    assert _bash("echo done && ls ops", repo, "cto").allow


# --- GATE-FX-R: read-only git is allowed for every role ----------------------------------------
# Witness (conformance-auditor CTO via master, 2026-12-08): a child session's read-only
# `git worktree list` was refused. `worktree` is a work-tree-writing verb, so the builder check
# judged every word of `git -C <repo> worktree list` as a write target, and the -C directory
# held an auditor-authored test. Spec: docs/campaigns/ci-core-analyze-01/lanes/GATE-FX.md (D11).

import session_role  # noqa: E402

GIT_READ_ONLY = {
    "worktree_list": "worktree list",
    "worktree_list_porcelain": "worktree list --porcelain",
    "status": "status --short",
    "log": "log --oneline -3",
    "diff": "diff HEAD",
    "show": "show HEAD",
    "rev_parse": "rev-parse HEAD",
    "branch_list": "branch --list",
    "branch_l": "branch -l",
    "ls_files": "ls-files",
    "cat_file": "cat-file -p HEAD",
    "remote_v": "remote -v",
    "config_get": "config --get user.name",
}
GIT_WRITE_FORMS = {
    "commit": "commit -m x",
    "apply": "apply p.patch",
    "am": "am p.patch",
    "checkout": "checkout main",
    "reset": "reset --hard",
    "worktree_add": "worktree add ../wt",
    "worktree_remove": "worktree remove ../wt",
    "branch_delete": "branch -d topic",
    "branch_force_delete": "branch -D topic",
    "branch_move": "branch -m topic",
    "branch_list_and_delete": "branch -l -D topic",
    "config_set": "config user.name x",
    "config_get_and_unset": "config --get --unset user.name",
}
ROLES = [session_role.ROLE_CTO, session_role.ROLE_CHILD, session_role.ROLE_AUDITOR, None]


@pytest.fixture
def audited_repo(repo: Path) -> Path:
    """A checkout holding an auditor-authored test, so a misjudged `-C <repo>` is refused."""
    _git(repo, "config", "user.email", "agent@example.invalid")
    _git(repo, "config", "user.name", "agent")
    (repo / ".gitignore").write_text(".l9/\n", encoding="utf-8")
    (repo / "tests").mkdir()
    (repo / "tests" / "test_audit.py").write_text("def test_x():\n    pass\n", encoding="utf-8")
    _git(repo, "add", "ops/x.py", ".gitignore", "tests/test_audit.py")
    _git(repo, "commit", "-q", "-m", f"test: audit\n\n{session_role.AUDITOR_TRAILER}")
    return repo


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("form", sorted(GIT_READ_ONLY))
def test_read_only_git_is_allowed_for_every_role(
    audited_repo: Path, form: str, role: str | None
) -> None:
    for command in (
        f"git {GIT_READ_ONLY[form]}",
        f"git -C {audited_repo} {GIT_READ_ONLY[form]}",
        f"git --no-pager {GIT_READ_ONLY[form]}",
        f"cd {audited_repo} && git {GIT_READ_ONLY[form]}",
    ):
        decision = _bash(command, audited_repo, role)
        assert decision.allow, (role, command, decision.reason)


@pytest.mark.parametrize("form", sorted(GIT_READ_ONLY))
def test_read_only_git_forms_are_classified_read_only(form: str) -> None:
    words = ["git", *GIT_READ_ONLY[form].split()]
    assert gate._git_read_only(words)
    assert gate._segment_reads(words)
    assert not gate._writes_arguments(words)


@pytest.mark.parametrize("form", sorted(GIT_WRITE_FORMS))
def test_write_capable_git_forms_are_not_read_only(form: str) -> None:
    words = ["git", *GIT_WRITE_FORMS[form].split()]
    assert not gate._git_read_only(words)
    assert not gate._segment_reads(words)


@pytest.mark.parametrize(
    "form", ["checkout", "reset", "worktree_add", "worktree_remove", "apply", "am"]
)
def test_a_cto_work_tree_writing_git_form_is_still_refused(audited_repo: Path, form: str) -> None:
    decision = _bash(f"git {GIT_WRITE_FORMS[form]}", audited_repo, session_role.ROLE_CTO)
    assert not decision.allow, decision.reason


def test_a_cto_commit_of_code_is_still_refused(audited_repo: Path) -> None:
    (audited_repo / "ops" / "x.py").write_text("X = 2\n", encoding="utf-8")
    _git(audited_repo, "add", "ops/x.py")
    assert not _bash("git commit -m x", audited_repo, session_role.ROLE_CTO).allow


def test_a_builder_worktree_add_under_c_still_judges_the_directory(audited_repo: Path) -> None:
    decision = _bash(f"git -C {audited_repo} worktree add ../wt", audited_repo, None)
    assert not decision.allow, decision.reason


# --- GATE-FX-R, auditor round 6: git read verbs that write or run a program ------------------
# `_git_side_effects` judges git's own output options and program settings (spec D11).

GIT_SIDE_EFFECT_WRITES = {
    "diff_output_under_c": "git -C {repo} diff --output=ops/x.py",
    "format_patch_into_cwd": "git format-patch -1 HEAD",
    "format_patch_output_directory": "git format-patch --output-directory=ops -1 HEAD",
    "archive_o_attached": "git archive -oops/x.py HEAD",
    "env_launched_pager": "env GIT_PAGER='tee ops/x.py' git log",
    "external_diff_env": "GIT_EXTERNAL_DIFF=./x.sh git diff",
    "textconv_config": "git -c diff.py.textconv='sh -c \"echo > ops/x.py\"' log -p",
    "alias_config": "git -c alias.st='!touch ops/x.py' st",
    "grep_open_in_pager": "git grep -O x",
    "config_env": "git --config-env=core.pager=EVIL log",
}
GIT_SIDE_EFFECT_ALLOWED = {
    "diff_output_under_l9": "git diff --output=.l9/diff.txt",
    "format_patch_stdout": "git format-patch --stdout -1 HEAD",
    "format_patch_into_l9": "git format-patch -o .l9/patches -1 HEAD",
    "archive_stdout": "git archive HEAD",
    "harmless_config": "git -c color.ui=never log --oneline -1",
    "no_ext_diff": "git diff --ext-diff --no-ext-diff",
}


@pytest.mark.parametrize("name", sorted(GIT_SIDE_EFFECT_WRITES))
def test_a_cto_git_side_effect_outside_scope_is_refused(audited_repo: Path, name: str) -> None:
    command = GIT_SIDE_EFFECT_WRITES[name].format(repo=audited_repo)
    decision = _bash(command, audited_repo, session_role.ROLE_CTO)
    assert not decision.allow, f"{name}: {decision.reason}"
    assert not gate._git_read_only(command.replace("env ", "").split())


@pytest.mark.parametrize("name", sorted(GIT_SIDE_EFFECT_ALLOWED))
def test_a_cto_git_side_effect_inside_scope_is_allowed(audited_repo: Path, name: str) -> None:
    decision = _bash(GIT_SIDE_EFFECT_ALLOWED[name], audited_repo, session_role.ROLE_CTO)
    assert decision.allow, f"{name}: {decision.reason}"


@pytest.mark.parametrize("role", [session_role.ROLE_CHILD, session_role.ROLE_AUDITOR, None])
def test_git_side_effects_do_not_bind_other_roles(audited_repo: Path, role: str | None) -> None:
    assert _bash("git diff --output=ops/x.py", audited_repo, role).allow
