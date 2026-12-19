"""Publish-path classification: `make pr` is the sanctioned route to GitHub.

L4 governs *when* remote work may happen; this governs *how*. A raw `git push`
or `gh pr create` skips the Makefile checkers entirely, so the classifier keeps
reporting it — that report is what a policy engine acts on.

Enforcement is by effect (CANONICAL_LAW §6.2.4 / §6.2.8). `git` and `gh` stay
exempt from the workflow plane, so `command_bypasses_publish_path` names a raw
push while `publish_path_workflow_deny` never denies it. What DOES deny is the
publication plane (`first_publication_gate`): a push of a branch with no open
PR — a first publication — is refused outside `make pr`; a push that advances
an open PR is the remediator path and is allowed. `make push` and the MCP
push/PR tools are not git/gh executables and stay denied at every phase.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
AUTONOMY = REPO_ROOT / "ops" / "autonomy"
if str(AUTONOMY) not in sys.path:
    sys.path.insert(0, str(AUTONOMY))

import first_publication_gate as fpg  # noqa: E402
import local_execution_gate as gate  # noqa: E402
import open_pr_probe  # noqa: E402


def _release(allowed: bool, reason: str | None = None):
    """Stub for l4_local.release_allows_remote(root, *, record=False).

    One definition on purpose: these stubs silently drifted from the real
    signature when `record` was added, and every call site that exercised the
    recording path raised TypeError instead of testing the gate. Keeping the
    shape here means the next signature change breaks one line, not eleven.
    """

    def _stub(root, *, record=False):  # noqa: ARG001 - signature parity is the point
        return (allowed, reason)

    return _stub


from first_publication_gate import (  # noqa: E402
    first_publication_verdict,
    publication_forms,
)


def _pin_scope(monkeypatch: pytest.MonkeyPatch, scope: list[str] | None = None) -> None:
    """Pin the ADR-0052 File-Scope answer for fixtures with no GitHub PR.

    These local repositories have no PR files and no GitHub remote tip, so the
    scope check would read as undeterminable and deny (X4). ``[]`` (default)
    is an in-scope push; a list of paths is scope-expanding.
    """
    pinned = [] if scope is None else scope
    monkeypatch.setattr(
        "first_publication_gate._scope_expanding_files",
        lambda root, branch, remote, source=None: list(pinned),
    )


def _open_pr(
    monkeypatch: pytest.MonkeyPatch,
    answer: bool | None,
    scope: list[str] | None = None,
) -> None:
    """Pin what GitHub would say about the pushed branch (True/False/None).

    With an open PR the gate also runs the ADR-0052 File-Scope check, which
    needs the PR's files and the remote tip -- neither exists in these local
    fixtures, and an unreadable scope now denies (X4). ``scope`` pins that
    check's answer: ``[]`` (default) is an in-scope push; a list of paths is
    scope-expanding. Tests of the scope check itself exercise it unpinned.
    """
    monkeypatch.delenv("L9_LOCAL_PUSH_AUTHORIZED", raising=False)
    monkeypatch.delenv("L9_PUBLISH_PATH_RECEIPT", raising=False)
    monkeypatch.setattr(
        open_pr_probe, "open_pr_for_branch", lambda root, branch, remote="origin": answer
    )
    _pin_scope(monkeypatch, scope)


BYPASSES = [
    ("git push origin main", "git push"),
    ("git push -u origin HEAD", "git push"),
    ("gh pr create --title t --body b", "gh pr create"),
    ("gh pr edit 12 --body b", "gh pr edit"),
    ("make push", "make push"),
    ("cd /tmp/repo && git push origin main", "git push"),
    ("bash -c 'git push origin main'", "git push"),
]

SANCTIONED = [
    "make pr",
    "PR_REMEDIATE=0 make pr",
    "make -C /root/.cursor-governance pr",
    "make pr WS=/home/user/Cursor-Governance",
    "PR_REMEDIATE=0 PR_BASE=main make pr",
]

INERT = [
    "git status",
    "git log --oneline -5",
    "echo 'git push origin main'",
    "grep -rn 'gh pr create' ops/",
    "make test",
]


@pytest.mark.parametrize(("command", "expected"), BYPASSES)
def test_raw_publish_is_reported(command: str, expected: str) -> None:
    assert gate.command_bypasses_publish_path(command) == expected


@pytest.mark.parametrize("command", SANCTIONED)
def test_make_pr_is_never_reported(command: str) -> None:
    assert gate.command_bypasses_publish_path(command) is None


@pytest.mark.parametrize("command", INERT)
def test_inert_commands_are_not_reported(command: str) -> None:
    """Quoted text and read-only commands are data, never a publish attempt."""
    assert gate.command_bypasses_publish_path(command) is None


MAKE_PR_FORMS = [
    "make pr",
    "PR_REMEDIATE=0 make pr",
    "make -C /root/.cursor-governance pr",
    "make pr WS=/home/user/Cursor-Governance",
    "make -j 4 pr",
    "/usr/bin/make pr",
]

NOT_MAKE_PR = [
    "OPEN_PR=0 make pr",
    "make push",
    "make test",
    "make definitely-not-a-real-target",
    "git push origin main",
    "",
]


@pytest.mark.parametrize("command", MAKE_PR_FORMS)
def test_is_make_pr_accepts_real_invocations(command: str) -> None:
    assert gate.is_make_pr(command) is True


@pytest.mark.parametrize("command", NOT_MAKE_PR)
def test_is_make_pr_rejects_other_goals(command: str) -> None:
    """An unrecognized Make goal is not the sanctioned publication path."""
    assert gate.is_make_pr(command) is False


class TestMakeGoalsAreExactTokens:
    """Exact token parsing keeps unrelated Make goals out of the publication path."""

    def test_removed_goal_is_not_a_remote_mutation(self) -> None:
        assert gate.command_is_remote_mutation("make definitely-not-a-real-target") is False
        assert gate.command_bypasses_publish_path("make definitely-not-a-real-target") is None

    def test_removed_goal_passes_the_gate_without_a_release_receipt(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("L9_LOCAL_PUSH_AUTHORIZED", raising=False)
        monkeypatch.setenv("L9_L4_LOCAL_AUTONOMY", "1")
        monkeypatch.setattr(gate, "release_allows_remote", _release(False, "L4 denied"))
        assert (
            gate.evaluate("Bash", {"command": "make definitely-not-a-real-target"}, root=tmp_path)
            is None
        )

    @pytest.mark.parametrize(
        "command",
        ["make pr", "make push", "PR_REMEDIATE=0 make pr", "make -C /tmp/repo pr"],
    )
    def test_real_publish_goals_still_classify(self, command: str) -> None:
        assert gate.command_is_remote_mutation(command) is True

    def test_dash_c_publish_was_previously_missed(self) -> None:
        """`make -C <path> pr` never matched `\\bmake\\s+pr\\b` — a fail-open hole.

        The old regex needed `pr` right after `make`, so a publish run against
        another checkout skipped the L4 receipt check entirely.
        """
        assert gate.command_is_remote_mutation("make -C /tmp/repo pr") is True
        assert gate.is_make_pr("make -C /tmp/repo pr") is True

    def test_goal_lists_are_scanned_whole(self) -> None:
        """`make definitely-not-a-real-target pr` runs both goals, so the publish must be seen."""
        assert gate.is_make_pr("make definitely-not-a-real-target pr") is True
        assert gate.command_is_remote_mutation("make definitely-not-a-real-target pr") is True
        assert gate.make_goals("make definitely-not-a-real-target pr") == (
            "definitely-not-a-real-target",
            "pr",
        )

    @pytest.mark.parametrize(
        "command",
        [
            "make test",
            "make lint",
            "make improve",
            "make start",
            "make definitely-not-a-real-target",
        ],
    )
    def test_local_goals_are_never_remote(self, command: str) -> None:
        assert gate.command_is_remote_mutation(command) is False

    def test_non_make_segments_have_no_goals(self) -> None:
        assert gate.make_goals("git push origin main") == ()
        assert gate.make_goals("") == ()


class TestMakeDryRunIsNotPublication:
    """`make -n pr` prints the ceremony; it runs no recipe, so it publishes nothing.

    The gate used to treat every option as inert and refused `make -n pr` as a
    mid-execution publish (EIE PR #259 governance handoff).
    """

    @pytest.mark.parametrize(
        "command",
        [
            "make -n pr",
            "make --dry-run pr",
            "make --just-print pr",
            "make --recon pr",
            "make -q pr",
            "make --question pr",
            "make -sn pr",
            "make -C /root/.cursor-governance -n pr WS=/home/user/repo",
            "PR_REMEDIATE=0 make -n -C /tmp/repo pr",
        ],
    )
    def test_dry_run_forms_are_not_publication(self, command: str) -> None:
        assert gate.is_make_pr(command) is False
        assert gate.command_is_remote_mutation(command) is False

    @pytest.mark.parametrize(
        "command",
        [
            # `-C n` is a directory argument, not the dry-run flag.
            "make -C n pr",
            "make -Cn pr",
            "make -j4 pr",
            # An environment-supplied flag is invisible here: fail closed.
            "MAKEFLAGS=n make pr",
            "make pr MAKEFLAGS=n",
            "make --no-print-directory pr",
            # After `--` GNU make reads `-n` as a target, so `pr` runs (Codex P1, #798).
            "make pr -- -n",
            "make -- -n pr",
            "make -C /tmp/repo pr -- --dry-run",
        ],
    )
    def test_look_alikes_still_publish(self, command: str) -> None:
        assert gate.is_make_pr(command) is True
        assert gate.command_is_remote_mutation(command) is True

    def test_dry_run_pr_passes_the_gate_without_a_release_receipt(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("L9_LOCAL_PUSH_AUTHORIZED", raising=False)
        monkeypatch.setenv("L9_L4_LOCAL_AUTONOMY", "1")
        monkeypatch.setattr(gate, "release_allows_remote", _release(False, "L4 denied"))
        assert gate.evaluate("Bash", {"command": "make -n pr"}, root=tmp_path) is None


def _recipe_blocks(makefile: Path) -> dict[str, list[tuple[list[str], list[str]]]]:
    """Every rule in *makefile*: target -> [(prerequisites, recipe lines)]."""
    rules: dict[str, list[tuple[list[str], list[str]]]] = {}
    current: list[str] | None = None
    for line in makefile.read_text(encoding="utf-8").splitlines():
        if line.startswith("\t"):
            if current is not None:
                current.append(line[1:])
            continue
        current = None
        head, sep, rest = line.partition(":")
        if not sep or rest.startswith("=") or head.startswith(("#", " ")) or "=" in head:
            continue
        prereqs = rest.split("#", 1)[0].split()
        if prereqs[:1] == ["export"]:
            continue
        recipe: list[str] = []
        for target in head.split():
            rules.setdefault(target, []).append((prereqs, recipe))
        current = recipe
    return rules


def test_pr_chain_has_no_line_that_runs_under_dry_run() -> None:
    """GNU make still runs `+` lines and $(MAKE) lines under -n / -q.

    The dry-run exemption above is sound only while the `pr` chain has neither.
    If a prerequisite or one of those lines is added, this test fails and the
    exemption must be re-justified.
    """
    rules = _recipe_blocks(REPO_ROOT / "ops" / "make" / "publish.mk")
    assert rules.get("pr"), "pr rule not found in ops/make/publish.mk"
    prereqs = {p for prereq_list, _ in rules["pr"] for p in prereq_list}
    assert prereqs == {"pr-preflight"}, prereqs
    for target in ("pr", "pr-preflight"):
        for _, recipe in rules[target]:
            for line in recipe:
                stripped = line.lstrip("@- ")
                assert not stripped.startswith("+"), (target, line)
                assert "$(MAKE)" not in line and "${MAKE}" not in line, (target, line)


def test_publish_matcher_is_linear_not_exponential() -> None:
    """Regression: CodeQL py/redos on PR #168.

    The matcher runs inside a PreToolUse gate on every shell command, so input
    that merely *looks* like flags must not be able to stall it. The original
    regex took ~9.8 s at n=18 and ~455 s at n=22 on this input; a linear scan
    stays in microseconds. The bound is loose enough not to flake on a busy
    runner but far below any exponential curve.
    """
    import time

    evil = "make" + " -! -!" * 22 + " X"
    start = time.perf_counter()
    assert gate.is_make_pr(evil) is False
    assert time.perf_counter() - start < 1.0


def test_heredoc_body_is_data_not_a_push() -> None:
    command = "cat <<'EOF'\ngit push origin main\nEOF"
    assert gate.command_bypasses_publish_path(command) is None


def test_non_git_publish_bypass_stays_denied(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """L4 authorization is not a licence to skip the checkers.

    `make push` reaches GitHub without running them and is not a git/gh
    executable, so the gate still denies it even when release is authorized.
    """
    monkeypatch.delenv(gate.PUBLISH_PATH_OVERRIDE_ENV, raising=False)
    monkeypatch.setattr(gate, "release_allows_remote", _release(True))

    reason = gate.evaluate("Bash", {"command": "make push"}, root=tmp_path)
    assert reason is not None
    assert "make pr" in reason

    # ...while the sanctioned path is untouched by this rule.
    assert gate.evaluate("Bash", {"command": "PR_REMEDIATE=0 make pr"}, root=tmp_path) is None


def test_raw_git_push_is_reported_and_first_publication_is_denied(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Audit R1: a push of a branch with no open PR skips every checker.

    The classifier still names it, the workflow plane still does not deny it,
    and the publication plane refuses it with the sanctioned route named.
    """
    monkeypatch.delenv(gate.PUBLISH_PATH_OVERRIDE_ENV, raising=False)
    monkeypatch.setattr(gate, "release_allows_remote", _release(False, "L4 denied"))
    _open_pr(monkeypatch, False)

    assert gate.command_bypasses_publish_path("git push origin main") == "git push"
    assert gate.publish_path_workflow_deny("git push origin main") is None
    reason = gate.evaluate("Bash", {"command": "git push origin main"}, root=tmp_path)
    assert reason is not None
    assert "FIRST publication" in reason
    assert "make pr" in reason


def test_gh_pr_create_is_always_a_first_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _open_pr(monkeypatch, True)  # even an open PR elsewhere does not make this remediation
    reason = gate.evaluate("Bash", {"command": "gh pr create --title t --body b"}, root=tmp_path)
    assert reason is not None
    assert "gh pr create" in reason


def test_undeterminable_open_pr_state_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No gh / no network / no remote: the collision state is unknown, so deny (E6)."""
    _open_pr(monkeypatch, None)
    reason = gate.evaluate("Bash", {"command": "git push origin HEAD"}, root=tmp_path)
    assert reason is not None
    assert "undeterminable" in reason


@pytest.mark.parametrize(
    "command",
    [
        "git push --dry-run origin HEAD",
        "git push origin --delete old-branch",
        "git push origin :old-branch",
        "gh pr edit 12 --body b",
        "git fetch origin && git status",
    ],
)
def test_non_publishing_git_forms_never_reach_the_probe(
    command: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Deletes, dry runs and PR edits publish nothing (a delete answers to guardrails)."""

    def explode(root, branch, remote="origin"):  # noqa: ANN001
        raise AssertionError("probe must not run for a non-publication")

    monkeypatch.delenv("L9_LOCAL_PUSH_AUTHORIZED", raising=False)
    monkeypatch.setattr(open_pr_probe, "open_pr_for_branch", explode)
    assert first_publication_verdict(command, root=tmp_path) is None


def test_push_breakglass_waives_the_publication_plane(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _open_pr(monkeypatch, False)
    monkeypatch.setenv("L9_LOCAL_PUSH_AUTHORIZED", "incident-42")
    assert gate.evaluate("Bash", {"command": "git push origin HEAD"}, root=tmp_path) is None


def test_mcp_push_tools_denied_even_when_release_authorized(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(gate.PUBLISH_PATH_OVERRIDE_ENV, raising=False)
    monkeypatch.setattr(gate, "release_allows_remote", _release(True))
    for tool in ("mcp__github__create_pull_request", "mcp__github__push_files"):
        reason = gate.evaluate(tool, {}, root=tmp_path)
        assert reason is not None, tool
        assert "make pr" in reason


REMEDIATOR_GIT_COMMANDS = [
    "git push origin HEAD",
    "git push -u origin HEAD",
    "git push origin HEAD | tail -8",
    "make precommit-repo && git push origin HEAD",
    "PR_BASE=origin/main make precommit-repo && git push",
    # G01: the cd target is the repository the push is judged in, so it must exist.
    "cd {repo} && make precommit-repo && git push origin HEAD",
    "gh pr edit 12 --body b",
    "git status && git fetch origin && git push origin HEAD",
]


@pytest.mark.parametrize("command", REMEDIATOR_GIT_COMMANDS)
def test_remediator_git_push_of_an_open_pr_is_not_denied(
    command: str, stacked_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """F-14 Allow + remediator velocity: advancing an OPEN PR is not a deny.

    Bare ``git push``, a pipe, and ``make precommit-repo && git push`` must
    share one verdict, and L4 does not gate the remediation push. Classifiers
    still name the raw publish.
    """
    monkeypatch.delenv(gate.PUBLISH_PATH_OVERRIDE_ENV, raising=False)
    monkeypatch.setattr(gate, "release_allows_remote", _release(False, "L4 denied"))
    _open_pr(monkeypatch, True)
    command = command.format(repo=stacked_repo)
    assert gate.evaluate("Bash", {"command": command}, root=stacked_repo) is None
    assert gate.publish_path_workflow_deny(command) is None


def test_scope_expanding_push_of_an_open_pr_is_denied(
    stacked_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0052: touching new files outside the PR's scope requires make pr."""
    monkeypatch.delenv(gate.PUBLISH_PATH_OVERRIDE_ENV, raising=False)
    monkeypatch.setattr(gate, "release_allows_remote", _release(False, "L4 denied"))
    _open_pr(monkeypatch, True)
    # mock _scope_expanding_files so diff shows an unexpected new file
    monkeypatch.setattr(
        "first_publication_gate._scope_expanding_files",
        lambda root, branch, remote, source=None: ["new_unrelated_module.py"],
    )
    reason = gate.evaluate("Bash", {"command": "git push origin HEAD"}, root=stacked_repo)
    assert reason is not None
    assert "ADR-0052" in reason
    assert "new_unrelated_module.py" in reason


@pytest.mark.parametrize("command", REMEDIATOR_GIT_COMMANDS)
def test_the_same_forms_are_denied_when_no_pr_is_open(
    command: str, stacked_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The verdict depends on the branch's PR state, never on the command's shape."""
    monkeypatch.delenv(gate.PUBLISH_PATH_OVERRIDE_ENV, raising=False)
    monkeypatch.setattr(gate, "release_allows_remote", _release(False, "L4 denied"))
    _open_pr(monkeypatch, False)
    command = command.format(repo=stacked_repo)
    reason = gate.evaluate("Bash", {"command": command}, root=stacked_repo)
    if "gh pr edit" in command:
        assert reason is None  # editing an existing PR publishes nothing
    else:
        assert reason is not None and "FIRST publication" in reason


def test_piped_git_push_matches_bare_verdict(
    stacked_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(gate.PUBLISH_PATH_OVERRIDE_ENV, raising=False)
    monkeypatch.setattr(gate, "release_allows_remote", _release(False, "L4 denied"))
    for answer in (True, False):
        _open_pr(monkeypatch, answer)
        bare = gate.evaluate("Bash", {"command": "git push origin HEAD"}, root=stacked_repo)
        piped = gate.evaluate(
            "Bash", {"command": "git push origin HEAD | tail -1"}, root=stacked_repo
        )
        assert (bare is None) is answer
        assert piped == bare


def test_cursor_shell_allows_remediator_git_push(
    stacked_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cursor beforeShellExecution allows in-scope bare git push when a PR is open."""
    monkeypatch.delenv(gate.PUBLISH_PATH_OVERRIDE_ENV, raising=False)
    monkeypatch.setattr(gate, "release_allows_remote", _release(False, "L4 denied"))
    _open_pr(monkeypatch, True)
    monkeypatch.setattr(gate, "workspace_from_event", lambda event: stacked_repo)
    monkeypatch.setattr(gate, "effective_root", lambda command, root: root)
    monkeypatch.setattr(gate, "command_requires_human", lambda command, root=None: None)
    monkeypatch.setattr(
        gate, "command_violates_worktree_isolation", lambda command, root=None: None
    )

    class _Stdin:
        def read(self) -> str:
            return '{"command": "PR_BASE=origin/main make precommit-repo && git push origin HEAD"}'

    class _Capture:
        def __init__(self) -> None:
            self.parts: list[str] = []

        def write(self, chunk: str) -> int:
            self.parts.append(chunk)
            return len(chunk)

        def flush(self) -> None:
            return None

    captured = _Capture()
    monkeypatch.setattr(sys, "stdin", _Stdin())
    monkeypatch.setattr(sys, "stdout", captured)
    assert gate.main_cursor_shell() == 0
    payload = json.loads("".join(captured.parts))
    assert payload["permission"] == "allow"


def test_cursor_shell_denies_a_first_publication_push(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The all-git payload short-circuit must not wave a first publication through."""
    _open_pr(monkeypatch, False)
    monkeypatch.setattr(gate, "workspace_from_event", lambda event: tmp_path)
    monkeypatch.setattr(gate, "effective_root", lambda command, root: root)
    monkeypatch.setattr(gate, "command_requires_human", lambda command, root=None: None)
    verdict, reason = gate.cursor_shell_verdict('{"command": "git push -u origin HEAD"}')
    assert verdict == "deny"
    assert reason is not None and "FIRST publication" in reason


def test_standing_override_env_is_inert(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A pasted L9_PUBLISH_PATH_OVERRIDE string must not widen the publish plane."""
    monkeypatch.setenv(gate.PUBLISH_PATH_OVERRIDE_ENV, "incident-1234")
    monkeypatch.delenv("L9_PUBLISH_PATH_RECEIPT", raising=False)
    monkeypatch.setattr(gate, "release_allows_remote", _release(True))
    reason = gate.evaluate("Bash", {"command": "make push"}, root=tmp_path)
    assert reason is not None
    assert "make push" in reason


def test_human_override_restores_prior_behaviour(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Breakglass is a scoped expiring receipt, and hands control back to L4.

    Exercised through `make push`: git/gh never reach the publish-path rule at
    all now, so the override's remaining subject is the non-git bypass forms.
    """
    from breakglass_receipt import write_receipt

    receipt = tmp_path / "publish-path-override.json"
    write_receipt(issuer="ops", reason="incident-1234", hours=2, path=receipt)
    monkeypatch.setenv("L9_PUBLISH_PATH_RECEIPT", str(receipt))
    monkeypatch.setattr(gate, "release_allows_remote", _release(True))
    assert gate.evaluate("Bash", {"command": "make push"}, root=tmp_path) is None

    # Override does not bypass L4 itself — an unauthorized workspace still denies.
    monkeypatch.setattr(gate, "release_allows_remote", _release(False, "L4 denied"))
    assert gate.evaluate("Bash", {"command": "make push"}, root=tmp_path) == "L4 denied"


# --------------------------------------------------------------------------
# Audit F1 (l9-pr-audit...pr553.582a9b3): every publication effect is judged
# --------------------------------------------------------------------------


def _open_pr_by_branch(monkeypatch: pytest.MonkeyPatch, open_branches: set[str]) -> None:
    """Pin the PR state per pushed branch, so a multi-ref push is judged per ref."""
    monkeypatch.delenv("L9_LOCAL_PUSH_AUTHORIZED", raising=False)
    monkeypatch.delenv("L9_PUBLISH_PATH_RECEIPT", raising=False)
    monkeypatch.setattr(
        open_pr_probe,
        "open_pr_for_branch",
        lambda root, branch, remote="origin": branch in open_branches,
    )
    _pin_scope(monkeypatch)


def test_publication_forms_enumerate_every_push_refspec() -> None:
    forms = publication_forms("git push origin feat-open feat-new")
    assert [form["branch"] for form in forms] == ["feat-open", "feat-new"]
    forms = publication_forms("git push -u origin HEAD:refs/heads/new +topic:other :gone")
    assert [form["branch"] for form in forms] == ["new", "other"]
    assert publication_forms("git push origin --delete feat-a feat-b") == []
    assert publication_forms("git push -o ci.skip origin feat-a") == [
        {
            "remote": "origin",
            "branch": "feat-a",
            "whole_repo": None,
            "source": "feat-a",
            "form": "git push",
            "named_root": None,
            "git_dir": None,
            "work_tree": None,
        }
    ]


def test_multi_ref_push_is_denied_when_any_ref_is_a_first_publication(
    stacked_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A remediation ref must not smuggle an unpublished ref past the plane."""
    _open_pr_by_branch(monkeypatch, {"feat-open"})
    reason = gate.evaluate(
        "Bash", {"command": "git push origin feat-open feat-new"}, root=stacked_repo
    )
    assert reason is not None
    assert "FIRST publication" in reason and "'feat-new'" in reason
    # Order does not matter: the unpublished ref first is denied too.
    reason = gate.evaluate(
        "Bash", {"command": "git push origin feat-new feat-open"}, root=stacked_repo
    )
    assert reason is not None and "'feat-new'" in reason


def test_multi_ref_push_of_only_open_prs_stays_remediation(
    stacked_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _open_pr_by_branch(monkeypatch, {"feat-open", "feat-open-2"})
    assert (
        gate.evaluate(
            "Bash", {"command": "git push origin feat-open feat-open-2"}, root=stacked_repo
        )
        is None
    )


def test_refspec_destination_is_the_branch_that_is_probed(
    stacked_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    probed: list[str] = []

    def probe(root, branch, remote="origin"):  # noqa: ANN001
        probed.append(branch)
        return branch == "new"

    monkeypatch.delenv("L9_LOCAL_PUSH_AUTHORIZED", raising=False)
    monkeypatch.setattr(open_pr_probe, "open_pr_for_branch", probe)
    _pin_scope(monkeypatch)
    assert (
        gate.evaluate("Bash", {"command": "git push origin HEAD:refs/heads/new"}, root=stacked_repo)
        is None
    )
    assert probed == ["new"]


@pytest.mark.parametrize(
    "command",
    [
        "gh -R Quantum-L9/Cursor-Governance pr create --fill",
        "gh --repo Quantum-L9/Cursor-Governance pr create --title t --body b",
        "gh --repo=Quantum-L9/Cursor-Governance pr create --fill",
        "gh -R o/r pr create",
        "cd /tmp/repo && gh -R o/r pr create --fill",
    ],
)
def test_gh_pr_create_is_denied_wherever_the_repo_option_sits(
    command: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _open_pr(monkeypatch, True)
    assert publication_forms(command) == [{"form": "gh pr create"}]
    reason = gate.evaluate("Bash", {"command": command}, root=tmp_path)
    assert reason is not None and "gh pr create" in reason


@pytest.mark.parametrize(
    "command",
    [
        "gh -R o/r pr list",
        "gh -R o/r pr view 12",
        "gh --repo o/r pr edit 12 --body b",
        "gh -R o/r api repos/o/r/pulls",
    ],
)
def test_gh_read_and_edit_forms_with_the_repo_option_stay_allowed(
    command: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _open_pr(monkeypatch, False)
    assert publication_forms(command) == []
    assert gate.evaluate("Bash", {"command": command}, root=tmp_path) is None


# --------------------------------------------------------------------------
# Audit F2 (PR #553 re-audit): the repository git targets and alias effects
# --------------------------------------------------------------------------


def _git(repo: Path, *args: str) -> None:
    import subprocess

    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@pytest.fixture
def other_repo(tmp_path: Path) -> Path:
    """A second repository whose branch has NO open PR, beside the ambient one."""
    repo = tmp_path / "other"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "test")
    (repo / "README.md").write_text("y\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-m", "init")
    _git(repo, "checkout", "-b", "new-branch")
    return repo


def _open_pr_by_root(
    monkeypatch: pytest.MonkeyPatch, open_root: Path, probed: list[tuple[Path, str]]
) -> None:
    """Every branch of ``open_root`` has an open PR; every other repository has none."""
    monkeypatch.delenv("L9_LOCAL_PUSH_AUTHORIZED", raising=False)
    monkeypatch.delenv("L9_PUBLISH_PATH_RECEIPT", raising=False)

    def probe(root, branch, remote="origin"):  # noqa: ANN001
        probed.append((Path(root).resolve(), branch))
        return Path(root).resolve() == open_root.resolve()

    monkeypatch.setattr(open_pr_probe, "open_pr_for_branch", probe)
    _pin_scope(monkeypatch)


def _selector_commands(other: Path) -> list[str]:
    return [
        f"git --git-dir={other}/.git push origin new-branch",
        f"git --git-dir {other}/.git push origin new-branch",
        f"git --work-tree={other} --git-dir={other}/.git push origin new-branch",
        f"git --work-tree {other} push origin new-branch",
        f"GIT_DIR={other}/.git git push origin new-branch",
        f"GIT_WORK_TREE={other} GIT_DIR={other}/.git git push origin new-branch",
        f"git -C {other} push origin new-branch",
        f"git -C {other.parent} -C other push origin new-branch",
    ]


def test_repository_selector_binds_the_probe_to_the_targeted_repository(
    stacked_repo: Path, other_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """F2 negative 1: the ambient repo has an open PR; the selected one does not → DENY.

    The probe must be asked about the repository the command acts on. Before
    F2 the selectors were parsed but never bound, so the ambient checkout's
    open PR authorized a first publication of another repository's branch.
    """
    for command in _selector_commands(other_repo):
        probed: list[tuple[Path, str]] = []
        _open_pr_by_root(monkeypatch, stacked_repo, probed)
        reason = gate.evaluate("Bash", {"command": command}, root=stacked_repo)
        assert reason is not None and "FIRST publication" in reason, command
        assert "'new-branch'" in reason, command
        assert probed == [(other_repo.resolve(), "new-branch")], command


def test_same_repository_push_of_an_open_pr_stays_allowed_with_or_without_selector(
    stacked_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """F2 negative 4 / P1: advancing an open PR of the same repository is remediation."""
    for command in (
        "git push origin feat/l4-stack",
        "git push",
        f"git -C {stacked_repo} push origin feat/l4-stack",
        f"git --git-dir={stacked_repo}/.git push origin feat/l4-stack",
        f"GIT_DIR={stacked_repo}/.git git push origin feat/l4-stack",
        f"git --work-tree={stacked_repo} push origin feat/l4-stack",
    ):
        probed: list[tuple[Path, str]] = []
        _open_pr_by_root(monkeypatch, stacked_repo, probed)
        assert gate.evaluate("Bash", {"command": command}, root=stacked_repo) is None, command
        assert probed == [(stacked_repo.resolve(), "feat/l4-stack")], command
        assert probed == [(stacked_repo.resolve(), "feat/l4-stack")], command


@pytest.mark.parametrize(
    "command",
    [
        "git --git-dir=/nonexistent/repo/.git push origin feat/l4-stack",
        "git --work-tree=/nonexistent/tree push origin feat/l4-stack",
        "git -C /nonexistent push origin feat/l4-stack",
        "GIT_DIR=/nonexistent/.git git push origin feat/l4-stack",
        "git --git-dir=$OTHER/.git push origin feat/l4-stack",
        "git -C $(mktemp -d) push origin feat/l4-stack",
        "git --work-tree=~/repos/*/x push origin feat/l4-stack",
    ],
)
def test_unresolvable_repository_selector_fails_closed(
    command: str, stacked_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """F2 negative 3: a selector that cannot be pinned never falls back to the ambient repo."""
    probed: list[tuple[Path, str]] = []
    _open_pr_by_root(monkeypatch, stacked_repo, probed)
    reason = gate.evaluate("Bash", {"command": command}, root=stacked_repo)
    assert reason is not None and "could not be resolved" in reason
    assert probed == []


@pytest.mark.parametrize(
    "command",
    [
        "git -c alias.p=push p origin new-branch",
        "git -c alias.p=push -c color.ui=never p origin new-branch",
        "git -c alias.a=b -c alias.b=push a origin new-branch",
        "git -c 'alias.p=push -u' p origin new-branch",
        "git -c alias.p=push p -u origin HEAD:refs/heads/new-branch",
    ],
)
def test_alias_mediated_first_publication_is_denied(
    command: str, stacked_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """F2 negative 2: `git -c alias.p=push p …` is a push and is judged as one."""
    _open_pr_by_branch(monkeypatch, {"feat/l4-stack"})
    forms = publication_forms(command, root=stacked_repo)
    assert [form["branch"] for form in forms] == ["new-branch"]
    reason = gate.evaluate("Bash", {"command": command}, root=stacked_repo)
    assert reason is not None and "FIRST publication" in reason and "'new-branch'" in reason


def test_configured_alias_is_resolved_in_the_targeted_repository(
    stacked_repo: Path, other_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An alias from git config is a push too — read from the repository git would use."""
    _git(other_repo, "config", "alias.pu", "push")
    probed: list[tuple[Path, str]] = []
    _open_pr_by_root(monkeypatch, stacked_repo, probed)
    # The ambient repo has no such alias: `git pu` there is an unknown command.
    assert publication_forms("git pu origin new-branch", root=stacked_repo) == []
    assert gate.evaluate("Bash", {"command": "git pu origin new-branch"}, root=stacked_repo) is None
    # Selected repo defines it: the alias expands to a push of a branch with no PR.
    command = f"git -C {other_repo} pu origin new-branch"
    reason = gate.evaluate("Bash", {"command": command}, root=stacked_repo)
    assert reason is not None and "'new-branch'" in reason
    assert probed == [(other_repo.resolve(), "new-branch")]


def test_alias_mediated_push_of_an_open_pr_stays_remediation(
    stacked_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _open_pr_by_branch(monkeypatch, {"feat/l4-stack"})
    assert (
        gate.evaluate(
            "Bash", {"command": "git -c alias.p=push p origin feat/l4-stack"}, root=stacked_repo
        )
        is None
    )


@pytest.mark.parametrize(
    "command",
    [
        "git -c alias.s=status s",
        "git -c alias.l='log --oneline' l -5",
        "git -c alias.p=push status",
        "git lfs push origin main",
        "git -c alias.p=push p --dry-run origin new-branch",
        "git -c alias.p=push p origin --delete new-branch",
    ],
)
def test_aliases_that_do_not_publish_never_reach_the_probe(
    command: str, stacked_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    probed: list[tuple[Path, str]] = []
    _open_pr_by_root(monkeypatch, stacked_repo, probed)
    assert publication_forms(command, root=stacked_repo) == []
    assert gate.evaluate("Bash", {"command": command}, root=stacked_repo) is None
    assert probed == []


@pytest.mark.parametrize(
    "command",
    [
        "git -c 'alias.p=!git push origin new-branch' p",
        "git -c 'alias.x=!sh -c \"git push\"' x",
        "git -c alias.a=b -c alias.b=c -c alias.c=d -c alias.d=e -c alias.e=push a origin x",
    ],
)
def test_shell_or_unbounded_alias_is_undeterminable_and_denied(
    command: str, stacked_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """F2 negative 3: an alias whose effect cannot be read fails closed."""
    probed: list[tuple[Path, str]] = []
    _open_pr_by_root(monkeypatch, stacked_repo, probed)
    forms = publication_forms(command, root=stacked_repo)
    assert len(forms) == 1 and forms[0]["undeterminable"]
    reason = gate.evaluate("Bash", {"command": command}, root=stacked_repo)
    assert reason is not None and "undeterminable" in reason
    assert probed == []


def test_send_pack_is_a_first_publication(
    stacked_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    probed: list[tuple[Path, str]] = []
    _open_pr_by_root(monkeypatch, stacked_repo, probed)
    command = "git send-pack git@github.com:o/r.git refs/heads/feat/l4-stack"
    assert publication_forms(command, root=stacked_repo)[0]["form"] == "git send-pack"
    reason = gate.evaluate("Bash", {"command": command}, root=stacked_repo)
    assert reason is not None and "send-pack" in reason
    assert probed == []


def test_f1_closures_hold_under_f2(
    stacked_repo: Path, other_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """F2 negative 5: multi-ref and gh -R/--repo pr create remain closed."""
    _open_pr_by_branch(monkeypatch, {"feat-open"})
    reason = gate.evaluate(
        "Bash",
        {"command": f"git -C {other_repo} push origin feat-open feat-new"},
        root=stacked_repo,
    )
    assert reason is not None and "'feat-new'" in reason
    reason = gate.evaluate(
        "Bash", {"command": "git -c alias.p=push p origin feat-open feat-new"}, root=stacked_repo
    )
    assert reason is not None and "'feat-new'" in reason
    for command in (
        "gh -R o/r pr create --fill",
        f"cd {other_repo} && gh --repo=o/r pr create --fill",
    ):
        reason = gate.evaluate("Bash", {"command": command}, root=stacked_repo)
        assert reason is not None and "gh pr create" in reason, command


@pytest.mark.parametrize(
    "command",
    [
        "git push origin agent/x 2>&1 | tail -3",
        "git push origin agent/x >/dev/null 2>&1",
        "git push origin agent/x > push.log",
        "git push -u origin agent/x 2> err.log",
        "git push &>log origin agent/x",
        "git push origin agent/x >> push.log 2>&1",
    ],
)
def test_a_redirection_is_never_read_as_a_push_refspec(command: str) -> None:
    """#710: shlex keeps `2>&1` / `>` as words; they are the shell's, not git's."""
    assert [form["branch"] for form in publication_forms(command)] == ["agent/x"]


# --- G01 (CG-GOV-FRICTION T7): a leading `cd` names the repository a push acts on ---


def test_cd_into_another_repository_binds_the_probe_to_that_repository(
    stacked_repo: Path, other_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Session root A has an open PR; `cd B && git push` publishes B's branch → judged in B."""
    command = f"cd {other_repo} && git push -u origin new-branch"
    assert [form["named_root"] for form in publication_forms(command, root=stacked_repo)] == [
        str(other_repo.resolve())
    ]
    probed: list[tuple[Path, str]] = []
    _open_pr_by_root(monkeypatch, stacked_repo, probed)
    reason = gate.evaluate("Bash", {"command": command}, root=stacked_repo)
    assert reason is not None and "FIRST publication" in reason and "'new-branch'" in reason
    assert probed == [(other_repo.resolve(), "new-branch")]


def test_cd_into_the_repository_with_the_open_pr_is_judged_there(
    stacked_repo: Path, other_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The wrongly-denied direction: session root has no PR, the cd target does."""
    command = f"cd {stacked_repo} && make precommit-repo && git push origin feat/l4-stack"
    probed: list[tuple[Path, str]] = []
    _open_pr_by_root(monkeypatch, stacked_repo, probed)
    assert gate.evaluate("Bash", {"command": command}, root=other_repo) is None
    assert probed == [(stacked_repo.resolve(), "feat/l4-stack")]


def test_relative_dash_c_after_cd_resolves_from_the_cd_target(
    stacked_repo: Path, other_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    command = f"cd {other_repo.parent} && git -C {other_repo.name} push origin new-branch"
    probed: list[tuple[Path, str]] = []
    _open_pr_by_root(monkeypatch, stacked_repo, probed)
    assert gate.evaluate("Bash", {"command": command}, root=stacked_repo) is not None
    assert probed == [(other_repo.resolve(), "new-branch")]


@pytest.mark.parametrize(
    "template",
    [
        'cd "$X" && git push origin feat/l4-stack',
        "cd $OTHER && git push origin feat/l4-stack",
        "cd $(mktemp -d) && git push origin feat/l4-stack",
        "cd ~/repos/* && git push origin feat/l4-stack",
        "cd /nonexistent/repo && git push origin feat/l4-stack",
        "cd - && git push origin feat/l4-stack",
        "cd && git push origin feat/l4-stack",
        "pushd {repo} && git push origin feat/l4-stack",
        "pushd {repo} && popd && git push origin feat/l4-stack",
        "cd {repo} && cd {repo} && git push origin feat/l4-stack",
        "(cd {repo} && git push origin feat/l4-stack)",
    ],
)
def test_unresolvable_cd_target_fails_closed(
    template: str, stacked_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A dynamic, missing, second, pushd/popd or subshell cd leaves the repository unknown."""
    command = template.format(repo=stacked_repo)
    probed: list[tuple[Path, str]] = []
    _open_pr_by_root(monkeypatch, stacked_repo, probed)
    reason = gate.evaluate("Bash", {"command": command}, root=stacked_repo)
    assert reason is not None and "could not be resolved" in reason, command
    assert probed == [], command


def test_cd_and_push_inside_a_shell_wrapper_are_seen(
    stacked_repo: Path, other_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`bash -c "cd B && git push"` was not read as a publication at all."""
    for command in (
        f'bash -c "cd {other_repo} && git push origin new-branch"',
        f"sh -c 'git status; git -C {other_repo} push origin new-branch'",
    ):
        probed: list[tuple[Path, str]] = []
        _open_pr_by_root(monkeypatch, stacked_repo, probed)
        reason = gate.evaluate("Bash", {"command": command}, root=stacked_repo)
        assert reason is not None and "'new-branch'" in reason, command
        assert probed == [(other_repo.resolve(), "new-branch")], command


def test_a_cd_inside_a_wrapper_does_not_move_the_outer_shell(
    stacked_repo: Path, other_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    command = f'bash -c "cd {other_repo}" && git push origin feat/l4-stack'
    probed: list[tuple[Path, str]] = []
    _open_pr_by_root(monkeypatch, stacked_repo, probed)
    assert gate.evaluate("Bash", {"command": command}, root=stacked_repo) is None
    assert probed == [(stacked_repo.resolve(), "feat/l4-stack")]


def test_a_relative_cd_is_not_applied_twice_after_effective_root(
    stacked_repo: Path, other_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The hooks pass ``effective_root``, which may already have followed the cd.

    A cloud session reports a container root that is no repository; the gate
    then accepts a cd into a clone as the root. Re-resolving the relative
    operand against that root must not turn a remediation push into a deny.
    """
    container = other_repo.parent
    command = f"cd {other_repo.name} && git push origin new-branch"
    root = gate.effective_root(command, container)
    assert root.resolve() == other_repo.resolve()
    probed: list[tuple[Path, str]] = []
    _open_pr_by_root(monkeypatch, other_repo, probed)
    assert gate.evaluate("Bash", {"command": command}, root=root) is None
    assert probed == [(other_repo.resolve(), "new-branch")]
    nested = f"cd {other_repo.name}/sub && git push origin new-branch"
    (other_repo / "sub").mkdir()
    probed.clear()
    _open_pr_by_root(monkeypatch, other_repo / "sub", probed)
    root = gate.effective_root(nested, container)
    assert gate.evaluate("Bash", {"command": nested}, root=root) is None
    assert probed == [(other_repo.resolve() / "sub", "new-branch")]


# --- G01 review (Codex on #1213): grouping, pipelines, ambiguous relative cd ---


@pytest.mark.parametrize(
    "command",
    [
        "(git push origin feat/l4-stack)",
        "{ git push origin feat/l4-stack; }",
        "( git push origin feat/l4-stack )",
    ],
)
def test_grouping_delimiters_are_not_part_of_the_refspec(
    command: str, stacked_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`(git push origin feat)` pushes `feat`, not `feat)`; `{ … }` is a push too."""
    assert [form["branch"] for form in publication_forms(command, root=stacked_repo)] == [
        "feat/l4-stack"
    ]
    probed: list[tuple[Path, str]] = []
    _open_pr_by_root(monkeypatch, stacked_repo, probed)
    assert gate.evaluate("Bash", {"command": command}, root=stacked_repo) is None
    assert probed == [(stacked_repo.resolve(), "feat/l4-stack")]


def test_a_cd_in_a_brace_group_moves_the_shell(
    stacked_repo: Path, other_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    command = f"{{ cd {other_repo}; git push origin new-branch; }}"
    probed: list[tuple[Path, str]] = []
    _open_pr_by_root(monkeypatch, stacked_repo, probed)
    reason = gate.evaluate("Bash", {"command": command}, root=stacked_repo)
    assert reason is not None and "'new-branch'" in reason
    assert probed == [(other_repo.resolve(), "new-branch")]


@pytest.mark.parametrize(
    "template",
    [
        "cd {repo} | true; git push origin new-branch",
        "true | cd {repo}; git push origin new-branch",
    ],
)
def test_a_pipeline_cd_is_never_carried_forward(
    template: str, stacked_repo: Path, other_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A pipeline member runs in a subshell: the push still runs where it started."""
    command = template.format(repo=stacked_repo)
    probed: list[tuple[Path, str]] = []
    _open_pr_by_root(monkeypatch, stacked_repo, probed)
    reason = gate.evaluate("Bash", {"command": command}, root=other_repo)
    assert reason is not None, command
    assert probed == [], command


def test_a_relative_cd_with_two_readings_is_unresolved(
    other_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """effective_root already followed `cd other`, and `other/other` also exists."""
    nested = other_repo / other_repo.name
    nested.mkdir()
    command = f"cd {other_repo.name} && git push origin new-branch"
    probed: list[tuple[Path, str]] = []
    _open_pr_by_root(monkeypatch, nested, probed)
    root = gate.effective_root(command, other_repo.parent)
    assert root.resolve() == other_repo.resolve()
    reason = gate.evaluate("Bash", {"command": command}, root=root)
    assert reason is not None and "could not be resolved" in reason
    assert probed == []


# --- X4: the ADR-0052 File-Scope check reads REST and fails closed ----------


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True
    ).stdout.strip()


def test_pr_files_are_read_over_rest_when_graphql_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """X4: `gh pr view --json files` (GraphQL) is refused; REST pages supply the set."""
    repo = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    _git(repo, "remote", "add", "origin", "https://github.com/Quantum-L9/example.git")
    first_page = [{"filename": f"f{i}.py"} for i in range(100)]
    calls: list[list[str]] = []

    def gh_out(args: list[str], cwd: Path) -> str | None:  # noqa: ARG001
        calls.append(args)
        if args[:2] == ["pr", "view"]:
            return None  # GraphQL refused on this surface
        url = args[1]
        if "/pulls?head=Quantum-L9:feat&state=open" in url:
            return json.dumps([{"number": 7, "state": "open"}])
        if url.endswith("/pulls/7/files?per_page=100&page=1"):
            return json.dumps(first_page)
        if url.endswith("/pulls/7/files?per_page=100&page=2"):
            return json.dumps([{"filename": "last.py"}])
        return None

    monkeypatch.setattr(fpg, "_gh_out", gh_out)
    files = fpg._open_pr_files(repo, "feat")
    assert files == {f"f{i}.py" for i in range(100)} | {"last.py"}
    assert all(args[0] == "api" for args in calls), "REST answered; GraphQL is not needed"


def test_pr_files_unreadable_over_rest_and_graphql_deny_the_push(
    stacked_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """X4/E6: an open PR whose file set cannot be read is not an in-scope push."""
    monkeypatch.delenv(gate.PUBLISH_PATH_OVERRIDE_ENV, raising=False)
    monkeypatch.setattr(gate, "release_allows_remote", _release(False, "L4 denied"))
    monkeypatch.delenv("L9_LOCAL_PUSH_AUTHORIZED", raising=False)
    monkeypatch.delenv("L9_PUBLISH_PATH_RECEIPT", raising=False)
    monkeypatch.setattr(
        open_pr_probe, "open_pr_for_branch", lambda root, branch, remote="origin": True
    )
    monkeypatch.setattr(fpg, "_gh_out", lambda args, cwd: None)
    assert fpg._open_pr_files(stacked_repo, "feat/l4-stack") is None
    reason = gate.evaluate("Bash", {"command": "git push origin HEAD"}, root=stacked_repo)
    assert reason is not None
    assert "undeterminable" in reason and "ADR-0052" in reason


def _unreadable_open_pr(monkeypatch: pytest.MonkeyPatch, state: object) -> None:
    """An open-PR probe that says open, PR files nobody can read, and a pinned PR state."""
    monkeypatch.delenv(gate.PUBLISH_PATH_OVERRIDE_ENV, raising=False)
    monkeypatch.setattr(gate, "release_allows_remote", _release(False, "L4 denied"))
    monkeypatch.delenv("L9_LOCAL_PUSH_AUTHORIZED", raising=False)
    monkeypatch.delenv("L9_PUBLISH_PATH_RECEIPT", raising=False)
    monkeypatch.setattr(
        open_pr_probe, "open_pr_for_branch", lambda root, branch, remote="origin": True
    )
    monkeypatch.setattr(fpg, "_gh_out", lambda args, cwd: None)
    monkeypatch.setattr(
        open_pr_probe, "pr_state_for_branch", lambda root, branch, remote="origin": state
    )


def test_an_unreadable_scope_of_a_merged_pr_is_denied_as_merged(
    stacked_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The PR merged under the session: the deny names the merge, not an unknown scope."""
    _unreadable_open_pr(
        monkeypatch,
        {
            "number": 2207,
            "state": "merged",
            "merged_at": "2026-12-17T21:04:11Z",
            "merged_by": "founder",
            "closed_at": "2026-12-17T21:04:11Z",
        },
    )
    reason = gate.evaluate("Bash", {"command": "git push origin HEAD"}, root=stacked_repo)
    assert reason is not None
    assert "stop: PR #2207 merged at 2026-12-17T21:04:11Z by founder; its branch is gone" in reason
    assert "undeterminable" not in reason
    assert "FIRST publication" not in reason


def test_an_unreadable_scope_of_a_closed_pr_is_denied_as_closed(
    stacked_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _unreadable_open_pr(
        monkeypatch,
        {
            "number": 2207,
            "state": "closed",
            "merged_at": "",
            "merged_by": "",
            "closed_at": "2026-12-17T20:00:00Z",
        },
    )
    reason = gate.evaluate("Bash", {"command": "git push origin HEAD"}, root=stacked_repo)
    assert reason is not None
    assert "stop: PR #2207 was closed at 2026-12-17T20:00:00Z without merging" in reason
    assert "undeterminable" not in reason


def test_an_unreadable_scope_stays_undeterminable_when_the_pr_state_is_unreadable_too(
    stacked_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _unreadable_open_pr(monkeypatch, None)
    reason = gate.evaluate("Bash", {"command": "git push origin HEAD"}, root=stacked_repo)
    assert reason is not None
    assert "undeterminable" in reason and "ADR-0052" in reason


def test_single_branch_clone_with_a_new_file_outside_the_pr_is_denied(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """X4: no `origin/<branch>` and no upstream; the remote tip is asked of the remote."""
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    seed = tmp_path / "seed"
    subprocess.run(["git", "clone", "-q", str(origin), str(seed)], check=True, capture_output=True)
    for repo in (seed,):
        _git(repo, "config", "user.email", "t@example.com")
        _git(repo, "config", "user.name", "t")
    (seed / "base.txt").write_text("base", encoding="utf-8")
    _git(seed, "add", "base.txt")
    _git(seed, "commit", "-q", "-m", "base")
    _git(seed, "push", "-q", "origin", "main")
    _git(seed, "checkout", "-q", "-b", "feat")
    (seed / "pr.py").write_text("in the PR", encoding="utf-8")
    _git(seed, "add", "pr.py")
    _git(seed, "commit", "-q", "-m", "PR work")
    _git(seed, "push", "-q", "origin", "feat")

    work = tmp_path / "work"
    subprocess.run(
        ["git", "clone", "-q", "--single-branch", "-b", "main", str(origin), str(work)],
        check=True,
        capture_output=True,
    )
    _git(work, "config", "user.email", "t@example.com")
    _git(work, "config", "user.name", "t")
    _git(work, "fetch", "-q", "origin", "feat")
    _git(work, "checkout", "-q", "-b", "feat", "FETCH_HEAD")
    (work / "extra.py").write_text("outside the PR", encoding="utf-8")
    _git(work, "add", "extra.py")
    _git(work, "commit", "-q", "-m", "scope-expanding work")
    assert fpg._git_out(work, "rev-parse", "--verify", "origin/feat") is None
    assert fpg._git_out(work, "rev-parse", "--verify", "@{u}") is None

    monkeypatch.setattr(fpg, "_open_pr_files", lambda root, branch, remote="origin": {"pr.py"})
    assert fpg._scope_expanding_files(work, "feat", "origin") == ["extra.py"]

    monkeypatch.delenv(gate.PUBLISH_PATH_OVERRIDE_ENV, raising=False)
    monkeypatch.setattr(gate, "release_allows_remote", _release(False, "L4 denied"))
    monkeypatch.delenv("L9_LOCAL_PUSH_AUTHORIZED", raising=False)
    monkeypatch.delenv("L9_PUBLISH_PATH_RECEIPT", raising=False)
    monkeypatch.setattr(
        open_pr_probe, "open_pr_for_branch", lambda root, branch, remote="origin": True
    )
    reason = gate.evaluate("Bash", {"command": "git push origin feat"}, root=work)
    assert reason is not None
    assert "ADR-0052" in reason and "extra.py" in reason


# --- G01d: a cd beside a single backgrounding `&` leaves the repository unresolved ---


@pytest.mark.parametrize(
    "template",
    [
        "cd {repo} & git push origin feat/l4-stack",
        "git push origin feat/l4-stack & cd {repo}",
        "cd {repo} & wait; git push origin feat/l4-stack",
        "true & cd {repo} & git push origin feat/l4-stack",
        'bash -c "cd {repo} & git push origin feat/l4-stack"',
    ],
)
def test_a_cd_beside_a_background_ampersand_is_unresolved(
    template: str, stacked_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A backgrounded `cd` runs in a subshell; the gate must not guess the push's repository."""
    command = template.format(repo=stacked_repo)
    probed: list[tuple[Path, str]] = []
    _open_pr_by_root(monkeypatch, stacked_repo, probed)
    reason = gate.evaluate("Bash", {"command": command}, root=stacked_repo)
    assert reason is not None and "could not be resolved" in reason, command
    assert probed == [], command


def test_a_cd_joined_by_and_keeps_the_g01_binding(
    stacked_repo: Path, other_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`cd X && git push` is unchanged by G01d: the push is judged in X."""
    command = f"cd {stacked_repo} && git push origin feat/l4-stack"
    probed: list[tuple[Path, str]] = []
    _open_pr_by_root(monkeypatch, stacked_repo, probed)
    assert gate.evaluate("Bash", {"command": command}, root=other_repo) is None
    assert probed == [(stacked_repo.resolve(), "feat/l4-stack")]


def test_a_backgrounded_push_without_cd_is_still_judged(
    stacked_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No cd, no ambiguity: `sleep 1 & git push` is judged in the session repository."""
    probed: list[tuple[Path, str]] = []
    _open_pr_by_root(monkeypatch, stacked_repo, probed)
    command = "sleep 1 & git push origin feat/l4-stack"
    assert gate.evaluate("Bash", {"command": command}, root=stacked_repo) is None
    assert probed == [(stacked_repo.resolve(), "feat/l4-stack")]
