# `ops/memory` — the Cursor memory boundary

Campaign: **Cursor-Governance ↔ l9-graphiti-memory canonical realignment**
(`CURSOR_GOVERNANCE_MEMORY_CONTROL_PLANE_REALIGNMENT_BUILD_PLAN`). Stage
**C12 (complete)**: canonical hydration is the SessionStart authority,
canonical close is the SessionEnd authority, the package-owned
`l9-graphite-memory` server is the only memory MCP server on every surface,
the Claude adapter hooks and the Cursor write gates read canonical evidence
only, no surface holds a provider URL or bearer, the direct provider client is
a tombstone, and the egress scanner enforces. No production path reads or
writes a provider; Graphiti receives records only through canonical projection
(the C5 cutover, plan §41), and no rollback restores a direct write (plan §30).
Law: `CANONICAL_LAW.md` §8.2, `docs/decisions/ADR-0030-memory-control-plane-single-front-door.md`.

## Rule

Every memory byte leaving this repository crosses a public
`l9-graphite-memory` contract before it can become durable or reach a
projection, and every memory byte entering it is retrieved through that same
authority. Cursor-Governance never knows how to call Graphiti.

```
Cursor / Claude lifecycle
        │
        ▼
Cursor session composition           (ops/graphiti/hydration/compile_session_packet.py)
        │
        ▼
canonical_hydrate                    (ops/memory/hydration.py)
        │
        ▼
MemoryControlPlaneClient            (ops/memory/control_plane_client.py)
        │  one `l9-memory <op>` per call; exit code + receipt = verdict
        ▼
l9-memory (bound CLI)                (ops/memory/runtime_binding.py proves which one)
        │
        ▼
MemoryService  →  canonical store  →  outbox  →  optional Graphiti projection
```

## Modules

| Module | Owns | Never |
|---|---|---|
| `runtime_binding.py` | exact package, interpreter, console script, contract signal | PATH-first CLI, sibling checkout discovery, floating refs |
| `control_plane_client.py` | request → command → typed receipt; S-07 failure taxonomy | ranking, dedup, admission, authorization, provider calls |
| `receipts.py` | consumer-side views over canonical receipts (`raw` kept) | a second schema |
| `namespace_context.py` | repository identity, write hint (exactly one), read hints incl. the registry's `shared_read_namespaces`; the sole producer since C2 (the legacy resolver shim was deleted at C11) | any grant or denial |
| `cli.py` | `python -m ops.memory.cli health\|resolve\|search\|write\|hydrate\|conflicts\|readiness` — the operator, GMP and Program Execution front door; every verdict is the canonical receipt printed beside the outcome status | a provider, a credential, a grant |
| `legacy_reconciliation.py` | provider-only history classified A–G and admitted through canonical ingress tagged `legacy_unverified` | reading a provider |
| `session_contracts.py` | `ContinuationCapsuleV2` (`cursor.continuation/v2`), governed-candidate envelope | provider vocabulary |
| `hydration.py` | `canonical_hydrate`: health → hydrate (fan-in requested, narrowed on denial) → tag-selected continuation records → newest valid capsule as evidence, stale when HEAD moved | provider search, gap-filling from a projection, reviving superseded records |
| `session_state.py` | `~/.cursor/l9-memory-session-state/<session>.json`: session id, task signature, namespace request, receipt digests, explicit task satisfactions; `authority: none`; the hydration-only predicate the Cursor write gates read | any claim of memory truth; any lock |
| `mcp_instantiation.py` | `~/.cursor/mcp.json` as a real per-machine file rendered from `environment/mcp/master.mcp.json`; drops the retired `graphiti-memory` key; delegates the memory entry to `l9-memory client cursor install/verify` against the bound runtime | authoring the memory entry |
| `diagnostics.py` | readiness R0 `PACKAGE_BOUND` … R9 `PROJECTION_READY` | "Graphiti is up" == healthy |
| `hook_carrier.py` | the one hook-carrier decision: `hosted` (hook credential binds) / `relay` (cloud, unbound) / `local`; `L9_MEMORY_HOOK_CARRIER` override, unknown refused; `store_of` for supersession | reading or printing a credential value |
| `hosted_hook_transport.py` | the hosted carrier (ADR-0055): client-credentials token for the `l9-memory-hooks` hook principal, one MCP `initialize` + `tools/call` per record to the onboarding `resource.identifier`, verdict `ok` / `refused` / `unavailable`; `drain` for the Stop hook | a host literal, a redirect, a cached token outside the process, a second door after a refusal |
| `relay.py` | the relay outbox: queue, ack (hosted receipt UUID), reject (refusal), status | talking to memory |
| `plan_write.py` | Strategic Plan records as Memory tool ARGUMENTS (`l9.strategic-plan-write.v1`, `PLAN_WRITE_CONTRACT.md`, ADR-0064): content-addressed parts and ordinary episode, candidate, outcome and admission-revocation writes for `memory.write_agent`; the revision manifest for `memory.phase_lock` → `memory.write_governed`; `reassemble` for readers | memory I/O, a memory client, a network call, the admission decision (a stored manifest is the Plan only for a reader that resolves the operator instruction it cites: `ops/autonomy/strategic_plan.py retrieve-verify`), an admission manifest from its command line (`manifest --draft` only), `supersedes` |

