<!--
--- SKILL_META ---
skill_schema: 1
origin: l9-end-session
layer: reference
role: session_close_protocol
tags: [l9, session, handoff, memory, governance]
owner: igor_beylin
status: active
version: 2.0.0
updated: 2026-11-14
auto_chain: extract-chat
--- /SKILL_META ---
-->

# /end-session — close repair walkthrough

## How a session closes (automatic, both hosts)

| Host | Event | Steps | Budget |
|---|---|---|---|
| Cursor | `sessionEnd` | 1. `graphiti-session-end.sh` → `close_session.py` (`ContinuationCapsuleV2` → governed candidate → `memory.close` → distill). 2. `governance-backup.sh` → `session_end_preserve.py` parks this conversation's authored paths on `refs/l9/preserved/session/<sid>`. | 30 s / 120 s |
| Claude Code | `SessionEnd` | `session_end_close.py`: preserve first (local, fast), then the same close under `claude-session-end`. A post-publish Stop also closes, with the handoff brief. | 60 s (host cap) |

- The authored-path ledger (`~/.cursor/l9/sessions/<sid>/authored.json`) is fed
  by Cursor `postToolUse` / `afterShellExecution` and by Claude `PostToolUse`
  (Write / Edit / MultiEdit / NotebookEdit). Preserve reads only that ledger,
  never porcelain, and never touches the worktree (rules/49 item 8).
- Every close is idempotent per transcript head. A resumed conversation has a
  new head, closes again, and supersedes its earlier continuation.
- Nothing on session end stages, commits or pushes (CANONICAL_LAW §5.1).
- The next SessionStart on either host reads the prior session's close receipt
  locally and prints `CLOSE_GAP <reason>` + `REPAIR: /end-session` when it did
  not land.

Authority: CANONICAL_LAW §5.1, §8.6, §8.9; ADR-0028 (amended 2026-09-07),
ADR-0030, ADR-0031, ADR-0032. Protocol spec: `end-session.yaml`.

---

## The repair

### 1. Repair the continuation (required)

```bash
GOV="$HOME/.cursor-governance"
WS="${CURSOR_PROJECT_DIR:-${CLAUDE_PROJECT_DIR:-$(pwd)}}"
SID="$(jq -r '.session_id // ""' "$WS/.l9/memory/previous_opened.json" 2>/dev/null)"
(cd "$GOV" && "$GOV/.venv/bin/python" -m ops.memory.cli health --workspace "$WS")
(cd "$GOV" && "$GOV/.venv/bin/python" -m ops.graphiti.hydration.cli repair-write \
  --project-dir "$WS" --session-id "${SID:?no_prior_session}" \
  --objective "{TASK}" --next "{NEXT}" --files "{FILES}" --blocker "{BLOCKER}")
```

- Every step runs as written in every session, swarm children included
  (#1890). It sets no `PYTHONPATH`, because `python -m` from `$GOV` already
  imports from `$GOV`. It runs no `python -c`; `jq` reads the JSON. It names
  the interpreter `"$GOV/.venv/bin/python"`, never a `"$PY"` variable that the
  execution and merge gates cannot read as a command word. Its `${SID:?…}`
  message has no spaces.
- No `--agent-id`, no `L9_MEMORY_AGENT_ID`: identity is derived, and a
  differing configured value is refused as identity drift.
- If health fails or the write is refused, report the gap. Do not fall back to
  `memory-bank/` or a provider write.

### 2. Durable lessons (optional)

Model-authored facts take the agent lane (ADR-0033): one `memory.write_agent`
per atomic fact on the `l9-graphite-memory` MCP server, its arguments built by
the contract builder and passed unchanged (`l9.agent_memory_write.v1`):

```bash
NS="$(cd "$GOV" && "$GOV/.venv/bin/python" -m ops.memory.cli resolve --workspace "$WS" \
  | jq -r '.namespace.write_namespace_hint')"
(cd "$GOV" && "$GOV/.venv/bin/python" -m ops.memory.agent_write build \
  --namespace "$NS" --class insight --content "{one terse fact}" --tag "{topic}")
```

The builder stamps the derived `agent:<id>` tag and a content-derived
`idempotency_key`. `memory.phase_lock` → `memory.write_governed` (add
`--task-signature`) is the optional conflict-sensitive pair; the phase lock
authorizes no file edit, commit or push. A human operator may use the operator
CLI; the model never substitutes it for the agent write.

### 3. Handoffs (only after a publication)

```bash
"$GOV/.venv/bin/python" "$GOV/ops/autonomy/session_debt.py" handoff --workspace "$WS" \
  --pr {PR} --objective "{TASK}" --status "{STATUS}" --next "{NEXT}"
(cd "$GOV" && "$GOV/.venv/bin/python" -m ops.reports.publish handoffs --workspace "$WS")
```

The first generates both handoffs from the debt ledger. Their Stop hooks carry
them to hosted memory. It also builds the session's atomic memory records into
`.l9/memory/end-session-records.json`. The second delivers the handoffs (the
session handoff as the PR's handoff comment, governance friction to its intake).
Nothing is committed onto the PR.

**End-session is memory (2026-12-11).** Operator, relayed by master M-DIR-CG-52:
"EndSession should be a memory thing no more briefs it was built to be that from the
start just needs activating". No brief is required or written. Pass each record in
`.l9/memory/end-session-records.json` unchanged to `memory.write_agent`. The records
carry `references` (for example `--memory-reference <continuation record id>`), never
`supersedes`.

In a CTO session (`/lcto` or `/lcto-pec`), add `--cto-brief-input <findings.json>`. The
CTO findings become insight records, and ranked changes become decision records. The CTO
session is detected from the existing CTO-mode marker. A non-CTO session writes only the
handoff records. `--briefs-root docs/roadmap/end-session-briefs` writes the former
Markdown briefs only as an explicit opt-in.

### 4. Report

```markdown
## Session close repaired
- session: {SID} — receipt {status} (write_count {n})
- lessons written: {count}
- handoffs: {delivered | not applicable — no publication}
```

## Retired — do not do

| Retired step | Why |
|---|---|
| Governance backup push (`git add -A` + `git push` of the SSOT) | Session end does not push (CANONICAL_LAW §5.1); rules/49 forbids `git add -A`; publication is `make pr` |
| Redis `cache_set_session_context` | Not a resume layer; the continuation record is the resume SSOT |
| PICKUP records / `--kind pickup_context` | Retired provider-era format; stamps no close receipt |
| `memory-bank/` writes | Retired 2026-08-11 |
| `--agent-id cursor` | Identity is derived; a configured value is refused as drift |
