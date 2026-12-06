"""CTO-PROTO L-2: the coding-agent binding gate lets a CTO write its CP-1 briefs, and
resolves a relative file-tool path against the workspace root, not the hook cwd.

Every other CTO refusal stays: a CTO still writes nothing outside ``.l9/**``, the
campaign's declared ``cto_paths``, and the three CP-1 brief files of one session folder.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import coding_agent_binding_gate as gate  # noqa: E402
import session_debt  # noqa: E402

BRIEFS = "docs/roadmap/end-session-briefs/session_X"


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    repo = tmp_path / "ws"
    (repo / "ops" / "deep").mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    return repo


def _cto(tool: str, path: str, cwd: Path) -> gate.Decision:
    return gate.evaluate(
        tool,
        {"file_path": path, "content": "x"},
        cwd=cwd,
        env={},
        session_id="s_cto",
        is_child=lambda _s: False,
        role_of=lambda _s: "cto",
    )


@pytest.mark.parametrize(
    "name",
    ["01-repository-handoff.md", "02-governance-friction-handoff.md", "03-cto-protocol-brief.md"],
)
def test_cto_may_write_each_cp1_brief(workspace: Path, name: str) -> None:
    assert _cto("Write", str(workspace / BRIEFS / name), workspace).allow


def test_cto_may_write_a_cp1_brief_by_relative_path_from_a_subdirectory(workspace: Path) -> None:
    decision = _cto("Write", f"{BRIEFS}/03-cto-protocol-brief.md", workspace / "ops" / "deep")
    assert decision.allow, decision.reason


@pytest.mark.parametrize(
    "rel",
    [
        "docs/roadmap/end-session-briefs/session_X/notes.md",
        "docs/roadmap/end-session-briefs/session_X/sub/03-cto-protocol-brief.md",
        "docs/roadmap/end-session-briefs/README.md",
        "docs/roadmap/end-session-briefs/03-cto-protocol-brief.md",
        "docs/roadmap/other/session_X/03-cto-protocol-brief.md",
        "ops/autonomy/cto_mode.py",
        "governance/cto-mode/MODE.yaml",
    ],
)
def test_every_other_cto_refusal_is_kept(workspace: Path, rel: str) -> None:
    decision = _cto("Write", str(workspace / rel), workspace)
    assert not decision.allow
    assert "a CTO does not code" in decision.reason


def test_relative_path_from_a_subdirectory_is_judged_at_the_workspace_root(
    workspace: Path,
) -> None:
    # Before the fix, `ops/autonomy/x.py` written from cwd=ops/deep was judged as
    # ops/deep/ops/autonomy/x.py; it must be judged as the workspace's ops/autonomy/x.py.
    campaign = workspace / ".l9" / "cto-mode" / "campaign.json"
    campaign.parent.mkdir(parents=True)
    campaign.write_text(json.dumps({"cto_paths": ["docs/campaigns/**"]}), encoding="utf-8")
    sub = workspace / "ops" / "deep"
    allowed = _cto("Write", "docs/campaigns/plan.md", sub)
    assert allowed.allow, allowed.reason
    refused = _cto("Write", "ops/autonomy/x.py", sub)
    assert not refused.allow and "ops/autonomy/x.py is neither" in refused.reason


def test_workspace_root_is_the_repository_holding_cwd(workspace: Path) -> None:
    sub = workspace / "ops" / "deep"
    assert gate.workspace_root(sub, {}).resolve() == workspace.resolve()


def test_workspace_root_outside_a_repository_falls_back(tmp_path: Path) -> None:
    outside = tmp_path / "plain"
    outside.mkdir()
    project = tmp_path / "project"
    project.mkdir()
    assert gate.workspace_root(outside, {"CLAUDE_PROJECT_DIR": str(project)}) == project
    assert gate.workspace_root(outside, {}) == outside


def test_gate_brief_names_match_session_debt() -> None:
    assert gate.CTO_BRIEF_NAMES == {
        session_debt.REPOSITORY_BRIEF,
        session_debt.GOVERNANCE_BRIEF,
        session_debt.CTO_PROTOCOL_BRIEF,
    }


def test_builder_and_auditor_scopes_are_unchanged(workspace: Path) -> None:
    brief = str(workspace / BRIEFS / "03-cto-protocol-brief.md")
    auditor = gate.evaluate(
        "Write",
        {"file_path": brief, "content": "x"},
        cwd=workspace,
        env={},
        session_id="s_aud",
        is_child=lambda _s: False,
        role_of=lambda _s: "auditor",
    )
    assert not auditor.allow and "auditor writes only test paths" in auditor.reason