## Caller taxonomy (ADR-0033 two lanes; ADR-0030 items 7–9 as amended; CANONICAL_LAW §8.3 / §8.6)

One authority (`MemoryService`), **two lanes** into it. This package is the
**hook lane** and the operator form; the **agent lane** does not pass through
it. Who calls what:

| Lane | Caller | Adapter | Operation(s) | Role |
|---|---|---|---|---|
| agent | Model, mid-session, ordinary durable fact (cold OK); real-time handoff to another agent | `l9-graphite-memory` MCP stdio (or `l9-memory write` from a shell) | `memory.write_agent` | **Ordinary agent write (ADR-0031 / ADR-0033).** Direct and ungated — no SessionStart receipt, no phase, no session close, no PR step, no Cursor-Governance approval. Immediately visible to the next `hydrate` / `search`. Arguments follow `l9.agent_memory_write.v1`, built by the agent with `python -m ops.memory.agent_write` (`AGENT_WRITE_CONTRACT.md`). |
| agent | Model, mid-session, conflict-sensitive durable fact | `l9-graphite-memory` MCP stdio | `memory.phase_lock` → `memory.write_governed` | **Optional high-stakes pair.** Lock + snapshot digest; never required before `write_agent`. |
| agent | Model or PE worker reading on its own behalf | MCP `memory.search` / `memory.hydrate`; `l9-memory search` located via `runtime_binding.resolve_runtime_binding()` (`context_reader.py`) | read | evidence only; never constructs the hook client |
| hook | SessionStart (`cursor-session-start`, `claude-session-start`) | `hydration.py` (`canonical_hydrate(surface=…)`) | `health`, `hydrate` | bounded, read-only envelope |
| hook | sessionEnd (`cursor-session-end`, `claude-session-end`) | `ops/graphiti/hydration/close_session.py` | `ingest_candidate`, `close` (idempotent, exact-request replay), `distill` (redacted excerpt → `l9-memory distill`) | bounded write envelope; `principal.type=hook` |
| hook | Plan prefetch (`plan-prefetch`), PR publish (`pr-publish`), PE/SGD ingest (`pe-sgd-ingest`), post-publish governance handoff (`claude-governance-handoff`, namespace-restricted to `cursor-governance`; see `HANDOFF_CONTRACT.md`) | `cli.py --surface <name>` / `MemoryControlPlaneClient(surface=…)` | read / `write` / `ingest_candidate` per envelope | bounded; refused client-side outside `ops/config/memory-hook-envelopes.json` |
| operator | `/end-session` repair | `ops/graphiti/hydration/pickup_write.py` (`hydration.cli repair-write`) | canonical `write` + close-receipt stamp | deterministic adapter |
| operator | Legacy provider history | `legacy_reconciliation.py` | canonical admission, tag `legacy_unverified` | human-run one-shot |
| operator | Diagnostics | `diagnostics.py`, `runtime_binding.py`, `environment_heal.py` | `readiness`, `health`, `capabilities`; one-shot lock-drift heal | operator / hooks |
| operator | Human operator, GMP Phase 0 | `cli.py` (`python -m ops.memory.cli`, no `--surface`) | `write` (operator form), `conflicts`, `resolve` | operator; `principal.type=operator` |
| — | `control_plane_client.py` `phase_lock` / `verify_phase_lock` | consumer-side view of the memory lock | governed-write precondition only | never repository authority |

Rules that follow from the table:

- **Cursor-Governance never gates the agent lane.** No hook matcher, deny list,
  contract or doctrine may make `memory.write_agent` (or `l9-memory` /
  `python -m ops.memory.cli` from a shell) wait on a receipt, phase, close, PR
  or approval (`memory_gate.py` exempts the memory lane;
  `tests/ops/memory/test_no_agent_lane_interposition.py`).
