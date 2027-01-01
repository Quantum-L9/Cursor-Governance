# Local capture contract (not admitted L9 semantics)

This file defines the **skill's own audit data**, version `l9.arch-expression.capture-local/v1`. It is not a global L9 schema. Never name it as canonical `.github` authority or as compiler IR.

## Pack layout

The minimum pack has `capture.yaml` and any material semantic candidate artifacts declared in it. When available, include `sources/conversation.jsonl` with one line per original donor message, unmodified fields `id`, `role`, and `content`. The capture file itself is not included in its `artifacts` inventory to avoid recursive hashing. Auxiliary README and evidence reports are not authoritative.

## `capture.yaml` fields

```yaml
schema: l9.arch-expression.capture-local/v1
subject:
  ref: learning-foundry-architecture
  scope: complete_original_discussion
  semantic_owner: unknown
source:
  path: sources/conversation.jsonl
  sha256: "<64 hex>"
  completeness: full_declared  # full_declared|partial|unavailable
  accessibility: bundled     # bundled|external_exact|unavailable
  independent_access_ref: "<external exact original donor identity or null>"
canonical:
  repository: Quantum-L9/.github
  revision: "<immutable commit>"  # NEVER a branch alone
  resolution: resolved           # resolved|partial|unresolved
  receipt_ref: "<verified resolver receipt or null>"
  sources:                       # each ledger used, by the digest of its bytes at that revision
    - {ref: semantics/product_kinds.yaml, digest: "<64 hex>"}
message_coverage:
  - message_id: m001
    assessment: material          # material|immaterial|unavailable
    note: "<why>"
    claim_ids: [C001]            # required nonempty on material; quoted evidence must cite this message
claims:
  - id: C001
    semantic_key: scope.data_production_boundary
    statement: The factory generates candidate evidence, not authoritative decisions.
    disposition: converged        # converged|proposed|superseded|rejected|inference|unknown
    material: true
    decision_basis: user_decision  # user_decision|user_acceptance|canonical_binding|assistant_proposal|inference|unresolved
    evidence:
      - message_id: m001
        quote: The factory generates candidate evidence
    semantic_owner: foundry_product_owner
    expression:
      - path: semantics/foundry.yaml
        pointer: /capabilities/0/meaning
    realized_by:                  # software only: what carries out each thing this claim promises
      - what: /boundary/owns/0    # a topology place this claim expresses, or words it says
        operations: [tally.sum]   # interface id, <port_ref>::<operation>, or a contract one of them uses
    superseded_by: null
artifacts:
  - path: semantics/foundry.yaml
    sha256: "<64 hex>"
    authority_class: candidate
    non_semantic_pointers: [] # optional exclusions; each {pointer, reason}; /schema auto-excluded
unknowns: []  # each {id, question, owner, blocking, resolution_needed}
coverage:
  material_claim_ids: [C001]
  reviewed_full_source: false # self-declared coverage review is not proof of original donor boundary
  external_omission_review: not_run # not_run|completed
independent_reconstruction:
  status: not_run                 # not_run|compared|externally_proven
  comparison_ref: null
```

### Optional `realization` block

Read only by `scripts/qualify_compiler_input.py`; the capture validator ignores it.

```yaml
realization:
  intent: software              # software|none; native roots already imply software
  non_executable_claims:        # accepted, but meant for people and not for the compiler
    - {claim_id: C007, reason: "naming rationale only"}
  baseline_changes:             # existing product: each meaning an accepted claim removes or changes
    - {artifact: product-topology.yaml, pointer: /requirements/hard_constraints/2, claim_id: C011}
  deferred_unknowns:            # material unknown an accepted claim explicitly postpones
    - {claim_id: C014, deferred_by: C015}
  gaps:                         # accepted and executable, and still missing something
    - {subject: schedule.yaml, state: unsupported, owner: compiler, reason: "no pass reads schedules"}
  non_executable_architecture:  # true and binding, and nothing should execute it
    - {subject: /boundary/owns/3, reason: "names the owner of a term"}
```

A `subject` is a claim id, a declared source path, or a place in the ProductTopology. `state` is `unproven`, `unbound`, `unsupported` or `unconsumed`; see [compiler-input-qualification.md](compiler-input-qualification.md#from-accepted-intent-to-what-executes-it). A gap removes no obligation: it stays in the report and forbids a claim of full coverage.

In a file the compiler reads, a `non_semantic_pointers` reason must start with a checkable class: `canonical:`, `derived:`, `unknown:`, `baseline:` or `coordinate:`. See [compiler-input-qualification.md](compiler-input-qualification.md). Elsewhere, free-text reasons stay valid.

The YAML example is illustrative; no fictional hash or revision is admissible. For software, `qualify_compiler_input.py requirements` prints the `canonical` block with the revision and digests of the selected compiler, ready to copy. Local capture keys have **no authority** beyond enabling a mechanical evidence audit.

## Original donor boundary and machine check

The source JSONL is a *capture*, not automatically the complete original conversation. `source.completeness=full_declared`, `source.independent_access_ref`, its SHA-256 and `coverage.reviewed_full_source` are claims from the candidate pack. They **cannot authenticate** the original chat's complete beginning/end, provenance, message count, or missing attachments. Before declaring complete, an operator must obtain an independently enumerable/exported original donor (not a summary, search snippet, pack-derived file, or another agent's reconstruction), verify its scope and original source provenance, then supply it from outside the candidate pack.

