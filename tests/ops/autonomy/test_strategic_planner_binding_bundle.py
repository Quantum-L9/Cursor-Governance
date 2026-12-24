"""The committed ``strategic-planner@2`` domain binding bundle is what its locks say, and no more.

``generated/governance/domain_bindings/strategic_planner/`` is producer output
(``tools/authority/produce_projection_bundle.py --binding``): one per-domain bundle for each
required domain of ``l9.domain-consumer-binding/strategic-planner@2`` at one authority revision,
indexed by ``binding.lock.json``. This module checks, without an authority checkout:

* the bundle is byte-for-byte what its locks record, cut at one revision by one producer;
* it materializes exactly planner mode's six required domains, in the binding's order, and none
  of the conditional ones;
* it claims neither a composed view nor activation.

Whether the binding digest is current and each domain verifies against Quantum-L9/.github is
``skills/l9-coding-agent/scripts/verify_canonical_binding.py --binding-bundle``, which needs the
authority checkout. No CI job runs that for a binding bundle yet (the trusted replay drives
``--profile`` only), so this test is integrity evidence, not verification of law.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))
sys.path.insert(0, str(REPO / "tools" / "authority"))

import produce_projection_bundle  # noqa: E402
import projection_mode  # noqa: E402

BINDING_REF = "l9.domain-consumer-binding/strategic-planner@2"
BUNDLE = REPO / "generated/governance/domain_bindings/strategic_planner"
MODE = REPO / "governance/planner-mode/MODE.yaml"
CONDITIONAL = ["l9.projection/contracts-conformance@2", "l9.projection/identity-attribution@1"]


def _json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _sha256(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def _lock() -> dict[str, Any]:
    return _json(BUNDLE / "binding.lock.json")


def _required_by_planner_mode() -> list[str]:
    """The six domains planner mode selects on the binding's basis, in MODE.yaml order."""
    contract = yaml.safe_load(MODE.read_text(encoding="utf-8"))
    return [
        entry["ref"]
        for entry in contract["selection"]["projections"]
        if str(entry.get("basis", "")).startswith(BINDING_REF)
    ]


def test_the_bundle_lives_where_the_producer_registers_it() -> None:
    assert produce_projection_bundle.BINDINGS[BINDING_REF]["output"] == BUNDLE.relative_to(REPO)
    lock = _lock()
    assert lock["schema"] == produce_projection_bundle.BINDING_LOCK_SCHEMA
    assert lock["binding"]["ref"] == BINDING_REF
    assert lock["generated_by"] == produce_projection_bundle.GENERATED_BY
    assert lock["consumer"] == {"identity": "strategic-planner", "kind": "skill"}


def test_it_materializes_exactly_planner_modes_required_domains_in_order() -> None:
    lock = _lock()
    materialized = [d["profile"]["ref"] for d in lock["domains"]]
    assert materialized == _required_by_planner_mode()
    assert len(materialized) == 6
    directories = sorted(p.name for p in BUNDLE.iterdir() if p.is_dir())
    assert directories == sorted(d["path"] for d in lock["domains"])
    for domain in lock["domains"]:
        assert domain["path"] == produce_projection_bundle.domain_directory(
            domain["profile"]["ref"]
        )


def test_conditional_domains_are_recorded_and_never_materialized() -> None:
    lock = _lock()
    assert [c["ref"] for c in lock["conditional"]] == CONDITIONAL
    assert {c["activation"] for c in lock["conditional"]} == {"explicit_task_requirement"}
    for ref in CONDITIONAL:
        assert not (BUNDLE / produce_projection_bundle.domain_directory(ref)).exists(), ref


def test_it_claims_neither_a_composed_view_nor_activation() -> None:
    lock = _lock()
    composition = lock["cross_domain_composition"]
    assert composition["status"] == "not_produced"
    assert composition["reason"] == produce_projection_bundle.CROSS_DOMAIN_COMPOSITION_REASON
    assert lock["unresolved"] == []
    assert lock["activation"] == {"status": "blocked", "blocked_by": ["cross_domain_composition"]}
    assert not (BUNDLE / "composed.json").exists()
    assert not list(BUNDLE.rglob("composed.json"))


