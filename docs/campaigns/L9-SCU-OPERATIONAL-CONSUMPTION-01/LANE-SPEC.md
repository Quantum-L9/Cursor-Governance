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

## S8 step 4 proposal: the view in Command Center (2027-01-01, nothing built)

Steps 1 and 2 are done in this repository (#2555 merged; #2566 adds the schema and a
writer that is off). This section proposes what `l9-command-center` shows once State
holds the daily records. It is a proposal for that repository's owner. Nothing here is
built, and no release is asked for by it.

**What the collector reads.** One record a repository a UTC day: scope
`l9.capability-utilization/<owner>/<name>`, object `day.<YYYY-MM-DD>`, schema
`governance/cto-mode/state/schemas/capability-utilization-daily.schema.json`. It sums the
slots of a record, except `declared`, of which it takes the largest value. It reads
records by name, so it asks for the repositories it already lists, for today and the
six days before.

**The numbers, and the question each answers.**

| Metric | Number shown | Question it answers | Limit shown beside it |
|---|---|---|---|
| `agents.capability_use` | Per capability (vault, topology, graph, skills), a day: declared, recommended, invoked, consumed, effective | Is what we built being used, and where does use stop: never recommended, recommended and not run, run and no answer? | Only sessions that reported. `effective` means a blocked action went ahead after the capability answered; it is a floor |
| `agents.capability_use`, reads | Organization reads by who recorded them: reader, transcript | How much of the graph and packet use is certain? A reader row is the reader's own record; a transcript row was recognized in command text | Hosted graph tools are counted from the transcript only |
| `agents.enforcement` | Per obligation (credential request, unavailability claim, reuse discovery): deny, blocked, released, satisfied, unchecked, deferred | How often does a check stop an agent, and how often is it then satisfied by a real use? Released with no use is the false-positive signal | A denial is counted once a key; `unchecked` is a check that could not decide |
| `agents.enforcement`, router | Prompts by router outcome: routed, no_route, disabled, degraded | What share of prompts got no skill route, and is the router failing? | Claude Code only; the Cursor router is not counted |
| `agents.hook_latency` | Per hook, runs in each time range: under 100 ms, 250 ms, 500 ms, 1 s, and 1 s or more | What do the checks cost a session? | Ranges, not a median: medians cannot be added across writers |

One derived figure is worth a line of its own: for each capability, invoked divided by
recommended, shown only when recommended is at least 10 for the period. Below that the
two counts are shown and no ratio.

**What "unknown" looks like.** The view never shows zero for something it did not
measure.

| State of the evidence | Shown |
|---|---|
| No record for the repository and day | "not measured", with the reason "no session reported" |
| State could not be read | "unknown", with the collector's own error class; earlier days keep their values |
| The schema is not admitted, or the writer is off | "not measured: writer off" for every repository; this is today's state |
| A slot field is `null` (`declared`, `consumed`) | "unknown" for that cell, not 0 |
| A record exists and a count is 0 | 0, with the number of writers that reported beside it |
| A repository with a record on some days only | Those days; the others "not measured" |

Every figure carries the number of writers that reported and the snapshot digest, as
the other Command Center metrics do. Counts are of sessions that ran the hooks and
reached State. A session that could not reach State that day is missing, not zero.

**Not shown.** Any session, person, workspace, prompt, subject or repository path. A
ranking of agents or sessions. A score.

**What "switched on" needs, in order.**

1. The consumption lane's State work lands in `ops/autonomy/cto_state_backend.py` and
   `governance/cto-mode/state/consumer-contract.yaml`. Owner: that lane.
2. One line in `cto_state_backend.SCHEMAS` maps `capability_utilization_daily` to the
   schema file; if the kind is listed in `consumer-contract.yaml`, the set in
   `tests/ops/autonomy/test_cto_state_contract.py` gains it. Owner: Cursor-Governance,
   after 1. The schema file must not be reformatted: State admits it by the sha256 of its
   bytes, `7b9273be2573d5809aad1e6c926592032d066001b0273e3a3ea6675e8ab4102a`.
3. An `l9-state` release admits the schema by ref and that digest, and allows this
   consumer the scope prefix `l9.capability-utilization/`. Owner: l9-state. Needs the
   operator's word for the release.
4. One real write from one session against deployed State, with `ENABLED` set for that
   run only: the record is read back, a second stop with no new number makes no call,
   and a refusal is seen once and not retried that day. This is the first contact with
   real State; until it is done the scope prefix and the refusal shape are unverified.
5. `ENABLED = True` in `ops/autonomy/capability_counts_state.py`, by pull request.
   Owner: Cursor-Governance. From the next governance refresh each session writes at
   its stops.
6. The operator decides how long daily records are kept. Until then nothing deletes
   them and no period is stated.
7. `l9-command-center` adds the three metrics and the view above. Owner: that
   repository. Needs the operator's word for the release. Before it, the view says
   "not measured".

Steps 3, 6 and 7 are the operator's. Steps 1, 2, 4 and 5 are reversible: setting
`ENABLED` back to `False` stops every write, and the records already in State stay.

