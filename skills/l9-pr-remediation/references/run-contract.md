<!-- L9_META
l9_schema: 1
parent: l9-pr-remediation
layer: reference
role: run_contract
tags: [pr, preflight, venv, command-surface, topology, cache, makefile, board]
owner: igor_beylin
status: active
version: 1.7.0
updated: 2026-09-19
/L9_META -->

# Run Contract (min preflight + cache)

## Purpose

One in-run contract. Discover the expensive constraints **once**, then execute. Do not write this file into the skill pack or a generated MANIFEST.

Emit `RUN_CONTRACT` in the first Converge status. Reuse until invalidation.

## Closed preflight (required)

| Id | Check | Fail |
|----|-------|------|
| `P_cmd` | Cache remediator pre-verify=`make precommit-repo`, in-scope publish=`git push`, and scope-expansion publish=`PR_STACK=auto PR_REMEDIATE=0 make pr` (stacked remediation PR, ADR-0052). | An in-place `git push` of a fix that touches a file outside the PR diff is a skill defect. |
| `P_venv` | `.python-version`, `.venv/pyvenv.cfg` `home`, `file` + `platform.machine()` of `.venv/bin/python`, `cryptography` + `pytest` import | Arch mismatch, miniconda `home`, or import fail → set `UV_PYTHON` to uv-managed **native** CPython matching requires-python. Never `uv python find --system` (conda `base` wins). Do not loop. |
| `P_fleet` | `"$GOV_PY" ops/autonomy/pr_fleet.py plan --repo {owner}/{repo} --board --json` once per unchanged cohort, then `scripts/require_audit.py --fleet .l9/pr/fleet.json`, then `pr_fleet.py apply-bind --audit-bind` on that receipt without a second `plan --board` while the fingerprint is unchanged — inventory, `hold_merge`, waves, `merge_now`, fingerprint; receipt `.l9/pr/fleet.json` | Non-generated overlap is serialized by the planner, never by hand. When `hold_merge` is true, hold only the affected PR and its dependency closure. Where an audit is required, absent or stale same-head evidence holds merge. An explicit `no_audit_required` declaration does not hold. Absence is never that declaration. Independent remediations still launch together. `FAIL:` from the planner → no wave; fix the telemetry. Re-plan only when the fingerprint changes. |
| `P_stack` | Read `stack_edges` / `merge_order` from the receipt (parents before children) | Stacked parent: squash/rebase denied. Children first, retarget, or `--merge`. |
| `P_wire` | `git worktree list` first; reuse the worktree that already holds the branch | `worktree_add_wired.sh` only when none exists. Do not commit wire / `AGENTS.md`. |
| `P_board` | Per open PR: `"$GOV_PY" ops/autonomy/pr_board.py --repo {owner}/{repo} --pr {n} --json` (`pr_fleet.py plan --board` runs it for every PR concurrently) | The board verdict (`merge` / `fix` / `wait` / `leftover`) and the required-check set come from here. `statusCheckRollup` in `P_prs` is inventory, not a verdict — it lists optional checks too. Do not author a verdict from `mergeStateStatus`, a bare check conclusion, or an issue body. Re-run per head SHA; a verdict is stale the moment the head moves. |
| `P_blockers` | Known HUMAN / CI_PIPELINE / ENVIRONMENT — **edit axis only** | Note which files you may not patch; continue independent CODEBASE work. These classes are **not** board verdicts and do not park a PR. A named human decision or an unfixable required check reaches the board only as `pr_board.py --human-decision` / `--unfixable-check`. |
| `P_audit` | `scripts/require_audit.py --repo {owner}/{repo} --fleet .l9/pr/fleet.json`. Same-head `mutation_eligible` units hold merge and ingest via `ingest_signals.py --audit`. | Where an audit is required, an absent or stale packet holds merge and does not fail Converge. An explicit `no_audit_required` declaration does not hold. Absence is never that declaration. Do not load `_emit*.py` generators. |
| `P_diag` | For the PR about to be edited: `scripts/ingest_signals.py` (head SHA + failed checks + unresolved threads + CRA). Then cited-file read at that SHA. `gh run view --log-failed` is root-cause judgment, not retrieve. | Missing evidence → `Unknown`; do not edit. `disposition: fix` requires a verified root cause. |
| `P_verify` | `make precommit-repo` (changed-file hooks plus ruff) | `make precommit-repo` is the remediator gate. Record `Passed` / `Failed` / `Unknown`. Do not run `OPEN_PR=0 make pr`. Do not run pytest or conformance. Do not treat local `Passed` as remote CI `Passed`. |

