# Audit agent design (D1 + operator rulings, 2026-12-01)

Operator, verbatim: "a proper audit agent under each cto that impartially audits pr using /l9-pr-audit and validates that agent completed the work against the spec / contract so agents don't leave unfinished and or incorrect work. This is to catch what ci misses or won't catch."

Operator, verbatim: "Auditor findings should result in not simple patches but assertions and tests that fail -> agent fixes code so tests pass. Tests become part of the code."

Merge tool, operator verbatim: "Merge tool should be safe merge Py script. Same used by all. Pr remediation calls it. Wire that as the merge tool remove whatever's there now."

## A first-class mode (operator ruling)

The auditor is a first-class agent under every CTO, with its own projection profile. The semantics originate
in `Quantum-L9/.github` (cross-repo lane XG1: new `semantics/auditor_execution_projection.schema.yaml`, profile
`l9.projection/auditor-execution@1`, domain consumer binding, admission through `l9-projection-admission`, a
Semantic Foundation release). Cursor-Governance binds it exactly like coding-agent and architect modes
(G26: `governance/auditor-mode/MODE.yaml`, `ops/autonomy/auditor_mode.py`, `commands/auditor.md`, an
authority binding, `launch-spec --role auditor`). Until XG1 is released, G26 is BLOCKED and the auditor runs
under the protocol and the G13/G19/G20 gates. The full role hierarchy is in `HIERARCHY.md`.

## Who and where

- **One auditor per CTO pool.** Each CTO launches one auditor in its own pool (it takes one of the five
  slots), with `cto_mode.py launch-spec --role auditor` (G03a). The auditor is never the session that built
  the PR it audits, and never the proving CTO. The campaign lane record names the builder session; the
  verdict names the auditor; `audit_verdict.verify` refuses a verdict whose auditor equals the builder or
  the CTO (G20).
- **Role record.** `session_role.py register-auditor --cto-session <cto>` writes role `auditor` (G13);
  `MODE.yaml` gains `roles.auditor`, invariant `audit_before_merge` and `auditor_system_prompt` with a
  launch sentinel that `swarm_role_gate` checks (G03a, G13).
- **No outside audit step.** `/l9-pr-audit` runs inside the auditor session; no ChatGPT or other external
  audit is part of the flow.

## What it may not do

- Edit anything outside test paths, or edit outside its own `audit/<pr>-<sha>` worktree
  (`coding_agent_binding_gate`, G13).
- Push anything except its own audit branch, through `make pr` (the sanctioned path; G01/G19 still judge it).
- Merge (`merge_gate` denies the auditor like a swarm child, G19).
- Steer the builder or any session: every cross-session tool is denied (G13). It reports by transcript
  `CTO-STATUS:` lines like a coding agent, and by the verdict comment.
- Weaken anything: it never edits product code, so it cannot fix what it found.

## Before any push to a PR branch (MQ-E-LIVE)

- Run `python3 ops/autonomy/queue_membership.py --repo <owner/name> --pr <n>` first. Exit 0: not queued,
  push. Exit 20: the PR is in the merge queue, do not push. Exit 21-25: a read failed, do not push.
- No one pushes to a PR while it is enqueued: a push ejects the entry. A finding after enqueue is handled by
  dequeuing through `stack_safe_merge.py` first, then pushing, then re-auditing at the new head.
- `make pr` and the execution gate (`ops/autonomy/local_execution_gate.py`, on every surface and for every
  agent) run the same command, so a push onto an enqueued PR is refused mechanically as well.

## What it audits

At the PR's exact head, `/l9-pr-audit` against: (1) the lane brief (scope contract: objective, write paths,
tests, non-goals); (2) repository law; (3) a **conformance check** against the operator decisions linked to
the lane in the ledger (G23).

**Linking a PR to its ledger entries.** The CTO records each operator instruction verbatim with
`cto_campaign decide ask/answer` (mirrored to the registry, G04a/G04b). Each lane record carries
`decisions: [ids]`; `decide brief --ids` puts exactly those into the lane brief; the PR body carries a
`Decisions: D1,D10,…` trailer. The auditor audits against the union of the lane record and the trailer; a
trailer that omits an id the lane record names is itself a finding.

**Verdict per decision:** CARRIED, NARROWED, REINTERPRETED or SKIPPED, each with evidence. Any outcome other
than CARRIED makes the whole verdict FAIL (a partial carry-out fails).

