---
description: Cursor Memory Kernel enforcement — authoritative source for memory operations, kinds, two lanes (agent write_agent direct; hooks bounded), and session lifecycle
---

# Cursor Memory Kernel Enforcement

**Updated: 2026-08-06** *(resume-SSOT and tunnel wording superseded 2026-09-06)* — `memory-bank/` (former T0) is **deprecated/archival**. C1 L9 **decommissioned**. See `03-graphiti-memory.mdc` and `docs/MEMORY_PIPELINE_MAP.md`.

**Updated: 2026-08-07** — One agent episodic memory (ADR-0005): CLI + MCP = same store; product/domain graphs (Odoo/consumer product/Gate) are out of band.

**Updated: 2026-08-11** — Auto hydrate/close via `ops/graphiti/hydration/`; required `agent_id` on writes; `/end-session` demoted to force-retry. Map: `docs/MEMORY_PIPELINE_MAP.md`.

**Updated: 2026-09-06** — Memory realignment C11/C12: the sole front door is the canonical `l9-graphite-memory` control plane through `ops/memory` (`python -m ops.memory.cli`); Graphiti is a projection memory owns. `ops/graphiti/graphiti_memory_client.py` is a tombstone, no surface holds a provider URL or bearer, and `~/.cursor/graphiti.env` carries switches only. CANONICAL_LAW §8.2, ADR-0030.

**Updated: 2026-09-07** *(single-path write wording superseded 2026-09-13)* — Doctrine closure (CANONICAL_LAW §8.3, ADR-0030 items 7–9): the model's durable write is `memory.phase_lock` → `memory.write_governed` on the `l9-graphite-memory` MCP server. The CLI `write` below is the operator / deterministic-adapter path. The phase-lock is a memory-write precondition, never repository-write authority.

**Updated: 2026-09-13** — ADR-0031 / CANONICAL_LAW §8.5: ordinary / cold model writes use MCP `memory.write_agent` (no `phase_lock`). Conflict-sensitive writes remain `memory.phase_lock` → `memory.write_governed`. Agent HTTP is sealed.

**Updated: 2026-09-24** — Agent memory write contract `l9.agent_memory_write.v1` (`ops/memory/AGENT_WRITE_CONTRACT.md`, schema `ops/memory/schemas/l9.agent_memory_write.v1.schema.json`): a model-authored fact is never freehand. Build its arguments with `python -m ops.memory.agent_write build` (one atomic one-line fact, any class except `identity`, exactly one `agent:<id>` tag plus a topic tag, content-derived `idempotency_key`) and pass them unchanged to `memory_write_agent` (or `memory_write_governed` with `task_signature`). The agent keeps this contract itself; nothing sits in front of the tool, and `MemoryService` still decides grants and admission. The agent lane accepts every class except `identity`. `lesson` is an operator-CLI spelling of `procedural`, not a seventh class and not a refusal.

**Updated: 2026-12-01** — Agent memory write contract `l9.agent_memory_write.v2` (`ops/memory/schemas/l9.agent_memory_write.v2.schema.json`; v1 kept because memory still accepts it): no caller sends provenance tags. From `l9-graphite-memory` 3.2.0 the server stamps them: a caller `surface:`/`hook-surface:` equal to its stamp is dropped, any other is rewritten to `claimed-surface:`/`claimed-hook-surface:` with a receipt warning, and caller `claimed-*` and `actor:` are refused; a later release refuses all of them. The builder stamps only `agent:<id>` and refuses `surface:`, `hook-surface:`, `actor:` and `claimed-*`; `MemoryControlPlaneClient` stamps `carrier:<carrier>` and never `hook-surface:` on either remote carrier. The SurfaceIdentity travels in the signed assertion, not as a payload tag.

**Updated: 2026-10-13** — SessionStart is memory **health-only** (CANONICAL_LAW §8.9): Claude `memory_prefetch.py` and Cursor `session_start_memory_orchestrator.sh` make one bounded `health` call and inject no resume content; resume is on demand via `python -m ops.memory.cli hydrate "<task>" --workspace <repo>`. No governed repository write requires a memory receipt.

