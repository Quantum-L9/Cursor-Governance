Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: AUTH-TOOLS
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: 61aa3c193c544a8cd4485755111f087745a24affb250a8c3a1f6e20f95a83af6

# AUTH-TOOLS: tool names are resolved through the one capability map

## CONTEXT
The operator approved this change on 2027-01-01. `TOOL_CAPABILITY_MAP` in `autonomy/adapters/tool_hook.py` is the registry of tool names and their capabilities. Program Execution already resolves names through it and refuses a name that is not in it (`program_authority.py`, `TOOL_UNMAPPED`). Root's own inference follows the same rule after this lane.

## WRITE PATHS
- `autonomy/adapters/tool_hook.py`
- its tests under `autonomy/tests/`, and the comment in `environment/program-execution/integrations/autonomy-control-plane/program_authority.py` that describes root's inference, with its test only if it states the old behaviour
- `autonomy/README.md`: one sentence, if it describes the rule
- generated files that the existing generators rewrite
- `docs/campaigns/12-31-26/autonomy/lanes/AUTH-TOOLS.md` (this spec)

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/AUTH-TOOLS.md`, with the `Brief-SHA256:` line in its header.

1. `infer_capability` returns the capability of a name in the map, or the explicit capability of a trusted in-process caller as today. Any other name is refused with the existing error type; the message names the tool and the map. Nothing is derived from parts of a name.
2. There is no second list of tool names. If a caller relies on a name that is not in the map, add it to the map with the capability it has today, and say so.
3. The change reaches only where this inference decides today. List every caller. Show that no hook of a root session (Claude Code or Cursor) goes through it, so no root session loses a tool: test with the real tool names of both hosts, MCP names included, against the registered hooks.

Acceptance criteria:
- A test that fails on the main this branch starts from, and a test for the trusted explicit capability that passes before and after.
- Program Execution's tests for tool names pass unchanged.

## BACKGROUND
"PEC" means the whole Program Execution (PE) subsystem under `environment/program-execution/`. Law requires a one-way dependency: PE consumes root governance, root never needs PE. PE stays installed and must keep working: do not plan, propose or perform its removal. The Phase 1 results are in `docs/campaigns/12-31-26/autonomy/lanes/`. Do not open L9-ROLE-GRANTS-Design-Pack.zip and do not repeat the audit. Re-check what you use against current origin/main.

## LIMITS FOR EVERY PHASE 2 LANE
- Grants are out of this campaign: no analysis, matrix, change or proposal about them.
- This repository is public. A finding that one of our own controls does less than it promises goes to me in your transcript only: never into a file, commit, test, pull request or comment, and not as a hint.
- Not yours to change, unless this brief names the exact file and what for: role and permission checks, gates, hooks, `make pr`, `ops/scripts/run_pr_gate.sh`, `ops/scripts/open_pr_after_gate.sh`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `ops/autonomy/topology_ceg.py`, `ops/autonomy/planner_ceg.py`, and the boundary guard and its allowlist. A new reference to PE fails the guard; take PE paths from the existing constants.
- No new framework, registry, startup check, decision engine, scheduler or State store.
- PE-absent proofs run only in a temporary copy, never in a live checkout. If a gate refuses a step, stop at it and tell me.
- Failing tests are evidence. Never skip, weaken or delete one to get green. Keep new tests cheap: the pull-request phase has 120 seconds for all of them.

## PUBLISH
Run the targeted tests, commit your own paths, then in two separate calls: `python3 ops/autonomy/l4_local.py authorize-release`, and `PR_REMEDIATE=1 make pr`. Write `CTO-STATUS: published` with the pull request number and head as soon as it is open. Own it until CI is green, threads are resolved and it has no conflict, then write `CTO-STATUS: ready-to-merge` with the number and head, then idle. Never merge. The pull request names its revert point and what a running session will notice.

## REPORT
Report the mode JSON if you re-bind it, then blockers, questions, publication and completion only.

---

# Record of this lane

Base: main `5a97378e`.

## The rule

`infer_capability` returns, in this order: the explicit capability of a trusted in-process caller, unchanged; the capability the map gives the name; otherwise `PolicyViolation` `TOOL_UNMAPPED`, with the tool's name and `TOOL_CAPABILITY_MAP` in the message. Nothing was added to the map: no caller passes a name that is not in it.

## Callers

| Caller | What it passes |
|---|---|
| `autonomy/adapters/tool_hook.py`, `pre_tool_use` | the tool name, only when the call names no capability |
| `program_authority.py`, `_capability_for` | only a name it has already found in the map; its own refusal comes first and keeps its error type and code |

`pre_tool_use` itself has one caller outside the tests, `authorize` in `program_authority.py`, and that passes an explicit capability. `autonomy/adapters/claude_code/adapter.py` names the module in a task document and does not import it.

## No session hook goes through it

- **Registered hooks, run.** In two scratch copies, one with main's module and one with the new one, every tool hook registered for Claude Code (`settings.template.json`) and Cursor (`hooks.json.template`) ran with the real tool names its matcher accepts. That is 87 runs with 22 names for Claude Code and 28 runs with 10 names for Cursor, MCP names included. A marker in the module showed that none of them imports it. Both copies gave the same exit code and output in every run. A direct import does leave the marker.
- **Kept as a test.** `ReachTests` fails when a file under `autonomy/`, `hooks/`, `ops/`, `skills/`, `environment/agents/` or `.claude/` other than the two above names the module or the function.

## Tests

`autonomy/tests/test_tool_hook_capabilities.py`. Against main's module two of its five tests fail: the names outside the map, and the unmapped tool in `pre_tool_use`. The mapped names, the trusted explicit capability and the reach test pass before and after. Program Execution's tests for tool names are unchanged and pass.

`autonomy/README.md` is not changed: its sentence "Unknown tools fail closed" describes this rule.
