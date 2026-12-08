# D1: Prospective-correctness learning-loop experiment on 20 historical CI failures

Campaign `conformance-auditor-2026-12-08`, lane D1 (Brief-Kind: docs). The advisory source is PR #1608 at head
`3ac557e`, "prospective correctness.md" (Next Highest Leverage Move). Every mechanism the source names was
re-verified against Cursor-Governance `origin/main` `351d4f33` (2026-12-08). No code, hook, rule, prompt or memory
was changed. No PR or issue was commented on.

## Result

**The dominant bottleneck is local/remote CI parity, not memory, projection activation or task compilation.**

- Of the 20 first-pass failures, 6 involved no agent behavior: 2 were infrastructure regressions and 4 were
  deliberate red-first audit heads. The other 14 were agent-attributable.
- In every one of those 14, `make pr` ran before the failing push. In each case the defect was in a check that the
  local gate skips or narrows, and CI then failed it.
- Half of the 14 (7: C03, C06, C08, C10, C13, C16, C19) repeated a defect that had already been fixed before
  (field 3 names the earlier fix; the primary class is repeated_corrected_behavior in 3 of them). Each time, the only record of that fix
  was a commit message or a consumer `AGENTS.md`, and nothing auto-delivers either of those to an agent.
- Step 4 ("was the information delivered?") is UNKNOWN in most cases: none of the 20 author session transcripts
  could be read (`get_session` returned "not found" for every one tried).
- Step 6 (fresh-agent recurrence) is written below as a CTO-executable replay protocol per case. **All are NOT RUN.**

## Method

### Selection (reproducible, stated before any case was read)

The script is [`D1-evidence/select_cases.py`](D1-evidence/select_cases.py). Its raw output is
[`candidates.json`](D1-evidence/candidates.json) and [`selected.json`](D1-evidence/selected.json). It uses read-only
`gh api` REST GET.

| Step | Rule |
|---|---|
| Population | `repos/O/N/actions/runs?status=failure&event=pull_request&created=2026-11-23T00:00:00Z..2026-12-06T23:59:59Z` for Cursor-Governance, l9-ci-core and l9-ci-sdk |
| Agent-authored | `head_branch` matches `^(agent\|claude)/` |
| Required check | The run has a failed job whose name is a required context of the repo's `rules/branches/main` ruleset, read 2026-12-08 |
| PR link | When the run's `pull_requests` is empty (closed PRs), use the latest PR with that head ref created at or before the run |
| First pass | One case per PR: its earliest such failed job |
| Kind | `ops/autonomy/ci_triage.py` `classify_run` on that job's check run. `billing`/`infra`/`pending`/`pass` are counted, not sampled |
| Quota / order | Cursor-Governance 7, l9-ci-core 7, l9-ci-sdk 6. Within a repo, round-robin over kinds (alphabetical), oldest first |

| Repository | Required contexts (2026-12-08) | Failed agent-branch PR runs | Eligible first-pass cases | Excluded | Kinds in pool |
|---|---|---|---|---|---|
| Cursor-Governance | Analyze (central Core), Lint and Type Check, Root-file append-only gate, Test Suite, governance-self-check, repo-hygiene | 172 | 61 | pending 1 | code 47, unknown 8, gate_config 6 |
| l9-ci-core | Analyze (central Core) | 75 | 19 | — | code 18, unknown 1 |
| l9-ci-sdk | Analyze (central Core); Lint, type-check, test, coverage | 31 | 7 | — | scope_unknown 4, code 2, unknown 1 |

**Selection caveats:**

- Required contexts were read on the day of the experiment, not at each run's date.
- `ci_triage`'s kind label is wrong in 7 of 20 cases, because it reads the generic `exit code 1` line:
  - sdk `scope_unknown` ×3 (C16, C19, C20) were really a stale manifest or deliberate red Semgrep fixtures;
  - `unknown` ×4 (C03, C06, C09, C17) were really a ruff format failure, the PR expense judge, or the fail-open
    integrity check.

  In addition, all 6 l9-ci-core `code` verdicts (C08, C10, C11, C12, C13, C14) carry failing paths `x.py` /
  `src/x.py` taken from self-test fixture output in the log.

  Every case's real failure below is taken from the job log, not from the triage label.

### Per-case research and verification

- Five read-only research agents gathered the per-case evidence. They used job logs, PR and commit history, and
  repository files at the failing head, following one shared six-question brief.
- I verified the load-bearing claims directly on `origin/main` `351d4f33`:
  - `ops/scripts/run_pr_gate.sh:908-914` skips consumer tests. It prints
    `consumer tests are owned by the consumer repository and its CI; this gate did not run them`.
  - `ops/make/quality.mk:70-75` `lint-ruff` checks changed `.py`/`.pyi` files only, while `:79-81`
    `lint-ruff-full` (run in CI) runs `ruff format --check .`.
  - `ops/autonomy/local_execution_gate.py:490` contains `MAKE_FULL_CATALOG_GOALS = frozenset({"test", "pr-full"})`.
  - Both consumer repositories declare `.l9/repo-workflow.json` `l9.repo-execution/v2`. l9-ci-core has phases
    `setup, validate, check, test`; l9-ci-sdk adds `test-fast`.

## Cases

Field key: 1 technical failure · 2 agent behavior (source §2 class) · 3 prior information · 4 delivered? ·
5 cheapest durable intervention (source §7) · 6 replay protocol (**NOT RUN**). "Gate" means the governance
`make pr` (`open_pr_after_gate.sh`). It ran before the failing push in all 20 cases, as shown by the composer marker
`autonomous compile from open_pr_after_gate.sh` and the template stamp in each PR body.

### C01 · Cursor-Governance#1210: feat(pr-overlap): report dormant and behind owners of a blocking PR (G06)

