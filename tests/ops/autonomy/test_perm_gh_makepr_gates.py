"""PERM-GH-MAKEPR: allowing gh api and make pr leaves every PreToolUse gate in force.

Operator authorization (2026-12-09), verbatim: "Also authorized: add the
PERM-GH-MAKEPR permission rule allowing gh api and make pr for all sessions."

gh api is allowed with an explicit POST method only (GET was already allowed).
The 2026-12-08 MERGE-PERM directive (tests/ops/autonomy/test_merge_perm.py)
forbids any permission rule that pre-approves a merge transport other than
stack_safe_merge.py; the merge and auto-merge endpoints take PUT/DELETE, so
they keep prompting. PATCH is not pre-approved: it can retarget a PR's base.

A permission allow rule only removes the vendor's approval prompt. It never
skips a PreToolUse hook, so merge_gate, the local execution gate (git
guardrails, L4 release check) and the first-publication plane keep judging
every one of these commands. This module pins:
1. the template gains exactly the five allow entries and nothing else changes:
   deny is identical and the hooks block is identical to the merge-base with
   origin/main;
2. a gh api merge is still a merge attempt that merge_gate denies, for a swarm
   child and, in strict mode, for anyone;
3. a force-push is still refused by the git guardrails;
4. make pr without an L4 release receipt is still refused.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from ops.autonomy import local_execution_gate, merge_gate, session_role

REPO = Path(__file__).resolve().parents[3]
TEMPLATE_REL = "environment/agents/adapters/claude-code/settings.template.json"
ADDED = (
    "Bash(PR_REMEDIATE=0 make pr:*)",
    "Bash(OPEN_PR=0 make pr:*)",
    'Bash(make -C "$GOV" pr:*)',
    "Bash(gh api -X POST:*)",
    "Bash(gh api --method POST:*)",
)
GH_API_MERGE = {"command": "gh api -X PUT repos/Quantum-L9/Cursor-Governance/pulls/12/merge"}


def _git(*args: str, cwd: Path = REPO) -> str:
    return subprocess.run(
        ["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True
    ).stdout


def _template(ref: str | None = None) -> dict:
    if ref is None:
        return json.loads((REPO / TEMPLATE_REL).read_text(encoding="utf-8"))
    return json.loads(_git("show", f"{ref}:{TEMPLATE_REL}"))


@pytest.fixture(scope="module")
def base() -> str:
    return _git("merge-base", "HEAD", "origin/main").strip()


def test_only_the_four_allow_entries_are_added(base: str) -> None:
    before, after = _template(base)["permissions"], _template()["permissions"]
    added = set(after["allow"]) - set(before["allow"])
    # memory_record_reuse arrives with REUSE-ALLOW (#1832), the base this lane stacks on.
    added -= {
        "mcp__L9-Memory__memory_record_reuse",
        "mcp__claude_ai_L9-Memory__memory_record_reuse",
    }
    assert added == set(ADDED)
    assert not set(before["allow"]) - set(after["allow"])
    for entry in ADDED:
        assert entry not in after["deny"]


def test_deny_and_hooks_are_unchanged_except_reuse_allow(base: str) -> None:
    before, after = _template(base), _template()
    reuse = {
        "mcp__L9-Memory__memory_record_reuse",
        "mcp__claude_ai_L9-Memory__memory_record_reuse",
    }
    assert after["permissions"]["deny"] == [
        entry for entry in before["permissions"]["deny"] if entry not in reuse
    ]
    assert after["hooks"] == before["hooks"]


def test_pretooluse_still_runs_merge_gate_and_the_execution_gate_on_bash() -> None:
    commands = [
        hook["command"]
        for block in _template()["hooks"]["PreToolUse"]
        if "Bash" in block.get("matcher", "").split("|")
        for hook in block["hooks"]
    ]
    assert any("merge_gate_wrap.py" in c for c in commands)
    assert any("local_execution_gate_wrap.py" in c for c in commands)


def test_a_gh_api_merge_is_still_denied_by_merge_gate(monkeypatch: pytest.MonkeyPatch) -> None:
    assert merge_gate._is_merge_attempt("Bash", GH_API_MERGE)
    monkeypatch.setattr(session_role, "is_child", lambda _sid: True)
    assert merge_gate.evaluate("Bash", GH_API_MERGE, event={"session_id": "child"}) is not None


def test_a_gh_api_merge_is_denied_in_strict_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("L9_MERGE_AUTHORITY_MODE", "strict")
    monkeypatch.setattr(session_role, "is_child", lambda _sid: False)
    verdict = merge_gate.evaluate("Bash", GH_API_MERGE, event={"session_id": "operator-less"})
    assert verdict is not None and "MERGE_PENDING" in verdict


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    subprocess.run(["git", "init", "-q", "-b", "main", str(tmp_path)], check=True)
    return tmp_path


def test_a_force_push_is_still_refused(repo: Path) -> None:
    verdict = local_execution_gate.evaluate(
        "Bash", {"command": "git push --force origin main"}, root=repo
    )
    assert verdict is not None and "force push" in verdict


def test_make_pr_still_needs_the_l4_release(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("L9_LOCAL_PUSH_AUTHORIZED", raising=False)
    monkeypatch.setenv("L9_L4_LOCAL_AUTONOMY", "1")
    verdict = local_execution_gate.evaluate(
        "Bash", {"command": "PR_REMEDIATE=0 make pr"}, root=repo
    )
    assert verdict is not None and "L4" in verdict
