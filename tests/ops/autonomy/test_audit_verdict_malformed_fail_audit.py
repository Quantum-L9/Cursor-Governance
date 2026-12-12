"""G20 audit (#1364 @ b96e569f): a malformed FAIL at the live head must not leave a PASS standing.

Auditor-authored red tests (decisions AUDIT-FLOW / SPEC-IN-PR). Builders must not edit this file.

Spec (lanes/G20_AUDIT_VERDICT_RECORD.md as amended in this PR): ``VERDICT_CONTRADICTED`` when two
verdicts at the same head disagree, and "Unknown is never PASS". At the head, ``verify`` drops
every verdict comment that ``parse_comment`` refuses. So when a well-formed PASS is followed, at
the same head, by a FAIL whose first line is a correct verdict line for that head but whose body
lacks the ``Auditor:`` line (or carries a malformed ``Member:``), the FAIL is silently ignored and
``verify`` returns the PASS record. A contradicting verdict at the head becomes "unknown" and is
then resolved to PASS.

The existing ``test_a_malformed_verdict_never_counts`` (a lone malformed PASS is VERDICT_MISSING)
stays as it is. Harness: ``test_audit_verdict.py``'s fixtures, loaded by path and unchanged.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_HARNESS = Path(__file__).with_name("test_audit_verdict.py")
_spec = importlib.util.spec_from_file_location("_g20_verdict_harness", _HARNESS)
assert _spec is not None and _spec.loader is not None
_harness = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_harness)

av = _harness.av
GH, PR, HEAD, OLD = _harness.GH, _harness.PR, _harness.HEAD, _harness.OLD
_comment, _verdict, FakeClient = _harness._comment, _harness._verdict, _harness.FakeClient
# CNV-25 fixture-only exception (CTO REMEDIATE 1920): a PASS is accepted only with verified skill
# evidence, so PASS fixtures cite the harness's synthetic NO_FINDINGS evidence and the harness's
# synthetic-evidence fixture is bound here. Removal trigger: F-AUD-DCB admitted.
_synthetic_skill_evidence = _harness._synthetic_skill_evidence


def _malformed_fail(sha: str, body_rest: str) -> str:
    return f"AUDIT FAIL {GH}#{PR}@{sha}\n\n{body_rest}"


@pytest.mark.parametrize(
    "body_rest",
    [
        "Findings: the lane is unfinished.\n",  # no Auditor line
        f"Auditor: {_harness.AUDITOR}\nMember: #{PR}@{OLD[:7]}\n",  # malformed member
    ],
    ids=["auditor-missing", "member-malformed"],
)
def test_a_malformed_fail_at_the_head_after_a_pass_is_not_a_pass(body_rest: str) -> None:
    comments = [
        _comment(_verdict("PASS", extra=_harness.ACCEPT), cid=101, at="2030-01-01T00:00:00Z"),
        _comment(_malformed_fail(HEAD, body_rest), cid=102, at="2030-01-01T01:00:00Z"),
    ]
    result = av.verify(GH, PR, HEAD, FakeClient(comments=comments))
    assert isinstance(result, av.Refusal), result


def test_a_malformed_fail_at_an_old_head_does_not_block_a_pass_at_the_head() -> None:  # control
    comments = [
        _comment(_malformed_fail(OLD, "no auditor\n"), cid=101, at="2030-01-01T00:00:00Z"),
        _comment(_verdict("PASS", extra=_harness.ACCEPT), cid=102, at="2030-01-01T01:00:00Z"),
    ]
    record = av.verify(GH, PR, HEAD, FakeClient(comments=comments))
    assert isinstance(record, av.VerdictRecord) and record.passed
