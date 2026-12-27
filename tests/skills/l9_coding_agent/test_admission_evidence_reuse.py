"""Revision-bound admission evidence reuse for projection activation.

Warm resolution must perform zero historical subject reconstructions. Changed
authority, tampered records, forged seals, and modified bundle bytes must not
be accepted as current evidence.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import stat
import subprocess
import sys
import threading
import time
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
    tmp_path: Path,
    *,
    versions: tuple[str, ...] = ("v1.0.0", "v1.1.0"),
    admit_packet: bool = True,
) -> tuple[Path, str, str]:
    """An authority whose v1.0.0 is admitted at its first commit.

    With *admit_packet* the admitting commit also lands v1.0.0's own ``admit`` decision packet,
    as Quantum-L9/.github main records a successor admission; without it v1.0.0 is packetless,
    like a legacy release below the cutover.
    """
    root = tmp_path / "authority"
    root.mkdir()
    git(root, "init", "-q")
    (root / SCRIPTS).mkdir(parents=True)
    records = root / "docs" / "semantic-foundation"
    for version in versions:
        folder = records / version
        folder.mkdir(parents=True)
        (folder / "README.md").write_text(f"Status: ADMITTED {version}\n", encoding="utf-8")
    if admit_packet:
        (records / "v1.0.0" / "admission-decision.json").write_text(
            json.dumps({"decision": "admit", "candidate_digest": "sha256:" + "0" * 64}),
            encoding="utf-8",
        )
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


def _fresh_activation() -> None:
    """What a new activation process starts with: no object, resolver, or git-read memory."""
    verifier._ADMISSION_RESOLVERS.clear()
    verifier._VERIFIED_OBJECTS.clear()
    evidence.begin_verification()
    evidence.reset_stats()


def _drop_object(root: Path, oid: str) -> None:
    """Make one authority object unreadable, as a damaged or partial clone would."""
    loose = root / ".git" / "objects" / oid[:2] / oid[2:]
    assert loose.is_file(), "fixture objects are loose"
    loose.chmod(0o644)
    loose.unlink()


def _seal_forged(key: dict, result: object) -> None:
    """A record sealed with the store's own key, as any writer on this account could make."""
    secret = evidence._seal_key()
    assert secret is not None
    record = {
        "schema": evidence.SCHEMA,
        "key": key,
        "result": result,
        "producer": key["verifier_identity"],
        "seal": evidence._mac(secret, key, result),
    }
    evidence._record_path(key).write_text(json.dumps(record), encoding="utf-8")


def test_stalled_batch_reader_is_bounded_by_its_deadline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """F1: a cat-file --batch reader that never answers must not hang activation."""
    root, tip, _admitted = authority(tmp_path)
    real = shutil.which("git")
    assert real is not None
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    fake = fake_bin / "git"
    fake.write_text(
        '#!/bin/sh\nfor a in "$@"; do [ "$a" = "--batch" ] && exec sleep 120; done\n'
        f'exec "{real}" "$@"\n',
        encoding="utf-8",
    )
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", f"{fake_bin}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setattr(evidence, "BATCH_READ_DEADLINE_S", 0.5)
    _fresh_activation()

    started = time.monotonic()
    answer = evidence.read_live_object(root, tip, "commit")
    elapsed = time.monotonic() - started

    assert answer is not None
    status, raw, error = answer
    assert (status, raw) == (124, b"")
    assert "deadline" in error
    assert elapsed < 10
    assert evidence._BATCH == {}

    # The stalled read is unknown, and unknown blocks: no object is accepted from it.
    started = time.monotonic()
    with pytest.raises(verifier.Outcome) as blocked:
        verifier.PinnedTree(root, tip)._object(tip, "commit")
    assert blocked.value.reason == "AUTHORITY_OBJECT_UNREADABLE"
    assert time.monotonic() - started < 10


