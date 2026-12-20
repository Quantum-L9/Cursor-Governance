"""GAR's architecture-intelligence consumer path: verify, record provenance, refuse closed."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dotgithub_read_secret import assert_only_dotgithub_read_secret  # noqa: E402

REPO = Path(__file__).resolve().parents[3]
PACK = REPO / "skills/l9-global-architect"
VERIFIER = PACK / "scripts/verify_architecture_intelligence.py"
BINDING = PACK / "integrations/ARCHITECTURE_INTELLIGENCE_BINDING.yaml"
BUNDLE = REPO / "generated/governance/architecture_intelligence"
PRODUCER = REPO / "tools/authority/produce_projection_bundle.py"
PROFILE_ARGS = ["--profile", "l9.projection/architecture-intelligence@1"]
RUN_STATE = PACK / "runtime/RUN_STATE.yaml"
OBSERVER = "l9.projection/gar-architecture-observer@1"
ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}


def _digest(value: object) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return "sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _verify(*args: str) -> tuple[int, dict]:
    completed = subprocess.run(
        [sys.executable, str(VERIFIER), *args], capture_output=True, text=True, env=ENV
    )
    return completed.returncode, json.loads(completed.stdout)


def _git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@invalid", *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


class Bundle:
    """A writable copy of the committed bundle whose lock follows every rewrite."""

    def __init__(self, root: Path) -> None:
        self.root = root
        shutil.copytree(BUNDLE, root)

    def lock(self) -> dict:
        return json.loads((self.root / "bundle.lock.json").read_text())

    def save_lock(self, lock: dict) -> None:
        (self.root / "bundle.lock.json").write_text(json.dumps(lock, indent=2, sort_keys=True))

    def read(self, rel: str) -> dict:
        return json.loads((self.root / rel).read_text())

    def write(self, rel: str, document: dict) -> None:
        """Write *document* and refresh the lock's byte digest for it (a coherent forgery)."""
        raw = json.dumps(document, indent=2, sort_keys=True).encode()
        (self.root / rel).write_bytes(raw)
        lock = self.lock()
        sha = "sha256:" + hashlib.sha256(raw).hexdigest()
        for entry in [*lock["components"], lock["composed"]]:
            if entry["path"] == rel:
                entry["sha256"] = sha
        self.save_lock(lock)

    def verify(self, *args: str) -> tuple[int, dict]:
        return _verify("--bundle", str(self.root), *args)


@pytest.fixture
def bundle(tmp_path: Path) -> Bundle:
    return Bundle(tmp_path / "bundle")


def _refused(result: tuple[int, dict], status: str, reason: str) -> dict:
    code, report = result
    assert (code, report["status"], report["reason"]) == (
        {"REJECTED": 1, "BLOCKED": 3, "STALE": 4, "BUNDLE_VERIFIED": 5}[status],
        status,
        reason,
    ), report
    state = report["architecture_intelligence"]
    assert state["load_status"] == "NOT_LOADED" and state["fallback_used"] is False
    return report


def test_admitted_mode_requires_an_authority_checkout() -> None:
    # No authority checkout, no admission: the old "BOUND, currentness NOT_CHECKED" is gone.
    _refused(_verify(), "BLOCKED", "AUTHORITY_ROOT_REQUIRED")


def test_committed_bundle_verifies_as_a_non_authoritative_candidate() -> None:
    code, report = _verify("--mode", "candidate")
    assert code == 5 and report["status"] == "BUNDLE_VERIFIED", report
    assert report["authority_status"] == "NOT_EVALUATED"
    state = report["architecture_intelligence"]
    assert state["authoritative"] is False and state["load_status"] == "LOADED_AS_CANDIDATE"
    assert state["production_attested_by_verifier"] is False
    limitation = state["assurance_limitations"][0]
    assert limitation["forbidden_category"] == "unrelated_domain_payloads"
    assert limitation["independent_restrictive_power"] is False
    pins = yaml.safe_load(BINDING.read_text())["input"]["authority"]
    lock = json.loads((BUNDLE / "bundle.lock.json").read_text())
    assert state["projection_profile"] == {
        "ref": pins["projection_profile_ref"],
        "digest": pins["projection_profile_digest"],
    }
    assert state["composition_digest"] == lock["composed"]["composition_digest"]
    assert sorted(state["component_digests"]) == sorted(pins["expected_source_classes"])
    assert state["authority_revision"] == lock["authority"]["revision"]
    assert state["fallback_used"] is False
    composed = json.loads((BUNDLE / "composed.json").read_text())
    # The composer records the profile's declared source order in the ordered `components`
    # list, which the binding's expected_source_classes must equal exactly. The `payload` object
    # is canonical JSON (the pinned compiler writes it with sorted keys), so its key ORDER carries
    # no meaning; its key SET must still be exactly the declared sources.
    assert [c["source_class"] for c in composed["components"]] == pins["expected_source_classes"]
    assert sorted(composed["payload"]) == sorted(pins["expected_source_classes"])


def test_absent_bundle_blocks_without_fallback(tmp_path: Path) -> None:
    report = _refused(
        _verify("--bundle", str(tmp_path / "absent")),
        "BLOCKED",
        "ARCHITECTURE_INTELLIGENCE_BUNDLE_ABSENT",
    )
    assert report["architecture_intelligence"]["status"] == "UNAVAILABLE"


def test_observer_projection_is_never_accepted(bundle: Bundle) -> None:
    lock = bundle.lock()
    lock["projection_profile"]["ref"] = OBSERVER
    bundle.save_lock(lock)
    _refused(bundle.verify(), "REJECTED", "PROJECTION_PROFILE_MISMATCH")


def test_wrong_envelope_schema_is_rejected(bundle: Bundle) -> None:
    composed = bundle.read("composed.json")
    composed["schema"] = "l9.composed-projection/v0"
    composed["composition_digest"] = _digest(
        {k: v for k, v in composed.items() if k != "composition_digest"}
    )
    bundle.write("composed.json", composed)
    _refused(bundle.verify(), "REJECTED", "WRONG_ENVELOPE_SCHEMA")


def test_wrong_payload_schema_is_rejected(bundle: Bundle) -> None:
    rel = bundle.lock()["composed"]["receipt"]
    receipt = bundle.read(rel)
    receipt["verification_basis"]["criteria"]["payload_schema"]["schema"] = (
        "l9.composed-projection.consumer-view/v1"
    )
    receipt["receipt_digest"] = _digest({k: v for k, v in receipt.items() if k != "receipt_digest"})
    bundle.write(rel, receipt)
    report = _refused(bundle.verify(), "REJECTED", "RECEIPT_PAYLOAD_SCHEMA_MISMATCH")
    assert report["detail"]["source_class"] == "composed"
    assert report["detail"]["expected"] == "l9.composed-projection.architecture-intelligence/v1"


def test_missing_component_is_rejected(bundle: Bundle) -> None:
    lock = bundle.lock()
    lock["components"].pop(3)
    bundle.save_lock(lock)
    _refused(bundle.verify(), "REJECTED", "MISSING_COMPONENT")


def test_duplicate_source_is_rejected(bundle: Bundle) -> None:
    lock = bundle.lock()
    lock["components"].append(dict(lock["components"][0]))
    bundle.save_lock(lock)
    _refused(bundle.verify(), "REJECTED", "DUPLICATE_SOURCE")


def test_namespace_diverging_from_its_component_is_rejected(bundle: Bundle) -> None:
    composed = bundle.read("composed.json")
    composed["payload"]["invariants"]["invariants"][0]["statement"] = "rewritten"
    composed["composition_digest"] = _digest(
        {k: v for k, v in composed.items() if k != "composition_digest"}
    )
    bundle.write("composed.json", composed)
    lock = bundle.lock()
    lock["composed"]["composition_digest"] = composed["composition_digest"]
    bundle.save_lock(lock)
    _refused(bundle.verify(), "REJECTED", "NAMESPACE_PAYLOAD_DIVERGENCE")


def test_unlocked_byte_change_is_rejected(bundle: Bundle) -> None:
    path = bundle.root / bundle.lock()["components"][0]["path"]
    path.write_bytes(path.read_bytes() + b"\n")
    _refused(bundle.verify(), "REJECTED", "BUNDLE_BYTES_MISMATCH")


def test_receipt_that_is_not_pass_is_rejected(bundle: Bundle) -> None:
    rel = bundle.lock()["components"][0]["receipt"]
    receipt = bundle.read(rel)
    receipt["result"] = "unknown"
    receipt["receipt_digest"] = _digest({k: v for k, v in receipt.items() if k != "receipt_digest"})
    bundle.write(rel, receipt)
    # The shared verifier's reason (Coding Agent's established code) names the failed claim.
    report = _refused(bundle.verify(), "REJECTED", "RECEIPT_NOT_A_PASSING_PROJECTION")
    assert (report["detail"]["result"], report["detail"]["operation"]) == ("unknown", "projection")