**Updated: 2026-09-15** — ADR-0033 / CANONICAL_LAW §8.6 (two lanes, one `MemoryService`; INV-03b). The agent lane is direct: `memory.write_agent` is the ordinary write and is not gated by any Cursor-Governance receipt, phase, session close or PR step; `phase_lock` → `write_governed` is optional. The hook lane (`SessionStart` / `sessionEnd` / prefetch / PR publish / PE-SGD ingest) is `MemoryControlPlaneClient(surface=…)` bounded by `ops/config/memory-hook-envelopes.json` and stamped `principal.type=hook`. "Sole front door through `ops/memory`" above describes the hook lane and the operator CLI, not a toll booth on agent writes. `graphiti_memory_client.py` is deleted at C15; local Phase B distill / promotion is gone — sessionEnd calls `l9-memory distill`.

**Updated: 2026-12-09** — MEM-G6 / MEM23 (supersedes every earlier statement in this rule that sessionEnd, subagentStop or any hook-lane caller runs `l9-memory distill`, Phase B or `phase_lock`): hook-lane principals cannot distill or `phase_lock`. The memory server forbids both for every hook principal (`HOOK_FORBIDDEN_OPERATIONS`, l9-graphiti-memory `src/l9_graphite_memory/authz/hook_principal.py`), and since MEM-G6 `ops/config/memory-hook-envelopes.json` admits neither, so `MemoryControlPlaneClient(surface=…)` refuses them (`REJECTED`, envelope). Session-end close writes the close record (capsule + `memory.close`) and reports distill as skipped (`report["distill"]["status"] == "SKIPPED"`, named in `warnings`). Distillation of a session is not a hook-lane operation.

**Updated: 2026-12-11 (MEMORY_ON_V1)** — Memory is ON (operator directive M-DIR-CG-26, CANONICAL_LAW MEMORY_ON_V1; supersedes the 2026-10-13 health-only paragraph above and Session Start item 1 below). Session start runs one health call and then ONE bounded hydrate (40 records, 2000 tokens) whose sections are injected as resume context (`### memory resume`); hydrating on demand for the task remains required before non-trivial work. The governed Claude settings env sets the automatic memory switches (`L9_MEMORY_SESSION_END_WRITES`, `L9_MEMORY_PR_PUBLISH_WRITES`, `L9_PLAN_MEMORY_PREFETCH`, `L9_MEMORY_PE_INGEST_WRITES`) to `1`. Write lessons, corrections and decisions with `memory.write_agent` as they arise. Continuations append and never send `supersedes`. Memory release pin (M-ASN-CG-30): the pin follows the C1-deployed release automatically; never hand-pin.

**Updated: 2026-12-12 (MEMORY_ON_DEFAULTS_V1)** — Memory is ON in code (CANONICAL_LAW MEMORY_ON_DEFAULTS_V1). The four automatic switches are on unless set to exactly `0`, so Cursor's hooks run them without a governed env; Claude SessionStart hydrates and injects the same bounded resume.


**Updated: 2026-12-22 (LEGACY_PROVIDER_AND_BROKER_RETIRED_V1)** — The remaining direct-provider residue is removed: the provider compose and config files, the SSH tunnel hook and LaunchAgent installer, the memory-bank template and policy file, the GATES-002 soak runbook and the `make graphiti-health` alias (use `make memory-readiness`). `ops/graphiti/` keeps session hydration and close, the group registry and the gate library. Receipt: `reports/legacy-retirement/retirement-receipt.json`.

**Effective: 2026-02-14**

The file `agents/cursor/cursor_memory_kernel.yaml` is the **authoritative source** for all Cursor memory behavior. This rule enforces its contracts.

---

## Before ANY Memory Operation

1. **Kind:** The canonical vocabulary is the `MemoryClass` enum — `identity`,
   `preference`, `constraint`, `decision`, `episodic`, `semantic`, `procedural`,
   `observation`, `insight`, `meta`. The operator CLI additionally accepts the
   spellings the bound `l9-graphite-memory` vocabulary resolves
   (`lesson`→`procedural`, `note`→`observation`,
   `pickup_context`/`session_summary`→`episodic`). The operator CLI and the
   agent builder both call that vocabulary; neither keeps a private alias
   table. The agent lane accepts every class except `identity`. **`error` is
   not a kind.**
