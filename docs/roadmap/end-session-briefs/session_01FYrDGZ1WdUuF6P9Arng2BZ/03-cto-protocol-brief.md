# End-session brief 3 of 3 — CTO protocol brief (CEG campaigns)

Session `session_01FYrDGZ1WdUuF6P9Arng2BZ` · role: `/lcto` CTO for
Quantum-L9/Cognitive.Engine.Graphs, now reporting to master CTO
`session_01FYrDGY19Xaq4HRy7MFRg3g` · written 2026-12-06 (all times EST) · governance
SSOT `main@59302a8` at writing; protocol read at `governance/cto-mode/MODE.yaml`.

This brief applies the CTO operating lens to the protocol itself. It uses evidence from
this session's three campaigns only:

- **CEG-ACTION-GRAPH-REALIZATION (M3)**, PRs #647–#653, closed 2026-12-03;
- **CEG-M2-ADAPTIVE-GRAPH-INTELLIGENCE (M2)**, PRs #654–#660 and #663, closed
  2026-12-03 at 22:35;
- **CEG-M2B-EVIDENCE-INTEGRITY**, PRs #664–#666 merged; L9-6 and the campaign close are
  still open.

**`/lcto-pec` was not run in this session.** Every `/lcto-pec` statement below comes from
reading `commands/lcto-pec.md` and is marked UNKNOWN where it would need a run.

## 1. Outcome in one table