def test_batch_reader_answers_consecutive_objects_exactly(tmp_path: Path) -> None:
    """The deadline-bounded reader still frames every object, including after a miss."""
    root, tip, admitted = authority(tmp_path)
    _fresh_activation()
    tree = git(root, "rev-parse", f"{tip}^{{tree}}")
    for oid, kind in ((tip, "commit"), (tree, "tree"), (admitted, "commit"), (tip, "commit")):
        status, raw, _error = evidence.read_live_object(root, oid, kind)
        assert status == 0
        expected = subprocess.run(
            ["git", "-C", str(root), "cat-file", kind, oid], check=True, capture_output=True
        ).stdout
        assert raw == expected
    assert evidence.read_live_object(root, "0" * 40, "commit") == (128, b"", "missing")
    assert evidence.read_live_object(root, tip, "commit")[0] == 0


def test_warm_activation_reproves_the_release_record_is_readable(tmp_path: Path) -> None:
    """F2: reused evidence must not hide an authority object that can no longer be read."""
    root, tip, _admitted = authority(tmp_path)
    verifier.resolve_admitted_head(root, tip)
    _fresh_activation()
    assert verifier.resolve_admitted_head(root, tip)["release"] == "v1.0.0"
    assert evidence.STATS["reused"] >= 1

    _drop_object(root, git(root, "rev-parse", f"{tip}:docs/semantic-foundation/v1.0.0/README.md"))
    _fresh_activation()
    with pytest.raises(verifier.Outcome) as blocked:
        verifier.resolve_admitted_head(root, tip)
    assert blocked.value.reason == "AUTHORITY_OBJECT_UNREADABLE"


def test_warm_activation_reproves_source_objects_are_readable(tmp_path: Path) -> None:
    """F2: a second activation re-reads the canonical sources a bundle is current against."""
    fixtures = _canonical_fixtures()
    bound = fixtures.verifier
    root, pin = _bundle_authority(tmp_path, fixtures)
    bundle = fixtures.build_bundle(root, tmp_path / "bundle")
    bound.verify_profile_bundle(root, bundle, pin, bound.CODING_AGENT)

    _drop_object(root, git(root, "rev-parse", f"{pin}:semantics/invariants.yaml"))
    bound._VERIFIED_OBJECTS.clear()
    bound._GIT_RESULTS.clear()
    bound._admission_evidence().begin_verification()
    with pytest.raises(bound.Outcome) as blocked:
        bound.verify_profile_bundle(root, bundle, pin, bound.CODING_AGENT)
    assert blocked.value.reason == "AUTHORITY_OBJECT_UNREADABLE"


def test_sealed_record_cannot_pin_consumers_to_an_older_admission(tmp_path: Path) -> None:
    """F3: a correctly sealed record is not authority; the live decision packets decide.

    The seal key sits beside the records, so any writer on this account can seal a record.
    Here a newer release carries the authority's own ``admit`` packet; a sealed record that
    names the older release as the admitted head must not be reused.
    """
    root, tip, admitted = authority(tmp_path)
    newer = root / "docs" / "semantic-foundation" / "v1.1.0"
    (newer / "admission-decision.json").write_text(
        json.dumps({"decision": "admit", "candidate_digest": "sha256:" + "1" * 64}),
        encoding="utf-8",
    )
    resolver = (root / SCRIPTS / "check_admission_closure.py").read_text(encoding="utf-8")
    (root / SCRIPTS / "check_admission_closure.py").write_text(
        resolver.replace(
            'if version == VERSIONS[-1] and STATUS == "ADMITTED":',
            'if version == VERSIONS[-1] and STATUS == "ADMITTED" and False:',
        ),
        encoding="utf-8",
    )
    tip = commit(root, "v1.1.0 admitted by its packet")
    key = evidence.live_key(root, tip, "admitted_head", {})
    assert key is not None
    _seal_forged(key, {"release": "v1.0.0", "commit": admitted})

    _fresh_activation()
    result = verifier.resolve_admitted_head(root, tip)

    assert result["release"] == "v1.1.0"
    assert evidence.STATS["refused"] >= 1
    assert evidence.STATS["subject_reconstructions"] > 0