- **The hook lane is the same pipeline with a narrower envelope**, not an
  alternate one: every automatic caller names its surface; the client refuses
  out-of-envelope operations, record classes, counts and bytes before any
  process is spawned and stamps `principal` on the integration receipt
  (`hook_envelope.py`, `tests/ops/memory/test_hook_envelope.py`). The lane scan in
  `ops/scripts/validate_memory_egress_boundary.py` keeps hook modules off the
  package / console script and agent-lane modules off this client.
- **No memory cognition lives here** (C15): no provider client, model id,
  promotion rule, scorer or distill queue; extraction, admission and promotion
  are `MemoryService`'s (`ops/scripts/validate_legacy_doctrine_residue.py`
  `local-memory-cognition`).

- The memory phase-lock is a **memory-write consistency precondition**. It
  never authorizes a source edit, never serializes git, never replaces
  worktree / branch / publication governance (`rules/96` E7/E8/E10,
  `rules/98`). It is also **not** the SessionStart prefetch receipt
  (`preconditions.session_prefetch`) and never a prerequisite for
  `memory.write_agent` (ADR-0037 INV-AMW-04/06).
- One `memory.write_agent` record is one independently retrievable,
  independently supersedable assertion or closely coupled relationship;
  several independent memories are several sequential writes, not a batch
  (ADR-0037; `tests/ops/memory/test_agent_write_semantics.py`).
- Generic `memory.ingest` and the operator CLI `write` are **not** the model's
  alternative to `write_governed`; routing a model-authored fact through them
  to avoid the lock is a doctrine violation. An unbound MCP server is a
  reported gap (`readiness`), not a reroute.
- Deterministic adapters use purpose-specific operations over the same
  admission path; none of them is a second egress, and none carries a
  provider URL, bearer or raw provider tool.
- Machine form: `environment/agents/adapters/claude-code/memory/memory-enforcement.contract.json`
  `interactive_memory_write` (validated by `validate_memory_enforcement.py`).
  Anti-regression: `ops/scripts/validate_legacy_doctrine_residue.py`.

## Binding (INV-11)

`ops/config/memory-binding.json` states what Cursor expects: distribution,
version, control-plane contract (`memory-control-plane/v1`), required CLI
operations, and the exact memory git SHA this stage was proven against. The
binding is verified at runtime, never assumed:

```bash
make memory-binding                                      # proof shape from plan §7
make memory-readiness                                    # R0..R9; R5 runs the real MCP handshake by default
MEMORY_SKIP_VERIFY_MCP=1 make memory-readiness           # bounded diagnosis: skip R5 only
L9_MEMORY_DEV_CHECKOUT=/path/to/l9-graphite-memory make memory-readiness   # explicit dev opt-in
```

Direct callers use `python -m ops.memory.diagnostics --no-verify-mcp` for the
same bounded R5 opt-out; `--verify-mcp` remains accepted for compatibility.

Interpreter resolution order: explicit argument → `L9_MEMORY_DEV_CHECKOUT`
(`runtime_mode=development_checkout`, reported, never silent) →
`L9_MEMORY_INTERPRETER` → the governance runtime interpreter. A package served
from outside the interpreter's own environment without the opt-in is
**unbound**, as is a wrong version, a wrong contract, a CLI that predates
`capabilities`, or a CLI whose reported version disagrees with the import.

**Production pin status.** The plan binds production to an immutable release
artifact locked in `uv.lock`. `v2.3.0` built and OIDC-authenticated but PyPI
rejected the `constellation` git extra (400). `v2.3.1` was the first index
upload (`publish.yml` run 34172985608, 2026-09-08). That tag stays immutable
history. The bound package in this repository is `l9-graphite-memory==2.6.0`
(`ops/config/memory-binding.json`). The admitted hosted release is `v3.0.0`
(source `d8b33870c33dc4625f177282c5e99c888356efd8`), deployed 2026-11-16; it is
not this lockfile and it is not on PyPI.

**`exact` means the artifact** (audit CG-P1-03). Version, contract version and
"the module lives under the interpreter prefix" are satisfied identically by
every build of a version, so a status reachable from those alone says nothing
about *which* build is installed — which is the whole question a pinned release
binding exists to answer. The status taxonomy is therefore:

