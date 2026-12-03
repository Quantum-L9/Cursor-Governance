"""STALE-GRANULARITY audit (#1375 @ bebd5621): an unloadable evaluator is a status, not a crash.

Auditor-authored red tests (decisions AUDIT-FLOW / SPEC-IN-PR). Builders must not edit this file.
l9-auditor-authored

Spec FIX item 7 and ADR-0056 decision 3: the selector evaluator unloadable is
``SELECTOR_EVALUATOR_UNAVAILABLE``, BLOCKED, never current. At this head
``tools/authority/verify_coding_projection.material_change`` raises ``Unobserved`` for it. That
exception is new in this PR: ``material_change`` on ``main`` raised only ``Rejected``.
``ops/scripts/coding_projection_status.classify`` still catches only ``Rejected`` around that
call, so ``classify`` raises instead of returning a status. The CLI's generic handler then reports
a "classifier error" that does not name the evaluator. This was raised by the Codex review
(comment 4771990182) and is reproduced here with a real authority whose evaluator is removed after
the bundle was cut, no monkeypatching.

The test asks only that ``classify`` returns a status that is not current and names the evaluator.
Whether that status is BLOCKED (the spec's word) or UNVERIFIED is the builder's choice.
Harness: ``tests/test_coding_projection.py`` (``make_authority``, ``make_workspace``,
``classify``, the coding-agent pack), loaded by path and unchanged.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

_HARNESS = Path(__file__).with_name("test_coding_projection.py")
_spec = importlib.util.spec_from_file_location("_stale_granularity_harness", _HARNESS)
assert _spec is not None and _spec.loader is not None
_harness = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_harness)

pack = _harness.pack
EVALUATOR = ".claude/skills/l9-projection-admission/scripts/check_admission_closure.py"


def test_an_unloadable_evaluator_at_main_is_a_named_status_not_an_exception(
    tmp_path: Path,
) -> None:
    authority = _harness.make_authority(tmp_path)
    repo = _harness.make_workspace(
        tmp_path, authority, pack.build_bundle(authority, tmp_path / "bundle")
    )
    # A selected contract changes (so the selection must be evaluated) and main no longer
    # carries the evaluator.
    edited = [dict(c) for c in pack.CONTRACTS["contracts"]]
    edited[0]["purpose"] = "fixture contract, revised"
    pack.write_semantics(authority, "contracts.yaml", {"contracts": edited})
    (authority / EVALUATOR).unlink()
    pack.commit_all(authority, "contracts changed; evaluator removed")
    result = _harness.classify(repo, authority)
    assert result["status"] in {"BLOCKED", "UNVERIFIED"}, result
    assert "EVALUATOR" in result["detail"].upper(), result


def test_a_present_evaluator_still_reports_the_selected_change(tmp_path: Path) -> None:  # control
    authority = _harness.make_authority(tmp_path)
    repo = _harness.make_workspace(
        tmp_path, authority, pack.build_bundle(authority, tmp_path / "bundle")
    )
    edited = [dict(c) for c in pack.CONTRACTS["contracts"]]
    edited[0]["purpose"] = "fixture contract, revised"
    pack.write_semantics(authority, "contracts.yaml", {"contracts": edited})
    pack.commit_all(authority, "contracts changed")
    result = _harness.classify(repo, authority)
    assert result["status"] == "STALE", result
