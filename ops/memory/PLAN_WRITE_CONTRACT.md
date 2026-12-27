# Strategic Plan memory write contract — `l9.strategic-plan-write.v1`

A Strategic Plan revision lives in L9 Memory and nowhere else. One revision graph is larger
than one Memory record may be (64,000 characters), so a revision is stored as one small
**manifest** record plus content-addressed **part** records. `ops/memory/plan_write.py` builds
the exact arguments of the Memory tools for those records. It does no memory I/O and calls no
tool. Decision record: `docs/decisions/ADR-0064-strategic-plan-persistence-through-memory.md`.

| | |
|---|---|
| Schema | [`schemas/l9.strategic-plan-write.v1.schema.json`](schemas/l9.strategic-plan-write.v1.schema.json) |
| Builder | `ops/memory/plan_write.py` (`python -m ops.memory.plan_write`) |
| Reader | `ops/autonomy/strategic_plan.py retrieve-verify` |
| Admission | `ops/autonomy/strategic_plan.py admit` |
| Tests | `tests/ops/memory/test_plan_write.py`, `tests/ops/autonomy/test_strategic_plan_retrieve.py`, `tests/ops/autonomy/test_strategic_plan_admit.py` |

## What this contract is not

The builder and the schema say what the arguments look like. Neither is a control.

- Anyone can call the builder with any admission block, and any principal with a write grant
  on the namespace can store the result. **Memory write permission is never Strategic
  Authority.**
- Conforming to this contract proves nothing about admission. What a stored manifest is
  gets decided when it is **read** (below).
- The builder's command line prints no admission manifest. `manifest --draft` prints a dry
  run stamped `DRAFT_NOT_AN_ADMISSION`, whose admission block is `{"draft": ...}` and which a
  reader treats as inert. The arguments of an admission come from `strategic_plan.py admit`.

## The key

Every record is found by one key, declared in `governance/planner-mode/MODE.yaml` under
`plan_access.retrieval_key` and read at run time:

- `namespace` (`quantum-l9`) and `repository` (`provenance.repository`, `owner/name`);
- `tag`, the manifest tag, and optionally `tags`, a map of record kind to tag
  (`revision_manifest`, `revision_part`, `planning_episode`, `revision_candidate`,
  `outcome_evidence`, `admission_revocation`). A tag that differs from the record model
  below is refused.
- **`tags.admission_revocation` must be declared before anything reads as verified.** Until
  the contract names it, readers are not told to read revocations, so no revocation record
  is built (`REVOCATION_TAG_UNDECLARED`) and no admission is `VERIFIED`.
- Each record also carries exactly one `agent:<id>` tag, the derived author
  (`ops/memory/agent_identity.py`). It is not part of the key: a reader does not filter by
  author.

A contract without a key is `RETRIEVAL_KEY_UNDECLARED`. Nothing is defaulted.

## The records

The `content` of a record is the canonical JSON string of one object: sorted keys, compact
separators, UTF-8 kept.

| Record | Tag | Tool | Class | Idempotency key |
|---|---|---|---|---|
| Part `l9.strategic-plan-part/v1` | `strategic-plan-part` | `memory.write_agent` | `meta` | `strategic-plan-part:<hex of the part's digest>` |
| Manifest `l9.strategic-plan-revision-manifest/v1` | `strategic-plan-revision` | `memory.phase_lock`, then `memory.write_governed` | `decision` | `strategic-plan:<hex of the digest of [plan_ref, revision_ref]>` |
| Planning episode `l9.strategic-planning-episode/v1` | `strategic-planning-episode` | `memory.write_agent` | `episodic` | `strategic-planning-episode:<hex of its digest>` |
| Revision candidate `l9.strategic-plan-revision-candidate/v1` | `strategic-plan-revision-candidate` | `memory.write_agent` | `meta` | `strategic-plan-revision-candidate:<hex of its digest>` |
| Outcome evidence `l9.strategic-outcome-evidence/v1` | `strategic-outcome-evidence` | `memory.write_agent` | `observation` | `strategic-outcome-evidence:<hex of its digest>` |
| Admission revocation `l9.strategic-plan-admission-revocation/v1` | `strategic-plan-admission-revocation` | `memory.write_agent` | `constraint` | `strategic-plan-admission-revocation:<hex of its digest>` |

