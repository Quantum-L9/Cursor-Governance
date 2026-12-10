# Lane CODING-AGENT-BIND — bind and invoke the existing Coding Agent skill

Status: **HELD on an operator decision** (CTO-QUESTION `skill-policy` answered
with option 2, which the platform refused; see section 1). The
prompt rewording is drafted below and is not applied: applied today it would
instruct every commissioned builder to take a step the host refuses.

Authority: Convergence Day §5
([01-december-10-convergence-day.md](../../../convergence-qualification-activation/01-december-10-convergence-day.md)),
row "Coding Agent specialist profile | Bind and invoke existing skill";
[02-cto-protocol-specialist-integration.md](../02-cto-protocol-specialist-integration.md)
§13 "Coding Agent". Architecture frozen; no new primitives, telemetry, receipts or
orchestration.

Mode at investigation: `coding_agent_mode.py on` → `ACTIVE`,
`l9.projection/coding-agent-execution@1` `ADMITTED_AND_CURRENT`, bundle
`@acbd296b0714` at `Quantum-L9/.github` `origin/main@55eb7aadb9b0`. Views read:
`l9.source/authority-model@1` (agent_must_not_self_expand_authority), contracts
(`l9.contract/authority-boundary@1`), invariants (L9-AUTH-001, L9-AUTH-002,
L9-MONOTONIC-001). These place any change to the skill's own invocation policy
outside this lane: a builder widening which agents may invoke a skill is
self-expansion of authority.

## 1. Can a commissioned builder invoke the skill today? No.

Real attempt, 2026-12-10, from commissioned builder session
`d5d406bc-117f-5da7-ab7f-2e7b2196db4d` (registered `swarm_child`, CTO
`session_01X2K62G4gz7eGteAusXJhge`), after the mode reported `ACTIVE`:

```text
Skill(skill="l9-coding-agent", args="Lane CODING-AGENT-BIND invocation proof: mode ACTIVE ...")
→ tool_use_error: Skill l9-coding-agent cannot be used with Skill tool due to
  disable-model-invocation. Ask the user to run /l9-coding-agent themselves — it
  cannot be invoked via the Skill tool. Do not replicate this skill's workflow by
  other means — it is reserved for explicit user invocation.
```

The block is mechanical and sits in the host, not in L9 routing:

| Layer | State | Effect on a builder |
|---|---|---|
| `skills/l9-coding-agent/SKILL.md` frontmatter | `disable-model-invocation: true` | Claude Code's Skill tool refuses every model-initiated call. |
| Projection | `~/.claude/skills/l9-coding-agent` → SSOT skill (present) | Installed and user-invocable as `/l9-coding-agent`; absent from the model's skill list. |
| `skills/AUTONOMY_MANIFEST.yaml` (entry `l9-coding-agent`, reason "would hijack ordinary coding routing if auto-invoked; slash or explicit invoke only") | explicit_only | `ops/skill_routing/route_prompt.py` never scores it; routing only. |
| Rule `l9-skill-routing` "campaign packet" | prose | Authorizes an explicit_only skill *by policy*; it does not lift the host's `disable-model-invocation`. A CTO brief may count as a campaign packet, but no packet reaches the Skill tool's check. |

Option (2) of section 4, a seeded `/l9-coding-agent` invoke at commissioning,
was then chosen by the master CTO with skill policy unchanged (CTO ANSWER
`skill-policy`, 2026-12-10). The authorized test launch was refused by the
platform before any session started. `create_session` refusal, verbatim:

```text
create_session: the new session's prompt can't open with "/" or a <system-reminder> tag, which Claude Code may read as a command. Open it with words instead, and say in plain words what to do.
```

So both routes are mechanically closed today: a builder cannot invoke the skill
through the Skill tool (`disable-model-invocation`), and a CTO cannot seed the
invoke as a builder's opening slash command (`create_session` prompt rule). The
remaining options, removing `disable-model-invocation` or relaxing doc 02's
"actual invocation" wording, are an operator decision routed by the master CTO.

A swarm child also cannot take the error's own remedy ("ask the user"): its
launch prompt forbids addressing the operator. And the error forbids
reproducing the workflow by other means, so "read SKILL.md and follow it" is not
a compliant substitute.

## 2. What the prohibition means: "must not replace the mode"

Current text:

- `governance/cto-mode/MODE.yaml:607` (`child_brief_must_include`):
  "… bound through coding_agent_mode.py; never the l9-coding-agent skill) …"
- `governance/cto-mode/MODE.yaml:666` (`child_system_prompt`):
  "Never invoke the l9-coding-agent skill, or any skill, as a substitute for the
  mode or its projection views; skills are not authority here."

