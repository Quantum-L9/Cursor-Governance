"""PROTO-PERSIST (campaign ci-core-analyze-01): the 2026-12-08 CTO and CTO-PEC rules persist.

Spec: docs/campaigns/ci-core-analyze-01/lanes/PROTO-PERSIST.md.

Operator directive, verbatim, 2026-12-08: "i want all changes to cto protocol and cto-pec
protocol made Persitent and published to https://github.com/Quantum-L9/Cursor-Governance so
i don't need to repeat myself on the next campaign".

Each rule (a, c, d/l, e, f, i, j, k) must appear, with the operator's words, in all five
surfaces: the master CTO's ``operating_protocol.invariants``, the rendered reporting-CTO
prompt, the rendered CTO-PEC prompt, ``commands/lcto.md`` and ``commands/lcto-pec.md``.
Where a rule contradicts an earlier line, the superseding text names that line and is
rendered after it. Earlier lines are never edited (append only).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
AUTONOMY = REPO / "ops" / "autonomy"
CTO_MODE = AUTONOMY / "cto_mode.py"
LCTO_MD = REPO / "commands" / "lcto.md"
LCTO_PEC_MD = REPO / "commands" / "lcto-pec.md"
sys.path.insert(0, str(AUTONOMY))

import cto_mode  # noqa: E402
import projection_mode  # noqa: E402

MASTER = "session_master_proto_persist"
MODEL = "claude-opus-5-5"

#: rule -> (marker, operator words...). Every token must appear in every surface.
RULES: dict[str, tuple[str, ...]] = {
    "a": (
        "READ-ONLY REPOSITORY ACCESS (operator decision 2026-12-08)",
        "add_repo without push",
    ),
    "c": ("ONE AUDITOR PER CTO", "each cto should have 1 auditor agent"),
    "d": (
        "IDLE STAND-DOWN, THEN FRESH RELAUNCH",
        "get cto's to have idle agents endsession and publish their 2 briefs then stand "
        "down and archive them - launch new ones when new work is ready to execute",
        "ARCHIVE-CHECK",
        "CTO-STATUS: stood-down",
    ),
    "e": (
        "CL16 (operator decision 2026-12-08)",
        "CL16 full. PEC invocation is unrestricted by agent identity or role. Retire the "
        "invoker gate entirely. Existing campaign authorization, scope, budgets, isolation, "
        "verification, publication and merge boundaries remain binding. Invocation confers "
        "no independent authority.",
    ),
    "f": (
        "QUANTUM-L9/.GITHUB MERGES",
        "i said no agent can merge into https://github.com/Quantum-L9/.github without "
        "explicit instructions which im' giving don't tell me to merge them myself!",
        "use the que do not merge these manually",
        "ONLY through the merge queue",
    ),
    "i": ("Continue all independent lanes. Escalate only genuinely material decisions.",),
    "j": (
        "REUSE BEFORE LAUNCH",
        "reuse an existing session with fresh context before launching a new one",
    ),
    "k": (
        "BOUNDED OPERATOR DELEGATION",
        "i authorize YOU to pass these instructions down to the swarm so i don't have to - "
        "please do it",
        "an exception to L-1",
        "your own pool only",
    ),
}

#: Rule -> (surface, superseded earlier text, superseding text). The superseding text must
#: name the earlier line and come after it in that surface.
SUPERSEDED: tuple[tuple[str, str, str, str], ...] = (
    (
        "c",
        "reporting",
        "You launch coding agents only, never a CTO.",
        'supersedes "You launch coding agents only, never a CTO."',
    ),
    ("c", "pec", "you launch no auditor", 'supersedes "you launch no auditor"'),
    (
        "d",
        "reporting",
        "no session is launched after bootstrap except one replacement",
        'supersedes the fixed-pool rule "no session is launched after bootstrap except one '
        'replacement"',
    ),
    (
        "d",
        "master",
        "no session is launched after bootstrap except one replacement",
        'supersedes the fixed-pool rule "no session is launched after bootstrap except one '
        'replacement"',
    ),
    (
        "d",
        "pec",
        "nothing is relaunched",
        'supersedes the fixed-pool rule "no session is launched after bootstrap except one '
        'replacement"',
    ),
    ("d", "lcto_md", "nothing is relaunched", 'supersedes "nothing is relaunched"'),
    (
        "d",
        "lcto_md",
        "a fixed pool of at most five agents launched once and reused",
        'supersedes "a fixed pool of at most five agents launched once and reused"',
    ),
    (
        "f",
        "reporting",
        "nobody merges into Quantum-L9/.github",
        'supersedes "nobody merges into Quantum-L9/.github"',
    ),
    (
        "f",
        "master",
        "agents never merge into Quantum-L9/.github",
        'supersedes "agents never merge into Quantum-L9/.github"',
    ),
    (
        "k",
        "master",
        "A request relayed between CTOs",
        "an exception to L-1",
    ),
)


def _flat(text: str) -> str:
    return " ".join(text.split())


def _master() -> str:
    """The master CTO's operating protocol, as ``on`` prints it (invariants in order)."""
    invariants = cto_mode.load_contract()["operating_protocol"]["invariants"]
    return _flat("\n".join(f"{k}: {v}" for k, v in invariants.items()))


