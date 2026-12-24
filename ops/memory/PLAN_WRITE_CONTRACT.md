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
| Test | `tests/ops/memory/test_plan_write.py`: every emitted content is judged by the bound `l9-graphite-memory` normaliser |

## The key

Every record is found by one key, declared in `governance/planner-mode/MODE.yaml` under
`plan_access.retrieval_key` and read at run time:

- namespace `quantum-l9` and `repository` (`provenance.repository`, `owner/name`);
- one record-kind tag, below;
- exactly one `agent:<id>` tag, the derived author (`ops/memory/agent_identity.py`).

A contract without a key is `RETRIEVAL_KEY_UNDECLARED`. Nothing is defaulted.

## The records

The `content` of a record is the canonical JSON string of one object: sorted keys, compact
separators, UTF-8 kept.

| Record | Tag | Tool | Class | Idempotency key |
|---|---|---|---|---|
| Part `l9.strategic-plan-part/v1` | `strategic-plan-part` | `memory.write_agent` | `meta` | `strategic-plan-part:<hex of the part's digest>` |
| Manifest `l9.strategic-plan-revision-manifest/v1` | `strategic-plan-revision` | `memory.phase_lock`, then `memory.write_governed` | `decision` | `strategic-plan:<plan_ref>:<revision_ref>` |
| Planning episode `l9.strategic-planning-episode/v1` | `strategic-planning-episode` | `memory.write_agent` | `episodic` | `strategic-planning-episode:<hex of its digest>` |
| Revision candidate `l9.strategic-plan-revision-candidate/v1` | `strategic-plan-revision-candidate` | `memory.write_agent` | `meta` | `strategic-plan-revision-candidate:<hex of its digest>` |
| Outcome evidence `l9.strategic-outcome-evidence/v1` | `strategic-outcome-evidence` | `memory.write_agent` | `observation` | `strategic-outcome-evidence:<hex of its digest>` |

- **Part.** `{schema, plan_ref, node, relations}`: one graph node and the relations whose
  `source_ref` is that node, sorted by `ref`. One residual part with `node: null` holds the
  relations whose source is not a node of the revision.
- **Manifest.** `{schema, plan_ref, revision_ref, predecessor_revision_ref, graph_digest,
  header, parts, admission}`. `header` is every graph field except `nodes` and `relations`.
  `parts` lists `{node_ref, digest}` sorted by `node_ref`, the residual part last.
  `admission` is `{candidate_ref, candidate_digest, proposed_graph_digest,
  operator_instruction: {host, session_id, record_ref, recorded_at}}`. `references` names the
  predecessor manifest's record when the revision has one.
- **Outcome evidence.** `{schema, plan_ref, revision_ref, evidence}`, where `evidence` is one
  item of the planner evidence interface (`ref`, `digest`, `source`, `subject_refs`, `rung`,
  `claim_status`, `statement`). Quantum-L9/.github projects no outcome-evidence schema, so
  this shape is a Cursor-Governance operating record, not Foundation semantics.
- **Reassembly.** graph = `header` + nodes from the parts, sorted by `ref` + the union of
  their relations, sorted by `ref`.

## What is governed and what is ordinary

- The **manifest** is the only governed write. It is the record that makes a revision
  current, so it takes the phase lock and is emitted for an admission only by
  `strategic_plan.py admit`.
- **Parts, episodes, candidates and outcome evidence** are ordinary agent writes. A part is
  inert until an admitted manifest names its digest. A stored candidate is still a candidate.
- `supersedes` is never sent. It needs a MAINTAIN grant that no agent door can hold. The
  current revision is the one admitted manifest that no admitted manifest names as its
  predecessor.

## What Memory write permission does not confer

Memory write permission is never Strategic Authority.

- Any principal that may write the namespace can store a record with these tags. That does
  not make it a Plan revision.
- A manifest becomes the Plan only through the operator's own typed instruction for the
  exact subject (plan ref, candidate digest, proposed-graph digest) in a session where
  planner mode is ACTIVE. `strategic_plan.py admit` verifies that instruction and only then
  prints the manifest arguments.
- A manifest whose admission block is incomplete is ignored by the reader. A complete block
  reads as `RECORDED`: it cites an instruction and does not prove it.
- The phase lock governs memory-write consistency only. It is not repository-write
  authority.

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

## How a reader verifies

`strategic_plan.py retrieve-verify --bundle FILE` takes the records a session read with the
key and returns one `l9.strategic-plan-retrieval/v1` document.

1. Each record's `original_digest` must equal the sha256 of its `content`.
2. A manifest is selected by its tag and its key, and its key must equal its own content's
   `plan_ref` and `revision_ref`.
3. The head is the one admitted manifest that no admitted manifest names as predecessor.
   Two heads are `PLAN_HEAD_AMBIGUOUS`.
4. The lineage is walked to the first revision; each manifest must reference its
   predecessor's record.
5. Every part the head names must be present with that exact digest. A missing or altered
   part is `REJECTED` and named.
6. The reassembled graph must pass `strategic_plan.py check`.

`PROVEN_ABSENT` needs an empty **and complete** listing. A failed, denied or unavailable
read is reported as that, never as absence.

## Boundaries

- The builder constructs no memory client and sits in front of no tool call
  (CANONICAL_LAW §8.6). `MemoryService` still decides identity, grants, admission and
  quarantine. A refused write is the verdict; it is never rerouted through `memory.ingest`
  or the operator CLI.
- State is cited by `state_ref` locator. A State payload is never copied into a record.
