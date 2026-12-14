"""Revision-bound admission evidence reuse for projection activation.

Warm resolution must perform zero historical subject reconstructions. Changed
authority, tampered records, forged seals, and modified bundle bytes must not
be accepted as current evidence.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "skills" / "l9-coding-agent" / "scripts" / "verify_canonical_binding.py"
EVIDENCE = REPO / "skills" / "l9-coding-agent" / "scripts" / "admission_evidence.py"

_SPEC = importlib.util.spec_from_file_location("admission_evidence_verifier", SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
verifier = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = verifier
_SPEC.loader.exec_module(verifier)

_EV = importlib.util.spec_from_file_location("admission_evidence", EVIDENCE)
assert _EV is not None and _EV.loader is not None
evidence = importlib.util.module_from_spec(_EV)
sys.modules[_EV.name] = evidence
_EV.loader.exec_module(evidence)

SCRIPTS = Path(verifier.SELECTOR_EVALUATOR_PATH).parent

RESOLVER = '''\
"""Counting stand-in. release_status is the historical reconstruction boundary."""

CALLS = {"release_status": 0, "admission_commit": 0}
STATUS = {status!r}
COMMIT = {commit!r}
VERSIONS = {versions!r}


class Tree:
    def __init__(self, repo, revision):
        self.repo, self.revision = repo, revision


def release_versions(tree):
    return list(VERSIONS)


def release_status(tree, version):
    CALLS["release_status"] += 1
    if version == VERSIONS[-1] and STATUS == "ADMITTED":
        return "CANDIDATE" if len(VERSIONS) > 1 else "ADMITTED"
    if version == "v1.0.0":
        return "ADMITTED"
    return STATUS


def admission_commit(repo, main, version):
    CALLS["admission_commit"] += 1
    return COMMIT


def parse_selector(text):
    return text


def select_payload(selector, payload):
    return payload


class SelectorError(Exception):
    pass
'''


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def commit(root: Path, message: str) -> str:
    git(root, "add", "-A")
    git(root, "-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-q", "-m", message)
    return git(root, "rev-parse", "HEAD")


def authority(
    tmp_path: Path, *, versions: tuple[str, ...] = ("v1.0.0", "v1.1.0")
) -> tuple[Path, str, str]:
    root = tmp_path / "authority"
    root.mkdir()
    git(root, "init", "-q")
    (root / SCRIPTS).mkdir(parents=True)
    records = root / "docs" / "semantic-foundation"
    for version in versions:
        folder = records / version
        folder.mkdir(parents=True)
        (folder / "README.md").write_text(f"Status: ADMITTED {version}\n", encoding="utf-8")
    admitted = None
    (root / SCRIPTS / "check_admission_closure.py").write_text("# placeholder\n", encoding="utf-8")
    (root / SCRIPTS / "admission_runtime.py").write_text("# runtime\n", encoding="utf-8")
    first = commit(root, "admit")
    admitted = first
    (root / SCRIPTS / "check_admission_closure.py").write_text(
        RESOLVER.replace("{status!r}", repr("ADMITTED"))
        .replace("{commit!r}", repr(admitted))
        .replace("{versions!r}", repr(list(versions))),
        encoding="utf-8",
    )
    tip = commit(root, "resolver")
    return root, tip, admitted


@pytest.fixture(autouse=True)
def _isolated_evidence(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    store = tmp_path / "evidence"
    monkeypatch.setenv("L9_PROJECTION_EVIDENCE_DIR", str(store))
    monkeypatch.delenv("L9_PROJECTION_DEEP_VERIFY", raising=False)
    evidence.reset_stats()
    verifier._ADMISSION_RESOLVERS.clear()
    verifier._EVALUATORS.clear()
    return store


def test_cold_resolution_records_evidence_and_warm_resolution_reconstructs_nothing(
    tmp_path: Path,
) -> None:
    root, tip, admitted = authority(tmp_path)
    first = verifier.resolve_admitted_head(root, tip)
    assert first == {"release": "v1.0.0", "commit": admitted}
    assert evidence.STATS["subject_reconstructions"] > 0
    cold = evidence.STATS["subject_reconstructions"]

    verifier._ADMISSION_RESOLVERS.clear()
    evidence.reset_stats()
    second = verifier.resolve_admitted_head(root, tip)
    assert second == first
    assert evidence.STATS["subject_reconstructions"] == 0
    assert evidence.STATS["historical_evaluations"] == 0
    assert evidence.STATS["reused"] >= 1
    assert cold > 0


def test_reuse_survives_a_fresh_process(tmp_path: Path) -> None:
    root, tip, admitted = authority(tmp_path)
    assert verifier.resolve_admitted_head(root, tip)["commit"] == admitted
    script = f"""
