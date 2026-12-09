# SWARM-LAUNCH — W4 Swarm Reliability (P0): launch gate and sub-CTO auditor launch

Campaign: FACTORY-RELIABILITY-01 · CTO session `session_0144YsRzwidan5yND3hXgRHp` ·
Brief-SHA256 prefix: `ca06137942b4`

## Task (from the CTO brief)

1. Establish CG #1684's disposition. If its 3 builder tests were never rewritten to the
   deny-only, held-only cache contract, rewrite them.
2. Remediate CG #1692 SWARM-GATE-HOLD-CACHE-STORE (audit FAIL): the hold cache is a protected
   store. Contract: a slow registry never authorizes, malformed events are refused, a cached
   clearance never authorizes, protected-cache integrity is enforced, all within the 5 s budget.
3. Remediate CG #1695 (lcto-pec: admit a sub-CTO's one auditor launch) and its stacked #1714.
4. `cto_mode.py launch-spec` emits the seed `prompt` (the brief text) in `create_session`, so the
   CTO never pastes it by hand. Fix it in the existing launch-spec code.

Fix the existing classifiers; add no exception lists and no new orchestration layer.

## Acceptance criteria

- Tests prove: slow registry denies, malformed event refused, cached clearance never authorizes,
  tampered cache refused, decision within 5 s.
- A test proves launch-spec output carries `create_session.prompt` equal to the brief text.
- #1692, #1695 and #1714 are green at their live heads with every audit finding covered by a test.

## Disposition and evidence

| Item | State | Evidence |
|---|---|---|
| 1 | Already done | #1684 merged at `2bce5054` with AUDIT PASS; `bf8204cb` restated the 3 tests to the held-only contract, and the auditor's mutation check (`_CACHEABLE = {"held","clear"}`) turns them red. |
| 2 | #1692 merged main (`e6c0ac22`) | The inherited red (#1684's 3 tests) clears; 84 pass across the timeout, hold-cache-store and binding-gate suites. |
| 2 (5 s) | This PR | `HOLD_DEADLINE_S` 8.0 → 3.5; end-to-end deny with a hanging `gh` through the registered launcher is asserted under 5 s. |
| 3 | Pending the auditor patch | #1695's one open item is criterion 4: the auditor's commit lands via `git am`, unedited. |
| 4 | This PR | `launch-spec --brief B` sets `create_session.prompt` to B's text. |

Where each #1692 criterion is proven (all on main or in this PR):

- slow registry denies: `test_swarm_role_gate_timeout.py::test_a_slow_read_denies_create_session_and_cto_assign`,
  `test_swarm_launch_seed_and_budget.py::test_the_registered_hook_denies_a_hanging_registry_inside_5s`;
- malformed event refused: `test_a_malformed_event_is_denied`, `test_audit_an_event_without_a_tool_name_is_denied`;
- cached clearance never authorizes: `test_audit_a_forged_hold_cache_entry_never_admits_a_held_registry`
  and `..._an_unreadable_registry`;
- tampered cache refused: `test_swarm_gate_hold_cache_store.py` (every role's write, copy, delete
  or link into the cache is denied, through the override directory too);
- decision within 5 s: `test_the_hold_deadline_leaves_the_decision_inside_the_budget` and the
  end-to-end test above.

## Decisions (lane-local)

- **D1 — 5 s is the decision budget, not the hook timeout.** The hook's registered timeout stays
  15 s so the host never kills the hook first (a killed hook fails open). The deadline is 3.5 s,
  which leaves 1.5 s for interpreter start-up and the launcher (measured ~0.1 s locally).
- **D2 — a slow registry costs a retry, never an allow.** Live reads measured 1.5–5.6 s on
  2026-12-08, so some legitimate launches past 3.5 s are denied with "cannot be read"; the CTO
  retries. Only `held` is cached, so the cache never shortens a clearance.
- **D3 — the seed prompt is the exact brief bytes** whose sha256 `brief.sha256` records. A launch
  with no brief (`--role cto`) carries no `prompt` key.
