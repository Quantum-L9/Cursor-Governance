# Lane ARC-G — one authoritative grammar per identity (CG-ARC-01 MD-01/MD-02/MD-03, D5)

Repository: `Quantum-L9/Cursor-Governance`. Base: `origin/main` @ `59302a8`.
Authority: master CTO relay of operator direction for CG-ARC-01 r3.2 (D5, D7).
No merge authority.

Governing law: `l9.projection/coding-agent-execution@1` (bundle `@acbd296b0714`,
`.github` `origin/main` @ `aa10386`) — L9-OWNER-001 (one authoritative owner per
canonical concept; mirroring does not create a competing source) and
L9-DERIVED-001 (derived artifacts do not become canonical).

## Problem (census lanes.L6, CG@59302a8)

| Local file | Upstream (`Quantum-L9/.github`) | Defect |
|---|---|---|
| `schemas/org-invariants.schema.json` | `policies/org-invariants.schema.json` | Same `$id`, different grammar (consumer: `canonical` const false, pinned `canonical_source` with `revision`, `payload_sha256`, `signature_status`, `admission`). |
| `governance/ASSERTION_TYPES.yaml` | `policies/ASSERTION_TYPES.yaml` | Same `registry_id` and body; only the header differs. |
| `releases/POLICY_RELEASE.schema.yaml` | `policies/POLICY_RELEASE.schema.yaml` | Same `$id`. Byte-identical to upstream at the pinned revision `ec3f5c67`; upstream `be0bf9c` later made `signing_or_attestation` required. |

## Change

D5: `.github` is canonical; Cursor-Governance keeps only derived consumer
artifacts, each with a distinct identity.

1. Consumer identities in a CG-owned namespace:
   - `https://quantum-l9.github.io/schemas/cursor-governance/consumer-mirror/org-invariants.schema.json`
   - `https://quantum-l9.github.io/schemas/cursor-governance/consumer-mirror/org-policy-release.schema.json`
   - `cursor-governance.consumer-mirror.org-invariant-assertions`

   Constraints of every grammar are unchanged.
2. Each kept copy carries a derived-artifact header (`x-l9-derived-artifact` in
   the two schemas, `metadata.derived_artifact` in the registry) naming the
   upstream repository, path, revision `ec3f5c6734530a3a90438a80827ebd8edd876734`
   (the revision the `ORG_INVARIANTS.yaml` mirror pins) and the SHA-256 of the
   upstream bytes at that revision.
3. `ops/scripts/validate_org_policy.py` enforces the consumer identities and the
   derived headers (`SCHEMA_IDENTITY_NOT_CONSUMER`,
   `RELEASE_SCHEMA_IDENTITY_NOT_CONSUMER`,
   `ASSERTION_REGISTRY_IDENTITY_NOT_CONSUMER`, `DERIVED_HEADER_MISSING`,
   `DERIVED_HEADER_INVALID`).

## CTO directive: the release-schema copy is not the release schema

The `.github` Foundation CTO accepted D5 on condition that the local
`releases/POLICY_RELEASE.schema.yaml` (optional `signing_or_attestation`) is
never read as the release schema. The copy therefore:

- (a) carries the consumer-mirror `$id`, not the upstream one;
- (b) declares `release_schema: false` and a `governing_schema` block naming the
  canonical `Quantum-L9/.github` `policies/POLICY_RELEASE.schema.yaml`, revision
  `aa10386465ed4945be11b1ce4c37678c8219fd39`, sha256
  `6256b1f82710c0b48220a18b4f1346b263576dfb51c7991dcdda6be7d8b11094`;
  the validator rejects a copy without them (`RELEASE_SNAPSHOT_CLAIMS_AUTHORITY`,
  `RELEASE_SNAPSHOT_GOVERNOR_MISSING`);
- (c) is read by no consumer as the release schema: the only code reader is the
  shape/identity validator, which has no JSON Schema engine. Pinned by
  `ReleaseSnapshotIsNotTheReleaseSchemaTests`.

## Audit remediation (F1, audit FAIL at `1b88f146`)

The digest fields were format-checked only, so a wrong digest passed. The
validator now pins `DERIVED_UPSTREAM_SHA256` (per kind, at `ec3f5c67`) and
`GOVERNING_RELEASE_SCHEMA_REVISION` / `GOVERNING_RELEASE_SCHEMA_SHA256`
(`aa103864`, `6256b1f8…`) and fails on any other value. The auditor's
`tests/org_policy/test_grammar_identity_digest_audit.py` is committed unchanged
(sha256 `3a4cf0aaabbfe0073139e2c541a122cf94bd5cb2e922aa93813ee51ab0a3af0c`).
`tests/org_policy` is appended to `Repo.mk` `REPO_TEST_FAST_PATHS`, so the
required `Analyze (central Core)` check collects it, and leaves the P-CI
shrink-only uncollected allowlist.

## Retirement decision

Nothing is retired. `validate_org_policy.py` (run by
`.github/workflows/validate-org-policy.yml`) reads all three local files, and
they belong to the ORG_INVARIANTS control set, canonical through 4.0.0 (D1).
Retirement stays blocked until that validator reads the upstream or derived form
from a verified source.

Consumers load these files by path, not by identity, so `biome.json`,
`ORG_INVARIANTS.yaml` (`validation_contract.schema.required_path`) and the
workflow path filters need no change. `ORG_INVARIANTS.yaml` is not edited.

## Acceptance criteria

- [x] The consumer org-invariants schema has a `$id` distinct from the upstream
      `policies/org-invariants.schema.json` `$id`, and no tracked file names an
      upstream identity except the witness test that rejects it
      (`test_no_tracked_file_names_an_upstream_identity`).
- [x] `validate_org_policy.py` and the validate-org-policy workflow load the
      schema under its new identity (`$id` enforced), and their tests pass.
- [x] Positive witness: the consumer schema validates the consumer
      `ORG_INVARIANTS.yaml` mirror.
- [x] Negative witness: the consumer schema rejects an upstream-canonical
      document (`canonical: true`), both the rebuilt upstream form and a
      `canonical: true` flip alone.
- [x] Negative witness: the upstream identities do not resolve to any local
      schema through a `referencing` registry built from the local files.
- [x] Each kept ASSERTION_TYPES / POLICY_RELEASE copy carries a derived-artifact
      header naming the upstream path, revision and digest.
- [x] The release-schema copy names the governing canonical schema (b) and is
      read by no consumer as the release schema (c), each pinned by a test.
- [x] No existing test is skipped, weakened, or deleted.

Witnesses: `tests/org_policy/test_grammar_identity.py`.

## Open item for the CTO

`releases/POLICY_RELEASE.schema.yaml` is now honestly labelled as a snapshot at
`ec3f5c67`, but upstream `be0bf9c` is stronger (signature and attestation block
required). Moving the snapshot forward is a pin bump of the whole mirror
(`CONSUMER_SOURCE_REVISION`), which belongs to whichever lane owns the mirror
pin, not to this lane.
