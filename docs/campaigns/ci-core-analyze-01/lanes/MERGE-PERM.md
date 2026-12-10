# MERGE-PERM — pre-approve the sanctioned merge invocation, nothing else

Campaign `ci-core-analyze-01`. Builder lane, one PR in
Quantum-L9/Cursor-Governance. Operator directive 2026-12-08: agents may merge in
every repository except Quantum-L9/.github, under the existing gates.

## Problem

A CTO session's host auto-mode classifier refuses
`stack_safe_merge.py --run/--queue` as "Destructive", although it is the one
sanctioned merge tool (CANONICAL_LAW §6.2.17, rules 48 and 88). The governed
permission surface is the managed settings template
(`environment/agents/adapters/claude-code/settings.template.json`), projected
into `.claude/settings.json` by `ops/scripts/reconcile_claude_settings.py` and
`ops/scripts/sync_generated_artifacts.py`.

## Change

1. **Allow rules (permissions.allow only).** Built from
   `merge_gate.MERGE_COMMAND`, the one owner of the canonical prefix:
   - `Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo * --run)`
   - `Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo * --queue *)`

   Claude Code matches a Bash rule against the whole command, `*` stands for
   any text, and every subcommand of a compound command must be allowed
   (code.claude.com/docs/en/permissions, "Wildcard patterns", "Compound
   commands"). The syntax has no alternation, so `--run` and `--queue` are two
   rules. One rule covering both (`--repo *`) would also allow `--print`,
   `--json` and `--train`.
2. **No other transport.** No rule for `gh pr merge`, the REST merge or
   auto-merge endpoints, curl, MCP merge tools, another interpreter path, or a
   relative script path. No broad Bash allow and no classifier relaxation.
3. **Quantum-L9/.github is refused in code.** `stack_safe_merge.py` refuses
   `--repo Quantum-L9/.github` (case-insensitive, `.git` suffix tolerated) for
   `--run`, `--queue` and `--train` right after argument parsing, before any
   GitHub call. It prints `{"status": "REFUSED", "code":
   "MERGE_REPOSITORY_EXCLUDED", ...}` and exits `EXCLUDED_REPOSITORY_EXIT` (6).
   `--train` is refused too because it enqueues and merges. `--print` and
   `--json` stay available: they merge nothing.
4. **merge_gate.py is unchanged.** It still recognises both allowed forms as
   merge transports and still applies merge authority to them.

## Acceptance

- The rendered settings carry the new rules, matching only the
  stack_safe_merge `--run`/`--queue` forms. Positive and negative cases are
  tested, the negatives being `gh pr merge`, `gh api .../merge`, curl,
  `--print`, `--json`, `--train`, a different python path, and compound
  commands.
- `--repo Quantum-L9/.github` with `--run`, `--queue` or `--train`, in any
  case, is refused before any network call, under a stubbed `gh`, `git` and
  `curl` that record and fail.
- merge_gate recognises the allowed invocation and denies it without a grant
  in strict mode.
- The existing settings and permissions tests pass, and the rendering is
  idempotent.

## CTO rulings (2026-12-08)

- Q1: two rules, one per mode, are accepted; both transports are sanctioned
  (§6.2.17).
- Q2: the MQ-a non-queue golden `org-only-.github:clean` changes to the
  refusal (exit 6, `REFUSED`, no writes). The operator directive changes that
  contract; it is not a weakened test. No other golden changes.

## Tests

- `tests/ops/autonomy/test_merge_perm.py`
- `tests/ops/autonomy/test_stack_safe_merge_nonqueue_fixtures.py` (the one
  expectation above)
