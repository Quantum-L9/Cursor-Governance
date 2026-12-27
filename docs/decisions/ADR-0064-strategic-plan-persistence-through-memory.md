# ADR-0064: A Strategic Plan revision persists through L9 Memory, and the operator's typed instruction admits it

## Status

Proposed

Campaign `STRATEGIC-PLANNER-ACTIVATION-01`, slice PR-2. The grant form is the founder's
decision of 2026-12-24. The Foundation declarations this decision waits on (F-1, F-2, F-3)
were admitted in Quantum-L9/.github v3.64.0 on 2026-12-26 and take effect here when the
committed `strategic_planning_context` bundle is regenerated from it. Revised twice on
2026-12-24 after independent security reviews: decisions 3 to 9, the threat model and the
residual trust section replace the first draft's.

## Date

2026-12-24

## Context

The Strategic Planner mode had no code that stored or retrieved a Strategic Plan.

- `ops/autonomy/strategic_plan.py admit` refused every input, because no grant source was
  declared.
- `governance/planner-mode/MODE.yaml` named Memory as the Plan's source and declared no
  retrieval key.
- No authoritative Plan is known to exist. Whether one is stored in Memory is UNKNOWN: the
  Memory connector did not connect in the campaign's session.

Facts about L9 Memory that shape the design (l9-graphiti-memory 3.4.10,
`src/l9_graphite_memory`):

- One record holds at most 64,000 characters (`contracts/requests.py:71`,
  `admission/policy.py:51`). The 35-target graph alone is about 71,000.
- A write that names `supersedes` needs a MAINTAIN grant
  (`services/memory_service.py:259-262`, `485-520`). No agent door can hold one: the OAuth
  grant model has no such field (`authz/oauth.py`, `OAuthSubjectGrant`), and
  `maintain_namespaces` on a signed agent is a configuration error
  (`authz/signed_assertion.py:73`).
- Memory normalises and redacts content before it stores it, and `original_digest` is the
  sha256 of the stored content (`admission/normalization.py:199-257`,
  `services/memory_service.py:664`).
- An undeclared bare 9- or 10-digit number quarantines the record
  (`admission/normalization.py:149`, `admission/engine.py:141-152`).
- A write whose idempotency key exists is answered `DUPLICATE` and stores nothing
  (`services/memory_service.py:856-870`).
- Any principal with a write grant on the namespace can write any record. Memory has no
  Plan Keeper principal and no Strategic Authority check.

Facts about the host that shape the design:

- The operator-instruction recorder is a host prompt hook. Its store is a local file and a
  session's local transcript is a local file. An agent with a shell can write both.
- `ops/config/merge-authority.json` ships `disabled`. In that mode the merge gate returns
  before its self-issuance checks, so it did not guard the recorder or the store.
- A hosted Claude Code session has a server-side record of its events that the agent
  cannot write and any session of the account can read (`get_event`, `list_events`).
  `ops/autonomy/session_role.py:756-791` already judges such an event as operator-typed.
  The observed response carries no session id and no synthetic flag
  (`tests/ops/autonomy/launch_record_fixture.py:41-58`).

## Threat model

- **T1: another principal with Memory write permission.** It must not be able to make any
  reader report its manifest as the Plan. It can deny service: squat keys, add junk, add
  claims. Denial of service must be detected and named, and survivable wherever a correct
  record exists.
- **T2: the acting agent itself, with shell access.** Local gates are tripwires, not proof.
  The durable evidence that can be checked independently of the acting process is the
  operator's typed event in the hosted session's server-side record, which an admitted
  manifest must cite.

## Decision

1. **Record model: one manifest and content-addressed parts.** A revision is one governed
   manifest record (`l9.strategic-plan-revision-manifest/v1`) and one part record per graph
   node (`l9.strategic-plan-part/v1`), each part carrying that node's outgoing relations. A
   residual part holds relations whose source is not a node of the revision. The manifest
   names every part by digest. Planning episodes, revision candidates and outcome evidence
   are ordinary agent writes. `ops/memory/plan_write.py` builds the tool arguments and does
   no I/O. Contract: `ops/memory/PLAN_WRITE_CONTRACT.md`.