2. **Endpoint:** the canonical memory control plane — one `MemoryService`, two adapters. Interactive (model-initiated) writes: the `l9-graphite-memory` MCP server — ordinary / cold `memory.write_agent` (no `phase_lock`); conflict-sensitive `memory.phase_lock` → `memory.write_governed`. Operator / hook / deterministic-adapter operations: `python -m ops.memory.cli` from the locked governance venv (stdio to the bound runtime). No tunnel, no URL, no bearer on this surface; C1 legacy `:9002` / `/memory` **retired**.
3. **Namespace:** Resolve via `python -m ops.memory.cli resolve` (a request; memory authorizes) — never hardcode the shared workspace / `main` / `default` as write targets.
4. **No `--scope` flag:** Semantic “cursor scope” is tags/kind discipline, **not** a CLI argument on `write`.
5. **Lock semantics:** ordinary `memory.write_agent` does not take a lock. `memory.phase_lock` is granted after a conflict check on the namespace snapshot and is verified again inside the admitting transaction of `memory.write_governed`. It governs memory-write consistency only — it never authorizes a source edit, serializes git, or replaces worktree / branch / publication governance (`96` E7/E8/E10, `98`).
6. **No evasion:** do not route a model-authored fact through generic `memory.ingest` or the CLI `write` to skip `write_agent` or the lock; an unbound MCP server is a reported gap (`L9_MEMORY_INTERPRETER`, `make memory-binding`), not a reroute.

Interpreter (fail-closed) for the operator / adapter CLI:

```bash
GOV="${HOME}/.cursor-governance"
GRAPHITI_PY="${GOV}/.venv/bin/python"
WS="${CURSOR_PROJECT_DIR:-$(pwd)}"
memcli() { (cd "$GOV" && PYTHONPATH="$GOV" "$GRAPHITI_PY" -m ops.memory.cli "$@" --workspace "${WS:-$PWD}"); }
```

Interactive write (model-initiated, MCP `l9-graphite-memory`), arguments built by
`python -m ops.memory.agent_write build` (contract `l9.agent_memory_write.v2`):

```text
# ordinary / cold (ADR-0031)
memory.write_agent     {namespace: <memcli resolve write hint>, content: "<one terse fact>",
                        memory_class: <any class except identity>,
                        tags: ["agent:cursor", "<topic>"], idempotency_key: "agent:<ns>:<digest>"}

# conflict-sensitive
memory.phase_lock      {namespace: <memcli resolve write hint>, task_signature: <task>}
memory.write_governed  {namespace, content: "<one terse fact>", task_signature,
                        memory_class: <any class except identity>, tags: ["agent:cursor", "<topic>"],
                        idempotency_key: "agent:<ns>:<digest>"}
```

Every verdict is the canonical receipt; a refused lock or write is the verdict, not a reason to retry through another door.

---

## Session Start (MUST DO)

When starting a session (whether via `/start-session` or manually):

1. SessionStart reports memory health and injects one bounded resume (`### memory resume`, CANONICAL_LAW §8.22); on Claude an engineering prompt also gets its matching records (§8.31)
2. **Health check** if it reports DEGRADED / ENVIRONMENT_FAULT: `memcli health`, then `make memory-readiness`
3. **Hydrate on demand** when the task needs resume or prior decisions: `memcli hydrate "current task"`
4. **Do not** read `memory-bank/activeContext.md` as SSOT

---

## On User Correction (MUST DO)

When the user corrects a mistake:

1. **Extract lesson immediately** — do not wait for session end
2. **Dedupe-check:** `memcli search "lesson topic"` (or `memory.search` on the MCP server)
3. **Write to memory:** ordinary correction → `memory.write_agent` with `memory_class: insight` (built by `ops.memory.agent_write`). Conflict-sensitive correction → `memory.phase_lock` → `memory.write_governed`
4. **Update repeated-mistakes.md** if the lesson is significant enough for the curated list

---

## On Error (MUST DO)

When hitting an error during execution:

1. **Check memory first:** `memcli search "error description"`
2. **If solution found:** Apply it. Do not debug from scratch.
3. **If no solution:** Debug normally, then write the fix to memory for next time (`memory.write_agent`, `memory_class: insight`; use `write_governed` only when concurrent writers matter).

---

## Memory Write Format (MUST FOLLOW)

