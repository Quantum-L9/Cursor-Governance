# Corrected directive — PR remediation skill repair

This file is the execution contract. Read `Agent Instructions.md` and
`VALIDATION.md` first. Where this file, `PLAN_DOCUMENT.json`, or older wording
differ, this file wins.

## Authority

- Repair `skills/l9-pr-remediation` version 5.12.0 and the surfaces named below.
- Live source matches audit revision
  `11c9b6a2cc6515ad3c5cb0db0313e6ba55abeb9a` and SSOT `main` `7234be316`.
- Do not add a control plane, scheduler, receipt authority, or canonical
  semantic primitive.
- Do not mutate live pull requests, post review comments, merge, or close
  issues during qualification.
- Do not change `ops/config/merge-authority.json`, branch protection, CI
  rulesets, workflow permissions, or secrets.
- Do not change `skills/l9-issue-remediation` in this repair.
- Do not edit `.github/workflows/**`.
- Preserve required checks, thread resolution, stack safety, and the denial of
  `--admin`, force-push, and hard reset.
- `CANONICAL_LAW.md` and `AGENTS.md` stay unchanged unless a corrected
  instruction would otherwise contradict a live fragment. In that case, append
  a named fragment. Do not rewrite historical paragraphs.

## Start

Execution starts from `origin/main` in a worktree created by:

```bash
bash "$HOME/.cursor-governance/ops/scripts/agent_worktree_start.sh" \
  --agent-id <id> --task-id pr-remediation-skill-fix
```

Do not use raw `git worktree add`. Do not mix this work into
`feat/l9-feedback-gateway` or `feat/nonblocking-agent-execution`.

If a reviewed plan exists, follow that plan. If planning is the current task,
use `PLANNING_PROMPT.md` and stop at the admitted plan.

Re-read `skills/l9-pr-remediation/SKILL.md` on the execution base before
editing. Live version is 5.12.0. Unpublished 5.13.0 poll wording is not
authority unless it is already on that base.

## Surfaces

Change these together when the finding requires it:

- `skills/l9-pr-remediation/SKILL.md`
- `skills/l9-pr-remediation/references/`
- `skills/l9-pr-remediation/scripts/ingest_signals.py`
- `skills/l9-pr-remediation/scripts/protocol.py`
- `skills/l9-pr-remediation/scripts/require_audit.py`
- `skills/l9-pr-remediation/scripts/reply_threads.py`
- `skills/l9-pr-remediation/scripts/issue_handoff.py`
- `skills/l9-pr-remediation/scripts/validate_plan.py`
- `skills/l9-pr-remediation/scripts/gate_receipt.py`
- `skills/l9-pr-remediation/scripts/sonar_fetch.py`
- `skills/l9-pr-remediation/scripts/codeql_fetch.py`
- `skills/l9-pr-remediation/scripts/semgrep_fetch.py`
- `skills/l9-pr-remediation/scripts/debt_audit.py`
- `skills/l9-pr-remediation/scripts/self_test.py`
- `skills/l9-pr-remediation/scripts/activation_cases.json`
- `skills/l9-pr-remediation/expertise_model.yaml`
- `skills/l9-pr-remediation/skill_intelligence_report.yaml`
- `ops/autonomy/pr_fleet.py`
- `ops/autonomy/pr_board.py` only when check identity cannot be consumed
  without a board change
- `commands/pr.md` and `commands/pr-train.md` only when the active instruction
  contradicts the corrected behavior
- `tests/skills/l9_pr_remediation/`
- `tests/ops/autonomy/test_pr_fleet.py`
- board, queue, and merge tests only when that owner behavior changes
- generated skill registries, through the existing generator

Bump the skill version from the version on the execution base.

## Required behavior

### Signals

Flatten every paginated check-run page, including later object pages that
carry `check_runs`.

A pending, queued, or in-progress check is wait evidence. It is not a repair
finding. Unavailable and superseded checks stay unresolved or ignored
according to their status. They do not become repair findings.

Keep distinct findings that share a file and line. Carry every thread and
comment identity.

Give each finding a stable identity from its native source identity. Input
order must not change that identity.

Bind scanner evidence to repository, pull request, and the live head. The
same pull-request number or an explicit path does not prove currency.

