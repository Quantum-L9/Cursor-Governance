# Lane REPLAY-STARTUP-FAILURE — campaign cg-consolidation-12-11

Copy of the CTO lane brief (CTO session `session_017xwbxvJ7QdzetnFhzKPGCJ`; original at
`.l9/cto-mode/lanes/REPLAY-STARTUP-FAILURE.md` in the CTO workspace). Brief-Kind: builder.

## Spec

- The root cause of the `startup_failure` of
  `.github/workflows/l9-projection-bundle-trusted-replay.yml` on `pull_request_target` is
  identified with evidence and fixed at its owner.
- The root cause of each failing bundle on the main `push` runs since 2026-12-03 is identified;
  each is fixed here, or named with its exact upstream owner when it is a Quantum-L9/.github
  defect (e.g. .github#364, gate-sdk).
- A run of the workflow on the PR's head starts (no startup_failure), and every bundle whose
  cause is in this repository verifies green.
- No auditor-authored test is edited, no check is skipped or weakened, and no secret is added.

Evidence to start from: run 48854606501 (startup_failure, 0 jobs); push runs on main conclude
failure on 2026-12-03, 12-04, 12-08 and 12-11; the workflow last changed in 309ce27fe and
65fdc5c0a (2026-12-03). REST only. The workflow is `pull_request_target`: it runs main's
definition, so a fix proves itself only after merge.

## Publish

Scoped commit, `l4_local.py begin --contract-id REPLAY-STARTUP-FAILURE`, `authorize-release`,
then `PR_REMEDIATE=0 make pr`. Never merge.

## Findings

See [`../evidence/REPLAY-STARTUP-FAILURE.md`](../evidence/REPLAY-STARTUP-FAILURE.md).