**Atomic writes only.** One fact per memory write. No prose blobs. For the MCP
writes the machine form of these rules is `l9.agent_memory_write.v2`
(`ops/memory/AGENT_WRITE_CONTRACT.md`): build the arguments with
`python -m ops.memory.agent_write build` and pass them unchanged. The format
rules below apply identically to the MCP writes (`write_agent` / `write_governed`:
`content`, `memory_class`, `tags`) and to the operator CLI (`write`, `--kind`, `--tag`);
the CLI examples are the operator / adapter form.

**"Atomic" / "one fact" is defined (ADR-0037):** one memory record represents
one independently retrievable assertion or closely coupled relationship that
can be superseded without changing unrelated knowledge. Independent assertions
are written as separate records — several memories are several
`memory.write_agent` calls, never a batch or session-summary record. Semantic
decomposition is the agent's responsibility; runtime validation enforces the
record contract (shape, class, bounds, namespace, identity, tags, idempotency)
but does not attempt to determine proposition-level atomicity.

- ✅ one record: "Repository and governance handoffs use separate namespaces
  to prevent cross-plane contamination." — the relationship is the knowledge.
- ❌ one record: "Repository handoffs use the repository namespace; degraded
  hydration remains usable for closure; PR 652 introduced the agent lane." —
  three independent ideas; write three records.

| Write lane | Purpose | `memory.phase_lock` | SessionStart prefetch per write |
|---|---|---|---|
| `memory.write_agent` | ordinary agent-selected durable knowledge | No | no prerequisite |
| `memory.write_governed` | conflict-sensitive governed write | Required (existing) | existing execution contract only |

`memory.phase_lock` governs the governed-write lane. It is not the SessionStart
memory-prefetch receipt and MUST NOT become a prerequisite for ordinary
`memory.write_agent`.

### Why

- Atomic = directly searchable. "mypy install macos" finds the exact packet.
- Prose blobs require the distiller to re-process (wasted LLM tokens).
- Pre-classified packets skip distiller processing entirely.

### Format

Each write = one terse, pre-classified fact:

```bash
memcli write \
  "_require_X() guard pattern fixes nullable service attrs. Helper raises RuntimeError if None, caller uses local var." \
  --kind lesson --agent-id cursor
```

### Rules

1. **One fact per write.** If you have 4 lessons, make 4 separate writes.
2. **Terse.** No "SESSION: 2026-02-16. WORK: ..." preamble. Just the fact.
3. **Pre-classify.** Use the correct `--kind` (lesson, insight, note, rule, pattern, preference, decision, observation, pickup_context) — see the canonical list above. Not `error`.
4. **No prose summaries.** The distiller exists to convert prose into facts — don't make it redo work you can do at write time.
5. **Stamp identity.** The identity is DERIVED from host markers by `ops/memory/agent_identity.py`, never configured: Cursor actor `l9.actor-registry/global@1#cursor` on surface `l9.surface-registry/global@1#cursor-ide`; Claude Code actor `l9.actor-registry/global@1#claude-code`, with exactly two surfaces (operator decision 2026-11-20): `claude-code-cli` for `CLAUDE_CODE_ENTRYPOINT=cli` and for `CLAUDE_CODE_ENTRYPOINT=claude-vscode`, and `claude-code-web` for `CLAUDE_CODE_REMOTE=true` plus a hosted entrypoint (`remote_desktop` or `remote_mobile`). `claude-code-desktop`, `claude-code-ide` and `claude-code-mobile` are never assigned. A live Claude runtime wins over an inherited `CURSOR_AGENT`. Any other entrypoint leaves the surface unknown and omits the surface. The surface is never a payload tag: the memory server stamps provenance (contract v2). Manus actor `l9.actor-registry/global@1#manus` on surface `l9.surface-registry/global@1#manus-cloud` (its only surface; Manus is hosted) comes from the Manus host's own markers: `MANUS_ADDON_RUNTIME_SPEC_PATH`, `MANUS_ADDON_REGISTRY_ENABLED`, `MANUS_GROUP_ENABLED`, or `RUNTIME_API_HOST` on a `manus.im` host. Adapter actors `codex`, `gemini`, and `manus` resolve from `L9_MEMORY_AGENT_ID` only when no host markers are present, and their surface stays unknown: an adapter id is actor evidence, not surface evidence. `perplexity`, `perplexity-computer`, `l-cto`, and `igorbot` are not actors. The agent-write builder stamps it and refuses a different `--agent-id` as drift; the operator CLI takes `--agent-id`.

