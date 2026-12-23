# SESSION_START_SPEC — Claude Code governance bootstrap

**Status:** authoritative contract for `session_start_claude_governance.sh`
**Profile SSOT:** `ops/autonomy/surface_profile.yaml`
**Install:** `ops/scripts/reconcile_claude_settings.py` copies this script into
`<repo>/.claude/hooks/` as a **committed file** (Mobile/Web survival). The
registration in `settings.template.json` dispatches through
`l9_hook_exec.sh` in `$HOME/.cursor-governance` and **falls back to that
committed copy** when the launcher is absent — which is the same condition as
governance being absent — so the `governance SSOT: NOT FOUND` line below can
actually reach a session whose environment was never provisioned. Before the
fallback the registration exited 0 silently on that path and the committed
copy was written, drift-checked and never executed. It is the only consumer
hook copy: a fail-open copy of the merge gate wrapper was projected beside it
and retired (gates dispatch only through the launcher, INV-1).

## Hard constraints

1. **Fail-open** — always exit 0; never block a session. Fail-open is not the
   same as fail-safe: a hook that runs past its budget still delivers the
   context it had accumulated, flagged `PARTIAL`. Every multi-second
   sub-operation sizes itself from what is LEFT of the registration's
   `timeout` (`_l9_budget_left`, via `_l9_bounded`), never from a constant of
   its own, and declines outright — with a named `DEFERRED` line, or
   `TIMED OUT` when its ceiling expires — when too little remains. The Claude
   Code hooks contract states that a `command` hook which reaches its
   `timeout` is cancelled **and its output discarded**, so a sub-engine that
   overruns does not degrade the context, it deletes it: a hosted container
   recorded `29620` ms against the 30000 ms ceiling with the readiness emitter
   (90 s internal probe timeout) and the projection engine (600 s plugin
   fallback) running unbounded after the repair had spent its clamp. The
   child's clamps are measured one second inside the parent's deadline
   (budget − reserve − grace, one `_L9_GRACE` read by both ends), so an
   engine that expires is named by the child rather than torn down with it.
   **One exception, by design:** the bootstrap installer is not killed at its
   clamp. It runs detached and completes after the hook returns (see the
   bootstrap receipt section below), because a kill left the receipt
   `interrupted` and could land mid venv install.

1a. **Delivery MUST NOT depend on a signal handler.** This was specified as a
    trap armed on `TERM`/`INT`/`EXIT`, and it failed twice in production
    (`duration_ms 30008, exit_code 1, aborted true`; then `durationMs 30014,
    timedOut true`) with the session receiving NO governance context at all —
    not a smaller blob, none. The trap was armed and correct both times. Bash
    dispatches a trap only BETWEEN commands, so a signal arriving while the
    hook is blocked in a FOREGROUND child (a bounded probe, the installer
    repair) is queued behind that child and never gets a turn; the harness
    records the cancellation ~14 ms later and reads nothing. The trap survives
    only as the backstop for the degraded inline path.

    Delivery instead rests on two properties that hold however anything dies:

    - **Durable-on-write.** Every context line is appended to `$_L9_CTX_FILE`
      by `say` the instant it is produced, so no death of any kind — `TERM`,
      `KILL`, a wedged grandchild — can erase what was accumulated. Nothing is
      assembled at the end by a process that may not reach the end.
    - **The emitter is the parent.** The work runs as a child; the shell that
      emits is its parent, so the shell that must speak is never the shell that
      can run long. It emits by NORMAL EXIT strictly inside the registration
      `timeout` (budget − reserve, then `+2s` before `KILL`), and a hook that
      exits normally is read where a cancelled one is not. The parent arms its
      own `TERM`/`INT` trap BEFORE forking, so a group-kill aimed at the child
      cannot take the parent's default-action death with it.

    The child MUST be backgrounded and awaited (`cmd & wait $!`), never run
    under `timeout`. `wait` is interruptible, so the parent stays responsive;
    `timeout` both blocks the parent and puts its child in a NEW process group
    (observed: parent pgid 4256, child subtree 4260), which hides the real work
    from any group-kill and leaves the parent waiting out the full deadline.
    The deadline is enforced by a watchdog subshell instead, which needs no
    external binary.

    Two further properties are load-bearing, and each was found by a test
    rather than by reasoning:

    - **Tear down the child's process GROUP, not the child.** Emitting and
      exiting does not end the hook's obligation: a surviving grandchild
      inherits the hook's stdout/stderr and holds those pipes open, so a reader
      waiting for EOF blocks for as long as the orphan lives (measured: a
      reader blocked the full 8 s after the parent had already exited — the
      original hang wearing a different hat). The child is therefore launched
      under `set -m` so it leads its own group, the deadline signals `-$pid`,
      and the child also gets its own stderr sink instead of inheriting the
      hook's.
    - **Completion is declared, never inferred from exit status.** Once the
      deadline tears down the group, the child's own `TERM` trap runs and it
      exits 0 exactly like a clean finish, so `rc` reports a truncated run as
      complete. The child instead appends `__L9_SESSIONSTART_COMPLETE__` to the
      context file as the last thing it does on every completion path; the
      parent strips the marker and declares `PARTIAL` when it is absent.
