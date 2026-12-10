# Lane ENDSESSION-CHILD: /end-session runnable by a swarm child (#1890)

Brief-Kind: builder · Repository: Quantum-L9/Cursor-Governance · Fixes #1890

## Defect

`commands/end-session.md` and
`skills/l9-end-session/references/end-session-protocol.md` contained shell steps
that a registered swarm child could not run as written. Running the steps
showed that three different gates refused them, not one. The issue had named
only the first.

| Refusing gate | Form it refuses | Refused for |
|---|---|---|
| `ops/autonomy/coding_agent_binding_gate.py` (`_child_inline_decision`) | `PYTHONPATH="$GOV" …`, `"$PY" -c '…'` | swarm children |
| execution gate (`GATE_WRAPPER_UNPARSEABLE`) | `$("$PY" …)`; `"${SID:?no prior session …}"` (spaced message) | every session |
| merge gate force-push scan (`merge_gate._ff_expand`) | `(cd "$GOV" && "$PY" … "$WS")` followed by another command: the unwrapper peels the unreadable `"$PY"` command word down to a bare `'$WS'` → "command $WS is an expansion that cannot be read" | every session |

Two of the three refusals are role-independent. A CTO or operator session
pasting the step blocks verbatim was refused too.

## Fix

The procedure text is the owner, so only the text changes. Every gate and hook
is unchanged. Each rewrite uses a form the gates already admit:

| Step | Before | After |
|---|---|---|
| 1 session id | `SID="$("$PY" -c 'import json,sys; print(json.load(open(sys.argv[1])).get("session_id") or "")' "$PRIOR" 2>/dev/null)"` | `SID="$(jq -r '.session_id // ""' "$PRIOR" 2>/dev/null)"` |
| 1 health | `(cd "$GOV" && PYTHONPATH="$GOV" "$PY" -m ops.memory.cli health --workspace "$WS")` | `(cd "$GOV" && "$GOV/.venv/bin/python" -m ops.memory.cli health --workspace "$WS")` |
| 1 repair | `(cd "$GOV" && PYTHONPATH="$GOV" "$PY" -m ops.graphiti.hydration.cli repair-write … "${SID:?no prior session in previous_opened.json}" …)` | `(cd "$GOV" && "$GOV/.venv/bin/python" -m ops.graphiti.hydration.cli repair-write … "${SID:?no_prior_session_in_previous_opened.json}" …)` |
| 2 namespace | `NS="$(cd "$GOV" && PYTHONPATH="$GOV" "$PY" -m ops.memory.cli resolve … \| "$PY" -c '…["write_namespace_hint"]')"` | `NS="$(cd "$GOV" && "$GOV/.venv/bin/python" -m ops.memory.cli resolve … \| jq -r '.namespace.write_namespace_hint')"` |
| 2 build | `(cd "$GOV" && PYTHONPATH="$GOV" "$PY" -m ops.memory.agent_write build …)` | `(cd "$GOV" && "$GOV/.venv/bin/python" -m ops.memory.agent_write build …)` |
| 3 handoff | `"$PY" "$GOV/ops/autonomy/session_debt.py" handoff …` | `"$GOV/.venv/bin/python" "$GOV/ops/autonomy/session_debt.py" handoff …` |
| 3 publish | `(cd "$GOV" && PYTHONPATH="$GOV" "$PY" -m ops.reports.publish handoffs …)` | `(cd "$GOV" && "$GOV/.venv/bin/python" -m ops.reports.publish handoffs …)` |

The `PY` variable is removed, because it was defined as exactly
`"$GOV/.venv/bin/python"`. Module, arguments, working directory and outputs are
unchanged. The only text that differs at run time is the `${SID:?}` error
message, which now uses underscores.

## Gate verdicts (registered swarm child, 2026-12-10)

Session registered with `session_role.py register-child`; coding-agent mode
`ACTIVE` (`l9.projection/coding-agent-execution@1`, bundle `@acbd296b0714`).

| Step | Form as written before | Form as written after |
|---|---|---|
| 1 `SID` | REFUSED (execution gate: `${__L9_UNRESOLVED__PY}` command word) | ADMITTED: printed the prior session id |
| 1 health | REFUSED (binding gate: "a swarm child sets PYTHONPATH") | ADMITTED: `"status": "OK"` |
| 1 repair-write | REFUSED (binding gate: PYTHONPATH); the spaced `${SID:?…}` was also refused by the execution gate, and the whole block by the merge gate | ADMITTED: module ran (`--dry-run`: `close_incomplete`, `NOT_COMMITTED`, nothing written) |
| 2 `NS` | REFUSED (execution gate: `${__L9_UNRESOLVED__PY}`) | ADMITTED: `cursor-governance` |
| 2 build | REFUSED (binding gate: PYTHONPATH) | ADMITTED: `memory_write_agent` arguments (`--dry-run`) |
| 3 handoff | not refused (script path) | ADMITTED |
| 3 publish | REFUSED (binding gate: PYTHONPATH) | ADMITTED |

