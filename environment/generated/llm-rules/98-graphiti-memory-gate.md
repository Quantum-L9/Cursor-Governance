---
description: Memory namespace gate — forbidden namespaces; hydration-only write gates when L9_MEMORY_WRITE_GATES=1; memory phase-lock is a governed-write precondition, never repository authority; the gate never interposes on the agent memory lane
---

# Memory Gate (canonical control plane)

**Updated: 2026-09-06** — Memory realignment C11/C12: the sole front door is the canonical `l9-graphite-memory` control plane through `ops/memory` (`python -m ops.memory.cli`); Graphiti is a projection memory owns. `ops/graphiti/graphiti_memory_client.py` is a tombstone, no surface holds a provider URL or bearer, and `~/.cursor/graphiti.env` carries switches only. CANONICAL_LAW §8.2, ADR-0030.

**Updated: 2026-10-13** — CANONICAL_LAW §8.9: sessionStart no longer hydrates, so the opt-in GATES-002 write gate (`L9_MEMORY_WRITE_GATES=1`) is satisfied only after an on-demand hydrate that writes session state. The Claude `memory_gate.py` contract requires no memory precondition on any governed write.

**Updated: 2026-09-15** — ADR-0033 / CANONICAL_LAW §8.6 (two lanes, one `MemoryService`; INV-03b). This gate gates **repository edits** on hydration; it never gates a memory write. The Bash matcher exempts `l9-memory`, `python -m ops.memory.cli` and `memory_prefetch.py` (`ops/autonomy/memory_lane_exemption.py`), and no PreToolUse / `before*` matcher, deny list or contract may name a memory MCP tool (`mcp__l9-graphite-memory__*`) — `tests/ops/memory/test_no_agent_lane_interposition.py`. The ordinary agent write is `memory.write_agent`, ungated; `phase_lock` → `write_governed` below is the optional conflict-sensitive pair. `graphiti_memory_client.py` is deleted at C15.

**Updated: 2026-12-11 (MEMORY_ON_V1)** — Memory is ON (operator directive M-DIR-CG-26, CANONICAL_LAW MEMORY_ON_V1; supersedes the 2026-10-13 "sessionStart no longer hydrates" above). SessionStart hydrates and injects one bounded resume, and the governed Claude settings env turns the automatic memory switches on. This gate is unchanged: `L9_MEMORY_WRITE_GATES` stays default `0`, repository mutation never requires a hydration or a lock (E7), and the opt-in GATES-002 gate still reads only the session state an explicit `hydrate --record-session` writes. Memory release pin (M-ASN-CG-30, supersedes "Do not install another version in place of that pin" in this rule): the pin follows the C1-deployed release automatically; never hand-pin.

**Updated: 2026-12-12 (MEMORY_ORG_NAMESPACE_V1)** — Memory ADR-111, operator ruling "I feel like namespace should be the org. And get added once. Then repos get treated like you said." (supersedes the namespace-contract line below that makes the shared workspace namespace a read fan-in, and reads "repository namespace" as the organization namespace `quantum-l9`). Agent and hook memory is one namespace; repository identity is the record's `provenance.repository` (`owner/name`), sent on every write. The resolver's write hint is `quantum-l9`, the `l9-workspace` fan-in is no longer requested, and the old per-repository namespaces stay readable. This gate is unchanged: it gates repository edits on hydration only and never gates a memory write (E7, E10).


**Updated: 2026-12-22 (LEGACY_PROVIDER_AND_BROKER_RETIRED_V1)** — The remaining direct-provider residue is removed: the provider compose and config files, the SSH tunnel hook and LaunchAgent installer, the memory-bank template and policy file, the GATES-002 soak runbook and the `make graphiti-health` alias (use `make memory-readiness`). `ops/graphiti/` keeps session hydration and close, the group registry and the gate library. Receipt: `reports/legacy-retirement/retirement-receipt.json`.
## Namespace contract