| `binding_status` | Meaning |
|---|---|
| `exact` | the installed artifact **is** the audited release, proved by digest |
| `compatible` | version and contract agree; the artifact was not proved |
| `development_checkout` | an explicit dev opt-in; whatever is on disk there |
| `unbound` | refused — wrong version, wrong contract, foreign path, or a digest that *contradicts* the manifest |

Provenance is read from the installed distribution, not asserted: PEP 610
`direct_url.json` carries the archive hash pip/uv recorded for the wheel, and
`release_evidence.artifact_sha256` is what it must equal. An editable install
has no immutable artifact identity and is never `exact`. A digest that is
present and disagrees is not weak evidence but contradiction, and is refused
rather than downgraded.

`release_evidence.installed_record_digest` is a second, optional pin — a digest
over the installed `RECORD` — for installs that leave no archive hash. The
mechanism works and is tested, but **nothing pins one today, on evidence**:
three `memory-cross-repo` runs installed the byte-identical wheel (its sha256
re-verified by rebuild each time) and produced three different RECORD digests.
The installed RECORD is not a deterministic function of the wheel in that
environment, so a pin would make the binding flap between `exact` and `unbound`
on an unchanged release. Do not pin one until it is shown stable across runs.

That is why the proof job reports `compatible` rather than `exact`: `uv`
records no archive hash for the local-file install it performs. The artifact is
proved there by the job instead, and more strongly — it rebuilds the wheel from
`source.ref` and refuses any sha256 but the audited one before installing.

A locked `uv sync` on a developer machine likewise leaves no PEP 610 archive
hash (uv 0.11 writes no `direct_url.json`, or empty `archive_info` for a hashed
URL). `python -m ops.memory.seal_artifact_provenance` reinstalls the lockfile
wheel with pip's hashed URL so the installer records
`archive_info.hashes.sha256`. `make venv` and `ensure_uv_environment.sh` run
that seal. The digest still comes from `uv.lock` agreeing with
`release_evidence.artifact_sha256`; a mismatch is refused.

`L9_MEMORY_REQUIRE_EXACT_ARTIFACT=1` turns `compatible` from "usable, and
reported as unproved" into a refusal; the required cross-repo proof sets it.

**Model names belong to the release.** `CANONICAL_RECEIPT_MODELS` lists what
Cursor *requests*; the release names its own models, and several differ
(`HealthReceipt` is `HealthReport` there, `HydrationReceipt` is
`HydrationResult`, `CapabilitiesReceipt` is `ControlPlaneCapabilities`). The
mapping lives in `memory-binding.json` as `contract_model_aliases` and the
probe accepts any alias, keying the schema by the name Cursor validates under.
A name this side guessed is not a contract the release owes — so nothing
asserts that the release exports Cursor's spelling. The enforcement is
behavioural: an operation whose receipt has no canonical schema returns
`VALIDATION_UNAVAILABLE`, and the binding reasons list what the release does
export so a wrong name is diagnosable rather than mute.

**Does the receipt answer the request?** (audit MEM-P2-01, consumer half.) A
`SearchReceipt` binds the query and the namespaces memory authorized, and binds
nothing about the **tag selector** — and tags change the result set, so the
receipt cannot prove which request produced its hits. Closing that is memory's:
it owns the receipt contract. `search_identity.py` is the other end.

Two rules, and the difference is the point. A selector the receipt *echoes*
must agree with what Cursor sent, or the hits answer another question and the
outcome is `INVALID_RECEIPT`. A result-affecting selector the receipt *omits*
is recorded as **unbound** — never assumed to have matched — and under
`L9_MEMORY_REQUIRE_SEARCH_IDENTITY=1` an unbound selector is
`REQUEST_IDENTITY_UNPROVEN`, a non-success. The two verdicts stay distinct:
provably wrong is not the same as unproven.

Cursor deliberately does **not** recompute memory's `request_digest`. It would
have to guess the canonicalization — field order, tag ordering, absent versus
empty — and a guess that disagrees turns every honest receipt into a rejection.
Cursor computes its own digest for its own evidence, stamped with its own
canonicalization version, and carries memory's digest without comparing the two.
Namespaces are asymmetric on purpose: memory authorizing a *subset* of what
Cursor requested is memory doing its job, so only a namespace Cursor never
asked for is a contradiction.

