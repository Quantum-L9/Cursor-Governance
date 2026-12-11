# Lane GATE-TIMEOUT-FAIL-OPEN — campaign cg-consolidation-12-11

CTO: session_017xwbxvJ7QdzetnFhzKPGCJ. Copy of the CTO lane spec
(`.l9/cto-mode/lanes/GATE-TIMEOUT-FAIL-OPEN.md` in the CTO workspace).

## Spec

- Reproduce, with evidence, what the host does when the Claude PreToolUse hook
  `local_execution_gate_wrap.py` exceeds its timeout (allow or deny), and find
  where that timeout comes from (hook registration / settings projection).
- Measure the gate's wall time on `git push origin HEAD:<branch>` and identify
  what makes it slow (network calls, subprocesses, imports).
- Fix it at the owner. A gate that cannot decide in time denies (fail closed),
  or it decides reliably within budget with a margin, or both. Raising the
  timeout alone, without evidence that the decision path is bounded, is not a fix.
- Add a regression test pinning the fail-closed outcome, and one bounding the
  push decision's cost: no network on the hot path, or an explicit bounded
  timeout inside the gate.
- No gate is weakened and no bypass is added.

Problem: builder session_017xwbxwzMNYdn1t8dmXrkGe reported that
`local_execution_gate_wrap.py` timed out at 5 s on two `git push` commands, so
those pushes ran without the gate deciding.

## Findings

| Question | Evidence |
|---|---|
| Host behaviour on timeout | **Fail-open.** Claude Code docs (code.claude.com/docs/en/hooks): "On `PreToolUse`, a timed-out `command` … hook doesn't block the tool call … To block the call when the hook times out, set `onFailure: \"block\"`" (Claude Code ≥ 2.1.295; this host runs 2.1.346). The launcher's own ledger comment (`l9_hook_exec.sh`, HOOK TIMING LEDGER) and the `hook_timeout_posttool.py` observer record the same: the tool runs anyway. |
| Timeout source | `environment/agents/adapters/claude-code/settings.template.json` PreToolUse `Bash\|mcp__github__.*` entry, `"timeout": 5`, projected verbatim into `.claude/settings.json` by `ops/scripts/reconcile_claude_settings.py`. No `onFailure`. |
| Push cost | First publication (no open PR): 0.56-0.77 s. Push to a branch **with** an open PR: 3.2-4.0 s (cProfile 3.2 s, ~2.9 s in 28 `subprocess.run` calls). |
| Cause | Serial network round trips in the publication path, each with its own limit and none bounded as a whole: `open_pr_probe` gh REST (~0.4 s, 10 s limit), `_open_pr_base` + `_rest_open_pr_files` gh REST (~1.2 s, 15 s each, up to 30 pages), `git ls-remote` (~0.3 s, 10 s), `queue_membership.py` subprocess + gh (~1.0 s, 60 s). Imports ≈ 0.1 s. Worst case is minutes; the 5 s host limit was below the normal case's tail. |

## Fix (lane-local decisions)

1. `local_execution_gate_wrap.py` owns the bound: the gate runs in its own
   session with `DECISION_BUDGET_S = 12`; on overrun the whole process group is
   SIGKILLed and the call is **denied** (exit 2). The budget is a constant, not
   an environment variable, so no caller can raise it past the host timeout.
2. Registration: `"timeout": 15` and `"onFailure": "block"` in the template and
   the regenerated projection. The host now also fails closed, and the 3 s
   margin lets the wrapper's denial land before the host's cancel.
3. The network calls inside `first_publication_gate.py` / `queue_membership.py`
   are unchanged: the wrapper deadline is the explicit bound the spec allows;
   reducing their count is a separate optimisation.

## Tests

`environment/agents/adapters/claude-code/tests/test_gate_decision_deadline.py`:
undecided gate denied and its process group killed; verdicts 0/2 pass through;
payload byte-identical; the **real** gate on a `git push` with every `gh` call
hanging is denied within budget + margin by the deadline; registration has
`onFailure: "block"` and budget + 3 s ≤ timeout (template and generated).
