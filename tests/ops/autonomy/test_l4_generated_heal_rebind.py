"""#1069 (CL12): an L4 release receipt across a generated-artifact heal.

`make pr` regenerated `ops/generated/skill-registry.json` after
`authorize-release`, so its own L4 remote check refused the publish with
"L4 receipt stale". Decision CL12=A-modified:

* heal before the release subject is frozen (authorize-release runs it);
* where a heal still happens afterwards, write a NEW receipt that links the
  original's lineage, only when independent verification shows the same
  governing inputs, the same generator identity and version, and a delta
  confined to that generator's outputs;
* anything else, and any old receipt against a new head, is "L4 receipt stale".

Each test builds a throwaway governance root holding a stand-in generator, so
the generator's identity can be changed without touching this checkout.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

from l4_local import (  # noqa: E402
    RECEIPT_FILENAME,
    authorize_release,
    begin,
    current_head,
    load_receipt,
    rebind_generated,
    release_allows_remote,
    write_autonomy_json,
)

REGISTRY = "ops/generated/skill-registry.json"
MANIFEST = "skills/AUTONOMY_MANIFEST.yaml"

FAKE_GENERATOR = """
import argparse
import json
import os
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent

GENERATED_PATH_PREFIXES = (
    "ops/generated/skill-registry.json",
    "skills/AUTONOMY_MANIFEST.yaml",
    "docs/decisions/README.md",
)

GENERATED_ELSEWHERE = {"docs/decisions/README.md": ("ops/scripts/validate_adr_identity.py",)}


