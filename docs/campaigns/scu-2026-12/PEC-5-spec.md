# scu-2026-12 · Lane PEC-5 — campaign isolation writes outside a read-only governance clone

Campaign scu-2026-12-governance (parent scu-2026-12). Builder lane; master-approved option B.

## Defect

Inside a PEC container, step 8 (`make campaign`) failed with:

```text
git fetch origin main failed: error: cannot open '.git/FETCH_HEAD': Read-only file system
```

The executor's governance clone is mounted read-only under design C6 / HX3
([`pec_container.py`](../../../environment/program-execution/container/pec_container.py)
around line 529). `isolate_worktree` in
[`run_campaign.py`](../../../environment/program-execution/scripts/run_campaign.py) wrote
into that clone's `.git` in three ways:

- `fetch origin main`
- `worktree add`
- `branch`

## Fix (option B: split authority reads from isolation writes)

- **Authority reads are unchanged.** `CAMPAIGN_EXECUTION_POLICY.yaml`, `CAMPAIGN_STATUS.yaml`
  and the other inputs are still read from `GOV_ROOT`, the primary clone. No writable copy of
  authority data is made: option A was rejected because same-uid workers could rewrite it
  mid-run.
- **`isolate_repository(primary, writable_root)`** is new. It returns `None` (isolate from the
  primary exactly as before) unless one of these holds:
  - `L9_CAMPAIGN_ISOLATE_ROOT` names a writable root; or
  - the primary's `.git` exists and is not writable (`os.access`, which reports `EROFS` on a
    read-only mount).

  In either case it names a clone at `<root>/isolate-clones/<primary name>`. The root is the
  override if set, otherwise the run's L9 home. Inside the container that home is under the
  writable run directory.
- **`ensure_isolate_clone`** creates that clone once:
  - reads the primary's origin URL (`git remote get-url`, read-only);
  - runs `git clone --no-checkout --no-hardlinks <primary> <clone>`, which reads the primary
    and copies objects so nothing depends on the read-only store;
  - points the clone's `origin` at the primary's origin.
- **`isolate_worktree`** sends every git write (`fetch`, `worktree add`, `worktree prune`, the
  branch-occupant listing, `rev-parse origin/main`) to that repository instead of the primary.
  The worktree path is unchanged (`<l9_home>/gov-worktrees/<campaign>`). Its `.git` points into
  the writable clone.
- **`_stage_isolate_and_emit`** passes `writable_root=l9_home`. No container configuration
  change is needed: inside PEC the read-only `.git` is detected.

The override variable follows the precedent of `L9_UV_ENV_STATE_DIR` (lane UVS-1). That lane
rejected making the container's governance `.l9` writable; the same reasoning applies here.

## Evidence

All cases are in
[`test_run_campaign_readonly_gov.py`](../../../environment/program-execution/scripts/tests/test_run_campaign_readonly_gov.py).
Each runs the real `isolate_worktree` in a child process against real git repositories: a bare
remote, a primary clone and a writable L9 home. The primary is made read-only with a read-only
bind mount inside a user namespace (`unshare -rm`), the same `EROFS` a container mount gives,
and the only means that binds root. Where that is unavailable, file permissions are used,
which work only when not running as root.

| Criterion | Case | Result |
|---|---|---|
| A read-only clone isolates and writes only under the writable root | `test_isolate_against_a_readonly_governance_clone_writes_only_under_the_writable_root` | worktree on `feat/<id>` at the remote's `main`; primary tree digest unchanged; no new file outside the L9 home; git common dir is the clone's |
| Red before, green after | same fixture run with `origin/main`'s `run_campaign.py` | main: `CampaignError: git fetch origin main failed: error: cannot open '.git/FETCH_HEAD': Read-only file system`; branch: passes |
| Authority files never opened for write | `test_authority_files_are_never_opened_for_write` | write-mode `open`/`os.open` under the primary: none; authority bytes unchanged; no writing git command targets the primary |
| Normal host is byte-identical to main | `test_a_writable_clone_without_override_runs_exactly_the_base_commands`, `test_the_base_revision_runs_the_same_commands` | the recorded git argv sequence equals the golden sequence, and `origin/main`'s own code produces the same sequence; no `isolate-clones` directory |
| Explicit override | `test_an_explicit_isolate_root_moves_git_writes_off_the_primary` | the primary is untouched even when writable |

Neighbouring suites:

- `test_run_campaign.py` and `test_run_campaign_repairs.py`: unmodified; 156 passed plus 21
  subtests.
- The PEC container suites and `tests/hardening/test_concurrent_worktree_isolation.py`: 92
  passed.
- The C6 invariant and its test are untouched.

Full suite: NOT RUN (gate).

## Observations

- `place_campaign_source` patches `CAMPAIGN_EXECUTION_POLICY.yaml`, `surface_profile.yaml` and
  `CAMPAIGN_STATUS.yaml` under `write_root`, the isolate worktree. These are campaign artefacts
  that the campaign's own PR publishes; they are not the primary's authority inputs. This lane
  does not change that path.
- The test driver replaces `ensure_workspace_wired` with a no-op for both the branch and the
  base revision, because link wiring is not under test. The real wiring script still runs in
  production.
