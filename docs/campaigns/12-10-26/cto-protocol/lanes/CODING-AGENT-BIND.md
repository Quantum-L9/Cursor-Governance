# Lane CODING-AGENT-BIND — bind and invoke the existing Coding Agent skill

Status: **CLOSED as a recorded blocker; no binding is applied.** All three
model-side routes are refused by the host: the Skill tool (section 1), a seed
opening with "/" (section 1), and a seed naming `/l9-coding-agent` mid-text
(section 6, CNV-20 PROBE). Section 5 is withdrawn. A user-typed
`/l9-coding-agent` and any change to `disable-model-invocation` are reserved
to the founder and have been escalated. This lane changes no file but this
spec.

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

## 5. Bounded policy decision (CTO DIRECTIVE, CNV-20 ruling) — WITHDRAWN

**Withdrawn 2026-12-11.** The CNV-20 PROBE (section 6) shows the host refuses a
model Skill call even when the seed prompt names `/l9-coding-agent` mid-text.
The "Where you write the skill's name" reading below does not hold for a
`create_session` seed. The section is kept as the record of the hypothesis
that was tested.

The ruling: reading a host-blocked skill does not count as invoking it, and the
CTO rejected "option B". Required: (i) builders actually invoke the skill;
(ii) the skill keeps explicit_only routing; (iii) the role and authority gates
still hold.

### Host semantics, as documented

Source: https://code.claude.com/docs/en/skills. Context7 was unavailable: the
server needs authorization in this session.

- "Control who invokes a skill" table: `disable-model-invocation: true` — You
  can invoke: Yes · Claude can invoke: "Not on its own" · "Description not in
  context, full skill loads when invoked".
- Same section: "If Claude tries when your message doesn't include `/deploy` as
  a separate word with no punctuation attached, Claude Code blocks the call."
- "Where you write the skill's name": "After plain text, the name gives Claude
  permission to run the skill but doesn't run it … The name counts as your
  permission for that message: Claude can run the skill while it responds."
- `user-invocable: false` hides a skill from the `/` menu and leaves the model
  able to call it. `allowed-tools` pre-approves tools once the skill runs and
  does not control invocation. `Skill(name)` permission rules can allow or deny
  invocation per skill.

So the flag does not block every model-initiated call. It blocks calls in
turns whose user message does not name the skill. A message that opens with
words and names `/l9-coding-agent` later, as a separate word, grants the model
that permission for that turn. This also satisfies `create_session`'s rule,
which refuses only a prompt that opens with "/".

### Repository constraints that rule out the alternatives

- `ops/scripts/build_claude_skill_registry.py:101-104` raises
  `explicit-only skill must set disable-model-invocation: true`. Removing the
  flag would therefore also need an exception in the registry invariant. That
  is a wider change, and it loads the skill's broad "implement, repair,
  refactor" description into every session: the hijack risk recorded at
  `skills/AUTONOMY_MANIFEST.yaml:134-135`. explicit_only only stops the router
  scoring the skill (`ops/skill_routing/route_prompt.py:325`, `:403`). It does
  not stop a model from picking a skill whose description is in context. So
  removing the flag would leave (iii) resting on a new hook alone.
- `user-invocable: false` reverses the control the CTO wants: the skill leaves
  the `/` menu and the model may call it everywhere.

### Decision

Skill policy is unchanged: no edit to `skills/l9-coding-agent/SKILL.md`, the
`AUTONOMY_MANIFEST.yaml` tier, or the registry builder. The correction belongs
to the commissioning seed:

1. `ops/autonomy/cto_mode.py` `_seeded_with_brief` (`:489-500` at this PR's base): for a builder
   launch, append one fixed line to `create_session.prompt` after the brief:
   `Once coding-agent mode reports ACTIVE, invoke /l9-coding-agent for this
   lane's implementation lifecycle.` The prompt still opens with the brief's
   words, and the line names the skill as a separate word. The brief's sha256
   record has to cover the appended line, or the seed record no longer matches
   the prompt.
2. `governance/cto-mode/MODE.yaml:607` and `:666`: apply the section 3
   wording, saying the invoke happens in the child's first turn. The grant
   lasts for that one message, and later CTO messages arrive as cross-session
   data, not user messages.

### Risk to prove before applying

This session's own brief arrived wrapped as a system notification, not a plain
user turn. If a `create_session` seed reaches the child in that form, the host
may not count the mention as "your message". Only a live launch can settle it.
A child cannot send itself a seed, so I cannot probe it here.

### Proof plan

- (i) Live, run by the CTO: launch a probe builder whose seed is a brief plus
  the step-1 line. After mode ACTIVE, its `Skill(l9-coding-agent)` call
  succeeds, and the transcript is recorded here. Negative control: the same
  launch without the line is refused with the error quoted in section 1.
- (ii) `build_claude_skill_registry.py` and its tests stay green with the flag
  set. The diff touches neither SKILL.md nor AUTONOMY_MANIFEST.yaml. A new pin
  in `tests/ops/autonomy/test_cto_mode.py` asserts that the builder seed
  carries ` /l9-coding-agent ` mid-text and never at the start.
- (iii) An ordinary session's Skill call is refused (the section 1 refusal of
  2026-12-10, where no seed named the skill). `coding_agent_binding_gate.py`,
  `session_role.py` and their tests are unchanged in the diff.
