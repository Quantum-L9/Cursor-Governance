"""Lane GATE-FX scope addition: no session writes into the CTO assignment store.

CTO ANSWER GATE-FX (2026-12-08, approved by the master as conformance-auditor CA-Q3): for
every role, a write, move, delete or link into $HOME/.l9/cto/assignments/** (or the
directory $L9_SESSION_ASSIGNMENT_DIR names) is refused, through the file tools and every
Bash write effect; reads are never refused; ~/.l9/cto/roles/ behaves as before.

Spec: docs/campaigns/ci-core-analyze-01/lanes/GATE-FX.md (D7).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import coding_agent_binding_gate as gate  # noqa: E402

ROLES = [None, "swarm_child", "auditor", "cto"]


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "home"
    store = root / ".l9" / "cto" / "assignments"
    store.mkdir(parents=True)
    (store / "x.json").write_text("{}\n", encoding="utf-8")
    (root / ".l9" / "cto" / "roles").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(root))
    monkeypatch.delenv(gate.ASSIGNMENT_STORE_ENV, raising=False)
    return root


@pytest.fixture
def work(tmp_path: Path) -> Path:
    root = tmp_path / "work"
    (root / ".l9").mkdir(parents=True)
    return root


def _eval(tool: str, tool_input: dict, cwd: Path, role: str | None, env: dict | None = None):
    return gate.evaluate(
        tool,
        tool_input,
        cwd=cwd,
        env=env or {},
        session_id="sess-1",
        is_child=lambda _sid: False,
        role_of=lambda _sid: role,
    )


def _store(home: Path) -> Path:
    return home / ".l9" / "cto" / "assignments"


# --- negative controls ---------------------------------------------------------------------


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("tool", ["Write", "Edit", "NotebookEdit"])
def test_a_forged_file_tool_write_into_the_store_is_refused(
    home: Path, work: Path, role: str | None, tool: str
) -> None:
    key = "notebook_path" if tool == "NotebookEdit" else "file_path"
    target = _store(home) / "forged.json"
    decision = _eval(tool, {key: str(target), "content": "{}"}, work, role)
    assert not decision.allow, (tool, role)
    assert "assignment store" in decision.reason


BASH_NEGATIVE = {
    "redirect": "echo '{}' > ~/.l9/cto/assignments/x.json",
    "redirect_home_var": 'echo x >> "$HOME/.l9/cto/assignments/new.json"',
    "cp_into": "cp .l9/a.json ~/.l9/cto/assignments/a.json",
    "mv_out": "mv ~/.l9/cto/assignments/x.json .l9/x.json",
    "rm": "rm -f ~/.l9/cto/assignments/x.json",
    "python_open": None,  # filled per home (absolute literal path)
    "symlink_into": "ln -s /etc/hostname ~/.l9/cto/assignments/link.json",
    "symlink_to_store": "ln -s ~/.l9/cto/assignments/x.json .l9/alias.json",
    "undeterminable": 'echo x > "$UNSET_DIR/assignments/x.json"',
}


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("name", sorted(BASH_NEGATIVE))
def test_a_bash_write_into_the_store_is_refused(
    home: Path, work: Path, role: str | None, name: str
) -> None:
    command = BASH_NEGATIVE[name] or (
        f"python3 -c \"open('{_store(home) / 'y.json'}', 'w').write('{{}}')\""
    )
    decision = _eval("Bash", {"command": command}, work, role)
    assert not decision.allow, (name, role)


@pytest.mark.parametrize("role", ROLES)
def test_a_write_through_a_symlink_that_leads_into_the_store_is_refused(
    home: Path, work: Path, role: str | None
) -> None:
    link = work / ".l9" / "door.json"
    link.symlink_to(_store(home) / "x.json")
    assert not _eval("Write", {"file_path": str(link), "content": "{}"}, work, role).allow


@pytest.mark.parametrize("role", ROLES)
def test_the_configured_store_directory_is_protected(
    home: Path, work: Path, tmp_path: Path, role: str | None
) -> None:
    custom = tmp_path / "custom-store"
    custom.mkdir()
    env = {gate.ASSIGNMENT_STORE_ENV: str(custom)}
    write = _eval("Write", {"file_path": str(custom / "a.json"), "content": "{}"}, work, role, env)
    assert not write.allow
    bash = _eval("Bash", {"command": f"echo x > {custom}/a.json"}, work, role, env)
    assert not bash.allow


# --- positive controls ---------------------------------------------------------------------


@pytest.mark.parametrize("role", ROLES)
def test_reading_the_store_is_allowed(home: Path, work: Path, role: str | None) -> None:
    for command in (
        "cat ~/.l9/cto/assignments/x.json",
        "ls -la ~/.l9/cto/assignments/",
        "jq . ~/.l9/cto/assignments/x.json > .l9/copy.json",
    ):
        decision = _eval("Bash", {"command": command}, work, role)
        assert decision.allow, (role, command, decision.reason)


def test_the_roles_directory_is_untouched_by_the_store_rule(home: Path, work: Path) -> None:
    roles_file = home / ".l9" / "cto" / "roles" / "sess-1.json"
    assert gate.assignment_store_decision(roles_file, "Write", None) is None
    assert gate.assignment_store_decision(roles_file, "Write", "cto") is None
    assert _eval("Write", {"file_path": str(roles_file), "content": "{}"}, work, None).allow
    command = f"echo '{{}}' > {roles_file}"
    assert gate.assignment_store_bash_decision(command, work, None) is None


def test_a_command_that_never_names_the_store_gets_no_ruling(home: Path, work: Path) -> None:
    assert gate.assignment_store_bash_decision("echo x > out.txt", work, None) is None


# --- a store is named by path, not by a word that contains its name ------------------------


def _heredoc_program(mention: str) -> str:
    """A program whose write target the gate cannot determine, with ``mention`` in its text."""
    return (
        "python3 - <<'PY'\n"
        "from pathlib import Path\n"
        f"# {mention}\n"
        f"print('{mention}')\n"
        "p = Path('ops') / 'x.py'\n"
        "p.write_text(p.read_text())\n"
        "PY"
    )


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize(
    "mention",
    [
        "reads assignments.json and reports it",
        "the assignments table and the hold-cache-ttl setting",
        "new_assignments = load(assignments_file)",
    ],
)
def test_a_program_that_only_mentions_a_store_name_in_prose_is_allowed(
    home: Path, work: Path, role: str | None, mention: str
) -> None:
    command = _heredoc_program(mention)
    assert gate.assignment_store_bash_decision(command, work, role, env={}) is None, mention
    ruling = _eval("Bash", {"command": command}, work, role)
    assert "protected CTO store" not in ruling.reason, ruling.reason


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize(
    "mention",
    [
        "~/.l9/cto/assignments/x.json",
        "$HOME/.l9/cto",
        "${HOME}/.l9/cto/hold-cache",
        "the .l9/cto tree",
        "some/assignments/x.json",
        "$UNSET_DIR/assignments",
        "hold-cache/state.json",
        "$UNSET_DIR/hold-cache/",
        # F-2219-7: a store path built from joined components.
        "shutil.rmtree(Path.home() / '.l9' / 'cto' / 'assignments')",
        "shutil.rmtree(os.path.join(os.path.expanduser('~'), '.l9', 'cto', 'assignments'))",
        "shutil.rmtree(Path.home().joinpath('.l9', 'cto', 'hold-cache'))",
    ],
)
def test_an_undeterminable_program_that_names_a_store_path_is_still_refused(
    home: Path, work: Path, role: str | None, mention: str
) -> None:
    decision = gate.assignment_store_bash_decision(_heredoc_program(mention), work, role, env={})
    assert decision is not None and not decision.allow, mention


def test_an_undeterminable_program_naming_a_store_root_is_still_refused(
    home: Path, work: Path
) -> None:
    for root in gate.assignment_store_roots({}):
        decision = gate.assignment_store_bash_decision(
            _heredoc_program(str(root)), work, None, env={}
        )
        assert decision is not None and not decision.allow, root


def test_a_configured_store_named_only_by_its_own_path_is_still_refused(
    home: Path, work: Path, tmp_path: Path
) -> None:
    custom = tmp_path / "elsewhere" / "records"
    custom.mkdir(parents=True)
    env = {gate.ASSIGNMENT_STORE_ENV: str(custom)}
    decision = gate.assignment_store_bash_decision(
        _heredoc_program(str(custom)), work, None, env=env
    )
    assert decision is not None and not decision.allow


def test_an_unresolvable_path_is_judged_on_whole_components(
    home: Path, work: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    named = work / "assignments.json"
    inside = work / "assignments" / "x.json"

    def refuse(self: Path, *args: object, **kwargs: object) -> Path:
        raise OSError("unresolvable")

    monkeypatch.setattr(Path, "resolve", refuse)
    assert gate.assignment_store_decision(named, "Write", None, env={}) is None
    refused = gate.assignment_store_decision(inside, "Write", None, env={})
    assert refused is not None and not refused.allow


# --- a store reached by a chained or relative `cd`, with no path mention (F-2219-1) --------


def _cto(home: Path) -> Path:
    (home / ".l9" / "cto" / "hold-cache").mkdir(parents=True, exist_ok=True)
    return home / ".l9" / "cto"


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize(
    "command",
    [
        "cd ~/.l9 && cd cto && rm -rf assignments",
        "cd ~/.l9 && cd cto && rm -rf hold-cache",
        "cd ~/.l9; cd cto; mv assignments elsewhere",
        "cd ~/.l9 && cd cto && cd assignments && echo '{}' > forged.json",
    ],
)
def test_a_store_reached_by_a_chained_cd_is_refused(
    home: Path, work: Path, role: str | None, command: str
) -> None:
    _cto(home)
    decision = gate.assignment_store_bash_decision(command, work, role, env={})
    assert decision is not None and not decision.allow, command
    ruling = _eval("Bash", {"command": command}, work, role)
    # A CTO's own write-scope rule (#1610) may answer first; every role is refused.
    assert not ruling.allow, ruling.reason
    if role != "cto":
        assert "protected CTO store" in ruling.reason, ruling.reason


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize(
    "command",
    [
        "rm -rf assignments",
        "mv hold-cache x",
        "cd assignments && echo '{}' > forged.json",
        "ln -s /tmp/elsewhere assignments/link",
    ],
)
def test_a_store_reached_relative_to_a_cwd_in_its_parent_is_refused(
    home: Path, role: str | None, command: str
) -> None:
    cwd = _cto(home)
    decision = gate.assignment_store_bash_decision(command, cwd, role, env={})
    assert decision is not None and not decision.allow, command


@pytest.mark.parametrize("role", ROLES)
def test_a_write_from_a_cwd_inside_the_store_is_refused(home: Path, role: str | None) -> None:
    decision = gate.assignment_store_bash_decision("echo '{}' > f.json", _store(home), role, env={})
    assert decision is not None and not decision.allow


@pytest.mark.parametrize("role", ROLES)
def test_a_bare_store_name_outside_the_store_is_not_refused(
    home: Path, work: Path, role: str | None
) -> None:
    """Resolution, not the word, refuses: `assignments` under the work tree is not a store."""
    command = "mkdir -p assignments && echo x > assignments/notes.txt"
    assert gate.assignment_store_bash_decision(command, work, role, env={}) is None