@pytest.mark.parametrize("operation", ["derivation", "composition"])
def test_receipt_for_another_operation_is_rejected(bundle: Bundle, operation: str) -> None:
    rel = bundle.lock()["components"][0]["receipt"]
    receipt = bundle.read(rel)
    receipt["operation"] = operation
    receipt["receipt_digest"] = _digest({k: v for k, v in receipt.items() if k != "receipt_digest"})
    bundle.write(rel, receipt)
    report = _refused(bundle.verify(), "REJECTED", "RECEIPT_NOT_A_PASSING_PROJECTION")
    assert (report["detail"]["operation"], report["detail"]["result"]) == (operation, "pass")


def test_composed_receipt_must_claim_a_composition(bundle: Bundle) -> None:
    rel = bundle.lock()["composed"]["receipt"]
    receipt = bundle.read(rel)
    receipt["operation"] = "projection"
    receipt["receipt_digest"] = _digest({k: v for k, v in receipt.items() if k != "receipt_digest"})
    bundle.write(rel, receipt)
    report = _refused(bundle.verify(), "REJECTED", "RECEIPT_NOT_A_PASSING_COMPOSITION")
    assert report["detail"]["operation"] == "projection"


def test_receipt_input_not_bound_to_the_source_is_rejected(bundle: Bundle) -> None:
    # Strengthened by the shared verifier: a receipt must list the exact source it projected.
    rel = bundle.lock()["components"][0]["receipt"]
    receipt = bundle.read(rel)
    receipt["inputs"][0]["digest"] = "sha256:" + "0" * 64
    receipt["receipt_digest"] = _digest({k: v for k, v in receipt.items() if k != "receipt_digest"})
    bundle.write(rel, receipt)
    _refused(bundle.verify(), "REJECTED", "RECEIPT_INPUT_NOT_BOUND")


def test_artifact_producer_must_be_the_receipt_producer(bundle: Bundle) -> None:
    entry = bundle.lock()["components"][0]
    artifact = bundle.read(entry["path"])
    artifact["generated_by"] = {"compiler": "l9-semantic-compiler", "version": "9.9.9"}
    artifact["projection_digest"] = _digest(
        {k: v for k, v in artifact.items() if k != "projection_digest"}
    )
    bundle.write(entry["path"], artifact)
    lock = bundle.lock()
    lock["components"][0]["projection_digest"] = artifact["projection_digest"]
    bundle.save_lock(lock)
    receipt = bundle.read(entry["receipt"])
    receipt["output"]["digest"] = artifact["projection_digest"]
    receipt["receipt_digest"] = _digest({k: v for k, v in receipt.items() if k != "receipt_digest"})
    bundle.write(entry["receipt"], receipt)
    _refused(bundle.verify(), "REJECTED", "ARTIFACT_PRODUCER_MISMATCH")


def test_lock_producer_other_than_the_bound_producer_is_rejected(bundle: Bundle) -> None:
    lock = bundle.lock()
    lock["producer"]["compiler"] = "some-other-compiler"
    bundle.save_lock(lock)
    _refused(bundle.verify(), "REJECTED", "LOCK_PRODUCER_NOT_ASSIGNED_PROJECTION_ROLE")


def test_bundle_from_another_authority_revision_is_stale(tmp_path: Path) -> None:
    authority = tmp_path / "authority"
    authority.mkdir()
    _git(authority, "init", "-q")
    _git(authority, "commit", "-q", "--allow-empty", "-m", "newer authority")
    head = _git(authority, "rev-parse", "HEAD")
    _refused(
        _verify(
            "--mode", "candidate", "--authority-root", str(authority), "--expect-revision", head
        ),
        "STALE",
        "AUTHORITY_REVISION_MISMATCH",
    )


def _module():
    spec = importlib.util.spec_from_file_location("verify_ai", VERIFIER)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    # The pack forbids residue directories (validate_runtime_alignment.py), so the in-process
    # import must not leave scripts/__pycache__ behind.
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def test_changed_source_bytes_are_stale(tmp_path: Path) -> None:
    module = _module()
    lock = json.loads((BUNDLE / "bundle.lock.json").read_text())
    component = lock["components"][0]
    authority = tmp_path / "authority"
    (authority / "semantics").mkdir(parents=True)
    (authority / "semantics/canonical_sources.yaml").write_text(
        yaml.safe_dump({"sources": [{"id": component["source_ref"], "path": "semantics/x.yaml"}]})
    )
    (authority / "semantics/x.yaml").write_text("changed: true\n")
    _git(authority, "init", "-q")
    _git(authority, "add", "-A")
    _git(authority, "commit", "-q", "-m", "changed source")
    head = _git(authority, "rev-parse", "HEAD")
    lock["authority"]["revision"] = head
    lock["components"] = [component]
    binding = yaml.safe_load(BINDING.read_text())
    with pytest.raises(module.Outcome) as caught:
        module.verify_currentness(authority, head, lock, binding)
    assert (caught.value.status, caught.value.reason) == ("STALE", "SOURCE_DIGEST_NOT_CURRENT")


STUB = textwrap.dedent(
    """
    import json, shutil, sys, yaml
    from pathlib import Path
    bundle = Path(sys.argv[1]); command = sys.argv[2]
    lock = json.loads((bundle / "bundle.lock.json").read_text())
    if command == "projection-coordinates":
        print(yaml.safe_dump({"projection_profile": lock["projection_profile"],
              "sources": [{"ref": c["source_ref"], "digest": c["source_digest"]}
                          for c in lock["components"]]}))
    else:
        request = yaml.safe_load(Path(sys.argv[3]).read_text())
        out = Path(request["output_root"]); out.mkdir(parents=True, exist_ok=True)
        entries = ([(c["path"], c["receipt"]) for c in lock["components"]]
                   if command == "project" else [("composed.json", lock["composed"]["receipt"])])
        artifacts = []
        for path, receipt in entries:
            target = out / Path(path).name; shutil.copyfile(bundle / path, target)
            rtarget = out / ("r-" + Path(receipt).name); shutil.copyfile(bundle / receipt, rtarget)
            artifacts.append({"path": str(target), "receipt_path": str(rtarget)})
        print(yaml.safe_dump({"result": "pass", "artifacts": artifacts}))
    """
)


def _coherent_forgery(
    bundle: Bundle, source_class: str = "invariants", *, bind_composed_inputs: bool = True
) -> str:
    """Rewrite one canonical fact and recompute every digest a hash-only check can see.

    The projection payload, its projection digest, its receipt (output digest and receipt
    digest), the composed namespace, the composed component list, the composition digest, the
    composed receipt (including its input binding) and every lock hash are all made mutually
    consistent. Source digests are
    untouched, so currentness against the authority checkout still holds. Returns the forged
    statement."""
    forged = "FORGED: this invariant was never admitted"
    lock = bundle.lock()
    entry = next(c for c in lock["components"] if c["source_class"] == source_class)
    artifact = bundle.read(entry["path"])
    artifact["payload"][source_class][0]["statement"] = forged
    artifact["projection_digest"] = _digest(
        {k: v for k, v in artifact.items() if k != "projection_digest"}
    )
    bundle.write(entry["path"], artifact)
    receipt = bundle.read(entry["receipt"])
    receipt["output"]["digest"] = artifact["projection_digest"]
    receipt["receipt_digest"] = _digest({k: v for k, v in receipt.items() if k != "receipt_digest"})
    (bundle.root / entry["receipt"]).write_text(json.dumps(receipt, indent=2, sort_keys=True))
    composed = bundle.read("composed.json")
    composed["payload"][source_class] = artifact["payload"]
    for component in composed["components"]:
        if component["source_class"] == source_class:
            component["projection_digest"] = artifact["projection_digest"]
    composed["composition_digest"] = _digest(
        {k: v for k, v in composed.items() if k != "composition_digest"}
    )
    bundle.write("composed.json", composed)
    composed_receipt = bundle.read(lock["composed"]["receipt"])
    composed_receipt["output"]["digest"] = composed["composition_digest"]
    if bind_composed_inputs:
        subject = f"{artifact['projection_profile_ref']}#{artifact['source_ref']}"
        for item in composed_receipt["inputs"]:
            if item["ref"] == subject:
                item["digest"] = artifact["projection_digest"]
    composed_receipt["receipt_digest"] = _digest(
        {k: v for k, v in composed_receipt.items() if k != "receipt_digest"}
    )
    (bundle.root / lock["composed"]["receipt"]).write_text(
        json.dumps(composed_receipt, indent=2, sort_keys=True)
    )
    lock = bundle.lock()
    for component in lock["components"]:
        if component["source_class"] == source_class:
            component["projection_digest"] = artifact["projection_digest"]
    lock["composed"]["composition_digest"] = composed["composition_digest"]
    bundle.save_lock(lock)
    return forged


def test_forgery_leaving_the_composition_inputs_unbound_is_rejected(bundle: Bundle) -> None:
    # Regression: the GAR-only verifier never read the composition receipt's inputs, so a
    # forgery that left them naming the original projection digest verified. The shared
    # receipt check binds every component projection the composition claims to consume.
    _coherent_forgery(bundle, bind_composed_inputs=False)
    report = _refused(bundle.verify("--mode", "candidate"), "REJECTED", "RECEIPT_INPUT_NOT_BOUND")
    assert report["detail"]["source_class"] == "composed"


