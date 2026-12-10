# SV-ACTIVATION: how `strategic-value@1` is activated

Lane: SV-ACTIVATION (campaign 12-10-26 autonomy, docs 03 and 05: activation, not development).
Builder session: swarm child of CTO `session_01X2K62G4gz7eGteAusXJhge`.
Authority checkout: `Quantum-L9/.github` at `55eb7aadb9b0e1ea39e67e8ad6a7cfc04fce20ed`
(non-shallow, HEAD == origin/main). Coding-agent mode ACTIVE, bundle `@acbd296b0714`.
Base: `origin/main` @ `2bb7d4a20d9f85264811c12964d6add5afaa6f79`.

## Determination: (a), no contradiction

There is no required-versus-conditional clash between a Cursor-Governance consumer and
`.github`. Nothing goes to CTO-Foundation.

- `strategic-value@1` is **conditional** wherever `.github` binds a host or a general skill:
  `cursor@1` (`semantics/domain_consumer_bindings.yaml:182-183`), `gar@1` (`:120-121`),
  `coding-agent@1` (`:218-219`), `claude-code@1/@2` (`:280-281`, `:307-308`) and `manus@1` (`:93-94`).
  Cursor-Governance mirrors each of these as conditional, or does not bind the projection at all.
- `strategic-value@1` is **required** where `.github` binds the strategic-planning consumer:
  `strategic-planner@1` (`:143`) and `simple-plan@1` (`:243`). `.github`'s operator role views also
  list it in `global_profiles` for the planner (`strategy/alignment/agent_views.yaml:42`), the CTO
  (`:107`) and the architect (`:140`), but not for the coding agent (`:159-162`).
- `explicit_task_requirement` means "The current task explicitly requires the domain's
  semantics" (`domain_consumer_bindings.yaml:65-66`). A conditional domain "activate[s] only
  under a declared activation condition" (`:36`), and a binding "grants no permission" (`:33`).

So the opt-in modes `/planner`, `/architect` and `/lcto` are explicit, named activations
(`governance/host-bindings/cursor.yaml:41` `manual_bindings`; `:105` "its activation must be named").
Each mode binds `strategic-value@1` as required from a consumer that `.github` itself marks as
requiring it: `strategic-planner@1` for planner and architect, and the CTO role view for the CTO.
Loading a projection selects meaning and grants nothing (`:33-34`), so a mode that binds it is
not an authority expansion (L9-AUTH-001, `l9.contract/authority-boundary@1`). It is also no
weakening of `.github` law (L9-MONOTONIC-001). On the host default the projection stays
conditional, exactly as `cursor@1` declares.

The operator's observation is accurate: the Cursor host binding and GAR make Strategic Value
conditional. That is the canonical design, not drift. A role that needs Strategic Value reaches it
through its mode or an explicit activation, as shown below.

## Inventory

| Consumer | CG coordinate | CG activation | `.github` entry it mirrors | Match |
|---|---|---|---|---|
| Cursor host default | `governance/host-bindings/cursor.yaml:91-94` (comment `:84-90` added) | `explicit_task_requirement` | `cursor@1` `domain_consumer_bindings.yaml:182-183` | exact |
| Claude Code host default | `governance/host-bindings/claude-code.yaml:27-31,59-63` | not bound (`canonical_binding_ref: null`, owner decisions 2026-11-12 and 2026-11-20) | `claude-code@2` `:307-308` conditional | narrower; reachable via `manual_bindings` `:48` |
| Manus host default | `governance/host-bindings/manus.yaml:31-32,56-57` | not bound (`canonical_binding_ref: null`) | `manus@1` `:93-94` conditional | narrower; reachable via manual bindings |
| Planner mode | `governance/planner-mode/MODE.yaml:68-70` (basis `:46-48`), `ops/autonomy/planner_mode.py:49` | required | `strategic-planner@1` `:143` required; planner view `agent_views.yaml:42` | exact |
| Architect mode (GAR + strategic planner) | `governance/architect-mode/MODE.yaml:78-80` (basis `:44-57`), `ops/autonomy/architect_mode.py:146` | required | `gar@1` `:120-121` conditional ∪ `strategic-planner@1` `:143` required; architect view `agent_views.yaml:140` | required by the union `MODE.yaml:44` declares |
| CTO mode | `governance/cto-mode/MODE.yaml:80-82` (decision `:47-50`), `ops/autonomy/cto_mode.py:1042`, `commands/lcto.md:49` (note added `:51`) | required | no domain consumer binding for the CTO role; CTO view `agent_views.yaml:107` lists it | consistent |
| Coding-agent domain binding | `governance/authority-bindings/coding-agent-domain-binding.yaml:46-47` | conditional (digest pin); bundle `materialized: false` | `coding-agent@1` `:218-219` conditional | exact |
| Coding-agent mode | `ops/autonomy/coding_agent_mode.py`, `governance/coding-agent-mode/` | not bound (loads `coding-agent-execution@1` only) | coding-agent view `agent_views.yaml:159-162` omits it | consistent |
| Auditor mode | `ops/autonomy/auditor_mode.py`, `governance/auditor-mode/` | not bound | none | n/a |
| Projection binding | `governance/projection-bindings/strategic-value.yaml:17-34` | (the binding itself; no activation) | `l9.projection/strategic-value@1`, `projection_profiles.yaml:3077` | n/a |
| Producer | `tools/authority/produce_projection_bundle.py:97-98`, `.github/workflows/l9-projection-bundle-trusted-replay.yml:97` | (bundle production) | n/a | n/a |
| Commands docs | `commands/planner.md:19`, `commands/architect.md:23`, `commands/lcto.md:49` | required (table) | as the modes above | consistent |