- **D4 — base `main`, not a stack on #1692.** Neither change touches #1692's two files, and both
  build on #1684, which is already on main.
- **D5 — two pinned tests restated, not loosened.** `test_a8_admitted_launch_is_otherwise_unchanged`
  and `test_lcto_output_is_byte_identical_to_origin_main` pinned launch-spec's output. Both now
  require `create_session.prompt` to equal the brief text, and every other byte is still compared.

## Added scope (CTO ANSWER M-FR01-003, ruling FR-M2: stays in this PR)

The liveness items (created-never-started, host row spellings) touch
`ops/autonomy/cto_campaign.py`, outside this PR's footprint, so the publication gate (ADR-0052)
sends them to a PR stacked on this one (rows below).

| Item | Change | Proof |
|---|---|---|
| #1667 killed-hook gap | `swarm_role_gate.main()` arms a watchdog (`WATCHDOG_S` 4.5 s). Whatever stalls the decision, it prints deny and exits 0, so the host never kills an undecided hook and runs the tool. Each `main()` call owes exactly one answer. | `test_a_gate_that_cannot_decide_denies_inside_the_budget`, `test_a_decided_gate_prints_exactly_one_answer` |
| Terse spec refusal | A `BRIEF_SPEC_ACCEPTANCE_MISSING` or `BRIEF_PUBLISH_STEP_MISSING` refusal carries `expected`, the form that clears it (`Spec file: docs/campaigns/<campaign>/lanes/<LANE>.md` plus one concrete `- ` criterion; `PR_REMEDIATE=0 make pr`). | `test_the_spec_refusal_names_the_expected_spec_file_form` (the named form is then admitted) |
| Created-never-started | `cto_campaign.stalled_children` reports `NEVER-STARTED` for a pool child whose host record moved under 60 s after creation and carries no task or post-turn summary, once it is 5 min old. | `test_cto_campaign_never_started.py::test_a_child_created_and_never_started_is_reported`, `test_a_just_created_child_is_not_yet_never_started` |
| Host row spellings | The same classifier read only bare `failed`/`idle` in `status`. The host sends `SESSION_STATUS_BUCKET_FAILED` in `status_bucket`, `SESSION_STATUS_IDLE` in `session_status`, and wraps the page in `ccr`, so `STALLED` never fired on a real dump. Both spellings are now read. | `test_cto_campaign_never_started.py::test_host_spelled_failed_and_idle_states_are_stalled` |

## M-158 host-launch qualification (the CTO runs it; a coding agent cannot call create_session)

Precondition: the CTO's `$HOME/.cursor-governance` is at a revision that contains this PR (after
merge, `/ff`). The workspace has a campaign record whose HOLD is clear.

1. Build the launch:
   `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/cto_mode.py" launch-spec --cto-session <this CTO's session id> --lane-repo Quantum-L9/Cursor-Governance --model <model> --brief <a complete builder brief> --title "M158-QUAL" --tag lane:M158-QUAL --tag campaign:FACTORY-RELIABILITY-01`.
   Confirm `create_session.prompt` equals the brief text.
2. Call `mcp__claude-code-remote__create_session` with that `create_session` object unchanged.
3. Call `mcp__claude-code-remote__send_message` to the new session with `CTO ASSIGN M158-QUAL: qualification only; write CTO-STATUS: idle and stop.`
4. Read the evidence:
   `grep '"hook":"swarm_role_gate_wrap.py"' ~/.l9/claude/hook-timings.jsonl | grep '"kind":"end"' | tail -2`.
   PASS when both lines (tool `…create_session` and `…send_message`) show `"outcome":"exit"` and
   `elapsed_ms` < 5000, and both tools ran (the gate allowed them). Any `"outcome":"killed"`, or
   `elapsed_ms` ≥ 5000, is FAIL. A deny with a named reason inside 5 s is a correct gate decision
   but not a qualification: clear the reason and rerun.
5. Archive the qualification session.

