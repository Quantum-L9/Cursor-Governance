"""Auditor mode names the one audit methodology; naming it is neither invocation nor evidence.

Campaign L9-AUDITOR-SUCCESSOR-CONVERGENCE-01 (operator, 2026-12-26). Spec:
docs/campaigns/L9-AUDITOR-SUCCESSOR-CONVERGENCE-01/LANE-SPEC.md.

* l9-pr-audit is the single audit methodology, with its two existing profiles.
* /auditor stays an independently executable semantic binding: it invokes no skill, the skill
  stays explicit-only, and a contract without the block still loads.
* ACTIVE is not evidence that an audit ran: only a cited, re-verified bundle is
  ``skill-bundle (verified)``; a verdict citing none stays ``auditor-judgment (bundle not
  provided)`` (operator CIR-D1 A, 2026-12-12), and this lane changes neither class.
* The Auditor-owned instruction surfaces name only contribution routes the existing gates
  admit, and state truthfully which one is refused today.
"""

from __future__ import annotations

import re
import sys
import types
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import audit_verdict  # noqa: E402
import auditor_mode  # noqa: E402
import projection_mode  # noqa: E402
import session_role  # noqa: E402

SKILL = REPO / "skills/l9-pr-audit/SKILL.md"
PROFILE = REPO / "skills/l9-pr-audit/references/swarm-auditor-profile.md"
COMMAND = REPO / "commands/auditor.md"


