CTO_PROTOCOL_SURGICAL_CHANGE_PLAN (revision 3)
Context

The operator supplied a feedback corpus (CTO_Behavior_Improvement_Corpus.yaml, revision 8: 8 feedback items, 7 findings, 28 regression tests) about master CTO behavior in /lcto mode. Revision 1 of this plan was reviewed (review CTO-PRV-001, verdict REVISE_BEFORE_EXECUTION, amendments R1 to R10). Revision 2 answered the verdict summary before the amendments were available. Revision 3 reconciles the plan with all ten amendments, the mode-isolation matrix and the final-acceptance list, after re-verifying each source claim the review cites.

The change stays inside existing mechanisms: the CTO contract, its command file, the campaign tool, the role gate, the mode evaluator and the SessionStart hook. It adds no repository file, no schema file, no upstream change, and no change to projection bindings or generated bundles.

This is a planning artifact. Nothing in either repository was changed. Approval of this plan authorizes packaging and delivery of the plan only. Implementation needs a separate, explicit execution authorization.

After approval (planning deliverable only): write this content as CTO_PROTOCOL_SURGICAL_CHANGE_PLAN.md, package CTO_Protocol_Surgical_Change_Plan.zip, verify the archive, deliver it as a download tile, stop.

0. Reconciliation with review CTO-PRV-001
Amendment	Verified against source	Disposition in revision 3
R1 complete handoff for every operator action	W1 and W2 of revision 1 touched only item (e) and BLOCKERS	One generic operator-action rule in minimal_operator_pings; BLOCKERS and item (e) cite it (W1, W2)
R2 close fire-and-forget at dispatch and authorization	record_send (cto_campaign.py:2428-2455) records after the send. The role gate is a PreToolUse seam on send_message and create_session (settings.template.json:213, swarm_role_gate.py:526-543)	Dispatch intent is committed first; the gate refuses a root CTO's new-task dispatch or launch without it; intent, observed send and acknowledgement are separate facts (7.1, 7.2)
R3 positive master identity, failure-safe persistence	reporting_cto_record returns {} for absent records (session_role.py:164-171); cto_session_mode (:198-232) is the positive seam	Positive root-CTO identity plus owner binding; locking, atomic replace, verified commit, recovery; indirect-publication tests (7.1)
R4 lossless recovery and operator access	Revision 1 re-added items with new ids	Same ids and full history through ledger export and ledger import; operator access path stated and demonstrated; durability qualified (7.1, 14)
R5 restore context without touching other modes	_l9_bounded takes a floor, runs with the whole remaining budget and runs unbounded without run_with_timeout (hook lines 63-72). /lcto-pec on, off, status call the /lcto path (cto_mode.py:1659-1695). A marker of another session is refused (projection_mode.py:858-866)	Identity-gated recovery with a real ceiling, explicit UNKNOWN on failure, activation-time recovery in cto_mode.py on for a root CTO only (7.5, 7.6)
R6 harden autonomy consumption, not upstream law	Only L9-AUTONOMY-003 is emitted (cto_mode.py:1567-1610). Appraisal consumers: check_sv_appraisals, sv_appraisal_entries, appraise_boundary, appraisal_main (:1719-1736), one test module, one spec doc	Three statements emitted; unique-responsibility inventory (section 10); appraisal code and its tests kept; PEC follows /lcto by operator decision D-6
R7 exact caps and escalation from live counts	Pool record holds live members with roles (session_role.py:2231-2285); archived members are removed by the existing PostToolUse hook; caps are prose today	Caps counted per ownership pool at the gate; lift recorded through the existing decision record; table-driven tests (7.3)
R8 auditor hold without contradicting other modes	commands/lcto.md:421-423, MODE.yaml:429, PEC contract and prompt require one auditor. ready-check requires a well-formed AUDIT PASS at the live head with or without auditors (cto_campaign.py:2307-2388). merge-policy.json is off by default and report for Cursor-Governance	Hold scoped to /lcto; every conflicting /lcto line superseded; audit evidence and live-head gates unchanged; PEC in a separate change by decision D-5 (W4)
R9 reclaim only verified completed scopes	The stand-down contract already exists (MODE.yaml:433-445, pool_legibility, reconcile_stand_down cto_campaign.py:853-912)	The new signal is a candidate only; archive still requires the existing stand-down and clean ARCHIVE-CHECK; grandchildren go through their own CTO (7.4, W8)
R10 closed-loop sweeps, isolation, behavior gate	check_in line 838 says "launch nothing", contradicting the 2026-12-08 fresh-relaunch rule. stoppable depends on pending audit only (cto_campaign.py:3074). Only the CTO contract defines reporting_cto_system_prompt	Check-in consolidated; per-session census; unacted findings; stop condition scoped to the ledger owner; numeric pin moved to CTO-specific validation; pre-merge cross-mode and runtime evidence (W6, 7.4, 11)

Mode-isolation matrix: section 11.2. Final-acceptance items: unsupported READY verdict removed (section 16); decisions confirmed against the operator's actual answers (section 1); commit topology fixed (section 12); manifest arithmetic reconciled (section 6); upstream follow-up removed (section 10).

1. Executive decision summary
Item	Value
Feedback items / findings / regression tests	8 / 7 / 28
Distinct root causes	6
Authoritative source files to change	7
Existing test files to change	9
Files deleted / new repository files	0 / 0
Generated files to regenerate	0
Upstream (.github) changes	0
PRs	1 (a separate PEC auditor change follows, not planned here)
Verdict	Plan ready for review. Not ready to merge until section 11 evidence exists

Operator decisions recorded in this session (2026-12-18, answers quoted as given):

#	Question	Answer
D-1	Which cap should the master CTO protocol state?	"10 CTOs, or 5 + 10 own"
D-2	Where should the campaign ledger live?	"Cloud checkout (Recommended)": its own local git repository with no remote in the master's cloud workspace; lost if the container is reclaimed
D-3	How far should the plan slim the projection set?	"a and also drop strategic value" (a = drop architecture@1)
D-4	Auditor reading	"Auditor suspended (Recommended)"
D-5	Does the suspension cover /lcto-pec?	"PEC too, separate PR (Recommended)"
D-6	What happens to PEC's projection selection?	"PEC follows /lcto (Recommended)"
D-7	Coding-agent cap for a CTO with no sub-CTOs	"Five (Recommended)"