def build(root):
    # Stand-in for SCRIPTS / "build_claude_skill_registry.py": the registry is a
    # pure function of the skills on disk.
    names = sorted(p.parent.name for p in (root / "skills").glob("*/SKILL.md"))
    out = root / "ops" / "generated" / "skill-registry.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"skills": names}) + "\\n", encoding="utf-8")
    if os.environ.get("FAKE_GEN_TOUCH_INPUT"):
        (root / "notes.txt").write_text("touched by generator\\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path)
    parser.add_argument("--changed-file", type=Path)
    build(parser.parse_args().root)
"""


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
def gov_root(tmp_path: Path) -> Path:
    root = tmp_path / "gov"
    scripts = root / "ops" / "scripts"
    scripts.mkdir(parents=True)
    (scripts / "sync_generated_artifacts.py").write_text(FAKE_GENERATOR, encoding="utf-8")
    (scripts / "build_claude_skill_registry.py").write_text("VERSION = 1\n", encoding="utf-8")
    return root


@pytest.fixture
def ws(stacked_repo: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A governance-shaped workspace: manifest + registry on main, a skill on the branch."""
    for name in (
        "L9_LOCAL_PUSH_AUTHORIZED",
        "L9_AUTONOMY_STATE_DIR",
        "L9_L4_GENERATED_HEAL",
        "FAKE_GEN_TOUCH_INPUT",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("L9_L4_LOCAL_AUTONOMY", "1")
    repo = stacked_repo
    _git(repo, "checkout", "-q", "main")
    (repo / "skills").mkdir()
    (repo / MANIFEST).write_text("tiers: {}\n", encoding="utf-8")
    (repo / "ops" / "generated").mkdir(parents=True)
    (repo / REGISTRY).write_text(json.dumps({"skills": []}) + "\n", encoding="utf-8")
    (repo / "notes.txt").write_text("authored\n", encoding="utf-8")
    _git(repo, "add", MANIFEST, REGISTRY, "notes.txt")
    _git(repo, "commit", "-q", "-m", "governance layout")
    _git(repo, "checkout", "-q", "feat/l4-stack")
    _git(repo, "merge", "-q", "--no-edit", "main")
    (repo / "skills" / "alpha").mkdir()
    (repo / "skills" / "alpha" / "SKILL.md").write_text("# alpha\n", encoding="utf-8")
    _git(repo, "add", "skills/alpha/SKILL.md")
    _git(repo, "commit", "-q", "-m", "add skill alpha")
    return repo


def _heal_and_commit(repo: Path, gov_root: Path) -> None:
    """What make pr does after authorize-release: regenerate, then commit the heal."""
    subprocess.run(
        [
            sys.executable,
            str(gov_root / "ops/scripts/sync_generated_artifacts.py"),
            "--root",
            str(repo),
        ],
        check=True,
    )
    _git(repo, "add", REGISTRY)
    _git(repo, "commit", "-q", "-m", "chore(generated): commit generated heal before publish")


def _authorize_without_heal(repo: Path, gov_root: Path) -> dict:
    begin(repo, contract_id="t-1069", stacked_base="main")
    return authorize_release(repo, generated_heal=False, gov_root=gov_root)


# ---------------------------------------------------------------------------
# Preferred path: the heal runs before the subject is frozen
# ---------------------------------------------------------------------------


def test_authorize_release_heals_before_freezing_so_make_pr_heal_changes_nothing(
    ws: Path, gov_root: Path
) -> None:
    begin(ws, contract_id="t-1069", stacked_base="main")
    receipt = authorize_release(ws, gov_root=gov_root)
    assert receipt["generated_heal"]["status"] == "ran"
    assert receipt["generated_heal"]["healed_paths"] == [REGISTRY]
    assert json.loads((ws / REGISTRY).read_text())["skills"] == ["alpha"]
    # make pr's own heal is now a no-op; committing its output moves no bytes.
    _heal_and_commit(ws, gov_root)
    allowed, reason = release_allows_remote(ws)
    assert allowed, reason


def test_authorize_release_refuses_a_heal_that_changes_a_governing_input(
    ws: Path, gov_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_GEN_TOUCH_INPUT", "1")
    begin(ws, contract_id="t-1069", stacked_base="main")
    with pytest.raises(RuntimeError, match="changed governing inputs.*notes.txt"):
        authorize_release(ws, gov_root=gov_root)
    assert load_receipt(ws) is None


# ---------------------------------------------------------------------------
# Residual path: heal after authorization, verified equivalence -> new receipt
# ---------------------------------------------------------------------------


def test_heal_only_delta_yields_a_new_receipt_carrying_the_original_lineage(
    ws: Path, gov_root: Path
) -> None:
    original = _authorize_without_heal(ws, gov_root)
    attested = original["head_sha"]
    _heal_and_commit(ws, gov_root)
    assert not release_allows_remote(ws)[0]

    rebound = rebind_generated(ws, from_head=attested, gov_root=gov_root)

    assert rebound["receipt_id"] != original["receipt_id"]
    assert rebound["authorization_kind"] == "generated_heal_rebind"
    assert rebound["head_sha"] == current_head(ws) != attested
    assert rebound["tree_digest"] != original["tree_digest"]
    assert rebound["input_digest"] == original["input_digest"]
    assert rebound["generator"] == original["generator"]
    assert rebound["authorized_at"] == original["authorized_at"]
    (link,) = rebound["lineage"]
    assert link["receipt_id"] == original["receipt_id"]
    assert link["head_sha"] == attested
    assert link["tree_digest"] == original["tree_digest"]
    assert link["changed_generated_paths"] == [REGISTRY]
    assert link["generator_digest"] == original["generator"]["digest"]
    assert len(link["receipt_sha256"]) == 64
    allowed, reason = release_allows_remote(ws)
    assert allowed, reason


def test_lineage_accumulates_across_successive_rebinds(ws: Path, gov_root: Path) -> None:
    original = _authorize_without_heal(ws, gov_root)
    _heal_and_commit(ws, gov_root)
    first = rebind_generated(ws, from_head=original["head_sha"], gov_root=gov_root)
    _git(ws, "commit", "-q", "--allow-empty", "-m", "no-op")
    second = rebind_generated(ws, from_head=first["head_sha"], gov_root=gov_root)
    assert [link["receipt_id"] for link in second["lineage"]] == [
        original["receipt_id"],
        first["receipt_id"],
    ]
    assert second["head_sha"] == current_head(ws)


# ---------------------------------------------------------------------------
# Every other delta refuses with "L4 receipt stale"
# ---------------------------------------------------------------------------


def test_non_generated_delta_refuses_stale(ws: Path, gov_root: Path) -> None:
    original = _authorize_without_heal(ws, gov_root)
    _heal_and_commit(ws, gov_root)
    (ws / "notes.txt").write_text("authored after the authorization\n", encoding="utf-8")
    _git(ws, "commit", "-q", "-am", "late authored change")
    with pytest.raises(RuntimeError, match="L4 receipt stale: governing inputs changed"):
        rebind_generated(ws, from_head=original["head_sha"], gov_root=gov_root)
    allowed, reason = release_allows_remote(ws)
    assert not allowed and "L4 receipt stale" in reason


def test_uncommitted_non_generated_delta_refuses_stale(ws: Path, gov_root: Path) -> None:
    original = _authorize_without_heal(ws, gov_root)
    _heal_and_commit(ws, gov_root)
    (ws / "untracked_input.py").write_text("x = 1\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="L4 receipt stale: governing inputs changed"):
        rebind_generated(ws, from_head=original["head_sha"], gov_root=gov_root)


def test_hand_edit_to_the_autonomy_manifest_is_not_a_generated_delta(
    ws: Path, gov_root: Path
) -> None:
    original = _authorize_without_heal(ws, gov_root)
    (ws / MANIFEST).write_text("tiers: {alpha: model_allowed}\n", encoding="utf-8")
    _git(ws, "commit", "-q", "-am", "hand edit to the routing SSOT")
    with pytest.raises(RuntimeError, match="L4 receipt stale: governing inputs changed"):
        rebind_generated(ws, from_head=original["head_sha"], gov_root=gov_root)


def test_generator_version_change_refuses_stale(ws: Path, gov_root: Path) -> None:
    original = _authorize_without_heal(ws, gov_root)
    _heal_and_commit(ws, gov_root)
    script = gov_root / "ops/scripts/sync_generated_artifacts.py"
    script.write_text(script.read_text() + "\n# v2\n", encoding="utf-8")
    with pytest.raises(
        RuntimeError,
        match=r"L4 receipt stale: generator identity changed.*sync_generated_artifacts\.py",
    ):
        rebind_generated(ws, from_head=original["head_sha"], gov_root=gov_root)


def test_generator_dependency_change_refuses_stale(ws: Path, gov_root: Path) -> None:
    original = _authorize_without_heal(ws, gov_root)
    _heal_and_commit(ws, gov_root)
    (gov_root / "ops/scripts/build_claude_skill_registry.py").write_text(
        "VERSION = 2\n", encoding="utf-8"
    )
    with pytest.raises(
        RuntimeError, match="L4 receipt stale: generator identity changed.*build_claude_skill"
    ):
        rebind_generated(ws, from_head=original["head_sha"], gov_root=gov_root)


def test_generator_input_change_refuses_stale(ws: Path, gov_root: Path) -> None:
    """A changed generator input (a skill) is a governing input, not output."""
    original = _authorize_without_heal(ws, gov_root)
    (ws / "skills" / "beta").mkdir()
    (ws / "skills" / "beta" / "SKILL.md").write_text("# beta\n", encoding="utf-8")
    _git(ws, "add", "skills/beta/SKILL.md")
    _git(ws, "commit", "-q", "-m", "add beta")
    _heal_and_commit(ws, gov_root)
    with pytest.raises(RuntimeError, match="L4 receipt stale: governing inputs changed"):
        rebind_generated(ws, from_head=original["head_sha"], gov_root=gov_root)


def test_receipt_without_recorded_inputs_cannot_be_rebound(ws: Path, gov_root: Path) -> None:
    original = _authorize_without_heal(ws, gov_root)
    legacy = {
        k: v
        for k, v in original.items()
        if k not in {"generator", "input_digest", "generated_outputs"}
    }
    write_autonomy_json(ws, RECEIPT_FILENAME, legacy)
    _heal_and_commit(ws, gov_root)
    with pytest.raises(RuntimeError, match="L4 receipt stale: the receipt records no governing"):
        rebind_generated(ws, from_head=original["head_sha"], gov_root=gov_root)


# ---------------------------------------------------------------------------
# An old receipt never validates a new head
# ---------------------------------------------------------------------------


def test_original_receipt_does_not_validate_the_healed_head(ws: Path, gov_root: Path) -> None:
    original = _authorize_without_heal(ws, gov_root)
    _heal_and_commit(ws, gov_root)
    assert current_head(ws) != original["head_sha"]
    allowed, reason = release_allows_remote(ws)
    assert not allowed
    assert "L4 receipt stale" in reason
    # Nothing rewrote the receipt behind the caller's back.
    assert load_receipt(ws)["head_sha"] == original["head_sha"]


def test_rebind_refuses_a_prior_head_the_receipt_does_not_attest(ws: Path, gov_root: Path) -> None:
    original = _authorize_without_heal(ws, gov_root)
    _heal_and_commit(ws, gov_root)
    with pytest.raises(RuntimeError, match="L4 receipt stale: receipt authorizes"):
        rebind_generated(ws, from_head=current_head(ws), gov_root=gov_root)
    assert load_receipt(ws)["receipt_id"] == original["receipt_id"]


def test_rebind_refuses_rewritten_history(ws: Path, gov_root: Path) -> None:
    original = _authorize_without_heal(ws, gov_root)
    _git(ws, "commit", "-q", "--amend", "-m", "rewritten")
    with pytest.raises(RuntimeError, match="L4 receipt stale: attested .* not an ancestor"):
        rebind_generated(ws, from_head=original["head_sha"], gov_root=gov_root)


def test_head_bound_v1_receipt_never_validates_a_new_head(ws: Path, gov_root: Path) -> None:
    original = _authorize_without_heal(ws, gov_root)
    v1 = {
        "schema": "l9.l4_local_release_receipt/v1",
        "phase": original["phase"],
        "stacked_branch": original["stacked_branch"],
        "head_sha": original["head_sha"],
    }
    write_autonomy_json(ws, RECEIPT_FILENAME, v1)
    assert release_allows_remote(ws)[0]
    _heal_and_commit(ws, gov_root)
    allowed, reason = release_allows_remote(ws)
    assert not allowed and "L4 receipt stale" in reason


# ---------------------------------------------------------------------------
# The publish path calls the re-attestation between the heal and the L4 check
# ---------------------------------------------------------------------------


def test_publish_path_rebinds_after_the_heal_commit_and_before_the_remote_check() -> None:
    text = (ROOT / "ops/scripts/open_pr_after_gate.sh").read_text(encoding="utf-8")
    heal = text.index("_commit_generated_heal || exit 1")
    rebind = text.index('_rebind_l4_after_generated_heal "$_heal_prior_head"')
    check = text.index("# L4 local autonomy — no mid-execution push")
    assert heal < rebind < check
    assert "rebind-generated" in text
    assert "extend-release" not in text[heal:check]


# --- auditor-contributed criteria (audit of PR #1618 @ c96a47ac, auditor session
# session_01X2K62G6jmAuLWXbkvyD69v). Lane spec task: a prior authorization is preserved
# only when independent verification establishes material equivalence, with "the changed
# paths exclusively generated outputs of those generators". A path under a declared output
# prefix whose bytes the generator does not produce from the unchanged inputs is not
# generated output; the real prefixes include .claude/settings.json and the Claude
# settings template, which configure the enforcement hooks. Each case below was rebound at
# the audited head. The producer satisfies these by changing the candidate, never by
# editing this section.
# AUDITOR-SECTION-BEGIN


def test_audit_a_hand_edit_under_an_output_prefix_is_not_rebound(ws: Path, gov_root: Path) -> None:
    original = _authorize_without_heal(ws, gov_root)
    (ws / REGISTRY).write_text(json.dumps({"skills": ["forged"]}) + "\n", encoding="utf-8")
    _git(ws, "commit", "-q", "-am", "hand edit inside a generated output")
    with pytest.raises(RuntimeError, match="L4 receipt stale"):
        rebind_generated(ws, from_head=original["head_sha"], gov_root=gov_root)
    assert load_receipt(ws)["receipt_id"] == original["receipt_id"]
    allowed, reason = release_allows_remote(ws)
    assert not allowed and "L4 receipt stale" in reason


def test_audit_a_hand_edit_after_a_genuine_heal_is_not_rebound(ws: Path, gov_root: Path) -> None:
    original = _authorize_without_heal(ws, gov_root)
    _heal_and_commit(ws, gov_root)
    (ws / REGISTRY).write_text(json.dumps({"skills": ["alpha", "forged"]}) + "\n", encoding="utf-8")
    _git(ws, "commit", "-q", "-am", "edit the regenerated output by hand")
    with pytest.raises(RuntimeError, match="L4 receipt stale"):
        rebind_generated(ws, from_head=original["head_sha"], gov_root=gov_root)


def test_audit_a_genuine_heal_is_still_rebound(ws: Path, gov_root: Path) -> None:
    original = _authorize_without_heal(ws, gov_root)
    _heal_and_commit(ws, gov_root)
    rebound = rebind_generated(ws, from_head=original["head_sha"], gov_root=gov_root)
    assert rebound["head_sha"] == current_head(ws)
    assert release_allows_remote(ws)[0]


# AUDITOR-SECTION-END