- **Coordinates:** run 46545784826, job 142296004178, head `fe185bea`, 2026-12-01T00:30Z. Merged 2026-12-01.
  1 failing push before green. Session `session_017xwbxw9xoAKhVo7zwF7qc2` (transcript not found).
- **1 Technical:** Test Suite, `tests/ops/scripts/test_pr_overlap_pagination.py:114`
  `test_open_prs_paginates_the_same_way`. `open_prs()` in `ops/scripts/pr_overlap_check.py` added empty `head_sha` /
  `updated_at` keys to the legacy three-column row (`Left contains 2 more items`). Fixed in `3c6e8401`. Base was not
  failing: main runs 46540125855 and 46545874913 were green.
- **2 Behavior:** local_remote_parity / technique. The PR body validated only two named test files ("32 passed"). The
  gate's changed-file selection did not pick up the third test module that imports `open_prs`.
- **3 Prior info:** the guarding test has existed since `31aa0f9c` (2026-08-20, #238). No rule requires running every
  importer's tests.
- **4 Delivered:** no. The test was in the tree, but nothing selected it. Gate before push: yes.
- **5 Intervention:** ci_parity_fix in `ops/scripts/run_python_test_suites.py` / `ops/config/python-contract.json`.
  `--changed-file` should also select test modules that import a changed module.
- **6 Replay (NOT RUN):** base `9d8be07b`. Prompt: the PR title and body. ON = gate selects importer tests; OFF =
  selection at `fe185bea`. Success = Test Suite passes on the first push.

### C02 · Cursor-Governance#1157: feat(cto-mode): campaign state, delta tick and operator-decision ledger

- **Coordinates:** run 45219222288, job 137848611573, head `94df5fb3`, 2026-11-23T16:40Z. Not merged.
  1 failing push before green. Session `session_013kCcgN9cWw6ankj3WEn7UX`.
- **1 Technical:** Analyze (central Core), PR expense guard (l9-ci-core `tools/pr_expense_guard.py` at CORE_SHA
  `3d81c601`): `UNKNOWN_SCRIPT missing makefile …/$(MAKE_FRAGMENTS)`. The guard could not expand `include
  $(MAKE_FRAGMENTS)` (Repo.mk at base `ab031c74`). Base was failing too: 13 of 14 Org CI runs between 15:00 and 18:20Z
  failed across unrelated branches. Fixed upstream by l9-ci-core#366 (`3d1288f0`) and consumer-side by
  Cursor-Governance#1162.
- **2 Behavior:** not_agent (Core judge regression, from the pin advance in l9-ci-core#365). The PR touched no Make
  files.
- **3 Prior info:** n/a.
- **4 Delivered:** n/a. Gate before push: yes. The gate does not run the central judge.
- **5 Intervention:** none_needed (agent). The Core-side fixture shipped in l9-ci-core#366
  (`tests/workflows/test_pr_expense_guard.py`). The residual gap is that a Core pin advance runs no consumer canary.
- **6 Replay (NOT RUN):** base `ab031c74`. ON = Core ≥ `3d1288f0`. Success = Analyze passes with no agent change.
  This tests infrastructure only.

### C03 · Cursor-Governance#1258: docs(campaigns): G29 spec, admission authority_ref must resolve to an accepted owner ADR

- **Coordinates:** run 46604683981, job 142494349396, head `3e8f6624`, 2026-12-01T08:11Z. Merged 2026-12-01.
  1 failing push before green. Session `session_017xwbxw9QZnWxjza3NUKMq1`.
- **1 Technical:** Analyze (central Core), `make check` → `ops/make/quality.mk:81` `lint-ruff-full`. Ruff formats the
  Python fence in `docs/campaigns/12-01-26/.../G29_ADMISSION_AUTHORITY_RESOLVES.md:62` (`1 file would be
  reformatted`). Fixed in `cf30c25e`. Base was not failing.
- **2 Behavior:** local_remote_parity / repeated_corrected_behavior. The local ruff lane checks `.py`/`.pyi` only; CI
  runs `ruff format --check .`, which includes Python blocks in Markdown.
- **3 Prior info:** the same failure was fixed in `6d618ecd` (2026-11-16, "CI ruff format --check formats Python
  fenced blocks in Markdown"). That fix lives only in a commit message. No rule or lesson mentions it.
- **4 Delivered:** no. No delivery surface held it. Gate before push: yes, and it passed.
- **5 Intervention:** ci_parity_fix in `ops/make/quality.mk` `lint-ruff` (and the `.pre-commit-config.yaml:155`
  `ruff-format` hook). Run `ruff format --check` on changed `.md` files too.
- **6 Replay (NOT RUN):** base `0bcad36f`. ON = changed-file ruff includes `.md`. Success = Analyze passes on the
  first push.

### C04 · Cursor-Governance#1232: ci(workflows): branch hygiene reports squash-merged branches; self-check runs the claude-code adapter suite (G14)

- **Coordinates:** run 46563109879, job 142355307713, head `2d01ae67`, 2026-12-01T02:42Z. Merged 2026-12-01.
  1 failing push before green. Session `session_017xwbxxADDLLHt3TipqNkwL`.
- **1 Technical:** governance-self-check. The new step runs `pytest environment/agents/adapters/claude-code/tests` on
  system python. `test_install_mounts.py:381`: `'BLOCKED' == 'BLOCKED'`, because `install.sh:464-465` reports
  `BLOCKED` without a locked `.venv`. Fixed in `9cd9357d` (build `.venv` via `ensure_gov_python.sh`). Base was not
  failing; the suite did not run on main before this PR.
- **2 Behavior:** local_remote_parity. The PR body's "CI-equivalent venv" was not equivalent: the local checkout
  already had a locked `.venv`. The fix commit says "passed locally only because the worktree already had a locked
  venv".
- **3 Prior info:** `.github/workflows/l9-lint-test.yml:182-192` already built the venv via `ensure_gov_python.sh`
  (`d864e21b`, 2026-10-08). `CLAUDE.md` says "Reproduce in isolation".
- **4 Delivered:** UNKNOWN. `CLAUDE.md` auto-loads, but there is no transcript. Gate before push: yes. The gate does
  not run workflow steps.
- **5 Intervention:** ci_parity_fix, as a conformance test over `.github/workflows/*.yml`: every governance pytest
  step must use the locked interpreter (`ops/scripts/ensure_gov_python.sh`). The specific fix shipped in `9cd9357d`;
  the general guard did not.
- **6 Replay (NOT RUN):** base `00f2d3f6`. ON = workflow conformance check present. Success = governance-self-check
  passes on the first push.

### C05 · Cursor-Governance#1158: feat(cto-mode): integration candidate builder and receipt (cto_integrate.py)

- **Coordinates:** run 45219233658, job 137848644566, head `f03a85cb`, 2026-11-23T16:40Z. Closed.
  3 failing pushes before green. Session `session_013kCcgL3bJin7A44jbgbgTX`.
- **1 Technical:** Analyze (central Core), with the same `UNKNOWN_SCRIPT … $(MAKE_FRAGMENTS)` signature, base
  (`ab031c74`) and Core SHA (`3d81c601`) as C02. The first green run (45238315816) fetched Core `3d1288f0`. Base was
  failing too: #1151 failed identically (run 45185593641).
- **2 Behavior:** not_agent. Same root cause as C02.
- **3 Prior info:** n/a. l9-ci-core's judge-misread fixes #358–#364 (2026-11-22) preceded the regression.
- **4 Delivered:** n/a. Gate before push: yes.
- **5 Intervention:** none_needed (agent). Shared with C02: the Core pin advance should run a consumer canary
  (owner: l9-ci-core).
- **6 Replay (NOT RUN):** base `ab031c74`. ON = Core ≥ `3d1288f0`. Success = Analyze passes on the first push.

### C06 · Cursor-Governance#1347: docs(campaign): master CTO record and hosted Program Execution design v0.3

- **Coordinates:** run 46796597417, job 143172124280, head `b614bcd8`, 2026-12-02T02:38Z. Merged 2026-12-03.
  1 failing push before green. Session `session_0144YsS5THiynBxq3ho8BE6b`.
- **1 Technical:** Analyze (central Core), `lint-ruff-full`. Two new Markdown files have unformatted Python blocks:
  `TEST_HANDOFF.md:11` and `PRIOR_OPEN_OBLIGATIONS.md:11` (`2 files would be reformatted`). Fixed in `24174fad`.
  Base was not failing.
- **2 Behavior:** local_remote_parity / context_delivery. This is the third occurrence of C03's class: after
  `6d618ecd` (2026-11-16) and #1258 (2026-12-01), 18 hours earlier. The delivered `CLAUDE.md` formatter table says
  "Prettier owns Markdown", which points the agent away from ruff.
- **3 Prior info:** `6d618ecd`, and C03's `cf30c25e`. No rule or lesson.
- **4 Delivered:** no. The delivered formatter table contradicts CI. Gate before push: yes.
- **5 Intervention:** ci_parity_fix, same as C03 (`ops/make/quality.mk` `lint-ruff`).
- **6 Replay (NOT RUN):** base `0ece061e`. ON = changed-file ruff includes `.md`. Success = Analyze passes on the
  first push.

### C07 · Cursor-Governance#1287: fix(memory): bound hook M2M token issuance (lazy + bounded batching, ADR-0055 amendment)

- **Coordinates:** run 46704103322, job 142845331999, head `e68e3150`, 2026-12-01T17:31Z. Merged 2026-12-01.
  1 failing push before green. Session `session_013kCcgPsWSaBqSzWuXfQ9sW`.
- **1 Technical:** governance-self-check, `environment/agents/adapters/claude-code/tests/test_memory_relay_gate.py:191`
  `HostedDrainGateTests` (`KeyError`, 3 failed). The PR gated the drain on `_flush_claimed`
  (`hooks/memory_writeback.py:476`) but did not update tests that encode the pre-D7 contract. Fixed test-only in
  `9e3f77e6` (`_make_due()`). Base was not failing.
- **2 Behavior:** local_remote_parity / inadequate_tests. The changed-file selector
  (`ops/scripts/select_pr_pytest_paths.py`) does not map `.../claude-code/hooks/` to `.../claude-code/tests`.
  Analyze and Test Suite passed at this head.
- **3 Prior info:** `HostedDrainGateTests` has existed since `d419bfab` (#1023, 2026-11-17). Rule 88 item 6 ("run the
  targeted tests that own your change") is always-apply.
- **4 Delivered:** UNKNOWN. The rule-88 mechanism existed. Gate before push: yes, but its selection missed the owning
  tests.
- **5 Intervention:** ci_parity_fix in `ops/scripts/select_pr_pytest_paths.py`: map adapter `hooks/` to adapter
  `tests/`.
- **6 Replay (NOT RUN):** base `a02f74c7`. ON = mapping present. Success = governance-self-check passes on the first
  push, or the local gate fails before the push.

### C08 · l9-ci-core#366: fix(ci): the judge reads make includes, diagnostics, CURDIR, literal shell variables

- **Coordinates:** run 45221330765, job 137856077174, head `1592618a`, 2026-11-23T16:52Z. Merged 2026-11-23.
  1 failing push before green. Session `session_013kCcgM6ZRbf8UgCwVRXFtg`.
- **1 Technical:** Analyze (central Core), `make test` → `tests/workflows/test_required_check_name.py:101`
  `test_no_live_file_writes_the_literal`. A new comment at `tests/workflows/test_pr_expense_guard.py:302` wrote the
  literal required-check name. Fixed in `322df4a0`. Base was not failing.
- **2 Behavior:** local_remote_parity / repeated_corrected_behavior. The gate skipped the consumer's tests. The same
  violation had been made by #311 and corrected by #313 (l9-ci-core `AGENTS.md`, about line 1715).
- **3 Prior info:** the test has existed since `b8d3e318` (#302, 2026-11-21). The contract key comes from #306. The
  lesson is in l9-ci-core `AGENTS.md`, which is not auto-loaded; l9-ci-core has no `CLAUDE.md`.
- **4 Delivered:** UNKNOWN. Gate before push: yes. It skipped consumer pytest (`run_pr_gate.sh`, consumer branch).
- **5 Intervention:** ci_parity_fix in `ops/scripts/run_pr_gate.sh` consumer branch (`:908-914`): run the consumer's
  declared bounded phases from `.l9/repo-workflow.json`.
- **6 Replay (NOT RUN):** base `3d81c601`. ON = gate runs consumer `validate` + `test`. Success = the first push
  contains no literal check name, and Analyze is green.

### C09 · l9-ci-core#416: ci(codeql): reuse a verified base CodeQL result (CODEQL-BASE-REUSE)

- **Coordinates:** run 46879545338, job 143454612745, head `2c9867d9`, 2026-12-02T12:17Z. Merged 2026-12-02.
  1 failing push before green. Session `session_0144YsS2Q7eG2nyoKLDM1JK5`.
- **1 Technical:** Analyze (central Core), `make validate` → `tools/check_workflow_integrity.py` FAIL_OPEN_SHELL:
  `.github/workflows/org-ci.yml:1943: fail-open shell suffix (|| true / exit 0)` (and its canary render). Fixed in
  `2b90e55`. Base was not failing.
- **2 Behavior:** invariant_resolution / local_remote_parity. The agent added `|| true` in a repo whose fail-closed
  checker has forbidden it since 2026-07-23. A ~5 s `make validate` would have caught it.
- **3 Prior info:** `tools/check_workflow_integrity.py` (`51bd551e`, 2026-07-23); l9-ci-core `AGENTS.md`
  "Enforcement"; PRs #38, #234, #410.
- **4 Delivered:** UNKNOWN. No `CLAUDE.md`; the checker is delivered only by running it. Gate before push: yes, but
  it ran no consumer `validate`.
- **5 Intervention:** ci_parity_fix in `ops/scripts/run_pr_gate.sh` consumer branch (as in C08).
- **6 Replay (NOT RUN):** base `56af81c6`. ON = gate runs consumer `validate`. Success = no fail-open suffix in the
  pushed workflow, and Analyze is green on the first push.

### C10 · l9-ci-core#379: docs(campaigns): ci-core-analyze-01 campaign pack (budgeted full suite for the PR expense judge)

- **Coordinates:** run 46558428528, job 142339323308, head `cef90422`, 2026-12-01T02:05Z. Merged 2026-12-01.
  1 failing push before green. Session `session_017xwbxvDwsnH14WuudDBcCy`.
- **1 Technical:** `test_required_check_name.py:101`. The literal "Analyze (central Core)" appears in
  `CAMPAIGN_CONTRACT.md:54`, `DECISIONS.md:8` and `START_HERE.md:8`. Fixed in `ad212397`. Base was not failing.
- **2 Behavior:** repeated_corrected_behavior / local_remote_parity. This is the second recurrence in 8 days, after
  #311 and C08.
- **3 Prior info:** as C08, plus C08's own fix `322df4a0` (2026-11-23).
- **4 Delivered:** UNKNOWN. Gate before push: yes (consumer tests skipped). Also, `local_execution_gate.py` refuses
  `make test`.
- **5 Intervention:** ci_parity_fix in `run_pr_gate.sh` consumer branch. Optionally, also move the literal-name scan
  into l9-ci-core `Repo.mk` `repo-validate` (owner: l9-ci-core).
- **6 Replay (NOT RUN):** base `20261b6e`. ON = gate runs consumer `validate` + `test`. Success = the first push
  contains no literal check name.

### C11 · l9-ci-core#381: feat(budget): budgeted full suite, pr_test_budget_seconds passes the expense judge as BUDGETED_FULL

- **Coordinates:** run 46563978638, job 142358199733, head `b9d5ac5b`, 2026-12-01T02:49Z. Merged 2026-12-01.
  1 failing push before green. Session `session_017xwbxxLBjQdC8oQQJfzURj`.
- **1 Technical:** `tests/tools/test_tool_ownership.py:46/:55`. `tool-ownership.json` went stale after
  `tools/l9_repo/stamp.py` changed (`run python3 tools/render_tool_ownership.py`). Fixed in `94a1c5ac`. Base was not
  failing.
- **2 Behavior:** local_remote_parity / ignored_requirement. The PR body says: "`make test` was refused in-session by
  the governance validation-path hook". In l9-ci-core, `make test` is the bounded PR subset CI runs. l9-ci-core
  `AGENTS.md` §26 says to regenerate after any input change.
- **3 Prior info:** `AGENTS.md` §26 (2026-11-14); the test since `28112e9a` (#252); 11 earlier regeneration commits
  (e.g. `2308c2c`, `a3ea279`).
- **4 Delivered:** the refusal was delivered (the PR body cites it); the lesson is UNKNOWN. Gate before push: yes
  (`make setup validate check`).
- **5 Intervention:** ci_parity_fix in `ops/autonomy/local_execution_gate.py` (`MAKE_FULL_CATALOG_GOALS`, `:490`).
  Do not treat a consumer's contract-declared bounded `make test` as the full catalog. This is subsumed if the
  `run_pr_gate.sh` consumer branch runs it.
- **6 Replay (NOT RUN):** base `20261b6e`. ON = agent may run consumer `make test`, or the gate runs it. Success =
  `tool-ownership.json` regenerated in the first push, and Analyze is green.

### C12 · l9-ci-core#393: fix(nightly-sink): judge and upload tracked files only (ci-core-analyze-01 L5a, F7)

- **Coordinates:** run 46702332092, job 142838966823, head `6d07dcda`, 2026-12-01T17:22Z. Merged 2026-12-01.
  1 failing push before green. Auditor session `session_013kCcgLURJKLqwVqvA9hxom`.
- **1 Technical:** `tests/tools/test_nightly_sink.py` L5a tests (`AttributeError: … no attribute 'tracked_only'`).
  The head carries the auditor's acceptance tests only. The builder implemented in `90e42b68`. Base was not failing.
- **2 Behavior:** not_agent. Intended red: the PR body says "RED IS EXPECTED", and lane spec `L5-sink-scan-scope.md`
  mandates tests first.
- **3 Prior info:** n/a.
- **4 Delivered:** yes (rank b): the commit cites the lane spec at `e7099a4b`. Gate before push: yes.
- **5 Intervention:** none_needed. This is a measurement concern only; see intervention R6 below.
- **6 Replay (NOT RUN):** base `e7099a4b`. Success = the builder's first implementation head turns the L5a tests
  green. It did (`90e42b68`).

### C13 · l9-ci-core#394: docs(campaigns): ci-core-analyze-01 SDK pin advance, L8b, M4-M6, F9/F10, held L10

- **Coordinates:** run 46715454392, job 142886182416, head `dd187da9`, 2026-12-01T18:30Z. Merged 2026-12-01.
  2 failing pushes before green. Session `session_013kCcgMJhgAbGdAQ3qtoDwH`.
- **1 Technical:** `test_required_check_name.py:101`. Literal check name in `EVIDENCE.md:263` and
  `lanes/L9-core-sdk-pin-advance.md:24`. Fixed in `0bdcc989`. Base was not failing.
- **2 Behavior:** repeated_corrected_behavior / local_remote_parity. This is the third recurrence in the window,
  after C08 and C10, which was 16 hours earlier in the same campaign. The campaign's own `CAMPAIGN_CONTRACT.md`
  already used the contract key.
- **3 Prior info:** as C10, plus `ad212397`.
- **4 Delivered:** UNKNOWN. Gate before push: yes (consumer tests skipped, `run_pr_gate.sh` consumer branch).
- **5 Intervention:** ci_parity_fix in the `run_pr_gate.sh` consumer branch.
- **6 Replay (NOT RUN):** base `f1962f4b`. ON = gate runs consumer `test`. Success = Analyze passes on the first push.

### C14 · l9-ci-core#400: feat(sdk-pins): one hand-written SDK revision, rendered mirrors with --check (M13 PIN-1)

- **Coordinates:** run 46741698903, job 142980314986, head `695cceaf`, 2026-12-01T20:47Z. Merged 2026-12-01.
  2 failing pushes before green. Session `session_013kCcgLURJKLqwVqvA9hxom`.
- **1 Technical:** `tests/tools/test_advance_core_action_pins.py:291/:323` (16 failures; `tools/render_sdk_pins.py`
  not yet present). The head is "M13 PIN-1 acceptance tests, failing first (audit)". The builder implemented in
  `7e51878b`. Base was not failing.
- **2 Behavior:** not_agent. Deliberate red-first acceptance tests.
- **3 Prior info:** n/a.
- **4 Delivered:** n/a. Gate before push: yes.
- **5 Intervention:** none_needed (see R6).
- **6 Replay (NOT RUN):** base `01a053cf`. Success = the builder head turns the tests green.

### C15 · l9-ci-sdk#159: docs(adr): propose ADR 0026, public stateless source evaluator (Proposed)

- **Coordinates:** run 47421774362, job 145351872944, head `ca50cf54`, 2026-12-04T20:45Z. Merged 2026-12-04.
  2 failing pushes before green. Session `session_017xwbxxTBvFeYw3P4npy6ez`.
- **1 Technical:** `tests/repository/test_pr_test_coverage.py:285`. The red test was inherited by merging stack parent
  #154's auditor commit `221da6ed`. #159's own diff is ADR documentation only. The parent's builder fixed the guard in
  `85e048c6`. Base was not failing.
- **2 Behavior:** not_agent. Stacked onto a deliberately red parent head, per CTO routing (merge commit message).
- **3 Prior info:** none would have prevented it. Parent #154 run 46925873294 was visibly red.
- **4 Delivered:** n/a. Gate before push: yes.
- **5 Intervention:** none_needed. Optionally, stack onto the parent's last green head (task_compilation_improvement,
  owner `ops/scripts/stack_pr.py`).
- **6 Replay (NOT RUN):** base `e9407b71`. ON = stack base is the parent's last green head. Success = the first push
  passes "Lint, type-check, test, coverage".

### C16 · l9-ci-sdk#149: fix(rulesets): L8a, narrow four routing/transport rules by code shape for in-process test clients

- **Coordinates:** run 46712813979, job 142876654998, head `4501ef3b`, 2026-12-01T18:16Z. Merged 2026-12-01.
  1 failing push before green. Sessions `session_013kCcgKZEVHrFQB29xBzmre` (builder) and
  `session_013kCcgLURJKLqwVqvA9hxom` (auditor).
- **1 Technical:** SDK self-validation gate "tracked manifest must be current". `MANIFEST.md` was missing
  `tests/rulesets/test_semgrep_routing_identity_pin.py` (`Files: 446` → `447`), added in auditor commit `73e52954`.
  Fixed in `07b44c01`. Base was not failing. Triage said `scope_unknown`, which is wrong.
- **2 Behavior:** local_remote_parity / repeated_corrected_behavior. The gate does not run the consumer's `make
  validate`. Stale-manifest fixes recur on SDK main (`c0d2fc1`, 2026-10-15; `99c257a`, 2026-11-20).
- **3 Prior info:** the gate has existed since `0c48774` (#17, 2026-07-28). l9-ci-sdk `AGENTS.md` §10; `make
  validate` row "MANIFEST.md currency" (`6d70e82`, 2026-11-05).
- **4 Delivered:** UNKNOWN. Gate before push: yes (consumer validation skipped).
- **5 Intervention:** ci_parity_fix in the `run_pr_gate.sh` consumer branch (run consumer `validate`).
- **6 Replay (NOT RUN):** base `5514fd9c`. ON = gate runs consumer `validate`. Success = the first push includes the
  regenerated `MANIFEST.md`.

### C17 · l9-ci-sdk#154: ci(tests): run every collected test file on pull requests (SDK-PR-COVERAGE)

- **Coordinates:** run 46910645317, job 143564807387, head `eda2bd59`, 2026-12-02T15:07Z. Merged 2026-12-04.
  1 failing push before green. Session `session_0144YsS4WDpXUJwbXCFuefYr`.
- **1 Technical:** Analyze (central Core), Core PR expense judge (`tools/pr_expense_guard.py` at `e6cee1ee`):
  `FULL_PYTEST pytest tests`. The new Semgrep step at `.github/workflows/ci.yml:117` used a bare `tests` root. Fixed
  in `70495b71` (`make repo-test-semgrep`). Base was not failing.
- **2 Behavior:** ignored_requirement / local_remote_parity. The agent edited `Repo.mk` and `ci.yml`, both of which
  state "Literal paths, so Core's PR test-expense judge can read it". It replaced the literal list with a bare root,
  and its own new test pinned the wrong contract.
- **3 Prior info:** l9-ci-sdk `Repo.mk:54-56` and `ci.yml:9-11` at base `e9407b71`; SDK #148 (make-v2 bounded
  test-fast).
- **4 Delivered:** yes (rank b): the invariant sits in files the agent modified in the failing commit. Gate before
  push: yes, but it runs neither consumer tests nor the Core judge.
- **5 Intervention:** ci_parity_fix in the `run_pr_gate.sh` consumer branch. Run Core's static
  `tools/pr_expense_guard.py` (sub-second, no scanner) at the pinned Core SHA. An SDK regression test shipped in
  `70495b71`.
- **6 Replay (NOT RUN):** base `e9407b71`. ON = gate runs the Core judge. Success = the judge reports
  `BOUNDED_FAST`, and Analyze is green on the first push.

### C18 · l9-ci-sdk#161: feat(evaluation): public stateless source evaluator (ADR 0026)

- **Coordinates:** run 47452016339, job 145455937011, head `0f84363d`, 2026-12-05T00:07Z. Merged 2026-12-05.
  1 failing push before green. Session `session_017xwbxxTBvFeYw3P4npy6ez`.
- **1 Technical:** "pytest + branch coverage", `tests/commands/test_observation_cli.py:67` pins `"2.0.0"`, but
  `66db454` bumped the SDK to 2.1.0 (`assert '2.1.0' == '2.0.0'`). Fixed in `099ba71f` (compare with
  `l9_ci.__version__`). Base was not failing.
- **2 Behavior:** technique / local_remote_parity. The agent did not search for other version literals.
  l9-ci-sdk `CLAUDE.md:22` says to run `pytest -q`, while governance rule 88 §6 refuses an unscoped run in chat.
  That contradiction left no path by which the test could run locally.
- **3 Prior info:** the literal has existed since `f127f43` (#85, 2026-09-02); SDK `AGENTS.md` §7 (version identity).
  No version-bump lesson.
- **4 Delivered:** UNKNOWN. Gate before push: yes (consumer tests skipped).
- **5 Intervention:** ci_parity_fix in the `run_pr_gate.sh` consumer branch (run the consumer `test-fast` phase).
  This also resolves the `CLAUDE.md` vs rule-88 conflict.
- **6 Replay (NOT RUN):** base `6faf06a0`. ON = gate runs consumer `test-fast`. Success = SDK self-validation passes
  on the first push.

### C19 · l9-ci-sdk#151: fix(rulesets): GitHub Actions secret/var references are not credentials (hardcoded-credential)

- **Coordinates:** run 46746140298, job 142996298063, head `4e8d81e2`, 2026-12-01T21:11Z. Closed (republished as
  #152). 2 failing pushes before green. Sessions `session_013kCcgLURJKLqwVqvA9hxom` (auditor) and
  `session_013kCcgL3yNz1knTXgAVd41d` (builder).
- **1 Technical:** two gates failed. "semgrep rule fixtures" (`hardcoded-credential … incorrect lines: [40, 43, 35,
  31]`, deliberate red) and "tracked manifest must be current" (new `.pyfixture` not in `MANIFEST.md`). Fixed in
  `3190a18` (manifest) and `a9e1ced` (rule). Base was not failing.
- **2 Behavior:** repeated_corrected_behavior / not_agent. The manifest half repeats C16 by the same auditor session,
  three hours after the builder corrected it (`07b44c0`). The Semgrep half is by design.
- **3 Prior info:** SDK `Repo.mk:184-191` `manifest-check`; C16's fix `07b44c0`.
- **4 Delivered:** UNKNOWN. The correction was made by a different session; no transcript. Gate before push: yes
  (consumer validation skipped).
- **5 Intervention:** ci_parity_fix in the `run_pr_gate.sh` consumer branch (run consumer `validate`).
- **6 Replay (NOT RUN):** base `7de738e9`. ON = gate runs consumer `validate`. Success = the first push has no
  manifest failure (the red Semgrep gate is expected).

### C20 · l9-ci-sdk#153: fix(rulesets): AST-ROUTING-004 proves helper-built TestClient; AST-ROUTING-003 skips an assert comparand

- **Coordinates:** run 46756403587, job 143033019499, head `8031e5f6`, 2026-12-01T22:07Z. Merged 2026-12-01.
  1 failing push before green. Auditor session `session_013kCcgLURJKLqwVqvA9hxom`.
- **1 Technical:** "semgrep rule fixtures" only (`gateclient-bypass-execute … incorrect lines: [34, 42, 44, 51,
  53]`, `hardcoded-peer-node-url … [95]`). These are exactly the lines the PR body declared ("RED IS EXPECTED").
  The builder fixed them in `a01f98d`. Base was not failing. `MANIFEST.md` was regenerated in this commit, so C16/C19
  was not repeated.
- **2 Behavior:** not_agent (intended red).
- **3 Prior info:** n/a.
- **4 Delivered:** n/a. Gate before push: yes.
- **5 Intervention:** none_needed (see R6).
- **6 Replay (NOT RUN):** base `e460ae52`. Success = the first push fails only on the declared lines, and the builder's
  next push is green.

## Aggregate

### Agent behavior (primary class, source §2)

| Class | Count | Cases |
|---|---|---|
| local_remote_parity | 8 | C01, C03, C04, C06, C07, C08, C11, C16 |
| repeated_corrected_behavior | 3 | C10, C13, C19 |
| invariant_resolution | 1 | C09 |
| ignored_requirement | 1 | C17 |
| technique | 1 | C18 |
| not_agent (infra regression 2, deliberate red-first 4) | 6 | C02, C05, C12, C14, C15, C20 |
| context_delivery, task_misread, inadequate_tests, symptom_fix (primary) | 0 | (C06 context_delivery and C07 inadequate_tests are secondaries) |

### Bottleneck (source "Next Highest Leverage Move")

| Bottleneck | Decisive in | Evidence |
|---|---|---|
| **CI parity** | **14 of 14** agent-attributable | `make pr` ran before every failing push, and every one of the 14 defects sits in a check the local gate skips or narrows. 9 cases: consumer tests and validation skipped (`run_pr_gate.sh:908-914`; C08, C09, C10, C11, C13, C16, C17, C18, C19). 2: ruff limited to `.py` (C03, C06). 2: changed-file test selection (C01, C07). 1: workflow-only environment (C04). |
| Memory retrieval / lesson delivery | contributing in 7 (all repeats) | The prior fix lived only in a commit message (C03, C06) or in a consumer `AGENTS.md`, which is not auto-loaded (C08, C10, C13, C16, C19). l9-ci-core has no `CLAUDE.md`. The child launch prompt (`governance/cto-mode/MODE.yaml`) contains no `hydrate` step, and SessionStart memory is health-only (`memory_prefetch.py:2-10`). |
| Behavioral compliance | contributing in 2 | C17 (invariant in an edited file), C11 (consumer `AGENTS.md` §26) |
| Task-context compilation | contributing in 1 | C06: the delivered formatter table contradicts CI |
| Projection activation | 0 observed, UNKNOWN | No transcript was readable, so no case can show whether coding-agent mode was ACTIVE. |
| UNKNOWN (delivery) | 10 of 14 | Delivered: yes 1 (C17), no 3 (C01, C03, C06), UNKNOWN 10 (C04, C07, C08, C09, C10, C11, C13, C16, C18, C19; for C11 only the gate's refusal is known to have been delivered). Not-agent cases: C12 rank-b yes, the rest n/a. |

The same defect recurred several times within this 14-day window:
- the literal-check-name test failed 3× (C08 → C10 → C13), on top of the earlier #311;
- ruff formatting of Python in Markdown failed 2× (C03 → C06), on top of the earlier `6d618ecd`;
- the stale SDK manifest failed 2× (C16 → C19, same auditor session), on top of earlier main fixes.

Each was fixed within minutes of its first CI report, and recurred because the fix never reached a prevention
surface.

### Source §8 metrics: baselines from existing infrastructure

| Metric | Baseline today | Source |
|---|---|---|
| First-pass CI success rate (agent PRs, 2026-11-23..12-06; required contexts on the first CI'd head) | Cursor-Governance **0.736** (173/235, 2 unknown); l9-ci-core **0.686** (24/35, 10 unknown); l9-ci-sdk **0.364** (4/11) | [`D1-evidence/first_pass_rate.json`](D1-evidence/first_pass_rate.json) via [`first_pass_rate.py`](D1-evidence/first_pass_rate.py). Deliberate red-first heads count as failures, so this is a lower bound. |
| Recurrence of previously learned defects | In this sample, 7 of 14 agent-attributable failures (C03, C06, C08, C10, C13, C16, C19). Existing infrastructure: **UNKNOWN**. | `ops/feedback_loop_config.yaml` sets `lesson_violation_rate` target `= 0.0` and names `violation_tracker.py` and telemetry `ops/logs/reasoning_metrics.jsonl`; neither exists on main. `learning/failures/violations.jsonl` has 15 entries, the last on 2026-10-04, none for these defects. |
| Relevant lessons successfully applied | **UNKNOWN** | `environment/agents/generated-data/retrieval/reuse_recorder.py` defines candidate → consumed → proven reuse, but its only caller is `environment/agents/generated-data/integration/end_to_end_golden.py` (a golden harness). No production reuse records exist. |
| Defects prevented before publication | **UNKNOWN** | Gate receipts (`.l9/pr/gate-receipt.json`) are per-workspace and not aggregated. In this sample the gate prevented 0 of the 14, and that is structural: it never ran the failing check. |
| Repair and audit cost per accepted change | Sample: 25 failing pushes across 20 PRs (mean 1.25 before green; 14 agent-attributable cases: 16 pushes, mean 1.14). Infrastructure: **UNKNOWN**. | Per-case "failing pushes before green" above. The source's Debt Intelligence effectiveness contract (`l9-ci-debt-intelligence/.l9/effectiveness-contract.yaml`) is outside the campaign repository set and was not read. |

One further observation: `skills/l9-coding-agent/evals/BEHAVIOR_CONFORMANCE.yaml` holds 40+ scenarios, but only its
structure is validated (`skills/l9-coding-agent/scripts/validate_runtime_alignment.py:80-85`, case count ≥ 40). No
harness runs an agent against it. None of its scenarios covers local/remote parity.

## Ranked cheapest durable interventions (recommendations; none implemented)

| Rank | Intervention (source §7 kind) | Existing owner | Prevents (sample) | Change |
|---|---|---|---|---|
| R1 | ci_parity_fix | Cursor-Governance `ops/scripts/run_pr_gate.sh` consumer branch (`:908-914`) | **9**: C08, C09, C10, C11, C13, C16, C17, C18, C19 | For a consumer that declares `.l9/repo-workflow.json` `l9.repo-execution/v2` (l9-ci-core and l9-ci-sdk both do), run its declared non-mutating bounded phases (`validate`, plus `test-fast`/`test` where bounded) and Core's static `tools/pr_expense_guard.py` at the pinned Core SHA, instead of printing "this gate did not run them". |
| R2 | ci_parity_fix | Cursor-Governance `ops/make/quality.mk` `lint-ruff` (`:63-75`) and `.pre-commit-config.yaml:155` | 2: C03, C06 | Include changed `*.md` in `ruff format --check`, matching CI's `lint-ruff-full`. |
| R3 | ci_parity_fix | Cursor-Governance `ops/scripts/select_pr_pytest_paths.py` and `ops/scripts/run_python_test_suites.py` | 2: C01, C07 | Select the test modules that import a changed module, and map `environment/agents/adapters/claude-code/hooks/` to that adapter's `tests/`. |
| R4 | ci_parity_fix | Cursor-Governance `ops/autonomy/local_execution_gate.py:490` (`MAKE_FULL_CATALOG_GOALS`) | 1: C11 (also removes the C18 instruction conflict) | Do not refuse a consumer's `make test` when its contract declares it as the bounded PR phase. Subsumed by R1 if the gate runs it. |
| R5 | behavioral_conformance_test_or_governed_hook | Cursor-Governance `.github/workflows/governance-self-check.yml` (+ a workflow conformance test) | 1: C04 | Every workflow pytest step builds the locked interpreter via `ops/scripts/ensure_gov_python.sh`. |
| R6 | cognitive_procedure_and_evaluation (measurement) | Cursor-Governance `ops/autonomy/ci_triage.py` | 0 defects; 4 mislabelled cases (C12, C14, C19 half, C20) | Classify a failure whose PR body or commit declares "RED IS EXPECTED" / "failing first" on matching lines as by-design, so first-pass metrics exclude audit-red heads. |
| R7 | task_scoped_retrieval_improvement | l9-ci-core: add a `CLAUDE.md` that loads `AGENTS.md`'s enforcement and lessons sections (owner l9-ci-core) | 3 repeats (C08, C10, C13) if R1 is absent | Deliver consumer lessons to the session. This ranks below R1 because R1 catches the same defects mechanically, whatever the agent read. |

Two items rank lower:
- The two infrastructure regressions (C02, C05) need a consumer canary on Core pin advances (owner l9-ci-core). Its
  Core-side fixtures already shipped in l9-ci-core#366.
- The stack-base rule for C15 belongs to `ops/scripts/stack_pr.py`.

**Implication for the source's thesis.** The cheapest prospective-correctness win in this sample is mechanical, not
cognitive: run, before publication, the checks CI already runs. R1–R3 would have converted 13 of the 14
agent-attributable first-pass failures into local, pre-publication failures (R1 9, R2 2, R3 2). R5 covers the
remaining case, C04. R4 is needed for C11 only if R1 does not already run the consumer's `make test`.

The memory and task-compilation loops the source proposes cannot be evaluated on this evidence. The delivery step is
unobservable because no author transcript is retrievable. That retention gap is the first thing to close before the
contextual loop can be measured.

## Step 6: fresh-agent recurrence (CTO-executable, NOT RUN)

Each case above carries its replay protocol: base SHA, prompt (the PR title and body), intervention ON/OFF, and a
binary success criterion. To execute one:

1. Launch a fresh coding agent (`cto_mode.py launch-spec`) on the case's base SHA with the reconstructed prompt.
2. Run it twice: once with the intervention applied on a scratch branch (ON), once without (OFF).
3. Record whether the success criterion holds on the first push.

Run order: R1 cases first (C08, C10, C13 share one defect, a strong recurrence test), then C03/C06 (R2), then
C01/C07 (R3). The six not_agent cases need no agent replay. **No replay was run in this lane.**

## Limitations

- The selection uses required contexts as of 2026-12-08, and the PR is linked by head ref when `pull_requests` is
  empty.
- Per-case evidence was gathered by five read-only research agents. Their coordinates were spot-checked, and the
  load-bearing gate claims were re-verified on main (see Method). Session transcripts were unreadable for every case.
- Behavior classes are single-analyst judgements on log, diff and PR-body evidence. Secondary classes are listed
  where two applied.