Decision history:

- Both lines enter this repository's history in `1e95cd80` (2026-12-03, merged
  by #1375). That commit is a history root importing 5,611 files, so `git log -S`
  cannot reach the authoring commit; the governing decision is recorded in the
  contract instead.
- The decision: `governance/coding-agent-mode/MODE.yaml` `intended_consumer.decided`
  — "2026-11-12, governed session session_017xwbxw3RduoWFP29VkobHR: the repository
  owner made /coding-agent, /lcto and /architect the manual bindings on top of the
  automatic operating-plane default, and required that bindings not depend on a
  skill." Machine form: `depends_on_skill: false`,
  `skill_presence_alone_activates: false`.
- Doc 02 reads it the same way: "`/coding-agent` currently binds semantic
  authority without requiring the Coding Agent skill itself. This is an
  intentional owner decision dating to November 12, 2026. Preserve that
  separation for manual modes. Require mode activation plus actual skill
  invocation at the CTO commissioning boundary."

Conclusion: the owner decision forbids the **mode** depending on, or being
replaced by, the skill. It does not forbid a builder invoking the skill after
the mode is `ACTIVE`. Line 666 already says this ("as a substitute"). Line 607's
parenthetical "never the l9-coding-agent skill" is the over-broad wording and is
the one that contradicts §5 and doc 02.

A further pin lies outside this lane's paths:
`ops/autonomy/projection_mode.py` `CHILD_PROMPT_REQUIRED` requires the literal
`Never invoke the l9-coding-agent skill` in the child prompt. The drafted text
below keeps that literal.

## 3. Drafted rewording (not applied)

Only these two sentences change. `ops/autonomy/cto_mode.py` holds no rendered
copy (it reads MODE.yaml) and `commands/lcto.md` names neither sentence.

MODE.yaml:607, before → after:

```text
(projection l9.projection/coding-agent-execution@1 bound through coding_agent_mode.py; never the l9-coding-agent skill) as its first action
(projection l9.projection/coding-agent-execution@1 bound through coding_agent_mode.py; the l9-coding-agent skill never replaces it) as its first action
```

and a sentence appended to that item, after "…never a reason to proceed without
the projection.":

```text
Once the mode reports ACTIVE, the builder invokes the bound l9-coding-agent skill for its implementation lifecycle, then implements.
```

MODE.yaml:666, before → after:

```text
Never invoke the l9-coding-agent skill, or any skill, as a substitute for the mode or its projection views; skills are not authority here.
Never invoke the l9-coding-agent skill, or any skill, as a substitute for the mode or its projection views; skills are not authority here. Once the mode reports ACTIVE, invoke the bound l9-coding-agent skill for your implementation lifecycle, then implement; mode activation is not skill execution.
```

Tests: `tests/ops/autonomy/test_cto_mode.py:549` pins `never the l9-coding-agent
skill` in the briefs and is updated to the new wording; `:547` and the
`projection_mode.py` pin stay satisfied unchanged.

## 4. The decision this lane cannot take

Making step 3 executable needs one of these, each outside a builder's authority:

1. **Frontmatter**: remove `disable-model-invocation: true` from
   `skills/l9-coding-agent/SKILL.md`, keeping the skill `explicit_only` in
   `AUTONOMY_MANIFEST.yaml` so the router still never auto-selects it. Cost: any
   model session, not only commissioned builders, may then call it; the
   "hijack" risk the manifest names is a routing risk, which the tier still
   covers.
2. **Commissioning prompt** (no skill-policy change): the CTO launches each
   builder with an initial prompt that begins `/l9-coding-agent <brief>`, which
   the host treats as an explicit slash invoke. Only the commissioned builder
   gets the skill. This changes the CTO's dispatch template (cto_mode launch
   spec). Chosen by the master CTO and **refused by the platform**: a
   `create_session` prompt cannot open with "/" (section 1).

Option 2 is the narrower one: it binds invocation to the commissioning boundary,
which is where doc 02 puts it. Whichever is chosen, the wording in section 3
changes with it (option 2 would say "your commissioning prompt invokes
/l9-coding-agent" rather than "invoke the skill").

## Acceptance (for the lane once the decision lands)

- [x] A real invocation attempt from a commissioned builder is recorded with its result.
- [ ] Child prompt and `child_brief_must_include` require ACTIVE first and the bound skill second, and never let the skill replace the mode or its views.
- [x] Skill frontmatter, routing tier and AUTONOMY_MANIFEST unchanged by this lane.
- [ ] cto_mode, lcto, cto_proto and launch-spec tests pass with pins updated only for the reworded sentences.
- [ ] Every check on the PR green.
