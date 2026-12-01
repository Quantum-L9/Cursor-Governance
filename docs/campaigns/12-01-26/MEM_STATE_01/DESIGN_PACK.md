# Design pack — campaign state in memory (MEM-STATE-01)

Status: DESIGN ACCEPTED, NOT RELEASED FOR BUILD, 2026-12-01 (operator answered S1-S6 = recommended). Author: master CTO session_013kCcgLQDJ5e32dDYgTPMLB.
Nothing here is built or dispatched. No lane is released: each lane needs its own spec, owner and GATE.

Evidence base: `Quantum-L9/l9-graphiti-memory` `origin/main` @ `1c18d4f`; `Quantum-L9/Cursor-Governance` main @ `0c3eea1`.
Two read-only research passes produced the file references below. The master spot-checked nine of them
(listed in section 9). Everything else is the research agents' reading and is marked "reported".

## 1. Objective

Between sessions, agents and models, the swarm should recover what was decided, why, what was proven,
what failed and what is still open, without re-reading documents and without a pull request per event.

Non-goals: memory as merge or edit authority; memory as a copy of chat; replacing lane specs, contracts or ADRs.

## 2. Problem, measured

- 2026-12-01, six repositories: roughly 45 of about 115 pull requests were pack updates, ledger
  amendments and status rows (counted from the PR lists; approximate).
- `LANE_STATUS.md` is append-only, so every status change is a docs PR row
  (`docs/campaigns/12-01-26/CG_Governance_Friction_Campaign_v1/LANE_STATUS.md:3-5`, reported).
- Campaign state lives in gitignored `.l9/cto-mode/` files and one GitHub issue comment per campaign.
  No CTO tool reads or writes memory (`cto_campaign.py`, `stack_safe_merge.py`: zero memory references, checked).
- Observed today, in this session:
  - all predecessor sessions were gone, so each sub-CTO re-read its pack from the start;
  - `decide ask` could not mirror: "has no claim … register a lane first" (`cto_claims.py:508`, checked);
  - a successor CTO could not write its predecessor's registry record: "a CTO edits only its own claim"
    (`cto_claims.py:397`, checked);
  - `campaign.json` has no restore path once a container is reclaimed (reported).

## 3. Principle: three stores, one job each

| Store | Holds | Why there |
|---|---|---|
| Git | lane specs, frozen cross-repo contracts, ADRs, one closing summary per campaign | auditors verify a PR against them at an exact head; they need review and history |
| GitHub (PR, review, registry) | audit verdicts, merge records, operator authorizations | these carry authority; the merge gate reads only GitHub and receipts |
| Memory | decisions with reasons, rulings, findings, traps, proofs, open questions, lane events, hand-off | knowledge and state that must be found again, by anyone |

Binding constraints this respects (Cursor-Governance, reported with locations in section 9):
memory is never a precondition of a repository or GitHub write (CANONICAL_LAW §8.9 item 3, checked);
Git wins over a stale record; one fact per record (ADR-0037); no full-chat ingest; the agent lane stays ungated.

Consequence: an audit verdict stays a head-bound GitHub record (lane G20 as designed). Memory mirrors it; the merge tool never reads memory.

## 4. What to remember (beyond replacing PRs)

All of these use classes that exist today; none needs a new class.

