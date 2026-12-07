"""G13: a builder cannot change an auditor-authored test file (coding_agent_binding_gate).

A test path that an ``L9-Session-Role: auditor`` commit touched, or that carries the
``l9-auditor-authored`` marker, is written only by a registered auditor, except as a
byte-identical apply of the newest auditor commit. Unknown authorship or role fails closed.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import coding_agent_binding_gate as gate  # noqa: E402
import session_role  # noqa: E402

AUDITOR_BODY = "def test_contract() -> None:\n    assert 1 + 1 == 2\n"


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "lane"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "agent@example.invalid")
    _git(root, "config", "user.name", "agent")
    (root / "ops").mkdir()
    (root / "ops" / "x.py").write_text("X = 1\n", encoding="utf-8")
    _git(root, "add", "ops/x.py")
    _git(root, "commit", "-q", "-m", "feat: builder code")
    tests = root / "tests" / "ops"
    tests.mkdir(parents=True)
    (tests / "test_audit.py").write_text(AUDITOR_BODY, encoding="utf-8")
    (tests / "test_builder.py").write_text("def test_b() -> None:\n    pass\n", encoding="utf-8")
    _git(root, "add", "tests/ops/test_audit.py")
    _git(
        root,
        "commit",
        "-q",
        "-m",
        f"test: red tests\n\n{session_role.AUDITOR_TRAILER}\nClaude-Session: x",
    )
    _git(root, "add", "tests/ops/test_builder.py")
    _git(root, "commit", "-q", "-m", "test: builder's own test")
    return root


def _eval(tool: str, tool_input: dict, cwd: Path, role: str | None) -> gate.Decision:
    return gate.evaluate(
        tool,
        tool_input,
        cwd=cwd,
        env={},
        session_id="sess-1",
        is_child=lambda _sid: False,
        role_of=lambda _sid: role,
    )


AUDIT = "tests/ops/test_audit.py"


@pytest.mark.parametrize("role", ["swarm_child", "cto", None, "unknown"])
def test_non_auditor_edit_of_auditor_file_is_denied(repo: Path, role: str | None) -> None:
    path = repo / AUDIT
    decision = _eval(
        "Edit",
        {"file_path": str(path), "old_string": "1 + 1 == 2", "new_string": "True"},
        repo,
        role,
    )
    assert not decision.allow
    assert "auditor-authored" in decision.reason or "CTO does not code" in decision.reason


def test_builder_write_and_multiedit_are_denied(repo: Path) -> None:
    path = str(repo / AUDIT)
    assert not _eval("Write", {"file_path": path, "content": "x = 1\n"}, repo, "swarm_child").allow
    edits = [{"old_string": "1 + 1", "new_string": "2"}]
    assert not _eval("MultiEdit", {"file_path": path, "edits": edits}, repo, "swarm_child").allow


def test_byte_identical_apply_is_allowed(repo: Path) -> None:
    path = repo / AUDIT
    path.write_text("drifted\n", encoding="utf-8")
    decision = _eval(
        "Write", {"file_path": str(path), "content": AUDITOR_BODY}, repo, "swarm_child"
    )
    assert decision.allow, decision.reason


def test_registered_auditor_may_edit_it(repo: Path) -> None:
    decision = _eval(
        "Write", {"file_path": str(repo / AUDIT), "content": "x = 2\n"}, repo, "auditor"
    )
    assert decision.allow, decision.reason


def test_builders_own_test_and_code_stay_writable(repo: Path) -> None:
    own = repo / "tests" / "ops" / "test_builder.py"
    assert _eval("Write", {"file_path": str(own), "content": "y\n"}, repo, "swarm_child").allow
    code = repo / "ops" / "x.py"
    assert _eval("Write", {"file_path": str(code), "content": "X = 2\n"}, repo, "swarm_child").allow


def test_marker_alone_protects_a_file(repo: Path) -> None:
    marked = repo / "tests" / "ops" / "test_marked.py"
    marked.write_text("# l9-auditor-authored\nassert True\n", encoding="utf-8")
    decision = _eval("Write", {"file_path": str(marked), "content": "x\n"}, repo, "swarm_child")
    assert not decision.allow


def test_unknown_authorship_fails_closed(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(_path: Path) -> list[str]:
        raise session_role.AuthorshipUnknown("git log failed")

    monkeypatch.setattr(session_role, "auditor_commits", broken)
    decision = _eval(
        "Write", {"file_path": str(repo / AUDIT), "content": "x\n"}, repo, "swarm_child"
    )
    assert not decision.allow and "Unknown" in decision.reason


@pytest.mark.parametrize(
    "command",
    [
        f"sed -i 's/2/3/' {AUDIT}",
        f"cp /tmp/other.py {AUDIT}",
        f"echo x > {AUDIT}",
        f"git checkout HEAD~2 -- {AUDIT}",
        f"rm {AUDIT}",
        f"cd . && mv {AUDIT} tests/ops/test_moved.py",
    ],
)
def test_builder_bash_write_is_denied(repo: Path, command: str) -> None:
    decision = _eval("Bash", {"command": command}, repo, "swarm_child")
    assert not decision.allow, command


@pytest.mark.parametrize(
    "command",
    [
        f"python -m pytest -q {AUDIT}",
        f".venv/bin/python -m pytest {AUDIT}",
        f"pytest {AUDIT}",
        f"cat {AUDIT}",
        f"git diff origin/main -- {AUDIT}",
        f"sha256sum {AUDIT} | cut -c1-12",
        "git merge --no-ff origin/main",
        "sed -i 's/1/2/' ops/x.py",
    ],
)
def test_builder_bash_reads_and_unrelated_writes_pass(repo: Path, command: str) -> None:
    decision = _eval("Bash", {"command": command}, repo, "swarm_child")
    assert decision.allow, (command, decision.reason)


def test_auditor_bash_write_passes(repo: Path) -> None:
    assert _eval("Bash", {"command": f"sed -i 's/2/3/' {AUDIT}"}, repo, "auditor").allow


def test_auditor_writes_only_test_paths(repo: Path) -> None:
    code = repo / "ops" / "x.py"
    decision = _eval("Write", {"file_path": str(code), "content": "X = 3\n"}, repo, "auditor")
    assert not decision.allow and "test paths" in decision.reason
    test = repo / "tests" / "ops" / "test_new.py"
    assert _eval("Write", {"file_path": str(test), "content": "x\n"}, repo, "auditor").allow


MASTER = "session_master"
GRANT_PATHS = ["docs/campaigns/**"]


def _grant(**overrides: object) -> dict:
    grant = {
        "grantor": MASTER,
        "grantee": "sess-1",
        "paths": GRANT_PATHS,
        "granted_at": "2026-12-07T06:00:00Z",
    }
    grant.update(overrides)
    return grant


def _campaign(repo: Path, cto_paths: object) -> None:
    campaign = repo / ".l9" / "cto-mode" / "campaign.json"
    campaign.parent.mkdir(parents=True, exist_ok=True)
    campaign.write_text(json.dumps({"cto_paths": cto_paths}), encoding="utf-8")


def _cto_doc_write(repo: Path) -> gate.Decision:
    doc = repo / "docs" / "campaigns" / "pack.md"
    return _eval("Write", {"file_path": str(doc), "content": "x\n"}, repo, "cto")


@pytest.fixture
def registered_cto(repo: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """sess-1 is a CTO whose registered reports-to is MASTER."""
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(repo.parent / "roles"))
    session_role.register_cto(MASTER, session_id="sess-1")
    return repo


def test_cto_writes_only_l9_and_declared_paths(registered_cto: Path) -> None:
    repo = registered_cto
    code = repo / "ops" / "x.py"
    assert not _eval("Write", {"file_path": str(code), "content": "X\n"}, repo, "cto").allow
    state = repo / ".l9" / "cto-mode" / "x.json"
    assert _eval("Write", {"file_path": str(state), "content": "{}\n"}, repo, "cto").allow
    # Rule 4 (CTO-PATHS-GRANT): only a schema-shaped grant naming this session as grantee
    # and its registered reports-to as grantor opens a path.
    _campaign(repo, [_grant()])
    assert _cto_doc_write(repo).allow
    code_decision = _eval("Write", {"file_path": str(code), "content": "X\n"}, repo, "cto")
    assert not code_decision.allow  # the grant opens only its own paths


@pytest.mark.parametrize(
    "cto_paths",
    [
        pytest.param(list(GRANT_PATHS), id="legacy-bare-list"),
        pytest.param([_grant(grantor="sess-1")], id="self-grant"),
        pytest.param([_grant(grantor="session_other_master")], id="wrong-grantor"),
        pytest.param([_grant(grantee="sess-2")], id="other-grantee"),
        pytest.param(
            [{k: v for k, v in _grant().items() if k != "granted_at"}], id="no-granted-at"
        ),
        pytest.param([_grant(paths="docs/campaigns/**")], id="paths-not-a-list"),
        pytest.param({"grantor": MASTER, "paths": GRANT_PATHS}, id="not-a-list"),
    ],
)
def test_cto_paths_without_a_valid_grant_fail_closed(
    registered_cto: Path, cto_paths: object
) -> None:
    _campaign(registered_cto, cto_paths)
    assert not _cto_doc_write(registered_cto).allow


def test_a_grant_is_void_when_the_cto_has_no_registered_reports_to(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(repo.parent / "roles"))
    _campaign(repo, [_grant()])
    assert not _cto_doc_write(repo).allow


def test_breakglass_still_lifts_it(repo: Path) -> None:
    decision = gate.evaluate(
        "Write",
        {"file_path": str(repo / AUDIT), "content": "x\n"},
        cwd=repo,
        env={gate.BREAKGLASS_ENV: "operator restores a corrupted test"},
        session_id="sess-1",
        is_child=lambda _sid: False,
        role_of=lambda _sid: "swarm_child",
    )
    assert decision.allow