1b. **Claude Code runtime only.** Surface identity comes from the canonical
    detector (`ops/scripts/lib/surface_detect.sh`, ADR-0029) — never from a
    private marker list in this hook. Any surface other than `claude-code` /
    `claude-code-remote` emits empty `additionalContext` and returns. Cursor
    loads projected `.claude/settings.json` in this repo; scoring a Cursor
    session with cloud account-field drift or broker probes is forbidden.
    When the detector itself is unavailable the surface is unknown and no
    surface-specific context is injected; because the detector ships with
    governance, that state is also an unprovisioned environment, and the hook
    then emits only the surface-neutral `governance SSOT: NOT FOUND` lines
    (no banner, no doctrine, no identity). A governance tree that is present
    but carries no detector is a foreign or partial tree and stays silent.
2. Resolve governance only at `$HOME/.cursor-governance` (ignore other `L9_GOVERNANCE_DIR`).
3. Emit Claude SessionStart JSON envelope with `additionalContext`.
4. **Mobile-safe** — committed consumer copy must not require `~/.cursor`.
5. **No new brains** under `environment/agents/adapters/claude-code/` — call `ops/autonomy/*` only.
   SessionStart never probes `environment/program-execution/`: Program Execution is registered (`make campaign`) but never ambient (CANONICAL_LAW `PROGRAM_EXECUTION_REGISTERED_STAGE_V1`).
6. Reconcile (`reconcile_claude_settings`) runs inside the bootstrap installer
   (`install.sh`), which SessionStart invokes on every surface; a reconcile failure
   degrades the bootstrap receipt but never blocks the SessionStart envelope.

## Must emit when governance found

1. Governance rev (branch@sha) — on `CLAUDE_CODE_REMOTE=true` the launcher
   (`l9_hook_exec.sh`) is the **sole** refresh owner and refreshes the
   ephemeral clone from trusted `origin/main` only (no `L9_GOVERNANCE_BRANCH`
   selector). This hook never independently `git fetch` / `checkout -f`.
   On local/Desktop the checkout is **never reset** — report revision +
   drift against origin/main only.
2. Authority order: `Quantum-L9/.github` org global semantics and org policy above `CANONICAL_LAW.md`, then the Autonomy Surface Profile, `AGENTS.md`, skills (`rules/01-authority-chain.mdc` rung 0)
3. Verbatim Profile `session_start_block` via `ops/autonomy/profile_loader.py` (stdlib-only extract; no PyYAML required on SessionStart path)
4. Read-only autonomy `bootstrap.py` context when available
5. Skill-router readiness hint (`ops/generated/skill-registry.json`)
6. **L9 Claude environment status block** projected from the
   `~/.l9/claude/bootstrap-state.json` this ceremony generated (schema
   `l9.claude-bootstrap.v1`, written by `install.sh`, read back bound to the
   ceremony id — see below): surface, execution (anthropic-cloud / local), governance
   rev, bootstrap, settings, capability broker, memory, skills, rules. An
   absent receipt is stated as such ("run `make claude-install` once"), never
   invented.

(Dependency provisioning is NOT one of these — see below.)

## Dependency provisioning is a sibling hook, not a subroutine