- **Part.** `{schema, plan_ref, node, relations}`: one graph node and the relations whose
  `source_ref` is that node, sorted by `ref`. One residual part with `node: null` holds the
  relations whose source is not a node of the revision.
- **Manifest.** `{schema, plan_ref, revision_ref, predecessor_revision_ref, graph_digest,
  header, parts, admission}`. `header` is every graph field except `nodes` and `relations`.
  `parts` lists `{node_ref, digest}` sorted by `node_ref`, the residual part last.
  `references` names the predecessor manifest's record when the revision has one.
- **Admission block.** `{candidate_ref, candidate_digest, proposed_graph_digest,
  operator_instruction}`, where `operator_instruction` is exactly
  `{host, session_id, event_ref, recorded_at, instruction_digest}`:
  - `session_id` and `event_ref` name the operator's event in the hosted session's own
    record. `event_ref` is `null` for an admission made on a host with no such record
    (evidence `local_receipt_only`); `session_id` is then the local host session.
  - `instruction_digest` is the sha256 of the exact typed line.
- **Admission revocation.** `{schema, candidate_digest, operator_instruction: {host,
  session_id, event_ref, instruction_digest}}`: the candidate whose admission is withdrawn
  and the citation of the operator's typed revoke line in a hosted session's record. It is
  evidence a reader checks, not authority: storing it withdraws nothing by itself. Its class
  is `constraint` because Memory never archives that class, and an archived revocation
  would make a withdrawn admission read as admitted again.
- **Outcome evidence.** `{schema, plan_ref, revision_ref, evidence}`, where `evidence` is one
  item of the planner evidence interface (`ref`, `digest`, `source`, `subject_refs`, `rung`,
  `claim_status`, `statement`). Quantum-L9/.github projects no outcome-evidence schema, so
  this shape is a Cursor-Governance operating record, not Foundation semantics.
- **Reassembly.** graph = `header` + nodes from the parts, sorted by `ref` + the union of
  their relations, sorted by `ref`.

`supersedes` is never sent. It needs a MAINTAIN grant that no agent door can hold.

## Idempotency keys are a convenience, never an identity

A key is guessable and first-writer-wins: Memory answers `DUPLICATE` for a key that exists
(`services/memory_service.py:856-870`) and stores nothing. So:

- **Readers ignore keys.** A part is the record tagged a part whose content has the digest
  the manifest names. A manifest is a record tagged a manifest whose content is one.
- **Keys do not collide by construction.** The manifest key is a digest of the pair
  `[plan_ref, revision_ref]`, so `a:b` + `c` and `a` + `b:c` differ.
- **On `DUPLICATE`, compare.** If the existing record's `original_digest` equals the sha256
  of the content you sent, the record is already there. If it differs, another record holds
  your key: re-emit with a salt (`plan_write parts --key-salt SALT`, `strategic_plan.py admit
  --key-salt SALT`). The key becomes `<key>:<salt>`, the content and every digest stay the
  same, and the reader finds the record.
- **Copies are harmless.** Records that stand for the same revision are one item with the
  union of their references, whatever their record ids or timestamps; the others are
  reported as `DUPLICATE_MANIFEST`. A reference to a junk record neither satisfies nor
  breaks the lineage.
- **Junk is survivable when a correct record exists.** The reader reports the other record
  under `warnings` as `SQUATTED_OR_JUNK_RECORD` and carries on.

## The typed instruction

