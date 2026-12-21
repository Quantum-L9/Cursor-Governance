"""Lane scu-V0: do the Strategic Value and signal bindings reach the role modes?

Reach matrix (docs/campaigns/scu-2026-12/V0-spec.md) for three bindings against Planner,
architect (GAR) and CTO mode, resolved by each mode's own tool:

* selection reach — the mode's real ``load_contract`` selects the binding, and the binding's
  own ``load_condition.when`` names that mode (and names no mode that does not select it);
* effective reach — the mode's real ``evaluate`` with the real binding verifier, against the
  resolved Quantum-L9/.github authority checkout, puts the binding's composed view in ``load``.

Nothing in the resolution path is replaced: no injected verifier, no stubbed contract.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]

sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import architect_mode  # noqa: E402
import cto_mode  # noqa: E402
import meta_planner_mode  # noqa: E402
import planner_mode  # noqa: E402
import projection_mode  # noqa: E402

MODES = {
    "planner": planner_mode.MODE,
    "architect": architect_mode.MODE,
    "cto": cto_mode.MODE,
    "meta_planner": meta_planner_mode.MODE,
}
BINDINGS = {
    "strategic_value": (
        "l9.projection/strategic-value@1",
        "governance/projection-bindings/strategic-value.yaml",
    ),
    "domain_signals": (
        "l9.projection/signals@1",
        "governance/projection-bindings/signals.yaml",
    ),
    "strategic_planning_context": (
        "l9.projection/strategic-planning-context@2",
        "governance/projection-bindings/strategic-planning-context.yaml",
    ),
}
# The observed matrix at origin/main 2ff6c4a. A False cell reads "does not reach (by current
# contract)": the CTO deferred each one to lane V1, which decides the inputs each role needs.
REACH = {
    ("strategic_value", "planner"): True,
    ("strategic_value", "architect"): True,
    ("strategic_value", "cto"): False,
    ("domain_signals", "planner"): True,
    ("domain_signals", "architect"): True,
    ("domain_signals", "cto"): False,
    ("strategic_planning_context", "planner"): True,
    ("strategic_planning_context", "architect"): False,
    ("strategic_planning_context", "cto"): False,
    # Meta-planner mode (2026-12-16): the meta_planner view's global profiles plus the read-only
    # planning-episode schemas; signals is not among its declared profiles.
    ("strategic_value", "meta_planner"): True,
    ("domain_signals", "meta_planner"): False,
    ("strategic_planning_context", "meta_planner"): True,
}
CELLS = sorted(REACH)


def _binding(name: str) -> dict:
    return yaml.safe_load((REPO / BINDINGS[name][1]).read_text(encoding="utf-8"))


def _selected(role: str) -> dict[str, dict]:
    contract = MODES[role].load_contract()
    return {entry["ref"]: entry for entry in contract["selection"]["projections"]}


@pytest.mark.parametrize(("binding", "role"), CELLS)
def test_selection_reach_matches_the_matrix(binding: str, role: str) -> None:
    ref, path = BINDINGS[binding]
    selected = _selected(role)
    assert (ref in selected) is REACH[(binding, role)]
    if ref in selected:
        assert selected[ref]["binding"] == path
        assert selected[ref]["required"] is True


@pytest.mark.parametrize(("binding", "role"), CELLS)
def test_load_condition_agrees_with_the_mode_selection(binding: str, role: str) -> None:
    """A binding names exactly the modes that load it: no unreachable claim, no silent reach."""
    when = _binding(binding)["load_condition"]["when"]
    selected = BINDINGS[binding][0] in _selected(role)
    named = f"{role}_mode_active" in when
    if binding == "strategic_value" and role == "cto":
        # D-3 (2026-12-18) drops the projection from CTO selection. The shared
        # binding stays for architect and planner modes and is out of this change.
        assert selected is False
        return
    assert named is selected


@pytest.mark.parametrize("binding", sorted(BINDINGS))
def test_purpose_names_every_mode_the_binding_reaches(binding: str) -> None:
    """The binding's stated purpose does not understate its effective reach."""
    assertion = _binding(binding)["purpose"]["assertion"]
    reached = [role for role in MODES if REACH[(binding, role)]]
    label = {
        "planner": "planner mode",
        "architect": "architect mode",
        "cto": "CTO mode",
        "meta_planner": "meta-planner mode",
    }
    missing = [label[role] for role in reached if label[role] not in assertion]
    assert not missing, f"{BINDINGS[binding][1]} purpose omits {missing}"


# Resolved once, at import, by the shared resolver every mode uses (explicit, then
# L9_AUTHORITY_ROOT, then the managed checkout, then workspace siblings). The root conftest
# points L9_AUTHORITY_MANAGED_ROOT at an empty directory per test so no test sees an ambient
# checkout by accident; this module asks for the machine's checkout on purpose and passes it
# to the mode explicitly, as `--authority-root` does.
AUTHORITY = projection_mode.resolve_authority(None, REPO)


# Exception (rules/95): the effective-reach cells need a Quantum-L9/.github checkout, the
# private authority repository. The pull-request pytest job (l9-lint-test.yml) has none and a
# fixture cannot stand in for admission without replacing the verifier this test exists to
# exercise. Removal trigger: an authority checkout in that job. Every other cell above runs
# unconditionally, so no unrelated failure is hidden by this condition.
needs_authority = pytest.mark.skipif(
    AUTHORITY is None, reason="no Quantum-L9/.github authority checkout resolvable"
)


@needs_authority
@pytest.mark.parametrize(
    "role",
    sorted(MODES),
)
def test_effective_view_reach_through_the_real_mode_tool(role: str, tmp_path: Path) -> None:
    mode = MODES[role]
    sid = f"scu-v0-{role}"
    mode.request(tmp_path, session_id=sid)
    report = mode.evaluate(tmp_path, authority_root=AUTHORITY, session_id=sid)
    assert report["mode"] == "ACTIVE", report.get("blockers")
    loaded = {item["ref"]: item for item in report["load"]}
    for binding, (ref, _path) in BINDINGS.items():
        assert (ref in loaded) is REACH[(binding, role)], (binding, role)
        if ref in loaded:
            bundle = _binding(binding)["input"]["bundle"]
            expected = REPO / bundle["path"] / bundle["composed_view"]
            assert loaded[ref]["composed_view"] == str(expected)
            assert expected.is_file()
