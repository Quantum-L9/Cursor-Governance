# FIND-SEMGREP — disposition of the counted Semgrep findings (nightly ratchet, 2026-12-10)

Lane: Convergence Day 2026-12-10, brief-kind builder. Source: issue #1131, night
2026-12-10, scanned commit `fc8c0d2340a7`, run
https://github.com/Quantum-L9/l9-ci-core/actions/runs/48508904847 (Semgrep open: 72).
Operator mandate: architecture frozen, behaviour-preserving fixes only. No baseline
was reset or edited.

## Method and evidence limits

- Rules: `l9.baseline.python.broad-except` (canonical `L9-PYTHON-BROAD-EXCEPT`,
  `mode: shadow`, severity INFO) in
  `Quantum-L9/l9-ci-sdk:l9_ci/rulesets/semgrep/python/l9-baseline-security.yml:163-183`,
  and `l9.baseline.python.group-or-other-writable-file-mode`
  (`L9-PYTHON-WRITABLE-FILE-MODE`) in `l9_ci/rulesets/semgrep/python/l9-file-permissions.yml:42`.
  Re-run locally with Semgrep against this branch's base `origin/main@e40d943c`.
- Line numbers below are at `e40d943c` (the except line; Semgrep reports the `try`).
- The code-scanning REST API answers 403 in this session, so the binding of an alert
  id to one line inside a file that holds several flagged sites is **UNKNOWN**. Every
  flagged site in such a file receives the same disposition, so the disposition of each
  alert id is determined regardless; the row lists the file's site set.

## Disposition rule applied

Every broad `except Exception:` in the list is a declared boundary with its contract on
the line (`# noqa: BLE001 - …`) or in the enclosing docstring. Narrowing one to concrete
types would let an exception type the author did not list propagate out of the boundary.
In a PreToolUse gate that turns a deny ("fail closed") into a hook crash, and in a
Stop/SessionStart hook it turns "fail open, never break the session" into a failed hook.
That is the outcome change the brief forbids, so **no broad-except was narrowed**; each is
`intentional-waiver-requested` with its contract cited. The waiver itself is a
cross-repository write (Core's ledger
`Quantum-L9/l9-ci-core:.github/actions/resolve-governance/finding-waivers.yaml`,
`l9.finding-waivers/v1`) and is requested from the CTO, not made here.

## New list — counted Semgrep findings (39)

