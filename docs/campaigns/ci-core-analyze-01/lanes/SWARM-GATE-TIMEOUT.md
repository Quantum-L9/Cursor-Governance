# SWARM-GATE-TIMEOUT [M-80] — the swarm role gate decides inside its hook budget (P0)

Builder lane, one PR in Quantum-L9/Cursor-Governance. Issue #1667. Coordinator: CTO session
`session_01X2K62HQm161oxvQHXctmSb` (CTO ASSIGN [M-80], from the operator).

## Defect (#1667, measured on main `b973fb0`)

`swarm_role_gate.read_hold` read a campaign's registry sequentially, once per repository. Each
`gh api` call was bounded only by `cto_claims.GH_TIMEOUT_SECONDS = 60`. A 9-repository campaign
took 8.78 s against the 5 s hook timeout. The host then killed the hook (exit 143) and treated
the kill as a non-blocking error, so `create_session` and a `CTO ASSIGN` `send_message` ran with
no completed gate decision. `main()` also allowed an unparseable or non-object event.

## Spec (CTO brief, binding)

1. The gate fails closed on a timeout or any undeterminable state: it denies with a named
   reason and never allows by default.
2. `read_hold` fits the budget. Reads per repository run in parallel, each with a per-read
   timeout, and/or through a short-TTL cache keyed by campaign plus repository.
3. No weakening: every decision `read_hold` makes today still holds.

## Acceptance tests (`tests/ops/autonomy/test_swarm_role_gate_timeout.py`)

| Criterion | Test |
|---|---|
| a slow read or a timeout yields deny | `test_a_read_past_the_deadline_is_unknown_and_returns_by_the_deadline`, `test_a_slow_read_denies_create_session_and_cto_assign`, `test_one_slow_repository_among_fast_ones_still_denies`, `test_a_reader_that_raises_denies` |
| N campaign repos read in parallel within the budget | `test_nine_repositories_are_read_in_parallel_within_the_budget` (9 × 0.9 s simulated: 8.1 s sequential, measured 0.90 s) |
| no weakening | `test_repository_order_decides_exactly_as_before`; the existing `test_swarm_role_gate_*` suites |
| cache hit skips the network; stale entry refetched | `test_a_cache_hit_skips_the_network`, `test_a_stale_cache_entry_is_refetched`, `test_an_unreadable_state_is_never_cached`, `test_a_cache_entry_from_the_future_or_another_key_is_not_a_hit`, `test_direct_callers_do_not_use_the_cache` |
| malformed event denied | `test_a_malformed_event_is_denied[*]` |
| the hook always decides before the host kills it | `test_gh_rest_bounds_every_call_by_the_deadline`, `test_the_hook_timeout_outlasts_the_gate_deadline[*]`, `test_the_registered_hook_denies_inside_its_timeout_when_gh_hangs` (end to end through `l9_hook_exec.sh --class gate swarm_role_gate_wrap.py` with a `gh` that hangs: a deny in 3.35 s, no `killed` timing) |

Every test except three controls (a raising reader denies, repository order decides, direct
callers use no cache) fails against `origin/main`'s gate. 18 of 21 tests failed there.

## Lane decisions

- **D1 — one deadline for the whole read.** `HOLD_DEADLINE_S = 8.0`. `cto_claims.GhRest` gains
  an optional `deadline`, and each `gh api` call gets only the time left before it. A call that
  would start after the deadline raises. Other callers keep 60 s per call.
- **D2 — parallel reads, sequential judgement.** Every repository a fresh cache entry does not
  answer is read on its own daemon thread. Answers are then judged in the campaign's repository
  order, as before: the first held repository gives `held` and the first unreadable one gives
  `unknown`. A repository with no answer at the deadline is `unknown`
  (`deadline: n of m campaign repositories unread`), which maps to the existing
  `HOLD_UNREADABLE_REASON` deny. A daemon thread never holds the hook process open.
- **D3 — the hook timeout outlasts the deadline.** The `mcp__claude-code-remote__.*` gate is
  registered with `timeout: 15` (was 5) in `settings.template.json` and its projected
  `.claude/settings.json`. Measured live on 2026-12-08: one registry read took 1.4–1.9 s, and 9
  in parallel took 1.5–5.6 s (cold start and proxy variance). So 8 s plus interpreter start-up
  stays well inside 15 s, and 3 s would have denied legitimate launches.
- **D4 — the cache (`hook_read_hold`).** It covers the hook path only (`use_cache=True`);
  direct callers of `read_hold` are unchanged. Location: `~/.l9/cto/hold-cache/<sha256(campaign,
  repo)>.json` (`L9_HOLD_CACHE_DIR` overrides), with TTL `HOLD_CACHE_TTL_S = 30`, aged by wall
  clock. Only a successful read is cached (`absent`, `clear`, `held`); `unknown` is never
  cached. An entry for another key, in another shape, or dated in the future is not a hit.
  Writes are atomic (`os.replace`). A cache that cannot be written only costs the next call a
  read.
- **D5 — malformed event.** Empty, unparseable, `null` or non-object stdin is a deny
  (`MALFORMED_EVENT_REASON`), not an allow.
- **Test isolation.** The new tests pin this checkout's `session_role`, `cto_claims`,
  `cto_campaign` and `swarm_role_gate` for each test, because another test in the same xdist
  worker can import the live governance clone's copies under the same names.

## Cache forgery (auditor-2 AUDIT FAIL at `a2ee1c8e`; CTO ANSWER [M-80], ruling [M-131])

The cache directory sits under `~/.l9`, which a CTO session may write (`role_scope_decision`
allows any `/.l9/` path). A forged `clear` entry would have let a CTO launch past a HOLD.

- **D6 — a cache entry can only make the gate more restrictive (ruling (b), this PR).** Only a
  `held` answer is cached, and a cached `held` short-circuits to deny. `clear` and `absent` are
  never cached, so every allow rests on a live read inside the deadline, and no live read inside
  the deadline is a deny. A forged entry can now only deny a launch. Contract change: the cache no
  longer speeds up a `clear`. Three of the lane's earlier tests pinned the old clear-caching
  contract and fail at this head until auditor-2, who owns the file, updates them:
  `test_a_cache_hit_skips_the_network`, `test_an_unreadable_state_is_never_cached`,
  `test_a_cache_entry_from_the_future_or_another_key_is_not_a_hit`.
- **D7 — the cache is a protected store (ruling (a), stacked child PR).** Defence in depth:
  `coding_agent_binding_gate` refuses every role's tool or shell write, move, delete or link into
  `~/.l9/cto/hold-cache` and `$L9_HOLD_CACHE_DIR`, as GATE-FX D7 protects the assignment store.
  It touches a file outside this PR's footprint, so it ships as a stacked child PR (ADR-0052)
  that merges after this one.
