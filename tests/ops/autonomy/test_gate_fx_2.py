"""Lane GATE-FX-2 (campaign ci-core-analyze-01): three CTO-gate follow-ups to GATE-FX.

(1) The Stop backstop ``coding_agent_scope_backstop_wrap.py`` is registered in the Claude
    settings template (GATE-FX shipped it unregistered, pending the hook-inventory pin).
(2) A CTO's ``git merge --ff-only origin/main`` in its own clean clone is not an
    "undeterminable write": it is allowed by effect, and only that exact form.
(3) A CTO may redirect command output into its own session scratchpad; every other
    scratchpad write keeps its classification.

Spec: CTO ASSIGN GATE-FX-2 (2026-12-08); docs/campaigns/ci-core-analyze-01/lanes/GATE-FX-2.md.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import coding_agent_binding_gate as gate  # noqa: E402

SETTINGS = REPO_ROOT / "environment" / "agents" / "adapters" / "claude-code"
BACKSTOP = "coding_agent_scope_backstop_wrap.py"


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout


def _bash(command: str, cwd: Path, env: dict[str, str] | None = None) -> gate.Decision:
    return gate.evaluate(
        "Bash",
        {"command": command},
        cwd=cwd,
        env=env or {},
        session_id="sess-cto",
        is_child=lambda _sid: False,
        role_of=lambda _sid: "cto",
    )


# --- (1) the Stop backstop is registered ------------------------------------------------------


def test_the_scope_backstop_is_registered_as_a_stop_observer() -> None:
    settings = json.loads((SETTINGS / "settings.template.json").read_text(encoding="utf-8"))
    stop = [entry["command"] for group in settings["hooks"]["Stop"] for entry in group["hooks"]]
    backstop = [command for command in stop if command.rstrip("'").endswith(BACKSTOP)]
    assert len(backstop) == 1, stop
    # An observer: a broken brain never blocks a stop (its own verdict still can).
    assert "--class observer" in backstop[0]
    assert (SETTINGS / "hooks" / BACKSTOP).is_file()


# --- (2) ff-only merge of origin/main in the CTO's own clean clone -----------------------------


@pytest.fixture
def clones(tmp_path: Path) -> tuple[Path, Path]:
    """(the CTO's clone, a second clone), both one commit behind origin/main."""
    seed = tmp_path / "seed"
    seed.mkdir()
    _git(seed, "init", "-q", "-b", "main")
    _git(seed, "config", "user.email", "agent@example.invalid")
    _git(seed, "config", "user.name", "agent")
    (seed / "ops").mkdir()
    (seed / "ops" / "x.py").write_text("X = 1\n", encoding="utf-8")
    (seed / ".gitignore").write_text(".l9/\n", encoding="utf-8")
    _git(seed, "add", "ops/x.py", ".gitignore")
    _git(seed, "commit", "-q", "-m", "feat: code")
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "clone", "-q", "--bare", str(seed), str(origin)], check=True)
    own = tmp_path / "cto"
    other = tmp_path / "other"
    for clone in (own, other):
        subprocess.run(["git", "clone", "-q", str(origin), str(clone)], check=True)
        _git(clone, "config", "user.email", "agent@example.invalid")
        _git(clone, "config", "user.name", "agent")
        (clone / ".l9").mkdir()
    # origin/main moves on, and both clones fetch it: main is one commit behind.
    (seed / "ops" / "x.py").write_text("X = 2\n", encoding="utf-8")
    _git(seed, "commit", "-q", "-am", "feat: more code")
    _git(seed, "push", "-q", str(origin), "main")
    _git(origin, "branch", "feature", "main")
    for clone in (own, other):
        _git(clone, "fetch", "-q", "origin")
    return own, other


FF_ALLOWED = {
    "plain": "git merge --ff-only origin/main",
    "after_fetch": "git fetch origin && git merge --ff-only origin/main",
    "option_after": "git merge origin/main --ff-only",
    "quiet": "git merge -q --ff-only origin/main",
}


@pytest.mark.parametrize("name", sorted(FF_ALLOWED))
def test_a_cto_ff_only_merge_of_origin_main_in_its_own_clean_clone_is_allowed(
    clones: tuple[Path, Path], name: str
) -> None:
    own, _other = clones
    decision = _bash(FF_ALLOWED[name], own)
    assert decision.allow, decision.reason


def test_a_cto_ff_only_merge_in_its_own_clone_named_by_dash_c_is_allowed(
    clones: tuple[Path, Path],
) -> None:
    own, _other = clones
    assert _bash(f"git -C {own} merge --ff-only origin/main", own).allow


FF_REFUSED = {
    "non_ff": "git merge origin/main",
    "no_ff": "git merge --no-ff origin/main",
    "ff_without_only": "git merge --ff origin/main",
    "other_target": "git merge --ff-only origin/feature",
    "local_branch_target": "git merge --ff-only main",
    "two_targets": "git merge --ff-only origin/main origin/feature",
    "squash": "git merge --ff-only --squash origin/main",
    "pager_program": "git -c core.pager=less merge --ff-only origin/main",
    "env_program": "GIT_PAGER=less git merge --ff-only origin/main",
    "pull": "git pull --ff-only origin main",
    "then_code": "git merge --ff-only origin/main && echo x > ops/x.py",
    "strategy": "git merge --ff-only -s ours origin/main",
    "message": "git merge --ff-only -m msg origin/main",
}


@pytest.mark.parametrize("name", sorted(FF_REFUSED))
def test_every_other_merge_form_keeps_its_classification(
    clones: tuple[Path, Path], name: str
) -> None:
    own, _other = clones
    decision = _bash(FF_REFUSED[name], own)
    assert not decision.allow, name


