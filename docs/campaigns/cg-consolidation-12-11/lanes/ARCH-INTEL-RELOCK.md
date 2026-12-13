# Lane ARCH-INTEL-RELOCK — HELD: do not merge

**Status:** held. The architecture_intelligence relock waits for the operator to admit `Quantum-L9/.github` v3.57.1 (M-NOT-CG-242).

Campaign cg-consolidation-12-11. CTO session_017xwbxvJ7QdzetnFhzKPGCJ. Master note M-NOT-CG-242, from Foundation. This file copies the lane brief `.l9/cto-mode/lanes/brief-ARCH-INTEL-RELOCK.md`.

## Spec (CTO brief)

- **The failure:** #2030 and #2011 fail the architecture_intelligence trusted replay with AMBIGUOUS_SEMANTICS on `gate-sdk` (jobs 150477385528 and 150473248845).
- **The fix:** Foundation's fix ships in `.github` v3.57.1 (tree `4c74cd0c`, digest `sha256:8acd5418…`).
- **The relock:** once the operator admits v3.57.1, Cursor-Governance relocks its architecture_intelligence bundle to that admitted revision.
- **The pin spec:** Foundation lane FND-L8 is drafting it. Follow it once it is published; ask the CTO for it if it is not.
- **The pattern:** relock exactly as #1960 did for TC@2. Change the binding coordinates, then regenerate the bundle with the sanctioned producer at the admitted revision. Never hand-edit generated output.
- **Until admission:** publish as HELD, carrying whatever can be staged, and document the exact producer command still to run.
- **After admission:**
  1. Regenerate.
  2. Confirm the architecture_intelligence replay is green on this PR.
  3. Drop HELD.

  #2030 and #2011 then merge main and go green.

## Where things are (observed 2026-12-12, Cursor-Governance main `57c774ed`)

| Item | Location |
|---|---|
| Binding | `skills/l9-global-architect/integrations/ARCHITECTURE_INTELLIGENCE_BINDING.yaml` |
| Bundle and lock | `generated/governance/architecture_intelligence/` (`bundle.lock.json`, `composed.json`, `projections/`, `receipts/`) |
| Producer | `tools/authority/produce_projection_bundle.py` |
| Trusted replay | `.github/workflows/l9-projection-bundle-trusted-replay.yml`, matrix entry `architecture_intelligence` → profile `l9.projection/architecture-intelligence@1` |
| Current lock | authority `Quantum-L9/.github@acbd296b0714d83000e4262c737e4aa34ace32d3`; compiler `Quantum-L9/l9-semantic-compiler-engine@eeac5d28f9f1a44e72287190b9087d06aeb4d574` |

## State of v3.57.1 (observed 2026-12-12)

- **Not on `.github` main.**
  - `.github` origin/main is `88fa40776dc926e569d3832ec33c527a7ee3c988`.
  - v3.57.1 is open PR Quantum-L9/.github#385, head `69a6e02d06f52af998d3085255d1452977c91d76`.
  - No `v3.57.x` tag is pushed.
- **Not yet reproducible.** The trusted replay only reproduces a bundle whose authority revision is reachable from `.github`'s protected main (the `authority_trusted` gate). Nothing can be regenerated reproducibly until #385 merges and is admitted.
- **The semantic change is two lines in two source files.**
  - `semantics/binding_catalog.yaml`: `transport_technology: gate-sdk` → `gate-sdk-transport`.
  - `semantics/technology_capabilities.yaml`: technology id `gate-sdk` → `gate-sdk-transport`.
  - The rest of the diff is release records under `docs/semantic-foundation/v3.57.1/`.

## Binding: no coordinate edit expected

v3.57.1 changes no projection or composition profile file. So these binding coordinates stay valid:

- `projection_profile_ref` and `projection_profile_digest` (`sha256:f4dfd059…`);
- `composition_profile_ref` and `composition_profile_digest` (`sha256:7b40fe35…`);
- `decisions[]`, whose admission is bound to those candidate digests.

The binding resolves admission independently of `bundle.lock.json`: the bundle revision must be the tip of `.github` main, or an ancestor of it.

Unlike #1960, which moved TC to a new profile major (`@2`), this relock moves only the source revision. The only files expected to change are the regenerated bundle files:

- `bundle.lock.json`, at the new authority revision;
- `projections/binding_catalog.projection.json` and `projections/technology_capabilities.projection.json`;
- their receipts;
- `composed.json` and its receipt.

If FND-L8's pin spec names a coordinate change anyway, it wins: apply it to the binding, as #1960 did.

## Pin spec (FND-L8, relayed by the CTO, master M-NOT-CG-258)

**Target:** `generated/governance/architecture_intelligence/bundle.lock.json` (main `a16289a7`, blob `6a0f5d0f`). The pin key is `.authority.revision` (line 4).