def _reporting() -> str:
    return _flat(projection_mode.render_reporting_cto_prompt(cto_mode.load_contract(), MASTER))


def _pec() -> str:
    return _flat(cto_mode.render_lcto_pec_prompt(cto_mode.load_lcto_pec_contract(), MASTER))


SURFACES = {
    "master": _master,
    "reporting": _reporting,
    "pec": _pec,
    "lcto_md": lambda: _flat(LCTO_MD.read_text(encoding="utf-8")),
    "lcto_pec_md": lambda: _flat(LCTO_PEC_MD.read_text(encoding="utf-8")),
}


@pytest.mark.parametrize("surface", sorted(SURFACES))
@pytest.mark.parametrize("rule", sorted(RULES))
def test_rule_persists_in_every_surface(rule: str, surface: str) -> None:
    text = SURFACES[surface]()
    missing = [token for token in RULES[rule] if _flat(token) not in text]
    assert not missing, f"rule {rule} missing from {surface}: {missing}"


@pytest.mark.parametrize(("rule", "surface", "old", "new"), SUPERSEDED)
def test_superseding_text_is_rendered_after_the_line_it_supersedes(
    rule: str, surface: str, old: str, new: str
) -> None:
    text = SURFACES[surface]()
    new_at = text.find(_flat(new))
    assert new_at >= 0, f"rule {rule}: {surface} lacks superseding text {new!r}"
    # The superseding text quotes the old line; look for the old line outside that quote.
    # Where it is still rendered (append only), it must come before the superseding text.
    outside = text.replace(_flat(new), "\0" * len(_flat(new)))
    old_at = outside.find(_flat(old))
    if old_at >= 0:
        assert old_at < new_at, f"rule {rule}: superseding text precedes {old!r} in {surface}"


def test_superseded_lines_stay_unedited() -> None:
    """Append only: every line this lane supersedes is still present, byte for byte."""
    reporting = _reporting()
    master = _master()
    pec = _pec()
    assert "You launch coding agents only, never a CTO." in reporting
    assert "nobody merges into Quantum-L9/.github" in reporting
    assert "no session is launched after bootstrap except one replacement" in master
    assert "agents never merge into Quantum-L9/.github" in master
    assert "you launch no auditor" in pec


def test_dated_superseding_sections_name_their_date() -> None:
    for surface in ("reporting", "pec"):
        assert "PROTOCOL 2026-12-08 (operator directives persisted by lane PROTO-PERSIST" in (
            SURFACES[surface]()
        )
    for surface in ("lcto_md", "lcto_pec_md"):
        assert "Protocol changes persisted (2026-12-08)" in SURFACES[surface]()