2. **One retrieval key.** Namespace `quantum-l9`, the repository as `provenance.repository`,
   and the record-kind tags. The key is declared in `governance/planner-mode/MODE.yaml`
   under `plan_access.retrieval_key` and read at run time. A contract without it is
   `RETRIEVAL_KEY_UNDECLARED`; nothing is defaulted.

3. **Memory write permission is never Strategic Authority, so the Plan is decided when it
   is read.** `strategic_plan.py retrieve-verify` reports a revision as `VERIFIED` only when
   all of these hold in that run:
   - **The operator instruction its manifest cites resolves.** A manifest that cites an
     event resolves only by that event: one operator-typed message, not synthetic and not
     machine-originated, of one text block, whose whole text is exactly the admission line
     for the manifest's plan, candidate digest and graph digest. A manifest that cites no
     event resolves only by a live local instruction record for that subject on the reading
     machine.
   - **No verified revocation withdraws it** (decision 6).
   - **The bound projection's rules let a reader call it admitted.** The reader evaluates
     the rules `admit` evaluates, because anyone can store a manifest `admit` refused:
     digest coverage (F-2), the resolution of `strategic_authority_ref` (decision 8),
     initialization for a first revision (F-1), and a retrieval key that declares the
     revocation tag.
   - **The graph digest binds the reassembled content.**
   - **No manifest that may be newer was left unchecked.** With a verified head and a claim
     outside its ancestry whose event was not read, the status is `HEAD_UNCERTAIN`, with its
     own non-zero exit. It carries the verified revision, which may be stale.

   The event is read from the reading session's own host transcript: the recorded
   `get_event` call names the session and the event, and the host's recorded answer is the
   event (`session_role._transcript_tool_calls`, the mechanism that binds a CTO commission).
   No event file is accepted.

   A manifest whose citation does not resolve is a claim. It is listed under
   `unverified_claims`, and it is never the head, never a base and never a reason for
   ambiguity. When manifests exist and none verifies, the status is `ADMISSION_UNVERIFIED`
   with its own non-zero exit, carrying the claimed revision and the session and event to
   fetch. A manifest that contradicts itself (malformed, its header against its own fields,
   or content that does not have the graph digest its admission names) is junk: it is named
   under `warnings` and ignored, whether or not its event was read.

4. **The current revision is found without `supersedes`, and without trusting keys.** The
   head is the verified, non-withdrawn manifest with no verified, non-withdrawn descendant,
   where descent runs through every admitted manifest, withdrawn or not. Revoking an
   ancestor does not withdraw its descendants: each admission is withdrawn only by its own
   revoke line. Two such heads are `PLAN_HEAD_AMBIGUOUS`. Each manifest references its predecessor's
   record, and the lineage is walked to the first revision. Parts and manifests are selected
   by tag and by the recomputed digest of their content; the idempotency key is ignored.
   Keys are collision-free and can be salted, so a squatted key is survived by a re-emit. A
   junk record is a named warning when a correct record exists.

5. **Absence is proven only by the exact question.** `PROVEN_ABSENT` needs an `EMPTY`,
   `complete` listing whose query is exactly the key with the manifest tag. The document
   carries that query and an `absence_scope` (`plan_lineage` when a plan is named, else
   `retrieval_key`). A listing that holds only claims is `ADMISSION_UNVERIFIED`.