Stop cataloging when `RUN_CONTRACT` is filled and the next PR to edit has a finding list sufficient to patch without predictable rework.

Resume discovery when: unexpected failure, scope change, new dependency, environment drift, PR topology change, conflicting evidence.

## Command surface

This host (Cursor-Governance / Makefile capability graph):

- verify: `make precommit-repo` (pre-commit local verify before staging)
- kernels (optional): `make improve`
- publish: `git push` of the open PR branch when every touched file is already in the PR diff
- publish_scope_expansion: `PR_STACK=auto PR_REMEDIATE=0 make pr` (stacked child remediation PR) when the fix touches a file outside the PR diff
- fleet: `ops/autonomy/pr_fleet.py plan --repo {owner}/{repo} --board --json` (read-only; writes `.l9/pr/fleet.json`; never edits or merges) — waves, assignments, acceptance: [fleet-waves.md](fleet-waves.md)
- board: `ops/autonomy/pr_board.py --repo {owner}/{repo} --pr {n} --json` (read-only advice; writes `.l9/pr/board-{n}.json`; never merges)
- merge: `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo {owner}/{repo} --pr {n} --head-sha {sha} --run` (absolute: lanes may run in a consumer worktree) (method chosen in code; oldest `createdAt` first; only under human authorization (a grant the parent transcribed, or a GitHub record) for that head, else MERGE_PENDING)
- merge under a merge queue (base rules carry `merge_queue`, read live per base): `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo {owner}/{repo} --queue {n}@{head} ...` once, in `merge_order`; the last output line is `QUEUED`, `MERGED`, `REFUSED <reason>` or `DEQUEUE_UNSUPPORTED` (non-zero; a dequeue GitHub does not confirm is never reported as success). A base without the rule keeps `--run`, unchanged.
- interpreter: `$PWD/.venv/bin/python` (Makefile `$(PYTHON)`). Not Homebrew / system / miniconda base.
- read-only git: allowed

Forbidden during Converge (this skill):

- Any push to a queued PR's branch (it ejects the queue entry; `make pr` refuses it)
- Catching up a `BEHIND` PR on a merge-queue base (`board=wait`; the queue rebuilds the merge group)

- In-place `git push` to an open PR branch of a fix that touches a file outside the PR diff (ADR-0052)
- In-place mutation of an open PR branch beyond the planned in-scope commit
- `make pr-full` / all-files pre-commit
- `git add -u` / `git add -A`
- `git reset --hard`
- `--no-verify`

Every remediation publishes once, by scope (CANONICAL_LAW §6.2.10, ADR-0052): a fix whose touched files are all in the PR diff is one more commit on that PR, published with `git push`; a fix that touches any file outside the PR diff is a new stacked PR via `PR_STACK=auto PR_REMEDIATE=0 make pr`, never another commit on the existing PR.

Poll workers never merge. Assigned `--kind merge` lanes merge via `stack_safe_merge.py --head-sha {sha} --run`, which merges only under human authorization (a grant the parent transcribed, or a GitHub record) and otherwise returns MERGE_PENDING (exit 3). Ignore `merge_eligible` whose SHA is older than HEAD or older than the last repo merge. The remediator must poll remediating and waiting PRs until `open_prs=0`.

Brace tokens in this file (`{owner}`, `{path}`, `{native}`) are templates. An action is executable only after those values are substituted from observed `gh`, Makefile, or `file` / `platform.machine()` output in this run.

## Venv authority

Authoritative runtime: `UV_PYTHON` = uv-managed **native** CPython matching `.python-version` / `requires-python`.

Authoritative venv after build: **worktree** `.venv` created by `uv sync` using that `UV_PYTHON`.

Discovery bias (2026-08-16 / 2026-08-18): `conda init` activates `base`. Then `uv python find 3.12 --system` returns x86_64 miniconda even when uv already has `cpython-3.12-macos-aarch64-none`. That is machine drift, not a lock-pin defect. Never use `--system` to choose `UV_PYTHON`. Prove native with `uname -m` vs `file` / `platform.machine()`.

`.cursor-commands/.venv` is not a third authority. In a wired worktree `.cursor-commands` → `$GOV_ROOT`, so `.cursor-commands/.venv` **is** `$GOV_ROOT/.venv`. If `pyvenv.cfg` `home` is miniconda / x86_64 on an arm64 Mac, reject it. The 2026-08-16 failure was Rosetta miniconda 3.12.11 + cryptography 50 (`_BIO_ADDR_free` / `_EVP_DigestSqueeze`).

