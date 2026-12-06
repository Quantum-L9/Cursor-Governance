"""Lane PR-G, addendum 1 (item 5): the binding gate's word split, directory walks, read-only
git and launch-spec.

Witnesses (batched briefs PR #1558, stacked on #1518):
- EIE CTO session_01FYrDGXxmuAZbwsn2XV6M1m, open finding ``coding-binding-gate-rglob-root``:
  a segment ``shlex`` could not close was split on whitespace, jq's ``//`` became a word,
  ``Path('//')`` named ``/`` and the walk met ``/proc/1/cwd``;
- the same CTO, friction ``eie-binding-gate-timeout``: a CTO Bash call was refused after the
  4 s budget because the gate's own ``git log`` ran long in
  ``/home/user/enrichment.inference.engine``;
- sce CTO session_01FYrDGYZTUf6LSngA5vvPMv, ``sce-launch-spec-false-positive`` (G5): launch-spec
  run from the Cursor-Governance workspace for an sce lane was refused.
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

AUDIT = "tests/test_audit.py"


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "governance"
    (root / "tests").mkdir(parents=True)
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "agent@example.invalid")
    _git(root, "config", "user.name", "agent")
    (root / AUDIT).write_text(f"# {session_role.AUDITOR_MARKER}\ndef test_x():\n    pass\n")
    (root / "tests" / "test_builder.py").write_text("def test_y():\n    pass\n")
    _git(root, "add", "tests")
    _git(root, "commit", "-q", "-m", "tests")
    return root


@pytest.fixture
def lane(tmp_path: Path) -> Path:
    root = tmp_path / "sce"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    return root


def _decide(command: str, cwd: Path, role: str = "swarm_child", **kwargs: object):
    return gate.bash_auditor_decision(command, cwd, role, session_role, **kwargs)


@pytest.fixture
def walks(monkeypatch: pytest.MonkeyPatch) -> list[Path]:
    """Every directory the gate asks session_role to scan."""
    seen: list[Path] = []
    real = session_role.auditor_authored_under

    def record(directory: Path, **kwargs: object) -> list[Path]:
        seen.append(Path(directory))
        return real(directory, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(session_role, "auditor_authored_under", record)
    return seen


# --- a quoted run stays one word when shlex cannot close the segment ------------------------


@pytest.mark.parametrize(
    ("segment", "words"),
    [
        ("jq -r '.a // .b | .c' f", ["jq", "-r", ".a // .b | .c", "f"]),
        ("echo $'it\\'s' x", ["echo", "it's", "x"]),
        ('jq \'.a // "n"\' f > "out.json', ["jq", '.a // "n"', "f", ">", "out.json"]),
        ("rm a\\ b # c", ["rm", "a b"]),
        ("echo 'unclosed // x", ["echo", "unclosed // x"]),
    ],
)
def test_tolerant_words_keep_quoted_runs_whole(segment: str, words: list[str]) -> None:
    assert gate._tolerant_words(segment) == words


@pytest.mark.parametrize(
    "command",
    [
        # The EIE shape: a jq filter with `//`, in a segment shlex cannot close.
        'gh api repos/o/r/pulls --jq \'.[] | .x // "none"\' > "pulls.json',
        "jq -r '.a // .b' f.json > \"out.json",
    ],
)
def test_jq_alternative_operator_never_names_the_root(
    repo: Path, walks: list[Path], command: str
) -> None:
    decision = _decide(command, repo)
    assert decision.allow, decision.reason
    assert all(path.resolve() != Path("/") for path in walks), walks


def test_a_quoted_test_path_in_an_unclosed_segment_is_still_judged(repo: Path) -> None:
    decision = _decide(f"rm '{AUDIT}' \"x", repo)
    assert not decision.allow and "auditor-authored" in decision.reason


# --- a directory that contains the workspace is never walked --------------------------------


@pytest.mark.parametrize("target", ["/", "//", "{parent}"])
def test_a_directory_around_the_workspace_is_refused_without_a_walk(
    repo: Path, walks: list[Path], target: str
) -> None:
    decision = _decide(f"rm -rf {target.format(parent=repo.parent)}", repo)
    assert not decision.allow
    assert "contains the workspace" in decision.reason
    assert walks == []


def test_a_directory_around_the_leading_cd_workspace_is_refused(
    repo: Path, lane: Path, walks: list[Path]
) -> None:
    decision = _decide(f"cd {lane} && rm -rf {lane.parent}", repo, role="cto")
    assert not decision.allow and "contains the workspace" in decision.reason
    assert walks == []


def test_a_directory_inside_the_workspace_is_still_scanned(repo: Path, walks: list[Path]) -> None:
    decision = _decide("rm -rf tests", repo)
    assert not decision.allow and "auditor-authored" in decision.reason
    assert walks == [repo / "tests"]


def test_another_repository_is_still_scanned(repo: Path, tmp_path: Path, walks: list[Path]) -> None:
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    decision = _decide(f"rm -rf {repo / 'tests'}", elsewhere)
    assert not decision.allow and "auditor-authored" in decision.reason
    assert walks == [repo / "tests"]


# --- read-only git never spends the authorship budget ---------------------------------------


READ_ONLY_GIT = [
    f"git log --oneline -5 -- {AUDIT}",
    "git log --stat -3 -- tests/ | head -50",
    f"git log -p -- {AUDIT} | grep -c def",
    f"git blame {AUDIT} | head",
    "git status --short tests/",
    f"git show HEAD:{AUDIT}",
    "git fetch origin main && git log origin/main --oneline -3 -- tests/",
]


@pytest.fixture
def no_authorship(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_a: object, **_k: object) -> list[Path]:
        raise session_role.AuthorshipBudgetExceeded("git log ran past the budget")

    monkeypatch.setattr(session_role, "auditor_authored_paths", refuse)
    monkeypatch.setattr(session_role, "auditor_authored_under", refuse)


@pytest.mark.usefixtures("no_authorship")
@pytest.mark.parametrize("role", ["swarm_child", "cto"])
@pytest.mark.parametrize("command", READ_ONLY_GIT)
def test_read_only_git_is_decided_without_the_budget(repo: Path, command: str, role: str) -> None:
    decision = _decide(command, repo, role=role, budget_s=0.0)
    assert decision.allow, decision.reason


@pytest.mark.usefixtures("no_authorship")
def test_a_cto_program_that_runs_git_log_is_decided_without_the_budget(repo: Path) -> None:
    # The EIE shape: the CTO's status program runs git log over a large repository.
    command = (
        "python3 - <<'P'\nimport subprocess\n"
        f"print(subprocess.run(['git', 'log', '--oneline', '--', '{AUDIT}']))\nP"
    )
    decision = _decide(command, repo, role="cto", budget_s=0.0)
    assert decision.allow, decision.reason


@pytest.mark.usefixtures("no_authorship")
def test_a_write_past_the_budget_is_still_refused(repo: Path) -> None:
    decision = _decide(f"git log -1 > {AUDIT}", repo, role="cto", budget_s=0.0)
    assert not decision.allow and "decision budget" in decision.reason


# --- launch-spec is judged the same from any workspace for any lane --------------------------


def test_launch_spec_from_the_governance_workspace_for_a_lane_repo(
    repo: Path, lane: Path, walks: list[Path]
) -> None:
    brief = repo / ".l9" / "brief.md"
    for command in (
        f"python3 ops/autonomy/cto_mode.py launch-spec --role coding-agent --lane-repo {lane} "
        f"--workspace {lane} --brief {brief} > .l9/spec.json",
        f"python3 ops/autonomy/cto_mode.py launch-spec --lane-repo {lane} --brief - <<'B'\n"
        f"Never edit {AUDIT}.\nB",
        f"cd {lane} && python3 {repo}/ops/autonomy/cto_mode.py launch-spec --lane-repo {lane} "
        f"--workspace {lane} --brief {brief}",
    ):
        for role in ("cto", "swarm_child"):
            decision = _decide(command, repo, role=role)
            assert decision.allow, (role, command[:60], decision.reason)
    assert walks == []
