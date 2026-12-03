"""P-G7: gates read what a command runs and writes, not the prose it carries.

Lane spec: docs/campaigns/pec-hardening-2026-12/lanes/P-G7.md (friction #1416, #1422,
#1476, #1477, #1390). Every refusal the evidence quotes is reproduced and shown gone, and
every protection the spec names is shown still refusing: a relaxation is proved in both
directions or it is not made.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import coding_agent_binding_gate as gate  # noqa: E402
import command_parse  # noqa: E402
import local_execution_gate  # noqa: E402
import session_role  # noqa: E402

AUDIT = "tests/test_coding_projection_evaluator_unavailable_audit.py"
SID = "sess-pg7"
DIGEST = "sha256:" + hashlib.sha256(gate.MODE_CONTRACT.read_bytes()).hexdigest()


def _git(repo: Path, *args: str) -> str:
    out = subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)
    return out.stdout.decode().strip()


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    """A repository whose ``AUDIT`` test was committed by the auditor."""
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "agent@example.invalid")
    _git(root, "config", "user.name", "agent")
    (root / "src").mkdir()
    (root / "src" / "app.py").write_text("X = 1\n", encoding="utf-8")
    (root / "tests").mkdir()
    (root / "tests" / "test_builder.py").write_text("def test_b():\n    pass\n")
    _git(root, "add", "src", "tests")
    _git(root, "commit", "-q", "-m", "builder")
    (root / AUDIT).write_text("def test_red():\n    assert False\n", encoding="utf-8")
    _git(root, "add", AUDIT)
    _git(root, "commit", "-q", "-m", f"test: red\n\n{session_role.AUDITOR_TRAILER}")
    return root


def _decide(command: str, cwd: Path) -> gate.Decision:
    return gate.bash_auditor_decision(command, cwd, "swarm_child", session_role)


# -- G7b (#1476): prose in a heredoc or a quoted argument is not a write target ----------

PROSE = [
    pytest.param(
        "cat > .l9/brief.md <<'EOF'\n"
        f"- Never weaken a gate, test, schema or invariant; {AUDIT} is the auditor's.\n"
        "- tests/ stay the auditor's / builder's boundary.\n"
        "EOF",
        id="cto-brief-heredoc-22:00Z",
    ),
    pytest.param(
        f"git commit -q -F - <<'MSG'\nfix: leave {AUDIT} alone / see tests/\nMSG",
        id="commit-message-heredoc-1422",
    ),
    pytest.param(
        f"cat >> notes.md <<'EOF'\nappend: {AUDIT} is red / by design\nEOF",
        id="file-append-heredoc-1416",
    ),
    pytest.param(
        f"python3 - <<'PY'\nprint(open('{AUDIT}').read())\nPY", id="python-stdin-reads-1416"
    ),
    pytest.param(f'git commit -q -m "chore: never edit the auditor\'s tests in {AUDIT}"'),
    pytest.param(f"echo 'see {AUDIT}' && ls tests"),
    pytest.param(
        'gh api "repos/o/r/commits/abc/check-runs" --jq \'.check_runs[] | '
        '"\\(.conclusion // .status)\\t\\(.name)"\' | sort | uniq -c',
        id="jq-alternative-operator",
    ),
    pytest.param('grep -rln "split_segments\\|unwrap_command" tests', id="quoted-pipe"),
    pytest.param("git -C . rev-parse --short HEAD", id="git-dash-C-read"),
    pytest.param(
        f"python3 -c \"import pathlib;print(pathlib.Path('{AUDIT}').read_text())\"",
        id="python-c-read",
    ),
]


@pytest.mark.parametrize("command", PROSE)
def test_prose_naming_an_auditor_test_is_not_a_write(repo: Path, command: str) -> None:
    decision = _decide(command, repo)
    assert decision.allow, decision.reason


# -- the protections still refuse ----------------------------------------------------------

WRITES = [
    f"echo x > {AUDIT}",
    f"echo x >> {AUDIT}",
    f"cat > {AUDIT} <<'EOF'\nprose\nEOF",
    f"echo x | tee {AUDIT}",
    f"cp src/app.py {AUDIT}",
    f"mv {AUDIT} /tmp/elsewhere.py",
    f"sed -i 's/False/True/' {AUDIT}",
    f"rm {AUDIT}",
    "rm -rf tests",
    f"bash -c 'rm {AUDIT}'",
    f"bash -c \"sed -i 's/a/b/' {AUDIT}\"",
    f"bash <<'SH'\nrm {AUDIT}\nSH",
    f"echo $(rm {AUDIT})",
    f"echo `rm {AUDIT}`",
    f"python3 -c \"open('{AUDIT}', 'w').write('')\"",
    f"python3 - <<'PY'\nimport pathlib\npathlib.Path('{AUDIT}').write_text('')\nPY",
    f"git -C . checkout -- {AUDIT}",
    f"for f in {AUDIT}; do rm $f; done; rm {AUDIT}",
]


@pytest.mark.parametrize("command", WRITES)
def test_a_real_write_of_an_auditor_test_is_still_refused(repo: Path, command: str) -> None:
    decision = _decide(command, repo)
    assert not decision.allow, command
    assert "auditor-authored" in decision.reason


def test_patch_on_stdin_is_judged_like_a_patch_file(repo: Path) -> None:
    patch = (
        f"diff --git a/{AUDIT} b/{AUDIT}\n--- a/{AUDIT}\n+++ b/{AUDIT}\n"
        "@@ -1,2 +1,2 @@\n def test_red():\n-    assert False\n+    assert True\n"
    )
    decision = _decide(f"git apply <<'EOF'\n{patch}EOF", repo)
    assert not decision.allow


def test_a_cto_still_writes_only_l9(repo: Path) -> None:
    def as_cto(_sid: str | None) -> str:
        return session_role.ROLE_CTO

    def solo(_sid: str | None) -> bool:
        return False

    outside = gate.evaluate(
        "Write",
        {"file_path": str(repo / "src" / "app.py"), "content": "x"},
        cwd=repo,
        env={},
        session_id=SID,
        is_child=solo,
        role_of=as_cto,
    )
    assert not outside.allow and "CTO" in outside.reason
    inside = gate.evaluate(
        "Write",
        {"file_path": str(repo / ".l9" / "brief.md"), "content": "x"},
        cwd=repo,
        env={},
        session_id=SID,
        is_child=solo,
        role_of=as_cto,
    )
    assert inside.allow, inside.reason


# -- G7a (#1416, #1422): a path the hook may not read never crashes the gate --------------


def test_unstatable_word_is_not_expanded_and_does_not_raise(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = Path.is_dir

    def is_dir(self: Path) -> bool:
        if "proc" in self.parts:
            raise PermissionError(13, "Permission denied", str(self))
        return real(self)

    monkeypatch.setattr(Path, "is_dir", is_dir)
    decision = _decide("touch /proc/1/cwd", repo)
    assert decision.allow, decision.reason


def test_unreadable_walk_refuses_with_its_reason(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def walk(*_a: object, **_k: object) -> list[Path]:
        raise PermissionError(13, "Permission denied", "//proc/1/cwd")

    monkeypatch.setattr(session_role, "auditor_authored_under", walk)
    decision = _decide("rm -rf /", repo)
    assert not decision.allow
    assert "Permission denied" in decision.reason


def _mode_state(workspace: Path) -> None:
    state = {
        "schema": gate.MODE_STATE_SCHEMA,
        "session_id": SID,
        "contract_digest": DIGEST,
        "last_contract_digest": DIGEST,
        "last_mode": "ACTIVE",
    }
    path = workspace / gate.MODE_STATE_DIR / gate.MODE_STATE_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state), encoding="utf-8")


def _child_write(cwd: Path, rel: str) -> gate.Decision:
    return gate.evaluate(
        "Write",
        {"file_path": rel, "content": "x"},
        cwd=cwd,
        env={},
        session_id=SID,
        is_child=lambda sid: sid == SID,
        role_of=lambda _sid: "swarm_child",
    )


def test_workspace_reached_through_a_cwd_link_resolves(repo: Path, tmp_path: Path) -> None:
    """The host reports a session's cwd through a link (``/proc/<pid>/cwd``); the gate
    finds the ACTIVE workspace behind it, and refuses a workspace that is not ACTIVE."""
    _mode_state(repo)
    link = tmp_path / "cwd"
    link.symlink_to(repo)
    assert _child_write(link, "src/app.py").allow
    other = tmp_path / "inactive"
    other.mkdir()
    elsewhere = tmp_path / "cwd-other"
    elsewhere.symlink_to(other)
    refused = _child_write(elsewhere, "src/app.py")
    assert not refused.allow and "coding-agent mode is not on" in refused.reason


# -- G7d (#1390): a command bash parses is not refused as unparseable ---------------------

PARSEABLE = [
    """for n in 1 2; do python3 -c "import json;d=json.load(open('x'));print(d['a'])"; done""",
    r"""for f in a; do python3 -c "import json;print('\\')"; done""",
    r"""for f in a; do echo 'x\'; python3 -c "import json"; done""",
    r"""for f in a; do x=$(python3 -c "print(')')"); echo $x; done""",
    r"""for p in $(gh api x --jq '.[].n'); do python3 -c "import json;print(\"$p\")"; done""",
    "echo hi # it's a comment\npython3 -c 'print(1)'",
    """for c in 1; do bash -n -c 'for f in a; do python3 -c "print('"'"'\\\\'"'"')"; done'; """
    "done",
]