def _fixture_authority(tmp_path: Path) -> tuple[Path, str]:
    authority = tmp_path / "authority"
    (authority / "semantics").mkdir(parents=True)
    # The driver re-derives the composition pin and the profile's source classes from the
    # authority checkout's commit objects; the fixture authority declares both, derived from
    # the committed lock, so the regenerated pin and class order are checked by the driver.
    lock = json.loads((BUNDLE / "bundle.lock.json").read_text())
    (authority / "semantics/composition_profiles.yaml").write_text(
        yaml.safe_dump({"profiles": [{"id": "l9.compose/architecture-intelligence@1"}]})
    )
    (authority / "semantics/projection_profiles.yaml").write_text(
        yaml.safe_dump(
            {
                "source_classes": {
                    c["source_class"]: {"canonical_artifact": f"{c['source_class']}.yaml"}
                    for c in lock["components"]
                },
                "projection_profiles": [
                    {
                        "id": lock["projection_profile"]["ref"],
                        "sources": {c["source_class"]: {} for c in lock["components"]},
                    }
                ],
            },
            sort_keys=False,
        )
    )
    (authority / "semantics/canonical_sources.yaml").write_text(
        yaml.safe_dump(
            {
                "sources": [
                    {"id": c["source_ref"], "path": f"semantics/{c['source_class']}.yaml"}
                    for c in lock["components"]
                ]
            }
        )
    )
    _git(authority, "init", "-q")
    _git(authority, "add", "-A")
    _git(authority, "commit", "-q", "-m", "fixture authority")
    return authority, _git(authority, "rev-parse", "HEAD")


def _replay(tmp_path: Path, committed: Path) -> subprocess.CompletedProcess[str]:
    """The canonical-producer replay gate: regenerate with the producer and byte-compare.

    The stub stands in for the pinned compiler: it emits the canonical artifacts (the bytes
    the real compiler produced, kept in the repository's committed bundle), not whatever the
    candidate bundle under test contains."""
    authority, head = _fixture_authority(tmp_path)
    stub = tmp_path / "stub_compiler.py"
    stub.write_text(STUB)
    lock = json.loads((BUNDLE / "bundle.lock.json").read_text())
    return subprocess.run(
        [
            sys.executable,
            str(PRODUCER),
            *PROFILE_ARGS,
            "--authority-root",
            str(authority),
            "--authority-revision",
            head,
            "--compiler-revision",
            lock["producer"]["revision"],
            "--compiler",
            f"{sys.executable} {stub} {BUNDLE}",
            "--output",
            str(committed),
            "--check",
        ],
        env=ENV,
        capture_output=True,
        text=True,
    )


def test_coherent_forgery_passes_hash_checks_but_fails_producer_replay(
    tmp_path: Path, bundle: Bundle
) -> None:
    forged = _coherent_forgery(bundle)
    # Every digest is self-consistent, so the structural verifier cannot tell: that is the
    # boundary AIB-006 states. Hash checks prove integrity, never production.
    code, report = bundle.verify("--mode", "candidate")
    assert code == 5 and report["bundle_status"] == "BUNDLE_VERIFIED", report
    assert forged in (bundle.root / "composed.json").read_text()
    # The canonical-producer replay regenerates from the canonical compiler output and refuses.
    replay = _replay(tmp_path / "replay", bundle.root)
    clean = _replay(tmp_path / "clean", BUNDLE)
    lock = bundle.lock()
    entry = next(c for c in lock["components"] if c["source_class"] == "invariants")
    # Control: the untampered committed bundle drifts only in bundle.lock.json, because the
    # fixture authority's revision is not the one the committed lock names.
    assert clean.returncode == 1 and _drift(clean) == {"bundle.lock.json"}, clean.stderr
    # The forgery drifts additionally in every rewritten artifact: the replay refuses it.
    assert replay.returncode == 1, replay.stderr
    assert _drift(replay) == {
        "bundle.lock.json",
        "composed.json",
        entry["path"],
        entry["receipt"],
        lock["composed"]["receipt"],
    }, replay.stderr


def _drift(completed: subprocess.CompletedProcess[str]) -> set[str]:
    lines = completed.stderr.splitlines()
    assert lines and lines[0] == (
        "stale projection bundle l9.projection/architecture-intelligence@1:"
    ), completed.stderr
    return {line.strip() for line in lines[1:] if line.strip()}


def test_producer_check_detects_drift(tmp_path: Path) -> None:
    lock = json.loads((BUNDLE / "bundle.lock.json").read_text())
    authority, head = _fixture_authority(tmp_path)
    stub = tmp_path / "stub_compiler.py"
    stub.write_text(STUB)
    compiler = f"{sys.executable} {stub} {BUNDLE}"
    out = tmp_path / "produced"
    args = [
        sys.executable,
        str(PRODUCER),
        *PROFILE_ARGS,
        "--authority-root",
        str(authority),
        "--authority-revision",
        head,
        "--compiler-revision",
        lock["producer"]["revision"],
        "--compiler",
        compiler,
        "--output",
        str(out),
    ]
    assert subprocess.run(args, env=ENV, capture_output=True).returncode == 0
    produced = json.loads((out / "bundle.lock.json").read_text())
    assert [c["sha256"] for c in produced["components"]] == [
        c["sha256"] for c in lock["components"]
    ]
    assert subprocess.run([*args, "--check"], env=ENV, capture_output=True).returncode == 0
    victim = out / produced["components"][0]["path"]
    victim.write_bytes(victim.read_bytes() + b" ")
    drift = subprocess.run([*args, "--check"], env=ENV, capture_output=True, text=True)
    assert drift.returncode == 1 and produced["components"][0]["path"] in drift.stderr


# --- Authority separation (audit F1) and source-set closure (audit F3) -----------------------


# --- G29: an authority_ref must resolve to a recorded, accepted owner admission ---------------
# Rule (Quantum-L9/.github docs/adr/ADR-033-domain-projection-architecture-v1.md:3):
#  R1 authority_ref names exactly one `Quantum-L9/.github ADR-<NNN>`
#     else ADMISSION_AUTHORITY_UNRESOLVED
#  R2 exactly one docs/adr/ADR-<NNN>-*.md exists at admitted_revision
#     else ADMISSION_AUTHORITY_RECORD_ABSENT
#  R3 its `**Status:**` line starts with Accepted and contains "admitted"
#     else ADMISSION_AUTHORITY_NOT_ACCEPTED
#  R4 every session id cited as the admission session (text before "bound for") appears in
#     that Status line, else ADMISSION_AUTHORITY_MISMATCH
# Every refusal is status NOT_ADMITTED. Exactly the records in _GRANDFATHERED_ADMISSIONS
# (verify_canonical_binding.py, shrink-only) are exempt, matched on candidate_ref AND digest.

CORE = REPO / "skills/l9-coding-agent/scripts/verify_canonical_binding.py"
ADMISSION_SESSION = "session_017xwbxxt7rGKHw3NhwSXSP4"
BINDING_SESSION = "session_017xwbxw3RduoWFP29VkobHR"
ADR_033_STATUS = (
    "**Status:** Accepted for semantic-foundation v3.36.0. The repository owner admitted "
    "v3.36.0 on 2026-11-11 by an explicit instruction in a governed Claude Code session "
    f"(`{ADMISSION_SESSION}`)."
)
ADR_043_STATUS = (
    "**Status:** Candidate for semantic-foundation v3.46.0. Drafted on 2026-12-01; admission of "
    "v3.46.0 is the acceptance gate; this record does not admit itself."
)
ADR_033_REF = (
    "Quantum-L9/.github ADR-033, admitted by the repository owner on 2026-11-11 in governed "
    f"session {ADMISSION_SESSION} (Quantum-L9/.github#239, Semantic Foundation v3.36.0); bound "
    "for architect mode by the owner's instruction of 2026-11-12 in governed session "
    f"{BINDING_SESSION}."
)
#: The eight live records exempted at 0bcad36. Shrink-only: an entry may be removed, never added
#: or changed (candidate_ref, candidate_digest, binding file).
FROZEN_GRANDFATHERED = {
    (
        "l9.projection/coding-agent-execution@1",
        "sha256:27941a4987ec3861f4e312d991d8016e0769dafa5a5ed6026947c8dfdccc6346",
        "governance/authority-bindings/coding-agent-execution.yaml",
    ),
    (
        "l9.projection/cursor-governance-operating-plane@2",
        "sha256:eeb6ccea032035aaf48436abf8e76b6adeeac2f4c281dba9fbf549ab4aa387c8",
        "governance/authority-bindings/operating-plane-v2.yaml",
    ),
    (
        "l9.projection/architecture-intelligence@1",
        "sha256:f4dfd0599742efb66de16d545a2c903a32fd3318d307c419ef51e89933fafec4",
        "skills/l9-global-architect/integrations/ARCHITECTURE_INTELLIGENCE_BINDING.yaml",
    ),
    (
        "l9.compose/architecture-intelligence@1",
        "sha256:7b40fe358e3f1496a19389742874de622040fe124cb5139b8343680108df09c1",
        "skills/l9-global-architect/integrations/ARCHITECTURE_INTELLIGENCE_BINDING.yaml",
    ),
    (
        "l9.projection/pr-audit@1",
        "sha256:f38e47275f08cfe0d14af80d470a7e90af645d9e4612860062c16cbc57812941",
        "skills/l9-pr-audit/integrations/CANONICAL_AUTHORITY_BINDING.yaml",
    ),
    (
        "l9.compose/pr-audit@1",
        "sha256:b5807ebc8cc2d4ddd918a42f527738fe16aff4eda9cfb1d46998a2a50297bb90",
        "skills/l9-pr-audit/integrations/CANONICAL_AUTHORITY_BINDING.yaml",
    ),
    (
        "l9.projection/strategic-planning-context@2",
        "sha256:2940f0e2ae41676d262365c594b901f4e1de27be5249affbae9480f48633e173",
        "governance/projection-bindings/strategic-planning-context.yaml",
    ),
    (
        "l9.compose/strategic-planning-context@2",
        "sha256:933c3c33724ddeacd97bd7abe1c2a5444b4635a4656cd91c0901cf6cf430cf43",
        "governance/projection-bindings/strategic-planning-context.yaml",
    ),
}