def test_sealed_record_cannot_override_a_live_refusing_packet(tmp_path: Path) -> None:
    """F3: a sealed classification is not reused against the release's own live packet."""
    root, tip, admitted = authority(tmp_path)
    released = root / "docs" / "semantic-foundation" / "v1.0.0"
    (released / "admission-decision.json").write_text(
        json.dumps({"decision": "reject"}), encoding="utf-8"
    )
    tip = commit(root, "v1.0.0 refused by its packet")
    key = evidence.live_key(root, tip, "admitted_head", {})
    assert key is not None
    _seal_forged(key, {"release": "v1.0.0", "commit": admitted})

    _fresh_activation()
    verifier.resolve_admitted_head(root, tip)

    assert evidence.STATS["refused"] >= 1
    assert evidence.STATS["subject_reconstructions"] > 0


def _seen_writable_by_others(monkeypatch: pytest.MonkeyPatch, paths: list[Path]) -> None:
    """Make ``os.lstat`` report group and other write for exactly *paths*.

    The store's real check (``_owner_only``) still runs against these modes; the
    test only avoids leaving group- or world-writable files on disk (L9 rule
    L9-PYTHON-WRITABLE-FILE-MODE, release gate run 50667751036).
    """
    real = os.lstat
    targets = {os.fspath(path) for path in paths}

    def lstat(path: object, *args: object, **kwargs: object) -> os.stat_result:
        info = real(path, *args, **kwargs)  # type: ignore[arg-type]
        if os.fspath(path) not in targets:  # type: ignore[arg-type]
            return info
        fields = list(info)
        fields[0] = info.st_mode | stat.S_IWGRP | stat.S_IWOTH
        return os.stat_result(fields)

    monkeypatch.setattr(os, "lstat", lstat)


def test_store_writable_by_another_account_is_not_trusted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """F3: the seal means nothing when others can write the store or read its key."""
    root, tip, _admitted = authority(tmp_path)
    verifier.resolve_admitted_head(root, tip)
    store = tmp_path / "evidence"
    assert stat.S_IMODE(store.stat().st_mode) & 0o077 == 0
    assert stat.S_IMODE((store / "seal.key").stat().st_mode) == 0o600
    for record in store.glob("*.json"):
        assert stat.S_IMODE(record.stat().st_mode) & 0o077 == 0

    (store / "seal.key").chmod(0o644)
    _fresh_activation()
    verifier.resolve_admitted_head(root, tip)
    assert evidence.STATS["reused"] == 0
    assert evidence.STATS["subject_reconstructions"] > 0

    (store / "seal.key").chmod(0o600)
    with monkeypatch.context() as patched:
        _seen_writable_by_others(patched, [store])
        _fresh_activation()
        verifier.resolve_admitted_head(root, tip)
        assert evidence.STATS["reused"] == 0

    records = sorted(store.glob("*.json"))
    assert records
    with monkeypatch.context() as patched:
        _seen_writable_by_others(patched, records)
        _fresh_activation()
        verifier.resolve_admitted_head(root, tip)
        assert evidence.STATS["reused"] == 0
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


def test_bundle_verification_is_never_answered_by_stored_evidence(tmp_path: Path) -> None:
    """Every bundle check reads authority or is a byte comparison; none is reused.

    A second activation therefore sees a changed bundle byte and a changed ProfileSpec field
    exactly as the first one would (replaces the bundle-reuse binding test: there is no bundle
    record to bind any more).
    """
    fixtures = _canonical_fixtures()
    bound = fixtures.verifier
    root, pin = _bundle_authority(tmp_path, fixtures)
    bundle = fixtures.build_bundle(root, tmp_path / "bundle")
    stats = bound._admission_evidence()
    stats.reset_stats()
    first = bound.verify_profile_bundle(root, bundle, pin, bound.CODING_AGENT)
    stats.reset_stats()
    second = bound.verify_profile_bundle(root, bundle, pin, bound.CODING_AGENT)
    assert stats.STATS["reused"] == 0
    assert second["components"] == first["components"]
    assert not any(
        json.loads(path.read_text(encoding="utf-8")).get("key", {}).get("kind")
        == "bundle_verification"
        for path in (tmp_path / "evidence").glob("*.json")
    )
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


