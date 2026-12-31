Brief-SHA256: fe22cbe2254fbd57124be7e6666243a01d34c9abcbe4623bdce74d32244d5ce5

Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: AUD-SHALLOW
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance

# AUD-SHALLOW: the self-registration check refuses when the history is missing

## CONTEXT
An auditor must not register itself in `docs/campaigns/<campaign>/cto-grants.json`. Two readers check that by finding the commit that added the auditor and reading its message: `_self_registered` in `ops/autonomy/supersede_verify.py` and in `ops/autonomy/coding_agent_binding_gate.py`. In a shallow clone that lacks the adding commit, git reports the oldest commit it has as the one that added everything. The check then reads the wrong message and accepts an auditor that registered itself. Cloud sessions clone governance with one commit, so this is the normal state there. The CTO reproduced it in fixtures at 923a8745. No live record was self-registered.

The master approved this lane as CTO ANSWER [DOM-Q7b]. It makes an existing check do what it already claims. It trusts nobody new, and where the records are read does not change.

## WRITE PATHS
- `ops/autonomy/supersede_verify.py`
- `ops/autonomy/coding_agent_binding_gate.py` (only `_self_registered`, `registered_auditors`, and what carries their reason to the refusal text)
- `ops/autonomy/audit_patch.py`, `ops/autonomy/audit_evidence.py` only to pass that reason on in their refusal
- `tests/ops/autonomy/test_supersede_verify.py`, `tests/ops/autonomy/test_aud_patch_route.py`, and one new test file beside them if neither fits
- generated files that the existing generators rewrite
- `docs/campaigns/12-31-26/autonomy/lanes/AUD-SHALLOW.md` (this spec)

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/AUD-SHALLOW.md`.

- When a commit that added the auditor sits at the edge of a shallow history, its real author is unknown: refuse. The edge commits are listed in the repository's shallow file; let git name that file, so that worktrees work too. An unreadable state is a refusal.
- One rule, used by both readers. Do not write it twice.
- The refusal names the repository and the exact command that fetches the missing history, so that a cloud session can clear it in one step. Run that command in a shallow clone and check that the governance gates allow it for a CTO, a builder and an auditor session. If a gate refuses it, write a CTO-QUESTION; do not change the gate.
- No reader fetches by itself.
- `CU-HARVEST-12-17` is refused today although a builder registered its auditor, because a squash merge joined the commit messages. That is too strict, not unsafe. Leave it and do not loosen the check.
- `ops/autonomy/first_publication_gate.py` calls `registered_auditors`. Do not edit it.

Acceptance criteria, each a test, in both readers:
- Self-registered, shallow clone: refused. This test fails on the code before this change.
- Lawful, shallow clone without the adding commit: refused, and the text holds the repository and the command.
- Lawful, after that command has run in the same clone: accepted.
- Lawful, shallow clone that still holds the adding commit below its edge: accepted.
- Publishing from a shallow clone with no auditor commit involved gives the same decision and text as before this change.
- The existing tests pass with their assertions unchanged.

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