- Resolve via `python -m ops.memory.cli resolve`; `L9_MEMORY_NAMESPACE_REQUEST` (legacy `GRAPHITI_GROUP_ID`) is a *request* memory authorizes, never a grant
- **Forbidden:** `main`, `default`, empty, `test`
- An explicit override (`--group-id` / `L9_MEMORY_NAMESPACE_REQUEST`) that
  contradicts the resolved repository is a warning on the request; memory
  decides (INV-07) — Cursor never converts identity confidence into a grant
- Path hints match whole path segments only, never substrings
- The shared workspace namespace is read fan-in only (`shared_read_namespaces`
  in `ops/graphiti/group_registry.yaml`); memory refuses it as a write target

## Write gates (GATES-002)

Active only when `L9_MEMORY_WRITE_GATES=1` (legacy alias `GRAPHITI_WRITE_GATES`) in `~/.cursor/graphiti.env` (switches only; no URL, no bearer).

When active:

- Write/Shell/Task denied until task in `memory_satisfied_for` or fresh prefetch

Default (`L9_MEMORY_WRITE_GATES=0`): advisory hydration only — no Write blocking. The gate reads the canonical session state (`ops/memory/session_state.py`) and nothing else.

**Hydration only.** The gate MUST NOT require `gmp:phase_lock` (or any lock) as
a condition of repository mutation. Repository-write authority comes from a
dedicated worktree, a branch off fetched `origin/main`, and the publication
gate — see `96-multi-agent-main-bound-execution` (E7). The permitted shape is
`fresh hydration? yes → continue; no → hydrate, then continue`, never
`hydration → conflicts → phase-lock → edit permission`.

A memory conflict is evidence to reason about, not a repository mutex: it never
revokes another agent's authority to edit code (E10).

Runbook: `skills/l9-graphiti-memory/SKILL.md`

Cite canonical continuation/record ids when planning. `python -m ops.memory.cli conflicts` informs the plan; it does not gate the edit.

## Memory phase-lock vs repository authority (2026-09-07, ADR-0030 item 7)

The prohibition above is about **repository** authority, and it does not
remove the memory-side prerequisite of a governed write:

- `memory.phase_lock` **is required** before `memory.write_governed` — it is
  the memory-write consistency precondition. `MemoryService` grants it only
  after a conflict check on the namespace snapshot and re-verifies the digest
  inside the transaction that admits the record.
- `memory.phase_lock` **is not** permission to edit a file, commit, push,
  publish, or serialize another agent's git work. Holding one changes nothing
  about repository mutation; lacking one blocks nothing but the governed memory
  write itself.
- Do not evade the prerequisite: a model-authored fact is not routed through
  generic `memory.ingest` or the operator CLI `write` to avoid the lock.
  Deterministic adapters (SessionStart health, sessionEnd close,
  `repair-write`, reconciliation, diagnostics) use their own purpose-specific
  `ops/memory` operations over the same admission path.
- The machine form is `interactive_memory_write` in the Claude memory
  enforcement contract (`repository_authority: false`,
  `provider_direct: forbidden`, `generic_ingest_as_model_write: forbidden`),
  and the schema still rejects `phase_lock` as a `governed_writes[].requires`
  value.

<!-- ADR-0031 2026-09-13 -->
<!-- Cold model write: MCP memory.write_agent (no phase_lock). High-stakes: phase_lock → write_governed. Agent HTTP sealed. Shared agents door + signed assertion; human door private. -->

## Native MCP consumer (2026-10-26)

The "agent HTTP sealed" sentence above is the raw provider side door.
Memory 3.0's MCP transport is native authenticated Streamable HTTP.
Project stdio is not the fallback. Write classes and hook bounds in this
rule are unchanged. An unknown surface is not relabelled mobile. Law:
CANONICAL_LAW §8.10.
Tag `v3.0.0` is deployed (2026-11-16). This repository's package pin is
the one in `ops/config/memory-binding.json` (`pyproject.toml` / `uv.lock`). Do not
install another version in place of that pin.

<!-- generated-from: rules/98-graphiti-memory-gate.mdc; do-not-edit -->