The merge gate's scan was also probed directly over the whole new procedure
(`merge_gate._ff_shell_code_detail`): verdict `None`. The old
`(cd … "$PY" … "$WS")` pair returns "command $WS is an expansion that cannot be
read".

## Equivalence

- **No PYTHONPATH.** `python -m` puts the working directory first on
  `sys.path`, and every step `cd`s to `$GOV` first. `python -m site` run from
  `$GOV` lists `/root/.cursor-governance` as `sys.path[0]`, so imports resolve
  as they did when `PYTHONPATH="$GOV"` was set. None of the step modules
  (`ops.memory.cli`, `ops.graphiti.hydration.cli`, `ops.memory.agent_write`,
  `ops.reports.publish`) reads `PYTHONPATH`. Their child processes do not
  import governance code: `ops.reports.publish` starts only `git`, and the
  memory client (`ops/memory/control_plane_client.py`,
  `ops/memory/runtime_binding.py`) starts the installed `l9-memory` console
  script and a probe that uses only the standard library. Health, repair-write
  and resolve all ran without it (see the verdict table).
- **jq in place of python -c.** The old program bodies were run from files,
  which the binding gate admits, against the same inputs:

  | Input | old | jq |
  |---|---|---|
  | real `previous_opened.json` | `b79638a9-…` | `b79638a9-…` |
  | `session_id: null` | `` | `` |
  | `session_id: ""` | `` | `` |
  | key absent | `` | `` |
  | file missing | `` | `` |
  | live `ops.memory.cli resolve` output → namespace | `cursor-governance` | `cursor-governance` |

  The two differ only for a non-string falsy `session_id` such as `0`, which
  the writer of `previous_opened.json` never produces.
- **Non-child sessions.** The new forms contain nothing role-specific, and
  every gate that admits them for a child also admits them for a CTO or
  operator. The old forms were refused by the execution and merge gates in
  every session, so this rewrite also repairs the CTO's use of them.

## Tests

`tests/ops/scripts/test_end_session_surfaces.py` gains
`test_child_runnable_steps_use_no_gate_refused_form`, which covers a
`PYTHON*=` assignment, `python -c`, a `"$PY"` command word and a spaced
`${VAR:?message}`, and `test_child_runnable_steps_read_json_with_jq`. On
`origin/main` the same patterns match 9 lines in each of the two surfaces.

## end-session.yaml (lane widened by CTO ANSWER, 2026-12-10)

The root protocol `end-session.yaml` carried the same refused forms in
`phase_1_repair_continuation`, `phase_2_lessons` and `phase_3_handoffs`. It was
first raised as a CTO-QUESTION because it is outside the original write paths.
The CTO widened the lane to cover it. The file's tier in
`ops/config/root-file-protection.json` is "managed", so it is edited surgically
and only those three command blocks change:

| Phase | Before | After |
|---|---|---|
| 1 | `PY="$GOV/.venv/bin/python"`; `"$PY" -c '…session_id…'`; `PYTHONPATH="$GOV" "$PY" -m …` ×2; `--session-id "$SID"` | `PY` dropped; `jq -r '.session_id // ""'`; `"$GOV/.venv/bin/python" -m …` ×2; `--session-id "${SID:?no_prior_session_in_previous_opened.json}"` (same guard as the command) |
| 2 | `PYTHONPATH="$GOV" "$PY" -m ops.memory.agent_write build --namespace "{namespace from ops.memory.cli resolve}"` | `NS` computed as in the command (`resolve \| jq -r '.namespace.write_namespace_hint'`), then `"$GOV/.venv/bin/python" -m ops.memory.agent_write build --namespace "$NS"` |
| 3 | `"$PY" …session_debt.py handoff`; `PYTHONPATH="$GOV" "$PY" -m ops.reports.publish handoffs` | `"$GOV/.venv/bin/python" …`, without `PYTHONPATH` |

Phase 1 now has a `${SID:?}` guard, and phase 2 reads the namespace live
instead of carrying a placeholder. Both make the YAML match the command and
reference. They also let the YAML meet the existing `CHILD_RUNNABLE` jq
assertions, so no assertion was weakened.

Gate verdicts in a registered swarm child, run as written with `--dry-run` on
the writes: phase 1 was admitted (health `complete`, then repair-write
`close_incomplete` for the prior session), and phase 2 was admitted
(namespace `cursor-governance`, builder arguments emitted). Phase 3 uses the
same forms as the command, already admitted above.

`end-session.yaml` is now in `CHILD_RUNNABLE`. On `origin/main` the refused-form
patterns match 6 lines of it.