| Kind | Class | Example from this campaign | Leverage |
|---|---|---|---|
| Decision with reason and rejected options | `decision` | M3 = narrow SDK rules first; waivers rejected for now | stops re-asking; today's ledger has no reason, lane, PR or head field |
| Standing constraint or hold | `constraint` | infra/k8s lanes held; tags cut last | every new agent inherits the fence |
| Operator preference, quoted | `preference` | "cap at 4 coding agents and one audit agent per sub cto" | needs consent and explicit evidence at admission, which a quoted instruction is |
| Verified failure cause | `insight` | A→B→A reuses the obligation key; Dependabot runs get no external token | the next agent does not rediscover it |
| Negative knowledge | `insight` | Codex "failed" marker = review never ran; SonarCloud is not a required check | prevents false alarms and wasted triage |
| Proof recipe | `procedural` | how to run the live seam: variables, ports, order, teardown | repeatable proofs across agents |
| Repository trap | `constraint` | `Makefile` is Core-generated, never edit | prevents the same rejected PR twice |
| Open question | `observation` + tag | owner, since, what unblocks it | closed by supersession, not by a new document |
| Lane event | `episodic`, hook-written | published, audited, merged, with head and merge sha | a timeline nobody hand-writes |
| Hand-off | continuation record | per repository, campaign, lane and role | cold resume without a pack read |

`decision`, `constraint` and `procedural` already rank highest and are never auto-archived (reported, `retrieval/ranking.py:31-42`, `curation/retention.py:38-43`).

## 5. Changes in l9-graphiti-memory

Ordered by leverage. "Exists" items need no memory change.

| Id | Change | Today | Why it matters |
|---|---|---|---|
| M1 | Agent-reachable correction: an agent may supersede a record it authored, in the same namespace | `supersedes` is a write argument (checked, `mcp_tools.py:167`) but needs a MAINTAIN grant; the signed-agent door documents that it cannot honour one (checked, `authz/signed_assertion.py:72`); OAuth door reported the same, UNVERIFIED | without it a changed ruling sits beside the old one and both are retrieved |
| M2 | Exact and enumerating reads: by idempotency key; list by tag, class, author, state, `recorded_after`, with paging | no list tool; no author or `recorded_after` selector (checked: neither appears in `contracts/requests.py`); tag match is the only deterministic lookup | "all open questions of campaign X", "what did the auditor write since 14:00" |
| M3 | Record surface and model on agent writes, server-derived where possible, the model as a declared and labelled-unattested field | `provenance.model` exists but MCP writes never set it; no surface field (reported) | cross-model trust: a reader can weigh who wrote a fact |
| M4 | Current-view read: the head of a supersession chain for a stable key, e.g. `lane-state:<campaign>/<lane>` | content is immutable; no such read | gives "status rows" without mutable records |
| M5 | Campaign scope for agents: grant patterns so the agent lane can write `campaign/{campaign_id}` | the namespace form exists for governed candidates only (checked, `contracts/generated_data.py:43`) | one home for cross-repo facts; a write targets exactly one namespace |
| M6 | Continuation read keyed by namespace, campaign, lane and role | found by tag only; no session- or role-keyed read (reported); a dedicated tool was already considered in ADR-082 | CTO-to-CTO and agent-to-agent hand-off |
| M7 | Export: a digest-bound bundle of a tag or namespace selection, as of a time | none exists (reported, grep) | the auditable campaign record; generates the one closing PR |
| M8 | Typed payloads for three shapes only: decision, lane state, hand-off | `payload_schema` and `structured_payload` are stored, never interpreted (reported) | machine-checkable fields; everything else stays one-line text |
| M9 | Advisory near-duplicate and contradiction hint in the write receipt | dedup only on an explicit key; conflicts found only by maintenance (reported) | fewer contradictory facts at the source |
| M10 | Project `supersedes` and `references` as graph edges; tag-derived edges decision → lane → PR | one episode per record; no typed edges; hosted graph enablement UNKNOWN | "which decisions affect lane L5" |
| — | Exists: "as of time T" reads; server-attested author; idempotent writes; `memory.lineage`; `memory.record_reuse`; phase-lock for conflict-sensitive writes | | usable from day one |

Constraints on these lanes (reported): all writes through `MemoryService` (ADR-036); the caller never names its own identity (ADR-100, ADR-103); a new selector bumps the search canonicalisation and every store; a new tool needs a CLI twin and transport-parity tests.

## 6. Changes in Cursor-Governance

