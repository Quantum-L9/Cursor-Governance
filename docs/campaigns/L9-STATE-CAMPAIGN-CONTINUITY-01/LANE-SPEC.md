# L9-STATE-CAMPAIGN-CONTINUITY-01: lane specification

Preserve the campaign, not the agent. Every Claude Code session that takes part in a campaign
uses that campaign's State first, whatever agent mode it is in, or none.

Operator decisions (lane brief, 2026-12-26) are binding and are not restated here.

## What was already there

| Mechanism | Where | Used for |
|---|---|---|
| Session record and its hooks | `ops/autonomy/session_state.py`, `hooks/session_state_hook.py` | the participant's own record; unchanged for a session in no campaign |
| State transport, revisions, operation identity | `ops/autonomy/cto_state_backend.py` (`CtoStateStore`, `GateStatePort`) | every read and write of this lane |
| Campaign registration | `ops/autonomy/cto_campaign.py init` | the only way a campaign comes to exist |
| Campaign and lane summaries | `ops/autonomy/planner_state.py` | the bounded text an agent is handed |
| Admitted session aggregate | `governance/cto-mode/state/schemas/session-aggregate.schema.json` | the work record's schema, byte for byte |
| `note` / `show` | #2370 | how an agent records progress |

## The three gaps and the delta

1. **Binding.** The session record had no campaign and nothing bound a session to one.
   Now a `Campaign: <id>` line in the head of the launch or `CTO ASSIGN` prompt binds the
   session, and `session_state.py bind --campaign <id> [--lane <id>]` binds a session nobody
   launched. The campaign must exist in State.
2. **Hydration.** No hook read a campaign. Now SessionStart and UserPromptSubmit, the two
   hooks whose output the host puts in the agent's context, print the bound campaign's State.
   When State cannot be asked at the first prompt (a cold container), the campaign the prompt
   stated is kept as stated, not as a binding, and the next Bash tool call that reaches State
   verifies it and hands the hydration to the agent as `additionalContext`.
3. **Progression.** A builder had no place in a campaign's State to checkpoint to. Now every
   note, push, Stop and SessionEnd of a bound session is written to the campaign's work
   record, `work.<lane>` in `l9.cto.campaign/<campaign>`, which a replacement resumes from.

Changed: `ops/autonomy/session_state.py`, the hook's docstring, the consumer contract's
`session` entry, one new test file. Not changed: the schema, the hook registrations, the
settings, the campaign, lane, ledger and claim writers, and everything on the `make pr` path.

## Acceptance criteria

- AC1. An ordinary Claude Code session takes part in a registered campaign with no agent mode.
- AC2. A spawned agent is bound by the explicit `Campaign:` and lane lines of its launch prompt, verified against State.
- AC3. Before it works, the campaign's current State is in the hook output the host gives the agent.
- AC4. A missing, ambiguous, unknown or conflicting binding hydrates and changes no campaign.
- AC5. An independent session resumes a named campaign with `bind`; new campaign work goes through `cto_campaign.py init`.
- AC6. Progress is checkpointed to the campaign's work record during execution, not only at session end.
- AC7. A replacement session is handed the committed progression, the lane's assignment, unfinished work, blockers and PR references from State alone.
- AC8. Two campaigns in one repository never read or write each other's records.
- AC9. The work record names its last participant; the pool's assignment is reported and not changed; revision checks are kept.
- AC10. State unavailable is said as UNAVAILABLE, REFUSED or DEGRADED; nothing stands in for it and `make pr` does not depend on it.
- AC11. A session in no campaign, and every mode, behaves as before.
- AC12. Session registration, push observation and cold-start recovery (#2357) are kept.

Witnesses: `tests/ops/autonomy/test_session_state_campaign.py` (each AC), the unchanged
`tests/ops/autonomy/test_session_state.py` (AC11, AC12), and [`EVIDENCE.md`](EVIDENCE.md).

## Seams outside this lane's write paths

These are not changed here. Each is a bounded request, not a blocker to the consumer side.

| Seam | Where | What is missing |
|---|---|---|
| S1 | `ops/autonomy/cto_mode.py` `launch-spec`, `assign-spec` | **Closed (operator extension, 2026-12-26).** Both now state the workspace's campaign (`.l9/cto-mode/campaign.json`) to the child: the `Campaign: <id>` line is added ahead of the brief, outside it, so the brief's sha256 is unchanged. A brief naming another campaign, or more than one, is refused (`BRIEF_CAMPAIGN_MISMATCH`, `BRIEF_CAMPAIGN_AMBIGUOUS`). A workspace with no campaign sends exactly what it sent before. An auditor seed built with `--commission-event` was not covered then; #2405 added the line to it. |
| S2 | `governance/cto-mode/MODE.yaml` `child_system_prompt` | It tells a child to resume from Memory. It does not name the State hydration or `session_state.py note`. The hydration text carries the instruction itself, so this is wording only. |
| S3 | the session's binding | **Closed by #2405 (2026-12-27).** The binding is its own State record, `l9.session/<id>/campaign`, so a session that loses its local marker recovers its campaign from State. Shown with the marker deleted. A hosted session whose own container was replaced got its work back from State, after the client was installed again ([matrix](L27-EVIDENCE-MATRIX.md), point 6). |
| S5 | `ops/autonomy/projection_mode.py` `build_launch_spec`, `ops/scripts/install_state_client.py`, the environment's repository access | **Open, and seen again 2026-12-30.** A child launched with only Cursor-Governance as its source had the client at its first start and lacked it after its container was replaced ([matrix](L27-EVIDENCE-MATRIX.md), points 6 and 7). Five of ten container starts lacked it, all three replaced containers among them. **Remedied from this repository (#2455, proven in a hosted session), not removed:** every launch prompt now tells the session to take read access to l9-state and run the installer once when a hook reports the client missing, and a client just installed is used on the next tool call. As first recorded: **it can leave a spawned child without State.** A session launched with only Cursor-Governance as its source may be unable to read the private `Quantum-L9/l9-state` release, so SessionStart cannot install the State client (`release ... has no readable asset`) and every State call in that session fails: no session record, no hydration, no checkpoint. Observed 2026-12-26 in two of four witness children; it predates this lane. The other two had the client. The hook's `UNAVAILABLE` line now names the read access and the installer command, so the agent can repair it and is hydrated on its next tool call. **Not closable from this repository:** `create_session` takes one source repository, so a launch cannot make l9-state readable before SessionStart, and the environment's Repositories list (which already names l9-state) does not widen a session launched with one source. It needs either the host to accept more than one source on a launch, or the client wheel reachable without that repository. After the failing child took read access with `add_repo` and re-ran the installer, State worked. The installer is not re-run when access arrives later, and the launch does not make l9-state readable before SessionStart. **Cause established 2026-12-31** ([lane STATE-CONTINUITY](../L9-CONSUMPTION-12-31/lanes/STATE-CONTINUITY.md), part A): without l9-state attached, the installer gets a token that can read the release only while the host builds a checkpoint, so a fresh session starts with the client only when it was restored from one. Two resumed sessions kept their disk and the client with it; why the replaced containers above did not is unknown. That the Repositories list names l9-state, as said above, is not confirmed today (same place). The cure is an operator decision. |
| S4 | `cto_campaign.py tick` | The lane aggregate is rebuilt from the pool and has no room for a builder's checkpoint, which is why the work record is its own object. |

Not duplicated: G8, G9 and G11 of L9-UNIVERSAL-AGENT-MEMORY-01 concern a session finding its
predecessor's session record and restoring it after compaction. This lane does not look for a
predecessor session at all; it reads the campaign.
