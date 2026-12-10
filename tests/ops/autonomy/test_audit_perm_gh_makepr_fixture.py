# AUDITOR-SECTION-BEGIN (audit of #1840 @e0a831230a1230eb9be5021748c85af849dbaa0f, auditor
# session_0144YsS4PAADzHenhW2ybtKn).
"""The PERM-GH-MAKEPR baseline fixture is proven wherever the gates test runs.

#1840 reads the baseline template from a committed fixture, because CI's shallow checkouts
lack the baseline revision. The only check that the fixture equals that revision skips when
the revision is absent, which is exactly CI. A fixture whose deny list was emptied would then
make `test_no_existing_permission_was_loosened_or_removed` vacuous, and every test in the
file still passes in a shallow clone (measured). The fixture is pinned content, so its
identity can be proven from its bytes alone: the git blob id of the template at the baseline
revision is fixed.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

GATES = Path(__file__).resolve().parent / "test_perm_gh_makepr_gates.py"


def _gates_module():
    spec = importlib.util.spec_from_file_location("perm_gh_makepr_gates_under_audit", GATES)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_audit_the_fixture_is_proven_without_the_baseline_revision(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gates = _gates_module()
    monkeypatch.setattr(gates, "_has_object", lambda _rev: False)  # a shallow checkout
    try:
        gates.test_baseline_fixture_matches_the_revision()
    except pytest.skip.Exception as skipped:
        pytest.fail(f"the fixture's provenance is not checked in a shallow clone: {skipped}")


# AUDITOR-SECTION-END