| Id | Change | Where | Note |
|---|---|---|---|
| C1 | Reserved tag vocabulary and builder flags: `campaign:`, `lane:`, `decision:`, `pr:`, `head:`, `kind:`, `role:` | `ops/memory/agent_write.py`, its schema, `AGENT_WRITE_CONTRACT.md` | tag grammar is lowercase and has no `#` (checked, `agent_write.py:91`), so `pr:<repo>/<n>` and lowercased campaign ids |
| C2 | Campaign tooling mirrors to memory and restores from it: decisions, lanes, pool | `ops/autonomy/cto_campaign.py`, `governance/cto-mode/schemas/*.json` | fixes the reclaimed-container loss and the successor-owner refusal; add reason, lane, PR, head to a decision |
| C3 | Deterministic hook-lane writers after the fact: merge, audit-verdict mirror, CI triage class, integration receipt | `ops/config/memory-hook-envelopes.json`, `stack_safe_merge.py`, `ci_triage.py`, `cto_integrate.py` | PR publication is already written this way; fail-open, never a precondition |
| C4 | Campaign, lane and role keys on the continuation capsule; campaign-scoped hydrate; `handoff` and `adopt` from memory | `ops/memory/session_contracts.py`, `close_session.py`, `ops/memory/hydration.py`, `MODE.yaml` | depends on M6 for a clean read |
| C5 | Briefs carry a hydrate recipe plus the operator decisions verbatim; a child's first action is the hydrate | `cto_mode.py`, `MODE.yaml`, `commands/lcto.md` | decisions stay verbatim in the brief because memory is context, not authority |
| C6 | Redefine "published pack": specs and contracts in git; state in memory with an export receipt; `LANE_STATUS` rows retired; closing summary generated | lanes G27 and G20 (both unbuilt), `MODE.yaml` | needs the operator's ruling amended, and M7 first |
| C7 | Role write-triggers: every ruling, every finding with evidence, every trap, search before asking | `skills/l9-graphiti-memory`, rules 03 and 87 | also corrects the stale 2.6.0 pin text (binding is 3.0.1, checked) |
| C8 | Hosts with no memory binding get a compiled memory brief at dispatch | adapters for Codex, Gemini, Manus (reported UPSTREAM_BLOCKED) | overlaps the memory campaign's onboarding work |
| C9 | Measurement: reuse signal, hydrate hits, docs PRs per campaign, cold-resume tokens, repeated-question rate | `memory.record_reuse`, a readiness receipt | none exists today (reported) |

## 7. Phases

| Phase | Needs | Delivers |
|---|---|---|
| P0 | memory reachable from this surface; no code | tag convention by hand; decisions dual-written; one sub-CTO pilot; baseline numbers |
| P1 | C1, C2, C3, C5, C7; M2, M3 | automatic lane timeline; restore after reclaim; exact lookups; no status-row PRs in the pilot |
| P2 | M1, M4, M6, M7; C4, C6 | corrections, current view, hand-off by role, export; pack rule amended; docs PRs drop to specs plus one closing summary |
| P3 | M5, M8, M9, M10; C8, C9 | cross-repo namespace, typed shapes, graph questions, non-MCP hosts, measurement |

Acceptance for the pilot: a new session, on a different host or model, answers ten fixed questions about
the campaign (decisions, holds, open questions, last proven heads) from memory alone, and each answer
matches git and GitHub.

## 8. Operator decisions (answered 2026-12-01: "Use recommended for S1-S6")

| Id | Question | Decision |
|---|---|---|
| S1 | Amend "nothing remains only in the scratch pad" so campaign state may live in memory | Yes, effective at P2 once export (M7) exists; until then dual-write |
| S2 | Home for cross-repo facts | `campaign/{campaign_id}` (M5); until then the `cursor-governance` namespace |
| S3 | Who may supersede a record | its author only (M1); maintainers for anything else |
| S4 | Operator decisions | keep a GitHub record permanently as the authority; memory is the searchable copy |
| S5 | Record the model name on writes | Yes, as a declared, unattested field |
| S6 | Who builds the memory-repo lanes | the memory campaign's CTO, after its v3.1.0 tag; this campaign does not adopt that repository |