@pytest.mark.parametrize("command", PARSEABLE)
def test_bash_parseable_command_is_not_unparseable(command: str) -> None:
    assert command_parse.unwrap_command(command).unparseable == ()
    assert local_execution_gate.command_bypasses_publish_path(command) is None


@pytest.mark.parametrize(
    "command",
    [
        "bash -c 'echo \"unterminated",
        'bash -c "git push --force',
        "sh -c 'gh pr create",
    ],
)
def test_genuinely_unparseable_wrapper_still_fails_closed(command: str) -> None:
    assert command_parse.unwrap_command(command).unparseable
    assert local_execution_gate.command_bypasses_publish_path(command) == (
        local_execution_gate.UNPARSEABLE_WRAPPER_LABEL
    )


@pytest.mark.parametrize(
    ("command", "segments"),
    [
        ("a 'x\\' ; b", ["a 'x\\'", "b"]),
        ('a "x\\\\" ; b', ['a "x\\\\"', "b"]),
        ("a $(b; c) ; d", ["a $(b; c)", "d"]),
        ("a `b; c` ; d", ["a `b; c`", "d"]),
        ("a # c; d\ne", ["a", "e"]),
        ("a b#c ; d", ["a b#c", "d"]),
        ("a \\; b", ["a \\; b"]),
    ],
)
def test_split_segments_reads_quotes_escapes_and_substitutions(
    command: str, segments: list[str]
) -> None:
    assert command_parse.split_segments(command) == segments