def test_sealed_record_cannot_promote_a_packetless_release(tmp_path: Path) -> None:
    """F-admissionreuse-01: no explicit ``admit`` packet, no reuse (L9-ADMISSION-001).

    v1.1.0 is a CANDIDATE that keeps no decision packet. A record sealed with the store's own
    key naming it (and main's tip as its admission commit) must not become the admitted head.
    """
    root, tip, _admitted = authority(tmp_path)
    assert verifier.resolve_admitted_head(root, tip)["release"] == "v1.0.0"
    key = evidence.live_key(root, tip, "admitted_head", {})
    assert key is not None
    _seal_forged(key, {"release": "v1.1.0", "commit": tip})

    _fresh_activation()
    result = verifier.resolve_admitted_head(root, tip)

    assert result["release"] == "v1.0.0"
    assert evidence.STATS["refused"] >= 1
    assert evidence.STATS["subject_reconstructions"] > 0


def test_sealed_record_cannot_move_the_admission_commit(tmp_path: Path) -> None:
    """F-admissionreuse-01: the stored commit must be the one main recorded adding the packet."""
    root, tip, admitted = authority(tmp_path)
    assert verifier.resolve_admitted_head(root, tip)["commit"] == admitted
    key = evidence.live_key(root, tip, "admitted_head", {})
    assert key is not None
    _seal_forged(key, {"release": "v1.0.0", "commit": tip})

    _fresh_activation()
    result = verifier.resolve_admitted_head(root, tip)

    assert result == {"release": "v1.0.0", "commit": admitted}
    assert evidence.STATS["refused"] >= 1
    assert evidence.STATS["subject_reconstructions"] > 0


def test_packetless_legacy_release_is_evaluated_in_full_every_time(tmp_path: Path) -> None:
    """A release without a decision packet stays correct by full evaluation, never by reuse."""
    root, tip, admitted = authority(tmp_path, admit_packet=False)
    first = verifier.resolve_admitted_head(root, tip)
    assert first == {"release": "v1.0.0", "commit": admitted}

    _fresh_activation()
    second = verifier.resolve_admitted_head(root, tip)

    assert second == first
    # The stored admitted head is refused; only the release listing (a derivation) is reused.
    assert evidence.STATS["refused"] >= 1
    assert evidence.STATS["subject_reconstructions"] > 0


def test_ref_reads_are_live_within_one_process(tmp_path: Path) -> None:
    """F-admissionreuse-03: a moved tracking ref is seen without clearing any cache."""
    root, tip, admitted = authority(tmp_path)
    git(root, "update-ref", "refs/remotes/origin/main", admitted)
    assert verifier.resolve_authority_main(root) == admitted
    git(root, "update-ref", "refs/remotes/origin/main", tip)
    assert verifier.resolve_authority_main(root) == tip


def test_sealed_release_classification_cannot_promote_a_packetless_release(
    tmp_path: Path,
) -> None:
    """F-admissionreuse-01: the fallback evaluation does not trust stored classifications.

    Records sealed for v1.1.0 (status ADMITTED, admission commit main's tip) must not decide
    the admitted head when v1.1.0 keeps no decision packet.
    """
    root, tip, admitted = authority(tmp_path)
    assert verifier.resolve_admitted_head(root, tip)["release"] == "v1.0.0"
    resolver = verifier._admission_resolver(root, tip)
    tree_revision = evidence._tree_revision(resolver.Tree(root, tip), tip)
    for kind, extra, result in (
        ("admitted_head", {}, {"release": "v1.1.0", "commit": tip}),
        ("release_status", {"version": "v1.1.0", "tree_revision": tree_revision}, "ADMITTED"),
        ("admission_commit", {"version": "v1.1.0", "main": tip}, tip),
    ):
        key = evidence.live_key(root, tip, kind, extra)
        assert key is not None
        _seal_forged(key, result)

    _fresh_activation()
    result = verifier.resolve_admitted_head(root, tip)

    assert result == {"release": "v1.0.0", "commit": admitted}
    assert evidence.STATS["subject_reconstructions"] > 0


def _with_captured_evidence(root: Path) -> str:
    """Land v1.0.0's captured admission evidence, so the head it admits can be stored."""
    folder = root / "docs" / "semantic-foundation" / "admission-evidence"
    folder.mkdir()
    (folder / "v1.0.0.json").write_text("{}", encoding="utf-8")
    return commit(root, "captured evidence")


