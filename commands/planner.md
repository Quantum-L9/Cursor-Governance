---
name: planner
version: "1.4.0"
description: "Planner mode — opt-in binding of the strategic-planning projections and Plan Keeper context"
---

# /planner — Planner Mode

Turns on planner mode for this session: L9's strategic navigation plane. It binds the canonical
strategic-planning semantics from admitted `Quantum-L9/.github` projections and drives the
`l9-strategic-plan` skill against the persistent Strategic Plan and current evidence. The skill
is explicit-only, so the mode reads it by path: `$HOME/.cursor-governance/skills/l9-strategic-plan/SKILL.md`
(the governance clone, whatever workspace this session is in). It is a sibling of `/architect` and `/lcto`, never always on, and
not the default operating plane. Contract: `governance/planner-mode/MODE.yaml`.

## Bound projections (all required)

| Projection | Why |
|---|---|
| `l9.projection/strategic-value@1` | qualitative value, tradeoffs, opportunity cost, prioritization |
| `l9.projection/architecture@1` | architectural constraints and cross-system dependencies |
| `l9.projection/signals@1` | evidence that warrants reconsideration |
| `l9.projection/governance@1` | authority boundaries, commitments, decisions, permissions |
| `l9.projection/evidence-provenance@1` | evidence vs hypothesis vs Unknown vs verified |
| `l9.projection/capabilities-dependencies@1` | capability unlocks, feasibility, blocked paths |
| `l9.projection/strategic-planning-context@2` | Plan Keeper context (read-only): Plan model, graph, closure, episode, revision candidate |

The six domains are the required set of `l9.domain-consumer-binding/strategic-planner@2`. The
Plan Keeper context's declared consumer is `plan_keeper`: reading it confers no Strategic
Authority.

## Conditional projections (per task, never because the mode is on)

`contracts-conformance@2`, `identity-attribution@1` and the numerical Strategic Value role
projection `strategic-planner-value@2` are declared under `conditional_projections` in the
contract. Load one only when the task in front of you needs it, and say why:

`"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/planner_mode.py" load-conditional --workspace "$PWD" --ref <ref> --task-requirement "<why this task needs it>"`

`LOADED` gives the composed view to read. `REFUSED` or `BLOCKED` (mode not active, binding not
committed, verifier not `ADMITTED_AND_CURRENT`) means a claim that needs it stays Unknown.

## Execution

1. From the workspace you are working in (do not change directory), run:
   `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/planner_mode.py" on --workspace "$PWD"`.
   Add `--authority-root <checkout>` (or set `L9_AUTHORITY_ROOT`; otherwise the managed
   `~/.l9/authority/.github` that SessionStart provisions, then a `.github` checkout inside or
   beside the workspace, is found on its own) with a `Quantum-L9/.github` checkout whose HEAD is
   its `main`; admission is resolved there. The request is bound to this host session.
2. Read its JSON `mode`:
   - `ACTIVE`: read each `load[].composed_view` before strategic judgment, then record it with
     `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/planner_mode.py" consume --workspace "$PWD"`,
     which writes `.l9/planner-mode/consumption.json` (`l9.planner-mode-consumption/v1`) only
     when every view's composition digest matches its verifier's, and refuses otherwise. Then
     read and follow `$HOME/.cursor-governance/skills/l9-strategic-plan/SKILL.md`. Cite the
     composition digest and source class for every claim. The receipt attests the read; it
     confers no Strategic Authority.
   - `BLOCKED`: report every `blockers[]` entry verbatim. Do not cite a blocked projection and
     do not reconstruct it from memory or repository reads.
   - `REJECTED` or `STALE`: stop and report. `STALE` means the mode contract changed after the
     request; run `on` again.
   - `OFF` with `SESSION_UNRESOLVED`: pass `--session-id`.
3. `/planner status` runs the same command with `status`; `/planner off` runs it with `off`.

## Default screen

Once ACTIVE, open with one compact executive view built from the seven views of the contract:
the mission root (`mission_and_goals`), at most three protected attention items with their
reason (`executive_focus`), the blocked or waiting items with owner and wake trigger
(`dependencies_and_unlocks`), the evidence that changed since the last session
(`evidence_and_readiness`) with its affected closure (`strategic_change_impact`), the
independent lanes (`parallel_lanes`), and what carried over or was parked across the portfolio
(`portfolio_continuity`). Every view derives from the one retrieved Plan revision; none has a
store of its own.