**Before:** `acbd296b0714d83000e4262c737e4aa34ace32d3`.

**After:** `<V3571_ADMISSION_SHA>`. This placeholder stands until admission. It is the full SHA of the v3.57.1 admission commit on `.github` main, as `verify_admission_evidence.py --release v3.57.1` reports it, after `.github` #385 and #396 merge. The placeholder lives only in this doc: the lock is generated output and is never hand-edited, so it changes only when the producer regenerates it.

`<V3571_ADMISSION_SHA>` must satisfy all four:

- **(a)** `git rev-parse <SHA>:semantics` = `4c74cd0c2bba45a72c4485e274ca10513bbb6847`.
- **(b)** The admission verifier passes with subject_digest `sha256:8acd5418c16972fdfd606c0df83aacbcc0b61a6475baaf200c645e1618df228b`.
- **(c)** `semantics/technology_capabilities.yaml` at `<SHA>` contains `gate-sdk-transport` and no bare `gate-sdk`.
- **(d)** `<SHA>` is reachable from `.github` protected main. This is the replay's `authority_trusted` gate, `.github/workflows/l9-projection-bundle-trusted-replay.yml` line 218.

**Unchanged:**

- `.authority.repository`;
- `.producer.revision` `eeac5d28` (compiler 0.10.0);
- the projection and composition profile refs;
- `.generated_by` `tools/authority/produce_projection_bundle.py`.

**Regenerated by the producer, never by hand:**

- all 25 `components[].sha256` and each `projection_digest`;
- every receipt under `receipts/` (each embeds `acbd296b` today);
- the profile digests, if they change;
- the bundle digest (`975ce6de…` today).

**Order:**

1. v3.57.0.
2. v3.57.1.
3. This relock.

#2052 stays HELD until the v3.57.1 admission commit exists.

**Acceptance:** #2052's replay check `l9/projection-bundle-trusted-replay/architecture_intelligence` PASSes. #2030 and #2011 then merge the relock and pass.

### Checking (a) through (d) before regenerating

Run in `$HOME/.l9/authority/.github`, after `git fetch origin`:

```bash
git merge-base --is-ancestor <V3571_ADMISSION_SHA> origin/main                     # (d)
git rev-parse <V3571_ADMISSION_SHA>:semantics                                     # (a) 4c74cd0c2bba45a72c4485e274ca10513bbb6847
git show <V3571_ADMISSION_SHA>:semantics/technology_capabilities.yaml | grep -nE 'gate-sdk(-transport)?\b'   # (c) only gate-sdk-transport
python .claude/skills/l9-projection-admission/scripts/verify_admission_evidence.py --release v3.57.1        # (b) subject_digest sha256:8acd5418…
```

## Staged against the v3.57.1 candidate (2026-12-12, CTO directive M-DIR-CG-304)

The operator authorized the v3.57.0 → v3.60.0 admissions; Foundation is running them in order. Before the admission commit exists, this lane reproduced the blocked composition and proved the candidate removes the collision. The runs used the sanctioned producer with the lock's own compiler (`Quantum-L9/l9-semantic-compiler-engine@eeac5d28`, on its protected main, installed from `git archive` into a scratch venv as the trusted replay installs it). Output went to scratch only; nothing under `generated/` was written.

| `.github` revision | What it is | Producer result |
|---|---|---|
| `acbd296b` | the lock's current pin | exit 3, `AMBIGUOUS_SEMANTICS` |
| `ab016910` | `.github` main at staging time (v3.57.0) | exit 3, `AMBIGUOUS_SEMANTICS` |
| `5deb188a` | v3.57.1 candidate, `.github` #396 head (merges #385 head `4837da9`); `semantics` tree `4c74cd0c` | exit 0, bundle written |

**The collision.** Id `gate-sdk` is asserted by two sources with different content: `technology_capabilities` (`$.technologies[4]`, the transport technology) and `repository_registry` (`$.repositories[38]`, the repository). The compiler refuses (criterion `semantic_conflict`, "two sources assert one semantic identity with different content"). Because the lock's own pin already fails, any regeneration of this bundle fails the trusted replay. That is the failure #2030 and #2011 hit.

**Gone at the candidate.** v3.57.1 renames the technology to `gate-sdk-transport`, in `technology_capabilities` and in `binding_catalog`'s `transport_technology`. Only the repository keeps `gate-sdk`.

- The candidate's `technology_capabilities` projection carries `gate-sdk-transport`.
- The bare `"gate-sdk"` survives only in the `repository_registry` projection.

**What the candidate bundle changes.**