## 9. Evidence status

Checked by the master against the repositories: `maintain` grants exist but the signed-agent door cannot honour them;
`campaign_local` namespace form; no `recorded_after` or author selector in `requests.py`; `memory.record_reuse`
and `memory.lineage` tools; `supersedes` write argument; binding pin 3.0.1; tag regex; both registry refusal
messages; `campaign_pack.py` and `audit_verdict.py` absent; §8.9 item 3 present.

Reported, not re-checked: every other file reference above.

UNKNOWN:
- whether the hosted deployment enables the graph projection;
- whether the OAuth door can carry a maintain grant;
- which memory carrier (hosted or relay) is live in a given cloud session;
- the memory campaign's lane list. No `memory-last-mile` pack or branch was found on the memory repository's
  main. Its master named these Cursor-Governance paths as its own: `ops/memory/auth0_native_oauth.py`,
  `ops/config/memory-auth0-onboarding.yaml`, `ops/memory/mcp_instantiation.py`, `ops/memory/agent_identity.py`,
  several adapter directories. C8 and M3 touch that ground and must be sequenced with it.

## 10. Amendment 1 (operator, 2026-12-01): end-session briefs are retired, not kept beside memory

Operator requirement S7, verbatim: "The memory campaign being planned must also replace endSession briefs which were a bandaid".

What "end-session briefs" are today (Cursor-Governance main @ `0c3eea1`):
- the post-publish repository hand-off `.l9/memory/handoff.json` and the governance hand-off
  `.l9/memory/governance-handoff.json`, which the first Stop after a publication asks the agent to write
  (`ops/memory/HANDOFF_CONTRACT.md`, `ops/autonomy/session_debt.py handoff`);
- their rendered reports, delivered as a PR comment and under `<git-dir>/l9-reports/end-session/<kind>/`
  (`ops/reports/handoff_delivery.py:121`, `HANDOFF_CONTRACT.md:132`); before that change they were committed
  under `reports/end-session/`, and 39 such files are still tracked on main across four in-scope repositories
  (CEG 22, EIE 9, Gate_SDK 6, l9-ci-core 2; counted 2026-12-01);
- the CTO session brief and governance-friction brief written at campaign close and merged by docs PR.

Why they are a bandaid: one document, written once, at the end, when context is most degraded; nothing is kept
if the session dies first; the next reader gets prose to re-interpret, and nobody can ask it a question.

Replacement: a hand-off is a query, not a document.

| Id | Change | Where | Depends on |
|---|---|---|---|
| C10 | Facts are written when they happen (C7 triggers, C3 hook writers). The close writes only a thin pointer capsule: objective, next action, repository state digest, campaign, lane, role. The capsule's `handoff` section is removed | `ops/memory/session_contracts.py`, `ops/graphiti/hydration/close_session.py` | C3, C4, C7 |
| C11 | The seven hand-off sections (completed, not_completed, blocked, human_actions, next_actions, open_questions, verification) become record kinds: `kind:` tags on single facts, each closed by supersession. A next session gets them by one campaign- and lane-scoped read | `ops/memory/agent_write.py` (C1 vocabulary), `ops/memory/hydration.py` | M1, M2, M4 |
| C12 | Governance friction is one `observation` per occurrence, tagged `kind:friction` with the mechanism named; recurrence is a count over those records, not a paragraph in a brief | `skills/l9-graphiti-memory`, `session_debt.py friction` | M2 |
| C13 | The Stop hook stops asking for `handoff.json` and `governance-handoff.json`; `session_debt.py handoff`, `handoff_delivery.py`, the two schemas and `HANDOFF_CONTRACT.md` are retired; `/end-session` stays only as close repair | Claude and Cursor Stop hooks, `ops/reports/`, `ops/memory/schemas/` | C10–C12 proven in the pilot |
| C14 | One cleanup lane per repository removes the tracked `reports/end-session/` files | EIE, CEG, Gate_SDK, l9-ci-core | C13; each repository's own CTO |
| M11 | A hand-off read: for a namespace, campaign, lane and role, return the current open items by kind plus the latest pointer capsule, in one bounded response | l9-graphiti-memory (extends M4 and M6) | M2, M4, M6 |

