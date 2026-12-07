# End-session brief 3 of 3 — CTO protocol brief (master CTO, memory-last-mile-v1)

Session `session_013kCcgPfPw3xp9K6NJXpS62` · written 2026-12-07 · applies the CTO operating lens to the CTO protocol itself: `/lcto` (`governance/cto-mode/MODE.yaml`, operating_protocol version 8 at `375dbe5b`) and `/lcto-pec` (`governance/lcto-pec-mode/MODE.yaml` 1.0.0).

**Vantage.** This session was a **master CTO**. It ran two sub-CTOs (about ten agents each) across l9-graphiti-memory, Cursor-Governance and l9-deploy for roughly eight hours (2026-12-01 16:00Z to 2026-12-02 00:15Z). It coordinated merge windows with a second master (`session_013kCcgLQDJ5e32dDYgTPMLB`).
- It never ran `/lcto-pec`, so every **P** item below is an inference from the same failure modes, not an observation.
- Every finding cites what happened in this campaign. Proposals are proposals: none is admitted, and each needs the owner's decision before it changes a MODE file.
- Tags: **C** = `/lcto` cloud pools; **P** = `/lcto-pec` Docker PEC workers.

## Outcome, for scale

- **l9-graphiti-memory:** 32 PRs merged by the master between 17:47Z and 23:56Z. v3.1.0 was released and verified (tag, PyPI and Release equal to the receipt).
- **Cursor-Governance:** 5 PRs merged in our windows, including #1315 (CTO-VELOCITY, now mode law).
- **l9-deploy:** #97 merged.
- **Operator approvals:** two GitHub `release` environment approvals. One more action was not an approval: the operator pushed the v3.1.0 tag by hand, which the protocol should not have needed (finding 1).
- **Pool cost:** the session records the master read at the halt show `cost_usd` between about $24 and $107 per session; the sub-CTO alone was $107. The halt came on "out of tokens" (finding 2).

## Findings and proposals

### 1. The operator's only action should be an environment approval (C, P)

**Evidence.**
- v3.1.0's tag had to be pushed by the operator, because the cloud transport refuses tag refs and the breakglass receipt write was refused.
- The GitHub Release could not be created over REST ("not permitted for this session type").
- The operator ruled: "this is the ONLY approval i should ever be asked to make and you must run those release commands not me!" (OPAPPROVE1).
- The fix was a workflow, l9-graphiti-memory #221 `release.yml`. The merged receipt admits. The workflow tags, dispatches `publish.yml` (a `workflow_dispatch` from `GITHUB_TOKEN` does start a run), polls it, and creates and verifies the Release. A backfill run needed zero approvals; a new version needs one `release` approval.

**Proposal.**
- Make "the operator touches only GitHub environment approvals" a standing `/lcto` invariant, so every CTO question is either decided from evidence or designed out.
- Lift `release.yml` into an l9-ci-core reusable workflow that every released repository adopts, so no CTO session ever needs a tag push or a REST release write.
- For P this is the only workable model, since a Docker worker has no route to the operator at all.

### 2. Cost is invisible to the CTO until the operator says stop (C, P)

**Evidence.**
- `get_session` already returns `external_metadata.usage.cost_usd` per session (about $24–$107 per agent here), but nothing in the protocol reads it.
- The campaign ran at full pool width until "Halt all work out of tokens. Seriously."
- The halt itself took 11 individual `interrupt_session` calls plus a trigger delete. Messages already queued could still restart sessions.

**Proposal.**
- `cto_campaign.py tick` sums `cost_usd` over the campaign's sessions and reports burn rate and total on every check-in.
- The campaign record carries an operator budget. Crossing 80% triggers an automatic wind-down to the critical path; crossing 100% triggers `cto_campaign.py halt`.
- `cto_campaign.py halt` is one command: interrupt every session in the campaign registry, cancel the CTO's triggers, archive every session with nothing to push, and list those that hold unpushed work.
- The campaign registry must hold session ids itself, because the `list_sessions` tag filter is unavailable and `children` only shows direct children.
- For P, container minutes and DeepSeek token spend take the place of `cost_usd`.

### 3. Archiving a CTO strands its children (C, P)

**Evidence.**
- After the operator's halt, lm-2 held 3 unpushed commits for l9-deploy #96. Its coordinator, the sub-CTO, had been archived without a `CTO TRANSFER`.
- The master relayed the operator's exact words "Continue. Push. Then stand down". lm-2 correctly refused them as data from a non-coordinator.
- The same failure class, a relayed owner decision being refused, cost lane AUD about 2.5 hours (see `session_013kCcgKZEFHPYF58bB9JC5X/03-cto-protocol-brief.md`, finding 1).

**Proposal.**
- Archiving a CTO is refused while it has live children that were not first transferred to the master or archived.
- The halt path transfers before it archives.
- Owner-reserved steps (a push after a stop, admission, breakglass) carry a verifiable decision record, such as an owner GitHub comment. The child checks that record, so the step no longer depends on who relays it.

### 4. The decision ledger is not durable (C, P)

