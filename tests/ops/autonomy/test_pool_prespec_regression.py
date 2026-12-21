"""Regression (POOL-PRESPEC): the pool is set before the lane spec is published.

Lane POOL-PRESPEC verifies whether #1644 (LCTO-D9) closed the gap where a lane's pool is
bound or launched before its spec is published, so that a child starts against an
unpublished spec. G27: a published spec is required.

What holds on main:

* Registering or launching a lane with no spec and no recorded brief is refused (G27).
* A ``--spec`` that exists only locally, not on origin, is refused (G27).
* ``lane set`` to a launch state with no spec is refused (G27).
* The one exception is the CL8 planned assignment (``--brief-sha256``, #1446). Under
  SPEC-IN-PR it may start in an open-work state with ``spec_state: unpublished``. It is
  never represented as published, never advances past open work, and ``ready-check``
  refuses it (``LANE_SPEC_UNPUBLISHED``) until the published spec is bound.
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import cto_campaign  # noqa: E402

GH = "Quantum-L9/Cursor-Governance"
SPEC = "docs/lanes/PRESPEC.md"
BRIEF = hashlib.sha256(b"CTO ASSIGN PRESPEC").hexdigest()


class _Origin:
    """An origin that holds exactly the commits it is told about."""

    def __init__(self) -> None:
        self.shas: set[str] = set()

    def has_commit(self, repo: str, sha: str) -> bool:
        return sha in self.shas

    def has_path(self, repo: str, path: str, sha: str) -> bool:
        return sha in self.shas and path == SPEC


def _git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=root, check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
def ws(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, _Origin]:
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.email", "fixture@example.invalid")
    _git(tmp_path, "config", "user.name", "fixture")
    _git(tmp_path, "remote", "add", "origin", f"https://github.com/{GH}.git")
    spec = tmp_path / SPEC
    spec.parent.mkdir(parents=True)
    spec.write_text(f"# Lane PRESPEC\n\nBrief-SHA256: {BRIEF}\n\n- criterion\n", encoding="utf-8")
    _git(tmp_path, "add", SPEC)
    _git(tmp_path, "commit", "-q", "-m", "spec, committed but not pushed")
    origin = _Origin()
    monkeypatch.setattr(cto_campaign.campaign_pack, "GhRestOrigin", lambda: origin)
    assert _cli(tmp_path, "init", "--campaign", "c1", "--cto-session", "cto", "--repo", GH) == 0
    return tmp_path, origin


def _cli(ws: Path, *argv: str) -> int:
    return cto_campaign.main(["--workspace", str(ws), *argv])


def _pool(ws: Path) -> list[dict]:
    return cto_campaign.load_campaign(ws)["pool"]


def _refused_g27(capsys: pytest.CaptureFixture) -> None:
    err = capsys.readouterr().err
    assert "G27" in err and "published" in err, err


@pytest.mark.parametrize("state", [None, "assigned", "working"])
def test_pool_set_before_publication_without_a_brief_is_refused(
    ws: tuple[Path, _Origin], capsys: pytest.CaptureFixture, state: str | None
) -> None:
    root, _ = ws
    argv = ["pool", "set", "--agent", "b", "--session", "session_b", "--lane", "PRESPEC"]
    if state:
        argv += ["--state", state]
    assert _cli(root, *argv) == 1
    _refused_g27(capsys)
    assert _pool(root) == []


def test_a_spec_not_yet_on_origin_is_refused(
    ws: tuple[Path, _Origin], capsys: pytest.CaptureFixture
) -> None:
    root, origin = ws
    argv = ["pool", "set", "--agent", "b", "--session", "session_b", "--lane", "PRESPEC"]
    assert _cli(root, *argv, "--spec", SPEC) == 1
    _refused_g27(capsys)
    assert _pool(root) == []
    # Published, the same call is admitted: the refusal was publication, nothing else.
    origin.shas.add(_git(root, "rev-parse", "HEAD"))
    assert _cli(root, *argv, "--spec", SPEC, "--state", "assigned") == 0


def test_lane_set_to_a_launch_state_without_a_spec_is_refused(
    ws: tuple[Path, _Origin], capsys: pytest.CaptureFixture
) -> None:
    root, _ = ws
    assert _cli(root, "pool", "set", "--agent", "b", "--session", "session_b") == 0
    for state in ("assigned", "working"):
        assert _cli(root, "pool", "set", "--agent", "b", "--state", state) == 1, state
        # No lane at all: the G27 refusal names the lane and its --spec, not a spec digest.
        err = capsys.readouterr().err
        assert "G27" in err and "--spec" in err, err
    assert _pool(root)[0]["state"] == "unassigned"


def test_a_planned_assignment_is_never_published_qualified_or_ready(
    ws: tuple[Path, _Origin], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    root, origin = ws
    argv = ["pool", "set", "--agent", "b", "--session", "session_b", "--lane", "PRESPEC"]
    assert _cli(root, *argv, "--brief-sha256", BRIEF, "--pr", "9") == 0
    entry = _pool(root)[0]
    assert entry["state"] == "assigned"
    assert "spec" not in entry
    assert entry["assignment"]["spec_state"] == "unpublished"
    # The lane's PR is under review, not merged. Standing down without a spec consults it
    # (G27 stand-down on merged PRs), so the fixture says so rather than reaching GitHub.
    monkeypatch.setattr(
        cto_campaign, "observe", lambda repo, pr: {"key": f"{repo}#{pr}", "state": "open"}
    )
    for state in ("ready-to-merge", "idle", "stood-down"):
        assert _cli(root, "pool", "set", "--agent", "b", "--state", state) == 1, state
        _refused_g27(capsys)
    monkeypatch.setattr(
        cto_campaign,
        "ready_check",
        lambda repo, pr: {
            "repo": repo,
            "pr": pr,
            "head": "f" * 40,
            "ready": True,
            "findings": [],
            "grants_permission": False,
        },
    )
    assert _cli(root, "ready-check", "--repo", GH, "--pr", "9") == 3
    assert "LANE_SPEC_UNPUBLISHED" in capsys.readouterr().out
    # Binding the published spec is what makes it ready.
    origin.shas.add(_git(root, "rev-parse", "HEAD"))
    assert _cli(root, "pool", "set", "--agent", "b", "--spec", SPEC) == 0
    assert _pool(root)[0]["assignment"]["spec_state"] == "published"
    assert _cli(root, "ready-check", "--repo", GH, "--pr", "9") == 0