Measure completeness against the final ledger. Missing identifiers and
partial reads stay unresolved.

A missing or unknown path stays unknown. It does not grant a codebase edit.

### Audit and fleet

Reject a handoff whose schema version is not an accepted
`l9.pr-audit.remediation-handoff` version. Consume every applicable handoff,
not only the newest mtime.

Preserve repository, pull request, head, finding, write surfaces, and
disposition through bind, assignment, and acceptance. Re-check the live head
at the consumer boundary.

An audit hold covers the affected pull request and its true dependency
closure. Independent eligible pull requests stay available. A known
unresolved finding stays unresolved across a head movement until it is
revalidated.

A single pull-request argument stays on that pull request unless the user
widens the scope.

Include base branch and retarget state in fleet identity. A retarget with the
same head invalidates the affected topology.

### Verification and retry

A declared local-verify result is not execution proof. Bind the existing
verification result to the candidate and the applicable test surface. Do not
create a universal new receipt.

Zero review threads is a valid zero-obligation result. Do not require a batch
summary for that case. Treat a zero count as zero.

A recurring finding at a new verified head is eligible for a new diagnosis.
Reject a blind duplicate action against unchanged evidence. Keep the bounded
retry policy.

Do not rerun an unchanged sufficient gate. Do not bypass a failed required
check. Do not treat `make precommit-repo` as proof of full CI.

### Review effects and issue handoff

Before a reply or resolve, re-check repository, pull request, live head,
thread identity, and current disposition. Read the result back after the
write. Do not resolve a human decision solely to clear a merge gate.

Validate the issue-handoff output path before `gh issue create`. Reconcile a
matching open or completed issue before creating another. An ambiguous
timeout is reconciled before retry. Parallel retries create at most one
issue. Keep the parent pull request, finding, and owner link.

If `l9-issue-remediation` still requires `open_issues=0`, record that reverse
handoff as incompatible and continue independent pull-request work.

### Coordination

Use one census per unchanged cohort and one observation owner for each wait
condition. Do not repeat `plan --board` for unchanged facts. Keep terminal
status ownership. Do not occupy the turn with a foreground poll when the
live skill text already requires nonblocking observation. On live 5.12.0,
replace duplicate observation with one status read and continued independent
work, without dropping ownership of the terminal result.

Align `SKILL.md`, active commands, references, activation cases, and the
self-test with the corrected behavior. Tests assert behavior. They do not
lock the old defective wording.

Consume existing board, claim, repair, generated-refresh, stack-safe merge,
publication, memory recall, and CI evidence owners.

## Tests

Convert P01 through P11 into native tests, or show equivalent existing
coverage, asserting the corrected result.

Run:

```bash
python3 skills/l9-pr-remediation/scripts/self_test.py
python3 -m pytest -q tests/skills/l9_pr_remediation/test_ingest_signals_rest.py
python3 -m pytest -q tests/skills/l9_pr_remediation/test_protocol.py
python3 -m pytest -q tests/ops/autonomy/test_pr_fleet.py
python3 -m pytest -q tests/skills/l9_pr_remediation/test_reply_threads_cited_commits.py tests/skills/l9_pr_remediation/test_reply_threads_live_origin.py tests/skills/l9_pr_remediation/test_reply_threads_transport.py
```

Run board, queue, and merge tests from the advisory plan when those owners
change.

## Qualification

Disposition F-001 through F-019 against the repaired source. Then run a
read-only shadow comparison of the current open pull-request cohort. Do not
queue, merge, comment, close issues, or change settings during that shadow.
Leave held and documentation pull requests unchanged.

A live canary needs separate authorization after the repair lands. Do not
claim operational improvement from the shadow alone.

## Finish

After the repair and qualification, scoped-commit the authored paths, run
`l4_local.py authorize-release`, then `PR_REMEDIATE=0 make pr`. Do not stack
the repair onto an unrelated newest open PR. The finish report must include
the opened PR URL.

## Out of scope

- Issue-remediation implementation
- Foundation admission merges
- Program Execution core and admission
- Merge-authority mode changes
- Live pull-request mutation during qualification
- Rewriting the advisory `PLAN_DOCUMENT.json` as if it had been admitted