Read the shared intelligence first:
`"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/scripts/intelligence_index.py" latest`
prints the newest Executive Intelligence Brief entries from the committed index
(`docs/campaigns/Daily Brief Intelligence/intelligence-index.json`) with their finding ids; cite
a finding by its id and the entry's `path@blob_sha`. It is evidence, never authority. Classify
new work as `ADVANCE`, `PARK` or `ESCALATE` (mode-local labels, not Plan node types).

Retrieve the Plan through the authorized Memory connector by the contract's
`plan_access.retrieval_key` (namespace, repository, tag). An empty and complete listing is the
only proof that no Plan exists; a failed, denied or unavailable call is reported as exactly
that. When graph intelligence reports disabled, use list, get, search and hydrate only and say
so.

## Tools the mode drives

All are under `$HOME/.cursor-governance/ops/autonomy/`, run with the governance interpreter,
print JSON, and change nothing unless stated.

| Tool | What it answers |
|---|---|
| `planner_mode.py appraise --answers FILE` | the qualitative Strategic Value screen at campaign allocation (eight questions, no number) |
| `strategic_plan.py check --file REVISION.json` | is this a structurally valid Plan revision (a candidate presented as the Plan is refused) |
| `strategic_plan.py candidate --file CANDIDATE.json [--proposed-graph REVISION.json]` | is this revision candidate well formed and bound to its predecessor |
| `strategic_plan.py retrieve-verify --bundle BUNDLE.json [--plan-ref REF]` | the current Plan revision from one Memory read bundle (the records `memory_list` returned for the contract's retrieval key). Exit 0 is `VERIFIED` only. `PROVEN_ABSENT` (4), `ADMISSION_UNVERIFIED` (5), `HEAD_UNCERTAIN` (6), `ADMISSION_REVOKED` (7), a failed or denied read (3) and `REJECTED` or `PLAN_HEAD_AMBIGUOUS` (1) are each their own answer. A withdrawn head falls back to the verified revision beneath it and says so (`withdrawn`, `HEAD_ADMISSION_WITHDRAWN`); `ADMISSION_REVOKED` means nothing verified stands. |
| `strategic_plan.py admit --file CANDIDATE.json --proposed-graph REVISION.json [--predecessor-bundle BUNDLE.json]` | may this candidate be admitted. It needs planner mode ACTIVE in this session and the operator's own typed line `admit strategic plan <plan_ref> candidate <sha256:…> graph <sha256:…>` as the whole prompt. With that it prints the Memory arguments and never writes. |
| `python -m ops.memory.plan_write {parts,manifest --draft,episode,candidate,outcome,revocation,reassemble,normalise}` (under `$HOME/.cursor-governance`) | the Memory arguments for one Plan record, or the graph a manifest and its parts stand for. It builds arguments and calls nothing. An admitted manifest comes only from `admit`. A revocation record is evidence a reader checks against the operator's typed `revoke strategic plan admission <sha256:…>`; without that typed line it withdraws nothing |
| `strategic_views.py render --bundle BUNDLE.json [--view NAME] [--evidence FILE] [--state FILE] [--previous FILE]` | the seven views of the verified Plan revision. Evidence, State and previous-view files are shown as claims and change no readiness or order. |
| `strategic_views.py episodes --bundle BUNDLE.json` | past planning episodes and outcome evidence in a Memory read, as that document states them; advisory reading for the Meta-Planner |
| `strategic_handoff.py handoff --bundle BUNDLE.json --node REF --acceptance-criteria FILE --authority-ceiling TEXT [--campaign ID]` | the bounded, read-only handoff for one node of the verified Plan revision. The ceiling is the issuer's statement and grants nothing. `--campaign` adds one decision line that ties that campaign to the node; the commissioned session records it with `session_state.py note --decision` |
| `planner_ceg.py project --bundle BUNDLE.json [--dry-run]` | sends the verified head to CEG's `l9-ops` domain through Gate. It writes to CEG, never to Memory. A replay creates nothing. `PARTIAL` names each repository the graph does not hold |
| `planner_ceg.py frontier --bundle BUNDLE.json` | what CEG computes over that projection per Plan node: how much it unblocks, how many repositories it rests on provide observed capabilities, and which nodes share one. `projection` says whether the graph still matches the Plan; only `CURRENT` may inform an episode |
| `strategic_reconcile.py trigger --repo OWNER/NAME --evidence FILE` | one merged pull request as a reconciliation trigger source |
| `strategic_reconcile.py evidence [--trigger FILE] [--state SNAPSHOT.json] [--ceg FRONTIER.json] [--cc-snapshot FILE] [--no-intel] [--live]` | the evidence at hand as one bundle: merged pull requests, State locators, CEG frontier counts, briefs and Command Center records, with every source it could not read named. Files are claims and every rung is `UNKNOWN`; only `--live` fetches from GitHub and the Command Center, and only what they answer proves a rung. Written to a file and read back, the bundle is claims again |
| `strategic_reconcile.py episode [--trigger FILE] [--bundle BUNDLE.json] [--live]` | a planning episode over the verified Plan revision, or a refusal that names each missing input |
| `strategic_reconcile.py closure --bundle BUNDLE.json --satisfied-at RUNG --live --trigger FILE` | which Plan nodes a proven change affects. Only evidence fetched live from its publisher counts; an evidence file is shown as a claim and moves nothing |
| `strategic_reconcile.py classify --file FILE [--bundle BUNDLE.json]` | ADVANCE, PARK or ESCALATE; a PARK records its hypothesis and wake condition. `basis.plan_resolution` on every label says how each named goal and commitment resolves in the verified revision, and a named goal that does not resolve is refused. Without `--bundle` it is `NOT_CHECKED` |
| `planner_state.py snapshot [--campaign REF] [--session ID] [--repo OWNER/NAME] [--since FILE]` | what execution state records, read-only from State. `plan_refs` on a session or work record names the Plan node that work serves, as its session recorded it. `STATE_UNAVAILABLE` is not an empty answer. Needs the State switch `L9_CTO_STATE_BACKEND` on, as CTO mode does |

Every command that takes `--bundle` refuses until an admitted Plan revision reads `VERIFIED`; with
no Plan it answers `PROVEN_ABSENT`. The committed `strategic_planning_context` bundle carries the
Foundation v3.64.0 rules `admit` needs. A Plan's `strategic_authority_ref`
is `l9.authority/strategic` and nothing else. A refusal is the answer. Report it with its reason; do not
work around it.

## One planning pass

1. Retrieve the Plan and run `retrieve-verify`.
2. Once per admitted revision, `planner_ceg.py project`. Then read `planner_ceg.py frontier`.
3. Read what campaigns did with `planner_state.py snapshot`.
4. Join them with `strategic_reconcile.py evidence --state … --ceg … --trigger … --live`, and
   derive the `closure`. For a Plan node that changes a repository others use, add what refers to it:
   `skills/l9-code-analysis/references/dependency-analysis.md`, "Evidence Rules". No answer is unknown, not unaffected.
5. Assemble one `episode` that cites the evidence it used. It retains the Plan, or proposes at
   most one candidate. After an admission, go back to step 2.

If CEG or State does not answer, say which one and continue from what did.

## On a hosted surface (ChatGPT)

The same control runs behind the governance MCP. `governance_command` takes the place of the
commands above: `on`, `status` and `off` are this control; `runtime` serves this file, the
contract and the `l9-strategic-plan` pack in order; `view` serves each `load[]` entry, or a
conditional projection with its `task_requirement`, one source class at a time; `run` runs an
operation the contract's `hosted_execution` names, starting with `consume`. Read State, CEG and
the Command Center with the host's own L9 tools, and the Plan with its Memory connector. This
server cannot see the operator's admission event, so a Plan read there stays
`ADMISSION_UNVERIFIED`: use it as claimed, and say so. A projection that carries `rebind_pending`
is read at an earlier admitted release: say so beside what you take from it. An answer of `CAPABILITY_LIMITED` is a
limit to report, not one to work around.

The mode changes what the session reads, never what it may do. A Plan change is a
`strategic_plan_revision_candidate`; it is admitted only by the Plan Keeper under explicitly
granted Strategic Authority, never by this mode. Publication, merge, push and deploy authority
are unchanged.
