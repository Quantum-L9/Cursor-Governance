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

## Still to run, after admission

Run from this lane's worktree. `<ADMITTED>` is the admitted v3.57.1 merge commit on `.github` main.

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
