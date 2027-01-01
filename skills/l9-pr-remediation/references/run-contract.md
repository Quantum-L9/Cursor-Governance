<!-- L9_META
l9_schema: 1
parent: l9-pr-remediation
layer: reference
role: run_contract
tags: [pr, preflight, venv, command-surface, topology, cache, makefile, board]
owner: igor_beylin
status: active
version: 2.0.0
updated: 2026-12-19
/L9_META -->

# Run Contract (min preflight + cache)

## Purpose

One in-run contract. Discover the expensive constraints **once**, then execute. Do not write this file into the skill pack or a generated MANIFEST.

Emit `RUN_CONTRACT` in the first Converge status. Reuse until invalidation.

## Closed preflight (required)

| Id | Check | Fail |
|----|-------|------|
| `P_cmd` | Cache commit=`scripts/publish_cycle.py`, verify+publish=`make pr` (its gate is the local verify), on the PR itself, in footprint or conflict-free out of it (CANONICAL_LAW §6.2.24, ADR-0060), and conflict publish=`PR_STACK=auto PR_REMEDIATE=0 make pr` only when the gate names a conflicting open PR. | A hand-typed commit or push, `make precommit-repo` before `make pr`, or a stacked PR for a fix no other open PR conflicts with, is a skill defect. |
| `P_venv` | `.python-version`, `.venv/pyvenv.cfg` `home`, `file` + `platform.machine()` of `.venv/bin/python`, `cryptography` + `pytest` import | Arch mismatch, miniconda `home`, or import fail → set `UV_PYTHON` to uv-managed **native** CPython matching requires-python. Never `uv python find --system` (conda `base` wins). Do not loop. |
| `P_fleet` | `"$GOV_PY" ops/autonomy/pr_fleet.py plan --repo {owner}/{repo} --board --json` once per unchanged cohort, then `scripts/require_audit.py --fleet .l9/pr/fleet.json`, then `pr_fleet.py apply-bind --audit-bind` on that receipt without a second `plan --board` while the fingerprint is unchanged — inventory, `hold_merge`, waves, `merge_now`, fingerprint; receipt `.l9/pr/fleet.json` | Non-generated overlap is serialized by the planner, never by hand. When `hold_merge` is true, hold only the affected PR and its dependency closure. Where an audit is required, absent or stale same-head evidence holds merge. An explicit `no_audit_required` declaration does not hold. Absence is never that declaration. Independent remediations still launch together. `FAIL:` from the planner → no wave; fix the telemetry. Re-plan only when the fingerprint changes. |
| `P_stack` | Read `stack_edges` / `merge_order` from the receipt (parents before children) | Stacked parent: squash/rebase denied. Children first, retarget, or `--merge`. |
| `P_wire` | Use the `worktree` path the assignment records (`pr_fleet.py assign`) | `worktree_add_wired.sh` only when that path is absent. Do not commit wire / `AGENTS.md`. |
| `P_board` | Per open PR: `"$GOV_PY" ops/autonomy/pr_board.py --repo {owner}/{repo} --pr {n} --json` (`pr_fleet.py plan --board` runs it for every PR concurrently) | The board verdict (`merge` / `fix` / `wait` / `leftover`) and the required-check set come from here. `statusCheckRollup` in `P_prs` is inventory, not a verdict — it lists optional checks too. Do not author a verdict from `mergeStateStatus`, a bare check conclusion, or an issue body. Re-run per head SHA; a verdict is stale the moment the head moves. |
| `P_blockers` | Known ENVIRONMENT faults and secret-plane / settings blockers only | `protocol.may_patch` is false only for the secret plane and `CODEOWNERS`; CI_PIPELINE files are fixed, HUMAN findings are decided (§6.2.24). These classes are **not** board verdicts and do not park a PR. Only an unfixable required check (settings, secrets, third party) reaches the board, as `pr_board.py --unfixable-check`. |
| `P_audit` | `scripts/require_audit.py --repo {owner}/{repo} --fleet .l9/pr/fleet.json`. It reads each PR's review comments, then any audit file; open findings are ingested by `ingest_signals.py` (`--audit` for a file). | `findings_open` and `unknown` hold their own PR; `findings_resolved`, `audit_clean` and `unaudited` do not. No comment and no file: fix the CI failure; none either is `unaudited`, reported and not blocking. Do not load `_emit*.py` generators. |
| `P_diag` | For the PR about to be edited: `scripts/ingest_signals.py` (head SHA + failed checks + unresolved threads + CRA). Then cited-file read at that SHA. `gh run view --log-failed` is root-cause judgment, not retrieve. | Missing evidence → `Unknown`; do not edit. `disposition: fix` requires a verified root cause. |
| `P_verify` | The `make pr` gate (changed-file hooks plus ruff), once, at publish | Its PASS receipt (`.l9/pr/gate-receipt.json`) is the remediator gate; no `make precommit-repo` first. Record `Passed` / `Failed` / `Unknown`. Do not run `OPEN_PR=0 make pr`. Do not run pytest or conformance. Do not treat local `Passed` as remote CI `Passed`. |