def _core():
    spec = importlib.util.spec_from_file_location("verify_canonical_binding_g29", CORE)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


# ADR-0056: the verifier loads .github's selector evaluator from the authority itself, so every
# fixture authority carries the byte-identical copy (fixtures/selector_evaluator/SOURCE.json).
SELECTOR_EVALUATOR = (
    Path(__file__).resolve().parents[3]
    / "skills/l9-coding-agent/tests/fixtures/selector_evaluator/check_admission_closure.py.fixture"
)


def install_selector_evaluator(root: Path) -> None:
    dest = root / ".claude/skills/l9-projection-admission/scripts/check_admission_closure.py"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(SELECTOR_EVALUATOR.read_bytes())


class Authority:
    """A real git authority with canonical_sources, one source per class, and both profiles."""

    PROFILE = "l9.projection/architecture-intelligence@1"
    COMPOSITION = "l9.compose/architecture-intelligence@1"

    def __init__(self, root: Path, classes: tuple[str, ...] = ("alpha", "beta")) -> None:
        self.root = root
        (root / "semantics").mkdir(parents=True)
        _git(root, "init", "-q", "-b", "trunk")
        self.write_sources(classes)
        install_selector_evaluator(root)
        adr = root / "docs/adr"
        adr.mkdir(parents=True)
        (adr / "ADR-033-domain-projection-architecture-v1.md").write_text(
            f"# ADR-033 — Domain Projection Architecture v1\n\n{ADR_033_STATUS}\n\n## Subject\n"
        )
        (adr / "ADR-043-independent-audit-and-auditor-execution-projection.md").write_text(
            f"# ADR-043 — Independent audit\n\n{ADR_043_STATUS}\n\n## Subject\n"
        )
        self.commit("canonical authority")
        _git(root, "update-ref", "refs/remotes/origin/main", "HEAD")

    def write_sources(self, classes: tuple[str, ...], profile_classes=None) -> None:
        semantics = self.root / "semantics"
        (semantics / "canonical_sources.yaml").write_text(
            yaml.safe_dump(
                {
                    "sources": [
                        {"id": f"l9.source/{c}@1", "path": f"semantics/{c}.yaml"} for c in classes
                    ]
                }
            )
        )
        for c in classes:
            (semantics / f"{c}.yaml").write_text(f"{c}: [fact]\n")
        (semantics / "projection_profiles.yaml").write_text(
            yaml.safe_dump(
                {
                    "projection_profiles": [
                        {
                            "id": self.PROFILE,
                            "sources": {
                                c: {"selectors": [f"$.{c}"]} for c in (profile_classes or classes)
                            },
                        }
                    ]
                },
                sort_keys=False,
            )
        )
        (semantics / "composition_profiles.yaml").write_text(
            yaml.safe_dump({"profiles": [{"id": self.COMPOSITION}]})
        )

    def commit(self, message: str) -> str:
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-q", "--allow-empty", "-m", message)
        return _git(self.root, "rev-parse", "HEAD")

    def profile_entry(self, revision: str, catalog: str, collection: str, ref: str) -> dict:
        raw = _git(self.root, "show", f"{revision}:semantics/{catalog}")
        return next(p for p in yaml.safe_load(raw)[collection] if p["id"] == ref)

    def lock_and_binding(self, revision: str) -> tuple[dict, dict]:
        """The lock and binding a producer at *revision* would pair with this authority."""
        registry = yaml.safe_load(
            _git(self.root, "show", f"{revision}:semantics/canonical_sources.yaml")
        )
        components = []
        for source in registry["sources"]:
            raw = subprocess.run(
                ["git", "-C", str(self.root), "show", f"{revision}:{source['path']}"],
                check=True,
                capture_output=True,
            ).stdout
            components.append(
                {
                    "source_class": source["id"].split("/", 1)[1].split("@", 1)[0],
                    "source_ref": source["id"],
                    "source_digest": "sha256:" + hashlib.sha256(raw).hexdigest(),
                }
            )
        projection = self.profile_entry(
            revision, "projection_profiles.yaml", "projection_profiles", self.PROFILE
        )
        binding = yaml.safe_load(BINDING.read_text())
        pins = binding["input"]["authority"]
        pins["projection_profile_digest"] = _digest(projection)
        pins["composition_profile_digest"] = _digest(
            self.profile_entry(revision, "composition_profiles.yaml", "profiles", self.COMPOSITION)
        )
        pins["expected_source_classes"] = list(projection["sources"])
        lock = {
            "authority": {"repository": "Quantum-L9/.github", "revision": revision},
            "components": components,
        }
        return lock, binding


@pytest.fixture
def authority(tmp_path: Path) -> Authority:
    return Authority(tmp_path / "authority")


def test_valid_candidate_revision_that_is_not_admitted(authority: Authority) -> None:
    module = _module()
    _git(authority.root, "switch", "-q", "-c", "candidate")
    (authority.root / "semantics/alpha.yaml").write_text("alpha: [candidate fact]\n")
    candidate = authority.commit("candidate release")
    main_tip = module.resolve_authority_main(authority.root, None)
    assert main_tip != candidate
    lock, binding = authority.lock_and_binding(candidate)
    # The bundle is perfectly current at the revision it names...
    module.verify_currentness(authority.root, candidate, lock, binding)
    # ...but that revision is not integrated into main, so it is not admitted law.
    admission = module.resolve_admission(authority.root, candidate, main_tip, lock, binding)
    assert (admission["status"], admission["reason"]) == (
        "NOT_ADMITTED",
        "AUTHORITY_REVISION_NOT_INTEGRATED",
    )


def test_integrated_revision_stays_admission_unresolved(authority: Authority) -> None:
    # Integration into main is necessary, not sufficient: without a decision record for each
    # exact candidate, the revision is not admitted.
    module = _module()
    head = _git(authority.root, "rev-parse", "HEAD")
    lock, binding = authority.lock_and_binding(head)
    binding["admission"]["decisions"] = []
    admission = module.resolve_admission(authority.root, head, head, lock, binding)
    assert (admission["status"], admission["reason"]) == (
        "ADMISSION_UNRESOLVED",
        "ADMISSION_DECISION_RECORD_ABSENT",
    )
    assert admission["undecided"] == [Authority.PROFILE, Authority.COMPOSITION]
    assert admission["integrated"] is True and admission["current_at_authority_main"] is True
    assert "explicit_decision_record" in admission["decision_record_required_by"]


def _decide(binding: dict, revision: str, **override: object) -> None:
    """Record an owner decision for both candidates, bound to their exact pinned digests."""
    pins = binding["input"]["authority"]
    binding["admission"]["decisions"] = [
        {
            "candidate_ref": pins[f"{kind}_profile_ref"],
            "candidate_digest": pins[f"{kind}_profile_digest"],
            "decision": "admit",
            "admitted_revision": revision,
            "authority_ref": ADR_033_REF,
            **override,
        }
        for kind in ("projection", "composition")
    ]


def test_integrated_revision_with_an_exact_decision_is_admitted(authority: Authority) -> None:
    module = _module()
    head = _git(authority.root, "rev-parse", "HEAD")
    lock, binding = authority.lock_and_binding(head)
    _decide(binding, head)
    admission = module.resolve_admission(authority.root, head, head, lock, binding)
    assert (admission["status"], admission["reason"]) == ("ADMITTED_AND_CURRENT", "ADMITTED")
    assert [d["candidate_ref"] for d in admission["decisions"]] == [
        Authority.PROFILE,
        Authority.COMPOSITION,
    ]


def test_a_decision_for_another_digest_does_not_admit_a_changed_candidate(
    authority: Authority,
) -> None:
    # approval_binds_exact_candidate_digest: the profile changed after the decision.
    module = _module()
    decided = _git(authority.root, "rev-parse", "HEAD")
    _, old = authority.lock_and_binding(decided)
    _decide(old, decided)
    authority.write_sources(("alpha", "beta", "gamma"))
    head = authority.commit("profile gains gamma")
    lock, binding = authority.lock_and_binding(head)
    assert (
        binding["input"]["authority"]["projection_profile_digest"]
        != old["input"]["authority"]["projection_profile_digest"]
    )
    binding["admission"]["decisions"] = old["admission"]["decisions"]
    admission = module.resolve_admission(authority.root, head, head, lock, binding)
    assert (admission["status"], admission["reason"], admission["subject"]) == (
        "NOT_ADMITTED",
        "ADMISSION_DECISION_SUBJECT_MISMATCH",
        Authority.PROFILE,
    )