Phase placement: C10–C12 and M11 join P2; C13 and C14 are the last step of P2 and happen only after the pilot's
cold-resume test passes without any brief. Until then the existing hand-off files stay in force (same rule as S1).

Unchanged: the PR description still carries the proof for a change; memory is context, not authority, so an
operator-only action recorded as `kind:human-action` informs the next session and authorizes nothing.

## 11. Amendment 2 (operator, 2026-12-01): SessionStart on Cursor and Claude Code is rebuilt around the final memory

Operator requirement S8, verbatim: "Session start in both cursor and Claude Code bootstrap must be upgraded and aligned with the final memory for max strategic value".

Today (Cursor-Governance main @ `0c3eea1`, checked):
- SessionStart is memory health-only by law: both hosts "make one bounded `health` call … They do not hydrate,
  search, read conflicts, compile a session packet, or inject resume content" (CANONICAL_LAW §8.9 item 1).
- Two separate implementations: Claude `environment/agents/adapters/claude-code/hooks/memory_prefetch.py`,
  Cursor `ops/hooks/session_start_memory_orchestrator.sh`.
- The Claude hook runs under a hard ceiling and a hook that reaches its timeout has its whole output discarded
  (`hooks/SESSION_START_SPEC.md`, hard constraint 1), so anything added must be deadline-bound.
- `skills/l9-graphiti-memory/SKILL.md` still describes a four-call hydrating SessionStart. It contradicts §8.9 and is stale.
- This session started with ten repositories and no memory content; every sub-CTO then spent its first turns reading a pack.

Target: every session, on either host, starts with the same bounded memory brief, produced by one compiler,
ordered by what changes behaviour first. It informs; it never gates (§8.9 item 3 stays as written).

Brief contents, in priority order, inside one fixed token budget:

| # | Section | Source records | Why first |
|---|---|---|---|
| 1 | Fences | `constraint`, quoted `preference`, active holds for this repository and campaign | prevents the costly mistakes |
| 2 | Waiting on the operator | open `kind:human-action` and unanswered decisions | surfaces what only a human can unblock |
| 3 | Where this role stands | pointer capsule for namespace, campaign, lane, role; next action | resume without a pack read |
| 4 | Changed since this role last ran | records after the last close: decisions, merges, verdicts | no re-reading of what did not change |
| 5 | Traps and proof recipes for the paths in play | `insight`, `procedural` matched to the worktree's changed paths and the role | knowledge at the moment of use |
| 6 | Who else is active here | session-open records for the same namespace or campaign | overlaps seen at start, not at publish |
| 7 | Memory status | health, carrier, what was deferred | honest about what the brief lacks |

Every item is stamped with its record time; an item older than the repository's current HEAD state is marked stale, because Git wins.

