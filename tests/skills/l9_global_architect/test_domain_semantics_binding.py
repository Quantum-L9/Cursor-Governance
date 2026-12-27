"""GAR consumes gar@2 through one selection, one procedure and one validator, from both entries."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
PACK = REPO / "skills/l9-global-architect"
sys.path.insert(0, str(REPO / "ops/autonomy"))

import architect_mode  # noqa: E402
import projection_mode  # noqa: E402


def _yaml(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


BINDING = _yaml(PACK / "integrations/DOMAIN_SEMANTICS_BINDING.yaml")
MODE = _yaml(REPO / "governance/architect-mode/MODE.yaml")
MANIFEST = _yaml(PACK / "runtime/MANIFEST.yaml")
# Resolved at import: tests run with an isolated home, where the managed checkout is not found.
AUTHORITY = projection_mode.resolve_authority(None, REPO)
needs_authority = pytest.mark.skipif(
    AUTHORITY is None,
    reason="no Quantum-L9/.github checkout: the canonical binding cannot be read",
)
SELECTED = {p["ref"]: p for p in MODE["selection"]["projections"]}


def _anchor(ref: str, base: Path) -> Any:
    path, _, section = ref.partition("#")
    node = _yaml(base / path)
    return node[section] if section else node


# --- the selection equals the admitted canonical binding -----------------------------------------


def _admitted_plan() -> dict[str, Any]:
    spec = importlib.util.spec_from_file_location(
        "produce_projection_bundle_gar2", REPO / "tools/authority/produce_projection_bundle.py"
    )
    assert spec is not None and spec.loader is not None
    driver = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = driver
    spec.loader.exec_module(driver)
    return driver.binding_plan(AUTHORITY, "refs/remotes/origin/main", BINDING["binding"]["ref"])


@needs_authority
def test_gar_binds_exactly_what_the_canonical_binding_requires() -> None:
    admitted_plan = _admitted_plan()
    assert BINDING["domains"]["requires"] == [r["ref"] for r in admitted_plan["required"]]
    assert {c["profile"] for c in BINDING["domains"]["conditional"]} == {
        c["ref"] for c in admitted_plan["conditional"]
    }
    # The migration gate is upstream's. While it stands, the predecessor input stays.
    assert BINDING["predecessor_coverage"]["unresolved_coordinate"] in {
        u["coordinate"] for u in admitted_plan["unresolved"]
    }


@needs_authority
def test_the_binding_names_the_pack_version_it_was_admitted_for() -> None:
    with projection_mode.authority_main_checkout(AUTHORITY) as pinned:
        assert pinned is not None
        catalog = _yaml(Path(pinned) / BINDING["binding"]["path"])
    entry = next(b for b in catalog["bindings"] if b["id"] == BINDING["binding"]["ref"])
    assert entry["consumer"]["identity"] == MANIFEST["manifest"]["name"]
    assert entry["consumer"]["entrypoint"]["skill_version"] == MANIFEST["manifest"]["version"]


# --- one owner for the selection and the procedure -----------------------------------------------


def test_the_shared_selection_carries_every_bound_domain() -> None:
    assert set(BINDING["domains"]["requires"]) <= set(SELECTED)
    for item in BINDING["domains"]["conditional"]:
        carried = item.get("carried_by") == "selection_ref"
        assert carried == (item["profile"] in SELECTED), item
        assert carried or item["activation"] == "explicit_task_requirement"
    assert BINDING["binding"]["ref"] in MODE["selection"]["basis"]


def test_gar_references_the_procedure_and_every_reference_resolves() -> None:
    assert _anchor(BINDING["domains"]["selection_ref"], REPO) == MODE["selection"]
    for name in ("pattern_first", "alternative_evaluation", "strategic_value_appraisal"):
        assert isinstance(_anchor(BINDING["procedure"][name], REPO), dict)
    copied = [
        path.relative_to(PACK)
        for path in PACK.rglob("*.yaml")
        if "fixtures" not in path.parts and "synthesis_process" in path.read_text(encoding="utf-8")
    ]
    assert copied == []
    assert (PACK / BINDING["validation"]["validator"]).is_file()


# --- both entry points, one runtime, unchanged permissions ---------------------------------------


def test_both_entry_points_name_one_runtime() -> None:
    skill = (PACK / "SKILL.md").read_text(encoding="utf-8")
    command = (REPO / "commands/architect.md").read_text(encoding="utf-8")
    assert "integrations/DOMAIN_SEMANTICS_BINDING.yaml" in skill
    assert "scripts/validate_architecture_synthesis.py" in skill
    assert "skills/l9-global-architect/SKILL.md" in command
    assert "scripts/validate_architecture_synthesis.py" in command
    assert (REPO / MODE["intended_consumer"]["runtime"]).is_file()
    assert "replaces" not in MODE["intended_consumer"]


def test_explicit_only_invocation_is_unchanged() -> None:
    front = (PACK / "SKILL.md").read_text(encoding="utf-8").split("---")[1]
    assert yaml.safe_load(front)["disable-model-invocation"] is True
    registry = json.loads((REPO / "ops/generated/skill-registry.json").read_text(encoding="utf-8"))
    entry = next(s for s in registry["skills"] if s["name"] == "l9-global-architect")
    assert entry["invocation"] == "explicit_only"
    assert entry["disable_model_invocation"] is True


# --- resume and compaction: the control answers again, and a moved contract is not reused --------


def _verified(*_args: Any) -> dict[str, Any]:
    return {"status": projection_mode.ADMITTED, "reason": "test"}


def test_a_resumed_session_re_checks_and_another_session_inherits_nothing(tmp_path: Path) -> None:
    architect_mode.request(tmp_path, session_id="s1")
    again = architect_mode.evaluate(tmp_path, session_id="s1", verify=_verified)
    assert again["mode"] == "ACTIVE"
    assert again["pattern_first_effective_view"]["composition_digest"].startswith("sha256:")
    other = architect_mode.evaluate(tmp_path, session_id="s2", verify=_verified)
    assert other["mode"] == "OFF"


def test_a_domain_that_went_stale_while_away_blocks_the_resumed_session(tmp_path: Path) -> None:
    architect_mode.request(tmp_path, session_id="s1")
    report = architect_mode.evaluate(
        tmp_path,
        session_id="s1",
        verify=lambda *_: {"status": "STALE", "reason": "NOT_CURRENT_AT_ADMITTED_HEAD"},
    )
    assert report["mode"] == "BLOCKED" and report["load"] == []
