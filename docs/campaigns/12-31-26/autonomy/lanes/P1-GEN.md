Brief-SHA256: c5ae1602fb10835318d4b270e44ca71ef601ab4519725eeac9e7e954dd9aefc4

Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: P1-GEN
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance

# P1-GEN: root stops naming Program Execution's manifest generators

## CONTEXT
Three root tools name PE's manifest generators and outputs in code: `ops/autonomy/l4_local.py` (`pe_generator_identity`, part of the release receipt), `ops/autonomy/regen_refresh.py` (its `program-execution-manifests` regenerator) and `ops/config/precommit-hook-contract.json`. `ops/scripts/validate_git_denial_residue.py` reads PE's `run_campaign.py` to decide whether a sentence is truthful. The publish gate has its own copy in `run_pr_gate.sh`; that file is frozen and already skips itself when the generators are absent.

You wrote `ops/autonomy/consumer_registry.py` in P1-FILL (#2485). Reuse it here. #2485 is not merged yet, so build on a branch that contains it and keep the work local. Publish only after #2485 has merged and you have merged main into your branch; the CTO tells you when. If the start script needs a base authorization for that, use the reason "P1-GEN builds on P1-FILL, CTO ASSIGN AD-S1".

## WRITE PATHS
- `ops/autonomy/l4_local.py`, `ops/autonomy/regen_refresh.py`, `ops/autonomy/github_merge_probe.py` (comment only)
- `ops/autonomy/consumer_registry.py`, `environment/contracts/autonomy/MANIFEST.yaml`, `ops/scripts/validate_autonomy_contracts.py`
- `ops/config/precommit-hook-contract.json`, `ops/scripts/validate_git_denial_residue.py`
- `.gitattributes` only if it can change without changing which files the merge driver covers
- the existing tests of these files under `tests/ops/`, and `tests/ops/autonomy/test_consumer_registry.py`
- PE manifest files that the existing generators rewrite
- `docs/campaigns/12-31-26/autonomy/lanes/P1-GEN.md` (this spec)

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/P1-GEN.md`.

- The consumer entry in the autonomy manifest declares PE's generators as data: the command order, the outputs, the validators. `l4_local.py` and `regen_refresh.py` read that declaration and name no PE path.
- The release receipt still covers the generator code and its outputs exactly as strictly as today: a changed generator or a changed output still makes a receipt stale. A declaration that is present but broken fails closed; only a consumer that is absent counts as nothing to do.
- Say what happens to a receipt written before this change. If its identity changes shape, an old receipt must be refused with a readable reason, never accepted.
- The frozen gate keeps its own list. Add a test that fails when the declaration and the frozen gate disagree about targets or order, so the two cannot drift.
- For `validate_git_denial_residue.py`: with PE absent, a sentence that relies on PE's runner is not vouched for, and everything else is judged as today.
- `.gitattributes` patterns that match no file are harmless. If you leave them, record the disposition PRESERVE with that reason.

Acceptance criteria:
- With PE present, the receipt identity covers the same files and outputs as before, `regen_refresh.py` runs the same commands in the same order, and the existing tests pass with their assertions unchanged.
- A tampered generator, a tampered output and a malformed declaration each make the check fail closed. Each is a test.
- With PE and its consumer entry absent in a temporary copy, `l4_local.py begin` and `authorize-release` work, `regen_refresh.py` handles its other generators, and both validators pass.
- No executable line in `ops/autonomy/` names a PE generator, output or validator path.
- The drift test between the declaration and `run_pr_gate.sh` fails on a planted difference.

## BACKGROUND
"PEC" means the whole Program Execution (PE) subsystem under `environment/program-execution/`. Law requires a one-way dependency: PE consumes root governance, root never needs PE. PE stays installed and must keep working: do not plan, propose or perform its removal. The audit is in the Dev-Pack zip in `docs/campaigns/12-31-26/autonomy/` on branch `docs/autonomy-grants-packs-12-31-26`; do not open L9-ROLE-GRANTS-Design-Pack.zip and do not repeat the audit. Re-check what you use against current origin/main.

## LIMITS FOR EVERY PHASE 1 LANE
- Not yours to change: grants, role checks, gates, hooks, `make pr`, `ops/scripts/run_pr_gate.sh`, `ops/scripts/open_pr_after_gate.sh`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, and the boundary guard and its allowlist, which lane P1-GUARD (#2481) owns. When #2481 has merged, merge main into your branch and check that your change passes the guard.
- No new framework, registry, startup check, decision engine or State store.
- PE-absent proofs run only in a temporary copy, never in a live checkout.
- Failing tests are evidence. Never skip, weaken or delete one to get green.

## PUBLISH
Run the targeted tests, commit your own paths, then in two separate calls: `python3 ops/autonomy/l4_local.py authorize-release`, and `PR_REMEDIATE=1 make pr`. Write `CTO-STATUS: published` with the pull request number and head as soon as it is open. Own it until CI is green, threads are resolved and it has no conflict, then write `CTO-STATUS: ready-to-merge` with the number and head, then idle. Never merge. The pull request names its revert point and what a running session will notice.

## REPORT
Report the mode JSON if you re-bind it, then blockers, questions, publication and completion only.

---

# Amendments to the brief above

## [AD-Q6] P1-GUARD's allowlist

"The order is #2485, then #2481, then P1-GEN. #2481 takes main after #2485 and covers #2485's references itself. P1-GEN therefore publishes after BOTH have merged, not only after #2485. When I tell you, merge main and add to `tests/ops/autonomy/root_pe_boundary_allowlist.json` only the entries your own change needs, in the categories you recommend (`optional-registered` for the manifest's declared data, `historical-or-test` for tests). This widens your write paths by that one file, for your own entries only. Do not change the guard's scanner. No entry may cover an executable line in `ops/autonomy/` that names a PE path; fix the line instead."

## [AD-Q6] `CANONICAL_LAW.md:1911`

This replaces the SPEC line "with PE absent, a sentence that relies on PE's runner is not vouched for":

- "PE absent (consumer_registry says the consumer is absent, entry and tree both gone): a sentence the validator recognises as being only about PE's runner does not apply. Print it as not applicable because Program Execution is absent, and do not fail on it."
- "PE present: judged exactly as today."
- "PE partly present or its declaration broken, including a tree whose `run_campaign.py` is missing: still fails."
- "Any other sentence that says git or gh is denied still fails, with PE present or absent."

"Test all four. The PE-absent test keeps CANONICAL_LAW.md unedited in its copy and both validators must pass there. Do not edit the law."
