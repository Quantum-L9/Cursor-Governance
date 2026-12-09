# PROTO-SWARM — W4 swarm reliability: protocol persistence and merge-list parsing

Campaign `FACTORY-RELIABILITY-01`, CTO session `session_0144YsRzwidan5yND3hXgRHp`.
Brief-SHA256: 9093562850e8 (prefix; full sha in the CTO's pool record).

## Task

1. Remediate #1681 PROTO-PERSIST (audit FAIL): fix every verdict finding, then items
   o (hourly trigger floor plus a send_later pulse about every 20 minutes, 7 minutes
   while audits are pending) and p (no breakglass or typed approval is ever requested
   from the operator) in `governance/cto-mode/MODE.yaml`.
2. Remediate #1690 MERGE-INSTRUCTION-PARSE: batch merge lists must never be partially
   parsed silently; every named PR binds or the whole instruction is refused with the
   unparsed token named.
3. `cto_integrate.py` merged-PR mode, and `pool set` before a spec exists: verify
   current behavior; fix in the existing tools if still missing.
4. Stale ready lines: a ready line is void if the live head differs; tick must emit
   READY_HEAD_MISMATCH (verify; add a test if missing).

Use existing mechanisms; build no new orchestration framework. Do not touch
#1692/#1695 (SWARM-LAUNCH) or #1708/#1685 (AUDITOR-CONVERGE).

## Acceptance

- #1681 and #1690 are green at their live heads with every audit finding covered by
  a test.
- A test proves a merge list with one unparseable entry is refused whole, naming the
  token (`tests/ops/autonomy/test_operator_merge_instruction_list_refusal.py`).
- A test proves tick emits READY_HEAD_MISMATCH when the head moved after a READY line.

## Decisions (lane-local)

- Item 2 ships as a PR stacked on #1690: its test file is outside #1690's footprint,
  and #1690's own list test file carries an auditor section a builder may not edit.
- A refused list drops every authorization in the prompt; revocations stand, since
  refusing an authorization never widens authority. A withheld or undirected batch
  line keeps #1690's behavior (reported, never refused).
- An entry counts as a pull request the operator meant when it follows a comma,
  "and", "&" or "plus" and carries a digit or "#", or follows whitespace and opens
  with "#". Words after a run ("in 5 minutes", "and then close #20") are not entries.

## Added by CTO ANSWER M-FR01-003: hold enforcement and the campaign auditor

- `cto_campaign.py ready-check` refuses a ready line while the campaign's registry
  record is HELD (`CAMPAIGN_HOLD`), or when that hold cannot be read
  (`CAMPAIGN_HOLD_UNKNOWN`). Witness: #1654 merged at 21:41Z under HOLD [M-160].
- With `--auditor <session>` (repeatable), the AUDIT PASS at the live head must be
  declared by a campaign auditor (`CAMPAIGN_AUDITOR_PASS_MISSING`), and a campaign
  auditor's FAIL there refuses (`CAMPAIGN_AUDITOR_FAIL`). Witness: #1718 was queued
  with a PASS from another session and no verdict from the campaign auditor.
- Decision: the gate sits in `campaign_ready_gate`, applied by the CLI beside the
  lane findings, because `test_cto_fix_first.py` pins `ready_check`'s exact signature.
  The campaign record names no auditor, so the CLI takes it as `--auditor`.
- Not done here: the merge-queue enqueue path (`stack_safe_merge.py --queue`) reads
  no campaign. Gating it on HOLD and the campaign auditor is a merge-tool change and
  is raised to the CTO.

## Added by master M-FR01-011 (P0): ready-check refuses an unmergeable or wrongly audited PR

Witnesses: #1709 merged at 00:02Z while held; #1718 was queued at 23:56Z with no
campaign-auditor verdict; ready-check reported #1717 READY on another account's PASS at
an older head (carried as a pure base merge) while GitHub showed `mergeable_state`
"dirty".

- `ready_check` refuses `mergeable_state` dirty, behind, blocked or unknown
  (`MERGEABLE_STATE_<STATE>`). "unknown" is GitHub still computing it: not proven.
- `cto_campaign.py auditor set --session <id>` registers the campaign's auditor(s)
  beside campaign.json (`.l9/cto-mode/auditors.json`, `l9.cto-auditors/v1`).
  `ready-check` applies the registered auditor by default (`--auditor` overrides), so a
  PASS from any other session is `CAMPAIGN_AUDITOR_PASS_MISSING`. An unreadable or
  malformed registration is an error, never "no auditor".
- Decision: the registration is a sidecar file, not a campaign.json field, so the
  campaign schema (outside this PR's footprint) is unchanged.
