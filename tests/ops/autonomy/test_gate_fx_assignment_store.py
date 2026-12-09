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