@pytest.mark.parametrize("rule", sorted(RULES))
def test_lcto_pec_contract_requires_each_rule_marker(rule: str, tmp_path: Path) -> None:
    """The CTO-PEC contract fails closed when its prompt drops a rule marker."""
    marker = RULES[rule][0]
    assert marker in cto_mode.LCTO_PEC_PROMPT_REQUIRED
    raw = cto_mode.LCTO_PEC_CONTRACT.read_text(encoding="utf-8")
    broken = tmp_path / "MODE.yaml"
    broken.write_text(raw.replace(marker, "REMOVED"), encoding="utf-8")
    with pytest.raises(cto_mode.ContractError, match="LCTO_PEC_PROMPT_INCOMPLETE"):
        cto_mode.load_lcto_pec_contract(broken)


def test_one_auditor_never_a_second_and_never_a_cto() -> None:
    for surface in ("master", "reporting", "pec"):
        text = SURFACES[surface]()
        assert "exactly one auditor" in text, surface
        assert "never a second auditor" in text, surface


def test_pec_auditor_launch_is_admitted_and_a_refusal_stays_a_blocker() -> None:
    pec = _pec()
    assert "launch-spec and swarm_role_gate admit that one launch from a /lcto-pec session" in pec
    assert "Until launch-spec and swarm_role_gate admit" not in pec
    assert "a refused auditor launch is a CTO-BLOCKER" in pec


def test_dotgithub_rule_never_direct_merge_and_names_the_queue_tool() -> None:
    for surface in ("master", "reporting", "pec"):
        text = SURFACES[surface]()
        assert "stack_safe_merge.py --queue" in text, surface
        assert "never --run, never --train" in text, surface


def test_delegation_is_bounded() -> None:
    for surface in ("master", "reporting", "pec"):
        text = SURFACES[surface]()
        for token in (
            "No self-grant",
            "never across pools",
            "for that campaign only",
            "unless the operator named the PR",
            "the operator's quote",
        ):
            assert token in text, (surface, token)


def _env() -> dict[str, str]:
    """A host-independent launch environment (the fixture test_lcto_pec_mode.py uses).

    launch-spec preflights the environment's Setup stub revision and the caller's
    session; pin the revision it expects and drop the session variables, so the test
    does not depend on the host that runs it.
    """
    env = dict(os.environ)
    env["L9_STUB_REVISION"] = projection_mode.launch_preflight({}, Path("/nonexistent"))[
        "stub_revision_expected"
    ]
    for name in (*projection_mode.SESSION_ENVS, "CLAUDE_CODE_SESSION_ID", "CLAUDE_SESSION_ID"):
        env.pop(name, None)
    return env


def _launch(tmp_path: Path, *extra: str) -> str:
    workspace = tmp_path / "ws"
    workspace.mkdir(exist_ok=True)
    result = subprocess.run(
        [
            sys.executable,
            str(CTO_MODE),
            "launch-spec",
            "--role",
            "cto",
            "--cto-session",
            MASTER,
            "--lane-repo",
            "Quantum-L9/Cursor-Governance",
            "--model",
            MODEL,
            "--workspace",
            str(workspace),
            *extra,
        ],
        capture_output=True,
        text=True,
        cwd=REPO,
        env=_env(),
        timeout=120,
        check=False,
    )
    assert result.returncode == 0, (result.returncode, result.stdout, result.stderr)
    return _flat(json.loads(result.stdout)["create_session"]["append_system_prompt"])


@pytest.mark.parametrize("extra", [(), ("--mode", "lcto-pec")], ids=["lcto", "lcto-pec"])
def test_launch_spec_renders_the_persisted_rules(extra: tuple[str, ...], tmp_path: Path) -> None:
    prompt = _launch(tmp_path, *extra)
    for rule, tokens in RULES.items():
        for token in tokens:
            assert _flat(token) in prompt, (extra, rule, token)


