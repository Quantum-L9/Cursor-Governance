"""PROTO-READ (campaign ci-core-analyze-01): read-only repository access is pre-authorized.

Spec: docs/campaigns/ci-core-analyze-01/lanes/PROTO-READ.md.

Operator decision, verbatim, 2026-12-08: "update CTO Protocol - don't ask me for read only
access - IT'S APPROVED BY DEFAULT". governance/cto-mode/MODE.yaml records it as
``operating_protocol.invariants.read_only_repository_access``; every launch prompt carries
it, none routes a read-only attach as a CTO-QUESTION, a push attach stays outside it, and the
Quantum-L9/.github rules render unchanged. ops/autonomy/projection_mode.py is frozen by
test_projection_mode_reuse.py outside its named A1 set, so this suite is the enforcement: it
fails when any launch template drops the rule or routes a read-only attach as a question.
"""

from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
AUTONOMY = REPO / "ops" / "autonomy"
CTO_MODE = AUTONOMY / "cto_mode.py"
MODE_YAML = REPO / "governance" / "cto-mode" / "MODE.yaml"
sys.path.insert(0, str(AUTONOMY))

import cto_mode  # noqa: E402
import projection_mode  # noqa: E402

CTO = "session_cto_proto_read"
MODEL = "claude-opus-5-5"
DECISION = "update CTO Protocol - don't ask me for read only access - IT'S APPROVED BY DEFAULT"
RULE = "READ-ONLY REPOSITORY ACCESS (operator decision 2026-12-08)"
SCOPE = "add_repo without push, clone, fetch, REST GET"
#: The pre-PROTO-READ sentences that routed every repository outside the set as a question.
READ_ONLY_AS_QUESTION = (
    "treat a repository outside that set as a CTO-QUESTION",
    "A repository outside your brief's campaign set is a CTO-QUESTION",
)
TEMPLATES = ("child_system_prompt", "auditor_system_prompt", "reporting_cto_system_prompt")
#: The child prompt's .github sentence, byte-identical to origin/main before this lane. It is the
#: non-lane prohibition; DOTGITHUB-ATTACH follows it with the one lane-repository exception.
GITHUB_CHILD_RULE = (
    "Quantum-L9/.github is never cloned, branched, or pushed by you, and you never call "
    "add_repo for it. The one exception is a lane whose repository is Quantum-L9/.github:"
)
GITHUB_AUDITOR_RULE = "never clone governance or Quantum-L9/.github yourself"

AUDITOR_BRIEF = "# Audit lane\nBrief-Kind: auditor\n\n## SCOPE\nAudit PR #1 at its head.\n"
BUILDER_BRIEF = """# Lane X
Brief-Kind: builder

## WRITE PATHS
- ops/autonomy/example.py

## SPEC
docs/campaigns/x/lanes/X_EXAMPLE.md
- launch-spec refuses an incomplete brief with exit 4

## PUBLISH
Finish with `PR_REMEDIATE=1 make pr`.
"""


def _contract() -> dict[str, Any]:
    return cto_mode.load_contract()


def _protocol() -> dict[str, Any]:
    return _contract()["operating_protocol"]


def _rendered() -> dict[str, str]:
    contract = _contract()
    return {
        "child": projection_mode.render_child_prompt(contract, CTO),
        "auditor": projection_mode.render_auditor_prompt(contract, CTO),
        "cto": projection_mode.render_reporting_cto_prompt(contract, CTO),
    }


def _env() -> dict[str, str]:
    env = dict(os.environ)
    env["L9_STUB_REVISION"] = projection_mode.launch_preflight({}, Path("/nonexistent"))[
        "stub_revision_expected"
    ]
    for name in (*projection_mode.SESSION_ENVS, "CLAUDE_CODE_SESSION_ID", "CLAUDE_SESSION_ID"):
        env.pop(name, None)
    return env


