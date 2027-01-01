# L9-SCU-OPERATIONAL-CONSUMPTION-01: lane spec

Strategic Capability Utilization, operational consumption. One builder lane in
`Quantum-L9/Cursor-Governance`; every other repository is read-only. This is not the
December Semantic Capital Utilization campaign (`docs/campaigns/scu-2026-12/`), and
it builds none of the SCU Node in `docs/roadmap/Strategic-Capability-Utilization/`.

## The gap

The capabilities existed and nothing connected them to behaviour at the moment they
mattered (reconnaissance at `205a232`):

- No hook read `AskUserQuestion` or the agent's closing text. Vault-first was wording
  in a skill and a rule.
- `~/.claude/l9/skill-usage.jsonl` recorded a Skill or Context7 call when it was
  attempted, with no time and no outcome. A `capability_bind.py` or
  `topology_query.py` run left no record. Recommended and invoked were never joined.
- `bootstrap_capability_preflight.sh` printed fixed doctrine and named no route.
- The secrets route matched only the vault's own vocabulary: "I need an API key for
  Sonar" reached no skill.

## What this lane adds

| Piece | File |
|---|---|
| Evidence and obligations (one module) | `ops/autonomy/capability_evidence.py` |
| Check at `AskUserQuestion` and first new source file | `environment/agents/adapters/claude-code/hooks/capability_utilization_pretool.py` |
| Recording and plain-text check at Stop | `environment/agents/adapters/claude-code/hooks/capability_utilization_stop.py` |
| Routes at SessionStart | `bootstrap_capability_preflight.sh` (four lines) |
| Credential need reaches `l9-secrets`; no repeat of an invoked skill | `skills/AUTONOMY_MANIFEST.yaml`, `user_prompt_skill_router.py` |
| Report | `ops/scripts/capability_utilization_report.py` |

Reused, not rebuilt: the hook launcher and its timing ledger, the settings template
and its reconciler, the skill router and registry, `capability_bind.py`,
`vault_http.py`, `topology_query.py`, the transcript readers in
`ops/autonomy/operator_merge_instruction.py`, and the existing usage log.

## Decisions

1. **Evidence comes from the transcript, not a PostToolUse recorder.** The host fires
   no PostToolUse hook for a command that exits non-zero, and an unbound `--check`
   exits 1. A recorder there would miss the "unavailable" answers. The transcript is
   read only at a decision boundary and once per Stop, so it adds nothing per command.
2. **Observers, not gates.** Both hooks deny when they run. When one cannot run, the
   call proceeds: a utilization check must not become a new way for a session to be
   unable to ask a question or write a file. The launcher's gate table is unchanged.
3. **Bounded.** Two denials a credential name, one for the reuse check, two Stop
   blocks a session, each obligation raised once. After that the action is released
   and the release is recorded.
4. **No status at SessionStart.** The secrets receipt of an earlier bootstrap in this
   container still said `IDENTITY_ABSENT` while the live check bound from Infisical.
   The preflight names the command and says its output is the status.
5. **Not enforced: "the router recommended a skill and it was not invoked".** Blocking
   on it would force discretionary work. The report counts it.

## Seams outside this lane's write paths

| Seam | Owner | What is missing |
|---|---|---|
| S1 | #2376 (`ops/secrets/session_start_secrets.py`, SessionStart bootstrap) | A workspace's `.l9/session/secrets-plane.json` can hold a failed bind from an earlier bootstrap while the identity is present. Evidence in EVIDENCE.md. |
| S2 | Topology lane (`ops/scripts/topology_query.py`) | `find` always calls GitHub before searching and leaves no record of a query. An offline `find` over the cache would let the reuse check run with no network. |
| S3 | `ops/autonomy/local_execution_gate.py` | A command whose first word is a quoted variable (`"$PY" script.py`) is refused as `GATE_WRAPPER_UNPARSEABLE`. A fresh agent and this lane both hit it running the vault check. |
| S4 | `Quantum-L9/.github` | L9-SCU-001 is approved for admission and not admitted. Nothing here cites it. |
| S5 | Claude Code host | No `agent_id`-scoped transcript is given to a hook, so a native subagent's own vault or Topology call is not visible to the parent session's evidence. Cost: one bounded denial. |