**Evidence.**
- `cto_campaign.py decide ask` exits 4 when the registry mirror belongs to another CTO's claim.
- Chained with `&&`, the `decide answer` that followed never ran, so OPAPPROVE1 sat unrecorded for three hours, unnoticed.
- The master's ledger lived only in a local file, and its registry mirror never synced. Getting it into GitHub needed a hand export, now l9-graphiti-memory `master_decision_ledger.json`.
- A sub-CTO lost five lane questions across its own context compaction (answered 90 minutes late, D34–D38).

**Proposal.**
- A mirror failure is a warning with exit 0 once the local write has succeeded.
- Every `CTO-QUESTION` is recorded as a pending ledger entry the moment it is received, and `tick` lists pending entries, so compaction cannot lose them.
- The campaign ledger is committed to the campaign's docs folder at each check-in, not only at close.

### 5. Per-merge integration proof duplicated CI (C, P) — partly landed

**Evidence.**
- Memory PRs had a median of about 72 minutes from open to merge against 10–14 minutes of CI. The local integration re-run repeated suites CI had already run at the same head.
- Audits started only after that re-run.
- Cursor-Governance #1315 (now law) makes CI green at the live head plus an audit PASS at that head the per-merge proof, with the combined proof kept for close, release and cross-repo seams.

**Remaining.**
- The `make pr` local gate still duplicates CI. The other master's S12-LAW lane is amending CANONICAL_LAW §12 for this.
- Measure the effect: record open-to-merge time per PR in the integration receipt, so the next master compares numbers rather than impressions.
- For P, CI is the only proof a container's result can carry anyway, so this should be the PEC default from the start.

### 6. Audit cannot start itself (C; P by inference)

**Evidence.**
- "Audit at PR open" needs the auditor to see new heads. Coding agents may not send cross-session messages (role contract).
- The auditor may not `send_later` for PR watching (SessionStart surface rule).
- What works is a CTO-tick relay every 5–7 minutes, written into #1315. That means up to seven minutes of idle audit per head, plus CTO tokens for every relay.

**Proposal.** Either:
- allow the auditor a `send_later` exception scoped to its own campaign's open PRs; or
- have the auditor `subscribe_pr_activity` to each lane PR at publication, so GitHub events wake it directly.

The second option removes the CTO from the loop. For P, the auditor should stay a cloud session subscribed to PR events, not a container.

### 7. Shared strict main starved two masters (C)

**Evidence.**
- With two masters merging into Cursor-Governance, a strict up-to-date branch, every merge reset the other's PRs. Five of the other master's PRs, audited hours earlier, never reached green-and-0-behind.
- The fix was negotiated in chat: windows, "GAP YOURS", then alternating 35–50 minute slots.
- Memory main is non-strict, so it merged green-and-mergeable PRs while behind with no conflict at all.

**Proposal.**
- The merge queue is the real fix: the other master's MQ chain plus §6.2.17.
- Until it is on, make the window a machine lease in the claims registry (holder, expiry, priority class), not prose.
- In the launch spec, record whether the base branch is strict, so a CTO knows up front whether catch-ups cost a CI cycle.

### 8. Sub-CTOs could not merge, so the master became the bottleneck (C)

**Evidence.**
- Operator decision D6 gave merge authority to master-directed merges.
- The auto-mode classifier still refused `stack_safe_merge.py --run` in the sub-CTO sessions (friction `subcto-merge-refused`).
- Every merge therefore needed a ready line sent to the master, a REST re-verification and the merge itself in the master session. That is three hops per PR across about 37 merges.

**Proposal.**
- A recorded operator merge grant (D6-style) should be readable by the classifier in the sub-CTO session, so the sub-CTO merges its own lanes.
- The master keeps only cross-repo windows and releases.

### 9. Verbs need definitions (C, P)

**Evidence.**
- The operator said "queue it as a lane in l9-ci-core". The master read "queue" as ASSIGN and started an agent.
- The operator corrected it: "i said LOCKFILE stays out of scope".

**Proposal.** Define the verbs in MODE.yaml:
- **QUEUE** = a backlog entry with no owner and no agent.
- **ASSIGN** = start a lane.
- **DEFER** = park published work as draft, with a handoff pointer.
- **HALT** = finding 2's `halt`.

### 10. Pool legibility and handoff should be automatic (C, P) — partly landed

**Evidence.**
- At the operator's request, sessions were archived, renamed "lane — state" and tagged `blocked-by:<PR>` by hand. That is now optional law in #1315.
- End-of-campaign handoff happened only when the operator asked, twice: the DEFER33 handoff, then this brief set.

**Proposal.**
- `tick` applies titles and tags itself.
- Campaign close (or `halt`) generates the three end-session briefs and the campaign handoff doc as a required step, using this folder layout.

## What worked and should stay

- **One writer per file, negotiated across masters before editing.** E3, CTO-VELOCITY, G26 and S12-LAW each had a single named writer and an order, and there were no conflicts.
- **Designing out operator asks.** A secret the repo already consumes (`GH_TOKEN`) replaced an App-visibility settings change. An `--all-granted` default replaced a new production secret. A server-side compatibility rule replaced a 3.1.1 release.
- **Independent verification before every merge:** live head, behind count, and checks read directly over REST, never only from the child's ready line.