def _launch_prompt(tmp_path: Path, *extra: str) -> str:
    workspace = tmp_path / "ws"
    workspace.mkdir(exist_ok=True)
    argv = [
        sys.executable,
        str(CTO_MODE),
        "launch-spec",
        "--cto-session",
        CTO,
        "--lane-repo",
        "Quantum-L9/Cursor-Governance",
        "--model",
        MODEL,
        "--workspace",
        str(workspace),
        *extra,
    ]
    result = subprocess.run(argv, capture_output=True, text=True, env=_env(), timeout=120)
    assert result.returncode == 0, (result.returncode, result.stdout, result.stderr)
    return json.loads(result.stdout)["create_session"]["append_system_prompt"]


# --- the decision is recorded authority -----------------------------------------------------


def test_mode_yaml_cites_the_operator_decision_and_its_date() -> None:
    raw = MODE_YAML.read_text(encoding="utf-8")
    assert DECISION in raw
    assert "2026-12-08" in raw
    invariant = _protocol()["invariants"]["read_only_repository_access"]
    assert RULE in invariant
    assert "add_repo without" in invariant and "push" in invariant
    assert "never escalated as a" in invariant and "CTO-QUESTION or a CTO-BLOCKER" in invariant


# --- every rendered prompt carries the rule ---------------------------------------------------


@pytest.mark.parametrize("role", ["child", "auditor", "cto"])
def test_each_rendered_prompt_carries_the_pre_authorization(role: str) -> None:
    prompt = _rendered()[role]
    assert RULE in prompt
    assert SCOPE in prompt


@pytest.mark.parametrize(
    ("extra", "brief"),
    [
        ((), BUILDER_BRIEF),
        (("--role", "cto"), None),
        (("--role", "auditor"), AUDITOR_BRIEF),
    ],
    ids=["coding-agent", "cto", "auditor"],
)
def test_launch_spec_prompts_carry_the_pre_authorization(
    tmp_path: Path, extra: tuple[str, ...], brief: str | None
) -> None:
    args = list(extra)
    if brief is not None:
        path = tmp_path / "BRIEF.md"
        path.write_text(brief, encoding="utf-8")
        args += ["--brief", str(path)]
    assert RULE in _launch_prompt(tmp_path, *args)


# --- a read-only attach is not routed as a question -------------------------------------------


@pytest.mark.parametrize("role", ["child", "auditor", "cto"])
def test_no_prompt_routes_a_read_only_attach_as_a_question(role: str) -> None:
    prompt = _rendered()[role]
    for phrase in READ_ONLY_AS_QUESTION:
        assert phrase not in prompt
    assert "never route it as a CTO-QUESTION or CTO-BLOCKER" in prompt or (
        "never ask the master or the operator for it" in prompt
    )


def test_escalation_condition_excludes_read_only_access() -> None:
    decisions = cto_mode.check_decisions(_protocol()["decisions"])
    (authority,) = [c for c in decisions["escalate_only_when"] if c["id"] == "authority_exceeded"]
    assert "read-only access to a Quantum-L9" in authority["test"]
    assert "never" in authority["test"].split("read-only access to a Quantum-L9", 1)[1]


@pytest.mark.parametrize("key", TEMPLATES)
def test_every_launch_template_states_the_rule_and_no_old_routing(key: str) -> None:
    template = _protocol()[key]
    assert RULE in template and SCOPE in template
    for phrase in READ_ONLY_AS_QUESTION:
        assert phrase not in template


def test_whole_contract_still_validates() -> None:
    projection_mode.check_operating_protocol(copy.deepcopy(_protocol()))


# --- a push attach is not covered -------------------------------------------------------------


def test_push_access_stays_outside_the_pre_authorization() -> None:
    invariant = _protocol()["invariants"]["read_only_repository_access"]
    assert "write or push access still needs" in invariant
    assert "the brief or the CTO" in invariant
    prompts = _rendered()
    assert (
        "Write or push access to a repository outside that set is a CTO-QUESTION"
        in prompts["child"]
    )
    assert "Write or push access" in prompts["cto"]
    # The scope names no push; a lane repository is still attached with push by its brief.
    assert "add_repo without push" in prompts["child"]
    assert "attach your lane repository with add_repo (push)" in prompts["child"]