`ensure_gov_python.sh` only checks `sys.prefix == .venv`. A venv whose `home` is miniconda **passes** that probe. `make pr` / `run_pytest_suites.sh` resync via `uv sync --locked --extra dev` with no `--python`. Export `UV_PYTHON` on **every** subsequent `make precommit-repo` or the SSOT `.venv` rebinds to miniconda. A pip-downgrade of cryptography will not persist.

Fingerprint: `python_path`, `version`, `arch`, `pyvenv_home`, `cryptography_import`, `pytest_import`, `UV_PYTHON`.

Invalidation: `.python-version` change, `uv.lock` change, `pyvenv.cfg` home change, import fail, arch mismatch, `UV_PYTHON` unset on a new worktree.

Repair once per invalidation. Forbidden repairs: symlink a failing SSOT venv; off-lock cryptography reinstall; treat ABI as `CODEBASE`; `uv python find --system`.

A Makefile that **hard-pins** `UV_PYTHON` to a non-native interpreter is a host defect to file, not a skill workaround loop. A Makefile that **omits** a native pin (so conda/`--system` wins) is ENVIRONMENT for this run: export `UV_PYTHON`, do not edit the Makefile from this skill.

## Worktree bootstrap

```text
# git worktree list first — reuse the worktree that already holds the branch
# worktree_add_wired.sh only when none exists
# not detached HEAD
# do not commit AGENTS.md / registry churn from wiring
# do not run L4 begin/record/authorize as remediator publish
# export cached UV_PYTHON for every make invocation
```

Dirty `AGENTS.md` after wire is not a finding.

## PR topology

The planner records every open PR (number, base, head SHA, `createdAt`, `headRefName`, `baseRefName`, files) and derives the edges below. Do not derive them by hand.

Edges:

- `base_dependency` / `stacked_dependency` — head of A is base of B, or B contains A's commits
- `file_overlap` — from `gh pr view --json files` (do not download full patches)
- `generated_output_overlap` — `MANIFEST.yaml`, `skill-registry.json`, `RULES-MANIFEST.*`, other generated pairs. Generated-only overlap is **not** INVENTORY_GATE-blocking. After oldest-ready merge plus `git merge origin/main`, regen (see `generated-heal.md`). Do not file-audit generated paths.
- `merge_effect_dependency` — predicted invalidation of remaining heads

Independent = empty file overlap and not stacked.

FIRST_MERGE_GATE forbids `gh pr merge` until:

- entire open-PR inventory complete
- overlap matrix known
- stack parents known (`P_stack`)
- the PR is in `merge_now` (oldest safe green prefix; later remediations do not hold it)
- human authorization covers the PR at its current head (CANONICAL_LAW §6.2.13–§6.2.15): the operator's direct `/l9-pr-remediation` invocation or recorded chat instruction, transcribed by the parent remediator with `authorize_merge.py --operator-instruction`, or a GitHub record — otherwise the PR is MERGE_PENDING and the train reports it
- expected merge effect on remaining PRs known
- merge strategy selected (squash if unstacked; `--merge` or children-first if stacked)

Then MERGE_NOW: **oldest `createdAt` first (bottom-up)**, starting as soon as the planner lists a PR in `merge_now`. After each merge, do **not** `gh pr update-branch` on a child whose parent was squash-merged. Use `git rebase --onto <new-base> <old-parent-tip> <child>` when the child must move. When the only blocker is required checks in progress, poll until `CLEAN`, then merge if human authorization (a grant the parent transcribed, or a GitHub record) covers that head, else report MERGE_PENDING — do not hand the watch back to the human.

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
- Launch the planner's first wave in one message ([fleet-waves.md](fleet-waves.md)). Start `merge_now` immediately (oldest first, cap 10). Do not serialize behind REMEDIATE_ALL.
- Native-ext import fail → stop `CODEBASE` diagnosis; `P_venv` once.
- CI green + only conversations open → reply + resolve; no new code cycle.

## RUN_CONTRACT schema

```yaml
run_contract:
  command_surface:
    verify: "make precommit-repo"
    publish: "git push"
    publish_scope_expansion: "PR_STACK=auto PR_REMEDIATE=0 make pr"
    improve: "make improve"
    board: "ops/autonomy/pr_board.py --repo {owner}/{repo} --pr {n} --json"
    merge: '"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo {owner}/{repo} --pr {n} --head-sha {sha} --run'  # human authorization (a grant the parent transcribed, or a GitHub record) required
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