The grant is the operator's own typed instruction for one exact subject. The whole prompt,
after trimming outer whitespace, must be exactly one line:

```text
admit strategic plan <plan_ref> candidate sha256:<64 hex> graph sha256:<64 hex>
revoke strategic plan admission sha256:<64 hex>
```

Lowercase words, single spaces, nothing before or after. A prompt that contains the line
among other text records nothing.

## How a reader decides: `retrieve-verify`

```text
strategic_plan.py retrieve-verify --bundle FILE [--plan-ref REF]
```

`FILE` is `l9.strategic-plan-memory-read/v1`: `{schema, query, outcome, complete, records}`,
the records a session read with the key, exactly as `memory_list` returned them. A read that holds records must have read the
manifest, part and revocation tags (`RetrievalKey.read_query()`). The result is one
`l9.strategic-plan-retrieval/v1` document. It always carries `authority_effect: "none"`.

**Before running it, call `get_event` in the same session** for every event the bundle's
manifests and revocations cite. The reader takes operator events from the host transcript of
its own session: the recorded tool call names the session and the event, and the host's
recorded answer is the event. It accepts no event file. A session with no host transcript (a
subagent, Cursor) reads no event.

A manifest is the Plan only when **all** of these hold in this run:

1. **Its cited operator instruction resolves.**
   - A manifest that cites an event (`event_ref` set): the recorded `get_event` call for
     that session and event returned one operator-typed message (typed, no machine origin,
     not a tool result, not synthetic, one text block, with the operator client evidence)
     whose whole text is exactly the admission line for the manifest's plan, candidate
     digest and graph digest, and whose digest is the cited `instruction_digest`.
   - A manifest that cites no event: a live local instruction record for that subject and
     session exists on this machine. A local receipt never verifies a manifest that cites
     an event.
2. **No verified revocation names its candidate digest.** A revocation record is verified
   the same way, against the exact revoke line. Verified: `ADMISSION_REVOKED`. Event read
   and not that line: a warning, no effect. Event not read: the admission stays unverified
   until it is read. A verified revocation counts whatever the status of its record.
3. **The bound projection's rules allow it**: digest coverage (F-2), resolution of
   `strategic_authority_ref`, initialization for a first revision (F-1), a key that declares
   the revocation tag. They pass on the projection bound since Foundation v3.64.0.
4. **Its graph digest binds the reassembled content.**
5. **No manifest that may be newer was left unchecked.**

| Status | Exit | Meaning |
|---|---|---|
| `VERIFIED` | 0 | All five hold. `revision` is the graph. |
| `HEAD_UNCERTAIN` | 6 | 1 to 4 hold for a head, and a claim outside its ancestry was not checked. `revision` is the verified head and may be stale. Fetch the events `reasons` names and read again. |
| `ADMISSION_UNVERIFIED` | 5 | Manifests exist and none verified. `revision` shows what is claimed; `unverified_claims` names the session and event to fetch. Not the Plan. |
| `ADMISSION_REVOKED` | 7 | A revocation whose operator event was read and matches withdrew the admission, and nothing verified stands beneath it. `revision` shows the withdrawn claim. Not the Plan. A withdrawn head with a verified revision beneath it falls back to that revision and says so: `VERIFIED`, with `withdrawn` and a `HEAD_ADMISSION_WITHDRAWN` warning. An unread or unverifiable revocation never gives either. |
| `PROVEN_ABSENT` | 4 | An EMPTY and complete listing read with exactly the key. |
| `REJECTED` | 1 | No verified head is usable: a head with a resolved admission has a missing part or is not a valid Plan graph, the lineage is broken, or only junk is stored. |
| `PLAN_HEAD_AMBIGUOUS` | 1 | Two verified heads, or verified manifests of two plans and no `--plan-ref`. |
| `RETRIEVAL_FAILED`, `PERMISSION_DENIED`, `SERVICE_UNAVAILABLE` | 3 | The read did not answer the question. Never absence. |

