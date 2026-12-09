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
