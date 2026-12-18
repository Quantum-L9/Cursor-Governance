# Auditor → builder test-patch transfer (AUD-XFER procedure)

Lane spec: [`lanes/AUD-XFER.md`](lanes/AUD-XFER.md). Helper:
[`ops/autonomy/audit_patch.py`](../../../ops/autonomy/audit_patch.py). Tests:
[`tests/ops/autonomy/test_audit_patch.py`](../../../tests/ops/autonomy/test_audit_patch.py).

No model retypes a patch. The auditor prints one framed line, the builder reads that exact
tool result with the host's cross-session event read, and a deterministic verifier stages the
original bytes for `git am`. The enforcement is unchanged:
`coding_agent_binding_gate.auditor_patch_route_decision` still judges the builder's
`git am`, and `first_publication_gate` still judges the push.

## Procedure

**Auditor** (registered in the campaign's committed `cto-grants.json` `auditors` field):

1. Commit the failing test on top of the audited head, touching test paths only, with the
   trailer from `session_role.py trailer` (`L9-Session-Role: auditor` and exactly one
   `Claude-Session`).
2. In the Bash tool, run:
   `python3 ops/autonomy/audit_patch.py export --campaign <id> --finding <FINDING> --lane-pr <owner>/<name>#<n> --audited-head <sha> --commit HEAD`
   It prints one line, `L9-AUDIT-PATCH/1 <base64>`. Print nothing else in that call.
3. Report the event: `CTO-STATUS: patch <FINDING> <lane-pr> <audited-head> event <uuid of that tool-result event>`.
   The CTO (or the auditor's own `list_events`) supplies the uuid. The uuid only locates the
   event: provenance comes from the read, not from this line.

**Builder** (the lane PR's builder, a swarm child of the same CTO):

1. Call `mcp__claude-code-remote__get_event` with `session_id` = the registered auditor
   session and `event_uuid` = the reported uuid. The host records the call and its full
   result in the builder's own transcript.
2. Run `python3 ops/autonomy/audit_patch.py receive --auditor-session <session> --event-uuid <uuid> --lane-pr <owner>/<name>#<n>`.
   It exits 4 with `{"admitted": false, "reason": …}`, or prints the receipt path and
   `git am .l9/audit-patch/<FINDING>-<sha12>.mbox`.
3. Run that `git am` line as its own Bash call, unedited. Then commit nothing over the
   auditor's test, and publish through `PR_REMEDIATE=1 make pr` as usual.

## What `receive` checks

| Check | Source of truth |
|---|---|
| auditor session | the `get_event` tool **input** the host recorded in the builder's transcript, never the payload |
| registration | `registered_auditors` at the remote's verified main (`cto-grants.json` `auditors`), for the builder's CTO |
| one read, one event, one frame | the transcript holds exactly one such read; the response is one event (host untrusted envelope unwrapped, #2192); the frame sits in one of that session's own `tool_result` blocks, with no `inbound_origin` |
| bytes | sha256 of the decoded patch equals the bound `patch_sha256`; the staged mbox is those bytes |
| lane and freshness | frame repo/PR equal `--lane-pr`; builder `HEAD` and the PR's live head (REST) equal `audited_head` |
| commit | mbox `From <sha>` is `source_commit`; `verify_auditor_commit` (trailer, one session, registered author, test paths only); the trailer session is the read session |
| replay / duplicate | `.l9/audit-patch/ledger.json` (event uuid, patch sha256); source commit not an ancestor and no commit on `HEAD` with the same `git patch-id --stable` |

The receipt records `host_attestation: HOST_ATTESTATION_UNAVAILABLE`. The host transcript is
the same evidence `session_role` already reads; it is not host attestation (#1623, CA-Q7).

## Census (spec part A)

| # | Mechanism | Evidence (2026-12-17) | Selected |
|---|---|---|---|
| 1 | Host cross-session event read | `list_events` and `get_event` on AUD2 (session_0144YsS1rKDF5qZaaU76qtjx) from this builder session returned AUD2's tool results, including event `7b9fe9fe-e383-4b86-93ef-abaae7ec35d1` with the MEM-G6/RECON-1/MC-A273 format-patch output, inside `<other-session nonce=… untrusted="true">`. The host records the call input (session id, event uuid) and the full result (`toolUseResult`) in the reader's own transcript | **yes** |
| 2 | CTO forwards original bytes | the CTO has no tool that moves bytes without a model emitting them (`send_message` content is model-written); this is tonight's manual relay | no |
| 3 | Authorized immutable artifact storage | the Artifact store is per-user and its reads are summarised for non-owners; not a byte channel between sessions under the role gates | no |
| 4 | Machine-readable PR comment | the auditor brief permits verdict comments, but a comment's author is the shared GitHub identity, not the auditor session: provenance does not hold | no |
| 5 | New service | deferred, not built | no |

Why a frame and not raw `format-patch` output: in the live event above the host trimmed the
patch's trailing newline and appended `Shell cwd was reset to …` to stdout, so the original
bytes are not recoverable from raw output. That is why tonight's patches had to be rebuilt by
hand against a sha256. Base64 inside one line survives both.

## Live demonstration (spec part E)

Run from this builder session (AUD-XFER) against the real host:

- `get_event(session_0144YsS1rKDF5qZaaU76qtjx, 7b9fe9fe-…)` returned the wrapped event.
- `audit_patch.py receive --auditor-session session_0144YsS1rKDF5qZaaU76qtjx --event-uuid 7b9fe9fe-e383-4b86-93ef-abaae7ec35d1 --lane-pr Quantum-L9/Cursor-Governance#2128`
  resolved AUD2 as registered at verified main, found the read in this session's own
  transcript, unwrapped the real envelope, parsed one event, and refused with
  `the event carries 0 L9-AUDIT-PATCH/1 frames, not one`. That refusal is correct: the event
  predates the exporter.

Not demonstrated: a full export → receive → `git am` across two live sessions. That needs a
registered auditor to run `export`, and a coding agent may not message another session. The
host capability is present; the missing step is a CTO directing its auditor to run step 2.

## Law conflict (spec part D): reported, not resolved here

Four sources disagree on how an auditor's failing test reaches a lane PR:

| Source | Says |
|---|---|
| `skills/l9-pr-audit/SKILL.md:170-174` | auditor publishes its OWN stacked PR; never pushes to the producer branch |
| `ops/autonomy/first_publication_gate.py:2053-2107` (`contribution_admission`, AUD-SUCC-RETIRE) | auditor push to the producer branch DENIED; own stacked PR admitted (never merge-ready) |
| `governance/cto-mode/MODE.yaml:740` and `:758` (ONE PR PER LANE, AUDIT) | auditor commits tests to the lane PR branch, never to a PR of its own |
| `docs/campaigns/cg-drain-12-16/briefs/AUD2.md:23`, `:32`, `:47` | commit onto the PR's branch; no PRs of your own |

`coding_agent_binding_gate.py:3900-3912` (`auditor_patch_route_decision`) admits a builder's
`git am` of a verified auditor commit. That builder-applied route is the only one that satisfies
the gate, the no-auditor-PR briefs and one PR per lane at once. The proposed minimal amendment
is in the PR description as a CTO-QUESTION. No law file changes in this lane.
