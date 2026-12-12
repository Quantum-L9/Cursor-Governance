---
name: end-session
description: Repair a session close that did not land (SessionStart printed CLOSE_GAP) — canonical repair-write, never a push
---

# /end-session — repair a missed session close

**Normal session ends need nothing.** Both hosts close automatically:

| Host | Event | What runs |
|---|---|---|
| Cursor | `sessionEnd` | `graphiti-session-end.sh` closes the continuation; `governance-backup.sh` → `session_end_preserve.py` parks this conversation's authored paths on `refs/l9/preserved/session/<sid>` |
| Claude Code | `SessionEnd` | `session_end_close.py`: the same preserve, then the same close under `claude-session-end` |

A resumed conversation closes again and **supersedes** its earlier continuation.
Nothing on session end stages, commits or pushes (CANONICAL_LAW §5.1).

This command is the **repair** for a close that did not land. Skill:
[`skills/l9-end-session/SKILL.md`](../skills/l9-end-session/SKILL.md). Map:
[`docs/MEMORY_PIPELINE_MAP.md`](../docs/MEMORY_PIPELINE_MAP.md),
[ADR-0028](../docs/decisions/ADR-0028-session-hydrate-close-visibility.md).

## When to use

- SessionStart printed `CLOSE_GAP <reason>` and `REPAIR: /end-session` (both
  hosts read the prior session's close receipt locally).
- You know the automatic close failed or was killed (Claude Code caps SessionEnd
  at 60 s).

Not for `DEGRADED` (memory did not answer) or `ENVIRONMENT_FAULT` (runtime
unbound): those are `make memory-readiness`, not a close repair (ADR-0032).

## Execution

### 1 — Repair the continuation (required)

```bash
GOV="$HOME/.cursor-governance"
WS="${CURSOR_PROJECT_DIR:-${CLAUDE_PROJECT_DIR:-$(pwd)}}"
PRIOR="$WS/.l9/memory/previous_opened.json"
SID="$(jq -r '.session_id // ""' "$PRIOR" 2>/dev/null)"
(cd "$GOV" && "$GOV/.venv/bin/python" -m ops.memory.cli health --workspace "$WS")
(cd "$GOV" && "$GOV/.venv/bin/python" -m ops.graphiti.hydration.cli repair-write \
  --project-dir "$WS" --session-id "${SID:?no_prior_session_in_previous_opened.json}" \
  --objective "{TASK}" --next "{NEXT}" --files "{FILES}" --blocker "{BLOCKER}")
```

- Every step here runs as written in every session, swarm children included
  (#1890). Each form is one the gates already admit:
  - no `PYTHONPATH`: `python -m` run from `$GOV` already imports from `$GOV`
    first, and a swarm child may not set an interpreter-hook variable
    (`ops/autonomy/coding_agent_binding_gate.py`);
  - no `python -c`: `jq` reads the JSON;
  - the interpreter is named `"$GOV/.venv/bin/python"`, never a `"$PY"`
    variable. The execution and merge gates cannot read a bare variable used as
    a command word. They refuse `$("$PY" …)` and peel `"$PY" … "$WS"` down to a
    bare `$WS` (`GATE_WRAPPER_UNPARSEABLE`; "command $WS is an expansion that
    cannot be read");
  - the `${SID:?…}` message has no spaces, which the execution gate would split
    into words.

- `repair-write` is the only close-gap repair: it writes the canonical
  continuation **and** stamps the close receipt. `ops.memory.cli write` does
  neither and is not this step.
- Do **not** pass `--agent-id` or set `L9_MEMORY_AGENT_ID`. Identity is derived
  from host markers (`ops/memory/agent_identity.py`); a value that differs from
  the derived one is refused as identity drift.
- A receipt already `closed_canonically` is skipped unless `--supersede`.

### 2 — Durable lessons (optional)

One atomic fact per write, built by the contract builder and passed unchanged to
the `l9-graphite-memory` MCP tool (`l9.agent_memory_write.v1`):

```bash
NS="$(cd "$GOV" && "$GOV/.venv/bin/python" -m ops.memory.cli resolve --workspace "$WS" \
  | jq -r '.namespace.write_namespace_hint')"
(cd "$GOV" && "$GOV/.venv/bin/python" -m ops.memory.agent_write build \
  --namespace "$NS" --class insight --content "{one terse fact}" --tag "{topic}")
```

→ `memory.write_agent` with exactly those arguments. Use `memory.phase_lock` →
`memory.write_governed` only for a conflict-sensitive fact.

### 3 — Handoffs (only after a publication)

Generate both briefs from the debt ledger (record friction first with
`session_debt.py friction`), then deliver them:

```bash
"$GOV/.venv/bin/python" "$GOV/ops/autonomy/session_debt.py" handoff --workspace "$WS" \
  --pr {PR} --objective "{TASK}" --status "{STATUS}" --next "{NEXT}"
(cd "$GOV" && "$GOV/.venv/bin/python" -m ops.reports.publish handoffs --workspace "$WS")
```

**End-session is memory (2026-12-11).** Operator, relayed by master M-DIR-CG-52:
"EndSession should be a memory thing no more briefs it was built to be that from the
start just needs activating". No brief is required or written. The handoff command also
builds the session's atomic records into `.l9/memory/end-session-records.json`. Pass each
record's arguments unchanged to `memory.write_agent`. The records carry `references`,
never `supersedes`.

In a CTO session (`/lcto` or `/lcto-pec`), add `--cto-brief-input <findings.json>`. The
CTO findings become insight records, and ranked changes become decision records. The CTO
session is detected from the existing CTO-mode marker. A non-CTO session writes only the
handoff records. `--briefs-root docs/roadmap/end-session-briefs` writes Markdown briefs
only as an explicit opt-in.

### 4 — Report

Name the repaired session id, the receipt status after the repair, the lesson
count, and whether handoffs were delivered.

## Never

- `git add -A`, a commit of foreign paths, or any push. Unpublished work is
  already parked by the session-end preserve; publish with `make pr`.
- The governance backup script from this command (that is `/governance-backup`,
  an explicit operator action).
- `memory-bank/`, PICKUP records, Redis session context — all retired.