@pytest.fixture(autouse=True)
def _no_ambient_session(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in auditor_mode.SESSION_ENVS:
        monkeypatch.delenv(name, raising=False)


def _contract() -> dict:
    return yaml.safe_load(auditor_mode.MODE_CONTRACT.read_text(encoding="utf-8"))


def _evaluate(tmp_path: Path, status: str) -> dict:
    ws = tmp_path / "ws"
    ws.mkdir()
    auditor_mode.MODE.request(ws, session_id="s")

    def verify(_binding, _root):
        return {"status": status, "reason": "test"}

    return auditor_mode.MODE.evaluate(ws, verify=verify, session_id="s")


# --- one methodology, two existing profiles ----------------------------------------------


def test_the_contract_names_one_methodology_and_its_two_existing_profiles() -> None:
    block = _contract()["methodology"]
    assert block["skill"] == "l9-pr-audit"
    assert block["single_methodology"] is True
    assert [profile["id"] for profile in block["profiles"]] == ["swarm-auditor", "deep-audit"]
    for profile in block["profiles"]:
        assert profile["procedure"].startswith("skills/l9-pr-audit/")
        assert profile["runtime"].startswith("skills/l9-pr-audit/scripts/")
        assert (REPO / profile["procedure"]).is_file()
        assert (REPO / profile["runtime"]).is_file()
    skill = SKILL.read_text(encoding="utf-8")
    assert "| | `deep-audit` | `swarm-auditor` (CTO Auditor) |" in skill


def test_the_named_evidence_classes_are_the_verdict_verifiers_own() -> None:
    evidence = _contract()["methodology"]["execution_evidence"]
    assert evidence["verifier"] == "ops/autonomy/audit_verdict.py"
    assert evidence["verified"] == audit_verdict.EVIDENCE_CLASS_BUNDLE
    assert evidence["unverified"] == audit_verdict.EVIDENCE_CLASS_JUDGMENT


# --- naming is not invocation --------------------------------------------------------------


def test_the_mode_still_depends_on_no_skill_and_the_skill_stays_explicit_only() -> None:
    doc = _contract()
    assert doc["intended_consumer"]["depends_on_skill"] is False
    assert doc["activation"]["skill_presence_alone_activates"] is False
    frontmatter = SKILL.read_text(encoding="utf-8").split("---", 2)[1]
    assert yaml.safe_load(frontmatter)["disable-model-invocation"] is True


def test_an_active_report_names_the_methodology_without_invoking_it(tmp_path: Path) -> None:
    report = _evaluate(tmp_path, projection_mode.ADMITTED)
    assert report["mode"] == "ACTIVE"
    named = report["methodology"]
    assert named["skill"] == "l9-pr-audit"
    assert named["invoked_by_this_mode"] is False
    assert named["activation_is_execution_evidence"] is False
    assert {profile["id"] for profile in named["profiles"]} == {"swarm-auditor", "deep-audit"}


def test_a_blocked_report_names_no_methodology(tmp_path: Path) -> None:
    report = _evaluate(tmp_path, "BLOCKED")
    assert report["mode"] == "BLOCKED"
    assert "methodology" not in report


def test_a_contract_without_the_block_still_loads_and_names_nothing() -> None:
    doc = _contract()
    del doc["methodology"]
    assert auditor_mode.methodology(doc) is None


@pytest.mark.parametrize(
    ("mutate", "reason"),
    [
        (
            lambda b: b["profiles"][0].__setitem__("runtime", "skills/l9-pr-audit/absent.py"),
            "METHODOLOGY_ABSENT: skills/l9-pr-audit/absent.py",
        ),
        (
            lambda b: b.__setitem__("contract", "skills/absent/SKILL.md"),
            "METHODOLOGY_ABSENT: skills/absent/SKILL.md",
        ),
        (lambda b: b.__setitem__("profiles", []), "METHODOLOGY_MALFORMED: profiles"),
        (
            lambda b: b.__setitem__("single_methodology", False),
            "METHODOLOGY_MALFORMED: single_methodology",
        ),
        (lambda b: b["profiles"][1].pop("invoked_by"), "METHODOLOGY_MALFORMED: profile"),
    ],
    ids=["absent-runtime", "absent-contract", "no-profiles", "second-methodology", "no-invoker"],
)
def test_a_methodology_that_is_not_there_is_rejected_by_name(mutate, reason: str) -> None:
    doc = _contract()
    mutate(doc["methodology"])
    with pytest.raises(auditor_mode.ContractError) as refused:
        auditor_mode.methodology(doc)
    assert str(refused.value) == reason


def test_a_malformed_methodology_rejects_the_committed_contract(tmp_path: Path) -> None:
    doc = _contract()
    doc["methodology"]["profiles"][0]["procedure"] = "skills/l9-pr-audit/references/absent.md"
    contract = tmp_path / "MODE.yaml"
    contract.write_text(yaml.safe_dump(doc), encoding="utf-8")
    with pytest.raises(auditor_mode.ContractError, match="METHODOLOGY_ABSENT"):
        auditor_mode.MODE.load_contract(contract)


# --- ACTIVE is not execution evidence ------------------------------------------------------


def test_a_verdict_citing_no_bundle_is_judgment_never_verified() -> None:
    cited = types.SimpleNamespace(audit_evidence=object())
    uncited = types.SimpleNamespace(audit_evidence=None)
    assert audit_verdict.evidence_class(uncited) == "auditor-judgment (bundle not provided)"
    assert audit_verdict.evidence_class(cited) == "skill-bundle (verified)"


def test_the_command_says_active_is_not_an_audit_and_names_both_entries() -> None:
    text = COMMAND.read_text(encoding="utf-8")
    assert "`mode: ACTIVE` is not evidence" in text
    assert "`swarm-auditor`" in text and "`deep-audit`" in text
    assert "do not start the skill on your own" in text
    assert "invokes no skill" in text


# --- contribution routes: only what the gates admit ----------------------------------------

_PRODUCER_PUSH = re.compile(
    r"(commit|push)[^.\n]{0,80}\b(to|onto)\b[^.\n]{0,40}"
    r"(producer(?:'s)? branch|lane(?:'s)? (?:PR|pull request) branch"
    r"|builder(?:'s)? (?:PR )?branch)",
    re.I,
)


@pytest.mark.parametrize("path", [SKILL, PROFILE, COMMAND], ids=lambda p: p.name)
def test_no_auditor_owned_surface_directs_a_push_onto_the_producer_branch(path: Path) -> None:
    for line in path.read_text(encoding="utf-8").splitlines():
        hit = _PRODUCER_PUSH.search(line)
        if hit:
            assert re.search(r"\bnever\b|\brefuse|\bdenied\b", line, re.I), line


def test_the_skill_names_the_two_routes_that_exist_and_retires_neither() -> None:
    skill = SKILL.read_text(encoding="utf-8")
    assert "ops/autonomy/audit_patch.py export" in skill
    assert "auditor_patch_route_decision" in skill
    assert "contribution_admission" in skill
    assert "no\n   route is retired here and none is declared canonical" in skill
    assert (REPO / "ops/autonomy/audit_patch.py").is_file()
    gate = (REPO / "ops/autonomy/coding_agent_binding_gate.py").read_text(encoding="utf-8")
    assert "def auditor_patch_route_decision(" in gate
    publication = (REPO / "ops/autonomy/first_publication_gate.py").read_text(encoding="utf-8")
    assert "def contribution_admission(" in publication


def test_the_skills_statement_about_host_attestation_is_true_today() -> None:
    """The skill says the stacked PR is refused for want of host attestation. When
    ``host_attestation`` starts admitting, this fails and the skill text must change with it."""
    reason = session_role.host_attestation({}, "session")
    assert reason is not None and reason.startswith(session_role.HOST_ATTESTATION_UNAVAILABLE)
    for path in (SKILL, PROFILE):
        assert "HOST_ATTESTATION_UNAVAILABLE" in path.read_text(encoding="utf-8")
