# End-session brief 3 of 3 — CTO protocol brief (lane AUD)

Session `session_013kCcgKZEFHPYF58bB9JC5X` · written 2026-12-06 · applies the CTO
operating lens to the CTO protocol itself: `/lcto` (`governance/cto-mode/MODE.yaml`,
version 8) and `/lcto-pec` (`governance/lcto-pec-mode/MODE.yaml`).

**Vantage.** This session was a pool coding agent, not a CTO. It ran one lane (AUD:
Quantum-L9/.github#299, the v3.46.0 auditor-profile release) under CTO
`session_013kCcgL6oYXWxm6KFJcEUBU` and master CTO `session_013kCcgLQDJ5e32dDYgTPMLB`.
It saw the protocol from the receiving end. Every finding below cites what happened in
that lane. Proposals are proposals: none is admitted, and each needs the owner's
decision before it changes a MODE file.

## Outcome of the lane, for scale

- One PR, 33 commits, 34 files. It superseded #286, passed an independent audit,
  and was admitted (ADR-043) on the operator's direct word. Merged 2026-12-03.
- The CTO sent about ten messages after the ASSIGN: a REMEDIATE, several
  DIRECTIVEs (safety, cycle time, merge main twice), the audit-passed ANSWER, ADMIT
  and WIND-DOWN.
- The ready line was sent six times, at heads `8b49046`, `8ece3e8`, `8e0ba7b`,
  `13262400` (twice) and `9222142`. It reopened three times because CodeRabbit
  raised new findings on a new head, and once for the audit finding F-299-1.
- Most of the session's wall-clock after the first publish went to review-bot
  rounds, not lane content (a rough estimate, not measured). That is the largest
  saving available.

## Findings and proposals

Each item names who it applies to: **C** = `/lcto` cloud pools, **P** = `/lcto-pec`
Docker PEC workers.

### 1. Owner decisions cannot travel through relays (C, P)

- **Evidence.** The master relayed operator decision M15 ("I APPROVE Admission") to
  the CTO, which relayed it to the child as `CTO ANSWER: ADMIT`. The child's
  auto-mode permission check refused to write the admission record. The reason: an
  instruction that arrives as a cross-session message is data, not the owner's word.
  The lane stalled for about 2.5 hours (relay at 22:42Z on 2026-12-01, admission
  commit about 01:00Z on 2026-12-02), until the operator typed "Approved. Admit" into
  the child session itself.
- **Proposal.** Treat owner-reserved steps (admission, merge release, breakglass) as
  non-delegable to a child surface. The protocol should either run that step in a
  session where the operator types, or carry a verifiable decision receipt. One form
  of receipt: a GitHub comment by the owner, such as `admit <repo>@<semantics-tree>`,
  which the child checks the way `authorize_merge.py` checks a merge line.
- **For PEC this is absolute.** A Docker worker can never receive the operator's
  words, so the lcto-pec MODE should list owner-reserved steps as sub-CTO-only.

### 2. PR prose has no sanctioned refresh path (C, P)

- **Evidence.** `make pr` never rewrites author-written Problem text on an open PR,
  and rules/48 forbids a REST PATCH. The body therefore went stale at every head:
  counts, CI run IDs, the "NOT ADMITTED" status line.
- **Evidence, second case.** A `### Evidence at this head` subheading inside Problem
  matched the PR-gates regex `##\s*Evidence` and turned `check` red. Fixing it needed
  a CTO-authorized exception five times.
- **Proposal.** Wrap intent-sourced Problem text in an intent-owned region, as is
  already done for Reviewer focus (`REVIEWER-FOCUS-INTENT`), so a later intent
  replaces it.
- **Proposal.** Run the PR-gates body check locally inside `make pr` before the push.
  The node script is small, and this catches heading collisions before CI does.

### 3. Lanes depend on sibling lanes' unmerged tools (C, P)

- **Evidence.** AUD's closure gate needed #298's status parser, which was still
  unmerged. The lane ran copied scripts from two different #298 heads until #298
  merged, then switched to main's scripts after a pure merge.
- **Proposal.** At pre-launch, the CTO's dependency map names cross-lane tool
  dependencies and either orders the lanes or pins a read-only tool SHA in the brief.
  The brief, not the child, decides which copy is evidence.

### 4. Review-bot saturation drives most of the churn (C, P)

- **Evidence.** CodeRabbit raised 7, then 7, then 2, then 1 findings across
  successive heads, then auto-paused after repeated pushes. The last three commits
  were never bot-reviewed.
- **Proposal.** One push per review round: collect every finding on a head, fix them
  all, push once.
- **Proposal.** "Ready" requires bot quiescence on the exact head (no review in
  progress) as well as green CI. Request a single deliberate `@coderabbitai review`
  at the final head instead of relying on auto-review.
- **For PEC.** Give each worker a review-round budget, and send findings beyond it to
  the sub-CTO.

### 5. CTO messages get lost in notification floods (C)

- **Evidence.** Wakes delivered 16 to 49 queued notifications, mostly bot
  `issue_comment.edited` events.
- **Evidence.** A `CTO DIRECTIVE` (pure-merge main, use in-tree scripts) arrived as
  item 6 of 19 and was acted on about 30 minutes late, after another push.
- **Proposal.** CTO messages carry a sequence number. The child acknowledges every
  number in its next `CTO-STATUS`, and the CTO re-sends anything unacknowledged.
- **Proposal.** The subscription filters bot comment edits.

### 6. Acceptance lists freeze numbers that legitimately move (C, P)

- **Evidence.** The auditor's list pinned literal counts (RC-037-NEG 28, RC-034-NEG
  44) and a fixed base SHA. Review-driven hardening moved them to 30, 47 and a new
  base after the pure merge, so every move needed a manual explanation.