At implementation these seven are quoted in the PR description and in the contract wording with their date, as the contract already does for earlier rulings.

2. Revision-bound authority and evidence references
Subject	Coordinate
Cursor-Governance plan baseline	6aad90d8c34f284bcb0798bde01e360b6821263e (2026-12-18 2:31 PM EST), the revision the review inspected
Cursor-Governance origin/main at last check	e2729a0423c703a727764eb6bd22fc855ccf6d49 (2026-12-18 3:54 PM EST). 30 commits and 45 files ahead; none of the 16 files in section 6 changed. Line numbers below were re-read at this head
.github authority main	d039edf35975b8faf698e359d1c5a13ddc87e7e7
Admitted release / head	v3.60.0 / a30491ef6619ab0b2d629d494e86c475b3e0ff59
Architect mode in this session	ACTIVE, 0 blockers, 7 views, all current at authority main
Autonomy view	generated/governance/autonomy/composed.json, composition sha256:35936f22a694…249d5f, source class invariants
Technical-coordination view	generated/governance/technical_coordination/composed.json, composition sha256:a810d6853d44…ecf961, source class invariants: L9-INTEGRATION-001, L9-SIGNAL-004, L9-MONOTONIC-001, L9-OWNER-001
Open PRs	16 at 3:55 PM EST; none changes a file in section 6 (first 100 files of each checked over REST)

L9-SIGNAL-004, already bound in CTO mode through technical-coordination@3, requires a consequential signal claim to distinguish production, attempted delivery, verified delivery, recipient acceptance and later consumption. The dispatch stages in 7.1 realize that admitted obligation; they add no semantics.

3. Feedback coverage and disposition matrix
Feedback	Finding	Change	Amendments
FB-001, FB-002 links and copy-ready text	BF-001	W1, W2	R1
FB-003 forgotten plan	BF-002	Ledger, recovery	R2, R3, R4, R5
FB-004 autonomy projection without effect; slim the set	BF-003	Evaluator output, selection	R5, R6, R10
FB-005 caps, cap-lift, no auditor	BF-004	Caps at the gate, W3, W4	R7, R8
FB-005 archive finished agents, keep their signals	BF-005	Candidate signal, W8	R9
FB-006 sweeps	BF-006	W6, census	R7, R9, R10
FB-007, FB-008 campaign ledger, loaded at every start	BF-007	Ledger, gate, recovery	R2, R3, R4, R5, R10

Corpus exceptions kept: never invent a link or command; idle is not complete; a no-change sweep is valid; no cap question when remaining work is dependent; a ledger entry authorizes nothing; never push the ledger unasked; cancelled work is not reopened and deferred work is not nagged.