@pytest.mark.parametrize(
    ("override", "reason"),
    [
        ({"decision": "reject"}, "ADMISSION_DECISION_NOT_ADMIT"),
        ({"admitted_revision": "0" * 40}, "ADMITTED_REVISION_NOT_INTEGRATED"),
    ],
)
def test_a_decision_that_does_not_admit_is_refused(
    authority: Authority, override: dict, reason: str
) -> None:
    module = _module()
    head = _git(authority.root, "rev-parse", "HEAD")
    lock, binding = authority.lock_and_binding(head)
    _decide(binding, head, **override)
    admission = module.resolve_admission(authority.root, head, head, lock, binding)
    assert (admission["status"], admission["reason"]) == ("NOT_ADMITTED", reason)


def test_a_decision_naming_a_revision_where_the_candidate_differs_is_refused(
    authority: Authority,
) -> None:
    # The decision must point at an owner revision where the candidate has the decided digest.
    module = _module()
    before = _git(authority.root, "rev-parse", "HEAD")
    authority.write_sources(("alpha", "beta", "gamma"))
    head = authority.commit("profile gains gamma")
    _git(authority.root, "update-ref", "refs/remotes/origin/main", "HEAD")
    lock, binding = authority.lock_and_binding(head)
    _decide(binding, before)
    admission = module.resolve_admission(authority.root, head, head, lock, binding)
    assert (admission["status"], admission["reason"], admission["subject"]) == (
        "NOT_ADMITTED",
        "ADMISSION_SUBJECT_NOT_AT_ADMITTED_REVISION",
        Authority.PROFILE,
    )


def test_a_malformed_decision_record_is_rejected(authority: Authority) -> None:
    module = _module()
    head = _git(authority.root, "rev-parse", "HEAD")
    lock, binding = authority.lock_and_binding(head)
    _decide(binding, head)
    del binding["admission"]["decisions"][0]["authority_ref"]
    with pytest.raises(module.Outcome) as caught:
        module.resolve_admission(authority.root, head, head, lock, binding)
    assert (caught.value.status, caught.value.reason) == (
        "REJECTED",
        "ADMISSION_DECISION_MALFORMED",
    )


def test_committed_binding_records_an_exact_owner_decision_for_each_candidate() -> None:
    binding = yaml.safe_load(BINDING.read_text())
    pins = binding["input"]["authority"]
    decisions = {d["candidate_ref"]: d for d in binding["admission"]["decisions"]}
    for kind in ("projection", "composition"):
        decision = decisions[pins[f"{kind}_profile_ref"]]
        assert decision["candidate_digest"] == pins[f"{kind}_profile_digest"]
        assert decision["decision"] == "admit" and decision["authority_ref"]
        assert len(decision["admitted_revision"]) == 40


def test_integrated_revision_whose_sources_changed_on_main_is_stale(
    authority: Authority,
) -> None:
    module = _module()
    produced = _git(authority.root, "rev-parse", "HEAD")
    lock, binding = authority.lock_and_binding(produced)
    (authority.root / "semantics/beta.yaml").write_text("beta: [changed on main]\n")
    tip = authority.commit("main moves on")
    with pytest.raises(module.Outcome) as caught:
        module.resolve_admission(authority.root, produced, tip, lock, binding)
    assert (caught.value.status, caught.value.reason) == ("STALE", "NOT_CURRENT_AT_AUTHORITY_MAIN")
    assert caught.value.detail["cause"] == "SOURCE_DIGEST_NOT_CURRENT"


def test_main_is_resolved_from_the_authority_not_the_lock(authority: Authority) -> None:
    module = _module()
    _git(authority.root, "update-ref", "-d", "refs/remotes/origin/main")
    with pytest.raises(module.Outcome) as caught:
        module.resolve_authority_main(authority.root, None)
    assert (caught.value.status, caught.value.reason) == ("BLOCKED", "AUTHORITY_MAIN_UNRESOLVED")
    with pytest.raises(module.Outcome) as caught:
        module.resolve_authority_main(authority.root, "0" * 40)
    assert caught.value.reason == "AUTHORITY_MAIN_UNRESOLVED"


def test_committed_bundle_is_not_admitted_against_an_authority_lacking_its_revision(
    authority: Authority,
) -> None:
    # The real bundle names a .github main revision. Against an authority whose main does not
    # contain it, admitted mode verifies the bundle but refuses to load it.
    code, report = _verify(
        "--authority-root", str(authority.root), "--cite", "invariants:/invariants/0"
    )
    assert code == 5 and report["status"] == "BUNDLE_VERIFIED", report
    assert report["authority_status"] == "NOT_ADMITTED"
    state = report["architecture_intelligence"]
    assert state["load_status"] == "NOT_LOADED" and state["authoritative"] is False
    assert state["refusal_reason"] == "AUTHORITY_REVISION_NOT_INTEGRATED"
    assert report["citation"]["refused"] == "CITATION_REFUSED_NOT_LOADED"
    assert "value" not in report["citation"]


@pytest.mark.parametrize(
    ("binding_classes", "reason_field"),
    [
        (("alpha",), "missing_from_binding"),  # profile gains a source; binding not updated
        (("alpha", "beta", "gamma"), "absent_from_profile"),
        (("beta", "alpha"), "order_differs"),
    ],
)
def test_expected_source_set_must_equal_the_canonical_profile(
    authority: Authority, binding_classes: tuple[str, ...], reason_field: str
) -> None:
    module = _module()
    head = _git(authority.root, "rev-parse", "HEAD")
    lock, binding = authority.lock_and_binding(head)
    # The digest pin is current (a partial binding update); only the class list drifted.
    binding["input"]["authority"]["expected_source_classes"] = list(binding_classes)
    with pytest.raises(module.Outcome) as caught:
        module.verify_currentness(authority.root, head, lock, binding)
    assert (caught.value.status, caught.value.reason) == (
        "REJECTED",
        "EXPECTED_SOURCE_SET_MISMATCH",
    )
    assert caught.value.detail[reason_field]


def test_canonical_profile_gaining_a_source_is_caught_even_with_a_matching_digest_pin(
    authority: Authority,
) -> None:
    module = _module()
    authority.write_sources(("alpha", "beta"), profile_classes=("alpha", "beta", "gamma"))
    (authority.root / "semantics/gamma.yaml").write_text("gamma: [new]\n")
    head = authority.commit("profile gains gamma")
    lock, binding = authority.lock_and_binding(head)
    binding["input"]["authority"]["expected_source_classes"] = ["alpha", "beta"]
    with pytest.raises(module.Outcome) as caught:
        module.verify_currentness(authority.root, head, lock, binding)
    assert caught.value.reason == "EXPECTED_SOURCE_SET_MISMATCH"
    assert caught.value.detail["missing_from_binding"] == ["gamma"]


def test_committed_binding_equals_the_pinned_profile_sources() -> None:
    # The committed bundle carries the canonical profile's own source order in composition order.
    pins = yaml.safe_load(BINDING.read_text())["input"]["authority"]
    composed = json.loads((BUNDLE / "composed.json").read_text())
    assert [c["source_class"] for c in composed["components"]] == pins["expected_source_classes"]


# --- GAR session: verify, record provenance, cite a namespaced fact (audit F4) ---------------


class Session:
    """One GAR run's `$.architecture_intelligence` slot and append-only event log, built from
    runtime/RUN_STATE.yaml exactly as the bootloader instantiates it."""

    def __init__(self) -> None:
        spec = yaml.safe_load(RUN_STATE.read_text())
        self.spec = spec
        self.state = json.loads(json.dumps(spec["instance_template"]["architecture_intelligence"]))
        self.events: list[dict] = []

    def event(self, event_type: str, summary: str, **extra: object) -> None:
        assert event_type in self.spec["event_model"]["permitted_event_types"], event_type
        self.events.append(
            {
                "event_id": f"evt-{len(self.events) + 1}",
                "occurred_at": "2026-10-15T00:00:00Z",
                "event_type": event_type,
                "state": self.state["status"],
                "summary": summary,
                **extra,
            }
        )

    def load(self, *args: str, cite: str) -> dict:
        # Step 1: verify and record provenance. Step 2: read only through the recorded slot.
        code, report = _verify(*args)
        record = report["architecture_intelligence"]
        # The verifier owns every slot field but the session's citations: a verdict replaces the
        # slot whole, so nothing from an earlier verdict survives into this one.
        assert set(record) == set(self.state) - {"citations"}, set(record) ^ set(self.state)
        self.state = {**record, "citations": self.state["citations"]}
        if record["load_status"] == "NOT_LOADED":
            self.event("ARCHITECTURE_INTELLIGENCE_REFUSED", report["reason"])
            return report
        self.event(
            "ARCHITECTURE_INTELLIGENCE_ADMITTED"
            if record["authoritative"]
            else "ARCHITECTURE_INTELLIGENCE_CANDIDATE_INSPECTED",
            report["reason"],
        )
        _, cited = _verify(*args, "--cite", cite)
        citation = cited["citation"]
        self.state["citations"].append(citation)
        self.event(
            "ARCHITECTURE_INTELLIGENCE_FACT_CITED",
            f"{citation['source_class']} {citation['namespace_pointer']}",
            evidence_refs=[citation["source_ref"], citation["projection_digest"]],
        )
        return cited