| Alert | Rule | File | Site(s) at e40d943c | Disposition | Contract / evidence | Commit |
|---|---|---|---|---|---|---|
| #2527, #2595, #2597, #2599, #2600 | BROAD-EXCEPT | `ops/autonomy/coding_agent_binding_gate.py` | 568, 3457, 3477, 3500, 3551, 3563 (6 local; 5 in scan, one site arrived after `fc8c0d2`) | suppressed-inline (58bbff84) | fail-closed grant/role/verified-main/registry probes: `:568` "no grant (fail closed)", `:3457` "a role probe never breaks the hook", `:3470` "A helper fault is None: fail closed", `:3500` "unreadable history: treat as self-registered", `:3551` "no auditor (fail closed)", `:3563` "one unreadable grant file names no auditor" | — |
| #2284, #2324, #2425, #2427 | BROAD-EXCEPT | `ops/autonomy/session_role.py` | 148, 156, 165, 181, 216, 2044 (shared with still-open #595, #600) | suppressed-inline (58bbff84) | `:145` "Never raises", `:162` "Never raises", `:171` role_of "Never raises", `:203` "Never raises; an unreadable probe is not a CTO", `:2044` "an unreadable store is no instruction, never a pass" | — |
| #2531, #2532, #2535 | BROAD-EXCEPT | `ops/hooks/before_mcp_merge_gate.py` | 110, 122, 130 | suppressed-inline (58bbff84) | `:110/:122/:130` "hook must fail closed" → `deny, INTERNAL_EVALUATION_ERROR`; `:33` "fail closed" | — |
| #2285, #2366, #2596 | BROAD-EXCEPT | `ops/autonomy/swarm_role_gate.py` | 239, 609, 650 | suppressed-inline (58bbff84) | `:239/:650` "an unreadable contract admits no launch"; `:609` "an unreadable restriction state refuses the launch" | — |
| #2423, #2606, #2607 | BROAD-EXCEPT | `ops/autonomy/merge_gate.py` | 1742, 1797, 1878 | suppressed-inline (58bbff84) | `:1737-1738` "a command the parser cannot read falls back to the pattern on the whole line" (fail closed to the wider rule); `:1797` "judged by the old patterns" | — |
| #2307, #2308, #2534 | BROAD-EXCEPT | `environment/agents/adapters/claude-code/hooks/memory_writeback.py` | 122, 401, 415, 427, 468, 487, 527, 571 (shared with still-open #601, #606, #607, #617, #624) | suppressed-inline (58bbff84) | Stop hook: `:415/:427/:468/:487/:527` "Stop-hook contract is fail-open"; `:122` "an unloadable switch is off"; `:401/:571` fail-open with stated consequence | — |
| #2637, #2638 | BROAD-EXCEPT | `ops/autonomy/supersede_verify.py` | 85, 178 | suppressed-inline (58bbff84) | `:85` "an unverifiable main verifies nothing"; `:178` "an unreadable registry registers no one" | — |
| #2322, #2594 | BROAD-EXCEPT | `ops/autonomy/merge_policy.py` | 751, 1178 | suppressed-inline (58bbff84) | `:745` "None if unproven" → caller scans the whole file (stricter); `:1178` "the VERDICT_MISSING finding already stands" | — |
| #2424, #2533 | BROAD-EXCEPT | `ops/autonomy/first_publication_gate.py` | 968, 1543, 1806, 1923 (4 local; 2 new + still-open #605 in scan, one site arrived after `fc8c0d2`) | suppressed-inline (58bbff84) | `:968` "an unreadable segment must not hide a push"; `:1543` "an unreadable role is no registration"; `:1806` "a parse fault must not become an allow"; `:1923` "a probe fault selects the unchanged (stricter) path" | — |
| #2426, #2428 | BROAD-EXCEPT | `ops/autonomy/cto_campaign.py` | 1226, 1274 | suppressed-inline (58bbff84) | `:1220` "unreadable verdict read is `unknown`, never `yes`"; `:1274` "an unreadable verdict is reported, never audited" | — |
| #2602 | BROAD-EXCEPT | `ops/secrets/vault_http.py` | 226 | suppressed-inline (58bbff84) | inside the `HTTPError` handler: "evidence is best effort, the status is not" — the refusal with the HTTP status is always emitted | — |
| #2306 | BROAD-EXCEPT | `ops/scripts/emit_claude_readiness.py` | 801 | suppressed-inline (58bbff84) | "unresolved resource is UNKNOWN, not a crash" (L9-UNKNOWN-001); the readiness emitter must still print a report | — |
| #2304 | BROAD-EXCEPT | `ops/memory/control_plane_client.py` | 475 | suppressed-inline (58bbff84) | `:463` docstring "Never raises: a failed flush leaves every record owed" | — |
| #2528 | BROAD-EXCEPT | `ops/autonomy/queue_train.py` | 120 | suppressed-inline (58bbff84) | "unknown is not stalled" — an unreadable probe never ejects a queued PR | — |
| #2530 | BROAD-EXCEPT | `environment/agents/adapters/claude-code/hooks/session_debt_wrap.py` | 96 | suppressed-inline (58bbff84) | `:74-75` "Any failure -- or any fault -- returns None, and the gate runs as usual"; `:96` "any fault means not verified, never a pass" | — |
| #2598 | BROAD-EXCEPT | `environment/agents/adapters/claude-code/hooks/memory_prefetch.py` | 275, 327 (shared with still-open #608) | suppressed-inline (58bbff84) | SessionStart: `:275` "visibility aid, never a SessionStart failure"; `:327` "SessionStart is fail-open" (CANONICAL_LAW §8.9) | — |
| #2529 | BROAD-EXCEPT | `environment/agents/adapters/claude-code/hooks/governance_handoff_writeback.py` | 93 | suppressed-inline (58bbff84) | "fail-closed: an unloadable switch is off" | — |
| #2323 | BROAD-EXCEPT | `docs/campaigns/12-01-26/Cursor-Governance-reaudit-round-2-2026-12-01/replay_current.py` | 261 | suppressed-inline (58bbff84) | `:242` a transcription of `open_pr_after_gate.sh:306-330` (#1322) whose heredoc maps every fault to `error`; a recorded campaign replay artifact, kept faithful to its source | — |
| #2601 | WRITABLE-FILE-MODE | `environment/program-execution/core/program-execution-controller-template/scripts/pec/controller.py` | 5820 (`_restore_refused_run`) | fixed | restores `stat.S_IMODE(captured) & ~stat.S_IWOTH`: the captured mode is kept (0o644, 0o664, 0o755 unchanged) and world-write is never restored. Test `environment/program-execution/scripts/tests/test_pec_mediated_writes.py::test_a_restored_snapshot_keeps_its_mode_but_never_world_write`; PE manifests regenerated | this PR |
| #2636 | dangerous-subprocess-use-tainted-env-args | `docs/progress-reports/12-09-26/first-light-ii/process/emit_rmps.py` | 25 (`subprocess.run(base+extra, …)`) | fixed | `FL_ROOT` is validated once (absolute path to an existing directory, so it cannot begin with `-`) before it reaches the `node` argv; argv form, no shell; unchanged for every valid `FL_ROOT`. A relative `FL_ROOT` exits 1 with a named reason (checked by hand; no test module exists for this progress-report script). The delivery `MANIFEST.json` digest for this file already differed from the tracked copy before this change and is left as delivery evidence | this PR |