# -- G7c (#1477): prose in an argument is not a command ------------------------------------


@pytest.mark.parametrize(
    "command",
    [
        'ops/scripts/note.sh --detail "never gh pr create by hand"',
        'ops/scripts/note.sh --detail "do not run make push"',
        'ops/scripts/note.sh --detail "if you gh pr create it duplicates"',
    ],
)
def test_prose_argument_is_not_a_publish(command: str) -> None:
    assert local_execution_gate.command_bypasses_publish_path(command) is None


@pytest.mark.parametrize(
    "command",
    [
        "parallel ::: 'gh pr create --fill'",
        "taskset -c 0 gh pr create --fill",
        'ops/scripts/note.sh --run="gh pr create --fill"',
        'bash -c "gh pr create --fill"',
        'ops/scripts/note.sh "please; gh pr create --fill"',
        "su -c 'make push'",
        "sudo bash -c 'make push'",
    ],
)
def test_a_wrapped_publish_is_still_refused(command: str) -> None:
    assert local_execution_gate.command_bypasses_publish_path(command) is not None


def test_wrapped_force_push_is_still_refused(tmp_path: Path) -> None:
    origin = tmp_path / "origin.git"
    work = tmp_path / "work"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(work)], check=True)
    _git(work, "config", "user.email", "agent@example.invalid")
    _git(work, "config", "user.name", "agent")
    _git(work, "remote", "add", "origin", str(origin))
    (work / "a.txt").write_text("a\n", encoding="utf-8")
    _git(work, "add", "a.txt")
    _git(work, "commit", "-q", "-m", "a")
    _git(work, "push", "-q", "origin", "main")
    reason = local_execution_gate.evaluate(
        "Bash", {"command": 'bash -c "git push --force"'}, root=work
    )
    assert reason is not None and "force" in reason.lower()


# -- G7g (#1487): a write target comes only from what the command writes --------------------


def _g7g_invocations(workspace: Path) -> list[str]:
    return [
        f"python3 ops/autonomy/cto_mode.py launch-spec --workspace {workspace}",
        f"python3 ops/scripts/validate_something.py {AUDIT}",
        f"grep -n fnmatch {AUDIT} | head -5",
        f"ops/scripts/tool.sh --workspace {workspace} --check {workspace}/tests",
    ]


def test_reported_invocations_are_admitted(repo: Path) -> None:
    for command in _g7g_invocations(repo):
        decision = _decide(command, repo)
        assert decision.allow, (command, decision.reason)


def test_verdict_does_not_depend_on_the_workspace(repo: Path, tmp_path: Path) -> None:
    """The same command gets the same verdict whether or not the directory it names holds
    auditor-authored tests."""
    empty = tmp_path / "empty"
    empty.mkdir()
    _git(empty, "init", "-q", "-b", "main")
    for target in (repo, empty):
        for cwd in (repo, empty):
            command = f"python3 ops/autonomy/cto_mode.py launch-spec --workspace {target}"
            assert _decide(command, cwd).allow, (target, cwd)


@pytest.mark.parametrize(
    "command",
    [
        f"sudo rm {AUDIT}",
        f"timeout 30 rm {AUDIT}",
        f"echo {AUDIT} | xargs rm",
        f"env X=1 sed -i 's/a/b/' {AUDIT}",
        f"perl -pi -e 's/a/b/' {AUDIT}",
        "find tests -name '*.py' -delete",
        f"touch {AUDIT}",
        f"git restore {AUDIT}",
        f"git -C . rm {AUDIT}",
        f"cat src/app.py >|{AUDIT}",
        f"python3 ops/scripts/tool.py > {AUDIT}",
    ],
)
def test_a_program_that_writes_its_arguments_is_still_judged(repo: Path, command: str) -> None:
    decision = _decide(command, repo)
    assert not decision.allow, command