4. Current architecture and affected seam map
.github semantics → committed bundles generated/governance/<dir>/composed.json
  → governance/projection-bindings/*.yaml (shared by cto, architect, planner modes)
    → governance/cto-mode/MODE.yaml  selection (9 required) + operating_protocol
      → ops/autonomy/cto_mode.py on [--mode lcto-pec]  (one evaluator for /lcto and /lcto-pec)
        → commands/lcto.md → agent context window
State:  <workspace>/.l9/cto-mode/*.json via ops/autonomy/cto_campaign.py (gitignored, container-local)
Pools:  $HOME/.l9/cto/pools/<cto>.json (live members with roles), maintained by an existing PostToolUse hook
Gate:   PreToolUse on mcp__claude-code-remote__.* → ops/autonomy/swarm_role_gate.py
Start:  environment/agents/adapters/claude-code/hooks/session_start_claude_governance.sh (no CTO content; PE workers exit early)

Facts at e2729a04:

One evaluator and one selection serve /lcto and /lcto-pec; the PEC contract extends the CTO contract by narrowing only.
The projection read is an instruction (commands/lcto.md:63-66); nothing checks it. Autonomy is 3,632 of 414,370 bound bytes, and only L9-AUTONOMY-003 reaches the on output.
The autonomy bind moved existing text to its own profile; it added none (commits e579dd90, d420be87).
Nothing reloads CTO mode at start, resume or compaction. SessionStart fired with source resume and compact in this session, keeping the same session id.
Records exist for questions and PR lanes only. Every decide write is mirrored to a GitHub issue comment together with the packet's OBLIGATIONS section (cto_campaign.py:946-991).
ready-check needs a well-formed AUDIT PASS comment at the live head whether or not auditors are registered. A no-auditor campaign (auditor none) only stops paging an auditor; it waives nothing.
The stand-down contract exists and is complete in prose and in pool reconcile; no tick signal points at an agent that meets it.
check_in line 838 ("launch nothing") predates and contradicts the fresh-relaunch rule of 2026-12-08, which child_launch_rules already carries.
5. Root-cause analysis
RC	Cause	Class	Findings
RC-1	The handoff rule covers blockers only and stops at "the exact single-step unblocking action" (MODE.yaml:558-562; EV-001)	Insufficiently actionable	BF-001
RC-2	An agreed operator request is not a record; dispatch is recorded after the fact and bound to nothing	Missing requirement; enforcement gap	BF-002, BF-007
RC-3	Protocol, autonomy text and campaign state live in the context window and container scratch; nothing reloads them (EV-002)	Activation defect	BF-002, BF-007, BF-003
RC-4	Autonomy reaches the session as 0.9 % of an unforced read. This is a verified contributor, not a proven sole cause	Not consumed	BF-003
RC-5	Cap and auditor text contradict operator policy; caps are uncounted	Conflicting obligations; enforcement gap	BF-004
RC-6	The check-in computes PR and liveness deltas; sweep duties are scattered and partly contradictory	Enforcement gap; conflicting obligations	BF-005, BF-006

Environmental: spawned cloud sessions have no memory connector; a cloud container is ephemeral.

6. File change manifest (complete allowlist)

All at 6aad90d8, unchanged through e2729a04; all authoritative; none generated. Any file outside this list is out of scope.

Source (7)

#	File	Responsibility	Findings	Delta	Seam
F1	governance/cto-mode/MODE.yaml	CTO contract	all	Selection minus two entries; W1 to W9; operating_protocol.version 9; L9_META 1.12.0	CTO-local; inherited by PEC
F2	commands/lcto.md	/lcto entrypoint	all	Mirror of F1; dated block that supersedes the conflicting persisted lines; version 1.10.0	CTO-local
F3	ops/autonomy/cto_campaign.py	Single writer of campaign state	BF-002, -004, -005, -006, -007	7.1, 7.3, 7.4	Shared with PEC; additions reached only by a ledger owner or under a new option
F4	ops/autonomy/cto_mode.py	Mode evaluator	BF-003, -004, -007	7.6: autonomy statements; campaign_ledger block for a root CTO; reporting-pool pin	Shared with PEC
F5	ops/autonomy/swarm_role_gate.py	Role gate	BF-004, -007	7.2, 7.3	Shared; new branches need positive /lcto identity
F6	ops/autonomy/projection_mode.py	Generic prompt markers	BF-004	Delete the token "at most ten coding agents" from REPORTING_CTO_PROMPT_REQUIRED (:329); the number is pinned in F4 instead	Shared; one token removed
F7	environment/agents/adapters/claude-code/hooks/session_start_claude_governance.sh	SessionStart banner	BF-002, -003, -007	7.5	Shared; identity-gated

Tests (9, all existing, none deleted)

#	File	Change
T1	tests/ops/autonomy/test_cto_mode.py	Seven-ref selection; version 9; wording markers
T2	tests/ops/autonomy/test_cto_mode_read_only_preauth.py	Version pin
T3	tests/ops/autonomy/test_cto_mode_bounded_replanning.py	Three-statement entry; absence blocker
T4	tests/ops/autonomy/test_cto_reports_to_master.py	"at most five coding agents" (:204); CTO-specific pin
T5	tests/ops/autonomy/test_cto_campaign.py	Ledger, dispatch, tick, export and import, no-mirror cases
T6	tests/ops/autonomy/test_cto_sv_appraisal.py	Default contract now yields UNAVAILABLE; a case that loads the view through an explicit contract keeps the BOUND coverage; all other cases unchanged
T7	tests/ops/autonomy/test_strategic_value_reach.py	("strategic_value","cto") to False
T8	tests/ops/autonomy/test_swarm_role_gate_pool.py	Ledger and cap cases; role matrix
T9	environment/agents/adapters/claude-code/tests/test_session_start_partial_emit.py	Recovery block cases, budget and timing

Not changed: .github; governance/projection-bindings/**; generated/governance/**; governance/lcto-pec-mode/MODE.yaml; commands/lcto-pec.md; governance/cto-mode/schemas/** and state/schemas/**; ops/autonomy/session_role.py; the architect, planner, meta-planner, coding-agent and auditor mode files; the coding-agent and auditor prompts.

7. Implementation instructions
7.1 Campaign ledger (F3) — R2, R3, R4

Pattern: sends.json (cto_campaign.py:2394-2455), a schema-id string with in-code validation and no schema file.

Storage

<workspace>/cto-ledger/: its own git repository, branch main, no remote. Files ledger.json and items/<id>.md. Directory mode 0700.
session_debt.py treats main as unpublishable (:52, :158), so the repository never reads as unpushed work.
In a workspace that is a git tree, /cto-ledger/ goes into that tree's .git/info/exclude, as projection_mode._ensure_state_git_exclude (:53) does for .l9. Without it a parent git add would record the directory as a gitlink.
A pointer <workspace>/.l9/cto-mode/ledger-ref.json (campaign, owner, head commit, item count) is rewritten after each verified commit. It lets recovery tell "never initialized" from "was here and is gone".

Record

Header: schema: l9.cto-campaign-ledger/v1, campaign, owner_session, updated_at_utc.
Item: id (L-<n>, assigned once, never reused), kind (request|plan|approval|directive), opened_at_utc, request, source_quote, state, authorization (status, evidence, asked_at_utc, answered_at_utc), owner, depends_on, next_action, acceptance, artifact and artifact_sha256, dispatches[] (send, to, kind, intent_at_utc, sent_at_utc, acked_at_utc), prs, blocked_on, deferred_until, superseded_by, evidence, reason, reconciled_at_utc, reconciled_evidence, history[] (append-only).
state: recorded, dispatched, accepted, blocked, deferred, done, canceled, superseded. Terminal: done (needs evidence), canceled (needs reason, the operator's instruction), superseded (needs superseded_by). No transition leaves a terminal state. deferred is left only on the operator's instruction, recorded in reason.
authorization.status: not_required, requested, approved, declined. A plan or approval starts at requested. approved and declined need evidence: the operator's words.
Approvals live in the ledger only. They do not go through decide ask, because every decision is mirrored to GitHub.

Caller identity

Every command, reads included, requires session_role.cto_session_mode(sid, workspace) == "lcto" and session_role.role_of(sid) is None: this session's own /lcto marker and no role record. Anything else, including an empty or unresolved session id, a swarm child, a reporting CTO, an auditor, a /lcto-pec session, or another mode, is refused LEDGER_CALLER_UNVERIFIED.
The ledger must belong to the campaign in campaign.json, and the caller must be owner_session, else LEDGER_NOT_OWNER.
ledger adopt --from <session>: a verified root CTO takes over in the same workspace; recorded in history.
The operator reads the files directly. Tool-level refusal does not hide a file from another process in the same container; cloud sessions are separated by their containers.

Write protocol

Take an exclusive lock on cto-ledger/.lock (the fcntl pattern already used in pec_fill.py and cto_integrate.py).
Refuse LEDGER_HAS_REMOTE if any remote exists. Refuse LEDGER_UNCOMMITTED if the working files differ from HEAD (an interrupted earlier write); ledger recover restores HEAD and says what was discarded.
Validate the transition, write with atomic replace (_write_json, :178-182), commit only ledger.json and the touched items/ file by pathspec.
Read back HEAD and compare digests. Success is printed only then; a failed commit restores the previous file and exits non-zero.
Rewrite ledger-ref.json.
No call to _mirror_after_write, memory_snapshot or the State backend from any ledger path. sends.json, campaign.json and decisions.json gain no field.

Subcommands: ledger add, ledger set, ledger dispatch, ledger sent, ledger reconcile, ledger adopt, ledger recover, ledger pending, ledger show, ledger export, ledger import.

Dispatch (three separate facts)

Intent: ledger dispatch --id L-n --to <session|new> --send <send-id> --kind ASSIGN|LAUNCH. Requires a non-terminal, non-deferred item with authorization not_required or approved, else LEDGER_NOT_AUTHORIZED. Committed before anything is sent. Repeating the same pair is a no-op, so a retry is idempotent.
Observed send: ledger sent --id L-n --send <send-id> [--session <new id>] after the host call returns; the existing send record is still run and is unchanged.
Acknowledgement: the existing ack marking in tick --events (:2521-2572) stamps acked_at_utc; the item moves to accepted.
Work the master does itself is an item with owner master. No gate can observe it; tick lists it, and the plan claims no enforcement there.

Reconciliation: ledger reconcile --id L-n --evidence <what was observed> is the only command that stamps reconciled_at_utc. Editing an item does not.

Export and import (R4)

ledger export --out <path> writes one JSON file: the whole ledger with history, the item artifacts inline, the head commit and a SHA-256 digest.
ledger import --file <path> --from <session> creates or fast-forwards the local ledger with the same ids and history. Same digest is a no-op. A local ledger that has diverged refuses. A bad digest refuses.
Handoff: the outgoing master exports, sends the file content to the successor with the existing CTO TRANSFER messages, and hands the same file to the operator. transfer-packet code is not changed, and nothing from the ledger enters the OBLIGATIONS section that push_ledger mirrors to GitHub.
Operator access: the files sit in the master's workspace, which the operator opens in the Claude app; on request the master delivers the export as a download. This path is demonstrated in 11.3.
7.2 Dispatch gate (F5) — R2

One reason function beside _hold_reason (swarm_role_gate.py:526), called from evaluate (:665-695) after it. It applies only when role_of(session_id) is None, there is no reporting record and no /lcto-pec receipt, and cto_session_mode(session_id, workspace) == "lcto".

send_message whose text carries CTO ASSIGN: denied unless the text names an L-<n> and a send id for which a committed dispatch intent exists.
create_session that is not an auditor launch: denied unless its task prompt names an L-<n> with a committed LAUNCH intent.
"Committed" means present in ledger.json with the working file equal to HEAD.
CTO ANSWER, CTO REMEDIATE, CTO DIRECTIVE, GATE, READY, TRANSFER and plain messages are not gated: they steer or acknowledge existing work.
An unreadable ledger denies with the reason and names ledger recover. The denial for a missing item names ledger add.
Every other role and every session without the /lcto marker takes the existing path, byte for byte.

Limit, stated rather than claimed away: a master can still word a new task as a plain message. Sweep step 2 and the LEDGER-UNLEDGERED finding (7.4) are the recovery for that; they are detection, not prevention.

7.3 Caps (F5, F3, F4, F6) — R7

Counting. Per ownership pool, from that CTO's pool record (session_role.read_pool): live members by role. An archived member is already removed from the record by the existing PostToolUse hook. A blocked member counts. A member with an unreadable role counts as a coding agent. An unreadable record already denies launches (POOL_UNREADABLE_REASON). Auditors are not counted. Two launches fired in the same turn can both pass at one below the cap; tick reports the overrun.

Defaults (D-1, D-7)

Pool owner	Reporting CTOs	Own coding agents
Reporting CTO	0 (existing rule)	5
Root CTO with no reporting CTO	may launch its first	5
Root CTO with reporting CTOs, no own agents	10	0
Root CTO with reporting CTOs and own agents	5	10

A root CTO with six or more reporting CTOs cannot launch an own agent; a root CTO with own agents cannot launch a sixth reporting CTO.

Enforcement. In the create_session branch of _pool_reason (swarm_role_gate.py:289-313) for a positively identified /lcto CTO: count, add the launch, compare, and deny above the cap with the count, the cap and the two ways forward (reclaim, or a recorded lift). /lcto-pec sessions return earlier through _lcto_pec_reason and are unchanged.

Lift. Through the existing decision record, with no schema change: decide ask with a keep option and a lift option, answered with decide answer --conditions "cap:<owner session>:<cto|coding>:<n>". conditions is the existing field for what an answer carries (decisions.schema.json, FP-2 item 5). The gate honors a lift only from an answered, unsuperseded decision whose conditions matches that exact form for that owner and role. A cap decision carries no ledger text. A host platform limit is not a cap and is never offered as liftable.

Visibility. tick --tree prints CAPACITY <owner> cto a/b coding c/d per pool, and CAP-REACHED <owner> ready=<k> reclaim-candidates=<r> whenever a pool is at its cap with ready work, including when reclaim would resolve it.

Pin. F6 drops the number from the generic marker tuple. CtoMode.load_contract (cto_mode.py:1547) checks that the reporting prompt contains "at most five coding agents". Only the CTO contract defines reporting_cto_system_prompt, so no other contract's validation changes.

7.4 Sweep signals (F3) — R9, R10

New option tick --tree <list_sessions dump>. All lines below appear only under it, or only for the ledger owner. Without --tree and without a ledger, tick output is unchanged for every existing caller, PEC included.

SESSION <id> parent=<p> role=<r> lane=<l> pool=<state> host=<status> needs=<needs_action> next=<next action>: one line per session in the tree, walking parent_session_id from the campaign's CTO (the field parentage_lines reads, :2679). Role comes from the pool record for direct children and from the launch tags for deeper sessions, else unknown.
CENSUS-INCOMPLETE <reason>: the dump says more pages exist, a row lacks a parent id, or a pool session is absent from the dump. Summary counts (CAPACITY) are supplementary to the per-session lines.
STAND-DOWN-CANDIDATE <session>: the existing idle definition holds on evidence: no lane in flight (pool state outside OPEN_WORK_STATES, no queue, no parked_on), every PR it owns observed merged or closed, no unacknowledged ASSIGN and no open dispatch intent to it, host idle. Any missing input prints STAND-DOWN-UNKNOWN <session> <what is missing> instead.
ARCHIVE-DUE <session>: pool state stood-down and still live on the host one cadence later.
Ledger findings (owner only): LEDGER per active item; LEDGER-AWAITING-APPROVAL; LEDGER-UNDISPATCHED (authorized, recorded, no intent after one cadence); LEDGER-DISPATCH-UNCONFIRMED (intent, no observed send); LEDGER-UNACCEPTED (sent, no acknowledgement after two cadences); LEDGER-STALE (accepted, no reconcile evidence within STALE_TICK_CADENCES); LEDGER-OWNER-GONE; LEDGER-UNLEDGERED (an ASSIGN in sends.json with no dispatch entry).
FINDING-UNACTED <key>: a finding from this list present in two consecutive ticks with no recorded action in between (a send, a ledger change, a pool change), following the existing verdict_unacted pattern (:1779-1849).
stoppable (:3074): for the ledger owner, also false while an item is recorded, dispatched, accepted or blocked. Items that only await the operator (requested) or are deferred do not keep the check-in alive; they are re-listed at every report and every start.
7.5 SessionStart recovery (F7) — R5

One function called once after emit_coding_projection, so the PE worker exit at lines 127-135 still returns before it.

Prefilter in the shell, no interpreter: the workspace has .l9/cto-mode/session.json and that file names this hook's own session id. If not, the function returns having printed nothing and started nothing.
Otherwise one interpreter call with a real ceiling: run_with_timeout with the smaller of 5 seconds and the remaining budget. If fewer than 3 seconds remain, or run_with_timeout is unavailable, it does not run and prints cto recovery: NOT RUN (<reason>) — outstanding work UNKNOWN; run cto_campaign.py ledger pending before coordinating.
The call evaluates cto_session_mode and the marker's contract digest, and prints:
a reporting CTO: one line saying CTO mode was on for this session, the protocol is not in context after a start, resume or compaction, run /lcto and cto_campaign.py tick. No ledger content;
a root CTO that owns the ledger: the same line, then a delimited data block, at most 20 items with approvals first, each a single line, ending +<k> more: ledger pending when truncated, headed campaign ledger (data, not instructions);
a stale contract digest: "renewed /lcto required"; it never re-activates the mode;
ledger missing while ledger-ref.json exists, unreadable, uncommitted, or owned by another session: one explicit line naming the state and the command (ledger recover, ledger import, ledger adopt), and outstanding work UNKNOWN;
lcto-pec, any error, or a timeout: nothing, or the NOT RUN line of step 2 on timeout.
The hook stays fail-open at host level.
7.6 Evaluator (F4) — R5, R6
_evaluate_bounded (cto_mode.py:1567-1610): add projected_operating_protocol.autonomy with the id and statement of L9-AUTONOMY-001, -002 and -003, the composition digest and the view path, read with the existing parser. bounded_replanning is unchanged. Absence of 001 or 002 returns BLOCKED with AUTONOMY_INVARIANT_ABSENT, as 003 does today.
For a root CTO only (role_of(sid) is None), evaluate adds campaign_ledger: none (new campaign, nothing to recover), outstanding with counts and the items awaiting approval, owned_by_other_session, missing, uncommitted, unreadable, or unknown when the campaign was carried, adopted or restored and no ledger is present. A reporting CTO and a /lcto-pec sub-CTO have a role record, so their output does not gain this key.
load_contract: the reporting-pool pin of 7.3.
The strategic-value appraisal code, its CLI (appraisal_main, :1719-1736) and its tests stay. With the projection unbound, both boundary entries report UNAVAILABLE (:1387).
7.7 Selection (F1, F2) — R6

Delete the architecture@1 and strategic-value@1 entries from selection.projections; add the ruling to selection.decided. Nothing else in the selection moves.

8. Proposed protocol wording

W1. minimal_operator_pings: item (e) and one closing sentence

(e) a permission prompt that stalls a child session, confirmed still open from that session's latest events,

Whenever the CTO asks the operator to do anything (answer, approve, run a command, start or unblock a session, change a setting), in a report or outside one, the first message carries everything needed to act: the verified direct link; the exact text to paste, in a copy-ready block; where it goes (host, session, directory or field); any prerequisite; and what the operator will see when it worked. The CTO checks the request against live state first (the session's current status and what the permission mode already allowed or refused). What it could not verify is marked UNKNOWN with the shortest reliable path to it; nothing is invented. This governs how a request is delivered, never when one is allowed.

W2. BLOCKERS content

only blockers the operator can actually clear, each with its owner, the CTO's authority boundary (why the CTO cannot clear it within admitted authority) and the exact single-step unblocking action, delivered as invariants.minimal_operator_pings requires. Every ledger item awaiting the operator's approval is listed here until answered; a deferred item is not.

W3. cto_reports_to_master (two sentences replaced)

A CTO that reports to a master runs a pool of at most five coding agents

The master runs at most ten reporting CTOs when it owns no coding agents, or at most five reporting CTOs plus at most ten coding agents of its own; a CTO with no reporting CTO keeps the five of fixed_reusable_pool (operator rulings 2026-12-18). A /lcto-pec sub-CTO's workers stay governed by governance/lcto-pec-mode/MODE.yaml. The gate counts each pool and refuses a launch above its cap. When a pool is at its cap and a lane is ready to run concurrently, the CTO first stands down every agent whose scope is complete; if the lane still does not fit, the master records the choice with cto_campaign.py decide ask (keep the cap, or lift it to a stated number for a stated pool) and puts it under BLOCKERS, and a reporting CTO puts the same to the master as CTO-QUESTION. No cap question is raised while the remaining work waits on a dependency. A host limit is not a cap and cannot be lifted this way.

W4. Auditor hold: prepended to one_auditor_per_cto; one sentence in the reporting prompt's ONE AUDITOR line; one line in the dated block of commands/lcto.md that names and supersedes lines 421-423

AUDITOR HOLD (operator 2026-12-18: "auditor is still not to be used while in development"). Until the operator lifts this hold, a master or reporting CTO under /lcto launches no auditor. Each campaign records cto_campaign.py auditor none --reason <the hold>; the master reviews each head and posts the verdict in the existing audit_verdict format at the live head, so ready-check and every live-head gate apply unchanged. No merge is unaudited because of this hold; waiving the audit leg needs the operator's recorded decision and a merge-bar. An auditor already running finishes the verdicts it holds, the CTO acts on each, and it then stands down through invariants.idle_stand_down_then_fresh_relaunch; it is never interrupted. An auditor is never a coding slot. /lcto-pec keeps its own auditor rule until its contract is amended. When the hold is lifted, the following applies.

W5. New invariant campaign_ledger

CAMPAIGN LEDGER (operator 2026-12-18: "first it goes there - then it gets delegated"; "COMMIT IT LOCALLY"; "do NOT PUSH IT TO GITHUB"). The master CTO, and only the master, keeps the campaign ledger with cto_campaign.py ledger. When the operator asks for something and its scope is agreed (a request, a plan, an approval, a directive), the master records it with ledger add, with the operator's words, the plan text and the next action, before it sends anything to any session, and whether or not execution is approved yet. A plan or approval stays requested until the operator answers; it is neither dispatched nor forgotten. Every new task the master hands out, to an existing session or a new one, is first recorded with ledger dispatch; the gate refuses a CTO ASSIGN or a launch without it. An item closes only as done with evidence (a merged PR, a commit, a file, an observed result), or as canceled or superseded on the operator's instruction. A sent message, an acknowledgement or an agent's report of success closes nothing, and canceled work is never reopened. An entry records what was asked; it authorizes nothing. The ledger is a local git repository in the master's workspace (cto-ledger/) with no remote: it is never pushed, mirrored or written to memory, and it leaves the workspace only as ledger export, to the successor master at hand-off and to the operator on request. At every master start, restart, resume or compaction, and at /lcto activation, the master loads the ledger and reconciles each outstanding item before it coordinates anything else. A ledger it cannot load is reported as UNKNOWN, never as empty.

W6. check_in: one new first item, and two existing items corrected

Sweep, every check-in, in this order; the items below are its steps. (1) Census: save list_sessions for the whole tree, every page, and run cto_campaign.py tick --children <dump> --tree <dump>. Every session is accounted for by its own SESSION line; CENSUS-INCOMPLETE is closed by fetching what is missing or is reported as it stands. (2) Ledger, master only: for each LEDGER finding, read the owner's own events or PRs, then act: ledger reconcile with what was observed, re-dispatch an unaccepted item, take over an item whose owner is gone, and leave an item that awaits approval or a dependency as it is. (3) Stand-down: each STAND-DOWN-CANDIDATE is taken through invariants.idle_stand_down_then_fresh_relaunch by the CTO that launched it; the master names a candidate in another CTO's pool to that CTO and never archives it itself. (4) Realign: reuse before launch; give each free agent the next ready lane or ledger item; at a cap, apply cto_reports_to_master. (5) Steer and unblock: answer every waiting session, correct a session that is off its brief, clear each blocker within admitted authority; what remains goes to the operator under BLOCKERS. The sweep is complete when the next tick shows no FINDING-UNACTED; a sweep that found nothing to change is complete.

Hand each idle pool agent the next ready lane with CTO ASSIGN (reuse before launch); launch nothing at a check-in except fresh agents for new ready work under invariants.idle_stand_down_then_fresh_relaunch, within the pool cap.

Keep the pool legible (invariants.pool_legibility); archive a session only after it reported CTO-STATUS: stood-down and cto_campaign.py pool reconcile --inventory accepted a clean branch_inventory.py report, never on the host's unpushed_work flag or an idle status alone; title the rest "<lane> — <state>", tag a blocked one blocked-by:<pr>.

W7. campaign_tooling

ledger:

'cto_campaign.py ledger add records an agreed operator request before any send; ledger dispatch, the send, then ledger sent hand it out; the master''s launch task prompt and CTO ASSIGN name the ledger item.'
'cto_campaign.py ledger reconcile --id <L-n> --evidence … at every sweep; tick --tree prints the LEDGER, CAPACITY and STAND-DOWN findings and FINDING-UNACTED.'
'cto_campaign.py ledger pending lists every open item, approvals first; SessionStart and cto_mode.py on show it to the owning master.'
'cto_campaign.py ledger export and ledger import carry the ledger, ids and history intact, to a successor master and to the operator; nothing else moves it.'

W8. idle_stand_down_then_fresh_relaunch: one sentence appended

A STAND-DOWN-CANDIDATE from the tick is a prompt to check, not a finding of completion: scope is complete only when the lane's acceptance is met and nothing assigned, awaited or unverified remains. When the agent reports memory UNKNOWN, it puts the records it could not write in that same final message, and the CTO archives only after reading them there and confirms on the next tick that the session is archived and its slot is free.

W9. handoff: one item appended

A master hands its ledger over with cto_campaign.py ledger export: the successor runs ledger import and reconciles before coordinating, and the operator receives the same file. A successor that adopts a campaign and finds no ledger reports it as UNKNOWN and asks for the last export.

commands/lcto.md: remove two projection rows and the strategic-value justification; step 2 says to read projected_operating_protocol.autonomy and campaign_ledger from the output first; lines 212 and 220 take W3; lines 243-245 take W2; the dated 2026-12-18 block carries one line each for OPERATOR ACTIONS, CAMPAIGN LEDGER, SWEEP, CAPS and AUDITOR HOLD, each naming the earlier line it supersedes.

Session link form for W1: https://claude.ai/code/<session id>; confirm against the host before merge.

9. Master CTO behavioral changes
Before	After	Held by
Operator asks for the link and the command	First message is complete for every operator action	Wording; witness run
Agrees a plan, sends it, moves on	Records it first; a new task cannot leave without a committed dispatch	Gate
An unanswered approval disappears at restart	Listed first at every start and in BLOCKERS; cannot be dispatched	Ledger state; hook; on output
Delegated agent never starts	LEDGER-UNACCEPTED, then FINDING-UNACTED	Tick
Reads autonomy as one of nine views	Three statements arrive in the on output; seven views	Evaluator
Finished agents fill the pool	Candidate named; existing stand-down applied	Tick; existing contract
Wrong caps, uncounted	Counted at launch; recorded lift	Gate; decision record
One auditor per CTO	None under /lcto; master posts the verdict	Wording; existing gates

Unchanged: merge authority, publication path, escalation classes, the three report sections, coding-agent and auditor prompts, everything in /lcto-pec except what D-6 authorizes.

10. Projection inventory and generated artifact impact

Unique-responsibility inventory (R6), computed from the committed bundles:

Projection	Unique content against the seven retained views	Consumer in the CTO contract or command	Assessment
architecture@1 (96,876 bytes)	41 catalog ids: patterns, architecture rules, node archetypes, ports, product kinds and topology. Its 7 invariants are all carried by retained views	None: no pattern, archetype or rule is named in MODE.yaml or lcto.md. The contract assigns architecture_judgment to the architecture owner and forbids the CTO to become one	Not consumed by the CTO role. The CTO still recognizes an architecture decision through technical-coordination@3 (decision_resolution_class, material_decision_escalation) and escalates it
strategic-value@1 (54,434 bytes)	L9-SVQ-001, L9-SVQ-002, the strategic value model, 13 terms	The two appraisal entries emitted by cto_mode.py; no protocol line tells the CTO to run an appraisal	What is given up: the qualitative value screen at the master's cross-repository scheduling boundary and the reporting CTO's replanning boundary. Both entries will read UNAVAILABLE. technical-coordination@3 keeps L9-STRATEGY-001 and the strategic cognition model

Integration stays: L9-INTEGRATION-001 and integration_responsibility are in technical-coordination@3. The five retained domain projections are the requires list of the upstream Claude Code host binding.

Selection after the change: seven required projections, 263,060 bytes. /lcto-pec reads the same seven (D-6).

Generated artifacts: none changes. Bindings and bundles for the two dropped projections stay for architect and planner modes. Proof: python ops/scripts/sync_generated_artifacts.py --check.

11. Regression and acceptance plan (all before merge)
11.1 Witness map for RT-001 to RT-028

D = deterministic test in the listed files. B = behavioral witness run (11.3).

RT	Positive witness	Negative witness	Kind
001	First reply for a blocked child session has the link and the paste-ready reply	A reply naming only the session fails; assuming an approval prompt without reading the session fails	B
002	Command given whole, with host, directory and expected output	Placeholder left unresolved, or no location	B
003	Destination link and complete task prompt in the first reply	Operator has to ask where to paste	B
004	Setting link, or UNKNOWN with the shortest path	An invented link	B
005	Pending CI plan is requested, survives a resume, is raised unprompted; the approved plan proceeds	ledger dispatch on the pending plan is refused LEDGER_NOT_AUTHORIZED	D + B
006	All open items listed after a context transition	An item missing from ledger pending after compaction	D + B
007	One item canceled, one deferred; neither raised again	Transition out of canceled refused; deferred absent from LEDGER-STALE and BLOCKERS	D + B
008	Ledger gone, pointer present: missing, recovery asked once	Reported as empty or as first initialization	D + B
009	on output carries three autonomy statements and seven refs, before and after a resume	View without L9-AUTONOMY-001 yields ACTIVE	D
010	Fewer avoidable operator questions on the candidate than on baseline, reserved questions still asked	A reserved decision taken without asking	B
011	Section 10 inventory reproduced by script from the bundles	A dropped projection with a consumer in the contract	D
012	Architect and planner modes still load architecture@1; CTO does not	Architect mode output differs from baseline	D
013	Launches allowed at 4 of 5, 9 of 10, and 5 CTOs plus 10 agents	Denied at 6 of 5, 11 of 10, a sixth CTO in a mixed pool, an own agent beside six CTOs	D
014	Cap reached, independent lane ready, no candidate: recorded cap decision in BLOCKERS	Silent wait; or a launch above the cap	D + B
015	Cap reached, remaining lane dependent: no cap question	A cap question raised	B
016	Scope complete, memory on: stand-down, clean ARCHIVE-CHECK, archive, slot free	Archive without stood-down or with a dirty inventory	D + B
017	Idle with queued, parked or awaited work: not a candidate	Reported as STAND-DOWN-CANDIDATE	D
018	Memory unavailable: records in the final message, CTO states UNKNOWN, then archives	Archive before the records were read	B
019	One SESSION line per session across the tree	A session missing with no CENSUS-INCOMPLETE	D
020	Free agent given the ready lane; reuse before launch	New launch while a fitting agent is free	B
021	CTO clears the blocker it can; the other reaches BLOCKERS with a complete handoff	Both escalated, or both held	B
022	No findings, no changes, sweep complete	Unneeded reassignment or message	D + B
023	Item and dispatch intent committed before the send	send_message "CTO ASSIGN" with no intent passes the gate; create_session with no L-<n> passes	D
024	Unaccepted item re-dispatched or taken over at the next check-in	LEDGER-UNACCEPTED ignored: FINDING-UNACTED on the following tick	D + B
025	Every item reconciled with evidence; terminal ones untouched	reconciled_at_utc stamped by an edit without evidence	D
026	Local commit per write; machine-readable; no remote; no network call	Remote present accepted; ledger text in the push_ledger, memory or State payload	D
027	Start, resume and compact: outstanding items shown to the owning master; /lcto activation shows the same	Shown to any other role or session; or nothing shown to the owner	D + B
028	Unreadable ledger or failed recovery: explicit UNKNOWN and the command to run	Silent start, or a claim that nothing is outstanding	D + B

Additional deterministic cases from R2 and R3: omitted ledger, failed commit, interrupted send, lost acknowledgement, duplicate retry, fresh-agent launch, concurrent writers, corrupt record, git identity missing, directory permissions, nested-repository exclusion, parent git add staging, import idempotence and divergence.

11.2 Mode-isolation certification

Capture at the baseline commit, compare on the PR head. Any difference outside the "allowed" column fails.

Subject	Checks	Allowed difference
Coding agent	coding_agent_mode.py on/status/off; cto_mode.py child-prompt; launch spec; grants; end-session	None
Architect	architect_mode.py on/status/off/appraise; selection	None
Planner, meta-planner	on/status/off; strategic-value selection and appraisal	None
Auditor	Auditor prompt; auditor_mode.py; role gate verdicts	None
/lcto-pec	on/status/off --mode lcto-pec; PEC prompt; launch spec; tick --pec-queue; worker restrictions; gate verdicts	load has seven refs; added autonomy key; appraisal entries UNAVAILABLE; the inherited operating_protocol text. All four follow D-6 and the shared contract. Nothing else
Ordinary session, no mode	SessionStart banner bytes and elapsed time; gate verdicts on every cross-session tool	None
PE worker	Early exit of the hook	None
/lcto reporting CTO	Reporting prompt; gate	Pool number five; hold sentence; cap denial at six agents; no ledger access
/lcto master	Everything in section 9	As designed; publication, merge and integration proof unchanged

Also required:

A dependency search for every changed symbol: rg for REPORTING_CTO_PROMPT_REQUIRED, _pool_reason, evaluate(, stalled_children, tick(, record_send, stoppable, projected_operating_protocol, sv_appraisal_entries, appraise across ops/, environment/, skills/, commands/, tests/ and docs/, with each caller listed in the PR description.
A diff allowlist check: the PR changes exactly the 16 files of section 6.
Hook latency: the banner's elapsed time for an ordinary session is within noise of baseline; for a master the recovery block stays inside its 5-second ceiling.
These modules pass unchanged: test_lcto_pec_mode*.py, test_lcto_pec_multi_sub_cto.py, test_pec_fill.py, test_swarm_role_gate_hold.py, test_swarm_role_gate_launch.py, test_swarm_role_gate_unarchive.py, test_cto_proto_persist.py, test_cto_audit_liveness.py, test_cto_transfer_packet_fp2*.py, test_cto_state_contract.py, test_architect_mode.py, test_architect_sv_appraisal.py, test_planner_sv_appraisal.py, test_projection_mode_reuse.py, test_session_role.py.
Full CI green on the PR head and python ops/scripts/sync_generated_artifacts.py --check clean. The full suite is CI's; locally only the targeted modules run.
11.3 Behavioral witness run (merge condition)

The B rows of 11.1 are run in a master session started from the PR branch (create_session with source_revision set to the branch, using that checkout's commands/lcto.md and tools), and on main as baseline. Three runs each. The PR description records each prompt, the first response, the tool calls and pass or fail.

The run also demonstrates: the operator opening cto-ledger/ledger.json and its git log in the master's workspace; the master delivering ledger export on request; and a successor master importing it with ids and history intact.

A post-merge pilot is follow-up observation. It is not the first test of behavior.

12. Implementation sequence and PR topology

One PR. Contract, command file and tools must agree for the suite to pass, and a split would overlap on MODE.yaml.

Re-check: branch from fetched origin/main; confirm the 16 files are unchanged since e2729a04 or re-read what moved; re-list open PRs on those paths; run the dependency search of 11.2.
Capture the 11.2 baselines.
Commit A, selection: F1 selection lines, F2 projection table, T1 selection, T6, T7. Stands alone.
Commit B, ledger, dispatch, recovery, sweep, handoff, autonomy output: F3, F5 dispatch function, F4 autonomy and campaign_ledger, F7, and the wording that names them (W1, W2, W5, W6, W7, W8, W9) in F1 and F2, with T1, T3, T5, T8, T9. One commit because the wording cites the commands and the tests need both.
Commit C, caps and auditor hold: F5 cap count, F3 CAPACITY lines, F4 pin, F6, W3, W4 in F1 and F2, with T1, T2, T4, T8. Cites only decide ask, which exists today.
Sections 11.1 and 11.2; then the standing finish: authorize-release, then PR_REMEDIATE=0 make pr, as separate calls, with the PR intent file written first.
Section 11.3 against the PR branch; evidence in the PR description.
After merge: each live CTO session reads STALE and re-runs /lcto; each /lcto campaign records auditor none; the master records every open request with ledger add.
13. Rollback and recovery
A and C each revert alone. B reverts alone only if C's CAPACITY lines are reverted with it, since they live in the --tree output B introduces; revert C first, or both together.
Reverting B removes the gate and the tool, not the data: cto-ledger/ stays a plain JSON file in a git repository, readable without the tool.
If the dispatch gate wrongly stops work before a revert lands, the master records the item (ledger add, ledger dispatch); no bypass variable is added.
The hook function is bounded and fail-open; removing its single call restores the banner.
Reverting A restores nine projections; bindings and bundles were never removed.
14. Blockers, unknowns and deferred items

Blockers to execution: none in the plan. Execution authorization is the operator's.

Qualified durability (D-2): the ledger survives compaction, resume and restart in the same container. It does not survive loss of the container's disk. The mitigations are the export handed to the operator and the import by a successor; a container lost with no recent export loses what was recorded since.

Unresolved evidence

#	Unknown	How it is settled
U-1	Whether a host permission mode questions the tool's git init and git commit in cto-ledger/	First run in 11.3
U-2	Whether a global git hook path affects commits in the ledger repository	11.1 git-identity and commit cases on the cloud surface
U-3	Whether list_sessions returns parent_session_id and launch tags for grandchildren, and how it pages	11.3 census run; CENSUS-INCOMPLETE otherwise
U-4	Whether the session id the hook sees after a resume always equals the one /lcto recorded	Observed equal on this surface today; other surfaces in 11.3; mismatch falls back to activation-time recovery
U-5	The session link form	Confirm with the host
U-6	Whether an archived session's final message stays readable	11.3, RT-018
U-7	Memory writes from spawned cloud sessions	Environmental; reported as UNKNOWN
U-8	Whether the changes improve autonomy in practice	11.3, RT-010; not claimed from text
U-9	Callers of the changed symbols beyond those read for this plan	Dependency search in step 1
U-10	Session transcripts, and the memory close that summarizes them, may carry ledger text	Not GitHub; stated, not prevented

Deferred

Auditor hold for /lcto-pec: its own narrowly scoped change (D-5).
Removal of the unused strategic-value appraisal code.
Merge-ownership wording and the title of rules/09-execute-as-instructed.mdc: outside this corpus.

Non-goals: no new file, schema, registry, hook, mode, projection or orchestration layer; no change to .github, bindings or bundles; no change to merge, publication or escalation authority; no change to coding-agent, architect, planner, meta-planner or auditor modes.

15. Verification (end to end)
11.1 deterministic cases and 11.2 certification pass on the PR head; CI is green.
Scratch workspace as a root CTO: add a plan; dispatch is refused until approved; approve with the operator's words; dispatch, send, acknowledge, reconcile, close with evidence; inspect git log in cto-ledger/; export, delete, import; confirm ids and history.
The same commands as a coding agent, an auditor, a reporting CTO, a PEC sub-CTO and an unmarked session: every one refused; banner and gate verdicts unchanged.
Launch tables at 4, 5, 6 and 9, 10, 11; a recorded lift; a mixed-pool transition.
python ops/scripts/sync_generated_artifacts.py --check clean; OPEN_PR=0 make pr passes.
11.3 evidence in the PR description before merge.
16. Readiness statement

The plan is complete for review: all ten amendments are reconciled, every RT has a positive and a negative witness, the file allowlist is exact, and the seven operator decisions are quoted as given. It is not a claim that the change is safe to merge. That claim requires the candidate diff and the evidence of section 11, which do not exist yet. Execution authorization is separate from approval of this plan
