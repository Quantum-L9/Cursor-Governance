Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: AUTH-AUDITOR
Brief-Kind: builder
Brief-SHA256: a26a3cccef167802461c5f5c161fcc7b962a92ffda882e314e9bce53699c0cb6
Repository: Quantum-L9/Cursor-Governance

# AUTH-AUDITOR: an auditor writes tests and evidence, on every route, and never merges

## CONTEXT
The operator approved this change on 2027-01-01. The role law in `governance/cto-mode/MODE.yaml` and the docstring of `ops/autonomy/coding_agent_binding_gate.py` already say what an auditor may write. This lane makes every tool follow the same rule.

## WRITE PATHS
- `ops/autonomy/coding_agent_binding_gate.py`, `ops/autonomy/merge_gate.py`, `ops/autonomy/session_role.py`: only what this spec names
- their tests under `tests/ops/autonomy/`
- `docs/campaigns/12-31-26/autonomy/lanes/AUTH-AUDITOR.md` (this spec)

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/AUTH-AUDITOR.md`, with the `Brief-SHA256:` line in its header.

1. A shell command of an auditor session is judged by the same rule as its file tools: it writes test paths and its evidence. Reuse the existing shell write check for CTO sessions (`cto_bash_write_decision`) with the auditor's paths; no second parser.
2. Evidence an auditor needs today keeps working: its scratchpad, throwaway clones and copies there (in which it changes or removes product files to try something), `.l9/**`, the audit tools under `skills/l9-pr-audit/`, `audit_patch.py`, `audit_verdict.py`, its State notes, reading, git fetch and worktrees, running tests, and posting a verdict.
3. The merge gate refuses every merge transport for a session whose role is auditor, in every mode of `ops/config/merge-authority.json`, in the same place and the same way as it does for a swarm child. The message names the role and what to do instead.
4. Builders, CTOs and sessions without a role: no decision changes.

Acceptance criteria:
- Each rule has a test that fails on the main this branch starts from, and each item of point 2 has a test that passes before and after.
- Routes covered: redirection, tee, cp, mv, rm, sed -i, git apply, checkout and restore of a path, an interpreter program, xargs, a command in `bash -c`, and a write after `cd`.
- The existing tests of both gates pass unchanged. If one has to change, tell me first.
- The time of the gate for an ordinary command stays within its budget; give both numbers.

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

---

The brief ends here. The rest is the builder's.

## HOW IT WORKS

- **One check, two roles.** `auditor_bash_write_decision` calls `cto_bash_write_decision` with the auditor's paths. The command parser, the derivation of write targets and `is_allowed_write` are shared.
- **Where an auditor writes.** Test paths, as for its file tools. Its own session scratchpad, with everything in it. `.l9/**`, except the account's role and assignment records under `~/.l9/cto/`. A link that leads out of these places does not count.
- **Throwaway clones.** A git command that works in a clone inside the scratchpad may rewrite that clone. When git is pointed at another work tree, it may not.
- **Writes the text does not show.** They are refused, as for a CTO, with one difference: inside the scratchpad they pass when the command names nothing outside it.
- **Opening `cd`.** An auditor's commands often open with `S=<dir>; cd $S;` or `cd <dir> || exit 1;`. When the directory exists, the rest is judged from there.
- **Merging.** `_role_merge_reason` answers for swarm children and auditors, in the two places that already answered for swarm children.

An auditor that wants to try a product change clones or copies the repository into its scratchpad and changes it there.

## TESTS

- `tests/ops/autonomy/test_auditor_write_effect.py` holds the rule: every write route, what an auditor needs, the other roles, and merging.
- `test_git_side_effects_do_not_bind_other_roles` in `test_gate_fx_program_feed.py` lists the roles that git's output options and program settings do not bind. By the operator's decision an auditor is judged by the auditor's write rule, so the auditor leaves that list. Builders and sessions without a role stay in it.
- `test_a_git_side_effect_is_for_the_auditors_own_clone_only` takes its place for the auditor. It runs every command of the same list twice: refused on the checkout under audit, allowed in the auditor's own clone in its scratchpad.