**Canonical receipt validation** (audit CG-P1-02). Because the memory runtime
may be another interpreter, `import l9_graphite_memory.contracts` cannot
succeed in this process — so the binding *exports* each canonical receipt model
from the bound release as JSON Schema, and `canonical_validation.py` validates
every authoritative receipt against those before any structural view reads a
field. A violation is `INVALID_RECEIPT`; validation that was required and could
not run is `VALIDATION_UNAVAILABLE`, a distinct non-success — structural
acceptance is never a fallback. Every integration receipt records which mode
was reached (`canonical_validation`) and the schema digest it validated
against. `L9_MEMORY_REQUIRE_CANONICAL_VALIDATION=1` makes it mandatory.

## Egress firewall (INV-03)

```bash
make memory-egress-check        # enforce mode since C11: exit 1 on any unlisted or expired site
```

`ops/scripts/validate_memory_egress_boundary.py` scans production code and
configuration for `GRAPHITI_MCP_URL`, `GRAPHITI_MCP_TOKEN`,
`search_memory_facts`, `search_nodes`, `search_facts`, `add_memory`,
`add_episode`, `delete_episode`, `graphiti.write_governed`. Since stage C11
the allowlist (`ops/config/memory-egress-allowlist.json`, `mode: enforce`)
names only negative checks, the scanner's own self-references, and one
operator-owned file (the secret inventory row); `tests/ops/memory/test_egress_boundary.py` fails on any
unlisted site and on any entry that is not `never`/`operator`.

The lexical scanner is gameable by spelling; the *shape* of the boundary is
enforced architecturally (audit P3-01) by
`tests/ops/memory/test_transport_boundary.py` on the AST and at runtime, and by
the `l9.memory-boundary-*` semgrep rules in `.semgrep/l9-pr.yml` on
`make pr-security`: no module on the memory path (`ops/memory/**`,
`close_session.py`, `pickup_write.py`, `compile_session_packet.py`,
`session_latches.py`, the Claude memory bridge) may import a network or provider
transport (`urllib`, `http`, `socket`, `ssl`, `requests`, `httpx`, `aiohttp`,
`websockets`, the MCP client SDK, `graphiti_core`, `neo4j`, `asyncio`); only
`runtime_binding.py` (the bound `l9-memory`), `namespace_context.py` (git
identity), `mcp_instantiation.py` (the memory-owned MCP installer),
`seal_artifact_provenance.py` (the memory-owned wheel installer) and the Claude
`memory_state.py` git probe may spawn a process, always as an argv list; and
`MemoryControlPlaneClient` launches exactly `binding.memory_cli` for every
operation.

One named exception (ADR-0055, CANONICAL_LAW §8.12):
`hosted_hook_transport.py` carries hook records to the hosted `MemoryService` —
the canonical store, not a provider — and may import `urllib` request/error
types, used only through `ops/lib/safe_https.py` (verified TLS, no redirects)
to hosts read from `ops/config/memory-auth0-onboarding.yaml` and its discovery
documents. The boundary test pins the exception to exactly that module and that
root; the semgrep rule excludes exactly that file.

## Continuation capsule (plan §12)

`ContinuationCapsuleV2` is the structured successor of the provider-only
`PICKUP|objective=…|next=…` string. Cursor owns the schema; memory owns
admission, storage, identity, supersession, and receipts. It crosses the
boundary as a governed candidate (`session_continuation` class,
`namespace_local` visibility, lossless `structured_payload`; memory ADR-082)
and is recovered from record metadata on the next hydrate. Current git state
always wins over a stale capsule (`is_stale_for`).

Selection is **task-scoped** (audit P1-02): `select_continuation` keeps only
capsules whose `repository_identity` and `task_signature` equal the session's
(`task_signature_for(objective, repository)`, never the session id) and orders
those alone, so two tasks closed against the same repository at the same HEAD
never resume each other. `continuation_policy="repository_fallback"` is the
explicit degraded policy for a caller with no task yet (SessionStart via
`compile_session_packet`): with no task match it takes the newest repository
capsule and marks it `selection=repository_fallback` on the evidence, in the
receipt (`continuation_policy`, `continuation_excluded`) and in a warning.
`python -m ops.memory.cli hydrate --continuation-policy` exposes the knob. The
close capsule carries the task signature the session hydrated under (local
session state), so the next hydration of that task selects it.

A Phase B refinement names the Phase A record in `supersedes`
(`to_governed_candidate(supersedes=...)`, memory ADR-082 amendment; audit
P1-03). Memory validates the target and applies the transition, so one session
leaves exactly one ACTIVE continuation; a refused supersession rejects the
refinement and Phase A stays ACTIVE. `CandidateReceipt.superseded_record_ids`
reports what memory superseded.