- **Projection and composition profile digests:** unchanged (`sha256:f4dfd059…`, `sha256:7b40fe35…`), so no binding coordinate or admission decision changes.
- **Content:** `composed.json` and four projections: `artifact_model`, `binding_catalog`, `technology_capabilities` and `vocabulary`.
- **Lock and receipts:** they change because they embed the authority revision.

Content digests (sha256, first 16 hex characters) at the candidate:

| File | Digest |
|---|---|
| `composed.json` | `536072a9a2b6bef4` |
| `projections/artifact_model.projection.json` | `96401dc1b079da60` |
| `projections/binding_catalog.projection.json` | `3b278b538f94be17` |
| `projections/technology_capabilities.projection.json` | `dff82e939ec69b74` |
| `projections/vocabulary.projection.json` | `63b35e57c5c8fa89` |

**Consumers.** No live Cursor-Governance code names the old technology id. Every other `gate-sdk` hit on main is one of these:

- the `gate-sdk` repository;
- the memory group `gate-sdk` in `ops/graphiti/group_registry.yaml`;
- historical docs.

Adopting the new identity is therefore the bundle regeneration alone.

**Why the candidate output is not committed.** Pinned to `5deb188a`, which is not on `.github` main, both the bundle verifier and the trusted replay (the `authority_trusted` gate) would refuse it. The admission commit carries the same `semantics` tree (check (a)). So regenerating at it should reproduce these content digests, with only revision strings changed in the lock, the receipts and the composed receipt. Comparing against the table above is the swap's first check.

## Still to run, after admission

Run from this lane's worktree. `<ADMITTED>` is `<V3571_ADMISSION_SHA>` from the pin spec above, once it passes checks (a) through (d).

1. Bring the authority checkout up to date, confirm it is non-shallow, and confirm `<ADMITTED>` is on main:

   ```bash
   git -C "$HOME/.l9/authority/.github" fetch origin
   git -C "$HOME/.l9/authority/.github" merge-base --is-ancestor <ADMITTED> origin/main
   ```

2. Regenerate the bundle with the sanctioned producer, pinned to the same compiler revision as the lock (the replay's own invocation, without `--check`):

   ```bash
   python tools/authority/produce_projection_bundle.py \
     --profile l9.projection/architecture-intelligence@1 \
     --authority-root "$HOME/.l9/authority/.github" \
     --authority-revision <ADMITTED> \
     --compiler-revision eeac5d28f9f1a44e72287190b9087d06aeb4d574 \
     --compiler l9-semantic-compiler \
     --output generated/governance/architecture_intelligence
   ```

3. Re-run step 2 with `--check` and confirm the output is byte-identical.
4. Run the binding tests: `tests/skills/l9_global_architect/test_architecture_intelligence_binding.py` and `tests/test_extract_bundle_data.py`.
5. Commit the regenerated `generated/governance/architecture_intelligence/**`, publish through `make pr`, and confirm the commit status `l9/projection-bundle-trusted-replay/architecture_intelligence` is PASS on this PR.
6. Drop HELD from the title and body.

## Relocked at the v3.57.1 admission (2026-12-13, CG-4 control-plane integration)

`<V3571_ADMISSION_SHA>` = `3d8e88c66e2dfd4e4ce2187f7516ae9d238164e1` (`.github` merge of #385/#396).

- (a) `git rev-parse 3d8e88c6:semantics` = `4c74cd0c2bba45a72c4485e274ca10513bbb6847`.
- (b) `docs/semantic-foundation/v3.57.1/admission-decision.json` on `.github` main: `decision: admit`,
  `candidate_digest: sha256:8acd5418c16972fdfd606c0df83aacbcc0b61a6475baaf200c645e1618df228b`.
- (c) `technology_capabilities.yaml` carries `gate-sdk-transport`; no bare `gate-sdk`.
- (d) `3d8e88c6` is an ancestor of `.github` `origin/main` (`56e0bb2`).

Regenerated with the sanctioned producer at compiler `eeac5d28` (unchanged pin). The five content
digests equal the staged candidate table exactly (`composed.json` `536072a9a2b6bef4`, …), and
`--check` reports the bundle current at `3d8e88c6`.

**Test repair (test defect, not product defect).** `test_committed_bundle_verifies_as_a_non_authoritative_candidate`
asserted the key ORDER of `composed.json`'s `payload` object. The pinned compiler renders every
artifact with `json.dumps(..., sort_keys=True)` (`passes/projection.py` `render_artifact_bytes`), so
no sanctioned run can emit profile-ordered payload keys; the bundle on main (`revision_basis:
caller_asserted`) was not reproducible by that compiler. The declared source order lives in the
ordered `components` list, which the producer already checks against the profile. The assertion now
checks that list's order exactly and the payload's key set exactly; the verifier still returns
`BUNDLE_VERIFIED` for the same bundle.