6. **The grant is the operator's own typed instruction for the exact subject.** The
   founder's decision, in their words: "Like architect and cto". The implementer's reading,
   which the founder approved in the campaign plan, is this:
   - the mode contract grants nothing;
   - authority is the operator's own typed record in the session that acts;
   - admitting one revision needs the operator's typed instruction naming the exact subject
     (plan ref, candidate digest, proposed-graph digest), in a session where planner mode is
     ACTIVE.

   The whole prompt must be exactly
   `admit strategic plan <plan_ref> candidate <candidate_digest> graph <proposed_graph_digest>`.
   A prompt that contains the line among other text records nothing. The host prompt hook
   records the line as its own receipt kind in the existing operator-instruction store
   (`ops/autonomy/operator_merge_instruction.py`).

   The operator withdraws an admission by typing exactly
   `revoke strategic plan admission <candidate_digest>`. What that does:
   - **At the acting host.** The hook records a withdrawal receipt. From then on `admit`
     refuses that candidate there (`INSTRUCTION_REVOKED`), and a local receipt no longer
     verifies a manifest that cites no event. The receipt lives in one account's store for
     eight hours.
   - **At a reader.** The typed line alone changes nothing a reader can see. A session
     writes a revocation record to Memory
     (`l9.strategic-plan-admission-revocation/v1`, built by `plan_write revocation`) that
     cites the operator's revoke event. A reader that reads that event and finds exactly the
     revoke line for that candidate digest treats every manifest of that candidate as
     `ADMISSION_REVOKED`: never verified, never a head, never a base. A revocation record
     whose event was read and is not that line withdraws nothing. One whose event was not
     read leaves the admission unverified until it is read. A verified revocation is
     honoured whatever the status of its record: archiving it re-admits nothing.
   - **What the read then says.** A revocation withdraws one admission. A withdrawn head
     falls back to the verified revision beneath it and says so: the status is `VERIFIED`
     for that revision, with a `withdrawn` list and a `HEAD_ADMISSION_WITHDRAWN` warning.
     `ADMISSION_REVOKED` (exit 7) means nothing verified stands, and `revision` then shows
     the withdrawn claim. Only a manifest whose own admission verified is reported
     withdrawn, and only an operator-typed revoke event verifies, so a writer can cause
     neither the fallback nor the status. An unread claim beside a withdrawn head still
     makes the read `HEAD_UNCERTAIN`.
   - **It is permanent for that candidate.** The server's event carries no time the reader
     can trust, so a withdrawn candidate digest is never admitted again. A new candidate is
     a new digest.
   - **Until the mode contract declares the revocation tag** (`tags.admission_revocation`)
     no revocation record is built and no admission reads as verified.

7. **`admit` verifies, then prints arguments. It never writes.** It emits the parts, the
   `memory.phase_lock` arguments and the `memory.write_governed` arguments only when all of
   these hold:
   - the session is the host session, taken from the host's environment;
   - the candidate and its proposed graph pass the structural checks, and both digests are
     verified under a declared rule;
   - `strategic_authority_ref` resolves under the bound rule (decision 8);
   - planner mode is ACTIVE in this workspace and session;
   - the predecessor is the `VERIFIED` head of the raw Memory bundle, judged by the reader
     in the same run; or the candidate is an initial-revision candidate and absence is
     proven;
   - no revocation in that bundle names the candidate;
   - a live local instruction record names exactly this subject, and the line is, alone, a
     human turn of the host's own transcript for this session, found by the host's
     convention and not by a path the record names;
   - on a hosted session, the host transcript records a `get_event` call for this session's
     own operator event, and that event is the line. The manifest then cites the session
     and the event.

   Otherwise it refuses with every reason. Off a hosted session the emission is stamped
   `evidence: local_receipt_only`.

8. **`strategic_authority_ref` must resolve, and only to the authority itself.** The graph
   schema lists `strategic_authority_ref_must_resolve_before_authoritative_plan_revision_mutation`.
   `Quantum-L9/.github` v3.64.0 declares what a ref resolves to: `l9.authority/strategic`,
   under `authority_model.yaml#strategic_authority.strategic_authority_ref_resolves_to`.
   `admit` requires that declaration and requires the candidate and the proposed graph to name
   exactly that value; two documents agreeing on another value are refused
   (`STRATEGIC_AUTHORITY_REF_UNRESOLVED`). The reader holds the stored graph to the same rule.
   A ref cannot name the operator's instruction, because the digests that instruction names
   already cover the ref. A resolved ref proves no grant: decision 6 still decides. Until the
   committed bundle is regenerated from v3.64.0, both refuse.

