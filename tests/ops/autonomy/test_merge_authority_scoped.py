"""D02-S: the scoped merge-authority mode (L9-ORG-007 class boundary, CG-ARC-01 D-02 R1).

Lane spec ``docs/campaigns/CG-ARC-01/lanes/D02-S.md``. The root ``conftest.py`` pins
``strict``; each test sets the mode it exercises. The shipped switch stays ``disabled``
(activating any mode is the operator's R5).
"""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
AUTONOMY = REPO / "ops" / "autonomy"
sys.path.insert(0, str(AUTONOMY))
sys.path.insert(0, str(REPO / "ops" / "scripts"))

import authorize_merge  # noqa: E402
import merge_authority_switch as switch  # noqa: E402
import merge_gate  # noqa: E402
import stack_safe_merge  # noqa: E402

SHA = "a" * 40
SLUG = "Quantum-L9/Cursor-Governance"

#: One real example file per path-bearing class (acceptance item 4).
CLASS_EXAMPLES = {
    "canonical_policy": [
        "ORG_INVARIANTS.yaml",
        "CANONICAL_LAW.md",
        "governance/authority-bindings/auditor-execution.yaml",
        "governance/policy/contracts/policy-change.v1.schema.json",
    ],
    "policy_schemas": [
        "schemas/org-invariants.schema.json",
        "governance/ASSERTION_TYPES.yaml",
        "releases/POLICY_RELEASE.schema.yaml",
    ],
    "validators": [
        "ops/scripts/validate_max_velocity.py",
        "ops/autonomy/local_execution_gate.py",
        "ops/autonomy/merge_gate.py",
        "ops/autonomy/authorize_merge.py",
        "ops/autonomy/stack_safe_merge.py",
        "ops/autonomy/github_merge_authorization.py",
        "ops/autonomy/operator_merge_instruction.py",
        "ops/autonomy/merge_authority_switch.py",
    ],
    "renderers": [
        "ops/scripts/project_llm_rules.py",
        "ops/scripts/sync_generated_artifacts.py",
        "tools/authority/produce_projection_bundle.py",
    ],
    "governance_workflows": [".github/workflows/branch-hygiene.yml"],
    "codeowners": ["CODEOWNERS"],
    "release_controls": ["releases/README.md"],
    "bypass_configuration": [
        "ops/config/merge-authority.json",
        "ops/config/root-file-protection.json",
    ],
    "exemption_policy": [
        ".github/governance/waivers.yaml",
        "ops/autonomy/git_execution_exemption.py",
    ],
}


def _files(*names: str):  # type: ignore[no-untyped-def]
    return lambda repo, pr: list(names)


def _scoped(monkeypatch: pytest.MonkeyPatch, files: Sequence[str] | None) -> None:
    monkeypatch.setenv(switch.ENV_OVERRIDE, "scoped")

    def reader(repo: str, pr: int | str) -> list[str]:
        if files is None:
            raise RuntimeError("gh api: HTTP 502")
        return list(files)

    monkeypatch.setattr(switch, "changed_files", reader)


# --- 1-3: the map and the mode ------------------------------------------------------


