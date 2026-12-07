"""Lane PR-G (B5): CTO role gates in the coding-agent binding gate.

Witnesses:
- master CTO session_01FYrDGZqNxLcMEnYvoD6VhW, ``binding-gate-launch-spec-false-positive``
  (docs/roadmap/end-session-briefs/session_01FYrDGZqNxLcMEnYvoD6VhW/
  02-governance-friction-handoff.md on #1518): the gate refused ``cto_mode.py launch-spec``,
  which only prints JSON;
- about 7 refused CTO commands in l9c, relative paths judged against the hook cwd, and
  refused CTO brief writes, relayed by CTO session_01FYrDGW2Q8cMDHfRpVvLxCH for lane PR-G.
  Their source briefs (sessions session_01FYrDGZtEMK2zjLKwa2m6y3 and
  session_01FYrDGZjJbJujMWivKHEk5R) are not on #1518's head 6d4dfe79.

These tests live in their own file because tests/ops/autonomy/test_auditor_authored_gate.py
reads as auditor-authored: its docstring names the ``l9-auditor-authored`` marker within the
lines the marker check reads, so a builder may not edit it.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import coding_agent_binding_gate as gate  # noqa: E402
import session_role  # noqa: E402

AUDITOR_BODY = "def test_contract() -> None:\n    assert 1 + 1 == 2\n"
AUDIT = "tests/ops/test_audit.py"
BRIEFS = "docs/roadmap/end-session-briefs"


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A lane checkout whose tests/ops/test_audit.py an auditor commit wrote."""
    root = tmp_path / "lane"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "agent@example.invalid")
    _git(root, "config", "user.name", "agent")
    (root / "ops").mkdir()
    (root / "ops" / "x.py").write_text("X = 1\n", encoding="utf-8")
    _git(root, "add", "ops/x.py")
    _git(root, "commit", "-q", "-m", "feat: builder code")
    (root / "tests" / "ops").mkdir(parents=True)
    (root / AUDIT).write_text(AUDITOR_BODY, encoding="utf-8")
    _git(root, "add", AUDIT)
    _git(
        root,
        "commit",
        "-q",
        "-m",
        f"test: red tests\n\n{session_role.AUDITOR_TRAILER}\nClaude-Session: x",
    )
    return root


@pytest.fixture
def elsewhere(tmp_path: Path) -> Path:
    """Another checkout with no auditor-authored tests: where a `cd` really lands."""
    root = tmp_path / "elsewhere"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    (root / "tests" / "ops").mkdir(parents=True)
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


# --- the interpreter-program heuristic is the builder's, not the CTO's -----------------------

CTO_PROGRAM = (
    "python3 - <<'PY'\n"
    "import subprocess\n"
    f"print(subprocess.run(['git', 'log', '-1', '--', '{AUDIT}'], capture_output=True).stdout)\n"
    "PY"
)


def test_cto_interpreter_program_that_mentions_an_auditor_test_passes(repo: Path) -> None:
    decision = _eval("Bash", {"command": CTO_PROGRAM}, repo, "cto")
    assert decision.allow, decision.reason


def test_the_builder_interpreter_program_heuristic_still_refuses(repo: Path) -> None:
    assert not _eval("Bash", {"command": CTO_PROGRAM}, repo, "swarm_child").allow


@pytest.mark.parametrize(
    "command",
    [
        f"sed -i 's/2/3/' {AUDIT}",
        f"echo x > {AUDIT}",
        f"rm {AUDIT}",
        f"cp /tmp/other.py {AUDIT}",
        f"git checkout HEAD~1 -- {AUDIT}",
        f"python3 -c 'print(1)' > {AUDIT}",
    ],
)
def test_a_cto_explicit_write_to_an_auditor_test_is_still_refused(repo: Path, command: str) -> None:
    assert not _eval("Bash", {"command": command}, repo, "cto").allow, command


# --- relative paths resolve in the command's own cwd -----------------------------------------


def test_a_leading_cd_resolves_relative_paths_in_the_command_cwd(
    repo: Path, elsewhere: Path
) -> None:
    # The hook cwd (repo) holds an auditor-authored tests/ops/test_audit.py. The command runs
    # in `elsewhere`, where that relative path is not auditor-authored.
    command = f"cd {elsewhere} && echo x >> {AUDIT}"
    assert _eval("Bash", {"command": command}, repo, "swarm_child").allow


def test_a_leading_cd_into_the_protected_checkout_still_refuses(
    repo: Path, elsewhere: Path
) -> None:
    command = f"cd {repo} && echo x >> {AUDIT}"
    assert not _eval("Bash", {"command": command}, elsewhere, "swarm_child").allow


@pytest.mark.parametrize(
    "template",
    [
        "cd {d}; rm {a}",
        "cd {d} && true; rm {a}",
        "cd {d} || rm {a}",
        "cd {d} && cd - && rm {a}",
        "cd {d} && popd && rm {a}",
        "cd {d}/missing && rm {a}",
        "D={d}; cd $D && rm {a}",
        "cd {d} && true & rm {a}",
    ],
)
def test_the_hook_cwd_stays_judged_when_the_command_can_run_there(
    repo: Path, elsewhere: Path, template: str
) -> None:
    command = template.format(d=elsewhere, a=AUDIT)
    assert not _eval("Bash", {"command": command}, repo, "swarm_child").allow, command


# --- a CTO writes its own end-session briefs, and nothing else new ---------------------------


def test_a_cto_writes_its_own_end_session_briefs(repo: Path) -> None:
    brief = repo / BRIEFS / "sess-1" / "03-cto-protocol-brief.md"
    assert _eval("Write", {"file_path": str(brief), "content": "x\n"}, repo, "cto").allow


def test_a_cto_writes_its_briefs_under_its_remote_session_id(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CLAUDE_CODE_REMOTE_SESSION_ID", "cse_01ABC")
    brief = repo / BRIEFS / "session_01ABC" / "02-governance-friction-handoff.md"
    assert _eval("Write", {"file_path": str(brief), "content": "x\n"}, repo, "cto").allow


@pytest.mark.parametrize(
    "rel",
    [
        f"{BRIEFS}/session_someone_else/brief.md",
        f"{BRIEFS}/README.md",
        f"{BRIEFS}/sess-1",
        "docs/roadmap/other/sess-1/brief.md",
        "ops/x.py",
    ],
)
def test_a_cto_still_writes_no_other_brief_doc_or_code(repo: Path, rel: str) -> None:
    decision = _eval("Write", {"file_path": str(repo / rel), "content": "x\n"}, repo, "cto")
    assert not decision.allow, rel


def test_the_auditor_gains_no_brief_write_scope(repo: Path) -> None:
    brief = repo / BRIEFS / "sess-1" / "brief.md"
    assert not _eval("Write", {"file_path": str(brief), "content": "x\n"}, repo, "auditor").allow
