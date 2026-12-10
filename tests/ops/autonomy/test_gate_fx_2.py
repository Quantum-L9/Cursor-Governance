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


def test_the_claude_code_scratchpad_layout_is_this_users_scratchpad(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # B4 GATE-SCRATCHPAD narrowed "this user's layout" to "this session's own scratchpad":
    # the session that first writes a scratchpad owns it (test_gate_scratchpad.py).
    monkeypatch.setattr(gate, "SCRATCHPAD_CLAIMS_DIR", tmp_path / "claims")
    uid = os.getuid()
    own = Path(f"/tmp/claude-{uid}/s/883126361292/scratchpad/out.txt")
    assert gate.in_session_scratchpad(own, {}, "session-a")
    assert not gate.in_session_scratchpad(own, {})
    assert not gate.in_session_scratchpad(Path(f"/tmp/claude-{uid + 1}/s/1/scratchpad/x"), {})
    assert not gate.in_session_scratchpad(Path(f"/tmp/claude-{uid}/s/1/other/x"), {})
    assert not gate.in_session_scratchpad(Path(f"/tmp/claude-{uid}/s/1/scratchpad/../../x"), {})


# --- (4) an auditor commit off origin/main needs its auditor's published verdict ---------------
# CTO ANSWER GATE-FX-2 item 4 (A+C): only origin/main is trusted without re-judging; any other
# origin branch is one a builder can push. A trailered commit entering HEAD's history from it
# must verify (D2) AND be reachable from a head its auditor named in an AUDIT verdict on the
# lane PR. The author is the same for every session, so it carries no identity.

import session_role  # noqa: E402

AUDITOR = "session_auditorTWO"
AUTHOR = "Claude <noreply@anthropic.com>"
SLUG = "acme/widgets"
LANE = "agent/builder/LANE"
TRAILER = f"{session_role.AUDITOR_TRAILER}\nClaude-Session: https://claude.ai/code/{AUDITOR}"


def _sha(repo: Path, rev: str) -> str:
    return _git(repo, "rev-parse", rev).strip()


@pytest.fixture
def lane(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A builder's lane clone with a forged-looking auditor commit on origin/<lane>."""
    root = tmp_path / "lane"
    root.mkdir()
    _git(root, "init", "-q", "-b", LANE)
    _git(root, "config", "user.email", "noreply@anthropic.com")
    _git(root, "config", "user.name", "Claude")
    (root / "ops").mkdir()
    (root / "ops" / "x.py").write_text("X = 1\n", encoding="utf-8")
    (root / "tests").mkdir()
    (root / "tests" / "test_x.py").write_text("def test_x():\n    pass\n", encoding="utf-8")
    _git(root, "add", "ops/x.py", "tests/test_x.py")
    _git(root, "commit", "-q", "-m", "feat: code")
    _git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
    _git(root, "remote", "add", "origin", f"https://github.com/{SLUG}.git")
    (root / "tests" / "test_x.py").write_text("def test_x():\n    assert 0\n", encoding="utf-8")
    _git(root, "commit", "-q", "-am", f"test: criterion\n\n{TRAILER}")
    _git(root, "update-ref", f"refs/remotes/origin/{LANE}", "HEAD")
    _git(root, "reset", "-q", "--keep", "HEAD~1")
    monkeypatch.setattr(gate, "_lane_cto_session", lambda _roles: "session_cto")
    monkeypatch.setattr(gate, "registered_auditors", lambda *_a, **_k: {AUDITOR: AUTHOR})
    return root


def _verdict(head: str, auditor: str = AUDITOR, verdict: str = "FAIL") -> dict[str, object]:
    return {
        "id": 1,
        "created_at": "2026-12-08T15:00:00Z",
        "issue_url": f"https://api.github.com/repos/{SLUG}/issues/7",
        "body": (
            f"AUDIT {verdict} {SLUG}#7@{head}\n\nAuditor: {auditor}\n"
            f"Lane spec: {SLUG}:docs/lane.md@{head}\n"
        ),
    }


def _github(monkeypatch: pytest.MonkeyPatch, comments: list[dict[str, object]]) -> None:
    def fake(path: str) -> object:
        if path.startswith(f"repos/{SLUG}/pulls?head=acme:{LANE}"):
            return [{"number": 7}]
        if path.startswith(f"repos/{SLUG}/issues/7/comments"):
            return comments if "page=1" in path else []
        raise AssertionError(path)

    monkeypatch.setattr(gate, "_gh_api_json", fake)


def _entry(command: str, repo: Path) -> gate.Decision | None:
    return gate.auditor_trailer_forge_decision(command, repo, session_role.ROLE_CHILD, session_role)


MERGE = f"git merge --ff-only origin/{LANE}"


def test_an_auditor_commit_on_another_origin_branch_is_not_trusted_by_itself(
    lane: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The #1647 residual: before GATE-FX-2 any origin ref vouched for the commit."""
    _github(monkeypatch, [])
    decision = _entry(MERGE, lane)
    assert decision is not None and not decision.allow
    assert "verdict" in decision.reason


def test_a_verdict_by_that_auditor_on_a_head_containing_it_vouches(
    lane: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _github(monkeypatch, [_verdict(_sha(lane, f"origin/{LANE}"))])
    assert _entry(MERGE, lane) is None


def test_a_verdict_on_a_head_that_does_not_contain_it_does_not_vouch(
    lane: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _github(monkeypatch, [_verdict(_sha(lane, "origin/main"))])
    assert _entry(MERGE, lane) is not None


def test_a_verdict_naming_another_auditor_does_not_vouch(
    lane: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _github(monkeypatch, [_verdict(_sha(lane, f"origin/{LANE}"), auditor="session_someoneElse")])
    assert _entry(MERGE, lane) is not None


def test_a_malformed_verdict_does_not_vouch(lane: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    head = _sha(lane, f"origin/{LANE}")
    comment = _verdict(head)
    comment["body"] = f"AUDIT FAIL {SLUG}#7@{head[:12]}\n\nAuditor: {AUDITOR}\n"
    _github(monkeypatch, [comment])
    assert _entry(MERGE, lane) is not None


def test_unreadable_github_is_no_provenance(lane: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(_path: str) -> object:
        raise RuntimeError("HTTP 502")

    monkeypatch.setattr(gate, "_gh_api_json", broken)
    decision = _entry(MERGE, lane)
    assert decision is not None and "fail closed" in decision.reason


def test_an_unregistered_trailer_is_refused_even_with_a_verdict(
    lane: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _github(monkeypatch, [_verdict(_sha(lane, f"origin/{LANE}"))])
    monkeypatch.setattr(gate, "registered_auditors", lambda *_a, **_k: {})
    assert _entry(MERGE, lane) is not None


def test_history_merged_on_origin_main_stays_trusted(
    lane: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _git(lane, "update-ref", "refs/remotes/origin/main", f"origin/{LANE}")
    _github(monkeypatch, [])
    assert _entry(MERGE, lane) is None


# --- B4 audit #1828 F1: no session touches the scratchpad claim store --------------------------
# (the CTO cases are the auditor's, in test_gate_scratchpad.py; these cover a swarm child)


def _child_store(tool: str, tool_input: dict, cwd: Path) -> gate.Decision:
    return gate.evaluate(
        tool,
        tool_input,
        cwd=cwd,
        env={gate.SESSION_ID_ENV: "sess-child"},
        session_id="sess-child",
        is_child=lambda _sid: True,
        role_of=lambda _sid: None,
    )


@pytest.mark.parametrize(
    ("tool", "tool_input"),
    [
        ("Write", {"file_path": "STORE/111", "content": "sess-child"}),
        ("Bash", {"command": "rm -f STORE/111"}),
        ("Bash", {"command": "printf sess-child > STORE/by-session/sess-child"}),
    ],
    ids=["write-claim", "delete-claim", "redirect-binding"],
)
def test_a_swarm_child_cannot_touch_the_claim_store(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, tool: str, tool_input: dict
) -> None:
    relocated = tmp_path / "claims"
    canonical = Path.home() / ".l9" / "scratchpad-claims"
    monkeypatch.setattr(gate, "SCRATCHPAD_CLAIMS_DIR", relocated)
    for store in (relocated, canonical):
        concrete = {
            key: value.replace("STORE", str(store)) if isinstance(value, str) else value
            for key, value in tool_input.items()
        }
        assert not _child_store(tool, concrete, tmp_path).allow


def test_the_claim_store_predicate_covers_both_stores(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    relocated = tmp_path / "claims"
    monkeypatch.setattr(gate, "SCRATCHPAD_CLAIMS_DIR", relocated)
    assert gate.in_claim_store(relocated / "111")
    assert gate.in_claim_store(Path.home() / ".l9" / "scratchpad-claims" / "x")
    assert not gate.in_claim_store(Path.home() / ".l9" / "other")
    assert gate.claim_scratchpad("111", "session-a")
    assert (relocated / "111").is_file()


# --- B4 audit #1828 F2: the claim-store rule is judged by effect, not by name ----------------

_HOME = Path.home()


@pytest.mark.parametrize(
    "command",
    [
        f"find {_HOME}/.l9 -name '*-claims' -exec rm -rf {{}} +",
        "find ~/.l9 -delete",
        "find ~ -name x -delete",
        f'printf s > {_HOME}/.l9/scratchpad-"claims"/111',
        f'cd {_HOME}/.l9 && rm -f scratchpad-"claims"/111',
        f"part=scratchpad; printf s > {_HOME}/.l9/$part-claims/111",
        "python3 -c \"import pathlib; pathlib.Path.home().joinpath('.l9', 'scratchpad-' + "
        "'claims', '111').write_text('x')\"",
        f"cd {_HOME}/.l9 && python3 -c \"open('scratchpad-' + 'claims/111', 'w')\"",
        f"D={_HOME}/.l9 python3 -c \"import os; open(os.environ['D'] + '/x', 'w')\"",
        f"cd {_HOME}/.l9/scratchpad-claims && ls | xargs rm -f",
        f"cd {_HOME} && python3 -c \"open('.l9/scratchpad-' + 'claims/111', 'w')\"",
        f"cd {_HOME} && perl -e 'unlink glob(\".l9/scratchpad-claims/*\")'",
        f"env --chdir={_HOME}/.l9 python3 -c \"open('scratchpad-' + 'claims/1', 'w')\"",
        f"env -C{_HOME}/.l9 python3 -c \"open('scratchpad-' + 'claims/1', 'w')\"",
        'ruby -e \'Dir.chdir(File.expand_path("~") + "/.l" + "9"); File.write("x", 1)\'',
        "node -e \"process.chdir(require('os').homedir()); require('fs').writeFileSync('x', '')\"",
    ],
)
def test_a_command_that_reaches_the_claim_store_is_refused(tmp_path: Path, command: str) -> None:
    assert gate.claim_store_bash_decision(command, tmp_path) is not None


@pytest.mark.parametrize(
    "command",
    [
        "find . -name '*.pyc' -delete",
        "find ~/.l9 -name x -print",
        "python3 -c \"import json; json.dump({}, open('.l9/pr/pr-intent.json', 'w'))\"",
        "printf x > .l9/pr/x",
        "rm -rf build",
        "python3 ops/autonomy/l4_local.py authorize-release",
        f"cd {_HOME}/.l9/gov-worktrees/w && python3 -c \"open('out.txt', 'w')\"",
        "git ls-files '*.pyc' | xargs rm -f",
        "OUT=build/x python3 -c \"import os; open(os.environ['OUT'], 'w')\"",
        "env --chdir=build python3 -c \"open('x', 'w')\"",
    ],
)
def test_ordinary_work_near_the_store_is_not_refused(tmp_path: Path, command: str) -> None:
    assert gate.claim_store_bash_decision(command, tmp_path) is None


# A swarm child runs no inline interpreter program and sets no interpreter hook (audit
# #1828 sections 2-7, CTO decision): refused outright, not by judging its text. An accident
# barrier, not a security boundary: a script file or a command-running tool is not read.
@pytest.mark.parametrize(
    "command",
    [
        "python3 ops/autonomy/l4_local.py status",
        "python3 -m pytest -q tests",
        "python3 --version",
        "awk '{print $1}' f.txt",
        "git log --oneline | awk 'NR <= 3'",
        "awk -F: '{print $1}' f.txt",
        "awk -F : -v n=3 'NR <= n' f.txt",
        "awk -vn=3 -- 'NR <= n' f.txt",
        "GIT_PAGER=cat git log -1",
    ],
)
def test_a_child_script_or_module_run_is_admitted(tmp_path: Path, command: str) -> None:
    assert gate.claim_store_bash_decision(command, tmp_path, child=True) is None


@pytest.mark.parametrize(
    "command",
    [
        "python3 -c \"import json, sys; print(json.load(sys.stdin)['a'])\"",
        'node -e "console.log(1 + 1)"',
        "python3 -c \"open('build/x', 'w').write('x')\"",
        "python3 - <<'PY'\nimport pathlib\npathlib.Path('x').touch()\nPY",
        "perl -pi -e 's/a/b/' f.txt",
        "ruby -e 'puts 1'",
        "php -r 'echo 1;'",
        "lua -e 'print(1)'",
        "osascript -e 'return 1'",
        "deno eval 'console.log(1)'",
        "python3 <<< 'print(1)'",
        "cat prog.py | python3",
        "awk 'BEGIN { system(\"touch x\") }'",
        "awk '{ print > \"out\" }' f.txt",
        "awk -f prog.awk f.txt",
        "gawk --file=prog.awk f.txt",
        "gawk --source='{print}' f.txt",
        "mawk -W exec prog.awk",
        "awk -W version",
        "awk -F: -f prog.awk f.txt",
        "PYTHONSTARTUP=x.py python3 ops/autonomy/l4_local.py status",
        "NODE_OPTIONS='--require ./x.js' node app.js",
        "env PERL5OPT=-Mx perl script.pl",
        "export BASH_ENV=x.sh",
        "LD_PRELOAD=x.so ls",
    ],
)
def test_a_child_inline_program_or_interpreter_hook_is_refused(
    tmp_path: Path, command: str
) -> None:
    ruling = gate.claim_store_bash_decision(command, tmp_path, child=True)
    assert ruling is not None
    assert not ruling.allow


def test_the_child_inline_rule_does_not_reach_other_roles(tmp_path: Path) -> None:
    command = "python3 -c \"open('build/x', 'w').write('x')\""
    assert gate.claim_store_bash_decision(command, tmp_path) is None
