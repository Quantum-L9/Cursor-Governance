"""G20 re-audit (#1364 @ 9a3ea0c2): an AUDIT line that names the head is never dropped.

Auditor-authored red tests (decisions AUDIT-FLOW / SPEC-IN-PR). Builders must not edit this file.

9a3ea0c2 refuses ``VERDICT_MALFORMED_AT_HEAD`` only when the first line matches the strict verdict
line exactly. A FAIL whose first line starts with ``AUDIT `` and carries the full 40-hex live head,
but has trailing text, a doubled space, a trailing period or a lower-case verdict word, still fails
that match. It is therefore dropped, and an earlier well-formed PASS at the same head is returned.
That is the same defect as the first audit: an unknown verdict at the head is resolved to PASS.

The rule this file asks for is structural, not a list of spellings. A comment whose first line
starts with ``AUDIT `` and contains the full 40-hex head being verified, and which is not a
well-formed verdict at that head, is an unknown verdict at that head. The parametrised lines below
are examples of that one rule. The auditor will not extend the list with further spellings.

Harness: ``test_audit_verdict.py``'s fixtures, loaded by path and unchanged.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_HARNESS = Path(__file__).with_name("test_audit_verdict.py")
_spec = importlib.util.spec_from_file_location("_g20_verdict_harness_head_line", _HARNESS)
assert _spec is not None and _spec.loader is not None
_harness = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_harness)

av = _harness.av
GH, PR, HEAD, OTHER = _harness.GH, _harness.PR, _harness.HEAD, _harness.OTHER
_comment, _verdict, FakeClient = _harness._comment, _harness._verdict, _harness.FakeClient
AUDITOR = _harness.AUDITOR
# CNV-25 fixture-only exception (CTO REMEDIATE 1920): a PASS is accepted only with verified skill
# evidence, so the PASS fixture cites the harness's synthetic NO_FINDINGS evidence and the
# harness's synthetic-evidence fixture is bound here. Removal trigger: F-AUD-DCB admitted.
_synthetic_skill_evidence = _harness._synthetic_skill_evidence


def _with_pass_first(first_line: str) -> list[dict]:
    return [
        _comment(_verdict("PASS", extra=_harness.ACCEPT), cid=101, at="2030-01-01T00:00:00Z"),
        _comment(f"{first_line}\n\nAuditor: {AUDITOR}\n", cid=102, at="2030-01-01T01:00:00Z"),
    ]


@pytest.mark.parametrize(
    "first_line",
    [
        f"AUDIT FAIL {GH}#{PR}@{HEAD} (re-audit)",
        f"AUDIT FAIL  {GH}#{PR}@{HEAD}",
        f"AUDIT FAIL {GH}#{PR}@{HEAD}.",
        f"AUDIT fail {GH}#{PR}@{HEAD}",
    ],
    ids=["trailing-text", "double-space", "trailing-period", "lower-case-word"],
)
def test_an_audit_line_carrying_the_head_is_never_dropped(first_line: str) -> None:
    result = av.verify(GH, PR, HEAD, FakeClient(comments=_with_pass_first(first_line)))
    assert isinstance(result, av.Refusal), result


def test_an_audit_line_carrying_another_sha_does_not_block_the_head() -> None:  # control
    first_line = f"AUDIT FAIL {GH}#{PR}@{OTHER} (re-audit)"
    record = av.verify(GH, PR, HEAD, FakeClient(comments=_with_pass_first(first_line)))
    assert isinstance(record, av.VerdictRecord) and record.passed