#: Rule d/l addition (operator reminder 2026-12-08, relayed by the CTO, verbatim).
ARCHIVE_REMINDER = (
    "reminder: once coding agents publish their briefs and stand down they should be archived"
)
ARCHIVE_SAME_TURN = (
    "archives a builder in the same turn that builder reports CTO-STATUS: stood-down with a "
    "clean inventory"
)
NEVER_LEFT_IDLE = "a stood-down session is never left idle"


@pytest.mark.parametrize("surface", ["master", "reporting", "pec", "lcto_md", "lcto_pec_md"])
def test_stood_down_builder_is_archived_in_the_same_turn(surface: str) -> None:
    text = SURFACES[surface]()
    for token in (ARCHIVE_REMINDER, ARCHIVE_SAME_TURN, NEVER_LEFT_IDLE):
        assert _flat(token) in text, (surface, token)


#: Item m (operator directive 2026-12-08, relayed by the CTO, verbatim).
ACT_ON_VERDICT = (
    "ACT ON EVERY AUDIT VERDICT",
    "Make this a permanent part of cto protocol — after every audit verdict, act in the same "
    "turn, either sending me the PR to merge or passing the fix back. No builder waits on a CTO "
    "answer.",
    "confirms the audited head equals the live head",
    "every builder CTO-QUESTION is answered in the turn it arrives",
    "VERDICT_UNACTED",
    "QUESTION_UNANSWERED",
)


@pytest.mark.parametrize("surface", ["master", "reporting", "pec", "lcto_md", "lcto_pec_md"])
def test_every_audit_verdict_is_acted_on_in_the_same_turn(surface: str) -> None:
    text = SURFACES[surface]()
    for token in ACT_ON_VERDICT:
        assert _flat(token) in text, (surface, token)


def test_lcto_pec_contract_requires_the_act_on_verdict_marker() -> None:
    assert ACT_ON_VERDICT[0] in cto_mode.LCTO_PEC_PROMPT_REQUIRED


#: Item n (operator decision 2026-12-08, relayed by the CTO, verbatim: "audit helpers yes").
OLD_NO_SUBAGENT = "never launch a subagent or another session to review for you"
AUDIT_HELPERS = (
    'AUDIT HELPERS (operator decision 2026-12-08, verbatim: "audit helpers yes")',
    "READ-ONLY helper subagents to gather evidence per head: diff summaries, test runs and "
    "file reads",
    "read every diff yourself, decide every verdict and post each one yourself",
    "Verdicts may be posted in completion order rather than relayed order",
    "Helpers never write, push, comment, approve or decide",
    "Each verdict records which evidence came from a helper",
)
HELPERS_SUPERSEDE = f'supersedes "{OLD_NO_SUBAGENT}"'


def _auditor() -> str:
    return _flat(projection_mode.render_auditor_prompt(cto_mode.load_contract(), MASTER))


def _child() -> str:
    return _flat(projection_mode.render_child_prompt(cto_mode.load_contract(), MASTER))


@pytest.mark.parametrize("render", [_auditor, _child], ids=["auditor", "child"])
def test_rendered_prompt_carries_the_audit_helpers_rule(render: Any) -> None:
    text = render()
    for token in (*AUDIT_HELPERS, HELPERS_SUPERSEDE):
        assert _flat(token) in text, token


@pytest.mark.parametrize("render", [_auditor, _child], ids=["auditor", "child"])
def test_no_unqualified_never_launch_a_subagent(render: Any) -> None:
    """Every "never launch a subagent" is superseded by the AUDIT HELPERS text rendered after it."""
    text = render()
    rule_at = text.find(_flat(AUDIT_HELPERS[0]))
    assert rule_at >= 0
    masked = text[rule_at:]
    head = text[:rule_at]
    assert "never launch a subagent" not in masked.replace(_flat(HELPERS_SUPERSEDE), "")
    assert head.count("never launch a subagent") >= 1  # the original line stays (append only)


