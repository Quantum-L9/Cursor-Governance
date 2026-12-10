"""PERM-GH-MAKEPR: allowing make pr leaves every PreToolUse gate in force.

Operator authorization (2026-12-09), verbatim: "Also authorized: add the
PERM-GH-MAKEPR permission rule allowing gh api and make pr for all sessions."

This change adds the make pr forms only. gh api writes stay unapproved: two
pinned contracts forbid them as standing approvals. test_merge_perm.py (MERGE-PERM,
2026-12-08) forbids any rule that pre-approves a REST merge, and
test_capability_friction_contract.py forbids gh api POST. gh api GET was
already allowed. Changing either contract is an operator decision, held open.

A permission allow rule only removes the vendor's approval prompt. It never
skips a PreToolUse hook, so merge_gate, the local execution gate (git
guardrails, L4 release check) and the first-publication plane keep judging
every one of these commands. This module pins:
1. the template gains the three make pr allow entries, and no permission is
   loosened or removed against BASELINE (main before this change); the
   PreToolUse merge and execution gates still run on Bash;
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
)
GH_API_MERGE = {"command": "gh api -X PUT repos/Quantum-L9/Cursor-Governance/pulls/12/merge"}


def _git(*args: str, cwd: Path = REPO) -> str:
    return subprocess.run(
        ["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True
    ).stdout


#: Quantum-L9/Cursor-Governance main immediately before this change (the #1832
#: merge). A fixed revision, not the merge-base: once merged, the merge-base is
#: the change itself and a diff against it proves nothing.
BASELINE = "b082b426c790b0c783c8cd0d6c4e47b265b144b3"

#: The template exactly as it stood at BASELINE. CI checks out shallow clones
#: (the central Core Analyze job, merge groups), where BASELINE is not an
#: object, so `git show BASELINE:...` exits 128. The baseline is read from this
#: committed copy instead; test_baseline_fixture_matches_the_revision proves the
#: copy against the revision wherever the revision is present.
BASELINE_FIXTURE = (
    Path(__file__).resolve().parent
    / "perm_gh_makepr_baseline"
    / "settings.template.b082b426.json"
)


def _template(ref: str | None = None) -> dict:
    if ref is None:
        return json.loads((REPO / TEMPLATE_REL).read_text(encoding="utf-8"))
    assert ref == BASELINE, ref
    return json.loads(BASELINE_FIXTURE.read_text(encoding="utf-8"))


def _has_object(rev: str) -> bool:
    probe = subprocess.run(
        ["git", "-C", str(REPO), "cat-file", "-e", f"{rev}^{{commit}}"],
        capture_output=True,
        check=False,
    )
    return probe.returncode == 0


def test_baseline_fixture_matches_the_revision() -> None:
    if not _has_object(BASELINE):
        pytest.skip(
            f"{BASELINE} is not in this clone (shallow checkout); the fixture is "
            "proven against it in every full clone, including the developer's"
        )
    assert BASELINE_FIXTURE.read_text(encoding="utf-8") == _git(
        "show", f"{BASELINE}:{TEMPLATE_REL}"
    )


def test_the_make_pr_forms_are_allowed_and_were_not_before() -> None:
    before, after = _template(BASELINE)["permissions"], _template()["permissions"]
    for entry in ADDED:
        assert entry not in before["allow"], entry
        assert entry in after["allow"], entry
        assert entry not in after["deny"], entry


def test_no_existing_permission_was_loosened_or_removed() -> None:
    before, after = _template(BASELINE)["permissions"], _template()["permissions"]
    assert set(before["deny"]) <= set(after["deny"])
    assert set(before["deny"]).isdisjoint(after["allow"])
    assert set(before["allow"]) <= set(after["allow"])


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
