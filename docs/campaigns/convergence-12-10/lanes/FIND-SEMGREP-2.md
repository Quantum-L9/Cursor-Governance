# FIND-SEMGREP-2 — inline suppression of the counted broad-except findings (2026-12-10)

Lane: Convergence Day 2026-12-10, brief-kind builder, follow-up to FIND-SEMGREP (#1852).
Source: issue #1131, night 2026-12-10, scanned commit `fc8c0d2340a7`, 72 counted Semgrep
alerts: 70 `L9-PYTHON-BROAD-EXCEPT` plus #2601 and #2636, both fixed in #1852.
CTO decision: reuse the repository's in-code convention, not a central waiver.
Operator mandate: architecture frozen, no new features. No baseline, central waiver
ledger or gate behaviour was changed.

Branch base: `origin/main@407f31ff`. Suppression commit:
`58bbff848b7deed1b95265a9f56a58dbba182693` (72 insertions, 0 deletions, comment lines
only). The regenerated PE manifests are in `d7b24b6b8e4ac8ac155a6bb2beba0a48f278d875`.

## 1. Which id and placement suppress the counted rule (proof)

**Rule.** `l9.baseline.python.broad-except`, canonical id `L9-PYTHON-BROAD-EXCEPT`
(`metadata.l9.canonical_rule_id`), `mode: shadow`, severity INFO. Defined in
`Quantum-L9/l9-ci-sdk@5c17d038:l9_ci/rulesets/semgrep/python/l9-baseline-security.yml:163-183`.
It has two patterns, `try: … except: …` and `try: … except Exception: …`, so a finding
**starts at the `try:` line**. Copied verbatim for the runs below.

**Version.** Semgrep `1.188.0`, the default of
`Quantum-L9/l9-ci-core@5e0bc0fe:.github/workflows/central-semgrep.yml:48`, installed
from PyPI into an isolated venv.

**Probe** (four functions, each with one broad except):

| Placement and id | nosem honoured | `--disable-nosem` |
|---|---|---|
| `# nosemgrep: l9.baseline.python.broad-except` on the line above `try:` | suppressed | reported |
| same id, on the line above `except Exception:` | reported | reported |
| `# nosemgrep: L9-PYTHON-BROAD-EXCEPT` (canonical id) above `try:` | reported | reported |
| no comment | reported | reported |
| rule id above `try:` with a trailing `-- <reason>` | suppressed | reported |

The brief's wording "directly above the except clause" does not suppress: the finding is
anchored at `try:`. The convention the brief cites
(`environment/agents/adapters/claude-code/hooks/memory_prefetch.py:107`, at base)
puts the comment above `try:`, and that is the placement used here.

**Does the counted nightly scan honour inline nosem?** Core's *required* central run
passes `--disable-nosem`
(`l9-ci-sdk@5c17d038:l9_ci/commands/semgrep.py:383-399`; scope evidence `"nosem":
"disabled"`, `l9_ci/rulesets/semgrep/scope.py:140`). Whether the nightly run is a
required run cannot be read directly: the run API for `l9-ci-core` answers 403 in this
session. It was established empirically instead. The broad-except rule ran at
`fc8c0d2340a7` (the scanned commit, via `git archive`) in both modes:

| Mode | Results | Files | Matches issue #1131 per file? |
|---|---|---|---|
| nosem honoured | **70** | **34** | **yes, exactly** (`diff` of per-file counts empty) |
| `--disable-nosem` | 103 | 52 | no |

The 33 extra results under `--disable-nosem` are exactly the sites that already carried
the inline comment (for example `root_file_advisory.py`, `compose_pr_body.py` and
`local_execution_gate.py`). None of them is counted on the issue. **So the counted
nightly scan honours `# nosemgrep: l9.baseline.python.broad-except` above `try:`.** If
Core ever switches that scan to a required run with `--disable-nosem`, these comments
stop counting and a central waiver becomes the only route. That would be Core's change,
recorded here as a residual risk.

**After this change** (Semgrep 1.188.0, same rule, nosem honoured), over every tracked
`*.py` at this branch's head: **0** results. With `--disable-nosem`, the 34 changed
files give 75 results: the 72 sites below plus 3 that were already suppressed
(`memory_prefetch.py:108`, `:141`; `emit_claude_readiness.py:934`).

## 2. Disposition rule

Every site is a declared boundary. Its contract is on the except line (`# noqa: BLE001 -
…`), in the enclosing docstring, or in a comment in the handler. **No clause was
narrowed.** The brief allows narrowing only where the prior outcome is provably
unchanged. In every one of these boundaries an exception type outside the listed set
would escape the boundary. A gate's deny would become a hook crash, and a fail-open
hook would fail the session. Three sites (`render_infisical_mcp_connector.py:37`,
`pec/runtime.py:66`, `claude_bootstrap_receipt.py:457`) clean up and re-raise, so they
swallow nothing, and narrowing would skip the cleanup for an unlisted type. So all 72
sites are `suppressed-inline`. Each comment gives a short reason. The contract it cites
is in the table at the except line named there. No narrowed clause means no new
failure-path test is required. The nearest test groups were run unchanged (section 4).

## 3. One row per finding (line numbers at this branch's head)

Alert-to-line binding inside a file with several flagged sites is **UNKNOWN**: the
code-scanning REST API answers 403 in this session. Every flagged site in such a file
gets the same disposition, so each alert's disposition is determined. "New" = the 37
from FIND-SEMGREP; "old" = the 33 still-open; "post-scan" = arrived after `fc8c0d2`.

| Alerts | File | `try:` → `except` line | Reason on the comment | Disposition |
|---|---|---|---|---|
| #599 (old) | `conftest.py` | 204 → 206 | no module, nothing to guard | suppressed-inline |
| #2323 (new) | `docs/campaigns/12-01-26/Cursor-Governance-reaudit-round-2-2026-12-01/replay_current.py` | 245 → 262 | faithful #1322 transcription | suppressed-inline |
| #2529 (new) | `environment/agents/adapters/claude-code/hooks/governance_handoff_writeback.py` | 88 → 94 | unloadable switch is off | suppressed-inline |
| #593 (old) | `environment/agents/adapters/claude-code/hooks/local_execution_gate_wrap.py` | 53 → 59 | resolver fault: no gate path (returns `None`; caller falls back as on a missing resolver) | suppressed-inline |
| #2598 (new), #608 (old) | `environment/agents/adapters/claude-code/hooks/memory_prefetch.py` | 269 → 276; 326 → 329 | SessionStart fail-open | suppressed-inline |
| #2307, #2308, #2534 (new); #601, #606, #607, #617, #624 (old) | `environment/agents/adapters/claude-code/hooks/memory_writeback.py` | 117 → 123 (unloadable switch is off); 401 → 403, 416 → 418, 429 → 431, 471 → 473, 490 → 493, 531 → 534, 577 → 579 (Stop hook fail-open) | as listed | suppressed-inline |
| #2530 (new) | `environment/agents/adapters/claude-code/hooks/session_debt_wrap.py` | 79 → 97 | fault is not verified | suppressed-inline |
| #591, #598 (old) | `environment/agents/adapters/claude-code/memory/post_publish.py` | 142 → 144; 179 → 181 | role probe never breaks a hook; rescan fault keeps the roots | suppressed-inline |
| #609 (old) | `environment/agents/adapters/manus/render_infisical_mcp_connector.py` | 37 → 42 | cleanup, then re-raise | suppressed-inline |
| #611 (old) | `environment/program-execution/core/program-execution-controller-template/scripts/pec/runtime.py` | 66 → 68 | close, then re-raise | suppressed-inline (PE manifests regenerated) |
| #2527, #2595, #2597, #2599, #2600 (new) + 1 post-scan | `ops/autonomy/coding_agent_binding_gate.py` | 565 → 569; 3457 → 3459; 3478 → 3480; 3497 → 3504; 3549 → 3556; 3566 → 3569 | no grant (fail closed); role probe never breaks a hook; unverifiable main grants nothing; unreadable: self-registered; no auditor (fail closed); unreadable grant names no one | suppressed-inline |
| #2426, #2428 (new) | `ops/autonomy/cto_campaign.py` | 1223 → 1227; 1272 → 1276 | unreadable verdict is unknown; unreadable verdict is reported | suppressed-inline |
| #2424, #2533 (new), #605 (old) + 1 post-scan | `ops/autonomy/first_publication_gate.py` | 967 → 969; 1543 → 1545; 1807 → 1809; 1923 → 1927 | unreadable segment keeps push; unreadable role: no registration; parse fault is never an allow; probe fault: stricter path | suppressed-inline |
| #610, #612, #613, #625 (old) | `ops/autonomy/l4_local.py` | 1792 → 1794; 1797 → 1799; 1802 → 1804; 1807 → 1821 | breakglass trail is best-effort (docstring: "a trail that cannot be written must not turn an authorized push into a denied one") | suppressed-inline |
| #2423, #2606, #2607 (new) | `ops/autonomy/merge_gate.py` | 1741 → 1743; 1795 → 1799; 1879 → 1881 | unreadable: wider old rule; unreadable: old patterns judge; unreadable: wider old rule | suppressed-inline |
| #2322, #2594 (new) | `ops/autonomy/merge_policy.py` | 750 → 752; 1178 → 1180 | unproven: scan whole file; VERDICT_MISSING stands | suppressed-inline |
| #2528 (new) | `ops/autonomy/queue_train.py` | 116 → 121 | unknown is not stalled | suppressed-inline |
| #2284, #2324, #2425, #2427 (new); #595, #600 (old) | `ops/autonomy/session_role.py` | 147 → 149; 156 → 158; 166 → 168; 177 → 185; 211 → 221 (role probe never raises); 2026 → 2050 (unreadable store: no instruction) | as listed | suppressed-inline |
| #2637, #2638 (new) | `ops/autonomy/supersede_verify.py` | 67 → 86; 178 → 180 | unverifiable main: nothing; unreadable registry: no one | suppressed-inline |
| #2285, #2366, #2596 (new) | `ops/autonomy/swarm_role_gate.py` | 235 → 240; 605 → 611; 644 → 653 | unreadable: no launch; unreadable state refuses; unreadable: no launch | suppressed-inline |
| #2531, #2532, #2535 (new) | `ops/hooks/before_mcp_merge_gate.py` | 109 → 111; 117 → 124; 131 → 133 | fail closed: deny (`INTERNAL_EVALUATION_ERROR`) | suppressed-inline |
| #614 (old) | `ops/hooks/pr_publish_memory_write.py` | 212 → 218 | never blocks a publish | suppressed-inline |
| #592, #620 (old) | `ops/memory/cli.py` | 355 → 369; 407 → 420 | debug log never changes status | suppressed-inline |
| #2304 (new) | `ops/memory/control_plane_client.py` | 468 → 476 | flush never raises | suppressed-inline |
| #603, #622 (old) | `ops/memory/hook_carrier.py` | 81 → 83; 86 → 88 | unloadable binder binds nothing; failed bind is unbound | suppressed-inline |
| #621 (old) | `ops/memory/relay.py` | 377 → 379 | ack stands; obligation visible | suppressed-inline |
| #602 (old) | `ops/scripts/claude_bootstrap_receipt.py` | 457 → 462 | cleanup, then re-raise | suppressed-inline |
| #594, #604 (old) | `ops/scripts/claude_projection.py` | 626 → 628; 631 → 633 | probe fault: not probed (docstring: returns `(is_tracked, probe_succeeded)`) | suppressed-inline |
| #2306 (new) | `ops/scripts/emit_claude_readiness.py` | 797 → 802 | unresolved is UNKNOWN | suppressed-inline |
| #615 (old) | `ops/scripts/reconcile_claude_l9_skills.py` | 146 → 148 | unknown: destroy nothing (docstring: "An unanswerable question takes the branch that destroys nothing") | suppressed-inline |
| #618, #623 (old) | `ops/scripts/session_start_runtime_report.py` | 610 → 612; 673 → 675 | reporter never fails | suppressed-inline |
| #616 (old) | `ops/secrets/capability_bind.py` | 143 → 173 | listing fault: use mirror (docstring: "Failure caches an empty set and uses the mirror") | suppressed-inline |
| #597 (old) | `ops/secrets/session_start_secrets.py` | 159 → 167 | carrier probe never fails | suppressed-inline |
| #2602 (new) | `ops/secrets/vault_http.py` | 225 → 227 | evidence best effort | suppressed-inline |

Totals: 37 new + 33 old = 70 alerts (34 files); plus 2 post-scan sites = **72 sites**, all
suppressed inline; 0 narrowed; 0 non-broad-except findings in this set.

## 4. Tests run

Changed production files (34). Their nearest test modules were run at the
suppression commit, unchanged: **1214 passed, 78 subtests passed** (207.9 s).

- `environment/agents/adapters/claude-code/tests/`: `test_governance_handoff_writeback.py`,
  `test_hook_exec_failclosed.py` (local_execution_gate_wrap, session_debt_wrap,
  swarm_role_gate wrappers), `test_memory_prefetch_guard.py`, `test_memory_relay_gate.py`,
  `test_memory_writeback_announcement.py`, `test_memory_writeback_multi_repo.py`,
  `test_post_publish_stop_state_machine.py`, `test_install_receipt.py`,
  `test_claude_preservation_contract.py`.
- `environment/agents/adapters/manus/tests/test_render_infisical_mcp_connector.py`.
- `environment/program-execution/core/program-execution-controller-template/scripts/tests/test_persistence_convergence.py` (pec/runtime).
- `tests/ops/autonomy/`: `test_coding_agent_binding_gate.py`, `test_cto_campaign.py`,
  `test_auditor_contribution_publication.py` (first_publication_gate), `test_l4_local.py`,
  `test_merge_gate.py`, `test_merge_policy.py`, `test_queue_train.py`,
  `test_session_role.py`, `test_session_debt.py`, `test_supersede_verify.py`,
  `test_swarm_role_gate_launch.py`, `test_swarm_role_gate_hold.py`,
  `test_d02p_parity.py` (before_mcp_merge_gate).
- `tests/ops/hooks/test_pr_publish_memory_write.py`; `tests/ops/memory/`:
  `test_control_plane_client.py`, `test_cli.py`, `test_relay_continuation_supersession.py`;
  `ops/secrets/test_session_start_secrets.py` (also covers hook_carrier);
  `tests/ops/scripts/test_claude_bootstrap_receipt_revision.py`,
  `ops/scripts/tests/test_claude_projection.py`, `tests/ops/scripts/test_emit_claude_readiness.py`,
  `ops/scripts/tests/test_session_start_runtime_report.py`;
  `tests/ops/secrets/test_capability_bind.py`, `tests/ops/secrets/test_vault_access.py`.
- No test module exists for `conftest.py` (it is the pytest root fixture file, exercised
  by every run above), `replay_current.py` (a recorded campaign artifact) or
  `reconcile_claude_l9_skills.py` beyond `test_claude_preservation_contract.py`.
- `ruff check` / `ruff format --check` on the 33 non-`docs/` files: PASS; no added line
  exceeds 100 columns.
- PE: `environment/program-execution/scripts/validate_manifest.py` PASS;
  `validate_controller.py --mode template` PASS after regenerating the manifests with the
  generators `ops/scripts/run_pr_gate.sh:681-705` uses.
- Full suite NOT RUN (gate); CI is the full-suite result.