def test_auditor_prompt_supersedes_one_at_a_time_ordering() -> None:
    assert 'supersedes "one at a time in the order relayed"' in _auditor()


def test_master_invariant_supersedes_the_no_review_subagent_rule() -> None:
    invariants = cto_mode.load_contract()["operating_protocol"]["invariants"]
    text = _flat(invariants["audit_helpers"])
    assert 'supersedes "never launches a review subagent' in text
    for token in AUDIT_HELPERS[1:]:
        assert _flat(token).replace("yourself", "itself") in text.replace("yourself", "itself"), (
            token
        )


@pytest.mark.parametrize("surface", ["pec", "lcto_md", "lcto_pec_md"])
def test_audit_helpers_reach_the_cto_pec_prompt_and_both_commands(surface: str) -> None:
    text = SURFACES[surface]()
    assert _flat(AUDIT_HELPERS[0]) in text
    assert "Helpers never write, push, comment, approve or decide" in text


#: Rules b and g, written by their own lanes (b present; g PROTO-NEST #1666), pinned here in
#: both rendered prompts once landed.
FIX_FIRST = ("FIX-FIRST (operator directive 2026-12-08)", "is not ready")
NESTING = (
    "NESTING (PROTO-NEST",
    "surgically add to cto protocol: master cto must nest all sub-cto children under master cto "
    "to keep the workspace organized... and each sub-cto must nest their coding-agent children "
    "under them",
    # Described in words, never by the refusal code: PROTO-NEST's suite reads the code's
    # absence from launch-spec output as "not refused".
    "launch-spec refuses a --cto-session other than the calling session",
)


@pytest.mark.parametrize("surface", ["reporting", "pec"])
@pytest.mark.parametrize("tokens", [FIX_FIRST, NESTING], ids=["b-fix-first", "g-nesting"])
def test_landed_rules_b_and_g_are_in_both_rendered_prompts(
    surface: str, tokens: tuple[str, ...]
) -> None:
    text = SURFACES[surface]()
    for token in tokens:
        assert _flat(token) in text, (surface, token)


def test_lcto_pec_contract_requires_the_b_and_g_markers() -> None:
    assert FIX_FIRST[0] in cto_mode.LCTO_PEC_PROMPT_REQUIRED
    assert NESTING[0] in cto_mode.LCTO_PEC_PROMPT_REQUIRED


#: Item o (operator-approved [M-81], relayed by the CTO, verbatim). Part (c), the audit re-relay
#: threshold, is held: its shipped value is pinned in an auditor-authored suite
#: (test_cto_relay_due.py), which a builder never edits.
VELOCITY_QUOTE = (
    "I think the max velocity constantly being violated is YOUR fault. You allow CTO's to have "
    "idle agents. Youre the one responsible for keeping the swarm progressing so its on YOU."
)
ITEM_O: dict[str, tuple[str, ...]] = {
    "a-wake": (
        "WAKE: HOURLY FLOOR PLUS PULSE",
        VELOCITY_QUOTE,
        "an hourly create_trigger floor",
        "a re-armed send_later pulse",
        "about every 20 minutes, or every 7 minutes while any head awaits audit",
        "re-armed every check-in",
        "the minimum interval is 1 hour",
    ),
    "b-master-sweep": (
        "MASTER SWEEP (10-minute pulse)",
        "(1) is the master blocking anyone",
        "(2) drain READY with cto_campaign.py ready-check and stack_safe_merge.py",
        "(3) liveness with cto_campaign.py tick --children/--events",
        "(4) fill free slots",
        "(5) verify the last sweep's directives were acknowledged and acted on",
        "escalating only operator-dependent blockers",
    ),
    "utilization": (
        "KEEP THE SWARM BUSY",
        "keep every builder and auditor busy with authorized independent work",
        "stand down and archive only when no work remains",
    ),
}


