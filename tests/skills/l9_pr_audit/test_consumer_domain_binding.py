"""The PR audit binds exactly the domains the admitted pr-audit@2 requires: all of them or none.

One domain's own verification is test_canonical_authority_binding.py. This file holds the set:
which domains, that one bad domain refuses them all, that a citation names one view, and that the
consumer binding itself is read from the authority.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
PACK = REPO / "skills/l9-pr-audit"
VERIFIER = PACK / "scripts/verify_canonical_authority.py"
BINDING = PACK / "integrations/CANONICAL_AUTHORITY_BINDING.yaml"
GENERATED = REPO / "generated/governance"
ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
DOMAINS = [
    "l9.projection/architecture@2",
    "l9.projection/contracts-conformance@3",
    "l9.projection/governance@2",
    "l9.projection/evidence-provenance@2",
    "l9.projection/capabilities-dependencies@2",
    "l9.projection/identity-attribution@1",
]


def _module(name: str = "verify_canonical_authority") -> ModuleType:
    scripts = str(PACK / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    spec = importlib.util.spec_from_file_location(f"_consumer_{name}", PACK / f"scripts/{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    previous, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def _verify(*args: str) -> dict:
    done = subprocess.run(
        [sys.executable, str(VERIFIER), *args], capture_output=True, text=True, env=ENV
    )
    return json.loads(done.stdout)


def _bundle_names() -> list[str]:
    module = _module()
    rows = module.domain_bindings(module.load_binding(BINDING))
    return [Path(doc["input"]["bundle"]["path"]).name for _, doc in rows]


@pytest.fixture
def bundles(tmp_path: Path) -> Path:
    """A writable copy of the six committed bundles."""
    root = tmp_path / "bundles"
    for name in _bundle_names():
        shutil.copytree(GENERATED / name, root / name)
    return root


def test_the_binding_names_the_six_domains_and_copies_no_digest() -> None:
    doc = yaml.safe_load(BINDING.read_text())
    assert [row["profile"] for row in doc["input"]["domains"]] == DOMAINS
    pins = doc["input"]["authority"]
    assert pins["consumer_binding_ref"] == "l9.domain-consumer-binding/pr-audit@2"
    assert "sha256:" not in BINDING.read_text()
    assert "decisions" not in doc["admission"]


def test_every_domain_is_judged_and_recorded_in_order() -> None:
    report = _verify("--mode", "candidate")
    assert report["status"] == "BUNDLE_VERIFIED", report
    record = report["canonical_authority_binding"]
    assert [r["projection_profile"]["ref"] for r in record["domains"]] == DOMAINS
    assert len({r["composition_digest"] for r in record["domains"]}) == len(DOMAINS)
    # Candidate mode never read the authority, so it names no admitted consumer binding.
    assert record["consumer_binding"] is None and record["authoritative"] is False


def test_admitted_mode_requires_an_authority_checkout() -> None:
    report = _verify()
    assert (report["status"], report["reason"]) == ("BLOCKED", "AUTHORITY_ROOT_REQUIRED")
    assert report["canonical_authority_binding"]["domains"] == []


@pytest.mark.parametrize("victim", range(len(DOMAINS)))
def test_one_bad_domain_refuses_all_and_is_named(bundles: Path, victim: int) -> None:
    root = bundles / _bundle_names()[victim]
    lock = json.loads((root / "bundle.lock.json").read_text())
    path = root / lock["components"][0]["path"]
    path.write_bytes(path.read_bytes() + b"\n")
    report = _verify("--mode", "candidate", "--bundle", str(bundles))
    assert (report["status"], report["reason"]) == ("REJECTED", "BUNDLE_BYTES_MISMATCH")
    assert report["detail"]["domain"] == DOMAINS[victim]
    verdicts = report["detail"]["domains"]
    assert [ref for ref, v in verdicts.items() if v["status"] == "REJECTED"] == [DOMAINS[victim]]
    record = report["canonical_authority_binding"]
    assert record["load_status"] == "NOT_LOADED" and record["domains"] == []


def test_an_absent_domain_blocks_all_without_fallback(bundles: Path) -> None:
    shutil.rmtree(bundles / _bundle_names()[2])
    report = _verify("--mode", "candidate", "--bundle", str(bundles))
    assert (report["status"], report["reason"]) == ("BLOCKED", "CANONICAL_AUTHORITY_BUNDLE_ABSENT")
    assert report["detail"]["domain"] == DOMAINS[2]
    assert report["canonical_authority_binding"]["domains"] == []


def _cite(target: str) -> dict:
    return _verify("--mode", "candidate", "--cite", target)["citation"]


def test_a_citation_names_one_view() -> None:
    only = _cite("vocabulary:/terms/authority")
    assert only["domain"] == "l9.projection/contracts-conformance@3" and only["value"]
    ambiguous = _cite("invariants:/invariants/0")
    assert ambiguous["refused"] == "CITATION_DOMAIN_AMBIGUOUS"
    assert ambiguous["domains"] == DOMAINS and "value" not in ambiguous
    named = _cite("l9.projection/governance@2#invariants:/invariants/0")
    assert named["domain"] == "l9.projection/governance@2" and named["value"]["id"]
    # A class another domain carries is not borrowed.
    borrowed = _cite("l9.projection/governance@2#vocabulary:/terms/authority")
    assert borrowed["refused"] == "CITATION_SOURCE_CLASS_UNKNOWN"
    assert _cite("nonexistent:/x")["refused"] == "CITATION_SOURCE_CLASS_UNKNOWN"


def test_the_named_file_must_bind_the_named_domain() -> None:
    module = _module()
    doc = module.load_binding(BINDING)
    doc["input"]["domains"][0]["binding"] = doc["input"]["domains"][2]["binding"]
    with pytest.raises(module.Outcome) as caught:
        module.domain_bindings(doc)
    assert caught.value.reason == "DOMAIN_BINDING_MISMATCH"
    doc = module.load_binding(BINDING)
    doc["input"]["domains"].append(doc["input"]["domains"][0])
    with pytest.raises(module.Outcome) as caught:
        module.domain_bindings(doc)
    assert caught.value.reason == "DUPLICATE_DOMAIN"


# --- the consumer binding, read from the authority ---------------------------------------------


def _git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@invalid", *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _entry() -> dict:
    return {
        "id": "l9.domain-consumer-binding/pr-audit@2",
        "consumer": {"kind": "skill", "identity": "l9-pr-audit"},
        "requires": list(DOMAINS),
        "conditional": [],
        "authority": {
            "binding_grants_permissions": False,
            "action_authority": "externally_resolved",
        },
        "unresolved": [],
    }


def _authority(root: Path, entries: list[dict]) -> str:
    (root / "semantics").mkdir(parents=True)
    refs = {r for e in entries for r in e["requires"]} | set(DOMAINS)
    (root / "semantics/projection_profiles.yaml").write_text(
        yaml.safe_dump(
            {"projection_profiles": [{"id": r, "class": "domain"} for r in sorted(refs)]}
        )
    )
    (root / "semantics/domain_consumer_bindings.yaml").write_text(
        yaml.safe_dump({"consumer_kinds": {"skill": {}}, "bindings": entries})
    )
    _git(root, "init", "-q", "-b", "main")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "authority")
    return _git(root, "rev-parse", "HEAD")


def test_the_admitted_consumer_binding_is_returned_with_its_digest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = _module()
    monkeypatch.setattr(module.core, "resolve_admitted_head", lambda *_: None)
    tip = _authority(tmp_path / "a", [_entry()])
    found = module.verify_consumer_binding(tmp_path / "a", tip, module.load_binding(BINDING))
    assert found == {
        "ref": "l9.domain-consumer-binding/pr-audit@2",
        "digest": module.content_digest(_entry()),
        "revision": tip,
    }


@pytest.mark.parametrize(
    ("change", "status", "reason"),
    [
        (
            lambda e: e.update(requires=DOMAINS[:-1]),
            "REJECTED",
            "CONSUMER_BINDING_DOMAINS_MISMATCH",
        ),
        (
            lambda e: e.update(requires=[*DOMAINS, "l9.projection/signals@1"]),
            "REJECTED",
            "CONSUMER_BINDING_DOMAINS_MISMATCH",
        ),
        (
            lambda e: e.update(requires=DOMAINS[::-1]),
            "REJECTED",
            "CONSUMER_BINDING_DOMAINS_MISMATCH",
        ),
        (
            lambda e: e.update(unresolved=[{"coordinate": "x", "blocks": "consumer_migration"}]),
            "BLOCKED",
            "CONSUMER_BINDING_UNRESOLVED",
        ),
        (
            lambda e: e["consumer"].update(identity="l9-other"),
            "REJECTED",
            "CONSUMER_IDENTITY_MISMATCH",
        ),
        (
            lambda e: e.update(id="l9.domain-consumer-binding/pr-audit@1"),
            "BLOCKED",
            "CONSUMER_BINDING_NOT_ADMITTED",
        ),
        (
            lambda e: e["authority"].update(binding_grants_permissions=True),
            "BLOCKED",
            "BINDING_RULE_VIOLATED",
        ),
    ],
)
def test_any_other_consumer_binding_refuses_the_input(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    change,  # noqa: ANN001
    status: str,
    reason: str,
) -> None:
    module = _module()
    monkeypatch.setattr(module.core, "resolve_admitted_head", lambda *_: None)
    entry = _entry()
    change(entry)
    tip = _authority(tmp_path / "a", [entry])
    with pytest.raises(module.Outcome) as caught:
        module.verify_consumer_binding(tmp_path / "a", tip, module.load_binding(BINDING))
    assert (caught.value.status, caught.value.reason) == (status, reason)


def test_a_candidate_on_main_is_not_the_admitted_binding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The record merged to main as a candidate; the newest admitted release predates it."""
    module = _module()
    root = tmp_path / "a"
    admitted = _authority(root, [])
    (root / "semantics/domain_consumer_bindings.yaml").write_text(
        yaml.safe_dump({"consumer_kinds": {"skill": {}}, "bindings": [_entry()]})
    )
    _git(root, "commit", "-q", "-am", "candidate")
    tip = _git(root, "rev-parse", "HEAD")
    head = {"release": "v1.0.0", "commit": admitted}
    monkeypatch.setattr(module.core, "resolve_admitted_head", lambda *_: head)
    monkeypatch.setattr(module.core, "currency_basis", lambda *_: admitted)
    with pytest.raises(module.Outcome) as caught:
        module.verify_consumer_binding(root, tip, module.load_binding(BINDING))
    assert caught.value.reason == "CONSUMER_BINDING_NOT_ADMITTED"


