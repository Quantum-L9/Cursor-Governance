"""PUBLISH-REMEDIATE-ON: a child publishes with ``PR_REMEDIATE=1``, stated explicitly.

Operator rulings M-DIR-CG-61 and M-ANS-CG-63 ("I meant 1 for both"). ``cto_mode.judge_brief`` admits
a builder brief only when its ``## PUBLISH`` names ``PR_REMEDIATE=1 make pr`` (or ``l9 pr``)
and names no other ``PR_REMEDIATE`` value; ``=0`` or unset is refused
``BRIEF_PUBLISH_STEP_MISSING``. The contract's child system prompt carries the ``=1`` form
and never ``=0`` (``projection_mode.check_child_system_prompt``).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import cto_mode  # noqa: E402
import projection_mode  # noqa: E402

BRIEF = """# Lane X: an example builder lane
Brief-Kind: builder

## SPEC
docs/campaigns/x/lanes/X_EXAMPLE.md
- launch-spec refuses an incomplete brief with exit 4

## PUBLISH
{publish}
"""


def _judge(publish: str) -> str | None:
    reason, kind = cto_mode.judge_brief(BRIEF.format(publish=publish))
    assert kind == "builder"
    return reason


@pytest.mark.parametrize(
    "publish",
    [
        "Finish with `PR_REMEDIATE=1 make pr`.",
        "Finish with `PR_REMEDIATE=1 l9 pr`.",
        "Run `PR_STACK=auto PR_REMEDIATE=1 make pr`, then write CTO-STATUS: ready-to-merge.",
    ],
)
def test_remediation_on_publish_step_is_admitted(publish: str) -> None:
    assert _judge(publish) is None


@pytest.mark.parametrize(
    "publish",
    [
        "Finish with `make pr`.",
        "Finish with `l9 pr`.",
        "Finish with `PR_REMEDIATE= make pr`.",
        "Finish with `PR_REMEDIATE=true make pr`.",
        "Finish with `PR_REMEDIATE=10 make pr`.",
        "Finish with `XPR_REMEDIATE=1 make pr`.",
        "Finish with `PR_REMEDIATE=1 make pr`, or `PR_REMEDIATE=yes make pr` when CI is slow.",
    ],
)
def test_remediation_unset_or_not_explicit_is_refused(publish: str) -> None:
    assert _judge(publish) == "BRIEF_PUBLISH_STEP_MISSING"


@pytest.mark.parametrize(
    "publish", ["Finish with `PR_REMEDIATE=0 make pr`.", "Finish with `PR_REMEDIATE=0 l9 pr`."]
)
def test_remediation_off_is_still_admitted_until_the_held_slice(publish: str) -> None:
    # Refusing PR_REMEDIATE=0 is the held slice PUBLISH-REMEDIATE-ON-B (CTO M-ANS-CG-122):
    # auditor-owned brief fixtures still name =0 and move to =1 first. Flip this test then.
    assert _judge(publish) is None


def test_refusal_names_the_remediation_on_form() -> None:
    expected = cto_mode.REFUSAL_EXPECTED["BRIEF_PUBLISH_STEP_MISSING"]
    assert "PR_REMEDIATE=1 make pr" in expected
    assert "PR_REMEDIATE=0 make pr" not in expected


def test_contract_child_prompt_publishes_with_remediation_on() -> None:
    text = projection_mode.render_child_prompt(cto_mode.load_contract(), "session_cto_r")
    assert "PR_REMEDIATE=1 make pr" in text
    assert "PR_REMEDIATE=1 l9 pr" in text
    assert "PR_REMEDIATE=0" not in text


def _child_template() -> str:
    template = cto_mode.load_contract()["operating_protocol"]["child_system_prompt"]
    assert isinstance(template, str)
    return template


@pytest.mark.parametrize("value", ["PR_REMEDIATE=0", "PR_REMEDIATE=", "PR_REMEDIATE=yes"])
def test_child_prompt_with_remediation_not_on_is_refused(value: str) -> None:
    template = _child_template()
    with pytest.raises(projection_mode.ContractError, match="CHILD_SYSTEM_PROMPT_REMEDIATE_NOT_ON"):
        projection_mode.check_child_system_prompt(template + f"\nNever publish with {value}.\n")


def test_child_prompt_without_the_remediation_on_step_is_incomplete() -> None:
    template = _child_template()
    stripped = template.replace("PR_REMEDIATE=1 make pr", "make pr")
    with pytest.raises(projection_mode.ContractError, match="CHILD_SYSTEM_PROMPT_INCOMPLETE"):
        projection_mode.check_child_system_prompt(stripped)
