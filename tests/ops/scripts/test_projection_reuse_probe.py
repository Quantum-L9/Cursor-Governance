"""projection_reuse_probe: read-only reuse measurement across the projection modes (W4-DOG).

The probe runs over a fixture repository (three MODE.yaml selections, their bindings and
bundle locks). The verifier and the partition are injected so the cases need no authority
checkout; the partition function itself is proven in
skills/l9-coding-agent/tests/test_selection_partition.py.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "ops" / "scripts" / "projection_reuse_probe.py"
_SPEC = importlib.util.spec_from_file_location("projection_reuse_probe_under_test", SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
probe_mod = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = probe_mod
_SPEC.loader.exec_module(probe_mod)

LOCK_REV = "a" * 40
MAIN_REV = "b" * 40
# ref -> bundle directory name; each bundle has its own composition digest.
BUNDLES = {
    "l9.projection/architecture@1": "domain_architecture",
    "l9.projection/governance@1": "domain_governance",
    "l9.projection/signals@1": "domain_signals",
}
SELECTIONS = {
    "cto": ["l9.projection/architecture@1", "l9.projection/governance@1"],
    "architect": ["l9.projection/architecture@1", "l9.projection/signals@1"],
    "planner": [
        "l9.projection/signals@1",
        "l9.projection/architecture@1",
        "l9.projection/governance@1",
    ],
}


def _binding_rel(ref: str) -> str:
    return f"governance/projection-bindings/{BUNDLES[ref]}.yaml"


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    for ref, name in BUNDLES.items():
        binding = {
            "input": {
                "authority": {"projection_profile_ref": ref},
                "bundle": {"path": f"generated/governance/{name}", "lock": "bundle.lock.json"},
            }
        }
        path = root / _binding_rel(ref)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(yaml.safe_dump(binding))
        lock = {
            "authority": {"repository": "Quantum-L9/.github", "revision": LOCK_REV},
            "composed": {"composition_digest": f"sha256:{name}"},
            "producer": {"revision": "c" * 40, "version": "0.10.0"},
            "components": [{"source_class": "x", "source_ref": "l9.source/x@1"}],
        }
        lock_path = root / f"generated/governance/{name}/bundle.lock.json"
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        lock_path.write_text(json.dumps(lock))
    for mode, refs in SELECTIONS.items():
        contract = {
            "selection": {
                "projections": [
                    {"ref": r, "binding": _binding_rel(r), "required": True} for r in refs
                ]
            }
        }
        path = root / f"governance/{mode}-mode/MODE.yaml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(yaml.safe_dump(contract))
    return root


def fake_verify(binding: Path, authority_root: Path | None) -> dict[str, Any]:
    return {"status": "ADMITTED_AND_CURRENT", "reason": f"fixture {binding.stem}"}


def fake_partition(
    root: Path, revision: str, lock: dict[str, Any], binding: dict[str, Any]
) -> dict[str, Any]:
    return {
        "lock_revision": lock["authority"]["revision"],
        "pin_revision": revision,
        "reused": [{"source_class": "x", "basis": "unchanged_source"}],
        "affected": [],
    }


def run(repo: Path, **kw: Any) -> dict[str, Any]:
    kw.setdefault("verify", fake_verify)
    kw.setdefault("partition", fake_partition)
    return probe_mod.probe(repo, repo / "authority", main_revision=MAIN_REV, **kw)


def test_schema_shape(repo: Path) -> None:
    report = run(repo)
    assert report["schema"] == "l9.projection-reuse-probe/v1"
    assert report["grants_permission"] is False
    assert report["authority_main_revision"] == MAIN_REV
    assert set(report) == {
        "schema",
        "grants_permission",
        "authority_main_revision",
        "modes",
        "bundles",
        "repeated_verification",
        "timing",
    }
    assert list(report["modes"]) == ["cto", "architect", "planner"]
    for mode, refs in SELECTIONS.items():
        assert [r["ref"] for r in report["modes"][mode]["selection"]] == refs
        assert all(
            r["status"] == "ADMITTED_AND_CURRENT" for r in report["modes"][mode]["selection"]
        )
        timing = report["timing"]["modes"][mode]
        assert set(timing["verifier_seconds"]) == set(refs)
        assert timing["wall_seconds"] >= sum(timing["verifier_seconds"].values()) >= 0
    assert sorted(report["bundles"]) == sorted(BUNDLES)
    arch = report["bundles"]["l9.projection/architecture@1"]
    assert arch["lock_authority_revision"] == LOCK_REV
    assert arch["composition_digest"] == "sha256:domain_architecture"
    assert arch["producer_revision"] == "c" * 40
    assert arch["partition"]["pin_revision"] == MAIN_REV
    assert arch["partition"]["lock_revision"] == LOCK_REV


def test_non_timing_fields_are_deterministic(repo: Path) -> None:
    first, second = run(repo), run(repo)
    first.pop("timing")
    second.pop("timing")
    assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)


def test_repeated_verifications_are_counted_per_composition_digest(repo: Path) -> None:
    report = run(repo)["repeated_verification"]
    by_digest = report["by_composition_digest"]
    assert by_digest["sha256:domain_architecture"]["verifications"] == 3
    assert by_digest["sha256:domain_architecture"]["repeated"] == 2
    assert by_digest["sha256:domain_architecture"]["modes"] == ["cto", "architect", "planner"]
    assert by_digest["sha256:domain_governance"]["repeated"] == 1
    assert by_digest["sha256:domain_signals"]["modes"] == ["architect", "planner"]
    assert report["total_verifications"] == 7
    assert report["distinct_compositions"] == 3
    assert report["repeated_verifications"] == 4


def test_partition_failure_is_reported_unknown_not_guessed(repo: Path) -> None:
    def broken(*_a: Any) -> dict[str, Any]:
        raise KeyError("components")

    arch = run(repo, partition=broken)["bundles"]["l9.projection/architecture@1"]
    assert arch["partition"]["status"] == "UNKNOWN"
    assert arch["partition"]["reason"] == "KeyError"


def _snapshot(root: Path) -> dict[str, bytes]:
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_writes_nothing_outside_a_removed_temp_dir(repo: Path, tmp_path: Path) -> None:
    seen: list[Path] = []

    def writing_verify(binding: Path, authority_root: Path | None) -> dict[str, Any]:
        # A verifier's own scratch (pinned checkouts use tempfile) must land in the probe's dir.
        with tempfile.NamedTemporaryFile(delete=False, suffix=".scratch") as handle:
            handle.write(b"scratch")
            seen.append(Path(handle.name))
        return fake_verify(binding, authority_root)

    before = _snapshot(tmp_path)
    outer_tempdir = tempfile.gettempdir()
    run(repo, verify=writing_verify)
    assert _snapshot(tmp_path) == before
    assert seen
    holders = {p.parent for p in seen}
    assert len(holders) == 1
    [holder] = holders
    assert holder.name.startswith("l9-reuse-probe-")
    assert not holder.exists()
    assert not any(p.exists() for p in seen)
    assert tempfile.gettempdir() == outer_tempdir