Run:

```sh
python scripts/validate_expression.py validate PACK --reference-donor /independent/original.jsonl --json
```

The external reference must be supplied at execution by the operator, must exist outside the candidate pack, and must match the declared original byte for byte. `source.independent_access_ref` records provenance only; it is not automatically dereferenced. If absent, the result is at most `PROVISIONAL_CHECKED`; altering only declarations can never promote it. A supplied reference may itself be incomplete; matching it does **not** establish true original-source completeness. Include message order and count and original boundaries in the operator's source-provenance review. If part of the original conversation, attached documents are inaccessible, record the material gap as Unknown and block full coverage.

Material source accounting has two reciprocal mechanical obligations: every material `message_coverage` row has a nonempty `claim_ids` list referencing material claims with exact original quote evidence from that same `message_id`; every material claim has at least one material message backlink. Message coverage order must equal the original donor order. Distinct architectural decisions inside a single source message must each appear as material claims. A message may be immaterial but must explain why; independent review must challenge suspicious classifications. Reviewers, not a deterministic parser, determine materiality.

## Blind omission-review input (optional, external evidence)

Run after an agent reviews the original donor *without seeing the generated pack*:

```sh
python scripts/validate_expression.py validate PACK --reference-donor /independent/original.jsonl --omission-review /independent/blind-review.json --json
```

The separate review JSON uses **local**, not canonical, identifier `l9.arch-expression.omission-review-local/v1`:

```json
{
  "schema": "l9.arch-expression.omission-review-local/v1",
  "source_sha256": "<exact donor SHA-256>",
  "reviewer": "<independent reviewer reference>",
  "message_findings": [
    {"message_id": "m001", "assessment": "material", "semantic_keys": ["scope.data_production_boundary"], "evidence_quote": "The factory generates candidate evidence"}
  ]
}
```

In production the review array must include **every donor message in the original order**, including immaterial messages (`semantic_keys: []`; `evidence_quote: ""`). For every material message, enumerate each independent architectural observation as a semantic key (retain duplicates for multiple observations of the same key) and include one exact original-source quotation. Key names are compared exactly, and a blind reviewer cannot know the names a pack chose. Map them in two steps, and never let the first one see the pack:

1. The reviewer writes a blind inventory in their own words. Keep that file unchanged and record its SHA-256.
2. An adjudicator copies it, replaces each observation's key with the pack key that carries the same meaning, and names both the reviewer and the blind file's SHA-256 in `reviewer`. Observations that one claim covers become that claim's key once, because repetitions are counted. An observation no claim carries keeps its own key, and a pack key the reviewer never observed is not added, so both gaps stay visible. For the second kind, ask the reviewer to read that message again, still without the pack. Give the mapped copy to `--omission-review`.

This audit reconciles materiality, key inventories and verbatim quotes, flagging shared omissions when the reviewer notices what both candidate packs skipped. It does not prove the reviewer truly worked blind, that a semantic key captured all meanings, or that the original was complete. Reviewer independence and substantive fidelity require process evidence and human/agent judgment outside the script.

## Artifact placement

- Place only material, converged domain semantics in candidate domain-owned files; optional future designs belong in a separate *candidate* architectural decision file or unresolved record.
- Express a domain's evaluation criteria in that domain's scope, not in the Foundry's global meaning. Runtime parameters and model selection remain implementation/experiment config unless an exact governing law binds them.
- Do not generate a fake `product-topology.yaml` for a conceptual investigation; if intended ProductKind is Unknown, preserve that unknown. Selecting `kind: node` or `kind: dependency` in a ProductTopology requires a material converged claim with `semantic_key: product.kind.selection`, valid user/canonical decision evidence, and an exact `/product/kind` expression pointer. This local syntax check is not proof the applicable ProductKind obligations are satisfied.
- Include exact upstream references, version identities and actual digest if verifiable. Never mix revisions in an authority closure.

## What the mechanical validator proves

`validate_expression.py` checks: all declared message IDs are inventoried, original message quotes are exact substrings, accepted decisions have genuine user-decision or verified canonical evidence, no active expression for rejected/superseded material, referenced files and JSON pointers resolve, hashes match, material claim inventory agrees, unknown items remain explicit, and canonical coordinates are pinned for a qualified result. YAML and JSON output scalar fields must be covered by a claim pointer or explicitly listed as non-semantic with a reviewable reason (the `/schema` discriminator is exempt). References to mapping/list parents alone do not suffice.

The validator **cannot** authenticate original source completeness, discover an omission that even the independent reviewer missed, validate semantic meaning, authenticate GitHub provenance, decide L9 authority, or establish agent independence. Without an operator-supplied external donor, a self-declared full capture receives at most `PROVISIONAL_CHECKED`. With a matching reference and qualifying canonical coordinates, `MECHANICALLY_CHECKED` means structural integrity relative to that reference only. The independent review flag becomes `independent_omission_inventory_reconciled` only when actual separate review content is supplied and checked; it does not become independent-reconstruction proof.

## Donor access

If only conversation UI is accessible and no reproducible full transcript can be captured, record `source.completeness=unavailable` or `partial`, preserve original message references where possible, and return qualified findings. No fabricated `full_declared` snapshot. A redacted donor must disclose the lost coverage or use independently accessible secure exact references. Never publish sensitive transcripts into a public artifact by default.
