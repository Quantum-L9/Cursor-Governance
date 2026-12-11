# Lane FRICTION-TRIAGE: session-friction issues #1891, #1892, #1893

Brief-Kind: builder · Repository: Quantum-L9/Cursor-Governance · 2026-12-10

Authority: master CTO closure directive, item 5: "fix any that is an
existing-tool defect within freeze; record the rest". The architecture is
frozen, so this lane adds no new mechanism and no new gate, and weakens no
gate's fail-closed behaviour.

Classes:
- (a): an existing-tool defect, meaning the tool does something its own
  contract or docs say it must not.
- (b): intended fail-closed behaviour, or a change that would add a mechanism
  or relax a gate.

Evidence provenance: three read-only helper agents gathered the first
citations, one per issue. Every path:line below was re-read in this session
before the decision, and each verdict is this session's own.

All three issues have a single occurrence, reported from PR #1884.

## #1891 gitleaks-event-scope-flags-history: class (b), recorded

**Friction:** the PR gitleaks check scans every commit in base..head. One
intermediate commit with secret-shaped text keeps a PR red unless history is
rewritten. The workaround was a single-commit replacement PR.

**Tool:** the PR secret scan does not run in this repository. It runs in the
central Core `security.yml` (Quantum-L9/l9-ci-core) and is enforced inside
the required check "Analyze (central Core)" (`.github/workflows/l9-lint-test.yml:172`).
None of this repository's 17 workflows invokes gitleaks. The in-repo record
of Core's scope is
`docs/campaigns/12-03-26/L9_CI_Unified_Leverage_Campaign_v1.7.1/evidence/HARVEST_LEDGER.md:122`:
"event scope is base..head for a pull request or merge group".

**Documented contract:** history is in scope, and the repository's own
documentation says so throughout.
- `SECURITY.md:65`: "**gitleaks** — secret scanning on every commit".
- `AGENTS.md:2772-2773`: "secret scanners read history, so a sentinel that was
  later replaced still fails them".
- `.gitleaks.toml:3`: "Full git-history secret archaeology stays an org/CI
  concern."

No document says the PR scan covers only the diff or only the final tree.

**Sanctioned remedy already on record:** the same failure was met before and
resolved in the same way.
- `docs/campaigns/convergence-12-10/lanes/FIND-GITLEAKS.md:21-24`: #1853 was
  replaced by a single-commit PR, and no `.gitleaksignore` entry was added.
- `docs/end-session-briefs/2026-11-30-layer3-memory-agent-interaction-repair-v1/GOVERNANCE_FRICTION_BRIEF.md`
  F2: refusing a self-written `.gitleaksignore` was judged correct.
- The prevention is `AGENTS.md:2772` (never make fixtures secret-shaped).

**Decision:** (b). The scanner behaves as its documented contract says, and
fails closed. Narrowing it to the final tree would relax a security gate, and
the scanner is in another repository. Possible improvements, all of them new
mechanisms and therefore out of freeze:
- the local gate (`ops/scripts/run_pr_security.sh:221-283`, which scans
  changed files only, by design per `:2-3`) could also run a base..HEAD
  `gitleaks git` scan, so the failure is caught before push;
- the fixture-shape line could be added to the coding-agent prompt.

## #1892 legacy-plan-edit-needs-pipeline-receipt: class (a)

**Friction:** a one-line security edit to a plan under `docs/plans/backlog/` or
`docs/plans/partial/` fails `plan-pipeline-admit` (`G_ADMIT: no section receipt`).
Legacy plans never had a section receipt. The workaround was `git mv` into
`docs/plans/superseded/`.

**Tool:** `skills/l9-plan-simple/scripts/admit_plan.py`, run by the
pre-commit hook `plan-pipeline-admit` (`.pre-commit-config.yaml:145-150`) on
the PR's changed files (`ops/scripts/run_pr_precommit.sh:228`).
- `admit_plan.py:23`: `SHELVED = ("/built/", "/archive/", "/superseded/",
  "/partially-built/", "/campaigns/")`.
- `admit_plan.py:87-94`: any tracked `*.plan.md` that is not on a `SHELVED`
  path and has no `.section-receipt.json` returns `G_ADMIT: no section receipt
  beside …`.

**Documented contract:** the gate covers current plans only, and the parked
shelves are not current.
- Design plan, `docs/plans/fail_closed_plan_pipeline.plan.json`. Its risk
  mitigation for "Admission on every plan file blocks /ff corpus edits" is
  "Exempt _TEMPLATE.plan.md and apply the gate to kind simple status current
  plans in the changed-file set". Its blast radius says "Historical plans
  outside the diff stay as they are".
- `docs/plans/README.md:20-31`: "Only **top-level** `*.plan.md` files are live".
  The root holds `current` plans. `stale/` is "Open unbuilt work, parked — not
  current (`backlog/` / `pending/` fold here)", with status `stale`.
  `partially-built/` has status `partially-built`.
- The code exempts the not-current `partially-built/` shelf but not the
  not-current `stale/` shelf or its legacy folder names `backlog/`,
  `pending/` and `partial/`. Every plan on those shelves is a historical,
  non-current plan, and the gate still demands a receipt for it.