## Session close (plan §15, §16)

`ops/graphiti/hydration/close_session.py`: gather → `ContinuationCapsuleV2`
→ governed candidate (`ingest-governed-candidate`) → receipt validated →
close summary → `memory.close` with `cursor-close:<namespace>:<session>:<head>`
as idempotency key → `CloseReceipt` validated → local obligation
`closed_canonically`. The obligation (`<project>/.l9/memory/closes/<session>.json`)
answers only "do I still owe a close?": it carries the namespace requested,
the capsule digest, the continuation verdict and reference, the canonical
operation id, the idempotency key, failure class and retry count, with
`authority: none`. It is written `close_incomplete` *before* `memory.close`
runs, so an interrupted close is visible and `retry-close` replays it under
the same key (one logical close). Phase B promotions (lesson/insight/decision)
use the generic canonical `write` with per-item idempotency keys.

The obligation also retains the **exact close request** (`close_summary`,
`close_capsule_digest`, `close_session_id`; audit P2-01), written before
`memory.close` runs. `retry_close` replays precisely that under the recorded
key — never a synthesized "retry" summary — and reads memory's replay
forensics back (`CloseReceipt.replay_payload_matched`, `stored_digest`,
`replay_digest`, `warnings`); a replay memory proves different from the stored
close is surfaced as `close replay payload drift`, never hidden behind the
idempotent status.

That surfacing is evidence, not the verdict (audit CG-P1-01). Memory preserves
the first commit under an idempotency key and returns *that* record on a
replay, so a drifted retry comes back with `status=complete` and a `record_id`
— and reading `committed` from it promoted a close request that never
committed. The conflict test now runs **ahead** of every `committed`
promotion: the client returns `IDEMPOTENCY_CONFLICT`, and the obligation goes
to `close_conflicted`, which is neither closed nor merely unfinished. Replaying
the same request cannot resolve it (memory holds a different close under that
key), so it stays a close gap for the next session. Exact replay is unchanged
and still canonical success, including after a conflict. An obligation without
the request material gets a full canonical close instead of a guessed replay.

## MCP instantiation (stage C7) and surface realignment (stage C8)

```bash
make memory-mcp-check                       # drift report for ~/.cursor/mcp.json, writes nothing
make memory-mcp-install                     # real file (replaces the old symlink), memory entry via the package
MEMORY_VERIFY_MCP=1 make memory-mcp-install # + the package's own stdio handshake proof
```

The master inventory never authors the memory entry. Cursor may write it only
through `l9-memory client cursor install` when the package entry is native
Streamable HTTP. Claude Desktop removes `l9-graphite-memory` and does not run
that Cursor installer. An existing Cursor memory entry is dropped on render;
shape is not package provenance. The retired
`graphiti-memory` front door is dropped from every rendered file and rejected
by `validate_claude_env.py`, `environment/agents/tools/validate_agents.py`, the
repo hygiene check and the governance self-check.

On Claude Code the lifecycle hooks (`memory_prefetch.py`, `memory_writeback.py`)
reach memory only through `memory/memory_bridge.py` → `ops/memory`; the Cursor
write gates (`ops/graphiti/graphiti_gate_lib.py`) read the canonical session
state and nothing else. A subagent inherits its parent's evidence read-only:
it never hydrates under its own identity, never writes state, never closes
(`memory_writeback` records `skipped_subagent`).

## Secret isolation (stage C9) and legacy reconciliation (stage C10)

No surface holds a provider URL or bearer. The Cursor hooks load switches
only (`ops/hooks/graphiti_common.sh`), the bootstraps and readiness emitter
probe `ops/memory/diagnostics.py` instead of an HTTP front door, the adapter
examples and `agent_registry.yaml` name the control plane and not a
transport, `ops/secrets/capabilities.yaml` registers no memory capability,
and `control_plane_client.py` strips any stale provider variable from the
memory CLI's environment. `tests/ops/memory/test_secret_isolation.py` holds
all of that.

Provider-only history is reconciled through canonical admission, never read
by this repository: an export (`cursor.legacy-provider-export/v1`, produced
outside the boundary) is classified A–G by `ops/memory/legacy_reconciliation.py`
and the B (continuation) and C (durable) classes are admitted with the
producer `Cursor-Governance/legacy-reconciliation` and the tag
`legacy_unverified` (`make memory-reconcile-legacy EXPORT=…`, dry run by
default). The offline distill worker and the generated-data ingress cross the
same control plane. `ops/config/memory-canonical-epoch.json` records the
epoch from which the provider is a projection memory owns.

