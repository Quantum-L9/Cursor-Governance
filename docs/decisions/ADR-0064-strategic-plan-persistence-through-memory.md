# ADR-0064: A Strategic Plan revision persists through L9 Memory, and the operator's typed instruction admits it

## Status

Proposed

Campaign `STRATEGIC-PLANNER-ACTIVATION-01`, slice PR-2. The grant form is the founder's
decision of 2026-12-24. The Foundation declarations this decision waits on (F-1, F-2, F-3)
are proposed in Quantum-L9/.github candidate v3.68.0 and are not admitted. Revised on
2026-12-24 after an independent security review: decisions 3 to 7, the threat model and the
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
   the operator instruction its manifest cites resolves in that run and the graph's digest
   binds the reassembled content under a declared rule. The instruction resolves in one of
   two ways:
   - the reader supplies the operator's event from the cited session's record. It must be
     one operator-typed message, not synthetic and not machine-originated, whose whole text
     is exactly the admission line for the manifest's plan, candidate digest and graph
     digest;
   - the manifest cites no event and a live local instruction record for that subject
     exists on the reading machine.

   A manifest whose citation does not resolve is a claim. It is listed under
   `unverified_claims`, and it is never the head, never a base and never a reason for
   ambiguity. When manifests exist and none verifies, the status is `ADMISSION_UNVERIFIED`
   with its own non-zero exit, carrying the claimed revision and the session and event to
   fetch.

4. **The current revision is found without `supersedes`, and without trusting keys.** The
   head is the one verified manifest that no verified manifest names as its predecessor.
   Two verified heads are `PLAN_HEAD_AMBIGUOUS`. Each manifest references its predecessor's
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
   `revoke strategic plan admission <candidate_digest>` withdraws it. A prompt that contains
   the line among other text records nothing. The host prompt hook records the line as its
   own receipt kind in the existing operator-instruction store
   (`ops/autonomy/operator_merge_instruction.py`).

7. **`admit` verifies, then prints arguments. It never writes.** It emits the parts, the
   `memory.phase_lock` arguments and the `memory.write_governed` arguments only when all of
   these hold:
   - the session is the host session, taken from the host's environment;
   - the candidate and its proposed graph pass the structural checks, and both digests are
     verified under a declared rule;
   - `strategic_authority_ref` resolves under the bound rule (decision 8);
   - planner mode is ACTIVE in this workspace and session;
   - the predecessor is the verified head of the raw Memory bundle, judged by the reader in
     the same run, with no claim left unchecked; or the candidate is an initial-revision
     candidate and absence is proven;
   - a live local instruction record names exactly this subject, and the line is, alone, a
     human turn of the host's own transcript for this session, found by the host's
     convention and not by a path the record names;
   - on a hosted session, the operator's event from the session's own record is supplied
     and is that line. The manifest then cites the session and the event.

   Otherwise it refuses with every reason. Off a hosted session the emission is stamped
   `evidence: local_receipt_only`.

8. **`strategic_authority_ref` must resolve, and today it cannot.** The bound graph schema
   lists `strategic_authority_ref_must_resolve_before_authoritative_plan_revision_mutation`.
   The bound authority model declares what Strategic Authority is and names nothing a ref
   resolves to. `admit` therefore refuses with `STRATEGIC_AUTHORITY_REF_UNRESOLVED`. The
   code looks for `strategic_authority.strategic_authority_ref_resolves_to` in the authority
   model. That key is a provisional name chosen here so the refusal has something exact to
   wait for. It is not a Foundation id and is not in candidate v3.68.0. Foundation must
   declare how a ref resolves; the constant then takes whatever name Foundation admits.

9. **A tripwire that does not depend on the merge switch.** `ops/autonomy/merge_gate.py`
   refuses an agent tool call that runs the recorder or its host adapters, writes or moves
   the instruction store, or writes a host transcript, in every merge-authority mode. It
   runs after merge authority has decided, so no merge verdict changes. It stops the
   ordinary routes. It does not stop an agent that reaches the files another way.

10. **Semantics stay with Quantum-L9/.github.** Every rule is looked up in the projected
    schemas at run time. Where a declaration is missing the code refuses and names it.

## Residual trust assumption

An admission is exactly as trustworthy as the host's server-side record of the session its
manifest cites, together with a reader that fetches the cited event from that record itself;
everything checked on the acting machine can be fabricated by an agent with a shell and is a
tripwire, not proof.

What follows from it:

- **A reader must fetch the event itself.** The host's response carries no session id, so
  an event envelope is only what its fetcher says it asked for. An envelope supplied by the
  session that wrote the manifest proves nothing to anyone else.
- **`admit` proves nothing to a third party.** Its checks are local. A test states the gap:
  an agent that writes the line into the host's own transcript and runs the recorder passes
  the local check. On a hosted session `admit` still refuses without the event, and a reader
  still refuses a manifest whose cited event is not the operator's.