### Anti-pattern (NEVER do this)

```bash
# BAD: One big blob with everything
memcli write \
  "SESSION: 2026-02-16. WORK: Fixed 2,584 ruff errors. LESSONS: (1) ..." \
  --kind note
```

### Correct pattern

```bash
# GOOD: Atomic writes — one fact each
memcli write \
  "_require_X() guard pattern fixes nullable service attrs." \
  --kind lesson
```

---

## After Significant Work (MUST DO)

After completing a GMP, major refactor, or multi-file change:

1. **Extract atomic facts** — identify each distinct lesson, insight, error fix, or preference from the work
2. **Write each as a separate memory** — one `memory.write_agent` per ordinary fact; one `memory.write_governed` per conflict-sensitive fact under one `memory.phase_lock` per task signature
3. **Record tool actions:** If session hooks are active, `on_action()` records automatically. Otherwise, note significant actions manually.

---

## Session End

1. **Normal close:** Cursor `sessionEnd` → `graphiti-session-end.sh` → Phase A/B close (`ContinuationCapsuleV2` → `memory.close`). No `/end-session` required on X-out.
2. **Force-retry only:** `/end-session` when the hook failed, offline, or a richer manual continuation is needed.
3. **Atomic memories** — NOT one big session summary blob (see Memory Write Format above)
4. **Do not** write session handoffs to `memory-bank/`

---

## Enforcement Checklist

Before committing, verify:

- [ ] Memory writes request the resolved repo namespace (not `main` / `default` / the shared workspace)
- [ ] Every write carries exactly one `agent:<id>` tag (MCP) or `--agent-id` (CLI); the MCP tool has no `source_description` field
- [ ] Every MCP write's arguments conform to `l9.agent_memory_write.v2` (`python -m ops.memory.agent_write validate`)
- [ ] Ordinary model-authored facts went `memory.write_agent`; conflict-sensitive facts went `memory.phase_lock` → `memory.write_governed` (no generic ingest, no CLI `write` as a bypass)
- [ ] No memory phase-lock was treated as permission to edit, commit, push or publish
- [ ] No fake `--scope` flag on `write`
- [ ] CLI invoked with governance locked `.venv` Python
- [ ] No hardcoded credentials in any agent file (ADR-0090)
- [ ] Lessons from user corrections are written to memory immediately
- [ ] Error solutions are checked in memory before debugging from scratch
- [ ] Resume path uses an on-demand canonical hydrate (continuation capsule), not `memory-bank/`

---

## Reference Files

| File | Purpose |
|------|---------|
| `docs/MEMORY_PIPELINE_MAP.md` | Live hydrate/close path SSOT |
| `ops/graphiti/hydration/` | SessionHydrationPacket + close_session |
| `agents/cursor/cursor_memory_kernel.yaml` | Authoritative memory behavior contract |
| `ops/memory/cli.py` | Operator / adapter memory CLI (`python -m ops.memory.cli` health, resolve, search, write, hydrate, conflicts, readiness) |
| `l9-graphite-memory` MCP server (`memory.write_agent`, `memory.phase_lock`, `memory.write_governed`, `memory.search`, `memory.hydrate`) | Interactive adapter to the same `MemoryService`; rendered only when `L9_MEMORY_INTERPRETER` is bound |
| `ops/memory/README.md` | Memory boundary, binding (INV-11), egress firewall (INV-03), caller taxonomy |
| `environment/agents/adapters/claude-code/memory/memory-enforcement.contract.json` | Machine form of the interactive write contract (`interactive_memory_write`) |
| `skills/l9-graphiti-memory/SKILL.md` | Write-gate (GATES-002) activation and memory procedures |

## Native Cursor MCP (2026-10-26)

The package owns the Cursor Memory MCP entry. This repo does not render a
second one. Native transport is authenticated Streamable HTTP. If the
installed package's Cursor entry is local stdio, report `UPSTREAM_BLOCKED`
and do not install it. Unrelated user MCP servers stay. A public OAuth
client id is not the Cursor actor.

<!-- generated-from: rules/87-cursor-memory-kernel.mdc; do-not-edit -->
