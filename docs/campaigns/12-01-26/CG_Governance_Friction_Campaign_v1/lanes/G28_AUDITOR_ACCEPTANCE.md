# Lane G28: auditor acceptance (red test first)

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G28`; builder lane-e. Auditor: lane-h (AUDITOR-2), on the CTO's
  directive of 2026-12-01.
- Spec: [`G28_CONTRACTS_CONFORMANCE_V2_REBIND.md`](G28_CONTRACTS_CONFORMANCE_V2_REBIND.md) and its 2026-12-01
  amendments (scope widened to re-producing the bundles; no fabricated admission).
- **Revision 2 (2026-12-01): master ruling relayed by the CTO.** G28 re-produces **all 14** `generated/governance`
  bundles, `architecture_intelligence` included, which the spec's amendments had excluded. No bundle may stay
  STALE against the admitted authority. This replaces the "13 of 14" decision and the exclusion test of
  revision 1.
- Red base: `main` @ `828f056e02311a8ca3f6138b6c415b4b2ad0e6f7`.
- The builder creates `tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py` **byte-for-byte** from
  the block below (sha256 `511677a0d41e59155c1137d27ab90b8771235b20a8a8087325865603e896f284`) and never edits it.
  It lives here because a red test in the tree fails the `make pr` gate. `tests/ops/autonomy` is in
  `REPO_TEST_FAST_PATHS`, so it runs on every pull request.

## Digests

The auditor re-derived both digests at the CTO's candidate head `13262400b8061a8e6ab94c1393f052d25ab6efd9`, using
`verify_canonical_binding.content_digest` over the catalog entries in `semantics/projection_profiles.yaml` and
`semantics/composition_profiles.yaml`. Both equal the spec's values:

| Subject | Digest |
|---|---|
| `l9.projection/contracts-conformance@2` | `sha256:9d403d41c7dfabf9c29eb8e53a20c6056a565f54a8846c6aeef2c91b36ab38df` |
| `l9.compose/contracts-conformance@2` | `sha256:a7f9598045a7e04e053f33bdf6f312f0ec46afe382ed5f72860cf70d588387ce` |

Compiler: `l9-semantic-compiler` 0.10.0 at `eeac5d28f9f1a44e72287190b9087d06aeb4d574`.

## What it encodes

| CTO directive | Tests |
|---|---|
| No `@1` contracts-conformance binding remains, except what the spec keeps | `test_no_contracts_conformance_v1_reference_remains_outside_history`: `git grep` finds `contracts-conformance@1` only in the campaign pack and in the strategic-plan migration note, which the spec leaves as history |
| Every consumer re-binds to `@2` | <ul><li>the binding's `input.authority`: refs, digests and both payload schemas</li><li>the CTO and architect `MODE.yaml` selections</li><li>the Cursor host binding</li><li>the coding-agent digest pin</li><li>the driver table: `@2` → `l9.compose/contracts-conformance@2`, same directory</li><li>the trusted-replay matrix</li><li>the `lcto.md` and `architect.md` tables</li></ul> |
| The admission is the owner's | `test_the_v2_admission_records_are_owner_admissions`: exactly the two `@2` records, each with `decision: admit`, the admitted digests, one shared 40-hex `admitted_revision`, and an `authority_ref` in the ADR-043 owner shape ("Quantum-L9/.github ADR-043, admitted by the repository owner on … governed session …") |
| All 14 bundles re-produced, none excluded (revision 2) | <ul><li>`test_all_fourteen_bundles_are_produced_none_excluded`: the driver declares no exclusion, its `BUNDLES` table has 14 entries including `architecture-intelligence@1`, and they are exactly the 14 bundle directories on disk</li><li>`test_trusted_replay_covers_every_driver_bundle_exactly`: the replay matrix equals the driver table, as (directory, profile) pairs</li></ul> |
| Every lock pins the admitted head, the compiler and the digests | for each of the 14 bundles: `authority.revision` equals the records' `admitted_revision`, and the producer is `l9-semantic-compiler` 0.10.0 at `eeac5d28…`. The contracts-conformance lock also pins both `@2` digests. |
| Byte-identical | each bundle's files match its lock byte for byte: the sha256 of every component, and of the composed view where the bundle has one |
| A stale or mismatched digest fails closed | through the real resolver `verify_canonical_binding.resolve_admission`, fed the committed `@2` record: <ul><li>a stale record digest: `ADMISSION_DECISION_SUBJECT_MISMATCH`</li><li>a bound digest different from the record: `ADMISSION_DECISION_SUBJECT_MISMATCH`</li><li>a decision other than `admit`: `ADMISSION_DECISION_NOT_ADMIT`</li></ul> |
| MODE and binding disagree, fail closed | through `ProjectionMode(...).load_contract`: a CTO or architect `MODE.yaml` that names a different version than the binding raises `BINDING_REF_MISMATCH` |

**Green is reachable for the record and fail-closed tests.** On a scratch copy of the tree, the binding's
`input.authority` ref was changed to `@2`, two owner-shaped `@2` records were added, and both modes were
switched to `@2`. The owner-admission test and the five fail-closed tests then passed (6 passed). The copy was
restored, and nothing from it is published.

## Can `architecture_intelligence` be encoded the same way? (CTO addendum)

It is encoded the same way: it gets the same lock-pin, byte-for-byte and replay rows as the other 13. Whether the
builder can turn those rows green depends on `.github`, not on this repository.

- The spec's 05:10Z amendment records that `l9.compose/architecture-intelligence@1` fails `AMBIGUOUS_SEMANTICS`.
  The id `gate-sdk` is declared twice, with different content.
- At the candidate head `13262400b8061a8e6ab94c1393f052d25ab6efd9` that duplicate is still present:
  - `semantics/repository_registry.yaml:418` declares `id: gate-sdk` as a repository coordinate
    (`Quantum-L9/Gate_SDK`, class `l9.repository-class/l9@1`).
  - `semantics/technology_capabilities.yaml:86` declares `id: gate-sdk` as a transport capability
    (`class: transport`, provides `gate_routed_transport`, `TransportPacket`, `gate_client_surface`).
- The committed bundle today pins `.github` `dd780b957b301acf5443013708105b7a76e3aa7b`, from before the duplicate.
- Unless the admitted head resolves the duplicate (a `.github` change, routed to the `.github` CTO), the driver
  cannot produce this bundle at that head. Its lock-pin row then stays red, which is the master's "no bundle stays
  STALE" condition working as intended.
- The auditor did not run the compiler for this bundle: this session has no `l9-semantic-compiler` installed. The
  refusal itself is the builder's recorded fact, and the auditor re-checked only the source lines above.

## Not encoded (for the CTO)

1. **Trusted replay itself.** Replay needs the compiler at `eeac5d28` and the authority checkout at the admitted
   head. The test covers the replay matrix and the byte integrity of each bundle against its lock. The auditor runs
   the actual replay (`produce_projection_bundle.py --profile … --check` for each of the 14) at audit time.
2. **Placeholder `authority_ref`.** This is OPEN finding (b) of the 05:59Z rehearsal: the shared resolver admits any
   non-empty `authority_ref` that has `decision: admit`. The test checks that the committed text has the ADR-043
   owner shape, but it cannot prove a person wrote it. The fix owner sits with the master.
3. **"The admitted `@1` pair that the spec keeps unchanged".** Read as the history the spec keeps: the
   strategic-plan migration note and the campaign pack. Spec step 3 replaces the two `@1` admission records with
   the `@2` ones, because `test_architect_mode` requires the decision set to equal the binding's pins. This reading
   is open as a CTO-QUESTION.
4. **The `@1`-pinned clone test** (an `@1` clone against an `@2` main reports ACTIVE on `@1`) belongs to the
   builder and is already written on the G28 branch, per the spec's first amendment.

## Red output on `828f056e02311a8ca3f6138b6c415b4b2ad0e6f7`

`.venv/bin/python -m pytest -q tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py`. The 16 tests that
pass are the byte-for-byte controls for the 14 bundles, the all-14 check and the replay-matrix check. Today's
bundles already match their own locks, the driver has no exclusion, and the matrix equals the driver table.

```text
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_no_contracts_conformance_v1_reference_remains_outside_history
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_the_binding_names_the_v2_profile_and_composition
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_modes_and_the_cursor_host_select_v2[governance/cto-mode/MODE.yaml-selection]
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_modes_and_the_cursor_host_select_v2[governance/architect-mode/MODE.yaml-selection]
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_modes_and_the_cursor_host_select_v2[governance/host-bindings/cursor.yaml-None]
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_the_coding_agent_digest_pin_is_v2
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_the_driver_table_produces_v2_into_the_same_directory
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_trusted_replay_replays_the_v2_bundle
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_the_human_tables_name_v2[commands/lcto.md]
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_the_human_tables_name_v2[commands/architect.md]
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_the_v2_admission_records_are_owner_admissions
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_each_produced_lock_pins_the_admitted_head_and_compiler[l9.projection/architecture-intelligence@1]
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_each_produced_lock_pins_the_admitted_head_and_compiler[l9.projection/architecture@1]
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_each_produced_lock_pins_the_admitted_head_and_compiler[l9.projection/capabilities-dependencies@1]
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_each_produced_lock_pins_the_admitted_head_and_compiler[l9.projection/coding-agent-execution@1]
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_each_produced_lock_pins_the_admitted_head_and_compiler[l9.projection/contracts-conformance@1]
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_each_produced_lock_pins_the_admitted_head_and_compiler[l9.projection/cursor-governance-operating-plane@2]
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_each_produced_lock_pins_the_admitted_head_and_compiler[l9.projection/evidence-provenance@1]
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_each_produced_lock_pins_the_admitted_head_and_compiler[l9.projection/governance@1]
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_each_produced_lock_pins_the_admitted_head_and_compiler[l9.projection/identity-attribution@1]
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_each_produced_lock_pins_the_admitted_head_and_compiler[l9.projection/pr-audit@1]
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_each_produced_lock_pins_the_admitted_head_and_compiler[l9.projection/signals@1]
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_each_produced_lock_pins_the_admitted_head_and_compiler[l9.projection/strategic-planning-context@2]
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_each_produced_lock_pins_the_admitted_head_and_compiler[l9.projection/strategic-value@1]
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_each_produced_lock_pins_the_admitted_head_and_compiler[l9.projection/technical-coordination@1]
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_the_contracts_conformance_lock_pins_the_v2_digests
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_a_stale_or_unadmitted_v2_record_fails_closed[stale-digest]
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_a_stale_or_unadmitted_v2_record_fails_closed[not-admitted]
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_a_bound_digest_that_differs_from_the_record_fails_closed
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_a_mode_naming_a_different_version_than_the_binding_fails_closed[cto]
FAILED tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py::test_a_mode_naming_a_different_version_than_the_binding_fails_closed[architect]
31 failed, 16 passed in 1.24s
```

## TEST (verbatim: create `tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py`)

````python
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
4. Every produced bundle lock pins that admitted revision, compiler ``eeac5d28`` 0.10.0, and its
   own bytes, for all 14 bundles (master ruling: architecture_intelligence included, none
   excluded, none left STALE).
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
COMPILER_REVISION = "eeac5d28f9f1a44e72287190b9087d06aeb4d574"
COMPILER_VERSION = "0.10.0"
EXCLUDED_PROFILE = "l9.projection/architecture-intelligence@1"  # the spec once excluded it
BINDING = REPO / "governance/projection-bindings/contracts-conformance.yaml"
THIS_FILE = "tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py"
# History the spec keeps unchanged, and the campaign pack that records the lane.
V1_ALLOWED = ("docs/campaigns/", "skills/l9-strategic-plan/references/l9-consumer-binding.md")
FULL_SHA = re.compile(r"^[0-9a-f]{40}$")


def _yaml(rel: str) -> dict:
    return yaml.safe_load((REPO / rel).read_text(encoding="utf-8")) or {}


def _binding() -> dict:
    return yaml.safe_load(BINDING.read_text(encoding="utf-8")) or {}


def _decisions() -> dict[str, dict]:
    records = (_binding().get("admission") or {}).get("decisions") or []
    return {r.get("candidate_ref"): r for r in records if isinstance(r, dict)}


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
        if path != THIS_FILE and not any(path.startswith(allowed) for allowed in V1_ALLOWED)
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
    assert V2 in refs, (rel, sorted(refs))
    assert V1 not in refs, rel


def test_the_coding_agent_digest_pin_is_v2() -> None:
    text = (REPO / "governance/authority-bindings/coding-agent-domain-binding.yaml").read_text(
        encoding="utf-8"
    )
    assert f"{V2}: {V2_DIGEST}" in text
    assert V1 not in text


def test_trusted_replay_covers_every_driver_bundle_exactly() -> None:
    """All 14 bundles are replayed, each under the profile the driver produces it from."""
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


def test_all_fourteen_bundles_are_produced_none_excluded() -> None:
    """Master ruling (2026-12-01): G28 re-produces all 14, architecture_intelligence included."""
    driver = _driver()
    assert not getattr(driver, "EXCLUDED", None), "no bundle may stay STALE by exclusion"
    produced = _produced()
    assert len(produced) == 14, sorted(produced)
    assert EXCLUDED_PROFILE in produced
    on_disk = {p.parent.name for p in (REPO / "generated/governance").glob("*/bundle.lock.json")}
    assert on_disk == {d.name for d in produced.values()}, sorted(on_disk)


@pytest.mark.parametrize("profile", sorted(_driver().BUNDLES))
def test_each_produced_lock_pins_the_admitted_head_and_compiler(profile: str) -> None:
    produced = _produced()
    lock = json.loads((produced[profile] / "bundle.lock.json").read_text(encoding="utf-8"))
    assert lock["projection_profile"]["ref"] == profile
    assert lock["authority"] == {
        "repository": "Quantum-L9/.github",
        "revision": _admitted_revision(),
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
````