Stop cataloging when `RUN_CONTRACT` is filled and the next PR to edit has a finding list sufficient to patch without predictable rework.

Resume discovery when: unexpected failure, scope change, new dependency, environment drift, PR topology change, conflicting evidence.

## Command surface

This host (Cursor-Governance / Makefile capability graph):

- commit: `scripts/publish_cycle.py` (the one commit of the cycle + `.l9/pr/cycle-{pr}.json`)
- verify: the `make pr` gate (changed-file hooks + ruff, once, at publish)
- L4 wrapper (optional; runs no kernel): `make improve`
- publish: `authorize-release`, then the receipt's `make pr` (updates the open PR)
- publish_conflict: `PR_STACK=auto PR_REMEDIATE=0 make pr` (stacked child remediation PR) only when the publish gate names another open PR the fix conflicts with; a conflict-free out-of-footprint fix publishes with `make pr` on the PR itself
- catch-up: `skills/l9-pr-remediation/scripts/catch_up.py --repo {owner}/{repo}` (only where GitHub requires an up-to-date head; update-branch pinned to the live head, parent before child; `--pr {n}` limits it; `--dry-run` reads only; receipt `.l9/pr/catch-up.json`)
- conflicted catch-up publish (cycle 0): `make -C "$HOME/.cursor-governance" pr WS={worktree}` after `authorize-release`, so the current governance footprint gate judges the merge (it counts only a merge's conflict-resolution hunks as authored)
- fleet: `ops/autonomy/pr_fleet.py plan --repo {owner}/{repo} --board --json` (`--no-merge` for Converge without merging: `merge_disabled: true`, every merge lane empty) (read-only; writes `.l9/pr/fleet.json`; never edits or merges) — waves, assignments, acceptance: [fleet-waves.md](fleet-waves.md)
- board: `ops/autonomy/pr_board.py --repo {owner}/{repo} --pr {n} --json` (read-only advice; writes `.l9/pr/board-{n}.json`; never merges). A receipt is live GitHub only when `source=live_pr_board`, `head_sha` matches the live head, and `observed_at` is inside the 60-second TTL; otherwise treat it as `wait` and re-probe.
- watch: `ops/autonomy/pr_watch.py --repo {owner}/{repo} --pr {n} --head-sha {sha} --json` (bounded live poller; the only writer of that PR's board receipt during `board=wait`; never merges)
- merge: `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo {owner}/{repo} --pr {n} --head-sha {sha} --run` (absolute: lanes may run in a consumer worktree) (method chosen in code; oldest `createdAt` first; the only merge and enqueue route, in any merge-authority mode; exit 3 = MERGE_PENDING, not merged)
- merge under a merge queue (base rules carry `merge_queue`, read live per base): `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo {owner}/{repo} --queue {n}@{head} ...` once, in `merge_order`; the last output line is `QUEUED`, `MERGED`, `REFUSED <reason>` or `DEQUEUE_UNSUPPORTED` (non-zero; a dequeue GitHub does not confirm is never reported as success). A base without the rule keeps `--run`, unchanged.
- interpreter: `$PWD/.venv/bin/python` (Makefile `$(PYTHON)`). Not Homebrew / system / miniconda base.
- read-only git: allowed

Forbidden during Converge (this skill):

- Any push to a queued PR's branch (it ejects the queue entry; `make pr` refuses it)
- Catching up a `BEHIND` PR on a merge-queue base (`board=wait`; the queue rebuilds the merge group)

- A hand-typed `git add` / `commit` / `push` (the one exception: the merge commit of a conflicted catch-up, published alone as cycle 0), or `make precommit-repo` before `make pr`
- Any summary, issue or ad-hoc PR comment: thread replies and resolutions are a lane's only GitHub output
- In-place mutation of an open PR branch beyond the planned in-scope commit
- `make pr-full` / all-files pre-commit
- Broad staging of any kind (only `publish_cycle.py` stages, and only the plan's fix paths)
- `git reset --hard`
- `--no-verify`

Every remediation publishes once, on the PR it fixes (CANONICAL_LAW §6.2.24, ADR-0060, superseding §6.2.10 (2026-10-04) item 2 for remediation): one more commit on that PR (`publish_cycle.py`), published with `make pr`, whether its files are in the PR diff or out of it with no conflicting open PR. Only a file another open PR would conflict on (the gate names it) goes to a stacked PR via `PR_STACK=auto PR_REMEDIATE=0 make pr`.

Poll workers never merge. Assigned `--kind merge` lanes merge via `stack_safe_merge.py --head-sha {sha} --run`, which returns MERGE_PENDING (exit 3) with the reason when it does not merge. Ignore `merge_eligible` whose SHA is older than HEAD or older than the last repo merge. The remediator must poll remediating and waiting PRs until `open_prs=0`.

Brace tokens in this file (`{owner}`, `{path}`, `{native}`) are templates. An action is executable only after those values are substituted from observed `gh`, Makefile, or `file` / `platform.machine()` output in this run.

## Venv authority

Authoritative runtime: `UV_PYTHON` = uv-managed **native** CPython matching `.python-version` / `requires-python`.

Authoritative venv after build: **worktree** `.venv` created by `uv sync` using that `UV_PYTHON`.

Discovery bias (2026-08-16 / 2026-08-18): `conda init` activates `base`. Then `uv python find 3.12 --system` returns x86_64 miniconda even when uv already has `cpython-3.12-macos-aarch64-none`. That is machine drift, not a lock-pin defect. Never use `--system` to choose `UV_PYTHON`. Prove native with `uname -m` vs `file` / `platform.machine()`.

`.cursor-commands/.venv` is not a third authority. In a wired worktree `.cursor-commands` → `$GOV_ROOT`, so `.cursor-commands/.venv` **is** `$GOV_ROOT/.venv`. If `pyvenv.cfg` `home` is miniconda / x86_64 on an arm64 Mac, reject it. The 2026-08-16 failure was Rosetta miniconda 3.12.11 + cryptography 50 (`_BIO_ADDR_free` / `_EVP_DigestSqueeze`).

`ensure_gov_python.sh` only checks `sys.prefix == .venv`. A venv whose `home` is miniconda **passes** that probe. `make pr` / `run_pytest_suites.sh` resync via `uv sync --locked --extra dev` with no `--python`. Export `UV_PYTHON` on **every** subsequent `make pr` or the SSOT `.venv` rebinds to miniconda. A pip-downgrade of cryptography will not persist.

Fingerprint: `python_path`, `version`, `arch`, `pyvenv_home`, `cryptography_import`, `pytest_import`, `UV_PYTHON`.

Invalidation: `.python-version` change, `uv.lock` change, `pyvenv.cfg` home change, import fail, arch mismatch, `UV_PYTHON` unset on a new worktree.

Repair once per invalidation. Forbidden repairs: symlink a failing SSOT venv; off-lock cryptography reinstall; treat ABI as `CODEBASE`; `uv python find --system`.

A Makefile that **hard-pins** `UV_PYTHON` to a non-native interpreter is a host defect to file, not a skill workaround loop. A Makefile that **omits** a native pin (so conda/`--system` wins) is ENVIRONMENT for this run: export `UV_PYTHON`, do not edit the Makefile from this skill.

## Worktree bootstrap

```text
# use the `worktree` path the assignment records (pr_fleet.py assign)
# worktree_add_wired.sh only when that path is absent
# not detached HEAD
# do not commit AGENTS.md / registry churn from wiring
# publish = authorize-release, then the cycle receipt's make pr (two separate calls)
# export cached UV_PYTHON for every make invocation
```

Dirty `AGENTS.md` after wire is not a finding.

## PR topology

The planner records every open PR (number, base, head SHA, `createdAt`, `headRefName`, `baseRefName`, files) and derives the edges below. Do not derive them by hand.

Edges:

- `base_dependency` / `stacked_dependency` — head of A is base of B, or B contains A's commits
- `file_overlap` — from `gh pr view --json files` (do not download full patches)
- `generated_output_overlap` — `MANIFEST.yaml`, `skill-registry.json`, `RULES-MANIFEST.*`, other generated pairs. Generated-only overlap is **not** INVENTORY_GATE-blocking. After a catch-up (`scripts/catch_up.py`, or a lane's conflicted `git merge origin/<base>`), regen (see `generated-heal.md`). Do not file-audit generated paths.
- `merge_effect_dependency` — predicted invalidation of remaining heads

Independent = empty file overlap and not stacked.

FIRST_MERGE_GATE forbids any merge until:

- entire open-PR inventory complete
- overlap matrix known
- stack parents known (`P_stack`)
- the PR is in `merge_now` (oldest safe green prefix; later remediations do not hold it)
- when `ops/config/merge-authority.json` says `strict` (a missing or unknown value reads as `strict`): the authorization condition in [merge-authority-strict.md](merge-authority-strict.md)
- expected merge effect on remaining PRs known
- merge strategy selected (squash if unstacked; `--merge` or children-first if stacked)

Then MERGE_NOW: **oldest `createdAt` first (bottom-up)**, starting as soon as the planner lists a PR in `merge_now`. After each merge, do **not** `gh pr update-branch` on a child whose parent was squash-merged. Use `git rebase --onto <new-base> <old-parent-tip> <child>` when the child must move. When the only blocker is required checks in progress, poll until `CLEAN`, then merge — do not hand the watch back to the human.

Forbidden: remediate A → merge A → discover B conflicts → remediate B → rerun CI → repeat.

Forbidden: squash a head that is the base of another open PR (silent delete-wins on the child).

## Companions

If the plan touches `pec/*`, `skills/*`, or `rules/*`, name the generator and include its outputs in the **same** commit.

Cursor-Governance examples:

- skill description/version → `"$PWD/.venv/bin/python" ops/scripts/sync_generated_artifacts.py` → `ops/generated/skill-registry.json` + `environment/agents/adapters/claude-code/generated/skill-registry.json`
- `rules/*` → `sync_generated_artifacts.py --force` for `rules/RULES-MANIFEST.*`

A companion miss is a plan-gate failure, not a remote-CI discovery.

## Fast path

- Locked plan + matching files → skip re-diagnosis; run `P_cmd`+`P_venv` if uncached; verify + publish.
- After `RUN_CONTRACT`, start the first PR that has `CODEBASE` findings. Do not wait for green-check scanner fetches.
- CI runs once: after the plan, `scripts/catch_up.py --repo {owner}/{repo}` updates only the PRs whose base requires an up-to-date head (converge-laws law 22), then re-plan if a head moved. A PR that is merely behind keeps its head and its CI result. Never merge `origin/main` as a fix for a failing required check.
- Never wait for CI to fix: fix from the evidence available now; a check still running is not a finding.
- Launch the planner's first wave in one message ([fleet-waves.md](fleet-waves.md)). Start `merge_now` immediately (oldest first, cap 10). Do not serialize behind REMEDIATE_ALL.
- Native-ext import fail → stop `CODEBASE` diagnosis; `P_venv` once.
- CI green + only conversations open → reply + resolve; no new code cycle.

## RUN_CONTRACT schema

```yaml
run_contract:
  command_surface:
    commit: "skills/l9-pr-remediation/scripts/publish_cycle.py"
    verify: "make pr"
    publish: "make pr"
    publish_conflict: "PR_STACK=auto PR_REMEDIATE=0 make pr"  # only when the gate names a conflicting open PR
    improve: "make improve"
    board: "ops/autonomy/pr_board.py --repo {owner}/{repo} --pr {n} --json"
    merge: '"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo {owner}/{repo} --pr {n} --head-sha {sha} --run'  # the only merge and enqueue route; exit 3 = MERGE_PENDING
    interpreter: "{repo}/.venv/bin/python"
    readonly_git: true
  venv:
    UV_PYTHON: "{uv-managed native cpython path}"
    python: "{repo}/.venv/bin/python"
    version: "{x.y.z}"
    arch: "arm64"
    pyvenv_home: "{must not be miniconda on arm64}"
    fingerprint: "{opaque}"
  fleet:
    receipt: ".l9/pr/fleet.json"
    fingerprint: "{16 hex; re-plan when it changes}"
    caps_owner: "ops/autonomy/pr_fleet.py skill_caps"
    skill_caps_pass_through: true
    first_wave: {merge: [191], remediate: [192], recon: [], watch: [], poll: [192]}
  prs:
    - number: 192
      base: main
      head: "{sha}"
      createdAt: "{iso}"
      files: ["path"]
      stack_children: []
      # PR-level, straight from pr_board.py at this head. Never per finding.
      board: merge | fix | wait | leftover
      board_reason: "{helper reason}"
      required_checks: ["{context}"]
      failing_required: []
      board_receipt: ".l9/pr/board-192.json"
  overlap:
    - files: ["ops/generated/skill-registry.json"]
      prs: [191, 192]
      effect: "merge 191 invalidates 192 registry"
  merge_train:
    order: [191, 192]   # oldest createdAt first
    merge_now: [191]    # start now; do not wait for 192
    first_merge_gate: ready
    stack_safe: true
  blockers: []          # edit-axis notes only; never a reason a PR stays open
  open_prs: 0           # mission target; anything else names each PR's board
  counters:
    time_to_first_useful_action: UNKNOWN
    blocked_command_attempts: 0
    environment_repair_count: 0
    ci_run_count: 0
    merge_conflict_count: 0
    repeated_command_count: 0
```

## Observability

Carry the six counters in `RUN_CONTRACT` and copy them into Final Status. No extra script. Increment `environment_repair_count` only on fingerprint invalidation. A green SHA does not increment `ci_run_count` again.