Baseline from this session (child role, 2026-12-09, gate at the governance clone): 5 live
`swarm_role_gate_wrap.py` runs on `subscribe_pr_activity` and `list_sessions` took 85–106 ms,
all `"outcome":"exit"`. Those tools do not read the hold, so they do not qualify the
`create_session` or `CTO ASSIGN` path. The hold path is covered in CI by
`test_the_registered_hook_denies_a_hanging_registry_inside_5s`, which runs through the real launcher.

## Launch brief, verbatim (CTO DIRECTIVE W6)

The seed prompt this lane received, unedited. W6 asked for it as `SWARM-LAUNCH.brief.md`. ADR-0052
refused a new file on #1726, and M-FR01-016 keeps it in #1726, so it lives here, inside the lane
spec #1726 already carries.

````markdown
Brief-SHA256: ca06137942b4 (prefix; full sha in the CTO's pool record)

# SWARM-LAUNCH — W4 Swarm Reliability (P0): launch gate and sub-CTO auditor launch

## TASK

1. Establish CG #1684's actual disposition (no longer open: merged or closed? read it over REST). If its 3 builder tests were never rewritten to the deny-only, held-only cache contract, do that now (on #1692 if #1684 closed unmerged; else a new stacked PR).
2. Remediate CG #1692 SWARM-GATE-HOLD-CACHE-STORE (audit FAIL; read the verdict comment): the hold cache is a protected store. Contract: a slow registry never authorizes, malformed events are refused, a cached clearance never authorizes, protected-cache integrity is enforced, all within the 5 s budget.
3. Then remediate CG #1695 (lcto-pec: admit a sub-CTO's one auditor launch) and its stacked #1714 (adopt-with-caution: re-read live heads first).
4. Make `cto_mode.py launch-spec` emit the seed `prompt` (the brief text) in create_session so the CTO never pastes it by hand; fix it in the existing launch-spec code.
Fix the existing classifiers; add no exception lists and no new orchestration layer.

## SPEC

Spec file: docs/campaigns/FACTORY-RELIABILITY-01/lanes/SWARM-LAUNCH.md

- Tests prove: slow registry denies, malformed event refused, cached clearance never authorizes, tampered cache refused, decision within 5 s.
- A test proves launch-spec output carries create_session.prompt equal to the brief text.
- #1692, #1695 and #1714 are green at their live heads with every audit finding covered by a test.

## RULES

- Campaign FACTORY-RELIABILITY-01; CTO session session_0144YsRzwidan5yND3hXgRHp. Bind /coding-agent mode first; no code change until ACTIVE. Report only with CTO-STATUS / CTO-QUESTION / CTO-BLOCKER lines.
- Repository set: Quantum-L9/Cursor-Governance (write); read-only access to other Quantum-L9 repos pre-authorized. Never push to Quantum-L9/.github. No C1, no deploys.
- Existing PR branch when remediating; dedicated worktree from fetched origin/main for new work. Never replace an existing PR.
- Advancing pushes only within an open PR's footprint; else a stacked PR (PR_STACK=auto). No force-push, rebase, admin-merge, hard reset.
- ADOPT-WITH-CAUTION: #1694, #1695, #1714-#1717 were pushed by another account 22:38Z-23:12Z; re-read a PR's live head before pushing to any PR whose head moved in the last 2 hours; if it moves again, stop and CTO-BLOCKER.
- Fix-first; failing test first; never weaken/skip/delete tests, extend security exceptions or route around a gate; report refusals verbatim.
- Vault-first; never print secrets; never ask for breakglass, typed approval or a token. GitHub REST only.
- Never merge. Green at live head → `CTO-STATUS: published <repo>#<n> <head>`. Idle with all PRs merged/closed → /end-session, 2 briefs, inventory, `CTO-STATUS: stood-down`.

## PUBLISH

Existing PR: `make precommit-repo` then an advancing `git push`. New PR: pathspec commit, then two separate calls `python3 ops/autonomy/l4_local.py authorize-release` and `PR_REMEDIATE=0 make pr`. Carry the lane spec with a `Brief-SHA256:` line.
````