## Legacy deletion (stage C11) and law convergence (stage C12)

Deleted: the provider client (a tombstone stood at
`ops/graphiti/graphiti_memory_client.py` from C11 until C15, when it was
deleted outright — ADR-0033),
the provider env plane (`graphiti_env_loader.py`, `graphiti.env.defaults`,
`graphiti.env.example`, `init_graphiti_machine_env.sh`), the shadow reader in
`compile_session_packet.py`, `group_resolver.py`, `episode_contract.py` (PII
redaction now `ops/graphiti/hydration/redaction.py`), `outcome_label.py`,
`prune.py`, `transcript_distiller.py`, `mcp.json.example`, and their tests.
`python -m ops.memory.cli` is the executable successor for every interactive,
GMP, Program Execution and skill path; the runtime reporter's memory row and
`check_governance_wiring.sh` read the binding, not a client.

Law: `CANONICAL_LAW.md` §8.2 (2026-09-06), `AGENTS.md` "Memory control
plane" amendment, ADR-0030, rules `03` / `87` / `98`, skill
`l9-graphiti-memory` v2.0.0, `docs/MEMORY_PIPELINE_MAP.md`,
`docs/DEGRADED_MODE_CONTRACT.md` dated memory section.

## Proof

`tests/ops/memory/test_cross_repo_lifecycle.py` is the exact-head cross-repo
lifecycle (plan §35): bind → health → no-hit hydrate → admit capsule →
duplicate replay → hydrate retrieves it → lossless recovery → close dry run →
close commit → exact-request close replay (payload-identical) → same-key
drift reported → fan-in denial → task-scoped resume and SessionStart
fallback; then task isolation (Task A / Task B, same repository, same HEAD),
Phase B supersession (A superseded, B active, A no longer retrievable),
refused supersession (A stays active), and a lost-response close retried
with the recorded request. It runs against a real memory runtime when
`L9_MEMORY_DEV_CHECKOUT` (development checkout) or `L9_MEMORY_INTERPRETER`
(installed wheel) is set, with provider variables removed from the
environment; `L9_MEMORY_CROSS_REPO_REQUIRED=1` turns an absent runtime into a
failure and requires the pinned wheel.