| Id | Change | Where | Depends on |
|---|---|---|---|
| C15 | One brief compiler both hosts call: same inputs, same output, same budget rules | new `ops/memory/session_brief.py`; replaces the memory part of `memory_prefetch.py` and `session_start_memory_orchestrator.sh` | — |
| C16 | Hook envelopes for both SessionStart surfaces admit exactly one bounded read; nothing else | `ops/config/memory-hook-envelopes.json`, `test_hook_envelope.py` | C17 |
| C17 | Law: a dated section superseding §8.9 items 1 and 4 only: SessionStart may inject one bounded memory brief; health-only is the fallback; item 3 (no memory precondition) is restated unchanged | `CANONICAL_LAW.md` (append-only), rules 03, 87, 98, the stale skill text | operator merge |
| C18 | Role-aware selection: CTO gets the campaign view, coding agent the lane view, auditor the spec-and-decision view; a multi-repository session gets a per-repository cap | `session_role.py` record, C1 tags | C1, C4 |
| C19 | Session-open record through the hook lane: host, surface, model, role, campaign, lane; closed by the session close | new envelope surface; `session_start_*` hooks | M3 |
| C20 | Deadline rule: the brief has its own sub-budget inside the hook's remaining time; on expiry it prints a named `DEFERRED` line with the on-demand command and the session starts health-only | `SESSION_START_SPEC.md`, both hooks | — |
| C21 | Parity proof: one fixture store yields byte-identical briefs through the Claude and Cursor adapters; the same compiled text is what C8 hands to hosts with no memory binding | `tests/ops/memory/` | C15 |
| M12 | `memory.brief`: one server-side compiled read taking namespaces, campaign, lane, role, changed paths, a since-time, a token budget and a deadline; returns the seven sections and what it dropped | l9-graphiti-memory | M2, M4, M6, M11 |
| M13 | Presence read: active session-open records for a namespace or campaign | l9-graphiti-memory (the active-memory SDK exists but is not exposed as a tool, reported) | — |

Phases: a v0 brief ships in P1 with no memory-repo change, using `memory.hydrate` as it exists (it already takes
tags, classes and a token budget, reported): sections 1, 3 and 7 only. Sections 2, 4, 5 and 6 arrive in P2 with
M11–M13. C17 merges before C16 turns anything on.

Acceptance: on both hosts, the same repository and role produce the same brief; a forced memory outage and a forced
slow response each still start the session inside the hook budget with a `DEFERRED` line; no repository write is ever
refused for want of a brief.

## 12. Amendment 3 (operator, 2026-12-01): eight additions so a working memory is useful, safe and measurable

Operator decision S9, verbatim: "Yes add those 8". Items A1–A4 join phase P1; A5 joins P1 for the degraded mode and P2 for the server backup and restore drill; A6–A8 join P2.

