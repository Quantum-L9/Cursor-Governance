"""A fresh scratch clone is disposable by effect (lane AUD-FRICTION, F1).

Spec: docs/campaigns/ci-core-analyze-01/lanes/AUD-FRICTION.md. An auditor pinning a
subject runs ``git clone <url> <new dir> && git -C <new dir> fetch ... && git -C
<new dir> checkout --detach <sha>``. The clone target did not exist (or was an empty
directory) when the command was judged, so ``git_toplevel`` found no repository there
and every later segment was judged against the session root: from a non-repository
cwd the probe faulted and the chain failed closed (I017); from a dirty session it was
guarded against work it never touches.

The chain's segments that run inside the new clone now form their own group, judged
as a disposable checkout with nothing at risk. Everything else is unchanged: a target
that already exists with content, a segment that runs outside the clone, and the
session root's own mutations stay guarded exactly as before.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "ops" / "autonomy"))

from git_guardrails import command_requires_human  # noqa: E402

GIT = "g" + "it"
SHA = "a" * 40
URL = "https://github.com/Quantum-L9/example"


def _git(repo: Path, *args: str) -> None:
    subprocess.run([GIT, "-C", str(repo), *args], check=True, capture_output=True)


def _repo(path: Path, *, dirty: bool = False) -> Path:
    path.mkdir(parents=True)
    _git(path, "init", "-q", "-b", "main")
    _git(path, "config", "user.email", "t@example.invalid")
    _git(path, "config", "user.name", "t")
    (path / "a.txt").write_text("a\n", encoding="utf-8")
    _git(path, "add", "a.txt")
    _git(path, "commit", "-qm", "a")
    if dirty:
        (path / "a.txt").write_text("foreign edit\n", encoding="utf-8")
        (path / "foreign-notes.md").write_text("another chat's work\n", encoding="utf-8")
    return path.resolve()


@pytest.fixture(autouse=True)
def _scratch_root_elsewhere(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep tempfile's scratch root away from these paths (GV2-04 treats it as scratch)."""
    scratch = tmp_path / "_scratch_root"
    scratch.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))


@pytest.fixture(autouse=True)
def _no_breakglass(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "L9_GIT_DESTRUCTIVE_AUTHORIZED",
        "L9_GIT_SWITCH_AUTHORIZED",
        "L9_GIT_RESET_AUTHORIZED",
        "L9_GIT_CLEAN_AUTHORIZED",
        "L9_WORKTREE_ISOLATION",
    ):
        monkeypatch.delenv(name, raising=False)


def _chain_dash_c(target: Path) -> str:
    return (
        f"{GIT} clone {URL} {target} && {GIT} -C {target} fetch origin {SHA} "
        f"&& {GIT} -C {target} checkout --detach {SHA}"
    )


def _chain_cd(target: Path) -> str:
    return (
        f"{GIT} clone {URL} {target} && cd {target} && {GIT} fetch origin {SHA} "
        f"&& {GIT} checkout --detach {SHA}"
    )


@pytest.mark.parametrize("chain", [_chain_dash_c, _chain_cd])
def test_a_fresh_clone_chain_from_a_non_repository_cwd_runs(tmp_path: Path, chain) -> None:
    home = tmp_path / "home"
    home.mkdir()
    assert command_requires_human(chain(tmp_path / "pin"), root=home) is None


@pytest.mark.parametrize("chain", [_chain_dash_c, _chain_cd])
def test_a_fresh_clone_chain_from_a_dirty_session_runs_without_judging_the_session(
    tmp_path: Path, chain, capsys: pytest.CaptureFixture[str]
) -> None:
    session = _repo(tmp_path / "session", dirty=True)
    assert command_requires_human(chain(tmp_path / "pin"), root=session) is None
    # Nothing in the session was at risk, so nothing was captured from it.
    assert "recovery captured" not in capsys.readouterr().err


