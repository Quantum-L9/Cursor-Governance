# Lane CORE-JUDGE — l9-ci-core: cost-check judge classifies the make test recipe
Brief-Kind: builder

## EVIDENCE
The operator decision of 2026-12-07 was relayed verbatim by the master CTO, session_01FYrDGY19Xaq4HRy7MFRg3g:

"l9-ci-core lane: Approved. Authorize bounded implementation in Quantum-L9/l9-ci-core for: [...]
- Correction of the CI cost-check judge's inability to classify the applicable make test recipe.
[...] Keep these as independently verifiable changes. Do not couple their delivery unnecessarily. For the cost-check correction, preserve fail-closed handling of genuinely unsupported scripts. Do not introduce a permissive fallback, weaken budget enforcement or make a repository-specific exception for #287. Use the existing parser, evaluator, lock and installation machinery. Prove both the previously rejected legitimate recipe and adversarial negative cases. Obtain independent exact-head audit PASS and required green CI. Preserve applicable merge authority."

The symptom is Quantum-L9/.github issue #287: the cost-check judge returns UNKNOWN_SCRIPT on the `make test` recipe, which reaches `/tmp/download-actionlint.bash`. Read the issue first. On this surface `.github` is readable over git at `https://github.com/Quantum-L9/.github`, read-only; never clone it into a writable location or push to it.

## REPOSITORY
Quantum-L9/l9-ci-core is the lane repository (attach with push).

## WRITE PATHS
- The cost-check judge's parser and evaluator modules in l9-ci-core, and their owning tests.
- A spec file in l9-ci-core's docs convention.
- Nothing else. No change to toolchain locks, which are lane CORE-PINS.

## SPEC
Spec file: `docs/lanes/pec-hardening-2026-12/CORE-JUDGE.md` (adapt only the directory to l9-ci-core's docs convention, keep the file name)
1. Diagnose why that recipe classifies as UNKNOWN_SCRIPT. Name the exact parse or evaluate step, in the PR.
2. Fix it in the existing parser or evaluator so the legitimate recipe classifies correctly. This must be general, not keyed to #287, the repository or the path.
3. A script that is genuinely unsupported still fails closed (UNKNOWN_SCRIPT, or the existing refusal). No permissive fallback, and no weakening of budget enforcement.
4. Tests:
   - the previously rejected recipe, verbatim from #287, now classifies;
   - adversarial negatives stay refused: an unknown downloaded script, a script that writes then executes an unlisted binary, the same path with altered content, an obfuscated fetch-and-run;
   - existing judge tests are unchanged or stronger.
5. Independent of CORE-PINS: no shared files, separate PR.

## PUBLISH
Publish with `PR_REMEDIATE=0 make pr` (the governance target, `l9 pr` / `make -C "$GOV" pr WS="$PWD"`), after `authorize-release` as its own call, unless l9-ci-core's own docs name a different sanctioned path.
Use l9-ci-core's own sanctioned publication path. If it delegates to the governance `make pr`, run `authorize-release` as its own call, then `PR_REMEDIATE=0 make -C "$GOV" pr WS="$PWD"`. Report `CTO-STATUS: published CORE-JUDGE <pr> <head>`. Own the PR to ready-to-merge. Never merge.