# --- the .github rules render unchanged ----------------------------------------------------------


def test_github_never_push_and_never_merge_rules_still_render() -> None:
    prompts = _rendered()
    assert GITHUB_CHILD_RULE in prompts["child"]
    assert GITHUB_AUDITOR_RULE in prompts["auditor"]
    assert "nobody merges into Quantum-L9/.github" in prompts["cto"]
    invariant = _protocol()["invariants"]["read_only_repository_access"]
    assert "agents never merge into Quantum-L9/.github" in invariant
    # DOTGITHUB-ATTACH-2: the non-lane prohibition stands, a .github lane attaches it, and its
    # merges stay operator-only through the merge queue (the child prompt's wording, #1854).
    assert (
        "a coding agent never clones, branches or pushes it. The one exception is a lane whose "
        "repository is Quantum-L9/.github: its coding agent attaches it like any lane repository "
        "(add_repo push, clone, register_repo_root), and its merges stay operator-only: no merge "
        "without the operator's instruction naming the pull request, and only through its merge "
        "queue;" in invariant
    )
    assert "secrets, admin settings, C1 and deploys stay" in invariant


def test_invariant_and_child_prompt_state_the_same_dot_github_lane_exception() -> None:
    """DOTGITHUB-ATTACH-2: the invariant and the child prompt carry one .github lane rule."""
    invariant = _protocol()["invariants"]["read_only_repository_access"]
    child = _rendered()["child"]
    shared = (
        "(add_repo push, clone, register_repo_root), and its merges stay operator-only: no merge "
        "without the operator's instruction naming the pull request, and only through its merge "
        "queue"
    )
    assert shared in invariant
    assert shared in child
    assert "The one exception is a lane whose repository is Quantum-L9/.github:" in invariant
    assert "The one exception is a lane whose repository is Quantum-L9/.github:" in child
    # Operator decision 2026-12-30: the child reads the superseding sentence right after it.
    superseding = (
        'Operator decision 2026-12-30 supersedes "operator-only" and "without the operator\'s '
        'instruction naming the pull request" there: a green Quantum-L9/.github pull request '
        "needs no named instruction, its CTO enqueues it, only through the merge queue, and "
        "you still never merge."
    )
    assert f"{shared}. {superseding}" in child


def test_auditor_first_action_binding_from_1611_still_renders() -> None:
    prompt = _rendered()["auditor"]
    assert 'session_role.py" register-auditor --cto-session ' + CTO in prompt
    assert "THEN /auditor MODE (mandatory, before any audit)" in prompt
    assert 'auditor_mode.py" on' in prompt
    assert prompt.index("FIRST ACTION, ROLE REGISTRATION") < prompt.index("THEN /auditor MODE")


def test_mode_yaml_parses_and_keeps_protocol_version() -> None:
    doc = yaml.safe_load(MODE_YAML.read_text(encoding="utf-8"))
    assert doc["operating_protocol"]["version"] == 9


# --- auditor-contributed criteria (audit of PR #1636 @ 6261bc8c, auditor session
# session_01X2K62G6jmAuLWXbkvyD69v). Acceptance A3: a push attach is NOT covered by the
# pre-authorization. The auditor prompt's old line ("A repository outside your brief's
# campaign set is a CTO-QUESTION.") was replaced by the read-only rule alone, so the auditor
# prompt no longer routes write or push access to a repository outside its campaign set
# anywhere; the child prompt keeps that carve-out. Failed at the audited head. The producer
# satisfies this by changing the candidate, never by editing this section.
# AUDITOR-SECTION-BEGIN


def test_audit_the_auditor_prompt_keeps_push_access_outside_the_pre_authorization() -> None:
    import re as _re

    auditor = _rendered()["auditor"]
    sentences = _re.split(r"(?<=[.;])\s+", auditor)
    assert any(
        "push access" in sentence.lower() and "CTO-QUESTION" in sentence for sentence in sentences
    ), "the auditor prompt must route write or push access outside its set as a CTO-QUESTION"


# AUDITOR-SECTION-END