def test_shipped_switch_stays_disabled_and_carries_the_class_map(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(switch.ENV_OVERRIDE)
    payload = json.loads(switch.SWITCH_FILE.read_text(encoding="utf-8"))
    assert payload["enforcement"] == "disabled"
    assert switch.mode() == switch.DISABLED
    class_map = switch.load_class_map()
    assert class_map is not None
    names = {entry["class"] for entry in class_map}
    assert names == {*CLASS_EXAMPLES, "ruleset_bindings"}
    ruleset = next(e for e in payload["governance_classes"] if e["class"] == "ruleset_bindings")
    assert ruleset["paths"] == [] and "platform only" in ruleset["note"]


def test_scoped_is_a_known_mode(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(switch.ENV_OVERRIDE)
    path = tmp_path / "m.json"
    path.write_text('{"enforcement": "scoped"}', encoding="utf-8")
    assert switch.mode(path) == switch.SCOPED


@pytest.mark.parametrize(
    ("klass", "example"),
    [(k, f) for k, files in CLASS_EXAMPLES.items() for f in files],
)
def test_each_class_glob_matches_its_example(klass: str, example: str) -> None:
    class_map = switch.load_class_map()
    assert class_map is not None
    assert klass in switch.match_classes([example], class_map), example
    assert (REPO / example).exists(), f"example {example} is not a real file"


def test_merge_gate_alone_is_governance_sensitive(monkeypatch: pytest.MonkeyPatch) -> None:
    _scoped(monkeypatch, ["ops/autonomy/merge_gate.py"])
    decision = switch.human_required(SLUG, 12)
    assert decision.human_required and "validators" in decision.classes
    assert switch.routine(SLUG, 12) is False


def test_docs_only_pr_is_routine(monkeypatch: pytest.MonkeyPatch) -> None:
    _scoped(monkeypatch, ["docs/roadmap/x.md", "README.md", "docs/campaigns/y/lanes/Z.md"])
    decision = switch.human_required(SLUG, 12)
    assert not decision.human_required and decision.classes == {}
    assert switch.routine(SLUG, 12) is True


def test_a_rename_out_of_a_class_is_still_sensitive(monkeypatch: pytest.MonkeyPatch) -> None:
    # changed_files reports a rename by both names; either one in a class is enough.
    _scoped(monkeypatch, ["docs/old_gate.md", "ops/autonomy/merge_gate.py"])
    assert switch.routine(SLUG, 12) is False


@pytest.mark.parametrize("files", [None, []], ids=["unreadable", "empty"])
def test_scoped_fails_closed_when_the_changed_files_are_unknown(
    monkeypatch: pytest.MonkeyPatch, files: list[str] | None
) -> None:
    _scoped(monkeypatch, files)
    decision = switch.human_required(SLUG, 12)
    assert decision.human_required and "fail closed" in decision.reason
    assert switch.routine(SLUG, 12) is False


@pytest.mark.parametrize(
    "body",
    [
        '{"enforcement": "scoped"}',
        '{"enforcement": "scoped", "governance_classes": []}',
        '{"enforcement": "scoped", "governance_classes": [{"class": "x"}]}',
        '{"enforcement": "scoped", "governance_classes": [{"class": "x", "paths": [1]}]}',
    ],
)
def test_scoped_fails_closed_when_the_map_is_unreadable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, body: str
) -> None:
    monkeypatch.delenv(switch.ENV_OVERRIDE)
    path = tmp_path / "m.json"
    path.write_text(body, encoding="utf-8")
    decision = switch.human_required(SLUG, 12, path=path, files_reader=_files("README.md"))
    assert decision.human_required and "map unreadable" in decision.reason


def test_changed_files_refuses_a_cut_list(monkeypatch: pytest.MonkeyPatch) -> None:
    class Done:
        returncode = 0
        stderr = ""
        stdout = json.dumps([{"filename": f"f{i}.md"} for i in range(100)])

    monkeypatch.setattr(switch.subprocess, "run", lambda *a, **k: Done())
    with pytest.raises(RuntimeError, match="may be cut"):
        switch.changed_files(SLUG, 12)


# --- the shared evaluation in each merge tool ---------------------------------------


def test_stack_safe_merge_authorizes_a_routine_pr_without_a_human(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _scoped(monkeypatch, ["docs/x.md"])
    monkeypatch.setattr(stack_safe_merge, "live_head_sha", lambda repo, pr: SHA)
    status = stack_safe_merge.authorization_status(SLUG, "12", SHA, path=tmp_path / "none.json")
    assert status["status"] == "AUTHORIZED" and status["channel"] == "scoped_routine"
    assert status["authorizer"] is None


def test_stack_safe_merge_holds_a_sensitive_pr_for_a_human(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _scoped(monkeypatch, ["ops/autonomy/merge_gate.py"])
    monkeypatch.setattr(stack_safe_merge, "live_head_sha", lambda repo, pr: SHA)
    monkeypatch.setattr(
        stack_safe_merge,
        "_github_authorization",
        lambda repo, pr, head: {"authorized": False, "reason": "no human record"},
    )
    status = stack_safe_merge.authorization_status(SLUG, "12", SHA, path=tmp_path / "none.json")
    assert status["status"] == "MERGE_PENDING"


def test_routine_merge_carries_the_audit_bar_whatever_the_policy_mode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _scoped(monkeypatch, ["docs/x.md"])
    import merge_policy  # noqa: PLC0415

    monkeypatch.setattr(merge_policy, "mode_for", lambda repo, path=None: ("off", None))
    seen: list[str] = []

    def evaluate(*args: object, **kwargs: object) -> merge_policy.Precondition:
        seen.append("evaluated")
        return merge_policy.Precondition(
            repo=SLUG,
            pr=12,
            head_sha=SHA,
            findings=(merge_policy.Finding("VERDICT_MISSING", "no verdict"),),
        )

    monkeypatch.setattr(merge_policy, "evaluate", evaluate)
    monkeypatch.setattr(stack_safe_merge, "_verdict_client", lambda: object())
    monkeypatch.setattr(stack_safe_merge, "_checks_client", lambda: object())
    pending = stack_safe_merge.merge_precondition(SLUG, "12", SHA)
    assert seen == ["evaluated"]
    assert pending is not None and pending["status"] == "MERGE_PENDING"


def _run_argv(pr: str = "12") -> list[str]:
    return ["--repo", SLUG, "--pr", pr, "--head-sha", SHA, "--run"]


def test_merge_gate_admits_a_routine_stack_safe_run(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _scoped(monkeypatch, ["docs/x.md"])
    monkeypatch.setenv("L9_MERGE_AUTHORIZATION_FILE", str(tmp_path / "none.json"))
    monkeypatch.delenv("L9_MERGE_AUTHORIZED", raising=False)
    monkeypatch.setattr(merge_gate, "_github_authorizes", lambda repo, pr, head: False)
    assert merge_gate._stack_safe_run_reason(_run_argv()) is None


def test_merge_gate_denies_a_sensitive_stack_safe_run(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _scoped(monkeypatch, ["ops/autonomy/merge_gate.py"])
    monkeypatch.setenv("L9_MERGE_AUTHORIZATION_FILE", str(tmp_path / "none.json"))
    monkeypatch.delenv("L9_MERGE_AUTHORIZED", raising=False)
    monkeypatch.setattr(merge_gate, "_github_authorizes", lambda repo, pr, head: False)
    assert merge_gate._stack_safe_run_reason(_run_argv()) is not None


def test_merge_gate_keeps_raw_merges_under_the_grant_check(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _scoped(monkeypatch, ["docs/x.md"])
    monkeypatch.setenv("L9_MERGE_AUTHORIZATION_FILE", str(tmp_path / "none.json"))
    monkeypatch.delenv("L9_MERGE_AUTHORIZED", raising=False)
    monkeypatch.setattr(merge_gate, "_github_authorizes", lambda repo, pr, head: False)
    command = f"gh pr merge 12 --repo {SLUG} --merge --match-head-commit {SHA}"
    assert merge_gate.evaluate("Bash", {"command": command}) is not None


def test_authorize_merge_needs_no_terminal_confirmation_for_a_routine_pr(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _scoped(monkeypatch, ["docs/x.md"])
    assert authorize_merge.merge_authority_switch.routine(SLUG, "12") is True
    _scoped(monkeypatch, ["CODEOWNERS"])
    assert authorize_merge.merge_authority_switch.routine(SLUG, "12") is False


# --- 5: disabled is unchanged -------------------------------------------------------


def test_disabled_never_reads_the_map_or_the_files(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(switch.ENV_OVERRIDE, "disabled")

    def explode(*args: object, **kwargs: object) -> list[str]:
        raise AssertionError("disabled mode must not read the PR's files")

    monkeypatch.setattr(switch, "changed_files", explode)
    monkeypatch.setattr(switch, "load_class_map", explode)
    assert switch.routine(SLUG, 12) is False
    assert switch.human_required(SLUG, 12).human_required is False


def test_disabled_authorization_record_is_unchanged(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv(switch.ENV_OVERRIDE, "disabled")
    monkeypatch.setattr(
        switch, "changed_files", lambda *a: (_ for _ in ()).throw(AssertionError("read"))
    )
    monkeypatch.setattr(stack_safe_merge, "live_head_sha", lambda repo, pr: SHA)
    status = stack_safe_merge.authorization_status(SLUG, "12", SHA, path=tmp_path / "none.json")
    assert status == {
        "repo": SLUG,
        "pr": 12,
        "requested_head_sha": SHA,
        "head_sha": SHA,
        "status": "AUTHORIZED",
        "reason": "merge-authority enforcement disabled (CANONICAL_LAW §6.2.16)",
        "channel": "enforcement_disabled",
        "authorizer": "operator",
    }
    # The disabled gate itself is pinned by test_merge_authority_switch (its suite is the one
    # conftest exempts from the merge-queue stub); this lane does not touch that branch.


def test_strict_never_waives(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(switch.ENV_OVERRIDE, "strict")
    monkeypatch.setattr(switch, "changed_files", _files("docs/x.md"))
    assert switch.routine(SLUG, 12) is False
    assert switch.human_required(SLUG, 12).human_required is True
