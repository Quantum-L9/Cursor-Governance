# Lane CNV17-REBIND-PRESTAGE — evidence-provenance rebind for CNV-17 (v3.57.0, `.github#369`)

**Status:** pre-staged against the #369 candidate. Nothing here is admitted. Do not merge before
v3.57.0 is admitted: the regenerated bundle binds a `.github` revision that is not on main.

**Authority:** CTO ASSIGN CNV17-REBIND-PRESTAGE (master CTO frontier item, 2026-12-11 02:38Z).
Mode: coding-agent ACTIVE, `l9.projection/coding-agent-execution@1` ADMITTED_AND_CURRENT,
authority checkout `$HOME/.l9/authority/.github` at origin/main `e2e0bab9fbc3`.

## 1. Candidate coordinates (`.github` pull/369 head, read-only)

Candidate commit: **`d8ad1454894df20046941ca3c7f4dc93a0ca067a`** ("feat(semantics): v3.57.0
candidate — fixture-ir@2 idempotency_key + CNV-17 product_authored_source"), parent `.github`
main `e2e0bab9fbc3da919c63e84d938eea3553b3f7e3`.

| Coordinate | Value at #369 | Source (#369 `d8ad1454` path:line) |
|---|---|---|
| Profile | `l9.projection/evidence-provenance@1`: **stays @1** | `semantics/projection_profiles.yaml:3233` |
| Profile digest | `sha256:2719d0b29894950759445ae361831d3de6ec8662a5e91842d51c76cf241d224a` (unchanged, equals the binding pin) | `semantics/projection_profiles.yaml:3233-3283` |
| Composition | `l9.compose/evidence-provenance@1`, `sha256:49dbb04dd497cbd5e0bd2f3d87556323e19d388eb2734d54b809e81ac25fc7a3` (unchanged) | `semantics/composition_profiles.yaml:394` |
| Selector change | **none**. `artifact_model` selectors stay `$.artifacts`, `$.derivation_rules` | `semantics/projection_profiles.yaml:3246-3249` |
| New member | `artifacts.product_authored_source` (`authority_class: evidence`) | `semantics/artifact_model.yaml:66-89` |
| `artifact_model` source bytes | `sha256:01a0bfaf27aac04bb13ad72e8b55e97a2aaac6e1d005884bbb383cf84f460b50` (pre-CNV-17 cut: `21f8bb78…fe09`) | `semantics/artifact_model.yaml` |

#369 does not touch `semantics/projection_profiles.yaml` or `semantics/composition_profiles.yaml`
(its diff against `e2e0bab9` is 18 files: `artifact_model.yaml`, `vocabulary.yaml`,
`fixture_ir_v2.schema.yaml`, `ir_catalog.yaml`, the compiler manifest, the v3.57.0 release record
and fixtures). Profile digests were computed with the producer's `_canonical_digest` and equal the
binding's pins.

Consequence: the profile id does not change, so `.github/workflows/l9-projection-bundle-trusted-replay.yml`,
`commands/architect.md`, `commands/lcto.md` and `commands/planner.md` are **not edited** (the
ASSIGN conditions those edits on an id change). The binding
`governance/projection-bindings/evidence-provenance.yaml` is **not edited** either: its profile
and composition pins and its admission record stay valid.

## 2. STALE prediction: proven

`skills/l9-global-architect/scripts/verify_architecture_intelligence.py` on the pre-rebind bundle
(lock revision `acbd296b0714`), `--mode admitted`, with the authority main set to the #369
candidate (`--authority-main d8ad1454…`), exit 4:

```json
{"status":"STALE","reason":"NOT_CURRENT_AT_AUTHORITY_MAIN"}
{"authority_main":"d8ad1454894df20046941ca3c7f4dc93a0ca067a","basis":"selection","cause":"SOURCE_DIGEST_NOT_CURRENT","changes":["content changed under $.artifacts"],"file_changed":true,"lock_revision":"acbd296b0714d83000e4262c737e4aa34ace32d3","pin_revision":"d8ad1454894df20046941ca3c7f4dc93a0ca067a","source_class":"artifact_model","source_ref":"l9.source/artifact-model@1"}
```

Control, the same command at today's main `e2e0bab9`, exit 0:
`{"status":"ADMITTED_AND_CURRENT","reason":"ADMITTED"}`.

(`--mode candidate --expect-revision` was also run. It reports `AUTHORITY_REVISION_MISMATCH` for
any revision other than the lock's, today's main included, so it is not evidence of staleness.)

## 3. The rebind

- `generated/governance/domain_evidence_provenance/` regenerated with the owning generator at
  the candidate:

  ```bash
  python tools/authority/produce_projection_bundle.py --profile l9.projection/evidence-provenance@1 \
    --authority-root "$HOME/.l9/authority/.github" \
    --authority-revision d8ad1454894df20046941ca3c7f4dc93a0ca067a \
    --compiler-revision eeac5d28f9f1a44e72287190b9087d06aeb4d574 --compiler l9-semantic-compiler \
    --output generated/governance/domain_evidence_provenance
  ```

  The compiler is `Quantum-L9/l9-semantic-compiler-engine` `eeac5d28` (0.10.0), the pin every
  current lock carries, installed in an isolated venv.
- **The candidate coordinate lives in one place:** `bundle.lock.json` `authority.revision`
  (`d8ad1454…`), together with the source, projection and composition digests the generator
  derives from it. No binding, workflow, command or test names the candidate SHA.
- The lock's `artifact_model` `source_digest` is `01a0bfaf…`, the #369 file bytes. The composed
  view carries `artifacts.product_authored_source`. Profile and composition digests are unchanged.
- Verifier on the rebound bundle: `--mode candidate --expect-revision d8ad1454…` gives
  `BUNDLE_VERIFIED (CANDIDATE_MODE)`. `--mode admitted` against today's main gives
  `BUNDLE_VERIFIED (AUTHORITY_REVISION_NOT_INTEGRATED)`: the candidate is not admitted, as expected.

## 4. Tests

New: `tests/ops/autonomy/test_cnv17_evidence_provenance_rebind.py` (8 tests, all pass):

- the committed bundle is past the pre-CNV-17 cut and carries `product_authored_source`; the
  profile pins agree with the lock; the bundle matches its lock byte for byte;
- the evidence-provenance domain **loads** with the CNV-17 member in `/architect`, `/lcto` and
  `/planner` (each mode's `ProjectionMode`, admission stubbed). On the pre-rebind bundle this test
  fails, because the member is absent;
- the pre-rebind lock is **STALE** (`SOURCE_DIGEST_NOT_CURRENT`, `content changed under
  $.artifacts`), and the rebound lock is current, in the real `selection_currency` over a hermetic
  git authority carrying `.github`'s vendored selector evaluator. There is no network access and
  no skip.

Targeted run: `.venv/bin/pytest -q tests/ops/autonomy/test_cnv17_evidence_provenance_rebind.py
tests/ops/autonomy/test_architect_mode.py tests/ops/autonomy/test_planner_mode.py
tests/ops/autonomy/test_cto_mode.py tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py
tests/ops/autonomy/test_projection_mode_reuse.py
tests/skills/l9_global_architect/test_architecture_intelligence_binding.py
tests/ops/autonomy/test_host_binding.py`: **412 passed, 1 failed**. Full suite NOT RUN (gate; CI
owns it).

| Failing test | Cause | Clears at |
|---|---|---|
| `test_g28_contracts_conformance_v2_rebind.py::test_each_produced_lock_pins_the_admitted_head_and_compiler[l9.projection/evidence-provenance@1]` | admission: G28 requires every produced lock to pin the admitted `.github` revision; this lock pins the #369 candidate | re-pin (§5): regenerate at the admitted v3.57.0 merge |

CI's bundle verify and trusted replay are admission-dependent for the same reason. Trusted replay
replays only an authority pin reachable from `.github` protected main.

## 5. Re-pin on admission (run these and nothing else)

Trigger: v3.57.0 (`.github#369`) merges to `.github` main and is admitted. Input: the admitted
merge SHA `<ADM>`.

1. Fetch `.github` main into the authority checkout so `<ADM>` is present.
2. Regenerate (the generator writes `authority.revision` and every derived digest):

   ```bash
   python tools/authority/produce_projection_bundle.py --profile l9.projection/evidence-provenance@1 \
     --authority-root "$HOME/.l9/authority/.github" --authority-revision <ADM> \
     --compiler-revision eeac5d28f9f1a44e72287190b9087d06aeb4d574 --compiler l9-semantic-compiler \
     --output generated/governance/domain_evidence_provenance
   ```

3. Check that `semantics/projection_profiles.yaml` at `<ADM>` still gives evidence-provenance@1 the
   digest `2719d0b2…` (producer `_canonical_digest`). If it does, no other file changes. If it
   does not, the admitted release changed the profile, which is outside this lane: raise a
   CTO-QUESTION.
4. Run the §4 targeted tests and push to the PR.
