# Lane CNV17-REBIND-PRESTAGE — evidence-provenance rebind for CNV-17 (v3.57.0, `.github#369`)

**Status:** pre-staged as a patch, not applied (CTO ANSWER (a), 2026-12-11, the #1913 precedent).
The committed tree keeps the admitted `domain_evidence_provenance` bundle, so it is unchanged in
behaviour and mergeable once green. The rebind ships as
[`CNV17-REBIND-PRESTAGE/rebind.patch`](CNV17-REBIND-PRESTAGE/rebind.patch), to be applied only
on v3.57.0 admission (§5). Nothing here claims admission.

| Patch | Files | sha256 |
|---|---|---|
| `CNV17-REBIND-PRESTAGE/rebind.patch` | the 9 regenerated `generated/governance/domain_evidence_provenance/` files at the #369 candidate `d8ad1454`, plus the post-rebind assertions of `tests/ops/autonomy/test_cnv17_evidence_provenance_rebind.py` | `5c0b461eb6637c4522ec2d644b68b43eb318a0f760935b33342eb2a789344e23` |

**Authority:** CTO ASSIGN CNV17-REBIND-PRESTAGE (master CTO frontier item, 2026-12-11 02:38Z);
CTO ANSWER (a) of 2026-12-11 (patch delivery, non-draft PR, write path
`docs/campaigns/convergence-12-10/lanes/CNV17-REBIND-PRESTAGE/**`).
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

## 3. The rebind (in `rebind.patch`)

- `generated/governance/domain_evidence_provenance/` was regenerated with the owning generator at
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
- **The candidate coordinate lives in one place:** the patch's `bundle.lock.json`
  `authority.revision` (`d8ad1454…`), together with the source, projection and composition digests
  the generator derives from it. No binding, workflow, command or test names the candidate SHA.
- In the patch, the lock's `artifact_model` `source_digest` is `01a0bfaf…`, the #369 file bytes,
  and the composed view carries `artifacts.product_authored_source`. Profile and composition
  digests are unchanged.
- Verifier on the rebound bundle: `--mode candidate --expect-revision d8ad1454…` gives
  `BUNDLE_VERIFIED (CANDIDATE_MODE)`. `--mode admitted` against `.github` main at the time gives
  `BUNDLE_VERIFIED (AUTHORITY_REVISION_NOT_INTEGRATED)`: the candidate is not admitted, as
  expected. This is why the rebind cannot be committed before admission. The publish gate's G28
  check (`test_each_produced_lock_pins_the_admitted_head_and_compiler`) and CI's bundle verify and
  trusted replay all require an admitted authority revision.

## 4. Tests

`tests/ops/autonomy/test_cnv17_evidence_provenance_rebind.py` is split by what holds before
admission.

**In tree (4 tests, pass on the admitted bundle):**

- the binding's profile pins agree with the lock;
- the bundle matches its lock byte for byte;
- a pre-CNV-17 lock is **STALE** (`SOURCE_DIGEST_NOT_CURRENT`, `content changed under
  $.artifacts`) against a CNV-17-shaped change, in the real `selection_currency` over a hermetic
  git authority that carries `.github`'s vendored selector evaluator. There is no network access
  and no skip;
- a lock cut at that change is current.

**In the patch (4 more tests; with the patch applied, all 8 pass):**

- the bundle is past the pre-CNV-17 cut and carries `product_authored_source`;
- the evidence-provenance domain **loads** with the CNV-17 member in `/architect`, `/lcto` and
  `/planner` (each mode's `ProjectionMode`, admission stubbed). Against the admitted bundle these
  tests fail, because the member is absent.

Measured: in tree, 4 passed. Patch applied, 8 passed; patch reverted, the tree is clean.

Targeted run on the committed tree: `.venv/bin/pytest -q
tests/ops/autonomy/test_cnv17_evidence_provenance_rebind.py tests/ops/autonomy/test_architect_mode.py
tests/ops/autonomy/test_planner_mode.py tests/ops/autonomy/test_cto_mode.py
tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py
tests/ops/autonomy/test_projection_mode_reuse.py
tests/skills/l9_global_architect/test_architecture_intelligence_binding.py
tests/ops/autonomy/test_host_binding.py`: **409 passed, 0 failed**. Full suite NOT RUN
(gate; CI owns it).

## 5. Re-pin on admission (run these and nothing else)

Trigger: v3.57.0 (`.github#369`) merges to `.github` main and is admitted. Input: the admitted
SHA `<ADM>`.

1. Fetch `.github` main into the authority checkout so `<ADM>` is present.
2. Apply the patch on a branch off current `origin/main`:
   `git apply docs/campaigns/convergence-12-10/lanes/CNV17-REBIND-PRESTAGE/rebind.patch`.
   Its sha256 must match the table above.
3. Regenerate at the admitted SHA. The generator rewrites `authority.revision` and every derived
   digest, replacing the patch's candidate cut:

   ```bash
   python tools/authority/produce_projection_bundle.py --profile l9.projection/evidence-provenance@1 \
     --authority-root "$HOME/.l9/authority/.github" --authority-revision <ADM> \
     --compiler-revision eeac5d28f9f1a44e72287190b9087d06aeb4d574 --compiler l9-semantic-compiler \
     --output generated/governance/domain_evidence_provenance
   ```

4. Verify:
   - the producer's `--check` (trusted replay) reports current at `<ADM>`;
   - `semantics/projection_profiles.yaml` at `<ADM>` still gives evidence-provenance@1 the digest
     `2719d0b2…` (producer `_canonical_digest`). If it does not, the admitted release changed the
     profile, which is outside this lane: raise a CTO-QUESTION;
   - `verify_architecture_intelligence.py --binding governance/projection-bindings/evidence-provenance.yaml
     --bundle generated/governance/domain_evidence_provenance --mode admitted` reports
     `ADMITTED_AND_CURRENT`.
5. Update the test pin. Add `"l9.projection/evidence-provenance@1": ("<ADM>",
   "governance/projection-bindings/evidence-provenance.yaml")` to `REPINNED` in
   `tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py`, with a dated note, as the
   PROJECTION-CONVERGE and AUTO-REBIND lanes did. The profile digest is unchanged, so the admission
   already recorded in the binding still binds.
6. Run the §4 targeted tests, then `PR_REMEDIATE=0 make pr`.