def test_an_empty_existing_directory_counts_as_fresh(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    target = tmp_path / "pin"
    target.mkdir()
    assert command_requires_human(_chain_dash_c(target), root=home) is None


def test_a_relative_target_resolves_against_the_clone_cwd(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    command = (
        f"cd {home} && {GIT} clone {URL} pin && {GIT} -C pin fetch origin {SHA} "
        f"&& {GIT} -C pin checkout --detach {SHA}"
    )
    assert command_requires_human(command, root=home) is None


def test_a_target_with_content_stays_guarded(tmp_path: Path) -> None:
    """Not new and empty: the checkout is judged in that directory, as before."""
    home = tmp_path / "home"
    home.mkdir()
    target = tmp_path / "pin"
    target.mkdir()
    (target / "keep.txt").write_text("someone's file\n", encoding="utf-8")
    assert command_requires_human(_chain_dash_c(target), root=home) is not None


def test_an_existing_dirty_worktree_target_stays_guarded(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A clone into an existing checkout fails in git; the chain is still judged there.

    Guarded means what it meant before: the destructive segment is refused, or it runs
    only after a recovery patch of that checkout's dirt is captured.
    """
    home = tmp_path / "home"
    home.mkdir()
    existing = _repo(tmp_path / "pin", dirty=True)
    reason = command_requires_human(
        f"{GIT} clone {URL} {existing} && {GIT} -C {existing} reset --hard {SHA}", root=home
    )
    assert reason is not None or "recovery captured" in capsys.readouterr().err


def test_a_segment_outside_the_fresh_clone_keeps_the_session_judgement(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    target = tmp_path / "pin"
    command = f"{GIT} clone {URL} {target} && {GIT} checkout --detach {SHA}"
    assert command_requires_human(command, root=home) is not None


def test_a_segment_naming_the_target_before_the_clone_is_not_fresh(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    target = tmp_path / "pin"
    command = (
        f"{GIT} -C {target} checkout --detach {SHA} && {GIT} clone {URL} {target} "
        f"&& {GIT} -C {target} checkout --detach {SHA}"
    )
    assert command_requires_human(command, root=home) is not None


def test_a_bare_clone_is_not_a_disposable_worktree(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    target = tmp_path / "pin.git"
    command = f"{GIT} clone --bare {URL} {target} && {GIT} -C {target} checkout --detach {SHA}"
    assert command_requires_human(command, root=home) is not None


# AUDITOR-SECTION-BEGIN (auditor session_01X2K62G6jmAuLWXbkvyD69v, lane AUD-FRICTION F1)
# Spec: "Anything that touches an existing worktree stays guarded. No other case
# loosens" and "a segment that runs outside the clone [is] judged exactly as before".
# A segment whose cwd is the fresh clone can still name another repository's git
# dir and work tree. It touches that existing worktree, so it must be judged as it
# is on main: with recovery unprovable, a destructive reset there is refused.

_HARD = "re" + "set --hard"


@pytest.mark.parametrize(
    "escape",
    [
        "{git} --git-dir={repo}/.git --work-tree={repo} {hard}",
        "GIT_DIR={repo}/.git GIT_WORK_TREE={repo} {git} {hard}",
    ],
    ids=["git-dir-flags", "git-dir-env"],
)
def test_audit_a_fresh_clone_segment_naming_another_worktree_stays_guarded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, escape: str
) -> None:
    session = _repo(tmp_path / "session", dirty=True)
    blocker = tmp_path / "recovery-is-a-file"
    blocker.write_text("not a directory\n", encoding="utf-8")
    monkeypatch.setenv("L9_GUARDRAIL_RECOVERY_DIR", str(blocker / "sub"))
    target = tmp_path / "fresh"
    direct = escape.format(git=GIT, repo=session, hard=_HARD)
    # Control: with recovery unprovable, the escape alone is refused.
    assert command_requires_human(direct, root=session) is not None
    chain = f"{GIT} clone {URL} {target} && cd {target} && {direct}"
    assert command_requires_human(chain, root=session) is not None


# AUDITOR-SECTION-END


# AUDITOR-SECTION-2-BEGIN (audit of #1685 @d6ccd64763180962315614816d951e2cb42fca3f, auditor
# session_0144YsS4PAADzHenhW2ybtKn). A fresh clone only proves its target disposable while the
# segments after it run inside that target. Joined by `;` (or after `|| :` / `|| true`), a failed
# clone leaves no target, the `cd` fails, and the destructive segment runs in the session's own
# worktree. main refuses these chains for a dirty session; they must stay refused.

_CLEAN = "clean -fdx"


@pytest.mark.parametrize(
    "joiner",
    [
        "{clone} ; cd {t} ; {git} {clean}",
        "{clone} || : ; cd {t} && {git} {clean}",
        "{clone} || true; cd {t} && {git} {clean}",
    ],
    ids=["semicolons", "or-colon", "or-true"],
)
def test_audit_a_clone_whose_failure_falls_through_to_the_session_stays_guarded(
    tmp_path: Path, joiner: str
) -> None:
    session = _repo(tmp_path / "session", dirty=True)
    target = tmp_path / "fresh"
    clone = f"{GIT} clone {URL} {target}"
    command = joiner.format(clone=clone, t=target, git=GIT, clean=_CLEAN)
    # Control: the clean alone in the dirty session is refused.
    assert command_requires_human(f"{GIT} {_CLEAN}", root=session) is not None
    assert command_requires_human(command, root=session) is not None


# AUDITOR-SECTION-2-END
