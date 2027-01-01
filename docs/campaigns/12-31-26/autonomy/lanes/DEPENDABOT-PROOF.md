Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: DEPENDABOT-PROOF
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: cebe938762c8a5ad89276838d323cce23fde0d78a8776c0b49b3806e04bd7ed7

# DEPENDABOT-PROOF: the State client check says "not run" where it cannot run, and names the true cause when a download fails

## CONTEXT
`.github/workflows/state-client-install.yml` needs the private-read credential. A Dependabot run does not get it, so the check is red on every Dependabot pull request although nothing failed. Second, when the released State wheel cannot be fetched, the step prints only "release not found". The same text appears for a release that is really missing and for a used-up hourly request limit, and the reader cannot tell them apart.

## WRITE PATHS
- `.github/workflows/state-client-install.yml`, nothing else under `.github/`
- `tests/ops/state/test_state_client_install.py`, and one new test file beside it if the workflow's rules need their own
- `ops/scripts/post_merge_reuse.py` and its existing tests, only if item 3 needs it
- `CHANGELOG.md` (one line under Unreleased) and `docs/campaigns/12-31-26/autonomy/lanes/DEPENDABOT-PROOF.md` (this spec)

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/DEPENDABOT-PROOF.md`, with the `Brief-SHA256:` line in its header.

1. A Dependabot pull request without the credential: the proof job does not run and shows as skipped, and the run's summary says in one sentence that it was not run, why, and that this proves nothing. It is neither red nor passed.
2. Every other run without the credential fails as it does today. A missing credential on our own branches stays an error.
3. A run that was skipped never counts as a proof, also not for the reuse after a merge. Show that with a test.
4. No credential reaches a run of foreign code: no `pull_request_target`, no new secret, no wider permission, no change to who can read what.
5. When fetching the State wheel fails, the step prints the HTTP status of the release lookup and what is left of the hourly request limit, with the time of its reset. A used-up limit is named as that. A release that is really absent stays named as absent. Any other status is printed as it is. No secret, no header and no response body is printed.
6. One wait, and only for a used-up limit whose reset is less than five minutes away; otherwise the step fails at once and names the reset time. No other retry.
7. The binding, the digests and the import proof stay as they are.

Look up the current GitHub Actions and REST documentation for the rate-limit headers, the skipped state of a job and the contexts you use, before you write.

Acceptance criteria:
- The tests read the workflow and cover: Dependabot without credential, own branch without credential, limit used up with near and with far reset, release absent, other status.
- The shell part that decides between these cases runs in the tests with made-up answers, not only by text comparison.
- The check is green on this pull request.

## BACKGROUND
"PEC" means the whole Program Execution (PE) subsystem under `environment/program-execution/`. Law requires a one-way dependency: PE consumes root governance, root never needs PE. PE stays installed and must keep working: do not plan, propose or perform its removal. The Phase 1 results are in `docs/campaigns/12-31-26/autonomy/lanes/`. Do not open L9-ROLE-GRANTS-Design-Pack.zip and do not repeat the audit. Re-check what you use against current origin/main.

## LIMITS FOR EVERY PHASE 2 LANE
- Grants are out of this campaign: no analysis, matrix, change or proposal about them.
- This repository is public. A finding that one of our own controls does less than it promises goes to me in your transcript only: never into a file, commit, test, pull request or comment, and not as a hint.
- Not yours to change, unless this brief names the exact file and what for: role and permission checks, gates, hooks, `make pr`, `ops/scripts/run_pr_gate.sh`, `ops/scripts/open_pr_after_gate.sh`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `ops/autonomy/topology_ceg.py`, `ops/autonomy/planner_ceg.py`, and the boundary guard and its allowlist. A new reference to PE fails the guard; take PE paths from the existing constants.
- No new framework, registry, startup check, decision engine, scheduler or State store.
- PE-absent proofs run only in a temporary copy, never in a live checkout. If a gate refuses a step, stop at it and tell me.
- Failing tests are evidence. Never skip, weaken or delete one to get green. Keep new tests cheap: the pull-request phase has 120 seconds for all of them.

## PUBLISH
Run the targeted tests, commit your own paths, then in two separate calls: `python3 ops/autonomy/l4_local.py authorize-release`, and `PR_REMEDIATE=1 make pr`. Write `CTO-STATUS: published` with the pull request number and head as soon as it is open. Own it until CI is green, threads are resolved and it has no conflict, then write `CTO-STATUS: ready-to-merge` with the number and head, then idle. Never merge. The pull request names its revert point and what a running session will notice.

## REPORT
Report the mode JSON if you re-bind it, then blockers, questions, publication and completion only.

## BUILDER NOTES (after the brief; the digest covers the brief only)
GitHub reports a skipped job as "Success", so a skipped proof does not hold up a Dependabot pull request; this check is not a required one, and the proof runs after the merge.