## Seams, 2026-12-31

| Seam | State |
|---|---|
| S1 | Not re-observed in this session: its secrets receipt read `ok`. Open with its owner. |
| S2 | Open: `find` still calls GitHub first and has no offline mode. The graph is now a second reader (#2479), so the reuse check no longer depends on `find` alone. |
| S3 | Not re-observed: commands here used a plain interpreter path. |
| S4 | Unchanged: L9-SCU-001 approved, not admitted. Nothing here cites it. |
| S5 | Unchanged. |
| S6 | New. Owner: operator, by Constellation.Gate `docs/runbooks/l9-deploy-go-live.md`. The production caller key for `l9-ops-session` is not issued, so `topology_ceg.py ask|dependents` answers `CEG_UNAVAILABLE` in every production session. Staging answers. |
| S7 | New. Owner: environment. An ordinary session started without `Quantum-L9/l9-state` cannot install the State client, so its State hooks skip. The remedy is `session_state.py` `_client_remedy`; the installer now prints the refusal. |
| S8 | New. Owner: `Quantum-L9/l9-command-center`. The collector reads GitHub and State and no machine-local file. `capability_utilization_report.py --aggregate` prints the counts-only document (`l9.capability-utilization-aggregate/v1`); nothing publishes it where the collector can read it. Until then adoption across machines is UNKNOWN. |
| S9 | New. Owner: skill routing (`ops/skill_routing/route_prompt.py`, `skills/l9-claude-code-deepseek`). The description fallback scores one phrase three ways: "Claude Code session" gave 5 + 3 + 3 + 6 = 17 and forced `l9-claude-code-deepseek` on a campaign prompt. Counting the phrase once still leaves 9 against a threshold of 8, and `test_description_fallback` pins that one trigram routes. Repro: `ops/skill_routing/resolve.py --prompt "... across ordinary Claude Code sessions"`. |

## Seams added by the second slice

| Seam | Owner | What is missing |
|---|---|---|
| S10 | Closed 2026-12-31, not needed | Operator ruling: the capability layer lives above the skills. The guide is in the always-loaded rule `rules/97-graph-layer-boundary.mdc`; skills inherit it and carry no pointer or copy |
| S11 | Domain operationalization lane (`ops/autonomy/topology_ceg.py`) | `UNKNOWN_REPOSITORY` for a subject carried inside another publication unit (finding D3) |
| S12 | Packet producer and lowering tool | Non-decorator HTTP and MCP surfaces, and config-file version pins, are not in the graph (D4, D5) |
| S3, restated | `ops/autonomy/local_execution_gate.py` | A loop over a reader with a shell variable is refused, which pushes a session to a wrapper script that the evidence classifier cannot see (D2) |

L9-Ops-MCP #59 (release) and #68 (production feed) are open and held by their owner;
production reads wait on them and on S6.

## Where later intelligence would be read (prepared, nothing built)

| Factory stage | Consumer that exists in this repository | Reads today | Would read later |
|---|---|---|---|
| Strategic planning | Planner mode, `ops/autonomy/planner_ceg.py` | `frontier` over the admitted Plan | Ranked intervention opportunities |
| Architecture, specification | `l9-global-architect`, `l9-architecture-expression` | The organization reads, through the always-loaded rule | Provider and reuse candidates, missing primitives |
| Foundation admission | `l9-projection-admission` | Nothing from the graph | Consumers of a changed semantic, once pins are lowered (S12) |
| Compilation, birth | `skills/l9-architecture-expression/scripts/native_compiler_bridge.py`, the birth runner in its own repository | Pinned compiler only | Known blockers, realization readiness |
| Coding | Coding Agent mode, `ops/autonomy/capability_evidence.py` | `dependents`, `ask`, `find`, measured | High-leverage interventions, existing repairs |
| CI | The defense pack reader at SessionStart | The active pack | Failure correlation across a shared surface |
| PR remediation | `l9-pr-remediation` signals ingest | PR checks and threads | Shared dependency surface, repair history |
| Deployment, production | Command Center reader (`l9-command-center` MCP) | Services, deployments, failing workflows | Runtime dependencies, consumption (S8) |

## S8 design proposal: counts that reach Command Center (2027-01-01, nothing built)

From the Command Center builder's reading of the collector and State, and this lane's
reading of the hooks. Facts this repository can check were checked on main `cd755b40`:
the session and lane State schemas are closed (`additionalProperties: false`), and the
router's receipt has four statuses.

**Proposal.** One State record per repository and day, under a new schema, holding one
slot per writer. Counts only.

| Part | Design | Why |
|---|---|---|
| Place | State, read by the collector through Gate | The collector already reads State and no machine-local file |
| Schema | A new schema ref in `governance/cto-mode/state/schemas/`. No admitted type fits: the session and lane schemas are closed, `holds` and `blockers` are read by successors as real holds, and State's generic type holds one integer | A schema file cannot be edited in place; a new ref needs an l9-state release after 0.1.4 |
| Grain | One record a repository a day; a writer replaces only its own slot with its totals so far, under a random key that is not a session id | A repeated write never counts twice; two sessions writing at once do not overwrite each other |
| Concurrency | State refuses a write on an old revision; the writer reads again and retries | Existing behaviour of the State backend |
| Size | A packet is at most 262,144 bytes. At about 2 KB a slot that is about 100 writers a day; a busier repository needs parts | One growing record nearly hit the limit on 2026-12-31 |
| Content | Per capability: recommended, invoked, consumed, effective. Enforcement by kind. Hook latency as counts per time range, because medians cannot be added. `declared` is a maximum, not a sum. Router outcomes: routed, no_route, disabled, degraded | No session id, workspace, subject, key or prompt text |
| Writer | The Stop hook that already harvests, once a stop, fail-soft: when State cannot be reached nothing is written and nothing is blocked | No new hook, no new client |
| Reader | Metrics `agents.capability_use`, `agents.enforcement`, `agents.hook_latency`, each with the limit "only sessions that reported". Until the record exists they stay under "not measured", never zero | Owner: `l9-command-center` |

**Before anything is written, the hooks must count two things they do not count today.**

1. Prompts that got no route. The Claude router logs recommendations only, and the
   Cursor router keeps only the last receipt of a conversation, so a wrong-route rate
   cannot be computed. A counts-only row per router outcome, without prompt text.
2. A real graph read whose output is piped into another command. The reader's status
   document is cut off, the call is recorded with an unknown outcome, and the filter
   added in #2501 then drops it (EVIDENCE.md D6). Together with reads made through a
   wrapper script (D2), the graph count is a floor, not a total. The sound repair is for
   the reader to leave its own counts-only record of each read, so that neither the
   command text nor its output has to be parsed.

**Order and owners.**

| Step | Owner | Needs |
|---|---|---|
| 1. Counts in the hooks (router outcomes; the reader's own record) | Cursor-Governance | Nothing external |
| 2. The schema file and the writer in the Stop hook | Cursor-Governance | Step 1 |
| 3. Admission of the schema | l9-state, next version | The operator's word for the release |
| 4. The three metrics and the agents view | l9-command-center, version after 0.5.1 | Step 3; the operator's word for the release |

**Not proposed.** Per-session records that the collector sums: it reads records by name
and cannot list them. Writing into `holds` or `blockers`. Any prompt text or identifier.