- **A `local_receipt_only` admission rests on local evidence alone.** It can be verified
  only on the admitting machine while the receipt is live (eight hours). Against T2 it is
  not proof. A consumer that needs authority must require an admission that cites an event.
- **An acting agent can lie to itself.** It can hand `admit` an envelope that says a newer
  claim's event does not exist. The result is a second head, which every honest reader that
  checks both reports as `PLAN_HEAD_AMBIGUOUS`.
- **Denial of service remains.** Any manifest-tagged record under the key blocks a first
  admission, because the listing is no longer empty. An unchecked claim blocks the next
  admission until its event is fetched. Both are named in the output. Removing a record
  needs a Memory maintainer.
- **Planner mode ACTIVE is not operator evidence.** `planner_mode.py on` can be run by an
  agent. It is a precondition here, never the grant.

## What stays fail-closed, and what opens it

| Seam | Today | Opens when |
|---|---|---|
| Digest binding of a graph, candidate or episode | `UNVERIFIED`; `admit` refuses with `DIGEST_RULE_UNDECLARED`; the reader reports `GRAPH_DIGEST_UNBOUND` and never `VERIFIED` | The bound projection lists the F-2 rules in `semantic_rules` (`graph_digest_is_semantic_digest_of_this_document_without_its_graph_digest_field`, and the candidate and episode forms) |
| Resolution of `strategic_authority_ref` | `STRATEGIC_AUTHORITY_REF_UNRESOLVED` | Foundation declares what a ref resolves to (not yet proposed; decision 8) |
| A first revision | `INITIALIZATION_UNDECLARED` | The bound projection declares F-1: `revision_rules.absent_revision` and the four `candidate_rules` for an initial-revision candidate |
| At most one initial revision | two verified heads are `PLAN_HEAD_AMBIGUOUS` | F-1 `plan_lineage_admits_at_most_one_initial_revision` makes it `REJECTED` by name |
| Current Meta View of an episode | not in this slice | F-3; the episode assembler belongs to PR-3 |
| The retrieval key | `RETRIEVAL_KEY_UNDECLARED` | PR-1 declares `plan_access.retrieval_key` in the mode contract |
| A hosted admission | `INSTRUCTION_EVENT_REQUIRED` | The session fetches the operator's event and passes it |
| Any admission at all | `NO_OPERATOR_INSTRUCTION` | The operator types the instruction for that subject |

The rule ids are constants in `ops/autonomy/strategic_plan.py`. They must equal the ids
Foundation admits. If Foundation admits different ids, the constants change and nothing
else does.

## Consequences

- A fresh session can recover the current revision from Memory with one keyed read, one
  event fetch per manifest it needs to trust, and one local verification.
- Parts are immutable and shared: an unchanged node is one record across revisions.
- A governed write takes a phase lock on the whole `quantum-l9` namespace. Any concurrent
  write invalidates it, so the manifest write may need a retry. Inferred from the Memory
  source; not measured.
- The same instruction cannot admit twice: after the write the reader shows the new head,
  and the candidate's predecessor is no longer current. The receipt is not consumed.
- The merge gate now also refuses, in the shipped `disabled` mode, a shell command that
  names the recorder module from inline code. `strict` already did.
- An artifact must be in Memory's normal form before its digests are computed. The builder
  refuses anything else and never repairs it.

## Options Considered

- **One record per revision.** Rejected: the graph is over Memory's 64,000-character limit.
- **`supersedes` to mark the current revision.** Rejected: it needs MAINTAIN, which no
  agent-reachable door holds. Using the operator CLI as a model path is forbidden.
- **Trusting the local receipt as the admission.** Rejected after review: the receipt, its
  store and the transcript are local files.
- **Relying on the merge gate to guard the recorder.** Rejected after review: the switch
  ships `disabled`, and a gate on tool calls is not proof.
- **A GitHub comment or review as the grant.** Not chosen. The founder's decision ties the
  grant to the operator's typed record in the acting session.
- **A standing grant file or a grant in the mode contract.** Rejected by the same decision:
  the mode contract grants nothing.
- **A second store for the Plan (a file in the repository, State).** Rejected. The Plan's
  source is Memory. State is read-only for the Planner, and Memory complements State and
  never mirrors it.
- **Consuming the receipt at `admit`.** Rejected: `admit` writes nothing.

## Residual gaps

- No live witness. The Memory connector was unreachable, so no `dry_run` write and no keyed
  read was run: live qualification is NOT RUN. The event envelope was built from the
  repository's recorded `get_event` shape, not from a live fetch.
- Nothing fetches the cited event automatically. A session calls its host tool and writes
  the envelope.
- Cursor has no hosted session record, so a Cursor admission is `local_receipt_only`, and
  Cursor file edits do not pass the tripwire's file-tool check.
- `INVARIANTS.md` has no entry for the plan-admission receipt kind. The decision-acceptance
  kind has one (`INV-DECISION-ACCEPT-01`).