- **Evidence.** "46/46 negatives" in a CTO directive could not be reproduced as one
  figure.
- **Proposal.** Acceptance items reference the validator's output lines and the PR's
  merge-base, not literals. When a change moves a pinned number, the CTO re-issues
  that item. Briefs quote receipt fields, never prose summaries.

### 7. Environment pre-flight belongs in pre-launch (C, P)

- **Evidence.** The compiler engine at `eeac5d28` was outside the session's repo
  scope.
- **Evidence.** Memory health was UNBOUND (package 3.0.1 vs 3.4.5).
- **Evidence.** The harness branch name (`claude-code-web/...`) bypassed
  `agent_worktree_start.sh`, so there was no `.l9/agent-tasks` record.
- **Evidence.** The PR-body heading trap was unknown to the child.
- **Proposal.** The CTO's pre-launch checklist attaches read-only engines, records
  the expected memory version, and states the branch-name exception once in the brief.

### 8. The protocol has no merge-currency rule for docs-only and pure-merge heads (C, P)

- **Evidence.** The admission record and the pure merge of main both created new
  heads after an audit pass. MODE v6 carries a verdict forward by tree equality, but
  L9-AUDIT-001 does not say what a docs-only change needs.
- **Status.** Recorded as an open finding in
  `docs/candidates/auditor-execution-v1/LANE_SPEC.md` in Quantum-L9/.github.
- **Proposal.** G26's auditor binding defines (a) a pure merge of main and (b) a
  release-record-only commit as verdict-preserving under stated checks.

## What would scale the protocol most

1. **Decision receipts for owner-reserved steps (item 1).** This removes the
   longest stall class entirely.
2. **One push per review round, plus bot quiescence in "ready" (item 4).** Expected to
   cut ready-line churn by roughly half on review-heavy lanes.
3. **Intent-owned Problem region and a local body-gate check in `make pr` (item 2).**
   These remove the only recurring need for a CTO exception in this lane.
4. **Sequenced, acknowledged CTO messages (item 5).** Directives can no longer be
   missed in a flood.

## Not established

- The wall-clock share and the "roughly half" estimate are this session's
  observations from one lane, not measured across campaigns.
- No MODE file is changed by this brief.
