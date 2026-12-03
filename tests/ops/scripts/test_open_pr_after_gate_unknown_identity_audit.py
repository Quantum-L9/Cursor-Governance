"""MQ-e audit (#1322, Train C review comment 4765286854): an unknown open-PR identity never pushes.

Auditor-authored failing test (decision AUDIT-FLOW). Builders must not edit this file.

When the branch's open-PR lookup fails both ways (GraphQL ``pr view`` refused and the REST
``pulls?head=`` fallback refused), ``pr_number`` is empty. At 0f1a42b6 the publish read that as a
first publication and pushed with no merge-queue check, so a PR sitting in a queue could be ejected.
The auditor flagged it as D3 at the ae030dac audit and under-rated it non-blocking; this test covers
the miss. Contract (rule 96 E6, R10 fail-closed): an unknown identity refuses with a named reason
before any push and before any timeline read, on a queue base.

The test is version-independent: it runs the script's OWN open-PR lookup text (the lines between
``name="${repo#*/}"`` and the merged-PR re-check comment), whatever shape it has at the audited
head, immediately before the one push site, inside the existing bare-origin harness of
``test_open_pr_after_gate_queue.py`` (loaded by path, unchanged). ``gh_graphql`` is refused and
the ``gh`` stub refuses every call except the queue timeline.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

_HARNESS = Path(__file__).with_name("test_open_pr_after_gate_queue.py")
_spec = importlib.util.spec_from_file_location("_mqe_identity_harness", _HARNESS)
assert _spec is not None and _spec.loader is not None
_h = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_h)

_ORIGINAL_FUNCTIONS = _h._functions
QUEUE_LIST = {"schema": "l9.merge-queue.v1", "queues": [{"repo": "o/r", "base": "main"}]}


def _lookup_region() -> str:
    text = _h.SCRIPT.read_text(encoding="utf-8")
    start = text.index('name="${repo#*/}"\n') + len('name="${repo#*/}"\n')
    end = text.index("# The head-branch lookup above")
    region = text[start:end]
    assert "pulls?head=" in region, "the open-PR lookup moved out of the audited region"
    return region


def _functions_with_live_lookup() -> str:
    functions = _ORIGINAL_FUNCTIONS()
    renamed = re.sub(
        r"^_push_with_bounded_recover\(\) \{", "_audited_push() {", functions, count=1, flags=re.M
    )
    assert renamed != functions
    return (
        renamed
        + "gh_graphql() { echo 'gh_graphql: refused (GraphQL)' >&2; return 1; }\n"
        + "_push_with_bounded_recover() {\n"
        + _lookup_region()
        + "\n_audited_push\n}\n"
    )


def test_unknown_open_pr_identity_refuses_before_any_push(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(_h, "_functions", _functions_with_live_lookup)
    # pr_number="" is what both failed lookups produce; the lookup text then runs for real.
    result = _h._run(tmp_path, queues=QUEUE_LIST, events=_h.QUEUED, remote="accept", pr_number="")
    assert result["rc"] != 0, result["out"]
    assert result["pushes"] == 0, result["out"]
    assert not result["remote_moved"]
    assert not any("timeline" in call for call in result["gh_calls"]), result["gh_calls"]
    assert "Traceback" not in result["out"], result["out"]
