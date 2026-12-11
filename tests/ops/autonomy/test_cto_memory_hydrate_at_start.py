"""Every launched CTO, coding agent and auditor hydrates memory first, then keeps using it.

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
    assert "your mandatory first step" in rule
    assert "Use the account's L9 memory connector in five mandatory steps" in rule
    assert "call memory_hydrate with namespaces" in rule
    assert "plus cursor-governance" in rule
    assert "task = the campaign resume task" in rule
    assert "consume the result before acting" in rule
    assert "rather than from a campaign pack" in rule
    assert "cite the record ids" in rule


#: CTO DIRECTIVE (master M-DIR-ALL-28): the five memory steps every role's rule carries.
FIVE_STEPS = (
    "(1) START: your mandatory first step",
    "(2) BEFORE EVERY DECISION, DESIGN OR FIX",
    "call memory_search across",
    "cursor-governance and dot-github",
    "memory_graph_search or memory_graph_semantic_search",
    "(3) Call memory_record_reuse whenever a retrieved record changes or confirms an action",
    "(4) Write one atomic memory_write_agent per confirmed lesson, root cause, rejected"
    " approach or decision",
    "memory_class insight, constraint or decision",
    "tags agent:<id>, campaign:<id> and one topic tag",
    "searching first",
    "(5) LANE CLOSE: call memory_synthesize_procedures over the lane's insight records",
    '"memory: hydrate <receipt>, reuse <n>, writes <n>"',
)
SNAPSHOT = (
    "CTO STATE SNAPSHOTS",
    "idempotency key <campaign>:<topic>:<UTC ts>",
    "referencing the prior snapshot's record id, never with supersedes",
)


@pytest.mark.parametrize("step", FIVE_STEPS)
@pytest.mark.parametrize("role", sorted(ROLES))
def test_the_rule_carries_all_five_memory_steps(role: str, step: str) -> None:
    rule = _rule(ROLES[role]())
    assert "you didn't instruct agents to enable memory components and use them at all" in rule
    assert step in rule


@pytest.mark.parametrize("role", sorted(ROLES))
def test_the_five_steps_are_in_order(role: str) -> None:
    rule = _rule(ROLES[role]())
    marks = [rule.index(f"({n}) ") for n in range(1, 6)]
    assert marks == sorted(marks)


@pytest.mark.parametrize("token", SNAPSHOT)
@pytest.mark.parametrize("role", ["cto", "lcto-pec-sub-cto"])
def test_cto_prompts_carry_state_snapshots(role: str, token: str) -> None:
    assert token in _rule(ROLES[role]())


@pytest.mark.parametrize("role", ["coding-agent", "auditor"])
def test_pool_prompts_carry_no_cto_state_snapshot(role: str) -> None:
    assert "CTO STATE SNAPSHOTS" not in _rule(ROLES[role]())


@pytest.mark.parametrize(
    ("role", "status"),
    [
        ("coding-agent", "Your CTO-STATUS: ready-to-merge carries the evidence line"),
        ("auditor", "Your CTO-STATUS: audited carries the evidence line"),
        ("cto", "Every CTO-STATUS for a merged lane carries the evidence line"),
        ("lcto-pec-sub-cto", "Every CTO-STATUS for a merged lane carries the evidence line"),
    ],
)
def test_the_lane_closing_status_carries_the_evidence_line(role: str, status: str) -> None:
    assert status in _rule(ROLES[role]())


@pytest.mark.parametrize("role", sorted(ROLES))
def test_memory_stays_evidence_and_a_failed_call_blocks_nothing_else(role: str) -> None:
    rule = _rule(ROLES[role]())
    assert "Memory is evidence, never authority" in rule
    assert "memory UNKNOWN and blocks nothing else" in rule
    assert "never reroute it through the operator CLI" in rule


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
    assert "M-DIR-ALL-28" in rule
    for tool in (
        "memory_search",
        "memory_record_reuse",
        "memory_write_agent",
        "memory_synthesize_procedures",
    ):
        assert tool in rule
    assert "CANONICAL_LAW §8.9 (SessionStart is health-only) is unchanged" in rule