## Reconciliation against the 72 counted Semgrep alerts

- New list: 65 entries; 39 are Semgrep (37 BROAD-EXCEPT + #2601 + #2636), all above.
  The other 26 are CodeQL (#404, #503, #504, #626, #627, #2215–#2219) and gitleaks
  (#2222–#2240) — counted, but not Semgrep, and outside this lane.
- Still-open list: 33 Semgrep BROAD-EXCEPT alerts present before 2026-12-10, not in this
  lane's brief: #591, #598 (`environment/agents/adapters/claude-code/memory/post_publish.py`),
  #592, #620 (`ops/memory/cli.py`), #593 (`…/hooks/local_execution_gate_wrap.py`),
  #594, #604 (`ops/scripts/claude_projection.py`), #595, #600 (`ops/autonomy/session_role.py`),
  #597 (`ops/secrets/session_start_secrets.py`), #599 (`conftest.py`),
  #601, #606, #607, #617, #624 (`…/hooks/memory_writeback.py`), #602
  (`ops/scripts/claude_bootstrap_receipt.py`), #603, #622 (`ops/memory/hook_carrier.py`),
  #605 (`ops/autonomy/first_publication_gate.py`), #608 (`…/hooks/memory_prefetch.py`),
  #609 (`environment/agents/adapters/manus/render_infisical_mcp_connector.py`),
  #610, #612, #613, #625 (`ops/autonomy/l4_local.py`), #611 (`…/pec/runtime.py`),
  #614 (`ops/hooks/pr_publish_memory_write.py`), #615 (`ops/scripts/reconcile_claude_l9_skills.py`),
  #616 (`ops/secrets/capability_bind.py`), #618, #623 (`ops/scripts/session_start_runtime_report.py`),
  #621 (`ops/memory/relay.py`). Recorded, not dispositioned here: follow-up lane requested.
- 39 + 33 = 72 = the Semgrep count on the issue.

## Follow-up: FIND-SEMGREP-2 (2026-12-10)

CTO decision: no central waiver. Every `intentional-waiver-requested` row above is now
`suppressed-inline (58bbff84)`. The 33 still-open alerts got the same treatment. Each
site has `# nosemgrep: l9.baseline.python.broad-except -- <reason>` on the line above
its `try:`. That id and placement are proven, with Semgrep 1.188.0, to suppress the
counted rule in the nightly scan. No clause was narrowed. The proof and the line-level
evidence are in [`FIND-SEMGREP-2.md`](FIND-SEMGREP-2.md).

| Alert | Rule | File | Disposition | Commit |
|---|---|---|---|---|
| #591, #598 | BROAD-EXCEPT | `environment/agents/adapters/claude-code/memory/post_publish.py` | suppressed-inline | 58bbff84 |
| #592, #620 | BROAD-EXCEPT | `ops/memory/cli.py` | suppressed-inline | 58bbff84 |
| #593 | BROAD-EXCEPT | `environment/agents/adapters/claude-code/hooks/local_execution_gate_wrap.py` | suppressed-inline | 58bbff84 |
| #594, #604 | BROAD-EXCEPT | `ops/scripts/claude_projection.py` | suppressed-inline | 58bbff84 |
| #595, #600 | BROAD-EXCEPT | `ops/autonomy/session_role.py` | suppressed-inline | 58bbff84 |
| #597 | BROAD-EXCEPT | `ops/secrets/session_start_secrets.py` | suppressed-inline | 58bbff84 |
| #599 | BROAD-EXCEPT | `conftest.py` | suppressed-inline | 58bbff84 |
| #601, #606, #607, #617, #624 | BROAD-EXCEPT | `environment/agents/adapters/claude-code/hooks/memory_writeback.py` | suppressed-inline | 58bbff84 |
| #602 | BROAD-EXCEPT | `ops/scripts/claude_bootstrap_receipt.py` | suppressed-inline | 58bbff84 |
| #603, #622 | BROAD-EXCEPT | `ops/memory/hook_carrier.py` | suppressed-inline | 58bbff84 |
| #605 | BROAD-EXCEPT | `ops/autonomy/first_publication_gate.py` | suppressed-inline | 58bbff84 |
| #608 | BROAD-EXCEPT | `environment/agents/adapters/claude-code/hooks/memory_prefetch.py` | suppressed-inline | 58bbff84 |
| #609 | BROAD-EXCEPT | `environment/agents/adapters/manus/render_infisical_mcp_connector.py` | suppressed-inline | 58bbff84 |
| #610, #612, #613, #625 | BROAD-EXCEPT | `ops/autonomy/l4_local.py` | suppressed-inline | 58bbff84 |
| #611 | BROAD-EXCEPT | `environment/program-execution/core/program-execution-controller-template/scripts/pec/runtime.py` | suppressed-inline (PE manifests regenerated, d7b24b6b) | 58bbff84 |
| #614 | BROAD-EXCEPT | `ops/hooks/pr_publish_memory_write.py` | suppressed-inline | 58bbff84 |
| #615 | BROAD-EXCEPT | `ops/scripts/reconcile_claude_l9_skills.py` | suppressed-inline | 58bbff84 |
| #616 | BROAD-EXCEPT | `ops/secrets/capability_bind.py` | suppressed-inline | 58bbff84 |
| #618, #623 | BROAD-EXCEPT | `ops/scripts/session_start_runtime_report.py` | suppressed-inline | 58bbff84 |
| #621 | BROAD-EXCEPT | `ops/memory/relay.py` | suppressed-inline | 58bbff84 |

## Tests run

- `environment/program-execution/scripts/tests/test_pec_mediated_writes.py` and
  `tests/environment/program-execution/test_pec_generators_2_restore_audit.py`: 63 passed
  before the new test; the new test plus the neighbouring restore test pass.
- PE manifest generators and `validate_manifest.py` / `validate_controller.py`: PASS.
- Local Semgrep with the two rule files: #2601 and #2636 no longer reported.
- No broad-except was changed, so no gate or hook test group changed behaviour.
- Full suite NOT RUN (gate); CI is the full-suite result.
