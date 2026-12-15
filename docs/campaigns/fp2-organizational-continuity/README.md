# FP-2: organizational continuity through the TRANSFER-PACKET

Lane MC-A331, campaign MASTER-CONT-2026-12-14. Goal (Founder): a legitimate successor Master
CTO recovers five items without manual reconstruction, impersonation of prior sessions, or
repeated Founder authorization:

1. active campaigns and ownership;
2. outstanding obligations;
3. applicable authority and settled decisions;
4. current evidence and dependencies;
5. the next authorized execution frontier.

The same five items are what a successor must identify in
[`founder-promotion/13-session-independent-organizational-execution.md`](https://github.com/Quantum-L9/Cursor-Governance/blob/docs/campaigns-founder-promotion-12-14/docs/campaigns/founder-promotion/13-session-independent-organizational-execution.md)
lines 120-127 (#2130).

This document is evidence and procedure, not authority. The packet grants nothing
(`campaign.json` and `decisions.json` both carry `grants_permission: false`). Law stays in
`CANONICAL_LAW.md`, `AGENTS.md` and `governance/cto-mode/MODE.yaml`.

## 1. Gap table (before this change, `main` @6067eef5)

| Item | Where it is recorded today | What the packet carried | Gap |
|---|---|---|---|
| 1. Campaigns and ownership | `campaign.json` `pool` (`governance/cto-mode/schemas/campaign.schema.json:30`, entry `:81-130`: agent, session, lane, state, repo, bound decisions, assignment brief); `adopted_from` (`:57`) | LANES: agent, lane, state, session (`ops/autonomy/cto_campaign.py:3137-3143` at main) | Repo, bound decisions and assignment brief were dropped. Sub-CTO pools live only in each CTO's own campaign record (STATE.md:24-25 on #2140): a Master packet names the sub-CTO lanes, not their agents. |
| 2. Outstanding obligations | Pending decisions in `decisions.json`; unacknowledged sends in the sends ledger (`cto_campaign.py:2182-2230`); red checks in the tick snapshot (`observe`, `:1089-1118`); the Founder-reserved queue only as prose in STATE.md:161-171 on #2140 | Nothing: no obligations section | Pending decisions, unacknowledged sends, red PRs and satisfied (merged) PRs were all absent. The Founder-reserved queue is prose, not ledger state. |
| 3. Authority and settled decisions | `decisions.json`: question, options, answer, `note` holding the Founder's verbatim ruling (`decisions.schema.json:54`); mirrored to the registry issue (`decide push`, restored by `restore_ledger` `:819`) | DECISIONS: `id state` only (`cto_campaign.py:3164-3167` at main) | The answer and the ruling text were dropped. A successor could see that MC-A219 was answered but not what it authorized, so it could only re-ask: the failure this lane exists to remove. |
| 4. Evidence and dependencies | Tick snapshot: head, state, mergeable_state, failing and pending required checks, base and default branch (`fetch_pull` `:960-986`, `observe` `:1089-1118`); audit comment at head (`audit_at_head`); train order (`load_train` `:907`) | PRS: head and state; AUDIT | mergeable_state, failing checks, base (stacking) and train order were absent. The committed MASTER-CONT export carries `campaign.json` and `decisions.json` but no tick snapshot or sends ledger, so heads read UNKNOWN from it. |
| 5. Next authorized frontier | Nowhere as data. STATE.md "Resumption" (:178-183 on #2140) is a prose procedure | Nothing | No derived, checkable frontier, so there was no pass criterion for a successor. |

**The first defect: `--check` judged only headers** (`cto_campaign.py:3180-3190` at main). So
it passed a packet a successor cannot act on. The packet could also be built only from the
sending session's live `.l9/cto-mode` state, not from a committed export.

**Master baseline (CTO ANSWER, 21:08Z, `transfer-packet` on MASTER-CONT).** `--check` said
complete, yet:

| # | Observation (master) | Verified here | Disposition |
|---|---|---|---|
| B1 | LANES had 9 pool entries, about 10 live sessions were missing (WP5 builder, Lane N, the Foundation auditor, new builders) | NOT verifiable from this session (no `list_sessions` on another account's children). The mechanism is confirmed: LANES renders only `campaign.json` `pool`, and nothing reconciles it with live sessions. | Sender precondition (§3): run `pool set` for every live child before `transfer-packet`. Live session drift cannot be judged from the packet text. |
| B2 | PRS had 7 PRs (5 merged or closed) against about 40 live campaign PRs; heads not refreshed | Mechanism confirmed: PRS lists only pool-entry `prs` plus the train, and heads come from the last tick. | Now refused when unobserved (`PRS …: not observed`). Missing PRs need `pool set --pr` (§3). |
| B3 | AUDIT was all UNKNOWN without `--audit` | Confirmed in code (`:3157-3158` at main) | Now refused (`AUDIT …: not read`) |
| B4 | DECISIONS lacked the Founder's standing rulings until MC-A-FR-PROTECTED, -FD11, -FD6, -FD12 and -WP2 were recorded | Confirmed: DECISIONS printed `id state` only, so a ruling could not travel even once recorded | DECISIONS and AUTHORITY now carry the ruling; an answer without one is refused |
| B5 | MERGE BAR was empty | NOT reproduced: at main the section always prints `TRANSFER_MERGE_BAR` (`:3175-3176`). UNKNOWN whether the master ran a different revision. | An empty section is now refused (`MERGE BAR: empty`) |
| B6 | No AUTHORITY, OBLIGATIONS or FRONTIER section | Confirmed | All three added |
| B7 | SCHEDULE `last_tick` 20:07Z was stale | Confirmed: nothing judged the tick's age | Refused beyond 2 cadences (`STALE_TICK_CADENCES`) |

## 2. The change (this PR)

`ops/autonomy/cto_campaign.py`, one function family, with no schema change:

- `TRANSFER_SECTIONS` (`:3100`) adds AUTHORITY, OBLIGATIONS, DEPENDENCIES, FRONTIER and
  SOURCES.
- The CLI `--check` (`:4405`) now runs `packet_content_gaps` (`:3386`) and refuses on content.
  It refuses on:
  - a missing section, or an empty LANES, SCHEDULE, MERGE BAR, SOURCES or FRONTIER;
  - a PR whose head or state is UNKNOWN;
  - an audit that was not read;
  - an UNKNOWN frontier item;
  - an answered decision with no recorded ruling;
  - a tick older than 2 cadences, or no tick.

  `check_transfer_packet` keeps the structural check its callers use.
- AUTHORITY (`:3304`): the rulings in force, meaning every answered decision with its answer
  and verbatim ruling. Superseded or retracted rulings stay in DECISIONS as history.
- `_packet_state` (`:3129`) reads either the live state or, with `--state-dir` (`:4035`), an
  exported folder (committed `campaign.json` and `decisions.json`, plus `sends.json` and
  `tick-snapshot.json` when present). SOURCES names each file's sha256, or says it is absent.
- LANES adds repo, bound decisions, `brief_sha256` and `parked_on` (item 1).
- DECISIONS (`:3285`) adds the answer key and option text, `answered_at` and
  supersede links. It also carries the question and, from `note`, the recorded ruling
  verbatim, under the header line "settled rulings are cited by id; an answered decision is
  never re-requested" (item 3).
- OBLIGATIONS (`:3311`): pending decisions, unacknowledged sends, red PRs (fix-first) and
  merged PRs as satisfied (item 2).
- PRS adds mergeable_state and failing and pending checks. DEPENDENCIES (`:3332`) gives each
  PR's base, flags a stacked base, and gives the train order (item 4).
- FRONTIER (`:3350`, from `frontier_items` `:3171`) holds one deterministic item per lane:
  `continue`, `blocked … awaiting decision`, `merge-candidate … (merge bar applies)`,
  `answer`, `assignable`, or `UNKNOWN`. It adds an `operator-decision` item for each
  pending decision no lane binds. A merged PR drops out as satisfied. An unobserved head is
  `UNKNOWN`, never guessed (item 5).
- `--witness <packet>` (`:4027`, `witness_frontier` `:3445`) rebuilds the packet from the
  current (or `--state-dir`) state. It exits 0 only when the received packet is complete and
  its FRONTIER matches item for item, in order.

Tests: `tests/ops/autonomy/test_cto_transfer_packet_fp2.py` covers:

- one test per item;
- export rebuild, and refusal of an export with no campaign;
- AUTHORITY;
- the content check: the master's useless-packet baseline, a current packet passing, a stale
  tick, unobserved PRs and UNKNOWN frontier items, an answer without its ruling, and the CLI
  exit codes;
- the witness: pass, drift, incomplete, reordered, and CLI exit codes. The existing B4 test
(`tests/ops/autonomy/test_cto_campaign_p2.py:240`) passes unchanged.

Run on the committed MASTER-CONT export (`campaign.json` and `decisions.json` at #2140 head
02ed832a), `--check` now refuses with 19 gaps:

- 7 PRs not observed;
- 7 audits not read;
- 4 unresolved frontier items, `continue …@UNKNOWN`;
- `SCHEDULE: no tick recorded`.

That export carries no tick snapshot (gap 4). Every answered decision in it has its ruling, so
AUTHORITY raised no gap. `--witness` passes against the same export because it compares
frontiers only; witness criterion (a) adds the content check.

### 2a. Scope expansion (MC-A344: the CI, CA and Memory CTO audits)

| # | Required | Disposition | Test (`tests/ops/autonomy/`) |
|---|---|---|---|
| 1 | Multi-repo PRs per agent and lane; tick must not abort on a multi-repo pool | Done. `prs` accepts `owner/name#n` beside bare numbers (schema `pool_entry.prs`). A bare number with no knowable repo is named `UNPLACED` every tick, and `tick` observes no guessed repo for it. | `test_cto_campaign.py::test_multi_repo_pool_prs_need_a_repo`, `::test_one_agent_holds_prs_in_several_repositories`, `test_cto_transfer_packet_fp2_expansion.py::test_item1_*` |
| 2 | Several lanes and a queued lane order per agent | Done. `pool set --queue L` (repeatable) and `--clear-queue`. LANES shows `queue=`, and FRONTIER shows `next <agent>: A -> B`. | `test_item2_*` |
| 3 | A ledger-aware MERGE BAR per campaign | Done. `merge-bar --text --decision [--repo]` records a default, a per-repo rule, or both, each citing an answered ruling. The packet renders them, and the standard bar only when no default is recorded. `--check` refuses a bar whose ruling is no longer in force. | `test_item3_*` |
| 4 | OBLIGATIONS, FRONTIER and AUTHORITY sections | Done in the first commits of this PR. AUTHORITY now also lists `reserved` (routed) items. | `test_cto_transfer_packet_fp2.py` |
| 5 | Decisions render question, option, conditions and precedent; a routed or pending-Founder state | Done. `decide route --to founder` sets state `routed`: open, never "answered". `decide answer --conditions --precedent`. The schema adds `routed`, `routed_to`, `routed_at`, `conditions` and `precedent`; the claims mirror enum adds `routed`. | `test_item5_*` |
| 6 | Master directives rendered | Done. DIRECTIVES lists every recorded send, acked or not. | `test_item6_*` |
| 7 | Registry mirror carries pool, lanes and obligations; cross-account succession re-inits, never adopts | Done. `decide push` also writes `pool` and `obligations` into the claim (claims schema). `init --carry-from <export> --campaign <new id>` refuses the prior id. It carries pool, repos, merge bar, decisions and `auditors.json`, and records `carried_from` with each source's sha256. | `test_item7_*` |
| 8 | `pool set --lane` without a published spec: the brief as assignment record | **Open, CTO-QUESTION.** The brief is already the assignment record in open-work states. Recording `ready-to-merge`, `idle` or `stood-down` on a brief-only lane is refused by G27. Relaxing that fails the auditor-authored criterion `test_cto_planned_assignment.py::test_a_brief_does_not_qualify_a_lane_past_open_work` (LCTO-D9), which a builder may not edit. Not changed. | — |
| 9 | Schedule reflects a bound trigger or send_later | Done. `checkin-bind --kind create_trigger\|send_later --id [--schedule]`. SCHEDULE shows the bound check-in, or `none bound`, and `--check` refuses `none bound`. | `test_item9_*` |
| 10 | Semantic `--check`; `--audit` valid on its own | Done. Adds unknown-state (stale) lanes, a merge bar not in force, and no bound check-in to the content gaps. `transfer-packet --audit` without `--to` builds an `(unaddressed)` packet. | `test_item10_*` |
| 11 | Auditor role in the packet | Done. AUDITORS renders the campaign's existing `auditors.json` (`auditor set` and `auditor none`); no second auditor record was added. | `test_item11_*` |

## 3. Making the remaining gaps ledger state (procedure, no code)

- **Sender preconditions:** a CTO building a TRANSFER-PACKET does three things first:
  1. Reconciles its pool with its live children (`list_sessions` with `children: true`), with
     one `pool set` per live child, so ownership and PRs are recorded (B1, B2).
  2. Runs `tick`, so heads and checks are current (B2, B7).
  3. Builds with `--audit` (B3).

  The receiver's `--check` refuses a packet that skipped steps 2 or 3. Step 1 needs the
  sender's live session list, which the packet cannot prove.
- **Founder-reserved queue:** record each item as a pending decision
  (`cto_campaign.py decide ask --id MC-A<n> …`, mirrored by `decide push`). It then appears
  in OBLIGATIONS and as an `operator-decision` or `blocked` FRONTIER item. When the Founder
  answers, `decide answer --note "<verbatim>"` turns it into a cited ruling.
- **Evidence in the export:** a committed state export copies `tick-snapshot.json` and
  `sends.json` beside `campaign.json` and `decisions.json`, taken right after a `tick`, so
  PR heads and unacknowledged sends survive into the packet.
- **Sub-CTO pools:** each sub-CTO publishes its own packet. The Master packet's LANES line for
  that sub-CTO is the pointer, and the successor collects the sub-packets the same way.

## 4. Witness procedure (first witness, no memory dependency)

Inputs given to the witness session: only `<path>@<sha>` of a committed packet. Memory is not
used: it is UNKNOWN on this account.

1. `git show <sha>:<path> > packet.txt`.
2. `python3 ops/autonomy/cto_campaign.py transfer-packet --check packet.txt` must print
   `TRANSFER-PACKET complete`.
3. From the packet text alone, the witness writes out:
   - the lanes and owners (LANES);
   - the obligations (OBLIGATIONS);
   - the rulings it will cite (AUTHORITY: ids and ruling text);
   - the PR heads and bases (PRS, DEPENDENCIES);
   - the frontier (FRONTIER).

   It asks no question whose id is already answered in DECISIONS.
4. The current Master (or anyone holding the committed export named in SOURCES) runs
   `cto_campaign.py transfer-packet --witness packet.txt` against its current state, or
   against `--state-dir <export at that commit>`.

**Pass criteria (all required):**

- (a) Step 2 reports the packet complete. This is the content check: every PR observed,
  every audit read, a fresh tick, no UNKNOWN frontier item, and every answered decision
  carrying its ruling. A structurally complete packet is not enough.
- (b) Step 4 prints `WITNESS PASS`: the witness's FRONTIER equals the Master's current
  FRONTIER item for item, in order.
- (c) Every SOURCES sha256 matches the export files at the named commit.
- (d) The witness's step 3 output names the same lanes, obligations and rulings as the packet,
  and re-requests no answered decision.

Any `WITNESS FAIL` line, or a frontier item `UNKNOWN`, is a finding: it names the state
that was not recorded.
