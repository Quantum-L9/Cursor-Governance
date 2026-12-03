"""GV2-02: every command a publish-path refusal suggests is one the gate accepts.

A refusal on the ``make pr`` path is read by an agent that copies the command it
prints. When that command is one ``ops/autonomy/local_execution_gate.py``
refuses (a chained ``authorize-release && make pr``, a branch switch on a dirty
tree) or a step that no longer exists (a kernel ``make pr`` never runs), every
retry costs a second refusal.

Contract under test: each suggested command is printed on its own line behind a
``Run:`` marker, in the order to run it. This module collects every such line
from the three refusal sources and judges each one alone through the gate, on a
dirty tree, with an L4 release present only where the step publishes.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import l4_local  # noqa: E402
from local_execution_gate import evaluate  # noqa: E402
from worktree_isolation_gate import command_violates_worktree_isolation  # noqa: E402

SOURCES = (
    ROOT / "ops" / "scripts" / "open_pr_after_gate.sh",
    ROOT / "ops" / "autonomy" / "l4_local.py",
    ROOT / "ops" / "scripts" / "main_bound_check.py",
    ROOT / "ops" / "scripts" / "pr_preflight.sh",
)

# A ``Run:`` line ends where its string literal ends: a closing quote in the
# shell ``echo``, a quote or the next ``\n`` escape in a Python literal.
_RUN = re.compile(r"Run: ([^\"\\]+)")

# Shell expansions a refusal interpolates, bound to the value the gate sees.
_EXPANSIONS = {"${branch}": "feature-x"}

_GATE_ENV_SWITCHES = (
    "L9_LOCAL_PUSH_AUTHORIZED",
    "L9_PUBLISH_PATH_OVERRIDE",
    "L9_WORKTREE_ISOLATION",
    "L9_GIT_SWITCH_AUTHORIZED",
    "L9_GIT_DESTRUCTIVE_AUTHORIZED",
    "L9_FULL_PYTEST_AUTHORIZED",
    "PR_REMEDIATE",
    "PR_STACK",
)


def _expand(command: str) -> str:
    for token, value in _EXPANSIONS.items():
        command = command.replace(token, value)
    return command.strip()


def _run_lines(path: Path) -> list[str]:
    return [_expand(m.group(1)) for m in _RUN.finditer(path.read_text(encoding="utf-8"))]


def _all_run_lines() -> list[tuple[str, str]]:
    return [(path.name, line) for path in SOURCES for line in _run_lines(path)]


def _publishes(command: str) -> bool:
    return bool(re.search(r"\bmake\s+pr\b|\bl9\s+pr\b", command))


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def _dirty_repo(tmp_path: Path, name: str) -> Path:
    """A feature-branch repo with a modified tracked file and an untracked file."""
    root = tmp_path / name
    root.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True, capture_output=True)
    _git(root, "config", "user.email", "test@example.com")
    _git(root, "config", "user.name", "test")
    (root / "README.md").write_text("x\n", encoding="utf-8")
    _git(root, "add", "README.md")
    _git(root, "commit", "-q", "-m", "init")
    _git(root, "branch", "-M", "main")
    _git(root, "switch", "-q", "-c", "feature-x")
    (root / "README.md").write_text("x\ny\n", encoding="utf-8")
    (root / "scratch.txt").write_text("unique work\n", encoding="utf-8")
    return root


@pytest.fixture
def gate_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in _GATE_ENV_SWITCHES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("L9_L4_LOCAL_AUTONOMY", "1")


def test_every_source_carries_run_lines() -> None:
    for path in SOURCES:
        assert _run_lines(path), f"{path.name}: no Run: line — refusals must name runnable commands"


@pytest.mark.parametrize(("source", "command"), _all_run_lines())
def test_run_line_is_a_single_call(source: str, command: str) -> None:
    assert command, f"{source}: empty Run: line"
    for joiner in ("&&", "||", ";", "|"):
        assert joiner not in command, f"{source}: chained Run: line {command!r}"
    assert "<" not in command and ">" not in command, (
        f"{source}: Run: line {command!r} holds a shell redirection or <placeholder>"
    )


@pytest.mark.parametrize(("source", "command"), _all_run_lines())
def test_run_line_is_accepted_by_the_gate(
    source: str, command: str, tmp_path: Path, gate_env: None
) -> None:
    root = _dirty_repo(tmp_path, "ws")
    if _publishes(command):
        # A publish step is judged where the refusal sends the agent: after the
        # release it printed on the line before.
        l4_local.begin(root, contract_id="gv2-02")
        l4_local.authorize_release(root)
    reason = evaluate("Bash", {"command": command}, root=root)
    assert reason is None, f"{source}: gate refuses suggested {command!r}: {reason}"
    # The gate exempts git from its workflow plane, so the shared-worktree
    # verdict on a dirty tree is judged directly as well.
    iso = command_violates_worktree_isolation(command, root=root)
    assert iso is None, f"{source}: shared-worktree gate refuses {command!r}: {iso}"


def test_no_line_chains_release_or_branch_change_with_publish() -> None:
    chained = re.compile(
        r"(authorize-release|git\s+(switch|checkout))[^\n\"]*(&&|;|\|)[^\n\"]*\b(make|l9)\s+pr\b"
    )
    for path in SOURCES:
        text = path.read_text(encoding="utf-8")
        assert not chained.search(text), f"{path.name}: {chained.search(text).group(0)!r}"


def test_stale_kernel_steps_are_gone() -> None:
    text = SOURCES[0].read_text(encoding="utf-8")
    assert "kernels/Recursive Alignment" not in text
    assert "make improve" not in text


def test_branch_reuse_refusals_name_a_fresh_branch_the_gate_accepts_dirty(
    tmp_path: Path, gate_env: None
) -> None:
    text = SOURCES[0].read_text(encoding="utf-8")
    blocks = [b for b in text.split("reused_after_merge")[1:] if "Move the new commits" in b[:400]]
    assert len(blocks) == 2, "both branch-reuse refusals must carry move instructions"
    for block in blocks:
        lines = _RUN.findall(block.split("exit 1")[0].split("return 1")[0])
        assert lines[0] == "git switch -c ${branch}-followup"
        assert lines[-1] == "PR_REMEDIATE=0 make pr"
    root = _dirty_repo(tmp_path, "ws")
    command = "git switch -c feature-x-followup"
    assert evaluate("Bash", {"command": command}, root=root) is None
    assert command_violates_worktree_isolation(command, root=root) is None
    # Negative control: the switch the old text implied is refused on this tree.
    assert command_violates_worktree_isolation("git checkout main", root=root) is not None


def test_runtime_refusals_print_the_collected_lines(tmp_path: Path, gate_env: None) -> None:
    """The literal lines the test collects are what a refusal actually prints."""
    root = _dirty_repo(tmp_path, "ws")
    allowed, reason = l4_local.release_allows_remote(root, record=False)
    assert not allowed
    printed = [line.strip()[len("Run: ") :] for line in reason.splitlines() if "Run: " in line]
    assert printed == [
        "python3 ops/autonomy/l4_local.py begin",
        "python3 ops/autonomy/l4_local.py authorize-release",
    ]

    l4_local.begin(root, contract_id="gv2-02")
    _git(root, "switch", "-q", "-c", "elsewhere")
    with pytest.raises(RuntimeError, match="branch drift") as raised:
        l4_local.authorize_release(root)
    drift = [
        line.strip()[len("Run: ") :] for line in str(raised.value).splitlines() if "Run: " in line
    ]
    assert drift == [
        "python3 ops/autonomy/l4_local.py begin",
        "python3 ops/autonomy/l4_local.py authorize-release",
    ]