import importlib.util, json, sys
from pathlib import Path
spec = importlib.util.spec_from_file_location("v", {str(SCRIPT)!r})
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
ev = mod._admission_evidence()
ev.reset_stats()
result = mod.resolve_admitted_head(Path({str(root)!r}), {tip!r})
print(json.dumps({{"result": result, "stats": ev.snapshot_stats()}}))
"""
    env = os.environ.copy()
    done = subprocess.run(
        [sys.executable, "-c", script],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )
    payload = json.loads(done.stdout)
    assert payload["result"] == {"release": "v1.0.0", "commit": admitted}
    assert payload["stats"]["subject_reconstructions"] == 0
    assert payload["stats"]["historical_evaluations"] == 0
    assert payload["stats"]["reused"] >= 1


def test_changed_authority_revision_does_not_reuse(tmp_path: Path) -> None:
    root, tip, _admitted = authority(tmp_path)
    verifier.resolve_admitted_head(root, tip)
    (root / "docs" / "semantic-foundation" / "v1.1.0" / "README.md").write_text(
        "Status: ADMITTED v1.1.0 changed\n", encoding="utf-8"
    )
    new_tip = commit(root, "new authority revision")
    verifier._ADMISSION_RESOLVERS.clear()
    evidence.reset_stats()
    verifier.resolve_admitted_head(root, new_tip)
    assert evidence.STATS["subject_reconstructions"] > 0
    assert new_tip != tip


def test_tampered_record_is_refused_and_history_is_evaluated_again(tmp_path: Path) -> None:
    root, tip, admitted = authority(tmp_path)
    verifier.resolve_admitted_head(root, tip)
    records = list((tmp_path / "evidence").glob("*.json"))
    assert records
    for target in records:
        payload = json.loads(target.read_text(encoding="utf-8"))
        payload["result"] = {"release": "v9.9.9", "commit": admitted}
        target.write_text(json.dumps(payload), encoding="utf-8")
    verifier._ADMISSION_RESOLVERS.clear()
    evidence.reset_stats()
    result = verifier.resolve_admitted_head(root, tip)
    assert result["release"] == "v1.0.0"
    assert evidence.STATS["refused"] >= 1
    assert evidence.STATS["subject_reconstructions"] > 0


def test_forged_record_without_the_seal_is_refused(tmp_path: Path) -> None:
    root, tip, admitted = authority(tmp_path)
    verifier.resolve_admitted_head(root, tip)
    store = tmp_path / "evidence"
    for path in store.glob("*.json"):
        path.unlink()
    forged = {
        "schema": evidence.SCHEMA,
        "key": evidence.live_key(root, tip, "admitted_head", {}),
        "result": {"release": "v1.0.0", "commit": admitted},
        "producer": evidence.verifier_identity(),
        "seal": "0" * 64,
    }
    key = forged["key"]
    assert key is not None
    evidence._record_path(key).write_text(json.dumps(forged), encoding="utf-8")
    verifier._ADMISSION_RESOLVERS.clear()
    evidence.reset_stats()
    result = verifier.resolve_admitted_head(root, tip)
    assert result == {"release": "v1.0.0", "commit": admitted}
    assert evidence.STATS["refused"] >= 1
    assert evidence.STATS["subject_reconstructions"] > 0


def test_transient_failure_is_not_stored(tmp_path: Path) -> None:
    root, tip, _admitted = authority(tmp_path)
    (root / SCRIPTS / "check_admission_closure.py").write_text(
        RESOLVER.replace("{status!r}", repr("ADMITTED"))
        .replace("{commit!r}", repr("0" * 40))
        .replace("{versions!r}", repr(["v1.0.0"]))
        .replace(
            'def release_status(tree, version):\n    CALLS["release_status"] += 1',
            "def release_status(tree, version):\n"
            '    raise RuntimeError("temporary authority read failed")\n'
            '    CALLS["release_status"] += 1',
        ),
        encoding="utf-8",
    )
    tip = commit(root, "broken resolver")
    verifier._ADMISSION_RESOLVERS.clear()
    with pytest.raises(verifier.Outcome):
        verifier.resolve_admitted_head(root, tip)
    stored = [
        json.loads(path.read_text(encoding="utf-8"))
        for path in (tmp_path / "evidence").glob("*.json")
    ]
    assert all(item.get("key", {}).get("kind") != "admitted_head" for item in stored)
    assert all("temporary authority read failed" not in json.dumps(item) for item in stored)


def test_deep_verify_reconstructs_history_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, tip, admitted = authority(tmp_path)
    verifier.resolve_admitted_head(root, tip)
    monkeypatch.setenv("L9_PROJECTION_DEEP_VERIFY", "1")
    verifier._ADMISSION_RESOLVERS.clear()
    evidence.reset_stats()
    result = verifier.resolve_admitted_head(root, tip)
    assert result["commit"] == admitted
    assert evidence.STATS["subject_reconstructions"] > 0


def test_modified_bundle_bytes_refuse_stored_verification(tmp_path: Path) -> None:
    root, tip, _admitted = authority(tmp_path)
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    (bundle / "bundle.lock.json").write_text('{"lock": 1}\n', encoding="utf-8")
    digest = evidence.bundle_digest(bundle)
    assert digest is not None
    extra = {"bundle": str(bundle.resolve()), "profile_ref": "l9.projection/example@1"}
    evidence.store_bundle(root, tip, extra, digest, {"lock": {"ok": True}})
    assert evidence.lookup_bundle(root, tip, extra, digest) == {"lock": {"ok": True}}
    (bundle / "bundle.lock.json").write_text('{"lock": 2}\n', encoding="utf-8")
    changed = evidence.bundle_digest(bundle)
    assert changed is not None and changed != digest
    evidence.reset_stats()
    assert evidence.lookup_bundle(root, tip, extra, changed) is evidence._MISS
    assert evidence.STATS["refused"] >= 1


def test_insufficient_record_is_refused(tmp_path: Path) -> None:
    root, tip, _admitted = authority(tmp_path)
    verifier.resolve_admitted_head(root, tip)
    key = evidence.live_key(root, tip, "admitted_head", {})
    assert key is not None
    evidence._record_path(key).write_text(json.dumps({"schema": evidence.SCHEMA}), encoding="utf-8")
    verifier._ADMISSION_RESOLVERS.clear()
    evidence.reset_stats()
    result = verifier.resolve_admitted_head(root, tip)
    assert result["release"] == "v1.0.0"
    assert evidence.STATS["refused"] >= 1


def _canonical_fixtures():
    """The canonical-binding test fixtures (authority, bundle builder) on this verifier."""
    path = REPO / "skills" / "l9-coding-agent" / "tests" / "test_coding_agent_canonical_binding.py"
    spec = importlib.util.spec_from_file_location("admission_reuse_canonical_fixtures", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _bundle_authority(tmp_path: Path, fixtures) -> tuple[Path, str]:
    """A canonical-owner authority with release records, so bundle evidence is keyed."""
    root = tmp_path / "bundle-authority"
    (root / "semantics").mkdir(parents=True)
    for name, doc in fixtures.SEMANTICS.items():
        fixtures.write_semantics(root, name, doc)
    (root / "README.md").write_text("fixture\n", encoding="utf-8")
    fixtures.install_selector_evaluator(root)
    records = root / "docs" / "semantic-foundation" / "v1.0.0"
    records.mkdir(parents=True)
    (records / "README.md").write_text("Status: ADMITTED v1.0.0\n", encoding="utf-8")
    git(root, "init", "-q")
    git(root, "remote", "add", "origin", fixtures.ORIGIN)
    return root, fixtures.commit_all(root, "fixture law")


def test_bundle_reuse_is_bound_to_the_whole_profile_spec(tmp_path: Path) -> None:
    fixtures = _canonical_fixtures()
    bound = fixtures.verifier
    root, pin = _bundle_authority(tmp_path, fixtures)
    bundle = fixtures.build_bundle(root, tmp_path / "bundle")
    stats = bound._admission_evidence()
    stats.reset_stats()
    bound.verify_profile_bundle(root, bundle, pin, bound.CODING_AGENT)
    assert stats.STATS["stored"] >= 1
    stats.reset_stats()
    bound.verify_profile_bundle(root, bundle, pin, bound.CODING_AGENT)
    assert stats.STATS["reused"] >= 1
    cases = (
        (bound.CODING_AGENT._replace(consumer="someone_else"), "PROFILE_CONSUMER_MISMATCH"),
        (
            bound.CODING_AGENT._replace(payload_schema="l9.projection.other/v9"),
            "PAYLOAD_SCHEMA_PIN_MISMATCH",
        ),
    )
    for changed, reason in cases:
        stats.reset_stats()
        with pytest.raises(bound.Outcome) as refused:
            bound.verify_profile_bundle(root, bundle, pin, changed)
        assert refused.value.reason == reason
        assert stats.STATS["reused"] == 0


def test_identical_rewrite_of_tracked_semantics_stays_clean(tmp_path: Path) -> None:
    fixtures = _canonical_fixtures()
    bound = fixtures.verifier
    root, pin = _bundle_authority(tmp_path, fixtures)
    tracked = root / "semantics" / "invariants.yaml"
    tracked.write_bytes(tracked.read_bytes())
    later = tracked.stat().st_mtime + 120
    os.utime(tracked, (later, later))
    assert git(root, "diff-files", "--name-only", "--", "semantics")
    assert bound.authority_root(root, pin)["revision"] == pin
    tracked.write_text(tracked.read_text(encoding="utf-8") + "# edit\n", encoding="utf-8")
    with pytest.raises(bound.Outcome) as refused:
        bound.authority_root(root, pin)
    assert refused.value.reason == "AUTHORITY_ROOT_SEMANTICS_UNCOMMITTED"