| Id | Addition | Today | Change | Where |
|---|---|---|---|---|
| A1 | Backfill: memory must not start empty | no record of any campaign decision exists in memory; the first brief would be hollow | one-time seeding, each item one record with its source path and commit: campaign pack DECISIONS and open questions, the master ledger's contracts and rulings, `learning/failures/learned-lessons-corpus.md` and `repeated-mistakes.md` (about 62 KB, checked), and per-repository standing facts from AGENTS.md / CLAUDE.md (required check names, protected paths, never-edit files). Seeded records carry a `seeded` tag and the lowest trust tier until confirmed | Cursor-Governance: a deterministic seeder through the hook lane or the existing legacy-reconciliation path (which already tags `legacy_unverified`); one run per namespace, idempotent keys |
| A2 | Trust tiers | provenance has a `source_trust` field (reported); nothing sets or uses a campaign-level tier; a verified fact and a guess look alike | three tiers, visible on every record and used in ranking and in the brief: `operator-quoted` (verbatim words with the decision id), `verified` (an auditor or a command result confirms it, with the evidence pointer), `claimed` (an agent's assertion). A tier is raised only by a new record that supersedes or references the old one | memory: tier in provenance and in ranking weights (extends M3); Cursor-Governance: `agent_write` builder flag, C1 vocabulary, brief ordering (C15) |
| A3 | Curation | maintenance operations exist (`memory.retention`, `memory.promote`, `memory.synthesize_procedures`, `memory.invalidate_source`, reported) and conflict links are written only by maintenance; nothing schedules them and no role owns them | a curator principal per namespace with a maintain grant, run on a schedule and at campaign close, in two parts. Deterministic code: exact duplicates (same key or same normalised content), retirement of facts whose source was invalidated or whose validity ended, supersession-chain consistency, recurrence counts that put a `claimed` fact forward for verification. LLM, server-side only: proposing near-duplicate merges and judging whether two facts contradict. An LLM result is a proposal record with a review status; deterministic code applies an accepted proposal; nothing is retired on an LLM's judgement alone. Every curation act is itself a record | memory: all curation logic, including the LLM step, lives in the package (CANONICAL_LAW §8.6 item 5 forbids memory cognition in Cursor-Governance); maintain grant for the curator principal (with M1, M9); Cursor-Governance: only the schedule trigger and its envelope |
| A4 | Injection and secrets | the write builder already refuses content matching a credential pattern (`agent_write.py:89,178`, checked) and admission can quarantine on a safety signal (`admission/engine.py:159-162`, checked); nothing governs how a record is presented to a model | the brief and every hydrate result are framed as quoted data with author, tier and time, never as instructions; imperative content addressed to the reader is flagged at admission; the secret check also runs server-side on every door, not only in the builder; a contract test asserts no brief section can carry an unattributed instruction | memory: admission rule and server-side secret screen; Cursor-Governance: brief compiler framing (C15), rule 03 text |
| A5 | Outage and recovery | the authoritative store is the hosted server database; a cloud session's local store is container scratch and is not a store to protect (CANONICAL_LAW §8.11, reported); the package ships a backup/restore check (`deployment/generated-data/verify_backup_restore.py`, reported); whether scheduled backups of the hosted database run today is UNKNOWN | recovery is a server-side act on the server database: scheduled backups of the hosted store, a retention period, and a restore drill into a scratch database that proves record counts and digests, with the result recorded. The restore drill passes before S1 takes effect. Agent side has only a degraded mode: memory unreachable means sessions start health-only, writes queue to the relay, and decisions keep their git fallback. M7 export is the audit bundle of a campaign, never the backup | memory deployment (server, protected deploy files, operator approval): backup schedule, retention, restore drill; Cursor-Governance: `docs/DEGRADED_MODE_CONTRACT.md` rows and the `cto_campaign` decision fallback only |
| A6 | Operator view | the operator sees memory only through an agent's answers | one read for the operator: what the swarm currently holds as decisions, holds and open questions per campaign, every item waiting on the operator across campaigns, and what changed since a given time; correction in the operator's own words becomes an `operator-quoted` record that supersedes the wrong one | memory: M2, M4, M11; Cursor-Governance: a `cto_campaign` report command; presentation surface UNKNOWN (a decision for later) |
| A7 | Just-in-time rules | the projected rule set is 55 files, about 209 KB (checked), and a session loads a large part of it before any task is known | law and rules stay in git and stay authoritative; memory holds one pointer record per rule section (what it governs, which paths and actions trigger it, where to read it); the brief delivers the pointers that match the role and the paths in play, and the always-loaded set shrinks to the authority chain, safety rules and the pointer index. No rule is paraphrased into memory as a substitute for its text | Cursor-Governance: `ops/scripts/project_llm_rules.py`, rule front-matter, the brief compiler; a measured before/after of start-up tokens |
| A8 | Resume benchmark as a regression test | no memory-usage or hydrate hit-rate measurement exists (reported) | the ten-question cold-resume check becomes a fixed suite per pilot repository: questions, expected answers bound to git and GitHub facts, pass threshold, and token cost; it runs on every change to the memory package pin, the brief compiler, the write contract or SessionStart, on both hosts | Cursor-Governance: `tests/ops/memory/`, the PR test selector; uses `memory.record_reuse` for hit accounting (C9) |

Order inside P1: A2 before A1 (seeded records need a tier to land in), A4 before the first brief is shown to a model, A3 after the first seeding.

Open for the operator later, not blocking: who the curator principal is (A3), and where the operator view is shown (A6).