| Campaign | Pool | PRs merged | Defects the independent auditor caught before merge | Wall clock |
|---|---|---|---|---|
| M2 | 1 builder + 1 auditor | 8 (#654–#660, #663) | 7 | about 8 h (2026-12-03, afternoon to 22:35) |
| M2B | 3 builders + 2 auditors | 3 lane PRs (#664 `576b2df6`, #665 `7e7911e7`, #666 `2760b2fb`); #662 was merged by the operator | 4 | about 2 h to three published PRs, then a stall (§2.1) |

The defects caught before merge:

- **M2**
  - #654: unbacked census claims.
  - #656: echo tests that could not tell "no_findings" apart from "rule never fired".
  - #657: spec objective `synced`/`stale` counters missing. The auditor caught this as a
    self-correction after its own PASS.
  - #658: a self-comparing "unchanged WHERE" witness.
  - #659: sweep starvation and a reconciler skipping ids above 500. Found in review and
    confirmed by the auditor.
  - #660: a withdrawal at an equal version deleted an enriched value.
  - #663: a test id that did not resolve.
- **M2B**
  - #665: the singleton peer count crossed tenants. The auditor's question surfaced it and
    the CTO diagnosed it.
  - #665: no real-graph witness for the claim "no other tenant written".
  - #666 A-1: a stale withdrawal could regress a newer one, a race under read-committed.
  - #666 A-2: acks counted rows, not edges.

The independent auditor with failing tests committed as findings was the protocol's most
valuable piece. Every lane that reached main went through at least one auditor FAIL or a
material question.

## 2. Where coordination stalled

### 2.1 The CTO's own wakeup chain is a single point of failure (highest cost)

The check-ins break the moment one turn fails to schedule the next. Contract:
`governance/cto-mode/MODE.yaml:370` (`transport.claude-code.cto_wakeup`).

- **2026-12-03, about 19:52–21:04:** a worker restart lost about 70 minutes.
- **After 2026-12-04 00:49:** the last check-in merged #665 and read auditor-2's #666 FAIL.
  The turn then ended without scheduling the next `send_later`.
- **Then until 2026-12-06:** no check-in fired. #666 was remediated, re-audited and merged
  (`2760b2fb`, 2026-12-04 22:49) without this CTO; the merge came from the operator's
  account. Decisions D10 and D17 appear in #666's commits but were never recorded in this
  CTO's ledger.
- **Root cause:** check-ins are scheduled at the end of a turn, so any crash, context cut or
  long turn drops the chain. Nothing notices an overdue CTO; MODE.yaml:370 only says when
  to stop.

### 2.2 Message delivery has no receipt

- **A lost ASSIGN:** `CTO ASSIGN M2-L7` (about 17:45, 2026-12-03) never reached builder
  `session_01FYrDGZvCg5z28kz2HGNK7i`. The builder idled about 40 minutes and reported
  "awaiting ASSIGN re-send". Nothing told the CTO.
- **Messages to a busy child queue until its turn ends:**
  - CTO REMEDIATE 659, docs only, waited behind a whole M2-L3 build turn.
  - "Do not merge main" reached builder-3 after it had already merged main into #660.

### 2.3 Merge authorization and the classifier

- **Classifier refusals:**
  - The auto-mode classifier refused `stack_safe_merge.py --run` for operator-authored CEG
    #662 (audit PASS, Core green) at 23:30 on 2026-12-03. That is correct by scope.
  - Earlier it refused a lane merge once (M3) and `delete_trigger` (M3).
- **No way to pre-authorize:** in an overnight campaign there is no recorded way for the
  operator to authorize an operator-authored or cross-campaign PR in advance. #662 waited
  for a human, and its EIE dependants were pinned to a frozen head
  (`f356d574`).

### 2.4 Tooling round trips

- **`cto_mode.py launch-spec`** reports one missing input per run.
  - Missing `--cto-session` (`ops/autonomy/cto_mode.py:938`), then missing `--model`
    (`:942`), then `BRIEF_SPEC_ACCEPTANCE_MISSING` (`:362`).
  - That was three runs for each new pool on 2026-12-03 at about 22:52.
- **`cto_campaign.py pool set`** refused every lane under G27
  (`ops/autonomy/cto_campaign.py:20`, `:259`).
  - Lane specs live in the untracked CTO workspace `.l9/cto-mode/`, so they are never
    "published".
  - Pool membership was therefore never recorded for M2 or M2B, and the pool lived only in
    check-in prompt text.
- **`cto_claims.py check`** (`ops/autonomy/cto_claims.py:665`) reported overlaps on every
  engine path for M2-L6, M2-L5B and M2-L8.
  - The overlaps came from claims of closed campaigns, LAST-MILE-MATCHING-2026-11-30 (PRs
    #616, #622) and ceg-known-gaps-01.
  - Those claims were never released. Each one had to be cleared by a REST check that the
    PR was closed.
- **`cto_claims.py release`** (`ops/autonomy/cto_claims.py:100`, `:508-519`) needs a
  `CTO-STATUS: stood-down <lane>` line per lane from each child. That cost one extra round
  trip after closing M2.

### 2.5 Gate conflicts with one PR per lane

Auditor-2 (`session_01FYrDGZXTh79n5yPuQ9hhur`) could not push a new audit test file to #666.

- **Cause:** the file-scope rule (ADR-0052) is enforced through `ops/autonomy/first_publication_gate.py` and `ops/scripts/lib/ci_pr_scope.sh`.
- **Result:** it appended 126 lines to the builder's own test file instead. That conflicts
  with the protocol's own instruction to auditors (`invariants.one_pr_per_lane`: commit
  findings to the lane's PR branch).

### 2.6 Usage limits are invisible to the CTO

- Builder `session_01FYrDGZvCg5z28kz2HGNK7i` hit its 5-hour limit at 19:59 on 2026-12-03,
  before reading CTO REMEDIATE 660. The remedy stalled about 70 minutes.
- Two children later reported `rate_limit_info.status: allowed_warning` on the 7-day
  window. Nothing in `tick` surfaces this.

### 2.7 A protocol rule this CTO did not follow

MODE.yaml (`operating_protocol.campaign_tooling.check_in`, line 483) requires the
`send_later` body to be the fixed line from `cto_campaign.py tick --checkin-text`
(`ops/autonomy/cto_campaign.py:897`).

- **What happened instead:** this session wrote campaign state into every check-in body:
  heads, owners, next actions.
- **Effect:** each body went stale as soon as a head moved. The CTO re-derived state at every
  check-in anyway. Following the rule would have cost nothing, and it is the right rule.
- **Gap:** no gate enforces it.

## 3. What wasted time, tokens or sessions

- **Transcript reads.**
  - `get_session` and `list_events` return each child turn with tens of kilobytes of
    timing metadata.
  - Reading one verdict line cost about 10–15 KB of context. Over dozens of check-ins this was
    the largest token sink (exact count UNKNOWN).
- **Pool churn.** The M2 pool could not be reused for M2B: the archived sessions were
  refused unarchive by G13. Two new pools, five sessions in all, were launched for M2B.
- **Duplicate coordination.** After the stall in §2.1, someone else coordinated #666. The
  CTO's ledger and claims no longer reflect what happened (D10, D17).

## 4. What scaled well

- **Disjoint-path parallel lanes.**
  - The overlapping paths were `settings.py` and `FEATURE_GATES.md`. They were handled with
    "append separate hunks", and every PR merged cleanly (merge-tree probe before each
    merge).
  - M2B published three engine PRs within about 60 minutes of launch.
- **A second auditor added mid-run.** It cut the audit queue from three serial audits to two
  parallel streams.
- **Auditor mutation testing.**
  - The auditor broke engine checks on purpose and showed which tests fail:
    - #662: 8 mutations;
    - #664: every validation rule;
    - #665: the predicates;
    - #666: race harnesses.
  - This turned a PASS into evidence.
- **Flags-off byte-identity against main's code, not a self-baseline.**
  - This was enforced after #658's self-comparing witness.
  - Every engine lane has the rule "default off, byte-identical", so overnight merges were
    safe.
- **Cross-CTO contracts with EIE through decision records.**
  - Four cross-owner contracts were agreed in turns of about 10–60 minutes: retraction v1
    (D3/EIE D15), conflict carrier v1 (D5/EIE D16), relationship withdrawal v1 (EIE D19),
    plus the row contract hand-off at #666 `054b37f`.
  - The pattern was CEG v0 draft, then EIE amendments, then admitted by both.
  - Sending EIE the head SHA as soon as the row contract was fixed let EIE build in
    parallel, before audit.
- **Campaign-close integration receipt.**
  - For M2, the candidate tree was rebuilt from the audited heads, was byte-identical to
    main (`91cde91c`), and 340 tests passed.

## 5. Gaps in MODE.yaml, the commands, hooks and gates

| Gap | Where |
|---|---|
| No dead-man for the CTO wakeup; scheduling at the end of a turn is fragile | `governance/cto-mode/MODE.yaml:370` (`cto_wakeup`) |
| The fixed-check-in-body rule is unenforced | `MODE.yaml:483`; no hook checks the `send_later` body |
| No delivery acknowledgement for ASSIGN / REMEDIATE | `MODE.yaml` child protocol (`cto_mode.py child-prompt` text) |
| Specs must be published for `pool set`, but the protocol keeps specs in untracked `.l9/cto-mode/` | `ops/autonomy/cto_campaign.py:20`, `:259` (G27) |
| Claims of closed campaigns are never expired | `ops/autonomy/cto_claims.py:665` (`check`) |
| `launch-spec` fails on one missing input at a time | `ops/autonomy/cto_mode.py:362`, `:938`, `:942` |
| The auditor's file scope conflicts with one-PR-per-lane | `ops/autonomy/first_publication_gate.py`, `ops/scripts/lib/ci_pr_scope.sh` |
| No operator pre-authorization for merging operator-authored or out-of-lane PRs in a campaign | `ops/autonomy/merge_gate.py`, `ops/autonomy/stack_safe_merge.py`, `cto_campaign.py decide` |
| Child rate-limit state is not surfaced | `cto_campaign.py tick` |
| A spec objective can be missing from acceptance (#657: objective 1 `synced`/`stale` had no L6 acceptance item) | `cto_mode.py` brief checks (`BRIEF_SPEC_ACCEPTANCE_MISSING`, `:362`) only check that acceptance exists |

## 6. Proposed changes, ranked by leverage

1. **A CTO wakeup dead-man.**
   - Schedule the next `send_later` as the first action of every check-in, not the last.
   - `cto_campaign.py tick` records `last_checkin_at` in the campaign record.
   - The master's own tick flags any sub-CTO whose last check-in is older than twice its
     cadence.
   - Files: `governance/cto-mode/MODE.yaml` (`transport.claude-code.cto_wakeup`,
     `operating_protocol.campaign_tooling.check_in`), `ops/autonomy/cto_campaign.py`
     (`tick`, `checkin_text` at `:897`).
   - Evidence: §2.1, about two days lost.
2. **Acknowledged ASSIGN and REMEDIATE.**
   - The child's first line on receipt is `CTO-STATUS: received <kind> <lane|pr>`.
   - `tick` lists unacknowledged sends, and the next check-in re-sends once.
   - Files: `governance/cto-mode/MODE.yaml` (child protocol), the `cto_mode.py child-prompt`
     text, `cto_campaign.py tick`.
   - Evidence: §2.2.
3. **Operator pre-authorization of named PRs in a campaign ledger.**
   - `cto_campaign.py decide` records an operator line `authorize-merge <owner/name>#<pr>`
     with conditions (audit PASS and green at the same head).
   - `merge_gate.py` accepts it as the human record for that PR.
   - Files: `ops/autonomy/cto_campaign.py`, `ops/autonomy/merge_gate.py`.
   - Evidence: #662 waited about 17 hours between audit PASS (2026-12-03 23:17) and the operator's merge (2026-12-04 16:43).
4. **Compact transcript reads.**
   - A `cto_campaign.py tick --children` subcommand prints, per pool session, only its
     status, last result's `CTO-STATUS`/`CTO-QUESTION`/`CTO-BLOCKER` lines and
     `rate_limit_info`.
   - File: `ops/autonomy/cto_campaign.py`.
   - Evidence: §3; this also covers §2.6.
5. **Expire stale claims.**
   - `check` ignores claims whose campaign is closed, or whose PR is closed or merged, and
     reports them as `stale_claim`.
   - `cto_campaign.py close` releases its own claims.
   - File: `ops/autonomy/cto_claims.py` (`check`, `release`).
   - Evidence: §2.4.
6. **Let auditors add tests within the lane's declared test paths.**
   - The file-scope gate admits new files under paths the lane spec declares, so findings
     land as their own test files.
   - Files: `ops/autonomy/first_publication_gate.py`, `ops/scripts/lib/ci_pr_scope.sh`.
   - Evidence: §2.5.
7. **Lane specs as a published artifact by default.**
   - The CTO commits each lane spec into the lane's PR as its first commit, as M2 already
     required. G27 accepts the spec at that PR head.
   - Files: `ops/autonomy/cto_campaign.py` (`pool set`, G27),
     `ops/autonomy/campaign_pack.py`.
   - Evidence: §2.4.
8. **`launch-spec` validates all inputs in one pass** and prints every refusal.
   - File: `ops/autonomy/cto_mode.py`.
   - Evidence: §2.4.
9. **Map every Objective to an acceptance item.**
   - The brief check refuses a spec whose `## Objective` items lack a matching acceptance
     line.
   - File: `ops/autonomy/cto_mode.py` (`BRIEF_SPEC_ACCEPTANCE_MISSING`).
   - Evidence: #657.
10. **Enforce the fixed check-in body.**
    - A PreToolUse check on `send_later` from a CTO session refuses any body other than
      `tick --checkin-text`.
    - Files: the Claude hook set under `ops/autonomy/`, and `MODE.yaml:483`.
    - Evidence: §2.7.

## 7. `/lcto` versus `/lcto-pec`

- **What this session ran:** `/lcto` only. `/lcto-pec` behaviour (DeepSeek PEC workers in
  Docker containers, no cloud coding agents, `LCTO_PEC_*` refusals in `cto_mode.py`) is
  UNKNOWN from this run. Everything below is from reading `commands/lcto-pec.md` (53 lines)
  and `commands/lcto.md` (247 lines).
- **Should converge:**
  - reporting (`CTO-STATUS`/`CTO-QUESTION`/`CTO-BLOCKER`, already shared);
  - merge authority (master `CTO DIRECTIVE`, already shared);
  - the claims registry;
  - the wakeup dead-man and acknowledged sends (proposals 1 and 2);
  - the compact child-status read (proposal 4);
  - the campaign-close receipt.

  None of these depend on where the workers run.
- **Should stay separate:**
  - the worker substrate: cloud sessions versus PEC containers;
  - model and route pinning (`deepseek-v4-pro[1m]`, `L9_PE_INFERENCE_ROUTE`);
  - the HX3 worker write exclusions.
- **Open question (UNKNOWN):** whether PEC containers have the same delivery-loss and
  queue-behind-turn behaviour as cloud children (§2.2). Measure it on a `/lcto-pec` run
  before converging the acknowledgement mechanism.

## 8. Unresolved findings carried forward

- **L9-6:** Louvain projections do not yet exclude `_withdrawn = true` relationship edges.
  - M2-L8's evidence filter is at main `7e7911e7` (`engine/gds/scheduler.py`).
  - M2-L9 merged as `2760b2fb` with this step recorded as pending.
- **CEG-M2B is not closed:** no integration receipt, no `CLOSE.md`, claims unreleased, five
  pool sessions not archived.
- **D10 and D17** appear in #666's commits (`ca894afb`, `1a60b03d`) but are absent from this
  CTO's ledger. Their authority and text need reconciling with whoever coordinated #666 on
  2026-12-04.
- **The stale identity-attribution projection.**
  - `l9.projection/identity-attribution@1` was reported STALE
    (NOT_CURRENT_AT_AUTHORITY_MAIN) by `cto_mode.py status` on 2026-12-03 at about 22:50.
  - At the same time the governance SSOT was current with its origin.
  - Whether it is current now is UNKNOWN.
