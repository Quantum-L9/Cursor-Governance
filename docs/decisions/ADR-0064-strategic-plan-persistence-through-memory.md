# ADR-0064: A Strategic Plan revision persists through L9 Memory, and the operator's typed instruction admits it

## Status

Proposed

Campaign `STRATEGIC-PLANNER-ACTIVATION-01`, slice PR-2. The grant form is the founder's
decision of 2026-12-24. The Foundation declarations this decision waits on (F-1, F-2, F-3)
are proposed in Quantum-L9/.github candidate v3.68.0 and are not admitted.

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
- Any principal with a write grant on the namespace can write any record. Memory has no
  Plan Keeper principal and no Strategic Authority check.

## Decision

1. **Record model: one manifest and content-addressed parts.** A revision is one governed
   manifest record (`l9.strategic-plan-revision-manifest/v1`) and one part record per graph
   node (`l9.strategic-plan-part/v1`), each part carrying that node's outgoing relations. A
   residual part holds relations whose source is not a node of the revision. The manifest
   names every part by digest. Planning episodes, revision candidates and outcome evidence
   are ordinary agent writes. `ops/memory/plan_write.py` builds the tool arguments and does
   no I/O. Contract: `ops/memory/PLAN_WRITE_CONTRACT.md`.

2. **One retrieval key.** Namespace `quantum-l9`, the repository as `provenance.repository`,
   one record-kind tag, and the derived `agent:<id>` tag. The key is declared in
   `governance/planner-mode/MODE.yaml` under `plan_access.retrieval_key` and read at run
   time. A contract without it is `RETRIEVAL_KEY_UNDECLARED`; nothing is defaulted.

3. **The current revision is found without `supersedes`.** The head is the one admitted
   manifest that no admitted manifest names as its predecessor. Two heads are
   `PLAN_HEAD_AMBIGUOUS`. Each manifest references its predecessor's record, and the lineage
   is walked to the first revision. `strategic_plan.py retrieve-verify` does this from the
   records a session read, and proves absence only from an empty and complete listing.

4. **The grant is the operator's own typed instruction for the exact subject.** The
   founder's decision, in their words: "Like architect and cto". The implementer's reading,
   which the founder approved in the campaign plan, is this:
   - the mode contract grants nothing;
   - authority is the operator's own typed record in the session that acts;
   - admitting one revision needs the operator's typed instruction naming the exact subject
     (plan ref, candidate digest, proposed-graph digest), in a session where planner mode is
     ACTIVE.

   The typed line is
   `admit strategic plan <plan_ref> candidate <candidate_digest> graph <proposed_graph_digest>`,
   and `revoke strategic plan admission <candidate_digest>` withdraws it. The host prompt
   hook records it as its own receipt kind in the existing operator-instruction store
   (`ops/autonomy/operator_merge_instruction.py`). It is recorded only from a prompt the
   host delivered, never from pasted or quoted text, a relayed turn or a command expansion,
   and it counts only when a human turn of that session's host transcript carries it. The
   merge gate already denies an agent tool call that writes that store or runs the recorder
   (`ops/autonomy/merge_gate.py`, `PROTECTED_RECORD_FILES`, `RECORDER_SCRIPT`).

5. **`admit` verifies, then prints arguments. It never writes.** It emits the parts, the
   `memory.phase_lock` arguments and the `memory.write_governed` arguments only when all of
   these hold:
   - the candidate and its proposed graph pass the structural checks;
   - both digests are verified under a declared rule;
   - planner mode is ACTIVE in this workspace and session;
   - the predecessor is the head of a verified retrieval, or the candidate is an
     initial-revision candidate and absence is proven;
   - a live operator instruction names exactly this subject.

   Otherwise it refuses with every reason. The admitted manifest cites the instruction: host,
   session, receipt id and time.

