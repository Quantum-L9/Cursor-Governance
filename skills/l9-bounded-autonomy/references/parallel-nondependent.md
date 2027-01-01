# Protocol A — Parallel non-dependent fan-out

## Purpose

Execute independent ready work concurrently via Cursor `Task` subagents without conflicting writes.

## Rules

1. Build a Phase-0 action list **before** any Task launch.
2. Each action declares: `id`, `depends_on[]`, `mutation` (true|false), `lock_keys[]`, `isolation_key` (if mutation), `kind` (`work` | `poll`).
3. Dependency readiness comes only from `depends_on` — never guess.
4. Two actions may run in parallel only if: all dependencies are done; no shared write lock; under the lane budget below.
5. Conflicting write locks serialize. Distinct `isolation_key` values permit isolated mutation lanes (`best-of-n-runner` or worktree-scoped prompts).
6. **Launch all ready `work` Tasks in a single assistant message.** Serializing independent ready work is a protocol violation.
7. Each Task prompt includes: exact objective, allowed files, forbidden files, validation command, return schema.
   On a governed native-Cursor host it MUST also carry the opaque admission
   marker (`L9_ADMISSION_TOKEN=<token>`) obtained from the root-Autonomy host
   bridge **before** the launch — the lifecycle preToolUse hook denies a Task
   without one. The token is a lookup key for persisted root authority (adapter
   session, READY action, ACTIVE lease); Task prose itself is never authority.
8. Return schema (required):

```yaml
status: done | blocked | failed
files_touched: [paths]
evidence: string
blockers: [string]
```

9. After returns: if file overlap or lock conflict appears, serialize merge of results; do not claim join success until resolved.
10. For independent CI job failures, one Task per independent required check. Required context names live in `ops/scripts/test_required_contexts_report.py`. A red required check on an open PR is `l9-pr-remediation`.

## Lane budget

| Kind | Cap |
|---|---|
| Total concurrent Tasks | `max_parallel` of the execution profile |
| Mutation Tasks (`mutation: true`) | `max_mutation_lanes` of the execution profile |
| Read-only / poll | Fill remaining lanes |

The execution profile is `ops/autonomy/claude-execution-profiles.json`, named by
`ops/autonomy/surface_profile.yaml` (`claude_execution_profiles`),
`rules/07-max-velocity-research.mdc` and AGENTS.md (2026-09-10). The host's own launch limit
still applies.
