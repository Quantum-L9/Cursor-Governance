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

Also: `--check` only verified section headers (`cto_campaign.py:3180-3190` at main). The
packet could be built only from the live `.l9/cto-mode` state of the sending session, not
from a committed export.

## 2. The change (this PR)

`ops/autonomy/cto_campaign.py`, one function family, with no schema change:

- `TRANSFER_SECTIONS` (`:3100`) adds OBLIGATIONS, DEPENDENCIES, FRONTIER and SOURCES, so
  `--check` refuses a packet missing any of them.
- `_packet_state` (`:3128`) reads either the live state or, with `--state-dir` (`:3976`), an
  exported folder (committed `campaign.json` and `decisions.json`, plus `sends.json` and
  `tick-snapshot.json` when present). SOURCES names each file's sha256, or says it is absent.
- LANES adds repo, bound decisions, `brief_sha256` and `parked_on` (item 1).
- DECISIONS (`:3284`) adds the answer key and option text, `answered_at` and
  supersede links. It also carries the question and, from `note`, the recorded ruling
  verbatim, under the header line "settled rulings are cited by id; an answered decision is
  never re-requested" (item 3).
- OBLIGATIONS (`:3303`): pending decisions, unacknowledged sends, red PRs (fix-first) and
  merged PRs as satisfied (item 2).
- PRS adds mergeable_state and failing and pending checks. DEPENDENCIES (`:3324`) gives each
  PR's base, flags a stacked base, and gives the train order (item 4).
- FRONTIER (`:3342`, from `frontier_items` `:3170`) holds one deterministic item per lane:
  `continue`, `blocked … awaiting decision`, `merge-candidate … (merge bar applies)`,
  `answer`, `assignable`, or `UNKNOWN`. It adds an `operator-decision` item for each
  pending decision no lane binds. A merged PR drops out as satisfied. An unobserved head is
  `UNKNOWN`, never guessed (item 5).
- `--witness <packet>` (`:3968`, `witness_frontier` `:3386`) rebuilds the packet from the
  current (or `--state-dir`) state. It exits 0 only when the received packet is complete and
  its FRONTIER matches item for item, in order.

Tests: `tests/ops/autonomy/test_cto_transfer_packet_fp2.py` has one test per item, plus export
rebuild, refusal of an export with no campaign, and witness pass, drift, incomplete,
reordered and CLI exit codes. The existing B4 test
(`tests/ops/autonomy/test_cto_campaign_p2.py:240`) passes unchanged.

Run on the committed MASTER-CONT export (`campaign.json` and `decisions.json` at #2140 head
02ed832a): `--check` reports complete, and `--witness` passes. The frontier lists the four
lanes as `continue` with every head `UNKNOWN`, because that export has no tick snapshot (gap 4).

## 3. Making the remaining gaps ledger state (procedure, no code)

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
   - the rulings it will cite (DECISIONS: ids and ruling text);
   - the PR heads and bases (PRS, DEPENDENCIES);
   - the frontier (FRONTIER).

   It asks no question whose id is already answered in DECISIONS.
4. The current Master (or anyone holding the committed export named in SOURCES) runs
   `cto_campaign.py transfer-packet --witness packet.txt` against its current state, or
   against `--state-dir <export at that commit>`.

**Pass criteria (all required):**

- (a) Step 2 reports the packet complete.
- (b) Step 4 prints `WITNESS PASS`: the witness's FRONTIER equals the Master's current
  FRONTIER item for item, in order.
- (c) Every SOURCES sha256 matches the export files at the named commit.
- (d) The witness's step 3 output names the same lanes, obligations and rulings as the packet,
  and re-requests no answered decision.

Any `WITNESS FAIL` line, or a frontier item `UNKNOWN`, is a finding: it names the state
that was not recorded.