9. **A tripwire that does not depend on the merge switch.** In every merge-authority mode
   `ops/autonomy/merge_gate.py` refuses an agent tool call that runs the recorder or its
   host adapters, or that names the instruction store or a host transcript in a file-tool
   write or in any shell command other than a plain read. It runs after merge authority has
   decided, so no merge verdict changes. It stops the ordinary routes. It does not stop an
   agent that reaches the files another way: a script file that imports the recorder, a
   path built from variables, a write through a symlink.

10. **Semantics stay with Quantum-L9/.github.** Every rule is looked up in the projected
    schemas at run time. Where a declaration is missing the code refuses and names it.

## Residual trust assumption

An admission is as trustworthy as four things together: the host's server-side record of
the session its manifest cites; a reader that fetches the cited events itself; a Memory read
that returned every record under the key; and the founder being the only person who types
in the sessions the reader's account can read. Everything checked on the acting machine can
be fabricated by an agent with a shell and is a tripwire, not proof.

The four assumptions, one by one:

1. **Which session counts.** A reader checks that the cited event is operator-typed and is
   exactly the line. It does not check which session the event is in. Any session the
   reader's account can read qualifies. There is no allowlist of sessions, no check of who
   owns the session, and no check that planner mode was active in it. Every session here
   runs under the founder's account, so "operator-typed in a readable session" means "typed
   by the founder, somewhere, at some time". A line the founder typed in an unrelated
   session, or long ago, admits that exact subject for every reader until the founder
   revokes that candidate. If another person ever types in a session of that account, their
   line counts the same.
2. **The read is asserted.** The read bundle and its `complete` flag are what the assembling
   session says Memory returned. This code cannot detect a record that was left out. A
   bundle without the newest manifest verifies the older head. A bundle without a
   revocation verifies a withdrawn admission. `HEAD_UNCERTAIN` and the revocation checks
   cover only records that are in the bundle.
3. **The acting host's identity comes from its environment.** `CURSOR_SESSION_ID`,
   `CLAUDE_CODE_SESSION_ID`, `CLAUDE_SESSION_ID`, `CURSOR_CONVERSATION_ID` and
   `CLAUDE_CODE_REMOTE_SESSION_ID`, in that order, choose the host session. The transcript
   root is the account's home from the password database, not `HOME`. That file is still
   writable by any agent running as the account. `CLAUDE_CODE_REMOTE` decides whether the session is hosted, and so
   whether the operator's event is required; `CLAUDE_CODE_REMOTE_SESSION_ID` names the
   session whose event it must be. An agent can set every one of them. They are T2
   tripwires only. The operator events a reader uses are read from the host transcript,
   which is also a local file. None of this helps T1: an admission made without an event
   cites none, and only the admitting machine can verify it.
4. **A Memory writer can still deny service.**
   - Any manifest-tagged record leaves the listing non-empty, junk included. A record
     tagged a manifest that is not one makes the read `REJECTED NO_ADMITTED_MANIFEST`
     instead of `PROVEN_ABSENT`, and an initial candidate is then refused
     `PREDECESSOR_NOT_CURRENT` until a Memory maintainer removes the record. A claim or a
     withdrawn first revision blocks a first admission the same way. This is deliberate:
     reading junk as absence would let a writer hide a Plan.
   - A claim outside the head's ancestry makes every read `HEAD_UNCERTAIN` until the reader
     fetches the event it cites. One fetch settles one claim. A writer can add many.
   - A revocation record that cites an unread event leaves that admission unverified until
     the reader fetches it. One fetch settles it.
   - A manifest with a missing part that cites a genuine admit event, for a revision that
     never landed, makes every read that fetched that event `REJECTED` until the operator
     revokes that candidate. It cannot be told from the real head with a lost part, and
     ignoring it would report a stale Plan as verified.
   - Once a revision is admitted, junk, squatted keys, copies and self-contradicting
     manifests cost a warning and nothing else, a copy that references a junk record
     included. Before the first admission, junk is the denial in the first bullet.

What else follows:

- **`admit` proves nothing to a third party.** Its checks are local. A test states the gap:
  an agent that writes the line into the host's own transcript and runs the recorder passes
  the local check. On a hosted session `admit` still refuses without the event, and a reader
  still refuses a manifest whose cited event is not the operator's.