None of `governance/coding-agent-mode/`, `governance/auditor-mode/`, `coding_agent_mode.py`
or `auditor_mode.py` names `strategic-value` (grep, zero hits).

## Reachability (recorded output of the existing activation code)

Host binding, Cursor default, no activation named:

```
$ .venv/bin/python ops/autonomy/host_binding.py --host cursor --workspace "$PWD" --authority-root ~/.l9/authority/.github --format markdown
  - l9.projection/strategic-value@1 [explicit_task_requirement]: not activated, not bound (loads on explicit_task_requirement)
```

Host binding, Cursor, explicit task:

```
$ .venv/bin/python ops/autonomy/host_binding.py --host cursor --activate explicit_task_requirement --workspace "$PWD" --authority-root ~/.l9/authority/.github --format markdown
  - l9.projection/strategic-value@1 [explicit_task_requirement]: BOUND — read <worktree>/generated/governance/domain_strategic_value/composed.json
```

Modes, each run with `<tool> on --workspace <scratch clone of this worktree at 2bb7d4a> --authority-root ~/.l9/authority/.github`
(a scratch clone, so this lane's own mode state was not touched); `jq '{mode, load: [.load[].ref]}'`:

| Mode | `mode` | `load[]` (in order) | SV entry |
|---|---|---|---|
| `planner_mode.py on` | ACTIVE | strategic-value@1, architecture@1, signals@1, governance@1, evidence-provenance@1, capabilities-dependencies@1, strategic-planning-context@2 | `required: true`, ADMITTED |
| `architect_mode.py on` | ACTIVE | architecture@1, governance@1, evidence-provenance@1, contracts-conformance@2, capabilities-dependencies@1, strategic-value@1, signals@1 | `required: true`, ADMITTED |
| `cto_mode.py on` | ACTIVE | technical-coordination@1, architecture@1, governance@1, evidence-provenance@1, contracts-conformance@2, capabilities-dependencies@1, identity-attribution@1, strategic-value@1 | `required: true`, ADMITTED |

The Claude Code host default (`host_binding.py --host claude-code --activate explicit_task_requirement`)
binds only the operating plane and `coding-agent-execution@1`, and lists `manual_bindings: /coding-agent, /lcto, /architect, /planner`.
On Claude Code, Strategic Value is reached through those modes. That narrowing is the owner's
recorded decision (`claude-code.yaml:32-41`), outside this lane.

No consumer that needs `strategic-value@1` is unable to reach it. No defect, no code change.

## Changes

- `governance/host-bindings/cursor.yaml`: a comment above the `strategic-value@1` entry that cites the
  `.github` coordinates for its conditional activation, and names the two ways it is activated
  (an explicit activation or an opt-in mode). YAML data unchanged.
- `commands/lcto.md`: one paragraph under the projection table that maps `/lcto` to `explicit_task_requirement`.
- This file.

### Decision: the `MODE.yaml` contracts are not annotated

`ops/autonomy/projection_mode.py:832-834` compares the session's recorded `contract_digest` with the
live `MODE.yaml` bytes. Any change returns `STALE` (`MODE_CONTRACT_CHANGED_SINCE_REQUEST`) for every
live session in that mode. A comment-only edit to `governance/{cto,planner,architect}-mode/MODE.yaml`
would therefore force every live CTO, planner and architect session to re-run `on`, with no change in meaning.
The planner and architect contracts already name their `.github` basis (`planner-mode/MODE.yaml:46-48`,
`architect-mode/MODE.yaml:44-57`). The CTO's `.github` citation lives in `commands/lcto.md` and in this record.

No projection, activation mode, primitive, gate, schema or permission is added. No `.github` file is touched.

## Notes for upstream (information only, not a question)

- `strategic-planner@1` cannot itself be activated upstream: its `repository_ref` and
  `entrypoint` are unresolved and `blocks: binding_activation` (`domain_consumer_bindings.yaml:157-163`;
  ADR-033 `docs/adr/ADR-033-domain-projection-architecture-v1.md:89`). Planner and architect modes use
  its required domain set as an owner selection (`planner-mode/MODE.yaml:46-53`). This is already recorded and does not affect Strategic Value.
- No `.github` domain consumer binding exists for the CTO role. Its Strategic Value basis is the
  operator role view (`agent_views.yaml:85-107`, `status: operator_approved_view_contract_not_host_enforcement`)
  plus the owner selection of 2026-11-12 (`cto-mode/MODE.yaml:47-50`).
