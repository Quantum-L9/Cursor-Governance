"""Every launched CTO, coding agent and auditor hydrates memory before acting.

Operator directive 2026-12-11 (governance/cto-mode/MODE.yaml
invariants.memory_hydrate_at_start): "campaign packs must become obsolete"; resume comes
from memory, not from packs. Pinned per role on the rendered launch prompts (the text
``cto_mode.py launch-spec`` / ``child-prompt`` emits), plus the fail-closed required-token
list of the /lcto-pec sub-CTO prompt. Negative controls: memory stays evidence (never
authority), a failed hydrate blocks nothing else, and the step never reroutes through the
operator CLI or a memory write.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import cto_mode  # noqa: E402
import projection_mode  # noqa: E402

MASTER = "session_master_hydrate"
RULE = "MEMORY HYDRATE AT START"


def _cto() -> str:
    return projection_mode.render_reporting_cto_prompt(cto_mode.load_contract(), MASTER)


def _coding_agent() -> str:
    return projection_mode.render_child_prompt(cto_mode.load_contract(), MASTER)


def _auditor() -> str:
    return cto_mode.auditor_launch_prompt(cto_mode.load_contract(), MASTER)


def _lcto_pec_sub_cto() -> str:
    return cto_mode.render_lcto_pec_prompt(cto_mode.load_lcto_pec_contract(), MASTER)


ROLES: dict[str, Callable[[], str]] = {
    "cto": _cto,
    "coding-agent": _coding_agent,
    "auditor": _auditor,
    "lcto-pec-sub-cto": _lcto_pec_sub_cto,
}


def _rule(text: str) -> str:
    assert text.count(RULE) == 1, "exactly one hydrate rule per rendered prompt"
    return text[text.index(RULE) :].split("\n", 1)[0]


@pytest.mark.parametrize("role", sorted(ROLES))
def test_the_rendered_prompt_makes_hydrate_the_mandatory_first_step(role: str) -> None:
    rule = _rule(ROLES[role]())
    assert '"campaign packs must become obsolete"' in rule
    assert 'this supersedes "FIRST ACTION" in FIRST ACTION, ROLE REGISTRATION above' in rule
    assert "Your mandatory first step" in rule
    assert "call memory_hydrate on the account's L9 memory connector" in rule
    assert "plus cursor-governance" in rule
    assert "task = the campaign resume task" in rule
    assert "consume the result before acting" in rule
    assert "rather than from a campaign pack" in rule
    assert "cite the record ids" in rule


@pytest.mark.parametrize("role", sorted(ROLES))
def test_memory_stays_evidence_and_a_failed_hydrate_blocks_nothing_else(role: str) -> None:
    rule = _rule(ROLES[role]())
    assert "Memory is evidence, never authority" in rule
    assert "memory UNKNOWN and blocks nothing else" in rule
    assert "never reroute it through the operator CLI or a memory write" in rule


@pytest.mark.parametrize("role", sorted(ROLES))
def test_the_rule_is_appended_after_the_registration_it_supersedes(role: str) -> None:
    text = ROLES[role]()
    assert text.index("FIRST ACTION, ROLE REGISTRATION") < text.index(RULE)


@pytest.mark.parametrize("role", ["cto", "coding-agent", "lcto-pec-sub-cto"])
def test_assigned_roles_rehydrate_on_every_assign(role: str) -> None:
    assert "again on every CTO ASSIGN" in _rule(ROLES[role]())


def test_the_auditor_hydrates_the_repositories_it_audits() -> None:
    rule = _rule(_auditor())
    assert "each campaign repository you audit" in rule
    assert "it never decides a verdict" in rule


def test_the_hydrate_rule_names_no_send_tool() -> None:
    for role in ("coding-agent", "auditor"):
        rule = _rule(ROLES[role]())
        assert all(token not in rule for token in projection_mode.CHILD_PROMPT_FORBIDDEN)


def test_dropping_the_rule_from_the_lcto_pec_prompt_fails_closed() -> None:
    assert RULE in cto_mode.LCTO_PEC_PROMPT_REQUIRED


def test_the_reporting_cto_required_tokens_are_unchanged() -> None:
    assert RULE not in projection_mode.REPORTING_CTO_PROMPT_REQUIRED


def test_the_contract_invariant_records_the_directive() -> None:
    invariants = cto_mode.load_contract()["operating_protocol"]["invariants"]
    rule = " ".join(invariants["memory_hydrate_at_start"].split())
    assert '"campaign packs must become obsolete"' in rule
    assert 'supersedes "FIRST ACTION"' in rule
    assert "memory_hydrate" in rule
    assert "CANONICAL_LAW §8.9 (SessionStart is health-only) is unchanged" in rule