- **A `local_receipt_only` admission rests on local evidence alone.** It can be verified
  only on the admitting machine while the receipt is live (eight hours). Against T2 it is
  not proof. A consumer that needs authority must require an admission that cites an event.
- **An acting agent can lie to itself.** It can write a transcript entry that says a newer
  claim's event does not exist. The result is a second head, which every honest reader that
  checks both reports as `PLAN_HEAD_AMBIGUOUS`.
- **One host transcript, or none.** The host convention names one file per session
  (`session_role.host_transcript`). A second `<session>.jsonl` under the transcript root
  makes it name none. Then no receipt is corroborated and no event is read: `admit` refuses
  and reads stay unverified. It fails closed, and any local process can cause it.
- **Planner mode ACTIVE is not operator evidence.** `planner_mode.py on` can be run by an
  agent. It is a precondition here, never the grant.

## What stays fail-closed, and what opens it

| Seam | Today | Opens when |
|---|---|---|
| Digest binding of a graph, candidate or episode | `UNVERIFIED`; `admit` refuses with `DIGEST_RULE_UNDECLARED`; the reader reports `GRAPH_DIGEST_UNBOUND` and never `VERIFIED` | The bound projection lists the F-2 rules in `semantic_rules` (`graph_digest_is_semantic_digest_of_this_document_without_its_graph_digest_field`, and the candidate and episode forms) |
| Resolution of `strategic_authority_ref` | `STRATEGIC_AUTHORITY_REF_UNRESOLVED` | The committed bundle is regenerated from `Quantum-L9/.github` v3.64.0, which declares `l9.authority/strategic` (decision 8) |
| A first revision | `INITIALIZATION_UNDECLARED` | The bound projection declares F-1: `revision_rules.absent_revision` and the four `candidate_rules` for an initial-revision candidate |
| At most one initial revision | two verified heads are `PLAN_HEAD_AMBIGUOUS` | F-1 `plan_lineage_admits_at_most_one_initial_revision` makes it `REJECTED` by name |
| Current Meta View of an episode | not in this slice | F-3; the episode assembler belongs to PR-3 |
| The retrieval key | declared in `governance/planner-mode/MODE.yaml` (1.3.0, #2341) | Open. A contract without it still gives `RETRIEVAL_KEY_UNDECLARED` |
| A hosted admission | `INSTRUCTION_EVENT_REQUIRED` | The session calls `get_event` for the operator's typed line, so its host transcript records the call |
| Revocation, and so every `VERIFIED` | declared in `governance/planner-mode/MODE.yaml` (1.4.0, this change) | Open. A contract without `plan_access.retrieval_key.tags.admission_revocation` still gives `REVOCATION_TAG_UNDECLARED` |
| Any admission at all | `NO_OPERATOR_INSTRUCTION` | The operator types the instruction for that subject |

The rule ids are constants in `ops/autonomy/strategic_plan.py`. They must equal the ids
Foundation admits. If Foundation admits different ids, the constants change and nothing
else does.

## Consequences

- A fresh session can recover the current revision from Memory with one keyed read, one
  `get_event` call per manifest and revocation it needs to judge, and one local
  verification.
- The reader's statuses and exit codes: `VERIFIED` 0, `REJECTED` and `PLAN_HEAD_AMBIGUOUS`
  1, `RETRIEVAL_FAILED`, `PERMISSION_DENIED` and `SERVICE_UNAVAILABLE` 3, `PROVEN_ABSENT`
  4, `ADMISSION_UNVERIFIED` 5, `HEAD_UNCERTAIN` 6, `ADMISSION_REVOKED` 7. An unreadable
  projection is 2.
- Parts are immutable and shared: an unchanged node is one record across revisions.
- A governed write takes a phase lock on the whole `quantum-l9` namespace. Any concurrent
  write invalidates it, so the manifest write may need a retry. Inferred from the Memory
  source; not measured.
- The same instruction cannot admit twice: after the write the reader shows the new head,
  and the candidate's predecessor is no longer current. The receipt is not consumed.
- The merge gate now also refuses, in the shipped `disabled` mode, what `strict` already
  refused: the recorder and its adapters, inline interpreter code that names the recorder,
  and any command naming the instruction store or a host transcript that is not a plain
  read. A plain read is `cat`, `less`, `more`, `head`, `tail`, `jq`, `ls`, `stat`, `wc`,
  `test`, `grep`, `rg`, `diff`, `file` or `git`, with no redirection. So `sha256sum`, `cp`
  to another place and an interpreter read of those files are refused too. The 17 commands
  of the merge suites whose verdict changed are listed in
  `tests/ops/autonomy/test_instruction_record_tripwire.py` (`DISABLED_VERDICT_CHANGES`).
- A withdrawn candidate is never admitted again. A withdrawn first revision reads
  `ADMISSION_REVOKED` with no verified revision beneath it and no proven absence, so a new
  first revision
  needs a Memory maintainer to remove the withdrawn records.
- Copies of a manifest are harmless. Records that stand for the same revision are one
  item with the union of their references, whatever their record ids or timestamps; the
  others are `DUPLICATE_MANIFEST` warnings, and a reference to a junk record neither
  satisfies nor breaks the lineage. Ancestry and descent are judged by record and content,
  so a claim that reuses an ancestor's `revision_ref` with other content still makes the
  head uncertain until its event is read.
- A withdrawal is reported once per candidate digest, whether or not the withdrawn
  manifest's own admit event was read (`withdrawn`, `HEAD_ADMISSION_WITHDRAWN`).
- An artifact must be in Memory's normal form before its digests are computed. The builder
  refuses anything else and never repairs it.

## Options Considered

The chosen option is the one in Decision: a governed manifest with content-addressed parts in
Memory, admitted on the operator's typed line. The alternatives, each considered and not taken:

1. **One record per revision.** Rejected: the graph is over Memory's 64,000-character limit.
2. **`supersedes` to mark the current revision.** Rejected: it needs MAINTAIN, which no
   agent-reachable door holds. Using the operator CLI as a model path is forbidden.
3. **Trusting the local receipt as the admission.** Rejected after review: the receipt, its
   store and the transcript are local files.
4. **Relying on the merge gate to guard the recorder.** Rejected after review: the switch
   ships `disabled`, and a gate on tool calls is not proof.
5. **An event envelope file handed to the reader.** Rejected after the second review: the
   host's answer carries no session id, so the file asserted it. The recorded tool call
   names the session instead.
6. **Ignoring every manifest that does not reassemble.** Rejected: a missing part may be the
   real head, damaged, and the read would report a stale Plan as verified.
7. **A GitHub comment or review as the grant.** Not chosen. The founder's decision ties the
   grant to the operator's typed record in the acting session.
8. **A standing grant file or a grant in the mode contract.** Rejected by the same decision:
   the mode contract grants nothing.
9. **A second store for the Plan (a file in the repository, State).** Rejected. The Plan's
   source is Memory. State is read-only for the Planner, and Memory complements State and
   never mirrors it.
10. **Consuming the receipt at `admit`.** Rejected: `admit` writes nothing.

## Residual gaps

- No live witness. The Memory connector was unreachable, so no `dry_run` write and no keyed
  read was run: live qualification is NOT RUN. The recorded `get_event` call and its
  answer were built in tests from the repository's recorded shapes, not from a live fetch.
- Nothing fetches a cited event automatically. A session calls `get_event` itself before it
  reads or admits.
- Events are read from the main session's host transcript. A subagent's tool calls are
  recorded elsewhere, so a subagent cannot verify an admission that cites an event.
- Cursor has no hosted session record and no such transcript, so a Cursor admission is
  `local_receipt_only`, a Cursor reader verifies no event-cited admission, and Cursor file
  edits do not pass the tripwire's file-tool check.
- `INVARIANTS.md` has no entry for the plan-admission receipt kind. The decision-acceptance
  kind has one (`INV-DECISION-ACCEPT-01`).