# --- nothing the predecessor could cite is lost ------------------------------------------------


def _records(payload: object, prefix: tuple = ()) -> set[tuple]:
    """Every record of a projected namespace: a mapping key, or a list item by its id."""
    if isinstance(payload, dict):
        return {(*prefix, k) for k in payload} | {
            r for k, v in payload.items() for r in _records(v, (*prefix, k))
        }
    if isinstance(payload, list) and all(isinstance(x, dict) and "id" in x for x in payload):
        return {(*prefix, x["id"]) for x in payload}
    return set()


def _views() -> list[dict]:
    names = _bundle_names()
    return [json.loads((GENERATED / n / "composed.json").read_text())["payload"] for n in names]


#: Every record the retired l9.projection/pr-audit@1 bundle composed, to depth two (what its
#: selectors named: a section, term or record), read from that bundle before it was deleted.
PREDECESSOR = json.loads(
    (Path(__file__).parent / "fixtures/pr_audit_v1_records.json").read_text(encoding="utf-8")
)["records"]


def test_every_record_of_the_predecessor_is_in_a_bound_domain() -> None:
    views = _views()
    assert sum(len(records) for records in PREDECESSOR.values()) == 198
    for source_class, records in PREDECESSOR.items():
        have = set().union(*(_records(v.get(source_class)) for v in views))
        owed = {tuple(r) for r in records}
        assert owed <= have, (source_class, sorted(owed - have))


def test_the_owed_invariants_are_the_union_each_once() -> None:
    builder = _module("build_audit_bundle")
    views = {str(i): {"payload": v} for i, v in enumerate(_views())}
    owed = builder.canonical_invariant_ids(views)
    union = {x["id"] for v in _views() for x in v["invariants"]["invariants"]}
    assert set(owed) == union and len(owed) == len(union)
    owed_before = {r[1] for r in PREDECESSOR["invariants"] if len(r) == 2}
    assert owed_before and owed_before <= union
