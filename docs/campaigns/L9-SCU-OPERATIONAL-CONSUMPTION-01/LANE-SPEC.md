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
| S10 | The owners of `l9-global-architect`, `l9-coding-agent`, `l9-pr-remediation` and `governance/cto-mode/MODE.yaml` | A pointer from each pack's reconnaissance step to `skills/l9-code-analysis/references/dependency-analysis.md`. Each is a pack release in its own lane. Until then those modes get the routes from SessionStart only |
| S11 | Domain operationalization lane (`ops/autonomy/topology_ceg.py`) | `UNKNOWN_REPOSITORY` for a subject carried inside another publication unit (finding D3) |
| S12 | Packet producer and lowering tool | Non-decorator HTTP and MCP surfaces, and config-file version pins, are not in the graph (D4, D5) |
| S3, restated | `ops/autonomy/local_execution_gate.py` | A loop over a reader with a shell variable is refused, which pushes a session to a wrapper script that the evidence classifier cannot see (D2) |

L9-Ops-MCP #59 (release) and #68 (production feed) are open and held by their owner;
production reads wait on them and on S6.

## Where later intelligence would be read (prepared, nothing built)

| Factory stage | Consumer that exists in this repository | Reads today | Would read later |
|---|---|---|---|
| Strategic planning | Planner mode, `ops/autonomy/planner_ceg.py` | `frontier` over the admitted Plan | Ranked intervention opportunities |
| Architecture, specification | `l9-global-architect`, `l9-architecture-expression` | Nothing from the graph (S10) | Provider and reuse candidates, missing primitives |
| Foundation admission | `l9-projection-admission` | Nothing from the graph | Consumers of a changed semantic, once pins are lowered (S12) |
| Compilation, birth | `skills/l9-architecture-expression/scripts/native_compiler_bridge.py`, the birth runner in its own repository | Pinned compiler only | Known blockers, realization readiness |
| Coding | Coding Agent mode, `ops/autonomy/capability_evidence.py` | `dependents`, `ask`, `find`, measured | High-leverage interventions, existing repairs |
| CI | The defense pack reader at SessionStart | The active pack | Failure correlation across a shared surface |
| PR remediation | `l9-pr-remediation` signals ingest | PR checks and threads | Shared dependency surface, repair history |
| Deployment, production | Command Center reader (`l9-command-center` MCP) | Services, deployments, failing workflows | Runtime dependencies, consumption (S8) |