**Fix (CTO ANSWER 2026-12-10: approved as class (a), bounded):**
- Add `/stale/` to `SHELVED` (`admit_plan.py:23-30`).
- Correct the docstring, which omitted `superseded` and `stale` and did not
  state the gate's current-plan scope.
- Add regression tests in `tests/skills/l9_plan_simple/test_plan_pipeline.py`:
  - `test_admit_exempts_the_stale_shelf` fails on `origin/main`. This was
    shown by running it against main's `admit_plan.py`, which reports
    `1 failed`.
  - `test_admit_still_fails_closed_off_the_shelves` asserts that a
    receipt-less plan is still refused at the plans root, in an unshelved
    directory, when named `stale_notes.plan.md`, and under `not-stale/`.

Fail-closed behaviour is preserved:
- Test V4 still rejects a frontmatter-less plan off the shelves.
- Shelf matching still needs both slashes.
- `tests/skills/l9_plan_simple/` passes in full: 58 passed.

**Shelf evidence: why only `stale/`.** Every reference agrees that only the
plans root is current. The sources disagree on which other folders are
sanctioned shelves:

| Folder | `docs/plans/README.md` | `skills/l9-audit-plans/references/shelves.md` / `SKILL.md` |
|---|---|---|
| `stale/` | `:30` shelf, "parked — not current" | `:22` live shelf, "not current"; `SKILL.md:43` |
| `backlog/`, `pending/` | `:30` "fold here" (into `stale/`) | `:13` "does not fold"; `:31-32` "not a shelf"; `SKILL.md:46` "are not shelves. Do not create them." |
| `partial/` | not mentioned | `:30` "not a shelf"; `SKILL.md:46` |

`stale/` is the only one of the four that both sources treat as a sanctioned
shelf.

**Decision on the other folders (CTO ANSWER 2026-12-10, Option B).**
`backlog/`, `pending/` and `partial/` are not sanctioned shelves
(`skills/l9-audit-plans/SKILL.md:46`; `references/shelves.md:13, :30-32`).
Exempting them would legitimize folders the plan-store law says must not
exist. That is a gate relaxation, not a scope fix, so they are not added and
#1892 is only partly class (a):
- Fixed here: the `stale/` scope gap.
- Recorded, not fixed: the friction for a plan in `backlog/`, `partial/` or
  `pending/`. Those folders still hold 246 tracked `*.plan.md` files.

The sanctioned remedy for a plan in one of those folders is to move it onto a
sanctioned shelf, `stale/` or `archive/superseded/`, before editing it. That is
the #1884 precedent; #1884 used `docs/plans/superseded/`, which the gate also
exempts as `/superseded/`. The PR says `Refs #1892`, and the issue stays open.

**Doc defect, recorded.** `docs/plans/README.md:30` says `backlog/` and
`pending/` "fold here" into `stale/`. That contradicts
`skills/l9-audit-plans/SKILL.md:46` and `references/shelves.md:13`, which say
they are not shelves and are not folded. The README path is outside this
lane's write paths and is left for a docs lane.

## #1893 context7-gate-on-markdown-spec-edit: class (b), recorded; prior CTO judgement re-checked

**Friction:** the Context7 stack-proof gate blocked an Edit to a campaign spec
Markdown table that used no library API. The workaround was loading
`l9-context7-docs`.

**Tool:** `environment/agents/adapters/claude-code/hooks/context7_stack_pretool.py`,
registered as a gate on `Edit|Write|NotebookEdit` for every path
(`.claude/settings.json:95-99`;
`environment/agents/adapters/claude-code/settings.template.json:177-181`).
- `:13-21`: it fires when the path matches `STACK_NAME_RE` or when the path or
  the first 500 characters of the new text match `STACK_BODY_RE =
  \b(api[_-]?key|mcp__|docker compose|pip install|npm install|language_name)\b`.
- `:40-51, :96`: it applies no extension or directory filter.
- `:99`: loading `l9-context7-docs`, calling the Context7 MCP, or a
  `stack-proof.json` PASS receipt clears it.

**Re-check of the stated trigger:** the CTO note says the gate fires because
the text mentions an MCP tool name. The evidence does not support that.
- `\bmcp__\b` does not match a full tool name such as
  `mcp__context7__query-docs`. Tested in this session: `_` is a word
  character, so there is no word boundary after `mcp__`.
- The PR #1884 Markdown patch (`FIND-GITLEAKS.md`) contains table rows with
  the gitleaks rule id `generic-api-key`, which matches `api[_-]?key`. That is
  the trigger.

**Documented contract:**
- The hook docstring (`:2`) says "Deny first Edit/Write of stack files". The
  code defines a stack file by path or body pattern (`:13-21`).
- The deny text (`:101-104`) names "API/MCP/install/Docker".
- `rules/22-context7-auto-invoke.mdc` and `skills/l9-context7-docs/SKILL.md`
  only widen coverage ("Do not skip because the edit is 'just config'"). The
  rule's skip list has only the no-secrets clause, and the skill's skip list
  is about private data, not file types.
- No contract, rule, skill or test exempts Markdown, `docs/`, or text without
  a library API.

**Decision:** (b). The implementation matches its own contract. Exempting
Markdown or docs, or requiring a real library API, would narrow the gate's
trigger. That is a gate relaxation, so the prior "recorded only" judgement
stands on this evidence. The trigger it names is corrected to the
`api[_-]?key` body pattern matching a rule id.