Fields other lanes read:

- `unverified_claims`: one entry per manifest that is not verified:
  `{revision_ref, predecessor_revision_ref, record_id, session_id, event_ref, evidence,
  checked, reason, in_lineage}`. `checked` says its citation was looked up and failed. A
  claim is never the head, never a base, and never makes the lineage ambiguous.
- `revocations`: one entry per revocation record: `{candidate_digest, record_id,
  session_id, event_ref, status, reason}`, `status` being `VERIFIED`, `UNVERIFIED` or
  `UNCHECKED`.
- `withdrawn`: one entry per candidate digest the operator withdrew, for manifests stored
  over the reported head or, with `ADMISSION_REVOKED`, with nothing beneath:
  `{revision_ref, predecessor_revision_ref, record_id, candidate_digest, admission,
  revocation_record_id, session_id, event_ref}`. `admission` is `VERIFIED` when the
  manifest's own admit event was read, else `UNVERIFIED_IN_THIS_RUN`; each entry has one
  `HEAD_ADMISSION_WITHDRAWN` warning.
- `head_currency`: `NO_UNCHECKED_CLAIMS` or `UNCHECKED_CLAIMS`. Ancestry is judged by record
  and content: a claim that reuses an ancestor's `revision_ref` with other content is not an
  ancestor.
- `lineage`: each step is `VERIFIED`, `UNVERIFIED_IN_THIS_RUN` or `ADMISSION_REVOKED`.
- `warnings`: `SQUATTED_OR_JUNK_RECORD`, `DUPLICATE_MANIFEST`, `REVOCATION_UNVERIFIED`,
  `HEAD_ADMISSION_WITHDRAWN`, `REVOKED_ANCESTOR`, `ANCESTOR_NOT_REASSEMBLED`.

Which revision is the head: the verified, non-withdrawn manifest with no verified,
non-withdrawn descendant, where descent runs through every admitted manifest, withdrawn or
not. Revoking an ancestor does not withdraw its descendants, because each admission is
withdrawn only by its own revoke line; the head then carries a `REVOKED_ANCESTOR` warning.
Two such heads are `PLAN_HEAD_AMBIGUOUS`.

Junk and damage are told apart:

- A manifest that contradicts itself is **junk**: malformed, its header against its own
  fields, or content that, fully reassembled, does not have the graph digest its admission
  names. It is named under `warnings` and ignored, whether or not its event was read.
- A manifest with a resolved admission and a **missing part** may be the real head, damaged.
  It makes the read `REJECTED` unless it is an ancestor of the head or repeats a good
  manifest's subject. The operator clears it by revoking that candidate.

### What `PROVEN_ABSENT` says

`PROVEN_ABSENT` is returned only when the listing is `EMPTY`, `complete`, and its `query` is
exactly `{namespace, repository, tags: [<the manifest tag>]}`. Any other query is
`RETRIEVAL_FAILED` (`QUERY_KEY_MISMATCH`). The document states what was proven:

| Called | `plan_ref` | `absence_scope` |
|---|---|---|
| with `--plan-ref X` | `X` | `plan_lineage` |
| without | `null` | `retrieval_key` |

It always carries the exact `query` proven empty and `authority_effect: "none"`. A listing
that holds only unverified manifests is `ADMISSION_UNVERIFIED`, with them under
`unverified_claims`. It is never `PROVEN_ABSENT`.

## How an admission is emitted: `admit`

```text
strategic_plan.py admit --file CANDIDATE.json --proposed-graph REVISION.json
    --predecessor-bundle FILE --workspace DIR [--session-id ID] [--key-salt SALT]
```

`admit` prints `parts`, `phase_lock` and `write_governed` only when every condition in
ADR-0064 holds, and writes nothing. Points a caller must know:

- The session is the host session. `--session-id` may only repeat it.
- The predecessor is judged from the raw Memory bundle with the reader above, and must be
  the `VERIFIED` head. `HEAD_UNCERTAIN` is not. After a withdrawal the verified revision
  beneath the withdrawn one is that head again. A verdict file is not accepted.
- A candidate that a revocation in the bundle names is refused (`ADMISSION_REVOKED`, or
  `REVOCATION_UNCHECKED` until its event is read). A withdrawn candidate is never admitted
  again.
- On a hosted session (`CLAUDE_CODE_REMOTE=true`) the session must have called `get_event`
  for its own operator event, the typed line (`INSTRUCTION_EVENT_REQUIRED` otherwise). The
  manifest cites it. Elsewhere the emission is stamped `evidence: local_receipt_only`.
- On a projection older than Foundation v3.64.0 it refuses: `DIGEST_RULE_UNDECLARED` and
  `STRATEGIC_AUTHORITY_REF_UNRESOLVED`.

## How an admission is withdrawn

1. The operator types exactly `revoke strategic plan admission sha256:<candidate digest>`.
2. The session finds that event's id (`list_events`) and builds the record:
   `python -m ops.memory.plan_write revocation --file REVOCATION.json`, where the file is
   `{schema, candidate_digest, operator_instruction: {host, session_id, event_ref,
   instruction_digest}}`.
3. It writes the printed arguments with `memory.write_agent`.

Readers that read the cited event then treat every manifest of that candidate as
`ADMISSION_REVOKED`.

## Normal form: submitted content is what Memory stores

Memory normalises content before it stores it, and reports `original_digest` over the
stored text. A builder therefore accepts an artifact only in normal form:

- every string and key equals its `normalise_text` (NFKC, CR to LF, zero-width characters
  removed, runs of spaces and tabs collapsed, line ends stripped, blank-line runs collapsed);
- a graph's `nodes` and `relations` are sorted by `ref`;
- the content is at most 64,000 characters;
- Memory would not redact it (an email address, a phone number, a credential shape) and
  would not quarantine it (an injection marker).

An artifact that is not in normal form is refused, never repaired: it carries declared
digests, so it is normalised before those digests are computed.
`python -m ops.memory.plan_write normalise --file ARTIFACT.json` is the explicit step.

A bare 9- or 10-digit number would be stored redacted and the record quarantined. The
builder declares every such token in `numeric_declarations` as `identifier`, or `epoch` when
the caller says so.

## Residual trust

Every check on the acting machine is a tripwire, not proof: the recorder, the instruction
store, the host transcript, the gate that refuses agent routes to them, and `admit`. An
agent with a shell can fabricate all of them. What it cannot write is the host's server-side
record of a session. ADR-0064 states the assumptions in full; in short:

- A reader checks that the cited event is the operator's typed line. It does not check which
  session it is in. Any session the reader's account can read counts.
- The bundle and its `complete` flag are what the assembling session says it read. A record
  it left out cannot be detected here.
- An admission with `evidence: local_receipt_only` rests on local evidence alone. It can be
  verified only on the admitting machine while the receipt is live (eight hours).
- Anyone with write permission can deny service: any manifest-tagged record, junk included,
  makes the first read `REJECTED NO_ADMITTED_MANIFEST` instead of `PROVEN_ABSENT` and so
  blocks a **first** admission until a Memory maintainer removes it; a claim makes reads `HEAD_UNCERTAIN` until its event is fetched; a revocation
  record leaves an admission unverified until its event is fetched. Each is named in the
  output, never silent.

## Boundaries

- The builder constructs no memory client and sits in front of no tool call
  (CANONICAL_LAW §8.6). `MemoryService` still decides identity, grants, admission and
  quarantine. A refused write is the verdict; it is never rerouted through `memory.ingest`
  or the operator CLI.
- The phase lock governs memory-write consistency only. It is not repository-write
  authority.
- State is cited by `state_ref` locator. A State payload is never copied into a record.