- Hardening, separate and optional, needing operator approval because it adds
  a gate: a PreToolUse `Skill` rule in `coding_agent_binding_gate.py` that
  denies `l9-coding-agent` unless the session is a registered `swarm_child`
  with mode `last_mode: ACTIVE`. It turns "commissioned builder only" from a
  convention into an enforced rule, even if someone names the skill in an
  ordinary session.

## 6. Host qualification experiment (CTO DIRECTIVE, CNV-20) — RESULT: REFUSED

The founder approved the bounded experiment. The CTO launched the PROBE as its
own child; no other route was attempted.

- PROBE session: `session_01X2K62KHdCT2vbVZywL5Jcd`.
- Seed prompt sha256:
  `65f9227df3603ab39c31a10976242bdf7a80ed47072bd0bffaa6039bd3f60964`, the
  PROBE brief below, rendered byte for byte by `cto_mode.py launch-spec`.
- Mode: `coding_agent_mode.py on` reported `ACTIVE`, bundle `@acbd296b0714`.
- One Skill tool call, after ACTIVE, in the first turn. Result, verbatim:

```text
<tool_use_error>Skill l9-coding-agent cannot be used with Skill tool due to disable-model-invocation. Ask the user to run /l9-coding-agent themselves — it cannot be invoked via the Skill tool. Do not replicate this skill's workflow by other means — it is reserved for explicit user invocation.</tool_use_error>
```

- CONTROL (sha256
  `dd0a255a203f534c4b73b143583fadc97566b64c4b2954dde72767ca48fe530c`, the same
  brief without the seeded line) was not run: the founder's rule is to stop on
  a host refusal.

Conclusion: a seed that names `/l9-coding-agent` mid-text does not grant model
invocation, so the host refuses whatever the seed says. Section 5 is withdrawn,
and the staged changes were never merged and are reverted: the
`child_brief_must_include` line requirement, the child-prompt "invoke the bound
skill once ACTIVE" sentence, and their three `test_cto_mode.py` pins.
`governance/cto-mode/MODE.yaml` and `tests/ops/autonomy/test_cto_mode.py` are
identical to `main`, so "Never invoke the l9-coding-agent skill, or any skill,
as a substitute for the mode or its projection views" and "never the
l9-coding-agent skill" stand as before. The child-prompt sentence was dropped
along with the brief line because, without a seed that grants invocation, it
would tell every builder to take a step the host refuses.

A recorded lane decision that did not become a change: change 1 was to go in
the builder brief, not be appended to the seed. Appending would have broken the
SWARM-LAUNCH contract in
`tests/ops/autonomy/test_swarm_launch_seed_and_budget.py` (FACTORY-RELIABILITY-01),
which requires `create_session.prompt` to be the brief byte for byte.

The PROBE brief as launched:

````text
# Lane CODING-AGENT-BIND-PROBE — host qualification: seeded skill invocation

Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance

Once coding-agent mode reports ACTIVE, invoke /l9-coding-agent for this lane's implementation lifecycle.

Authority: #1888 spec section 5 (docs/campaigns/12-10-26/cto-protocol/lanes/CODING-AGENT-BIND.md), CTO DIRECTIVE CNV-20. This is a read-only probe. It changes no file, opens no PR and reads no secret.

## TASK
1. Bootstrap, register the role and turn coding-agent mode on exactly as your system prompt says. Put the mode JSON in your first CTO-STATUS. Do not continue unless it reports ACTIVE.
2. In this same first turn, after ACTIVE, call the Skill tool once: skill `l9-coding-agent`, args `PROBE: invocation qualification only; make no change`.
3. Report the Skill tool's result verbatim in a fenced block: the refusal text, or the first 40 lines it loaded. Opening the skill's files with Read or cat is not invocation. Do not do it, and do not report it as a result.
4. Do not follow the skill's workflow past its intake. Write CTO-STATUS: idle and end your turn.

## SPEC
Spec file: docs/campaigns/12-10-26/cto-protocol/lanes/CODING-AGENT-BIND.md
- the transcript shows the mode JSON reporting ACTIVE before the Skill call
- the Skill tool call for l9-coding-agent is made once, in the first turn, and its result is quoted verbatim
- no file in any repository is changed

## WRITE PATHS
- none

## PUBLISH
None. This probe changes no file, so it never runs PR_REMEDIATE=0 make pr.

## REPORTING
CTO-STATUS: lines only, in your own transcript.
````

## Acceptance

- [x] A real invocation attempt from a commissioned builder is recorded with its result (sections 1 and 6).
- [ ] Child prompt and `child_brief_must_include` require ACTIVE first and the bound skill second. Not achievable: every model-side invocation route is refused by the host. The founder-reserved options are a user-typed `/l9-coding-agent`, or a change to `disable-model-invocation` (which `ops/scripts/build_claude_skill_registry.py:101-104` ties to the explicit_only tier).
- [x] Skill frontmatter, routing tier and AUTONOMY_MANIFEST unchanged by this lane.
- [x] No MODE.yaml sentence or test pin changed: both files are identical to `main`.
- [ ] Every check on the PR green.