def test_gar_session_cites_a_namespaced_fact_with_exact_source_provenance() -> None:
    session = Session()
    report = session.load("--mode", "candidate", cite="invariants:/invariants/0")
    citation = report["citation"]
    lock = json.loads((BUNDLE / "bundle.lock.json").read_text())
    component = next(c for c in lock["components"] if c["source_class"] == "invariants")
    artifact = json.loads((BUNDLE / component["path"]).read_text())
    # The fact read is the canonical source projection's own record, at an exact address.
    assert citation["value"] == artifact["payload"]["invariants"][0]
    assert citation["value"]["id"] == "L9-AUTH-001"
    assert citation["namespace_pointer"] == "/payload/invariants/invariants/0"
    # Its provenance is the exact source, projection, composition and authority revision.
    assert (citation["source_ref"], citation["source_digest"], citation["projection_digest"]) == (
        component["source_ref"],
        component["source_digest"],
        component["projection_digest"],
    )
    assert citation["composition_digest"] == lock["composed"]["composition_digest"]
    assert citation["authority_revision"] == lock["authority"]["revision"]
    # A candidate read is never admitted law, and the run state says so.
    assert citation["authoritative"] is False and session.state["authoritative"] is False
    assert session.state["load_status"] == "LOADED_AS_CANDIDATE"
    assert [e["event_type"] for e in session.events] == [
        "ARCHITECTURE_INTELLIGENCE_CANDIDATE_INSPECTED",
        "ARCHITECTURE_INTELLIGENCE_FACT_CITED",
    ]
    required = session.spec["event_model"]["required_fields"]
    assert all(set(required) <= set(e) for e in session.events)


def test_gar_session_refuses_unavailable_intelligence(tmp_path: Path) -> None:
    session = Session()
    report = session.load(
        "--bundle", str(tmp_path / "absent"), "--mode", "candidate", cite="invariants:/invariants/0"
    )
    assert report["status"] == "BLOCKED" and session.state["status"] == "UNAVAILABLE"
    assert session.state["citations"] == [] and session.state["fallback_used"] is False
    assert [e["event_type"] for e in session.events] == ["ARCHITECTURE_INTELLIGENCE_REFUSED"]


def test_gar_session_refuses_unauthoritative_intelligence_as_law(authority: Authority) -> None:
    # Admitted mode against an authority whose main lacks the bundle revision: nothing is read.
    session = Session()
    report = session.load("--authority-root", str(authority.root), cite="invariants:/invariants/0")
    assert report["status"] == "BUNDLE_VERIFIED" and report["authority_status"] == "NOT_ADMITTED"
    assert session.state["load_status"] == "NOT_LOADED" and session.state["citations"] == []
    assert [e["event_type"] for e in session.events] == ["ARCHITECTURE_INTELLIGENCE_REFUSED"]


def test_gar_session_refuses_tampered_intelligence(bundle: Bundle) -> None:
    path = bundle.root / bundle.lock()["components"][1]["path"]
    path.write_bytes(path.read_bytes() + b"\n")
    session = Session()
    report = session.load(
        "--bundle", str(bundle.root), "--mode", "candidate", cite="invariants:/invariants/0"
    )
    assert report["status"] == "REJECTED" and session.state["citations"] == []


def test_citation_pointer_must_resolve() -> None:
    _, report = _verify("--mode", "candidate", "--cite", "invariants:/invariants/99999")
    assert report["citation"]["refused"] == "CITATION_POINTER_UNRESOLVED"
    _, report = _verify("--mode", "candidate", "--cite", "nonexistent:/x")
    assert report["citation"]["refused"] == "CITATION_SOURCE_CLASS_UNKNOWN"


def test_a_later_verdict_leaves_nothing_of_an_earlier_one(authority: Authority) -> None:
    # Found by a live GAR session: a candidate load recorded after an admitted-mode refusal kept
    # the refusal's reason, and a refusal after a load would keep the loaded provenance.
    session = Session()
    session.load("--authority-root", str(authority.root), cite="invariants:/invariants/0")
    assert session.state["refusal_reason"] == "AUTHORITY_REVISION_NOT_INTEGRATED"
    session.load("--mode", "candidate", cite="invariants:/invariants/0")
    assert session.state["refusal_reason"] is None
    assert session.state["load_status"] == "LOADED_AS_CANDIDATE"
    assert len(session.state["citations"]) == 1
    session.load("--bundle", "/nonexistent", "--mode", "candidate", cite="invariants:/invariants/0")
    assert session.state["status"] == "UNAVAILABLE"
    assert session.state["component_sources"] == {} and session.state["composition_digest"] is None
    assert [e["event_type"] for e in session.events] == [
        "ARCHITECTURE_INTELLIGENCE_REFUSED",
        "ARCHITECTURE_INTELLIGENCE_CANDIDATE_INSPECTED",
        "ARCHITECTURE_INTELLIGENCE_FACT_CITED",
        "ARCHITECTURE_INTELLIGENCE_REFUSED",
    ]


def test_generation_holds_no_repository_publication_authority() -> None:
    """The bundle workflow and driver generate and verify; they never publish a change."""
    workflow_path = REPO / ".github/workflows/l9-projection-bundle-verify.yml"
    workflow = yaml.safe_load(workflow_path.read_text())
    triggers = workflow[True] if True in workflow else workflow["on"]
    # Scheduled and dispatched runs detect authority drift on main; they add no permission
    # and no secret, and the publication assertions below hold for every trigger.
    assert set(triggers) == {
        "pull_request",
        "push",
        "schedule",
        "workflow_dispatch",
        "repository_dispatch",
    }
    assert triggers["repository_dispatch"] == {"types": ["l9-semantic-authority-updated"]}
    assert workflow["permissions"] == {"contents": "read"}
    for job in workflow["jobs"].values():
        assert job["permissions"] == {"contents": "read"}
    assert_only_dotgithub_read_secret(workflow, workflow_path.read_text())
    assert "secrets." not in PRODUCER.read_text()
    for text in (workflow_path.read_text(), PRODUCER.read_text()):
        for forbidden in ("git push", '"push"', "git commit", '"commit"', "gh pr", '"gh"'):
            assert forbidden not in text, forbidden
    # The binding names the SSOT publication owner; restating one of its routes as the only
    # route would contradict the governed open-PR remediation path that owner also defines.
    publication = yaml.safe_load(BINDING.read_text())["input"]["producer"]["publication"]
    assert "CANONICAL_LAW.md §6.2" in publication
    assert "ops/autonomy/surface_profile.yaml" in publication
    assert "## 6.2 " in (REPO / "CANONICAL_LAW.md").read_text()
    assert (REPO / "ops/autonomy/surface_profile.yaml").is_file()
    for restated in ("make pr", "PR_REMEDIATE", "git push", "l9-pr-remediation"):
        assert restated not in publication, restated


def _admission_with(authority: Authority, authority_ref: str) -> dict:
    module = _module()
    head = _git(authority.root, "rev-parse", "HEAD")
    lock, binding = authority.lock_and_binding(head)
    _decide(binding, head, authority_ref=authority_ref)
    return module.resolve_admission(authority.root, head, head, lock, binding)


def test_g29_placeholder_authority_ref_is_refused(authority: Authority) -> None:
    admission = _admission_with(authority, "fixture owner decision")
    assert (admission["status"], admission["reason"]) == (
        "NOT_ADMITTED",
        "ADMISSION_AUTHORITY_UNRESOLVED",
    )


def test_g29_authority_ref_naming_two_adrs_is_refused(authority: Authority) -> None:
    ref = ADR_033_REF.replace("ADR-033,", "ADR-033 and Quantum-L9/.github ADR-043,")
    admission = _admission_with(authority, ref)
    assert (admission["status"], admission["reason"]) == (
        "NOT_ADMITTED",
        "ADMISSION_AUTHORITY_UNRESOLVED",
    )


def test_g29_adr_absent_at_the_admitted_revision_is_refused(authority: Authority) -> None:
    admission = _admission_with(authority, ADR_033_REF.replace("ADR-033", "ADR-099"))
    assert (admission["status"], admission["reason"]) == (
        "NOT_ADMITTED",
        "ADMISSION_AUTHORITY_RECORD_ABSENT",
    )


def test_g29_candidate_adr_is_refused(authority: Authority) -> None:
    admission = _admission_with(authority, ADR_033_REF.replace("ADR-033", "ADR-043"))
    assert (admission["status"], admission["reason"]) == (
        "NOT_ADMITTED",
        "ADMISSION_AUTHORITY_NOT_ACCEPTED",
    )


def test_g29_admission_session_not_in_the_adr_is_refused(authority: Authority) -> None:
    ref = ADR_033_REF.replace(ADMISSION_SESSION, "session_017xwbxNOTTHEADMITTER0")
    admission = _admission_with(authority, ref)
    assert (admission["status"], admission["reason"]) == (
        "NOT_ADMITTED",
        "ADMISSION_AUTHORITY_MISMATCH",
    )