def test_an_ff_only_merge_in_a_dirty_tree_is_refused(clones: tuple[Path, Path]) -> None:
    own, _other = clones
    (own / "ops" / "x.py").write_text("X = 99\n", encoding="utf-8")
    assert not _bash("git merge --ff-only origin/main", own).allow


def test_an_ff_only_merge_with_an_untracked_file_is_refused(clones: tuple[Path, Path]) -> None:
    own, _other = clones
    (own / "ops" / "new.py").write_text("Y = 1\n", encoding="utf-8")
    assert not _bash("git merge --ff-only origin/main", own).allow


def test_an_ff_only_merge_in_another_clone_is_refused(clones: tuple[Path, Path]) -> None:
    own, other = clones
    assert not _bash(f"git -C {other} merge --ff-only origin/main", own).allow
    assert not _bash(f"cd {other} && git merge --ff-only origin/main", own).allow


def test_ignored_files_do_not_make_the_tree_dirty(clones: tuple[Path, Path]) -> None:
    own, _other = clones
    (own / ".l9" / "notes.md").write_text("scratch\n", encoding="utf-8")
    assert _bash("git merge --ff-only origin/main", own).allow


def test_the_ff_rule_gives_no_ruling_for_other_roles(clones: tuple[Path, Path]) -> None:
    own, _other = clones
    assert gate.cto_ff_sync(["git", "merge", "--ff-only", "origin/main"], own, own) is True
    roles = gate._session_role()
    assert gate.cto_bash_write_decision("git merge origin/main", own, "builder", roles) is None


# --- (3) redirected output into the session's own scratchpad -----------------------------------


@pytest.fixture
def cto_clone(clones: tuple[Path, Path]) -> Path:
    return clones[0]


@pytest.fixture
def scratch(tmp_path: Path) -> Path:
    path = tmp_path / "scratch" / "scratchpad"
    path.mkdir(parents=True)
    return path


def _env(scratch: Path) -> dict[str, str]:
    return {"CLAUDE_SCRATCHPAD": str(scratch)}


SCRATCH_ALLOWED = {
    "variable": "git log --oneline > $CLAUDE_SCRATCHPAD/log.txt",
    "braced": "git status > ${{CLAUDE_SCRATCHPAD}}/status.txt 2>&1",
    "literal": "git log > {scratch}/log.txt",
    "append": "git diff >> {scratch}/diff.txt",
    "stderr": "make lint 2> {scratch}/err.txt",
    "piped": "git log | head -5 > {scratch}/head.txt",
}


@pytest.mark.parametrize("name", sorted(SCRATCH_ALLOWED))
def test_a_cto_may_redirect_command_output_into_its_scratchpad(
    cto_clone: Path, scratch: Path, name: str
) -> None:
    command = SCRATCH_ALLOWED[name].format(scratch=scratch)
    decision = _bash(command, cto_clone, _env(scratch))
    assert decision.allow, decision.reason


SCRATCH_REFUSED = {
    "copy": "cp ops/x.py {scratch}/x.py",
    "tee": "git log | tee {scratch}/log.txt",
    "heredoc": "cat > {scratch}/x.py <<'EOF'\nprint('code')\nEOF",
    "here_string": "cat > {scratch}/x.py <<< 'print(1)'",
    "python": "python3 -c \"open('{scratch}/x.py', 'w').write('1')\"",
    "escape": "git log > {scratch}/../outside.txt",
    "touch": "touch {scratch}/x",
    "sed_in_place": "sed -i 's/a/b/' {scratch}/notes.txt",
    "redirect_and_code": "git log > {scratch}/log.txt && echo x > ops/x.py",
}


@pytest.mark.parametrize("name", sorted(SCRATCH_REFUSED))
def test_every_other_scratchpad_write_keeps_its_classification(
    cto_clone: Path, scratch: Path, name: str
) -> None:
    (scratch / "notes.txt").write_text("a\n", encoding="utf-8")
    command = SCRATCH_REFUSED[name].format(scratch=scratch)
    decision = _bash(command, cto_clone, _env(scratch))
    assert not decision.allow, name


def test_a_redirect_outside_the_scratchpad_stays_refused(cto_clone: Path, scratch: Path) -> None:
    elsewhere = scratch.parent / "elsewhere.txt"
    assert not _bash(f"git log > {elsewhere}", cto_clone, _env(scratch)).allow
    assert not _bash("git log > ops/log.txt", cto_clone, _env(scratch)).allow


def test_without_a_known_scratchpad_the_redirect_stays_refused(
    cto_clone: Path, scratch: Path
) -> None:
    assert not _bash(f"git log > {scratch}/log.txt", cto_clone, {}).allow
    assert not _bash("git log > $CLAUDE_SCRATCHPAD/log.txt", cto_clone, {}).allow


def test_the_claude_code_scratchpad_layout_is_this_users_scratchpad() -> None:
    uid = os.getuid()
    own = Path(f"/tmp/claude-{uid}/s/883126361292/scratchpad/out.txt")
    assert gate.in_session_scratchpad(own, {})
    assert not gate.in_session_scratchpad(Path(f"/tmp/claude-{uid + 1}/s/1/scratchpad/x"), {})
    assert not gate.in_session_scratchpad(Path(f"/tmp/claude-{uid}/s/1/other/x"), {})
    assert not gate.in_session_scratchpad(Path(f"/tmp/claude-{uid}/s/1/scratchpad/../../x"), {})
