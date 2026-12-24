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
  `outcome_evidence`). A tag that differs from the record model below is refused.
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
strategic_plan.py retrieve-verify --bundle FILE [--plan-ref REF] [--admission-event FILE ...]
```

`FILE` is `l9.strategic-plan-memory-read/v1`: `{schema, query, outcome, complete, records}`,
the records a session read with the key. The result is one `l9.strategic-plan-retrieval/v1`
document. It always carries `authority_effect: "none"`.

A manifest is the Plan only when **both** hold in this run:

1. **Its cited operator instruction resolves.** Either
   - `--admission-event FILE` supplies the event the manifest cites, as
     `{"schema": "l9.operator-instruction-event/v1", "session_id", "event_uuid", "event":
     <the host's get_event result>}`. The event must be one operator-typed message (typed,
     no machine origin, not a tool result, not synthetic, with the operator client
     evidence), its whole text must be exactly the admission line for the manifest's plan,
     candidate digest and graph digest, and `session_id`, `event_uuid` and the line's digest
     must equal the manifest's citation; or
   - the manifest cites no event and a live local instruction record for that subject and
     session exists on this machine.
2. **Its graph digest binds the reassembled content** under the rule the bound projection
   declares. On the projection bound today no such rule is declared, so nothing reads as
   `VERIFIED` (`GRAPH_DIGEST_UNBOUND`).

A reader fetches the cited event **itself**, from the session the manifest names. The host's
response carries no session id, so an envelope is only what its fetcher says it asked for.
An envelope handed over by whoever wrote the manifest proves nothing.

| Status | Exit | Meaning |
|---|---|---|
| `VERIFIED` | 0 | The head's instruction resolved and its digest binds its content. `revision` is the graph. |
| `ADMISSION_UNVERIFIED` | 5 | Manifests exist and none verified. `revision` shows what is claimed; `unverified_claims` names the session and event to fetch. Not the Plan. |
| `PROVEN_ABSENT` | 4 | An EMPTY and complete listing read with exactly the key. |
| `REJECTED` | 1 | The verified head does not reassemble, its lineage is broken, it is not a valid Plan graph, or only junk is stored. |
| `PLAN_HEAD_AMBIGUOUS` | 1 | Two verified heads, or verified manifests of two plans and no `--plan-ref`. |
| `RETRIEVAL_FAILED`, `PERMISSION_DENIED`, `SERVICE_UNAVAILABLE` | 3 | The read did not answer the question. Never absence. |

Fields other lanes read:

- `unverified_claims`: one entry per manifest whose citation did not resolve:
  `{revision_ref, predecessor_revision_ref, record_id, session_id, event_ref, evidence,
  checked, reason, in_lineage}`. A claim is never the head, never a base, and never makes
  the lineage ambiguous.
- `head_currency`: `NO_UNCHECKED_CLAIMS`, or `UNCHECKED_CLAIMS` when a claim outside the
  head's ancestry was not checked in this run. Such a claim may be a genuine newer revision
  whose event this run was not given. `admit` requires `NO_UNCHECKED_CLAIMS`.
- `lineage`: each step is `VERIFIED` or `UNVERIFIED_IN_THIS_RUN`.
- `warnings`: `SQUATTED_OR_JUNK_RECORD`, `DUPLICATE_MANIFEST`.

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
    --predecessor-bundle FILE [--predecessor-admission-event FILE ...]
    [--instruction-event FILE] --workspace DIR [--session-id ID] [--key-salt SALT]
```

`admit` prints `parts`, `phase_lock` and `write_governed` only when every condition in
ADR-0064 holds, and writes nothing. Points a caller must know:

- The session is the host session. `--session-id` may only repeat it.
- The predecessor is judged from the raw Memory bundle with the reader above. A verdict
  file is not accepted.
- On a hosted session (`CLAUDE_CODE_REMOTE=true`) the operator's event is required
  (`INSTRUCTION_EVENT_REQUIRED`), and the manifest cites it. Elsewhere the emission is
  stamped `evidence: local_receipt_only`.
- On the projection bound today it refuses: `DIGEST_RULE_UNDECLARED` and
  `STRATEGIC_AUTHORITY_REF_UNRESOLVED`.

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
record of a session. ADR-0064 states the assumption in full; in short:

- An admission that cites an event is as trustworthy as the host's record of that session
  and the reader's own fetch of that event.
- An admission with `evidence: local_receipt_only` rests on local evidence alone. It can be
  verified only on the admitting machine while the receipt is live (eight hours).
- Anyone with write permission can deny service: a manifest-tagged record blocks a **first**
  admission, because the listing is no longer empty. It is reported, never silent, and a
  Memory maintainer must remove it.

## Boundaries

- The builder constructs no memory client and sits in front of no tool call
  (CANONICAL_LAW §8.6). `MemoryService` still decides identity, grants, admission and
  quarantine. A refused write is the verdict; it is never rerouted through `memory.ingest`
  or the operator CLI.
- The phase lock governs memory-write consistency only. It is not repository-write
  authority.
- State is cited by `state_ref` locator. A State payload is never copied into a record.