def test_g29_adr_033_shaped_record_is_admitted(authority: Authority) -> None:
    # The binding-instruction session after "bound for" is exempt from R4.
    admission = _admission_with(authority, ADR_033_REF)
    assert (admission["status"], admission["reason"]) == ("ADMITTED_AND_CURRENT", "ADMITTED")
    assert {d["authority_ref"] for d in admission["decisions"]} == {ADR_033_REF}


def test_g29_grandfathered_ref_with_another_digest_gets_the_full_rule(
    authority: Authority,
) -> None:
    # The fixture candidates carry grandfathered refs, but not their frozen digests: a changed
    # digest is a new candidate, so the placeholder authority_ref is refused.
    frozen = {(ref, digest) for ref, digest, _ in FROZEN_GRANDFATHERED}
    head = _git(authority.root, "rev-parse", "HEAD")
    _, binding = authority.lock_and_binding(head)
    pins = binding["input"]["authority"]
    for kind in ("projection", "composition"):
        ref = pins[f"{kind}_profile_ref"]
        assert ref in {r for r, _ in frozen}
        assert (ref, pins[f"{kind}_profile_digest"]) not in frozen
    admission = _admission_with(authority, "fixture owner decision")
    assert (admission["status"], admission["reason"]) == (
        "NOT_ADMITTED",
        "ADMISSION_AUTHORITY_UNRESOLVED",
    )


def test_g29_grandfather_list_is_shrink_only() -> None:
    entries = _core()._GRANDFATHERED_ADMISSIONS
    live = {(e["candidate_ref"], e["candidate_digest"], e["binding"]) for e in entries}
    assert len(live) == len(entries), "duplicate grandfather entry"
    added = sorted(live - FROZEN_GRANDFATHERED)
    assert not added, f"added or changed: {added}"
    for entry in entries:
        assert isinstance(entry["reason"], str) and entry["reason"].strip()


def test_g29_live_grandfathered_records_are_exactly_the_committed_decisions() -> None:
    # Regression guard: each live grandfather entry matches the committed decision record by
    # exact ref and digest in the binding it names, so those modes stay ADMITTED_AND_CURRENT.
    for entry in _core()._GRANDFATHERED_ADMISSIONS:
        document = yaml.safe_load((REPO / entry["binding"]).read_text())
        decisions = document["admission"]["decisions"]
        matched = [d for d in decisions if d["candidate_ref"] == entry["candidate_ref"]]
        assert len(matched) == 1, entry["candidate_ref"]
        assert matched[0]["candidate_digest"] == entry["candidate_digest"], entry["candidate_ref"]


def test_g29_adr_033_records_are_not_grandfathered() -> None:
    # The ADR-033 records satisfy R1-R4 on their own; exempting them would hide a regression.
    binding = REPO / "governance/projection-bindings/contracts-conformance.yaml"
    decisions = yaml.safe_load(binding.read_text())["admission"]["decisions"]
    refs = {d["candidate_ref"] for d in decisions}
    grandfathered = {e["candidate_ref"] for e in _core()._GRANDFATHERED_ADMISSIONS}
    assert refs and not refs & grandfathered


# --- EVPROV-CURRENCY-ADMITTED: currency is judged at the latest ADMITTED release ------------
# Quantum-L9/.github main may carry unadmitted candidate bytes (v3.57.0 on 2026-12-11). A
# consumer binds only to admitted authority, so an admitted bundle stays current while main
# carries a candidate, and a bundle bound to the candidate is refused. The admitted head comes
# from the authority's own resolver (check_admission_closure: release_status, admission_commit).
RELEASES = "docs/semantic-foundation"


def _release(authority: Authority, version: str, label: str) -> None:
    record = authority.root / RELEASES / version
    record.mkdir(parents=True, exist_ok=True)
    (record / "README.md").write_text(f"# Semantic Foundation {version}\n\nStatus: **{label}**.\n")


def _admitted_then_candidate(authority: Authority) -> tuple[str, str, str]:
    """(produced, admitted_head, main_tip): v1.0.0 admitted, then a v1.1.0 candidate on main."""
    produced = _git(authority.root, "rev-parse", "HEAD")
    _release(authority, "v1.0.0", "ADMITTED ADDITIVE SUCCESSOR")
    admitted_head = authority.commit("admit v1.0.0")
    (authority.root / "semantics/beta.yaml").write_text("beta: [candidate fact]\n")
    _release(authority, "v1.1.0", "ADDITIVE SUCCESSOR CANDIDATE")
    tip = authority.commit("v1.1.0 candidate bytes on main")
    _git(authority.root, "update-ref", "refs/remotes/origin/main", "HEAD")
    return produced, admitted_head, tip


def test_an_admitted_bundle_is_current_while_main_carries_a_candidate(
    authority: Authority,
) -> None:
    module = _module()
    produced, admitted_head, tip = _admitted_then_candidate(authority)
    lock, binding = authority.lock_and_binding(produced)
    _decide(binding, produced)
    admission = module.resolve_admission(authority.root, produced, tip, lock, binding)
    assert (admission["status"], admission["reason"]) == ("ADMITTED_AND_CURRENT", "ADMITTED")
    assert admission["admitted_release"] == "v1.0.0"
    assert admission["admitted_head"] == admitted_head
    assert admission["authority_main"] == tip


def test_a_bundle_bound_to_a_candidate_is_refused(authority: Authority) -> None:
    module = _module()
    _, admitted_head, tip = _admitted_then_candidate(authority)
    lock, binding = authority.lock_and_binding(tip)
    _decide(binding, tip)
    with pytest.raises(module.Outcome) as caught:
        module.resolve_admission(authority.root, tip, tip, lock, binding)
    assert (caught.value.status, caught.value.reason) == ("STALE", "NOT_CURRENT_AT_ADMITTED_HEAD")
    assert caught.value.detail["admitted_head"] == admitted_head
    assert caught.value.detail["admitted_release"] == "v1.0.0"
    assert caught.value.detail["cause"] == "SOURCE_DIGEST_NOT_CURRENT"


def test_the_newest_admitted_release_is_the_basis_not_an_older_one(authority: Authority) -> None:
    core = _core()
    _release(authority, "v1.0.0", "ADMITTED ADDITIVE SUCCESSOR")
    authority.commit("admit v1.0.0")
    _release(authority, "v1.1.0", "ADMITTED ADDITIVE SUCCESSOR")
    second = authority.commit("admit v1.1.0")
    _release(authority, "v1.2.0", "ADDITIVE SUCCESSOR CANDIDATE")
    tip = authority.commit("v1.2.0 candidate")
    assert core.resolve_admitted_head(authority.root, tip) == {
        "release": "v1.1.0",
        "commit": second,
    }


def test_an_authority_without_release_records_keeps_the_main_tip_basis(
    authority: Authority,
) -> None:
    core = _core()
    head = _git(authority.root, "rev-parse", "HEAD")
    assert core.resolve_admitted_head(authority.root, head) is None


@pytest.mark.parametrize(
    "label",
    ["ADDITIVE SUCCESSOR CANDIDATE", "admitted but withdrawn"],
    ids=["no-admitted-release", "unclassifiable-status"],
)
def test_an_unresolvable_admitted_head_blocks(authority: Authority, label: str) -> None:
    core = _core()
    _release(authority, "v1.0.0", label)
    tip = authority.commit("release record")
    with pytest.raises(core.Outcome) as caught:
        core.resolve_admitted_head(authority.root, tip)
    assert (caught.value.status, caught.value.reason) == ("BLOCKED", "ADMITTED_HEAD_UNRESOLVED")


def test_a_currency_revision_outside_the_checkout_history_is_stale(
    authority: Authority, tmp_path: Path
) -> None:
    module = _module()
    core = _core()
    produced = _git(authority.root, "rev-parse", "HEAD")
    _git(authority.root, "switch", "-q", "-c", "side")
    outside = authority.commit("not on main")
    _git(authority.root, "switch", "-q", "trunk")
    _git(authority.root, "remote", "add", "origin", "https://github.com/Quantum-L9/.github.git")
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    (bundle / core.BUNDLE_LOCK).write_text(
        json.dumps(
            {
                "schema": core.LOCK_SCHEMA,
                "authority": {"repository": core.OWNER_REPOSITORY, "revision": produced},
            }
        )
    )
    _, binding = authority.lock_and_binding(produced)
    with pytest.raises(core.Outcome) as caught:
        core.verify_profile_bundle(
            authority.root,
            bundle,
            produced,
            module.profile_spec(binding),
            currency_revision=outside,
        )
    assert (caught.value.status, caught.value.reason) == (
        "STALE",
        "CURRENCY_REVISION_NOT_IN_PIN_HISTORY",
    )


# --- Admission evidence delivery and activation (.github admission-lifecycle, 2026-12-20) ----
# v3.62.0 was admitted by #434; its evidence reached main hours later (#435). In between, every
# verifier without a GitHub reader could not classify the newest release and 15 of 16 bundle
# verifications blocked. The authority now names the newest evidence-ready release and lists
# what waits above it; this consumer stays bound and reports the pending release.
class _Resolver:
    """An authority resolver exposing ``admitted_head``, recording how it was asked."""

    def __init__(self, head: object) -> None:
        self.head = head
        self.strict: list[bool] = []

    def admitted_head(self, root: Path, main: str, *, strict: bool = False) -> object:
        self.strict.append(strict)
        if isinstance(self.head, Exception):
            raise self.head
        return self.head