@pytest.mark.parametrize("surface", ["master", "reporting", "pec", "lcto_md", "lcto_pec_md"])
@pytest.mark.parametrize("rule", sorted(ITEM_O))
def test_item_o_is_in_every_surface(rule: str, surface: str) -> None:
    text = SURFACES[surface]()
    missing = [token for token in ITEM_O[rule] if _flat(token) not in text]
    assert not missing, (rule, surface, missing)


def test_item_o_wake_supersedes_the_cron_only_wakeup() -> None:
    assert (
        'supersedes "one recurring mcp__claude-code-remote__create_trigger (cron) bound to the '
        'CTO session itself, replacing any chain of one-shot send_later calls"'
    ) in _master()


def test_item_o_markers_are_required_in_the_cto_pec_prompt() -> None:
    for rule in ITEM_O.values():
        assert rule[0] in cto_mode.LCTO_PEC_PROMPT_REQUIRED


#: Rule h (PEC-VELOCITY #1671), written by its own lane and pinned here in both rendered
#: prompts once landed: the 8-container cap, work-conserving fill and the operator's sentence.
PEC_VELOCITY = (
    "PEC MAXIMUM VELOCITY",
    "Idle capacity while eligible work remains queued is an orchestration failure.",
    "WORK-CONSERVING",
    "max_concurrent_containers, 8",
)


@pytest.mark.parametrize("surface", ["reporting", "pec"])
def test_landed_rule_h_is_in_both_rendered_prompts(surface: str) -> None:
    text = SURFACES[surface]()
    for token in PEC_VELOCITY:
        assert _flat(token) in text, (surface, token)


def test_lcto_pec_contract_requires_the_h_marker() -> None:
    assert PEC_VELOCITY[0] in cto_mode.LCTO_PEC_PROMPT_REQUIRED


#: Item o (c), CTO ANSWER [M-126] (A): the audit re-relay threshold follows the approved
#: [M-81] 7-minute audit pulse; auditor-2 owns the RELAY-DUE suite's shipped-value pin.
AUDIT_RE_RELAY = (
    "AUDIT RE-RELAY",
    "the re-relay threshold follows the check-in pulse",
    "relay_due_after_min is 7",
)


@pytest.mark.parametrize("surface", ["master", "reporting", "pec", "lcto_md", "lcto_pec_md"])
def test_item_o_c_audit_re_relay_is_in_every_surface(surface: str) -> None:
    text = SURFACES[surface]()
    for token in AUDIT_RE_RELAY:
        assert _flat(token) in text, (surface, token)


def test_item_o_c_relay_threshold_is_the_audit_pulse() -> None:
    import cto_campaign  # noqa: PLC0415

    assert cto_campaign.relay_due_threshold_min(20) == 7
    assert AUDIT_RE_RELAY[0] in cto_mode.LCTO_PEC_PROMPT_REQUIRED


#: Item p (CTO [M-136], operator verbatim, master session 2026-12-08).
NO_BREAKGLASS_QUOTE = (
    "why break glass just use make pr like every other agent.... and i approve deployemnts and "
    "releases by clicking the button on github not manually to your cto agents that on YOU"
)
ITEM_P = (
    "PUBLISH AND RELEASE (item p)",
    NO_BREAKGLASS_QUOTE,
    "no breakglass or typed-approval request goes to the operator",
    "publication happens only through make pr",
    "release and deploy approval is the operator's GitHub environment approval button, and "
    "nothing else",
    "a gate refusal goes to the master with a recommendation, never to the operator",
)


@pytest.mark.parametrize("surface", ["master", "reporting", "pec", "lcto_md", "lcto_pec_md"])
def test_item_p_is_in_every_surface(surface: str) -> None:
    text = SURFACES[surface]()
    for token in ITEM_P:
        assert _flat(token) in text, (surface, token)


def test_item_p_marker_is_required_in_the_cto_pec_prompt() -> None:
    assert ITEM_P[0] in cto_mode.LCTO_PEC_PROMPT_REQUIRED
