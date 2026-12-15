# FP-3 — Chief of Staff detection checklist, and its first run (2026-12-15)

MC-A332. Qualifies the Chief of Staff (CoS) responsibility that
[`05-chief-of-staff-versus-strategic-planner.md`](05-chief-of-staff-versus-strategic-planner.md) and
[`08-chief-of-staff-missing-responsibility-in-founder-promotion.md`](08-chief-of-staff-missing-responsibility-in-founder-promotion.md)
describe, using only mechanisms that already exist: the Executive Intelligence Brief and its index
(FP-4), the scheduled check-in, the CTO ledgers (`decisions.json`, `sends.json`, `campaign.json`) and
GitHub. No new runtime, node or service.

Doc 08 sets the core check (`:22`, "Is every eligible piece of authorized work actually
progressing?") and four outputs (`:98-103`): no intervention, a steer to Master, a request to the
Planner, or a reserved decision for the Founder. Every rule below ends in one of those.

Labels: **observed** = read in the named source; **inferred** = my reasoning from observed facts;
**UNKNOWN** = not established.

## The checklist

Each rule is a predicate over named evidence. A rule *fires* when its predicate holds; a firing is a
finding only when its evidence is cited. Doc 08 names "deviation" only; the other four category names
come from the MC-A332 brief and doc 09 (`09-…:63-69`).

| Id | Category | Predicate (fires when) | Evidence read | Default output |
| --- | --- | --- | --- | --- |
| COS-1 | Neglected responsibility | A responsibility with a declared obligation or cadence has no record newer than twice its cadence, or an obligation the contract makes mandatory has no record at all. Example: a Founder answer appears in campaign state but has no `decisions.json` entry (MODE.yaml `:668`, `:1042` require every authority-reserved question and answer recorded in the ledger). | `decisions.json`, `STATE.md`, `campaign.json` `checkin`, intelligence index dates | Steer Master |
| COS-2 | Strategic deviation | Work (commits, audits, sends) lands on a subject a recorded Founder decision put out of scope, or an approved priority has had no activity for one check-in cadence while out-of-scope work moves. | `decisions.json` notes, Founder-reserved queue, PR timelines and comments | Steer Master; Founder only if the scope is itself unclear |
| COS-3 | False blocker | A reported blocker (CTO-BLOCKER, "BLOCKED", "awaiting") whose release condition is already satisfied, is inside the reporter's own authority, or cannot be changed by any action of the party asked. | Session transcripts, PR state, ledger answers | Steer Master or the reporter; protocol fix to Planner if structural |
| COS-4 | Underutilized capability | A shipped capability whose evidence footprint in the window is zero while the work it serves is happening by hand. | Code (`cto_campaign.py` subcommands), ledgers present or absent, transcripts | Steer Master |
| COS-5 | Superior opportunity | An existing artifact or mechanism reaches a pending objective with less new construction than the current plan. | Repository artifacts, the plan or brief that names the objective | Request to Planner (adopt in-lane when the lane owns it) |

Evaluation rules: each finding names its sources with path:line or PR and timestamp; a rule whose
evidence is unavailable reports UNKNOWN, never "no finding"; a finding never authorizes an action
(the CoS steers; Master acts within its grant).

## First run, against today's evidence (2026-12-15)

Evidence read: the master campaign's committed state on `claude-code-web/great-mayer-1232tk-stack`
at `02ed832a` (2026-12-15 19:38Z; `docs/campaigns/MASTER-CONT-2026-12-14/{STATE.md,decisions.json,campaign.json}`,
PRs #2136/#2140); open PRs in Cursor-Governance and `.github` at ~22:30Z; this lane's own transcript
(directives MC-A311, MC-A320, MC-A332, MC-A352). The live `.l9/cto-mode/` files and `list_sessions`
data were not available on this machine (requested from the CTO). Each finding below was chosen
because the Founder had not raised it today.

### COS-1 Neglected responsibility — the decision ledger misses today's Founder answers

- Observed: `decisions.json` at `02ed832a` holds 6 decisions, MC-A219–MC-A224, all asked and answered
  between 18:07:57Z and 18:12:20Z.
- Observed: `STATE.md` in the same commit records later Founder decisions: the WP1–WP7 scope approval
  at 19:15Z ("Ledger MC-A251–MC-A257"), the directive that a CG auditor runs despite MC-A220 ("Founder
  directive overrides MC-A220 for CG PRs only"), and "Cancel it" for Memory Publish run 47211002354 at
  19:38Z. None of them is in `decisions.json`.
- Inferred: `STATE.md` "Resumption" tells a successor Master to run `cto_campaign.py decide restore`,
  which restores from `decisions.json`. A successor would lose every Founder answer after 18:12Z,
  including the override of MC-A220.
- Disposition: **steer Master** — record each of those answers with `decide ask` / `decide answer`
  (verbatim notes are already in STATE.md) and push the ledger with the next state commit. No Founder
  action needed.

### COS-2 Strategic deviation — audit capacity spent on a parked PR

- Observed: MC-A224 (Founder verbatim): "previously parked D3 architectural initiatives are not [in
  scope]". The Founder-reserved queue item 6 holds "Whether to unpark #2133 (D3 cancellation fix)".
- Observed: #2133 has had no commits since 2026-12-14T21:28Z, yet at 2026-12-15T20:49:54Z the CG auditor
  (`session_013kCcgLRwDcCZkhumfhKaaH`) posted a full `AUDIT FAIL` on it at `f0e63ccb`, routed as "CTO
  AUDIT MC-A302 item 4 (first audit)".
- Observed: in-scope CG work in the same auditor's commission (#2125 WP5; #2135 → #2134 → #2128) was
  waiting on audit and Founder merges at the same time (STATE.md reserved queue items 2 and 6).
- Disposition: **steer Master** — remove #2133 from the auditor's queue until the Founder unparks it;
  keep the AUDIT FAIL as evidence for that decision.

### COS-3 False blocker — this lane's own CTO-BLOCKER on MC-A332

- Observed: MC-A332 (ASSIGN) arrived at 21:08:15Z. This lane answered with CTO-BLOCKER: it was "not
  idle" because PR `.github#418` was short of ready-to-merge.
- Observed: #418 was then frozen by the CTO's own HOLD (MC-A320). No action by this lane could move
  it, and `mergeable_state` was only waiting on a check run that finished at 21:24Z.
- Observed: the lane restated idleness at ~21:26Z, but FP work started only after MC-A352 at 22:21:24Z:
  about 73 minutes of an available builder spent waiting.
- Inferred: the idle rule reads literally on a PR the coordinator itself froze. The blocker could not
  be released by anything the coordinator asked of this lane, so it was a question about the rule,
  not a blocker.
- Disposition: **request to Planner (protocol)** — state in the child protocol that a PR held by the
  coordinator's own HOLD does not make a child non-idle, and that a rule-interpretation doubt is a
  CTO-QUESTION with the lane started, not a CTO-BLOCKER.

### COS-4 Underutilized capability — the send ledger and the check-in tick leave no durable trace

- Observed: `cto_campaign.py` ships `send record|ack` (`ops/autonomy/cto_campaign.py:3746-3758`),
  writing `sends.json` (`l9.cto-sends/v1`, `:2179-2194`) with kinds ASSIGN, ANSWER, DIRECTIVE,
  REMEDIATE, TRANSFER and READY (`:2182`).
- Observed: the durable campaign folder (#2136/#2140) carries no `sends.json`, though this lane alone
  received four numbered directives today (MC-A311, MC-A320, MC-A332, MC-A352).
- Observed: `campaign.json` at `02ed832a` has `checkin.last_tick_at: null` and `last_digest: null`
  with `cadence_min: 10`, about 90 minutes after the relaunch (MC-A219, 18:08Z).
- Inferred: either the master's tick and sends are not being recorded, or they are recorded only in the
  live workspace and never reach durable state. UNKNOWN which; the live files were not available. In
  both cases FP-5 cannot count relays or recovery from durable state (see FP-5).
- Disposition: **steer Master** — record each directive with `send record` and include `sends.json`
  and `tick-snapshot.json` in every durable state commit.

### COS-5 Superior opportunity — the brief already had a stable-id format

- Observed: the 2026-12-07 and 2026-12-09 Master CTO Intelligence Deltas carry stable finding ids
  (`signals[].id`, e.g. `cursor-governance:scu-2026-12:consolidated-cto-handoff`). The 2026-12-10 and
  2026-12-12 briefs dropped the delta and carry no ids (FP-4 census, `docs/progress-reports/INTELLIGENCE_INDEX.md`).
- Inferred: restoring the existing delta gives every finding a stable id with no new id scheme, schema
  or parser. Parsing prose briefs, or inventing an id scheme, would have cost more.
- Disposition: **adopted in this lane** (FP-4 indexes `signals[].id`; the prompt's appended delivery
  contract requires the delta) and reported to the Planner as the intended shape of the brief.

## Not covered

- `list_sessions` data (session idleness, failures) was not available here, so COS-3 and COS-4 were
  evaluated on ledger, PR and transcript evidence only. A second run with the CTO's relay can add
  session evidence.
- This is one run. Doc 08's qualification sequence (`:133-161`), including the healthy-campaign negative
  control, is not run here.