def _held_head_lock(root: Path, tip: str) -> int:
    held = evidence._hold_head_lock(root, tip)
    assert held is not None
    return held


def test_parallel_cold_verifiers_reconstruct_history_once(tmp_path: Path) -> None:
    """A mode starts one verifier per projection; a new authority head is resolved by one."""
    root, _tip, admitted = authority(tmp_path)
    resolver = root / SCRIPTS / "check_admission_closure.py"
    # Slow enough that every process misses the store before the first one has written it.
    resolver.write_text(
        resolver.read_text(encoding="utf-8").replace(
            'CALLS["release_status"] += 1',
            'CALLS["release_status"] += 1; import time; time.sleep(1)',
        ),
        encoding="utf-8",
    )
    tip = _with_captured_evidence(root)
    script = f"""
import importlib.util, json
from pathlib import Path
spec = importlib.util.spec_from_file_location("v", {str(SCRIPT)!r})
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
result = mod.resolve_admitted_head(Path({str(root)!r}), {tip!r})
print(json.dumps([result, mod._admission_evidence().STATS["subject_reconstructions"]]))
"""
    running = [
        subprocess.Popen([sys.executable, "-c", script], stdout=subprocess.PIPE, text=True)
        for _ in range(4)
    ]
    reports = [json.loads(process.communicate(timeout=60)[0]) for process in running]

    assert all(r == {"release": "v1.0.0", "commit": admitted} for r, _ in reports)
    assert sum(1 for _, reconstructed in reports if reconstructed) == 1


def test_a_first_verifier_that_leaves_nothing_does_not_decide_for_the_rest(tmp_path: Path) -> None:
    root, _tip, admitted = authority(tmp_path)
    tip = _with_captured_evidence(root)
    held = _held_head_lock(root, tip)
    release = threading.Timer(0.3, os.close, [held])
    release.start()
    try:
        result = verifier.resolve_admitted_head(root, tip)
    finally:
        release.join()

    assert result == {"release": "v1.0.0", "commit": admitted}
    assert evidence.STATS["subject_reconstructions"] > 0


def test_a_record_left_while_waiting_is_proved_live_like_any_other(tmp_path: Path) -> None:
    """The lock says when to look, not what to trust: a forged record is refused after a wait."""
    root, _tip, admitted = authority(tmp_path)
    tip = _with_captured_evidence(root)
    key = evidence.live_key(root, tip, "admitted_head", {})
    assert key is not None
    held = _held_head_lock(root, tip)

    def forge_then_release() -> None:
        _seal_forged(key, {"release": "v1.1.0", "commit": tip})
        os.close(held)

    forge = threading.Timer(0.3, forge_then_release)
    forge.start()
    try:
        result = verifier.resolve_admitted_head(root, tip)
    finally:
        forge.join()

    assert result == {"release": "v1.0.0", "commit": admitted}
    assert evidence.STATS["refused"] >= 1


def test_a_stuck_verifier_does_not_block_the_others(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _tip, admitted = authority(tmp_path)
    tip = _with_captured_evidence(root)
    monkeypatch.setattr(evidence, "HEAD_WAIT_S", 0.2)
    held = _held_head_lock(root, tip)
    try:
        result = verifier.resolve_admitted_head(root, tip)
    finally:
        os.close(held)
    assert result == {"release": "v1.0.0", "commit": admitted}


@pytest.mark.parametrize("case", ["evidence pending", "deep verify"])
def test_nobody_waits_for_a_head_that_cannot_be_shared(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    root, tip, admitted = authority(tmp_path)
    if case == "deep verify":
        tip = _with_captured_evidence(root)
    held = _held_head_lock(root, tip)
    if case == "deep verify":
        monkeypatch.setenv("L9_PROJECTION_DEEP_VERIFY", "1")

    class NoLock:
        """Any use of the lock is a wait: the test holds it."""

        def __getattr__(self, name: str) -> object:
            raise AssertionError("waited for a head that is never stored or never reused")

    monkeypatch.setattr(evidence, "fcntl", NoLock())
    try:
        result = verifier.resolve_admitted_head(root, tip)
    finally:
        os.close(held)
    assert result == {"release": "v1.0.0", "commit": admitted}
