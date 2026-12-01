# CTO and swarm operations brief

Campaign `erp-worksheet-material-profiles-2026-11-24`, CTO session
`session_013kCcgPVoynUdypfejyca52`, operating protocol version 3
(`governance/cto-mode/MODE.yaml`). How the swarm ran, what it cost the operator, and
what to change. Nothing here is authority. Campaign record:
[SESSION_BRIEF.md](SESSION_BRIEF.md).

## 1. What the CTO did

- Audited PR #649 read-only in architect mode, then aligned on intent with the
  operator before any design. Sixteen operator decisions (D1 to D16) were recorded in
  the campaign pack and folded into every lane.
- Emitted one read-only SQL probe for the operator to run against the restored ERP
  database, because the cloud session cannot reach it. The design used the returned
  facts, not assumptions.
- Launched three pool agents once and reused them for nine published lanes and the #647 revision with `CTO ASSIGN`.
  No agent was launched after bootstrap.
- Sent `GATE` with the exact base when a parent lane was green, `CTO REMEDIATE` with
  evidence for CI and integration findings, and designs for operator approval before
  hand-off where the operator asked for that.
- Ran the Enterprise integration itself, routed its one failure to the owning agent,
  re-ran the fixed head, merged eleven pull requests on the operator's instruction, and
  ran a second Enterprise proof for #647.
- Archived the pool at close.

## 2. The operator's approval cost

| Kind                             | Count | Note                                                                               |
| -------------------------------- | ----- | ---------------------------------------------------------------------------------- |
| Intent and design decisions      | 16    | D1 to D16; unavoidable and the reason the redesign was right                       |
| Design approvals before hand-off | 2     | Command centers; Pipeline tile. Asked for by the operator after one early hand-off |
| Protected-file approval          | 1     | `Makefile` deletion marker ("Make file change approved")                           |
| Push on the agent's behalf       | 1     | "You push", after the agent's classifier refused the marker commit                 |
| Merge instruction                | 1     | One word covered eleven pull requests                                              |
| Corrections of the CTO           | 5     | See section 5                                                                      |

The merge cost one message. Most of the operator's time went to intent, which is
where it belongs.

## 3. What went well (keep)

- **Intent before design.** Using the rejected pull request as an intent pack, and a
  probe of the real source before design, removed the rework a second attempt would
  have carried.
- **Fixed pool, reused.** Three agents carried nine published lanes across two unrelated
  workstreams (ERP loader; UI and navigation) with no relaunch. Agents remediated
  their earlier pull requests after taking new lanes.
- **Integration by the CTO.** The disposable-worktree Enterprise run found a real
  defect, two merge conflicts and an environment gap that GitHub CI did not show.
- **Byte-identity check.** `Staging` was compared with the tested tree before the
  close of the merge sequence.
- **Fix the product, not the test.** The #659 remediation replaced a copied action
  with one derived from CRM at call time, and added a test that a new view row
  follows.

## 4. Proposed amendments

### A1. "Design first" is a campaign setting, stated at activation

The operator had to say "design the full fix before you hand it off, I must approve"
after the CTO dispatched a lane on an audit alone. Proposed: `cto_mode.py on` takes an
operator-approval setting (`design` or `dispatch`), default `design`, and the child
launch refuses while a lane's design is unapproved. Owner: `governance/cto-mode`.

### A2. The CTO states what is already published before proposing work

The CTO told the operator no pull request existed for the command-center work when
#656 was already open, then corrected itself and drafted the PR until approval.
Proposed: before answering "is there a PR", the CTO lists open pull requests from
GitHub, never from memory. This is `rules/45` applied to the pool; add it to the
operating protocol's audit step.

### A3. Integration covers every open pull request, including ones the swarm did not write

Two pre-existing operator pull requests were open. One merged cleanly into the test
tree; the other (#647) conflicted with the stack and changed production behaviour.
Proposed: the protocol's integration step names "every open pull request on the base",
and a conflict with one the swarm did not write is reported as an operator decision
with the files, before the merge instruction is asked for.

### A4. Landing an integration-tested stack is one named procedure

See friction F5. The CTO improvised the top-down collapse. Proposed: one procedure in
`l9-pr-remediation`, with the byte-identity check as its last step.

### A5. Close-out is a command

The CTO assembled this folder by hand from the README layout. Proposed:
`cto_mode.py close` writes the pool record and the machine facts (pull requests,
heads, base, session ids) into `SESSION_BRIEF.md`, archives the pool after the
operator confirms, and leaves the analysis to the CTO. Owner: `governance/cto-mode`.

### A6. Where new code lives is decided in the campaign pack

The loader was built in `plasticos_transaction`; the operator expected the material
profile module. The reason was a dependency cycle, but it surfaced after the build.
Proposed: the campaign pack template carries a "module placement and why" line that
the operator approves with the lanes.

## 5. What to stop doing

- Dispatching a lane from an audit without an approved design.
- Answering a question about repository state from memory.
- Reporting clock times without reading the clock.
- Reading an operator sentence as narrowing scope when it retires an input. "CSVs are
  out of scope" meant the CSV input is retired; the command was the thing to rebuild.
- Describing a merge method before asking the tool that chooses it. The CTO said
  "merge commits"; `stack_safe_merge.py` selected squash.

## 6. Acceptance test for the amendments

A campaign of the same shape (one redesign, two unrelated UI workstreams, two
pre-existing operator pull requests) closes with: no lane dispatched before its design
is approved; no statement about open pull requests corrected afterwards; the conflict
with a pre-existing pull request reported before the merge instruction; one merge
instruction; and this folder produced by one command plus the CTO's analysis.