**Worked example (the merge-tool lanes, G19 + G02 + G22).** Ledger entry: the operator's merge-tool
instruction above. The auditor proves, at the head under audit:
1. A repository-wide search (with the Grep tool; a Bash `rg 'gh pr merge'` is itself denied by `merge_gate`
   until G19's X3 fix lands) finds no executable merge path and no merge instruction other than
   `ops/autonomy/stack_safe_merge.py`, outside the allowlist: `gh pr merge`, REST `PUT …/pulls/<n>/merge`
   (gh api and curl), MCP `merge_pull_request` / `enable_pr_auto_merge`, prose in `MODE.yaml`, `commands/lcto.md`,
   `rules/*.mdc`, `skills/**`, `AGENTS.md`, `CANONICAL_LAW.md` (old text there must be superseded by a dated
   appended section, G21). G22's `test_single_merge_path_inventory.py` encodes this scan.
2. `skills/l9-pr-remediation/SKILL.md` (law 10, step 10) and `ops/autonomy/cto_train.py` call
   `stack_safe_merge.py`.
3. `merge_gate.py` denies each other transport in both `disabled` and `strict` (G19 tests).
If any of the three falls short, the decision is NARROWED and the verdict is FAIL.

## Findings become tests (red → green)

1. The auditor turns each finding into a failing assertion or test (red) in its own worktree, on branch
   `audit/<pr>-<sha>` created from the lane PR's head, touching test paths only.
2. It publishes them as a **stacked child PR** on the lane branch with `PR_STACK=auto PR_REMEDIATE=0 make pr`.
   That is ADR-0052's sanctioned route for files outside an open PR's footprint
   (`docs/decisions/ADR-0052-immutable-pr-remediation-via-stacked-publish.md:42-53`); a direct push of a new
   test file to the lane branch is denied by `first_publication_gate.py:666-675`. No gate is widened.
3. One writer per branch (rule 49): the builder writes only the lane branch; the auditor writes only the
   audit branch. Neither pushes to the other's branch, so the builder cannot weaken, skip or delete an
   auditor test (rule 95 also forbids it).
4. The builder fetches the audit branch read-only, runs the red tests, and fixes code on the lane branch
   (in-scope files). A fix needing a file outside the lane's write paths is a CTO-QUESTION.
5. The auditor merges the new lane head into its audit branch (merge, never rebase) and re-audits. When the
   child is green and the lane is green, the master merges the child into the lane branch with
   `stack_safe_merge.py --run --stack-parent` rules respected (child first, into the lane branch), so the tests
   become part of the lane PR; the auditor then posts PASS for the lane PR's final head; the master merges the
   lane PR. Tests become part of the code.
6. A finding that cannot be expressed as a test goes into `untestable_findings[]` with the reason; it blocks
   PASS until the CTO records a ledger decision accepting it.

**The auditor's write path (canonical, no gate change).** Evidence from the interim Odoo auditor
(2026-12-01T00:41Z): pushing its failing-test commits straight onto the open lane PR branch was refused. The
gate resolves the PR from the pushed branch name (`ops/autonomy/first_publication_gate.py:605-620` →
`ops/autonomy/open_pr_probe.py:86-98`, REST `pulls?head=<owner>:<branch>`); from a single-branch clone whose
local branch is not the lane's head ref, no open PR is found and the push is denied as a first publication
(`first_publication_gate.py:676-679`); with a matching ref, new test files are scope-expanding and ADR-0052
denies them (`:666-675`, `_scope_expanding_files :563-602`). No breakglass was used. The canonical route is
therefore the one this design already uses: the auditor publishes `audit/<pr>-<sha>` (base = the lane
branch) with `PR_STACK=auto PR_REMEDIATE=0 make pr`, and the master merges that audit PR into the lane branch
server-side with `stack_safe_merge.py` (no agent pushes new files onto the lane PR, so ADR-0052 and the gate
stay as they are for everyone). The interim practice of the builder merging the audit branch into its lane
branch locally and pushing is not adopted: that push carries new files and is exactly what ADR-0052 routes to
a stacked PR. If a refetch makes the local ref match, a retry is allowed once; it does not change the route.
**ADR-0052 and auditor tests:** the stacked audit PR is the canonical route; no exception is proposed. An
alternative, a scoped exception (the gate allows a push to an open PR's head ref when the session's role
record is `auditor` (G13) and every outgoing file matches the test-path globs), would loosen
`first_publication_gate.py:666-675` for one role; it is decision D16, not part of the design.

**File-Scope Invariant (ADR-0052).** The new test files widen the set of files that will land, but never
by a push to the open lane PR: they arrive in the separate child PR (its own footprint) and reach the lane
branch through a server-side merge by the master's one merge tool. Nothing in ADR-0052 or
`first_publication_gate.py` changes.

## The verdict record (G20)

- One PR comment on the lane PR: first line
  `l9-audit-verdict <owner>/<repo>#<n>@<40-hex sha> PASS|FAIL bundle=<sha256> auditor=<session>`, then the JSON
  record (`l9.audit-verdict/v1`): ledger ids and per-id conformance, audit-tests PR and head, untestable
  findings, builder and CTO sessions; every finding carries a required `governed_by` decision or invariant id. Mirrored into the campaign registry comment `verdicts[]` (G04b).
- **Survives a moved head:** the verdict names a sha; a new head has no verdict, so the merge stays blocked
  until the auditor re-audits. Old verdicts stay as history.
- **Integrity limit (D14):** every session posts as the operator's GitHub account, so the gate can prove a
  well-formed verdict for this exact head naming an auditor other than the builder, but not which session
  typed it.

## How a FAIL routes back

The auditor writes `CTO-STATUS: audit-fail <pr> <head> <verdict link>`. The CTO sends the builder
`CTO REMEDIATE <pr>` with the verdict and the audit-tests PR. The builder fixes until the red tests pass. The
auditor re-audits the new head. Only PASS at the final head lets the CTO report `ready-to-merge`.

## Does a missing verdict block the merge mechanically?

Yes, fail closed, in two places: `merge_gate.py` (before the `disabled` short-circuit, so it applies in both
modes) and `stack_safe_merge.py --run` (the one sanctioned transport), wherever `ops/config/merge-policy.json`
marks the repository `audit_required` (G19, G02, D13). Missing, stale, FAIL or unreadable ⇒ deny. This changes
merge authority (it narrows when a merge may run), so it is D10 for the operator, with D12 (auditor write
scope) and D14 (integrity limit). Until those land, the protocol (G03a) requires the master to read the
verdict line before merging.