def test_every_file_is_the_bytes_its_lock_records() -> None:
    lock = _lock()
    listed: set[Path] = {BUNDLE / "binding.lock.json"}
    for domain in lock["domains"]:
        domain_lock_path = BUNDLE / domain["lock"]
        assert _sha256(domain_lock_path) == domain["lock_sha256"], domain["lock"]
        listed.add(domain_lock_path)
        domain_lock = _json(domain_lock_path)
        assert domain_lock["projection_profile"] == domain["profile"]
        assert "composed" not in domain_lock and "composition_profile" not in domain_lock
        assert domain_lock["components"], domain["path"]
        for component in domain_lock["components"]:
            path = BUNDLE / domain["path"] / component["path"]
            assert _sha256(path) == component["sha256"], str(path)
            receipt = BUNDLE / domain["path"] / component["receipt"]
            assert _json(receipt)["result"] == "pass", str(receipt)
            listed.update({path, receipt})
    on_disk = {p for p in BUNDLE.rglob("*") if p.is_file()}
    assert on_disk == listed, sorted(str(p.relative_to(BUNDLE)) for p in on_disk ^ listed)


def test_one_authority_revision_and_one_producer_cut_every_domain() -> None:
    lock = _lock()
    assert lock["authority"]["repository"] == "Quantum-L9/.github"
    assert len(lock["authority"]["revision"]) == 40
    for domain in lock["domains"]:
        domain_lock = _json(BUNDLE / domain["lock"])
        assert domain_lock["authority"] == lock["authority"], domain["path"]
        assert domain_lock["producer"] == lock["producer"], domain["path"]


def test_the_compiler_pin_is_the_one_every_profile_bundle_names() -> None:
    """One compiler revision for the whole repository (ops/scripts/semantic_compiler_pin.py).

    The binding lock and every domain lock nested under it, each read from its own file.
    """
    pins = {
        (lock["producer"]["revision"], lock["producer"]["version"])
        for lock in map(_json, sorted((REPO / "generated/governance").glob("*/bundle.lock.json")))
    }
    assert len(pins) == 1, pins
    (pin,) = pins
    lock = _lock()
    assert (lock["producer"]["revision"], lock["producer"]["version"]) == pin
    nested = sorted(BUNDLE.glob("*/bundle.lock.json"))
    assert len(nested) == len(lock["domains"]) == 6
    for path in nested:
        producer = _json(path)["producer"]
        assert (producer["revision"], producer["version"]) == pin, path.parent.name
        assert producer["compiler"] == "l9-semantic-compiler", path.parent.name


# Resolved once, at import, by the shared resolver every mode uses. The root conftest points
# L9_AUTHORITY_MANAGED_ROOT at an empty directory per test; this module asks for the machine's
# checkout on purpose, as tests/ops/autonomy/test_strategic_value_reach.py does.
AUTHORITY = projection_mode.resolve_authority(None, REPO)

# Exception (rules/95): the verifier's verdict on the committed bundle needs a Quantum-L9/.github
# checkout, the private authority repository. The pull-request pytest job has none, and a fixture
# authority cannot stand in for the real binding catalog (the fixture path is covered by
# tests/tools/authority/test_produce_binding_bundle.py). Removal trigger: an authority checkout in
# that job, or a CI job that verifies binding bundles. Every other test above runs
# unconditionally, so no unrelated failure is hidden by this condition.
needs_authority = pytest.mark.skipif(
    AUTHORITY is None, reason="no Quantum-L9/.github authority checkout resolvable"
)


def _verifier() -> Any:
    path = REPO / "skills/l9-coding-agent/scripts/verify_canonical_binding.py"
    spec = importlib.util.spec_from_file_location("verify_canonical_binding_spa01", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@needs_authority
def test_the_shared_verifier_verifies_the_bundle_and_never_admits_or_activates_it() -> None:
    """The real verifier at authority main: BUNDLE_VERIFIED is its ceiling for a binding bundle.

    A STALE verdict here is real: a source the binding's domains select moved on authority
    main, and the bundle has to be re-produced by the producer.
    """
    verifier = _verifier()
    with projection_mode.authority_main_checkout(AUTHORITY) as pinned:
        assert pinned is not None
        head = subprocess.run(
            ["git", "-C", str(pinned), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        try:
            verdict = verifier.verify_binding_bundle(Path(pinned), BUNDLE, head, BINDING_REF)
        except verifier.Outcome as refused:
            pytest.fail(f"{refused.status} {refused.reason} {refused.detail}")
    assert (verdict["status"], verdict["reason"]) == (
        "BUNDLE_VERIFIED",
        "DOMAIN_BINDING_BUNDLE_VERIFIED",
    )
    assert verdict["admitted"] is False
    assert verdict["activation"] == {
        "status": "BLOCKED",
        "blocked_by": ["cross_domain_composition"],
    }
    assert verdict["cross_domain_composition"] == "not_produced"
    assert verdict["binding"] == _lock()["binding"]
    assert [d["profile"]["ref"] for d in verdict["domains"]] == _required_by_planner_mode()
