# HOSTED: a hosted Claude Code session uses the learned defense pack

Campaign ADOPT-12-27, item C4 of the CI and intelligence audits, Cursor-Governance
side. Hosted Claude Code only.

## Spec (from the lane brief)

- A table from a fresh hosted session, with the command and output behind each
  row: installed LSP version, SDK evaluator revision, Semgrep available or not,
  active pack and channel, telemetry policy, what was evaluated and what was
  not, and delivery health.
- Each row says satisfied, broken or unknown. Analysis that did not run is never
  reported as clean.
- What happens to telemetry that was not delivered when a hosted session ends is
  shown by a test, and a loss is counted and visible instead of silent.
- Each broken row on the Cursor-Governance side has a failing test and its
  repair in this lane's one pull request.
- Name what an ordinary session has to be told by hand today to use the
  capability; the goal is nothing.

## Evidence

One hosted session, started 2026-12-29T18:31Z on `main` at `3784bb9`. Nothing was
installed or configured by hand before the commands ran. `R` is
`~/.local/share/l9-ci-parity`, `B` the `bin` of the installed LSP's tool
environment, `S` is `~/.local/state/l9/debt-lsp`.

| Row | Command | Output | Status at `3784bb9` |
|---|---|---|---|
| LSP version | `B/l9-debt-lsp-check --version`; `jq` on `R/state.json` | `1.5.0`, revision `5dcf6856…`, equal to `ops/config/ci-debt-lsp-binding.json` | satisfied |
| SDK evaluator | `direct_url.json` of `l9_ci` in the LSP's environment | `v2.6.0`, commit `156bacba6e52…` | satisfied |
| Semgrep | `which semgrep`; `semgrep --version` | `~/.local/bin/semgrep`, `1.186.0` (the pin) | satisfied |
| Active pack | `B/l9-debt-lsp-contracts --state-root S active-pack`; `R/defense-pack.json` | `pack_79bd41aba5ad…`, `defense-v0.1.0-exp.1`, channel `experimental` | satisfied |
| Telemetry policy | `telemetry-health`; `S/telemetry/telemetry-policy.json` | `organization_controlled`, `organization_required`, the organization's endpoint; bearer `bound source=infisical` | satisfied |
| Evaluated: a file with a finding | `l9-debt-lsp-check` on a broad `except`, isolated state root | `L9-PYTHON-BROAD-EXCEPT`, `analysis_status: complete`, attributed to the active pack; `run.py --file` relays it | satisfied |
| Evaluated: no Semgrep on PATH | the same with `PATH=/usr/bin:/bin` | `l9.analysis.incomplete`, "it was not evaluated as clean" | satisfied |
| Not evaluated: the check timed out or crashed | `ci_parity_posttool.py` | nothing was said | **broken**, repaired here |
| Not evaluated: file written by absolute path into a task worktree | a Bash heredoc into `~/.l9/gov-worktrees/…` from the session's cwd | no check, nothing said | **broken**, repaired here |
| Not evaluated: file written and committed by one command | `ci_parity_posttool.py` | nothing was said | **broken**: now named as not analyzed. Analyzing it needs a change in `run.py`, outside this lane |
| Not evaluated: LSP not installed yet | `run.py` records a `skip` it does not print | nothing was said at the edit | **broken**, repaired in the hook |
| Delivery health at session start | `telemetry-health`; `R/lsp-telemetry.json` | `healthy`, 0 queued, 0 dead letters, `last_delivery_status: null` | satisfied |
| Delivery of this session's own findings | the same, after the lane's edits | no finding was shown, so nothing was sent | unknown |
| Events unsent when the session ends | `session_end_close.py`; `lsp_telemetry.due` | SessionEnd neither sent nor counted; an event within 120 s of the last attempt waited for another edit; the only warning was printed at the next start of a container that no longer exists | **broken**, repaired here |

The active pack was compiled with SDK 2.5.0 and Semgrep 1.188.0; this session runs
2.6.0 and 1.186.0. The LSP accepted the pack and reported the analysis complete.

These rows are one session. They show that a hosted session can use the pack, not
how many do, and nothing here measures whether the pack changes an outcome.

## After the repair

| Case | Behaviour | Test |
|---|---|---|
| Event spooled behind the two-minute throttle | the worker looks again and sends it | `test_an_event_spooled_right_after_an_attempt_is_still_sent` |
| Session ends with events queued | every batch is sent beside the memory close | `test_the_end_of_a_session_sends_every_batch`, `test_a_session_end_sends_the_queued_events_beside_the_close` |
| They cannot be sent | the count and status are kept in the session's l9-state record (`holds`), and withdrawn if they go out later | `test_what_the_end_could_not_send_is_counted_outside_the_container` |
| The ingress refuses them | counted as refused and lost | `test_events_the_ingress_refused_are_counted_as_lost` |
| The count cannot be read | "unknown number", never zero | `test_an_unreadable_count_is_unknown_never_zero` |
| Edit check timed out or crashed | the files are named as not analyzed | `test_a_check_that_did_not_run_names_the_files` |

End to end with the real LSP and the real SessionEnd hook, in an isolated home
whose endpoint is a closed local port:
`CI Debt telemetry: 1 event(s) undelivered (retryable_failure:ConnectError); lost if this container is discarded`,
and the event stayed in the spool.

Still uncounted: a container killed without a SessionEnd within two minutes of its
last edit, before the worker looked again, or while State is unreachable. Whether
the host always sends SessionEnd before it reclaims a container is unknown.

## What a session has to be told by hand

Nothing to install, activate, configure or send. One habit remains: write and
commit in separate commands, because a file committed by the command that wrote it
is not analyzed. The session is now told when that happens.

## Test event sent to production by this lane

At 2026-12-29T18:35:14Z a probe of this lane was delivered to the production
ingress (201), against the lane's boundary: `run.py` was run with
`L9_DEBT_LSP_STATE_ROOT` naming a copy of the state root, which starts the ordinary
pack refresh, and that re-applied the organization policy to the copy. It carried a
`diagnostic_shown` for finding
`fn_semgrep_d7f564cc24143cf047a3b69450b2b5cffbd1feac5dc555768550482874af95d4`. It
cannot be recalled; a reading of that night should exclude that finding id.
