# GMP-132

**Task:** Reuse revision-bound verified Foundation admission evidence across projection activation
**Tier:** RUNTIME

## TODOs

- T1: skills/l9-coding-agent/scripts/admission_evidence.py REPLACE Add revision-bound admission evidence store used by the shared verifier
- T1.2: skills/l9-coding-agent/scripts/verify_canonical_binding.py REPLACE Add revision-bound admission evidence store used by the shared verifier
- T2: tests/skills/l9_coding_agent/test_admission_evidence_reuse.py REPLACE Add negative and reuse tests for admission evidence

## Corrective run: Founder PR audit findings (campaign MASTER-CONT-2026-12-14, WP5)

| Finding | Repair | Regression test |
|---|---|---|
| F1: the batch reader has no read deadline | `read_live_object` reads the `cat-file --batch` pipe through `select()` under `BATCH_READ_DEADLINE_S` (30 s, the one-shot fallback's bound). A stalled reader is killed and answers status 124; the verifier reports `AUTHORITY_OBJECT_UNREADABLE`. | `test_stalled_batch_reader_is_bounded_by_its_deadline`, `test_batch_reader_answers_consecutive_objects_exactly` |
| F2: warm verification does not re-prove that authority objects are still readable | A reused release classification re-reads the release record and admission commit, hash-verified (`_reprove_release`). Source, registry, catalog, subject and ADR bytes are read live on every activation. | `test_warm_activation_reproves_the_release_record_is_readable`, `test_warm_activation_reproves_source_objects_are_readable` |
| F3: an HMAC seal is not proof of authority | Reuse is limited to two derivations: the historical release reconstruction, and the selection comparison of a changed source. Content-currency, registered-path, subject, prose ADR acceptance and bundle-verification records are no longer read. A reused admitted head must be corroborated by the authority's own live decision packets, or the full evaluation runs. The store and key must be owner-only (dir 0700, key and records 0600, euid-owned, no symlinks). | `test_sealed_record_cannot_pin_consumers_to_an_older_admission`, `test_sealed_record_cannot_override_a_live_refusing_packet`, `test_store_writable_by_another_account_is_not_trusted`, `test_bundle_verification_is_never_answered_by_stored_evidence` |

All seven new or rewritten tests fail on the unfixed head 358eb9de; the framing test passes on both. The F1 test failed there on the missing deadline constant, so the hang itself was shown separately with a stand-in `git` whose batch reader never answers. The old reader was still blocked at the 30 s wall-clock kill. The new reader answered status 124 in 0.50 s.

### Trust boundary after the repair

The seal shows only that this account's verifier wrote a record. A record may save a derivation over content-addressed inputs bound in its key: the authority tree, resolver, release-records tree, verifier, and, for selection, the source blob. Authority is never read from a record.

Correction (audit finding F-admissionreuse-01): the residual first recorded here was wrong. It said a sealed classification for a packetless release could only concern a legacy release below the cutover. In fact any release folder without a decision packet was exposed, including a CANDIDATE above the cutover. `_reprove_release` accepted an empty decision list, and the fallback evaluation answered `release_status` and `admission_commit` from sealed records. A record sealed with the store's own key could therefore make a packetless CANDIDATE the admitted head with zero reconstructions.

Repair: a stored classification is honored only for a release that keeps exactly one decision packet, and that packet must say `admit` (L9-ADMISSION-001). The stored commit must also be the unique commit that main's first-parent history recorded adding that packet (`_packet_admission_commit`). This applies to the reused admitted head (`_reprove_release`), to the reused packet-path status (`_packet_admission_reused`), and to the bound resolver's per-release answers (`_corroborate_reuse`). Any other release, legacy or candidate, is classified in full by the authority's own resolver on every activation. Regression tests: `test_sealed_record_cannot_promote_a_packetless_release`, `test_sealed_release_classification_cannot_promote_a_packetless_release`, `test_sealed_record_cannot_move_the_admission_commit`, `test_packetless_legacy_release_is_evaluated_in_full_every_time`.

Audit finding F-admissionreuse-03: git reads that name a mutable ref (`refs/remotes/origin/main`, the ancestry check against each tracking ref, `--is-shallow-repository`) are no longer served from the in-process git-result cache. Regression test: `test_ref_reads_are_live_within_one_process`.

After this repair, the measurement used `ops/scripts/operating_plane_v2_projection.py --mode admitted` against a copy of `.github` @56e0bb25, whose admitted head is a v3.x packet release. The cold run took 61.7 s, with 2 reconstructions and 6 stored records. The warm run took 2.5 s, with 3 reused records, 0 refused and 0 reconstructions. Both runs produced byte-identical JSON (`ADMITTED_AND_SOURCE_CURRENT`).

Remaining residual: the decision packet itself, not the store, now bounds reuse. `L9_PROJECTION_DEEP_VERIFY=1` still recomputes everything.

### Cold vs warm activation

Measured with `ops/scripts/coding_projection_status.py --format json` against the same authority checkout (`.github` @56e0bb25, bundle @acbd296b). Each round empties the store, then runs once cold and once warm.

| Head | Cold (3 rounds) | Warm (3 rounds) | Warm reuse / reconstructions |
|---|---|---|---|
| 358eb9de (before repair) | 53.2 / 53.5 / 54.7 s | 1.24 / 1.03 / 1.18 s | reused 12, reconstructions 0 |
| repaired | 58.8 / 58.8 / 53.9 s | 1.76 / 1.44 / 1.59 s | reused 1, reconstructions 0 |

Every run reported `ADMITTED_AND_CURRENT`. The live re-proof adds about 0.44 s to a warm activation. Warm activation stays about 36× faster than cold: mean 1.59 s against 57.2 s.

### Invalidation

Any change to the authority revision, resolver, release-records tree, verifier code or source blob changes the record key, so the record is not reused. This is covered by `test_changed_authority_revision_does_not_reuse`. Editing the verifier during this run invalidated every stored record, as designed. Profile and schema checks no longer read stored evidence at all, so they cannot go stale. Removing the bundle record also removed the profile-spec binding question, since there is no longer a record for a spec to bind.