`hooks/session_deps_cloud.sh` (fingerprint-cached toolchain PER REPOSITORY +
pre-commit warm) carries its **own** SessionStart registration in
`settings.template.json`, with its own `timeout`. It used to be invoked from
inside this hook, which is why this hook could not finish: deps blocks for its
own budget while pip resolves a consumer workspace, so most of a 30 s window was
spent before the reporting this hook exists for had begun. SessionStart hooks
run **concurrently**, so a separate registration costs this hook nothing.

Consequences of that split, both load-bearing:

- This hook emits no `session deps:` line. Read the deps hook's own stdout.
- The detached worker runs under `setsid`, in its own process session, so it
  outlives the hook rather than being reaped with the hook's process group when
  the harness times it out. Its "continues in background" message was true only
  when it was not needed. Where `setsid` is unavailable the message says so
  instead of promising survival.
- The synchronous side waits on a `.done` file, not on `kill -0 $!`: the worker
  is no longer a child of the waiter.

## Sibling ordering is not available; the launcher refreshes first

SessionStart hooks still run concurrently and the platform still offers no
ordering. The race that used to skip tip-only files (`bootstrap_capability_preflight.sh
hook file absent` before this hook's refresh landed) is closed in the
launcher: `l9_hook_exec.sh` flock-refreshes the ephemeral clone **before**
resolving `HOOK_PATH`. This hook never runs a second fetch/reset brain: if
the launcher did not establish the tree (untrusted origin, lock miss, fetch
failure, or no bound attempt), SessionStart records that outcome and
continues. Fail-open; SessionStart still exits 0.

The launcher still records every skip in `~/.l9/claude/hook-skips.log`; this
hook reads the entries stamped at or after its own start and emits them as
`hook skips this SessionStart`. Recombining the siblings to force an order
is still not the fix (see the dependency section below).

## Readiness receipt: reuse when fresh, rebuild otherwise

`ops/scripts/emit_claude_readiness.py --read --reuse-fresh` hands back the
on-disk `~/.l9/claude/readiness-receipt.json` when it is inside its own
`ttl_seconds`, describes this workspace, and carries the governance SHA
currently checked out; any other state rebuilds. Measured on a hosted
container the rebuild is ~6 s of a ~9 s hook — 5.3 s of it the memory
diagnostics probe — re-run on every startup, resume and compaction while the
sibling `memory_prefetch.py` was crossing the same control plane for the
session's real hydration. The block prints `receipt_source=reused|rebuilt`
beside `receipt_freshness`, and `make claude-readiness` always rebuilds.

## Bootstrap receipt: generated every ceremony, read back bound

Every SessionStart ceremony **generates** its bootstrap receipt: it runs
`install.sh` with `L9_BOOTSTRAP_ID=<ceremony id>`, and the installer stamps that
id into `~/.l9/claude/bootstrap-state.json` (`bootstrap_id`). The environment
block then reads **that very receipt** with
`claude_bootstrap_receipt.py --bootstrap-id <ceremony id>`; a receipt carrying any
other id — or none — reads as `unknown` ("not generated by this bootstrap"),
never as the verdict of this session.

The installer runs in the projection slot and **is** the ceremony's projection
(it runs the same engine); the standalone `claude_projection.py` step runs only
when no installer is present. Generation is clamped to the remaining budget
minus `L9_BOOTSTRAP_REPORT_FLOOR` (6 s) kept for the must-emit lines, and is
**not started**, with a named remediation, when less than
`L9_BOOTSTRAP_GENERATE_MIN` (15 s) is left.

When the clamp expires the installer is **not killed** (2026-09-25). It runs
under `setsid` in its own session, with no fd on the hook's pipes, outside the
process group the hook deadline tears down. The hook stops waiting, prints
`installer still running after <n>s (hook budget <b>s) — NOT killed` with the
log tail, and the installer finishes on its own and writes its full receipt.
A kill here used to leave capabilities and memory `UNKNOWN` until someone ran
`make claude-install`, and could land mid venv install.

Because the installer can now outlive the hook (and overlap the first agent
turns) it is serialized, and its receipt is renamed into place, never written
in place:

- **One installer at a time.** `flock -n` on `~/.l9/claude/bootstrap.lock`.
  SessionStart fires again on resume, clear and compact; a ceremony that finds
  an installer still running prints `NOT GENERATED — an installer from an
  earlier ceremony is still running` and starts none. The log is opened inside
  the lock, so a refused ceremony never truncates the running one's log.
- **Against the workspace's other automated writers** (rules/49): the
  installer holds the repo-write lock, label `bootstrap-installer`, so
  `make pr` waits for it rather than blaming a pre-commit hook for its writes.
  If `make pr` already holds the lock past `L9_BOOTSTRAP_REPO_LOCK_WAIT_S`
  (20 s) the installer is skipped, fail-soft, and the hook names the holder.
- **Detection by feature**, not name: detaching requires `setsid --wait` and
  util-linux `flock`; busybox and macOS take the bounded fallback below.

The venv the installer syncs has its own lock, separate from these:
`ops/scripts/ensure_uv_environment.sh` holds `.l9/uv-environment.lock`
exclusively for a whole install, in its own session, and leaves
`.l9/uv-environment.installing` behind only for an install that died or failed
verification. Every reader waits on it (`ops/memory/venv_ready.py` for the
memory client and binding, `ops/scripts/lib/venv_ready.sh` for the MCP server
and python hooks; `L9_VENV_READY_WAIT_S`, 15 s). A gate ignores that variable
and waits only as long as its registered timeout allows (`l9_hook_exec.sh`,
`GATE_VENV_WAIT_S`), then blocks and asks for a retry. `L9_UV_ENV_LOCK_WAIT_S`
(600 s) bounds a writer waiting on another.

Settings, and with them `L9_SESSION_START_BUDGET`, are read once before any
hook runs, including this ceremony's governance refresh. When the budget loaded
differs from the one the refreshed `settings.template.json` registers, the hook
prints `SessionStart budget: <b>s loaded at session start; governance <rev>
registers <n>s …`, so a clamp from a stale container cache is named rather than
mistaken for a slow stage.

Without `setsid` (or with `L9_BOOTSTRAP_DETACH=0`) the bounded fallback
applies: when the clamp expires, `timeout` TERMs the installer's process group
(rc 124). That is an **interruption**, not a failure: the hook prints `installer TIMED
OUT after <n>s (hook budget)` with the log tail (the stage reached), and
`install.sh` traps the signal and writes `state: interrupted` with
`interrupted_by` and `elapsed_seconds`. Components whose stage finished keep
their verdicts; only the rest read `UNKNOWN` ("interrupted by SIGTERM at stage
…"). The reader classifies an interrupted receipt as `degraded` (a `BLOCKED`
component still wins) and names the stage and every unevaluated component.

This replaces the repair-once model (installer only for a non-ready verdict,
once per governance revision, after printing), under which a session reported
an earlier session's receipt as its own and a repairing session never read the
receipt its installer wrote. Readiness reuse (`--reuse-fresh`) is likewise bound
to the bootstrap receipt it was built from.

## Acceptance

- stdout is one JSON object with `hookSpecificOutput.hookEventName=SessionStart`
- exit code 0 even when gov missing, and the `governance SSOT: NOT FOUND` line
  is actually delivered on that path (it was not: `PY` was assigned only inside
  the governance-found branch, so `set -u` killed the hook with `PY: unbound
  variable` before it emitted anything)
- a hook stopped by its timeout still emits, with a `PARTIAL` warning line —
  and emits it BEFORE the registration `timeout`, on its own, rather than
  relying on being signalled politely at it
- a group-kill mid-run still emits (the parent trap), and the emitted context
  contains the lines accumulated before the kill
- a sub-engine that cannot fit in the remaining budget is named `DEFERRED`
  (or `TIMED OUT` when its ceiling expires) rather than started and killed
- when governance is absent AND the committed copy is present, the registered
  command itself still delivers the `governance SSOT: NOT FOUND` line
- When gov present, context contains `Autonomy Velocity Doctrine` (from Profile)
- Profile block sha256 matches `profile_loader.block_sha256()`
- When a bootstrap receipt exists, context contains the `L9 Claude environment`
  block with the receipt's per-step statuses; when absent, the absence is named

## Non-goals

- Skill scoring / Graphiti client / plugin classify / autonomy scheduler
- Blocking a session on a dependency install: the cloud session-deps helper is
  fingerprint-cached, budget-bounded, and registered separately, so it cannot
  consume this hook's budget at all