## Work register, 2027-01-02 (resumed; converged direction of 2027-01-01)

The converged direction keeps SCU as meaning plus default delivery. The dedicated SCU Node is
deferred and nothing here builds it. This register continues the campaign; it opens none.

| Obligation | Disposition | Evidence or blocker |
|---|---|---|
| L9-SCU-001 (S4) | **Admitted** in Foundation v3.70.0, 2027-01-02 | `Quantum-L9/.github#516`. v3.69.0 was admitted first by #517, because releases are decided in order. The bundles that select it are rebuilt at `3b27df0d` |
| Verified law reaches an ordinary session | Published | #2579. Cursor at SessionStart, Claude Code with the first tool result. Manus and ChatGPT name no delivery yet |
| Rules 00, 07, 09, 91 agree with a justified choice | Published | #2581 |
| What was chosen, and what each count proves | Published | #2580. `capability_evidence.py choice` and `result`; `choices` and `claims` in the report |
| S13, currency check and the source join selector | **Parked**, owner `Quantum-L9/.github`; not ours to change | Read again at `.github@21c9b321`: `auditor-execution@2` and `strategic-planner-value@2` still select `$.invariants[?(@.id in $sources.contracts[*].source_invariants)]`, and `select_payload` still refuses it; its own test pins the refusal (`test_reference_closure.py`). Any change to `semantics/invariants.yaml` therefore turns both bundles UNRESOLVED and `--apply` skips them. Workaround: rebuild them with `produce_projection_bundle.py`. **Restart:** that evaluator reads the selector |
| SCU-I, scoped intent in ordinary work (planner handoff) | Exists, **not exercised** | `strategic_handoff.py` cuts one node for one campaign and `session_state.py hydrate` prints the recorded line to each participant. Memory holds an admission record for a Plan revision (2026-12-27), so what is missing is the act: a `/planner` session cuts the node for a campaign. A coding agent receives only that handoff and does not read the Plan. With no handoff, `rules/00-global.mdc` has the agent say there is no Plan link |
| S6, production graph key | **Closed** | `topology_ceg.py dependents Quantum-L9/Cursor-Governance` answered `status: OK`, `gate: prod` from an ordinary session, checked again 2027-01-02 13:37 UTC |
| S8, daily counts to State | **Parked**, owner `Quantum-L9/l9-state` | The schema `capability-utilization-daily` (`7b9273be...`) is in the tree of neither `l9-state` main (`8b444b7b`), v0.1.4 (the latest release) nor the open 0.1.5 release branch (`2720efe7`, l9-state#168). The writer stays off (`ENABLED = False`). **Restart:** an l9-state release after 0.1.5 that admits the schema; then the `SCHEMAS` line and the switch, as listed above |
| S9, router phrase counted three times | **Closed** by #2548 (`cd755b40`) | `resolve.py` on a prompt with "across ordinary Claude Code sessions" answers `no_route`, 2027-01-02 |
| S11 (D3), subject inside another unit | **Parked**, owner the domain lane that owns `topology_ceg.py` | `dependents` still has the `UNKNOWN_REPOSITORY` answer. #2575 is open, holds the file and does not touch that answer. **Restart:** #2575 lands. Until then read `UNKNOWN_REPOSITORY` as `NOT_OBSERVED` |
| D2 and D6, reads that were not counted | **Closed** by #2555 (`5884a41b`) | The readers record their own reads. Two piped reads on 2027-01-02 each left a row with `source: reader` |
| S3, a quoted variable or `$HOME` path is refused | **Closed** for the loop form, **parked** for `$HOME`; owner: execution gate | Observed 2027-01-02 at `bfd9ab41c`: a loop over literal values whose variable is an argument passes the execution gate. A command word taken from a variable that was set from `$HOME` is still refused (`GATE_WRAPPER_UNPARSEABLE`), by ruling. Workaround: write the path in the command itself, as in `"$HOME/.cursor-governance/.venv/bin/python" script.py`. **Restart:** a ruling that allows `$HOME` |
| S12 (D4, D5) | Open, owners: the packet producer and the lowering tool | Not checked again in this lane |
| Does receiving the law change what a session does? | **Delivered, effect not proven** | Lane SCU-WITNESS, EVIDENCE.md "Law witness": inconclusive. All eight runs reused the existing code, and two of the four control runs were contaminated |
| Agent access through L9-Ops-MCP | Waits for route parity | Owned by STATE-CONSUMPTION-CONVERGENCE. Nothing here selects a route. Hosted graph reads are already recognised as evidence (`capability_evidence.py` `_MCP_GRAPH_RE`) |

### Recording a choice

    capability_evidence.py choice --subject NAME --chose OPTION [--provider REF] [--rejected OPTION=REASON]...
    capability_evidence.py result CHOICE_ID --result qualified|failed|abandoned --by REF

Options and reasons are fixed words; prose is refused, because the reasoning belongs in the
pull request or in `session_state.py note --decision`. It is voluntary, nothing blocks on it,
and routine work records nothing. The daily State schema is closed and does not carry choices.