def _with_resolver(monkeypatch: pytest.MonkeyPatch, core, head: object) -> _Resolver:
    resolver = _Resolver(head)
    monkeypatch.setattr(core, "_admission_resolver", lambda root, revision: resolver)
    return resolver


def _admitted_release(authority: Authority) -> tuple[str, str]:
    _release(authority, "v1.0.0", "ADMITTED ADDITIVE SUCCESSOR")
    admitted = authority.commit("admit v1.0.0")
    return admitted, admitted


def test_a_release_pending_evidence_is_reported_and_the_evidence_ready_head_is_bound(
    authority: Authority, monkeypatch: pytest.MonkeyPatch
) -> None:
    core = _core()
    admitted, tip = _admitted_release(authority)
    resolver = _with_resolver(
        monkeypatch,
        core,
        {"release": "v1.0.0", "commit": admitted, "activation_pending": ["v1.1.0"]},
    )
    assert core.resolve_admitted_head(authority.root, tip) == {
        "release": "v1.0.0",
        "commit": admitted,
        "activation_pending": ["v1.1.0"],
    }
    assert resolver.strict == [False]


def test_a_head_with_something_pending_is_never_stored(
    authority: Authority, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Pending is a state of the evidence this verifier can read, not of main's tip: once the
    # evidence is readable at the same tip, the newer release must be resolved, not a stored
    # older head.
    core = _core()
    admitted, tip = _admitted_release(authority)
    resolver = _with_resolver(
        monkeypatch,
        core,
        {"release": "v1.0.0", "commit": admitted, "activation_pending": ["v1.1.0"]},
    )
    core.resolve_admitted_head(authority.root, tip)
    resolver.head = {"release": "v1.1.0", "commit": tip, "activation_pending": []}
    assert core.resolve_admitted_head(authority.root, tip)["release"] == "v1.1.0"


def test_strict_activation_asks_the_authority_to_block_on_a_pending_release(
    authority: Authority, monkeypatch: pytest.MonkeyPatch
) -> None:
    core = _core()
    _, tip = _admitted_release(authority)
    monkeypatch.setenv(core.STRICT_ACTIVATION_ENV, "1")
    resolver = _with_resolver(
        monkeypatch, core, RuntimeError("UNRESOLVED admitted head (evidence_pending)")
    )
    with pytest.raises(core.Outcome) as caught:
        core.resolve_admitted_head(authority.root, tip)
    assert (caught.value.status, caught.value.reason) == ("BLOCKED", "ADMITTED_HEAD_UNRESOLVED")
    assert resolver.strict == [True]


@pytest.mark.parametrize(
    "head",
    [
        RuntimeError("UNRESOLVED v1.1.0 (timeout)"),
        None,
        {"release": "v1.0.0", "commit": "main", "activation_pending": []},
        {"release": "v1.0.0", "commit": "0" * 40},
        {"release": "v1.0.0", "commit": "0" * 40, "activation_pending": "v1.1.0"},
    ],
    ids=["other-unresolved", "none", "not-a-commit", "no-pending-list", "pending-not-a-list"],
)
def test_an_unresolved_or_malformed_authority_head_blocks(
    authority: Authority, monkeypatch: pytest.MonkeyPatch, head: object
) -> None:
    core = _core()
    _, tip = _admitted_release(authority)
    _with_resolver(monkeypatch, core, head)
    with pytest.raises(core.Outcome) as caught:
        core.resolve_admitted_head(authority.root, tip)
    assert (caught.value.status, caught.value.reason) == ("BLOCKED", "ADMITTED_HEAD_UNRESOLVED")


def test_an_unchanged_bundle_stays_current_and_reports_the_pending_release(
    authority: Authority, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = _module()
    produced, admitted_head, tip = _admitted_then_candidate(authority)
    _with_resolver(
        monkeypatch,
        module.core,
        {"release": "v1.0.0", "commit": admitted_head, "activation_pending": ["v1.1.0"]},
    )
    lock, binding = authority.lock_and_binding(produced)
    _decide(binding, produced)
    admission = module.resolve_admission(authority.root, produced, tip, lock, binding)
    assert (admission["status"], admission["reason"]) == ("ADMITTED_AND_CURRENT", "ADMITTED")
    assert admission["admitted_release"] == "v1.0.0"
    assert admission["activation_pending"] == ["v1.1.0"]


def test_a_bundle_bound_to_pending_bytes_is_still_stale(
    authority: Authority, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Pending activation keeps unchanged bundles valid; it never admits the pending bytes.
    module = _module()
    _, admitted_head, tip = _admitted_then_candidate(authority)
    _with_resolver(
        monkeypatch,
        module.core,
        {"release": "v1.0.0", "commit": admitted_head, "activation_pending": ["v1.1.0"]},
    )
    lock, binding = authority.lock_and_binding(tip)
    _decide(binding, tip)
    with pytest.raises(module.Outcome) as caught:
        module.resolve_admission(authority.root, tip, tip, lock, binding)
    assert (caught.value.status, caught.value.reason) == ("STALE", "NOT_CURRENT_AT_ADMITTED_HEAD")


# --- Candidate-first releases: currency is judged at the approved subject --------------------
# .github v3.61.0: its semantics merged as a candidate (f1fec71), v3.62.0's candidate merged on
# top, and only then was v3.61.0 admitted (0b12279). That admission commit's semantics/ carries
# 653 lines of v3.62.0 that nobody had admitted, vocabulary.yaml among them.
def _packet(authority: Authority, version: str, subject: str, **override: object) -> None:
    record = authority.root / RELEASES / version
    record.mkdir(parents=True, exist_ok=True)
    (record / "README.md").write_text(f"# Semantic Foundation {version}\n")
    packet = {
        "candidate_ref": {"version": version, "commit": subject},
        "candidate_digest": "sha256:" + "1" * 64,
        "decision": "admit",
        **override,
    }
    (record / "admission-decision.json").write_text(json.dumps(packet))


def _candidate_first(authority: Authority) -> tuple[str, str, str]:
    """(approved subject, admission commit, later candidate's semantics tree)."""
    subject = _git(authority.root, "rev-parse", "HEAD")
    (authority.root / "semantics/beta.yaml").write_text("beta: [a later candidate]\n")
    authority.commit("the next release's candidate bytes")
    _packet(authority, "v9.0.0", subject)
    admission = authority.commit("admit v9.0.0")
    return subject, admission, _git(authority.root, "rev-parse", f"{admission}:semantics")


def test_currency_of_a_candidate_first_release_is_judged_at_its_approved_subject(
    authority: Authority,
) -> None:
    core = _core()
    subject, admission, _ = _candidate_first(authority)
    admitted = {"release": "v9.0.0", "commit": admission}
    assert core.currency_basis(authority.root, admission, admitted) == subject


def test_currency_of_an_ordinary_release_stays_at_its_admission_commit(
    authority: Authority,
) -> None:
    core = _core()
    subject = _git(authority.root, "rev-parse", "HEAD")
    _packet(authority, "v9.0.0", subject)
    admission = authority.commit("admit v9.0.0")
    admitted = {"release": "v9.0.0", "commit": admission}
    assert core.currency_basis(authority.root, admission, admitted) == admission


@pytest.mark.parametrize("case", ["no-packet", "reject", "subject-not-in-history", "unreadable"])
def test_an_unprovable_subject_keeps_the_admission_commit(authority: Authority, case: str) -> None:
    core = _core()
    subject = _git(authority.root, "rev-parse", "HEAD")
    (authority.root / "semantics/beta.yaml").write_text("beta: [a later candidate]\n")
    authority.commit("the next release's candidate bytes")
    if case == "no-packet":
        _release(authority, "v9.0.0", "ADMITTED ADDITIVE SUCCESSOR")
    elif case == "reject":
        _packet(authority, "v9.0.0", subject, decision="reject")
    elif case == "subject-not-in-history":
        _packet(authority, "v9.0.0", "0" * 40)
    else:
        _packet(authority, "v9.0.0", subject)
        (authority.root / RELEASES / "v9.0.0/admission-decision.json").write_text("{")
    admission = authority.commit("admit v9.0.0")
    admitted = {"release": "v9.0.0", "commit": admission}
    assert core.currency_basis(authority.root, admission, admitted) == admission


def test_the_owners_tree_is_the_approved_subjects_for_a_candidate_first_release(
    authority: Authority,
) -> None:
    core = _core()
    subject, admission, merged = _candidate_first(authority)
    approved = _git(authority.root, "rev-parse", f"{subject}:semantics")
    assert approved != merged
    packet = {"candidate_ref": {"commit": subject}}
    assert core._approved_tree(authority.root, admission, packet, approved) == approved
    # A tree that is neither the admission commit's nor the approved subject's is still a
    # mismatch: the admission commit's own tree is what comes back.
    assert core._approved_tree(authority.root, admission, packet, "2" * 40) == merged
    # A subject outside the admission commit's history proves nothing.
    stray = {"candidate_ref": {"commit": "0" * 40}}
    assert core._approved_tree(authority.root, admission, stray, approved) == merged