6. **Memory write permission is never Strategic Authority.** A manifest without a complete
   admission block is inert. A complete block reads as `RECORDED`, which means it cites an
   instruction. It reads as `VERIFIED` only when the cited receipt resolves in the account's
   store.

7. **Semantics stay with Quantum-L9/.github.** Every rule is looked up in the projected
   schemas at run time. Where a declaration is missing the code refuses and names it.

## What stays fail-closed, and what opens it

| Seam | Today | Opens when |
|---|---|---|
| Digest binding of a graph, candidate or episode | `UNVERIFIED`; `admit` refuses with `DIGEST_RULE_UNDECLARED` | The bound projection lists the F-2 rules in `semantic_rules` (`graph_digest_is_semantic_digest_of_this_document_without_its_graph_digest_field`, and the candidate and episode forms) |
| A first revision | `INITIALIZATION_UNDECLARED` | The bound projection declares F-1: `revision_rules.absent_revision` and the four `candidate_rules` for an initial-revision candidate |
| At most one initial revision | two heads are `PLAN_HEAD_AMBIGUOUS` | F-1 `plan_lineage_admits_at_most_one_initial_revision` makes it `REJECTED` by name |
| Current Meta View of an episode | not in this slice | F-3; the episode assembler belongs to PR-3 |
| The retrieval key | `RETRIEVAL_KEY_UNDECLARED` | PR-1 declares `plan_access.retrieval_key` in the mode contract |
| Any admission at all | `NO_OPERATOR_INSTRUCTION` | The operator types the instruction for that subject |

The rule ids are constants in `ops/autonomy/strategic_plan.py`. They must equal the ids
Foundation admits. If Foundation admits different ids, the constants change and nothing
else does.

## Consequences

- A fresh session can recover the current revision from Memory with one keyed read and one
  local verification.
- Parts are immutable and shared: an unchanged node is one record across revisions.
- A governed write takes a phase lock on the whole `quantum-l9` namespace. Any concurrent
  write invalidates it, so the manifest write may need a retry. Inferred from the Memory
  source; not measured.
- The receipt lives in one account's store and lapses after eight hours. After that, a
  reader in another session sees the admission as `RECORDED`. The durable evidence is the
  manifest's citation and Memory's own `created_by`.
- Anyone with write permission can add a manifest with a well-formed admission block. It
  cannot become the head silently: it either creates a second head, which fails closed, or
  it names the current head as its predecessor and reads as `RECORDED`. A consumer that
  needs authority must require `VERIFIED`.
- An artifact must be in Memory's normal form before its digests are computed. The builder
  refuses anything else and never repairs it.

## Options Considered

- **One record per revision.** Rejected: the graph is over Memory's 64,000-character limit.
- **`supersedes` to mark the current revision.** Rejected: it needs MAINTAIN, which no
  agent-reachable door holds. Using the operator CLI as a model path is forbidden.
- **A GitHub comment or review as the grant.** Not chosen. The founder's decision ties the
  grant to the operator's typed record in the acting session.
- **A standing grant file or a grant in the mode contract.** Rejected by the same decision:
  the mode contract grants nothing.
- **A second store for the Plan (a file in the repository, State).** Rejected. The Plan's
  source is Memory. State is read-only for the Planner, and Memory complements State and
  never mirrors it.
- **Consuming the receipt at `admit`.** Rejected: `admit` writes nothing. A repeat is stopped
  by the predecessor check and by the manifest's idempotency key.

## Residual gaps

- No live witness. The Memory connector was unreachable, so no `dry_run` write and no keyed
  read was run: live qualification is NOT RUN.
- Verifying an admission after the receipt lapses needs the host transcript of the admitting
  session. No reader for that exists.
- On a hosted session the operator-typed event in the session's own record could verify the
  instruction, as CTO commissioning does. That path is not built here.
- `INVARIANTS.md` has no entry for the plan-admission receipt kind. The decision-acceptance
  kind has one (`INV-DECISION-ACCEPT-01`).
