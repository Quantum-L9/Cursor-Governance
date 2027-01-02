"""G28 acceptance: every contracts-conformance consumer is re-bound from @1 to @2, fail closed.

Auditor-first (lane-h, CG-GOV-FRICTION-2026-12-01-v1). The builder (lane-e) never edits this file.
Spec: docs/campaigns/12-01-26/CG_Governance_Friction_Campaign_v1/lanes/
G28_CONTRACTS_CONFORMANCE_V2_REBIND.md and its 2026-12-01 amendments.

Encodes, at the admitted ``Quantum-L9/.github`` head:
1. No ``contracts-conformance@1`` reference remains outside the history the spec keeps
   (the strategic-plan migration note) and the campaign pack.
2. The binding, both modes, the Cursor host binding, the coding-agent digest pin, the driver
   table, the trusted-replay matrix and the human tables name ``@2`` with the admitted digests.
3. The two ``@2`` admission records are the owner's (ADR-043 shape, ``decision: admit``, one
   40-hex ``admitted_revision``), never a placeholder.
4. Every produced bundle lock pins that admitted revision, one compiler (``5226b027`` 0.20.0
   since AUDITOR-REBIND-REPIN; ``eeac5d28`` 0.10.0 before), and its
   own bytes, for every bundle the driver registers (14 at authoring, 18 since 2026-12-24;
   master ruling: architecture_intelligence included, none excluded, none left STALE).
5. A stale or mismatched digest, an un-admitted record, and a MODE/binding ref mismatch each
   fail closed in the real resolver and loader.

Digests were re-derived by the auditor at candidate ``13262400b8061a8e6ab94c1393f052d25ab6efd9``
with ``verify_canonical_binding.content_digest`` over the profile catalog entries.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))
sys.path.insert(0, str(REPO))

import projection_mode  # noqa: E402

V1 = "l9.projection/contracts-conformance@1"
V2 = "l9.projection/contracts-conformance@2"
COMPOSE_V2 = "l9.compose/contracts-conformance@2"
V1_DIGEST = "sha256:b94e40e8e76cc9b7db97d5a1c15e9e64d090d9ba7869638796a85cd954a5d312"
V2_DIGEST = "sha256:9d403d41c7dfabf9c29eb8e53a20c6056a565f54a8846c6aeef2c91b36ab38df"
COMPOSE_V2_DIGEST = "sha256:a7f9598045a7e04e053f33bdf6f312f0ec46afe382ed5f72860cf70d588387ce"
# AUDITOR-REBIND-REPIN (2026-12-13): every bundle re-produced at compiler 5226b027 (0.20.0,
# l9-semantic-compiler-engine#176), the revision auditor-execution@2 needs; semantic payloads are
# byte-identical to the eeac5d28 output, only the embedded producer identity and its digests move.
COMPILER_REVISION = "5226b027546ae3b4693d594421e7fb53ed506583"
COMPILER_VERSION = "0.20.0"
EXCLUDED_PROFILE = "l9.projection/architecture-intelligence@1"  # the spec once excluded it
BINDING = REPO / "governance/projection-bindings/contracts-conformance.yaml"
THIS_FILE = "tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py"
# History the spec keeps unchanged, and the campaign pack that records the lane.
V1_ALLOWED = ("docs/campaigns/", "skills/l9-strategic-plan/references/l9-consumer-binding.md")
# The pinned producer records the @2 bundle's lineage as `successor_of.predecessor: @1` in
# each receipt (M-ANS-CG-02). That one field is history, not a consumer; any other @1 in
# those receipts, and any @1 anywhere else, still fails.
V1_LINEAGE_RECEIPTS = "generated/governance/domain_contracts_conformance/receipts/"
FULL_SHA = re.compile(r"^[0-9a-f]{40}$")


def _yaml(rel: str) -> dict:
    return yaml.safe_load((REPO / rel).read_text(encoding="utf-8")) or {}


def _binding() -> dict:
    return yaml.safe_load(BINDING.read_text(encoding="utf-8")) or {}


def _decisions() -> dict[str, dict]:
    records = (_binding().get("admission") or {}).get("decisions") or []
    return {str(r.get("candidate_ref")): r for r in records if isinstance(r, dict)}


def _admitted_revision() -> str:
    records = _decisions()
    revisions = {
        records[ref].get("admitted_revision") for ref in (V2, COMPOSE_V2) if ref in records
    }
    assert len(revisions) == 1, f"the two @2 records name one admitted revision: {revisions}"
    (revision,) = revisions
    assert isinstance(revision, str) and FULL_SHA.match(revision), revision
    return revision


def _driver():
    spec = importlib.util.spec_from_file_location(
        "produce_projection_bundle_g28", REPO / "tools/authority/produce_projection_bundle.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _resolver():
    path = REPO / "skills/l9-coding-agent/scripts/verify_canonical_binding.py"
    spec = importlib.util.spec_from_file_location("verify_canonical_binding_g28", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


# --- 1. no @1 consumer remains ----------------------------------------------------------


def _without_successor_lineage(node: object, key: str | None = None) -> object:
    """``node`` with every ``successor_of.predecessor == V1`` entry removed, nothing else."""
    if isinstance(node, dict):
        return {
            k: _without_successor_lineage(v, k)
            for k, v in node.items()
            if not (key == "successor_of" and k == "predecessor" and v == V1)
        }
    if isinstance(node, list):
        return [_without_successor_lineage(v) for v in node]
    return node


def _v1_only_as_successor_lineage(path: str) -> bool:
    if not (path.startswith(V1_LINEAGE_RECEIPTS) and path.endswith(".json")):
        return False
    receipt = json.loads((REPO / path).read_text(encoding="utf-8"))
    return V1 not in json.dumps(_without_successor_lineage(receipt))


def test_no_contracts_conformance_v1_reference_remains_outside_history() -> None:
    tracked = subprocess.run(
        ["git", "-C", str(REPO), "grep", "-l", "-F", V1, "--", "."],
        capture_output=True,
        text=True,
        check=False,
    ).stdout.split()
    leftover = [
        path
        for path in tracked
        if path != THIS_FILE
        and not any(path.startswith(allowed) for allowed in V1_ALLOWED)
        and not _v1_only_as_successor_lineage(path)
    ]
    assert leftover == [], leftover


# --- 2. every consumer names @2 -----------------------------------------------------------


def test_the_binding_names_the_v2_profile_and_composition() -> None:
    authority = (_binding().get("input") or {}).get("authority") or {}
    assert authority.get("projection_profile_ref") == V2
    assert authority.get("projection_profile_digest") == V2_DIGEST
    assert authority.get("composition_profile_ref") == COMPOSE_V2
    assert authority.get("composition_profile_digest") == COMPOSE_V2_DIGEST
    assert authority.get("projection_payload_schema") == (
        "l9.projection.domain.contracts-conformance/v2"
    )
    assert authority.get("composed_payload_schema") == (
        "l9.composed-projection.domain.contracts-conformance/v2"
    )


@pytest.mark.parametrize(
    ("rel", "key"),
    [
        ("governance/cto-mode/MODE.yaml", "selection"),
        ("governance/architect-mode/MODE.yaml", "selection"),
        ("governance/host-bindings/cursor.yaml", None),
    ],
)
def test_modes_and_the_cursor_host_select_v2(rel: str, key: str | None) -> None:
    doc = _yaml(rel)
    entries = (doc.get(key) or {}).get("projections") if key else doc.get("projections")
    refs = {e.get("ref") for e in entries or [] if isinstance(e, dict)}
    assert V2 in refs, (rel, sorted(map(str, refs)))
    assert V1 not in refs, rel


def test_the_coding_agent_digest_pin_is_v2() -> None:
    text = (REPO / "governance/authority-bindings/coding-agent-domain-binding.yaml").read_text(
        encoding="utf-8"
    )
    assert f"{V2}: {V2_DIGEST}" in text
    assert V1 not in text


def test_trusted_replay_covers_every_driver_bundle_exactly() -> None:
    """Every driver bundle is replayed, each under the profile the driver produces it from."""
    workflow = (REPO / ".github/workflows/l9-projection-bundle-trusted-replay.yml").read_text(
        encoding="utf-8"
    )
    matrix = set(re.findall(r"-\s*bundle:\s*(\S+)\s*\n\s*profile:\s*(\S+)", workflow))
    driver = {(Path(str(cfg["output"])).name, p) for p, cfg in _driver().BUNDLES.items()}
    assert matrix == driver, sorted(matrix ^ driver)


def test_the_driver_table_produces_v2_into_the_same_directory() -> None:
    bundles = _driver().BUNDLES
    assert V1 not in bundles
    assert bundles[V2]["composition_profile"] == COMPOSE_V2
    assert str(bundles[V2]["output"]) == "generated/governance/domain_contracts_conformance"


def test_trusted_replay_replays_the_v2_bundle() -> None:
    workflow = (REPO / ".github/workflows/l9-projection-bundle-trusted-replay.yml").read_text(
        encoding="utf-8"
    )
    assert re.search(
        r"bundle:\s*domain_contracts_conformance\s*\n\s*profile:\s*" + re.escape(V2) + r"\s*$",
        workflow,
        re.M,
    ), "the trusted-replay matrix maps domain_contracts_conformance to @2"


@pytest.mark.parametrize("rel", ["commands/lcto.md", "commands/architect.md"])
def test_the_human_tables_name_v2(rel: str) -> None:
    text = (REPO / rel).read_text(encoding="utf-8")
    assert f"`{V2}`" in text and V1 not in text


# --- 3. the @2 admission records are the owner's, never a placeholder -------------------------


def test_the_v2_admission_records_are_owner_admissions() -> None:
    records = _decisions()
    assert set(records) == {V2, COMPOSE_V2}, sorted(records)
    revision = _admitted_revision()
    for ref, digest in ((V2, V2_DIGEST), (COMPOSE_V2, COMPOSE_V2_DIGEST)):
        record = records[ref]
        assert record.get("candidate_digest") == digest, ref
        assert record.get("decision") == "admit", ref
        assert record.get("admitted_revision") == revision, ref
        assert str(record.get("decided_at") or "").strip(), ref
        authority_ref = str(record.get("authority_ref") or "")
        assert authority_ref.startswith(
            "Quantum-L9/.github ADR-043, admitted by the repository owner on "
        ), (ref, authority_ref)
        assert "governed session" in authority_ref, (ref, authority_ref)


# --- 4. every produced lock pins the admitted head, the compiler, and its own bytes --------


def _produced() -> dict[str, Path]:
    return {p: REPO / str(cfg["output"]) for p, cfg in _driver().BUNDLES.items()}


def test_every_bundle_is_produced_none_excluded() -> None:
    """Master ruling (2026-12-01): G28 re-produces every bundle, architecture_intelligence included.

    Fourteen at authoring; #1419 added auditor-execution@1, which G28 requires; v3.59.0 (ADR-051)
    added autonomy@1 beside technical-coordination@3. AUD-SUCC-BIND replaced auditor-execution@1
    with its successor @2 in the same output directory, so that does not change the count.
    Meta-planner mode (2026-12-15) added strategic-metacognition@2 (ADR-032), making seventeen.
    STRATEGIC-PLANNER-ACTIVATION-01 (2026-12-24) added strategic-planner-value@2 (ADR-046), the
    Strategic Planner's numerical Strategic Value role projection (lane PLANNER-SUCC-PRESTAGE,
    CTO answer Q5), making eighteen. The PR audit's move to l9.domain-consumer-binding/pr-audit@2
    (2026-12-29) added five domain successors beside the versions other modes still bind.
    """
    driver = _driver()
    assert not getattr(driver, "EXCLUDED", None), "no bundle may stay STALE by exclusion"
    produced = _produced()
    assert len(produced) == 23, sorted(produced)
    assert "l9.projection/strategic-metacognition@2" in produced
    assert "l9.projection/strategic-planner-value@2" in produced
    assert "l9.projection/strategic-planner-value@1" not in produced
    assert "l9.projection/autonomy@1" in produced
    assert "l9.projection/auditor-execution@2" in produced
    assert "l9.projection/auditor-execution@1" not in produced
    assert EXCLUDED_PROFILE in produced
    on_disk = {p.parent.name for p in (REPO / "generated/governance").glob("*/bundle.lock.json")}
    assert on_disk == {d.name for d in produced.values()}, sorted(on_disk)


# Bundles re-produced at a later Quantum-L9/.github main because a source they select changed
# there while their profile digest did not, so the admission recorded in their binding still
# binds. Each entry names the binding that holds that admission. Amended 2026-12-04 on the
# operator's instruction: .github 7ed3ac5 (v3.48.0, chatgpt actor and surface) changed
# actor_registry and surface_registry, so identity-attribution@1 at acbd296 was
# NOT_CURRENT_AT_AUTHORITY_MAIN and /lcto was BLOCKED. Amended 2026-12-10 (lane
# PROJECTION-CONVERGE, docs/campaigns/convergence-12-10/lanes/PROJECTION-CONVERGE.md):
# .github v3.55.0 (f45e1d3) changed the vocabulary source, so pr-audit@1, signals@1 and
# strategic-value@1 were re-produced there with unchanged profile and compose digests.
# Amended 2026-12-11 (lane AUTO-REBIND, docs/campaigns/convergence-12-10/lanes/
# AUTO-REBIND-PRESTAGE.md): technical-coordination@2 and cursor-governance-operating-plane@3
# are successors the owner admitted in .github v3.56.0 (ADR-047, in force from 8dfbd788), so
# they pin that admission's revision; their bindings hold those admission records, and the
# check below still requires the recorded digests to equal the lock's.
# Amended 2026-12-13 (lane ARCH-INTEL-RELOCK, docs/campaigns/cg-consolidation-12-11/lanes/
# ARCH-INTEL-RELOCK.md): .github v3.57.1 (admission 3d8e88c6, #385/#396) renamed the gate-sdk
# technology to gate-sdk-transport, so architecture-intelligence@1 was re-produced there with
# unchanged projection and compose digests; its binding holds both admission records.
# Amended 2026-12-13 (lane AUTONOMY-PROJECTION-REBIND, docs/campaigns/cg-consolidation-12-11/lanes/
# AUTONOMY-PROJECTION-REBIND.md): technical-coordination@3 and autonomy@1 are successors the owner
# admitted in .github v3.59.0 (ADR-051, in force at bf6016cb); TC@2's 8dfbd788 entry is replaced.
# Amended 2026-12-13 (lane PINNED-SIBLING-MATERIALIZE): with the admission loader repaired, the
# admitted head resolves to .github v3.60.0 (a30491ef) instead of falling back to v3.56.0, and
# evidence-provenance@1's selected artifact_model changed after acbd296, so it was re-produced at
# that admission with unchanged profile and compose digests; its binding holds both records.
# Amended 2026-12-20: .github v3.61.0 and v3.62.0 (admitted at 218057b0, #434) changed the
# receipt_catalog and vocabulary sources (and artifact_model, as pr-audit@1 selects it), so
# pr-audit@1, evidence-provenance@1 and cursor-governance-operating-plane@3 were re-produced at
# that admission with unchanged profile and compose digests; their bindings hold the admission
# records. They were NOT_CURRENT_AT_ADMITTED_HEAD once v3.62.0's admission evidence reached main.
# Amended 2026-12-24 (campaign STRATEGIC-PLANNER-ACTIVATION-01; lane PLANNER-SUCC-PRESTAGE, CTO
# answer Q5, docs/campaigns/convergence-12-10/lanes/PLANNER-SUCC-PRESTAGE.md):
# strategic-planner-value@2 exists only from .github v3.55.0, which the owner admitted by ADR-046
# (Quantum-L9/.github#349, merged at 88f6f96c), so its bundle pins that admission's revision; its
# binding holds both admission records and the digest-equality check below is unchanged.
# Amended 2026-12-26 (campaign STRATEGIC-PLANNER-ACTIVATION-01): .github v3.63.0 (admitted at
# 1a98aa83, #461) changed sources that architecture-intelligence@1, architecture@1,
# capabilities-dependencies@1 and evidence-provenance@1 select, so they were re-produced at
# that admission with unchanged profile and compose digests. Planner mode was BLOCKED until then.
# Amended 2026-12-26 (same campaign): .github v3.64.0 (#469) brings Strategic Plan initialization,
# full digest coverage, the Current Meta View source and the Strategic Authority reference, so
# those four, strategic-planning-context@2, contracts-conformance@2, strategic-metacognition@2,
# strategic-planner-value@2 and cursor-governance-operating-plane@3 were re-produced at its merge.
# Amended 2026-12-29: .github v3.65.0 (admitted by #488, merge ffaac6b0) changed the
# capability_resolution rules that architecture-intelligence@1 and capabilities-dependencies@1
# select, so both were re-produced with unchanged profile and compose digests. The revision is the
# approved subject commit, not the merge: main already held the v3.66.0 candidate, and the
# verifier's currency_basis reads admitted law only.
# Amended 2026-12-29: .github v3.66.0 (admitted by #492, merge 6f4ab2cf) changed the
# product_topology rules and the transport technologies that architecture-intelligence@1 and
# architecture@1 select, so both were re-produced with unchanged profile and compose digests.
# Added 2026-12-30: the five domain successors l9.domain-consumer-binding/pr-audit@2 requires,
# produced at .github v3.68.0's admission (#489, merge 88661a00). Four were admitted by v3.65.0
# (#488) and contracts-conformance@3 by v3.68.0; each binding holds its own admission record.
# Amended 2026-12-30: .github v3.68.1 (#510) and v3.68.2 (#512, merge 933c2f6c) each registered one
# organization repository, and architecture-intelligence@1 selects the repository registry, so it
# was re-produced with unchanged profile and compose digests.
# Any other bundle still pins the admitted head exactly.
REPINNED = {
    "l9.projection/architecture@2": (
        "88661a0046a74e68e851e304c8ec22bc647507db",
        "governance/projection-bindings/architecture-v2.yaml",
    ),
    "l9.projection/governance@2": (
        "88661a0046a74e68e851e304c8ec22bc647507db",
        "governance/projection-bindings/governance-v2.yaml",
    ),
    "l9.projection/evidence-provenance@2": (
        "88661a0046a74e68e851e304c8ec22bc647507db",
        "governance/projection-bindings/evidence-provenance-v2.yaml",
    ),
    "l9.projection/capabilities-dependencies@2": (
        "88661a0046a74e68e851e304c8ec22bc647507db",
        "governance/projection-bindings/capabilities-dependencies-v2.yaml",
    ),
    "l9.projection/contracts-conformance@3": (
        "88661a0046a74e68e851e304c8ec22bc647507db",
        "governance/projection-bindings/contracts-conformance-v3.yaml",
    ),
    "l9.projection/strategic-metacognition@2": (
        "bd9cf6641f8cd11837c5abce220381539e862227",
        "governance/projection-bindings/strategic-metacognition.yaml",
    ),
    "l9.projection/contracts-conformance@2": (
        "bd9cf6641f8cd11837c5abce220381539e862227",
        "governance/projection-bindings/contracts-conformance.yaml",
    ),
    "l9.projection/strategic-planning-context@2": (
        "bd9cf6641f8cd11837c5abce220381539e862227",
        "governance/projection-bindings/strategic-planning-context.yaml",
    ),
    "l9.projection/architecture@1": (
        "6f4ab2cfd6956353335612ba3ede6789233ff58d",
        "governance/projection-bindings/architecture.yaml",
    ),
    "l9.projection/capabilities-dependencies@1": (
        "754f2f24402dcdb96a2bb7171f66ebe0edf95853",
        "governance/projection-bindings/capabilities-dependencies.yaml",
    ),
    # AUDITOR-REBIND-REPIN: auditor-execution@2 is the successor the owner admitted in v3.55.0
    # (ADR-046, Quantum-L9/.github#349 merged at 88f6f96c); its binding records that admission.
    # The bundle is cut from a later release (v3.70.0); the admission did not move.
    "l9.projection/auditor-execution@2": (
        "3b27df0db74b90e031eb4a4b31ca0bca5f26b01f",
        "governance/authority-bindings/auditor-execution.yaml",
    ),
    "l9.projection/evidence-provenance@1": (
        "bd9cf6641f8cd11837c5abce220381539e862227",
        "governance/projection-bindings/evidence-provenance.yaml",
    ),
    "l9.projection/architecture-intelligence@1": (
        "3b27df0db74b90e031eb4a4b31ca0bca5f26b01f",
        "skills/l9-global-architect/integrations/ARCHITECTURE_INTELLIGENCE_BINDING.yaml",
    ),
    "l9.projection/technical-coordination@3": (
        "bf6016cbb0fec687c3c327c2ef1c1cdc77800c01",
        "governance/projection-bindings/technical-coordination.yaml",
    ),
    "l9.projection/autonomy@1": (
        "bf6016cbb0fec687c3c327c2ef1c1cdc77800c01",
        "governance/projection-bindings/autonomy.yaml",
    ),
    "l9.projection/cursor-governance-operating-plane@3": (
        "3b27df0db74b90e031eb4a4b31ca0bca5f26b01f",
        "governance/authority-bindings/operating-plane-v2.yaml",
    ),
    "l9.projection/identity-attribution@1": (
        "7ed3ac561c24443b4d687511beab8be940ef527f",
        "governance/projection-bindings/identity-attribution.yaml",
    ),
    "l9.projection/pr-audit@1": (
        "218057b03a76f7af51cf51f5cc647831b1de772e",
        "governance/projection-bindings/pr-audit.yaml",
    ),
    "l9.projection/signals@1": (
        "f45e1d3407ef0a21f407f4eb82ccff349b70a17a",
        "governance/projection-bindings/signals.yaml",
    ),
    "l9.projection/strategic-value@1": (
        "f45e1d3407ef0a21f407f4eb82ccff349b70a17a",
        "governance/projection-bindings/strategic-value.yaml",
    ),
    "l9.projection/strategic-planner-value@2": (
        "3b27df0db74b90e031eb4a4b31ca0bca5f26b01f",
        "governance/projection-bindings/strategic-planner-value.yaml",
    ),
}


@pytest.mark.parametrize("profile", sorted(_driver().BUNDLES))
def test_each_produced_lock_pins_the_admitted_head_and_compiler(profile: str) -> None:
    produced = _produced()
    lock = json.loads((produced[profile] / "bundle.lock.json").read_text(encoding="utf-8"))
    assert lock["projection_profile"]["ref"] == profile
    revision = _admitted_revision()
    if profile in REPINNED:
        revision, binding_rel = REPINNED[profile]
        decisions = (_yaml(binding_rel).get("admission") or {}).get("decisions") or []
        admitted = {d["candidate_ref"]: d["candidate_digest"] for d in decisions}
        # The re-pin carries no new admission: the profile digest is the one already admitted.
        assert admitted[profile] == lock["projection_profile"]["digest"]
        if lock.get("composition_profile"):
            composition = lock["composition_profile"]
            assert admitted[composition["ref"]] == composition["digest"]
    assert lock["authority"] == {
        "repository": "Quantum-L9/.github",
        "revision": revision,
    }
    producer = lock["producer"]
    assert producer["compiler"] == "l9-semantic-compiler"
    assert producer["revision"] == COMPILER_REVISION
    assert producer["version"] == COMPILER_VERSION


def test_the_contracts_conformance_lock_pins_the_v2_digests() -> None:
    lock = json.loads(
        (REPO / "generated/governance/domain_contracts_conformance/bundle.lock.json").read_text(
            encoding="utf-8"
        )
    )
    assert lock["projection_profile"] == {"ref": V2, "digest": V2_DIGEST}
    assert lock["composition_profile"] == {"ref": COMPOSE_V2, "digest": COMPOSE_V2_DIGEST}


@pytest.mark.parametrize("profile", sorted(_driver().BUNDLES))
def test_each_produced_bundle_matches_its_lock_byte_for_byte(profile: str) -> None:
    directory = _produced()[profile]
    lock = json.loads((directory / "bundle.lock.json").read_text(encoding="utf-8"))
    # Domain bundles carry a composed view; role-projection bundles have components only.
    entries = [*lock["components"], *([lock["composed"]] if lock.get("composed") else [])]
    assert entries, profile
    for entry in entries:
        raw = (directory / entry["path"]).read_bytes()
        assert "sha256:" + hashlib.sha256(raw).hexdigest() == entry["sha256"], entry["path"]


# --- 5. stale, mismatched or un-admitted fails closed -------------------------------------


@pytest.fixture
def authority(tmp_path: Path) -> tuple[Path, str]:
    root = tmp_path / "authority"
    root.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    (root / "README.md").write_text("fixture\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(root), "add", "README.md"], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "-c",
            "user.email=t@example.com",
            "-c",
            "user.name=t",
            "commit",
            "-q",
            "-m",
            "fixture",
        ],
        check=True,
    )
    head = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()
    return root, head


def _subject(digest: str = V2_DIGEST) -> list[dict[str, str]]:
    return [
        {
            "ref": V2,
            "digest": digest,
            "catalog": "semantics/projection_profiles.yaml",
            "collection": "projection_profiles",
        }
    ]


@pytest.mark.parametrize(
    ("mutate", "expected"),
    [
        (lambda r: r.update(candidate_digest=V1_DIGEST), "ADMISSION_DECISION_SUBJECT_MISMATCH"),
        (lambda r: r.update(decision="rehearsal"), "ADMISSION_DECISION_NOT_ADMIT"),
    ],
    ids=["stale-digest", "not-admitted"],
)
def test_a_stale_or_unadmitted_v2_record_fails_closed(
    authority: tuple[Path, str], mutate, expected: str
) -> None:
    root, head = authority
    record = dict(_decisions()[V2])
    mutate(record)
    result = _resolver().resolve_admission(
        root, revision=head, main_tip=head, subjects=_subject(), decisions=[record]
    )
    assert (result["status"], result["reason"]) == ("NOT_ADMITTED", expected), result


def test_a_bound_digest_that_differs_from_the_record_fails_closed(
    authority: tuple[Path, str],
) -> None:
    root, head = authority
    result = _resolver().resolve_admission(
        root,
        revision=head,
        main_tip=head,
        subjects=_subject(V1_DIGEST),
        decisions=[dict(_decisions()[V2])],
    )
    assert (result["status"], result["reason"]) == (
        "NOT_ADMITTED",
        "ADMISSION_DECISION_SUBJECT_MISMATCH",
    ), result


@pytest.mark.parametrize("mode", ["cto", "architect"])
def test_a_mode_naming_a_different_version_than_the_binding_fails_closed(
    tmp_path: Path, mode: str
) -> None:
    source = REPO / f"governance/{mode}-mode/MODE.yaml"
    text = source.read_text(encoding="utf-8")
    assert f"ref: {V2}" in text
    swapped = tmp_path / "MODE.yaml"
    swapped.write_text(text.replace(f"ref: {V2}", f"ref: {V1}"), encoding="utf-8")
    with pytest.raises(projection_mode.ContractError, match="BINDING_REF_MISMATCH"):
        projection_mode.ProjectionMode(mode).load_contract(swapped)