`.github/workflows/memory-cross-repo.yml` is that proof in CI (audit P2-02 /
P1-01). It runs when a pull request or a push to `main` changes what it covers
(`ops/scripts/memory_proof_scope.py`), and nightly on `main` (founder decision,
2026-12-22, narrowing the audit's "required, never skippable"). Once it runs it
may not skip. It resolves `memory-binding.json`
`source.ref` on the memory remote (the bound release tag is peeled with
`git ls-remote`; a bare SHA is taken as is), refuses any commit other than
`release_evidence.memory_sha` so a moved tag fails rather than rebinds, clones
the memory repository at that SHA, rebuilds the wheel with
`scripts/build_release_artifacts.sh` (`python -m build`, then
`tools/assurance/reproducible_artifacts.py canonicalize`) under the recorded
`SOURCE_DATE_EPOCH`, checks that `[build-system] requires` equals
`release_evidence.build_backend_constraint` (`setuptools==84.2.1`), refuses a digest that differs from
`release_evidence.artifact_sha256`, installs the wheel into a clean
environment bound through `L9_MEMORY_INTERPRETER`, runs the proof in required
mode with `GRAPHITI_MCP_URL` / `GRAPHITI_MCP_TOKEN` unset, fails if any case
skipped, and records the Cursor head, memory head, package version and
artifact digest in the job summary and a proof artifact
(`cursor.memory-cross-repo-proof/v1`). The live `source.ref` is
`e290e8c1e60cdd543b25392b1bc78af541858c65`, the commit annotated tag `v3.4.10`
peels to. Earlier tags stay immutable history.

## Shared Hetzner memory staging binding (target; not live proof)

For the approved Claude Code -> Cursor memory test, Cursor-Governance is the
existing composer of the `l9-graphite-memory` dependency. The release binding
in `ops/config/memory-binding.json` is `3.4.10` / `memory-control-plane/v1`.
Both agents must use that exact compatible package via their existing managed
stdio MCP launchers, with each agent independently authenticated and authorized.

The staged target is ONE shared PostgreSQL canonical store on authorized
Hetzner infrastructure. Observed 2026-11-15, after its own provision approval:
container `l9-graphiti-memory-postgres` on Docker network `l9-runtime`, image
`postgres:16`, database `l9_memory`, role `l9_memory`, no published port.
Infisical project `l9-graphite-memory` (`l9-graphite-memory-4b-bv`, id
`f182da62-fe69-476a-95e0-305282eedab9`), environment `prod`, path `/`.
Each agent runs its own package-owned local stdio MCP process, which composes
its own MemoryService, signs with that agent's own unique identity, and uses
product-supported configuration to select that same canonical store.
No client may read or write the PostgreSQL tables directly, call a Graphiti
provider as its memory authority, reuse the other actor's signed assertion,
or receive a default (Tier 3) local-operator fallback. Runtime credentials must be
injected through permitted secret sources and must not enter MCP JSON,
Git-tracked configuration, logs or model-visible output.

The dependency pin selects the release's own `postgres` extra
(`l9-graphite-memory[postgres]==3.4.10`), so `uv sync --locked` installs the
`psycopg2-binary` that `PostgresRecordStore` imports. No launcher selects the
postgres backend or carries a DSN yet. No host-trusted pre-spawn has been shown
to keep a DSN out of the model's reach: on the hosted Claude surface the model
shell has the same uid as the MCP server and can read its environment and
memory. `tests/ops/memory/test_secret_isolation.py` keeps every surface free of
store settings until such a boundary exists.

The store is greenfield. It must be a separately authorized, fresh and empty
PostgreSQL database. Nothing is imported into it, restored into it or
reconciled with it: not historical SQLite ledgers, an existing PostgreSQL
database, Graphiti/Neo4j graphs, Redis state, C1 data, backups, snapshots or
transcripts. Migrating an existing ledger is a different change, separately
authorized under the memory repository's ADR-072 and ADR-077. This decision
deletes nothing: existing memory data stay where they are, and retiring or
deleting them needs its own inventoried, separately authorized destructive
campaign.

Both agents must resolve the exact same store: one resource identity, not two
stores that each count as authorized Hetzner infrastructure. The non-secret
identity is recorded above. The five prod names added 2026-11-15, and the
connection name already present, are reference paths in
`ops/secrets/infisical-cursor-governance.yaml` under `memory_prod_secret_refs`.
That inventory holds names only. Those names stay out of `root_env_keys` and
out of Infisical project `cursor-governance`. The shared-store proof stays open
until both independently launched agents resolve this one store.

First E2E: Claude Code creates a new canonical memory via package MCP and
retains the server-issued record ID/receipt. After the writer exits, Cursor
starts separately, independently authenticates, retrieves the same record ID
and normalized content through the package's own MCP surface, then repeats
successfully after reader restart. An unauthorized namespace request must fail.
A matching search phrase alone, an MCP handshake, or a mocked provider does
not close this proof.

Full deployment is a different acceptance bar: PostgreSQL, real Graphiti plus
Neo4j, and real Redis active store plus awareness must each qualify, with an
aggregate fail-closed readiness verdict, outage/recovery and restore evidence.
The remote-host/Mobile consumer access boundary is explicitly unresolved.
Do not treat the two local processes' successful shared-database test as
permission to publish a remote HTTP memory endpoint or a database port.

`3.4.10` is the current exact package binding. The First E2E ran on `2.6.0`.
That 2.6.0 pin does not contain the readiness work in Quantum-L9/l9-graphiti-memory#90
(ADR-097). #90 is merged on memory `main` at
`6c98332d91ac9ec9ee5d4573b59dfc270cb705e6`, after the 2.6.0 source
`846f283f7dade101b324b87008ab4f5901f97074`. The 2.6.0 pin therefore does not
carry it: five readiness families (`canonical`, `projection`,
`graph`, `active_store`, `awareness_bus`), with `full_capability` true only
when every family is selected and healthy. Full-deployment acceptance
therefore needs a later, newly admitted memory release and an exact consumer
rebind of `ops/config/memory-binding.json`. This section changes no pin. A
`health` result, an HTTP 200 or an MCP handshake is not full-capability
acceptance.

This binding does not introduce a hosted application image, a new deployment
profile, a memory front door, new schema fields, or domain rules in l9-deploy.
Deployment profile/admission and actual Hetzner changes require separately
verified executable artifacts and authorized target infrastructure. Nothing
here authorizes changes to the C1 host, its Docker/Compose files or `.env`
(`rules/93-c1-server-protection.mdc`), running
`scripts/deployment/10X_Deploy_Script.sh` (`rules/94-deployment-prohibition.mdc`),
or any other external mutation.
