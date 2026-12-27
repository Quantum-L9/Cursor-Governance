"""Bundle reconciliation (L9-FOUNDATION-ADMISSION-CLOSURE-01).

The driver decides nothing itself: impact is ``selection_currency``, regeneration is the
producer. These cases prove the wiring on a real git authority built here (no network), with
`.github`'s selector evaluator installed from the selection-currency fixture.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "tools/authority/reconcile_projection_bundles.py"
EVALUATOR = (
    REPO
    / "skills/l9-coding-agent/tests/fixtures/selector_evaluator/check_admission_closure.py.fixture"
)
_SPEC = importlib.util.spec_from_file_location("reconcile_under_test", SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
reconcile = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = reconcile
_SPEC.loader.exec_module(reconcile)

PROFILE = "l9.projection/sample@1"
BUNDLE = Path("generated/governance/sample")
INVARIANTS = {
    "invariants": [
        {"id": "L9-A-001", "statement": "selected"},
        {"id": "L9-B-001", "statement": "not selected"},
    ]
}
PROFILES = {
    "projection_profiles": [
        {
            "id": PROFILE,
            "sources": {"invariants": {"selectors": ['$.invariants[?(@.id=="L9-A-001")]']}},
        }
    ]
}
REGISTRY = {"sources": [{"id": "l9.source/invariants@1", "path": "semantics/invariants.yaml"}]}


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def write(root: Path, rel: str, doc: Any) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(doc, sort_keys=False))


def commit(root: Path, message: str) -> str:
    git(root, "add", "-A")
    git(root, "-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-q", "-m", message)
    return git(root, "rev-parse", "HEAD")


def write_lock(consumer: Path, authority: Path, revision: str) -> None:
    raw = subprocess.run(
        ["git", "-C", str(authority), "show", f"{revision}:semantics/invariants.yaml"],
        check=True,
        capture_output=True,
    ).stdout
    catalog = yaml.safe_load(
        git(authority, "show", f"{revision}:semantics/projection_profiles.yaml")
    )
    lock = {
        "authority": {"repository": "Quantum-L9/.github", "revision": revision},
        "projection_profile": {
            "ref": PROFILE,
            "digest": reconcile._producer()._canonical_digest(catalog["projection_profiles"][0]),
        },
        "components": [
            {
                "source_class": "invariants",
                "source_ref": "l9.source/invariants@1",
                "source_digest": "sha256:" + hashlib.sha256(raw).hexdigest(),
            }
        ],
    }
    (consumer / BUNDLE).mkdir(parents=True, exist_ok=True)
    (consumer / BUNDLE / "bundle.lock.json").write_text(json.dumps(lock))


@pytest.fixture
def world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """A fixture authority at one commit and a consumer tree whose one bundle was cut there."""
    vcb = reconcile._verifier()
    authority = tmp_path / "authority"
    authority.mkdir()
    git(authority, "init", "-q")
    write(authority, "semantics/canonical_sources.yaml", REGISTRY)
    write(authority, "semantics/projection_profiles.yaml", PROFILES)
    write(authority, "semantics/invariants.yaml", INVARIANTS)
    dest = authority / vcb.SELECTOR_EVALUATOR_PATH
    dest.parent.mkdir(parents=True)
    dest.write_bytes(EVALUATOR.read_bytes())
    base = commit(authority, "admitted law")
    consumer = tmp_path / "consumer"
    consumer.mkdir()
    producer = reconcile._producer()
    monkeypatch.setattr(reconcile, "REPO", consumer)
    monkeypatch.setenv("L9_PROJECTION_EVIDENCE_DIR", str(tmp_path / "evidence"))
    monkeypatch.setattr(
        producer, "BUNDLES", {PROFILE: {"composition_profile": None, "output": BUNDLE}}
    )
    monkeypatch.setattr(producer, "BINDINGS", {})
    monkeypatch.setattr(reconcile, "_producer", lambda: producer)
    monkeypatch.setattr(reconcile, "_verifier", lambda: vcb)
    write_lock(consumer, authority, base)
    return SimpleNamespace(
        authority=authority, consumer=consumer, base=base, vcb=vcb, producer=producer
    )


def change(world: SimpleNamespace, record_id: str, statement: str) -> str:
    doc = json.loads(json.dumps(INVARIANTS))
    next(r for r in doc["invariants"] if r["id"] == record_id)["statement"] = statement
    write(world.authority, "semantics/invariants.yaml", doc)
    return commit(world.authority, f"change {record_id}")


def status(world: SimpleNamespace, revision: str) -> dict[str, Any]:
    (entry,) = reconcile.impact(world.vcb, world.producer, world.authority, revision)
    return entry


def pin_admitted_head(
    world: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, revision: str
) -> None:
    monkeypatch.setattr(world.vcb, "resolve_authority_main", lambda root: revision)
    monkeypatch.setattr(world.vcb, "resolve_admitted_head", lambda root, tip: None)


def run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, dict[str, Any]]:
    code = reconcile.main(list(argv))
    return code, json.loads(capsys.readouterr().out)


def test_an_unrelated_semantic_change_regenerates_nothing(world: SimpleNamespace) -> None:
    later = change(world, "L9-B-001", "an unselected record moved")
    assert status(world, later)["status"] == reconcile.CURRENT


def test_an_unchanged_profile_whose_selection_changed_is_affected(world: SimpleNamespace) -> None:
    later = change(world, "L9-A-001", "the selected record moved")
    entry = status(world, later)
    assert entry["status"] == reconcile.AFFECTED
    assert entry["reasons"] == [
        'invariants: L9-A-001 changed under $.invariants[?(@.id=="L9-A-001")]'
    ]
    assert reconcile.affected_modes([entry]) == {}


def test_a_profile_changed_in_place_needs_a_rebind_never_a_regeneration(
    world: SimpleNamespace,
) -> None:
    doc = json.loads(json.dumps(PROFILES))
    doc["projection_profiles"][0]["sources"]["invariants"]["selectors"] = ["$.invariants"]
    write(world.authority, "semantics/projection_profiles.yaml", doc)
    later = commit(world.authority, "profile edited in place")
    entry = status(world, later)
    assert entry["status"] == reconcile.REBIND
    assert "changed" in entry["reasons"][0]


def test_an_interrupted_bundle_is_owed_again(world: SimpleNamespace) -> None:
    (world.consumer / BUNDLE / "bundle.lock.json").write_text("{ truncated")
    entry = status(world, world.base)
    assert entry["status"] == reconcile.AFFECTED
    assert entry["reasons"][0].startswith("LOCK_UNREADABLE")


def test_plan_writes_nothing_and_exits_4_when_affected(
    world: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    later = change(world, "L9-A-001", "moved")
    pin_admitted_head(world, monkeypatch, later)
    before = (world.consumer / BUNDLE / "bundle.lock.json").read_bytes()
    code, report = run(capsys, "--authority-root", str(world.authority))
    assert (code, report["status"], report["action"]) == (4, reconcile.AFFECTED, "plan")
    assert (world.consumer / BUNDLE / "bundle.lock.json").read_bytes() == before


def test_apply_refuses_a_target_that_is_not_the_admitted_head(
    world: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    candidate = change(world, "L9-A-001", "unadmitted")
    pin_admitted_head(world, monkeypatch, world.base)
    called: list[Any] = []
    monkeypatch.setattr(reconcile, "regenerate", lambda *a, **k: called.append(k) or 0)
    code, report = run(
        capsys,
        "--authority-root",
        str(world.authority),
        "--target",
        candidate,
        "--apply",
        "--compiler",
        "x",
        "--compiler-revision",
        "0" * 40,
    )
    assert (code, report["status"]) == (1, "REFUSED")
    assert called == []


def test_a_candidate_is_rehearsed_outside_the_tree_and_carries_no_authority(
    world: SimpleNamespace,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    candidate = change(world, "L9-A-001", "unadmitted")
    pin_admitted_head(world, monkeypatch, world.base)
    outputs: list[Path] = []
    monkeypatch.setattr(reconcile, "regenerate", lambda *a, **k: outputs.append(k["output"]) or 0)
    common = ("--authority-root", str(world.authority), "--target", candidate, "--candidate")
    produce = ("--compiler", "x", "--compiler-revision", "0" * 40)
    code, report = run(capsys, *common, *produce, "--output-root", str(world.consumer / "out"))
    assert (code, report["status"]) == (1, "REFUSED")
    code, report = run(capsys, *common, *produce, "--output-root", str(tmp_path / "scratch"))
    assert (code, report["action"]) == (4, "candidate")
    assert report["authority"].startswith("none")
    assert "activation" not in report
    assert outputs == [tmp_path / "scratch" / "sample"]
    code, report = run(capsys, "--authority-root", str(world.authority), "--candidate")
    assert (code, report["status"]) == (1, "REFUSED")


def test_apply_regenerates_only_what_is_affected_and_a_second_run_is_a_no_op(
    world: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    later = change(world, "L9-A-001", "admitted change")
    pin_admitted_head(world, monkeypatch, later)
    calls: list[str] = []

    def produce(producer: Any, entry: dict[str, Any], **kwargs: Any) -> int:
        calls.append(entry["ref"])
        write_lock(world.consumer, world.authority, kwargs["revision"])
        return 0

    monkeypatch.setattr(reconcile, "regenerate", produce)
    argv = (
        "--authority-root",
        str(world.authority),
        "--apply",
        "--compiler",
        "x",
        "--compiler-revision",
        "0" * 40,
    )
    code, report = run(capsys, *argv)
    assert (code, report["status"], report["applied"]) == (0, reconcile.CURRENT, {PROFILE: True})
    code, report = run(capsys, *argv)
    assert (code, report["applied"]) == (0, {})
    assert calls == [PROFILE]


def test_a_failed_production_is_never_reported_current(
    world: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    later = change(world, "L9-A-001", "admitted change")
    pin_admitted_head(world, monkeypatch, later)
    monkeypatch.setattr(reconcile, "regenerate", lambda *a, **k: 3)
    code, report = run(
        capsys,
        "--authority-root",
        str(world.authority),
        "--apply",
        "--compiler",
        "x",
        "--compiler-revision",
        "0" * 40,
    )
    assert code != 0 and report["status"] != reconcile.CURRENT
