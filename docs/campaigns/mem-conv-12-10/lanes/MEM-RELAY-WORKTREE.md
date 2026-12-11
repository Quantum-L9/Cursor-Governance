# Lane MEM-RELAY-WORKTREE

Brief-SHA256: 6f29872f375c2ce744f81bc62f2cb82f88a1bad4f34e38fe8375251f91ba61c5 (SHA-256 of the brief block below, from its first line to its last, with a trailing newline)

## Brief (verbatim)

<!-- brief:begin -->
CTO ASSIGN MEM-RELAY-WORKTREE

Your coordinator is now the Memory CTO (you re-registered at 02:42Z). You are reused with fresh context instead of archived. This lane continues your own #1946 work on the same hook.

Brief-Kind: builder

# Lane MEM-RELAY-WORKTREE — a Stop hook must drain hook records queued by a publish from an agent worktree

Campaign: mem-conv-12-10 (sub-CTO MEMORY session_01X2K62JGXC5EbPGMKJzDqH8). Bounded remediation of a defect classified
in CG#1957 (evidence `docs/campaigns/mem-conv-12-10/evidence/MEM-LIFECYCLE-QUAL.md`, rows P5/P6). The CTO holds a master
grant for `environment/agents/adapters/claude-code/hooks/*memory*` and `tests/ops/memory/**` (CG#1956).

Defect: every mutating agent publishes from a dedicated worktree (rules 49/96: `agent_worktree_start.sh`, paths under
`$HOME/.l9/gov-worktrees/` or `.l9/agent-tasks/` records). `make pr` with `L9_MEMORY_PR_PUBLISH_WRITES=1` queues the
pr-publish hook record in that worktree's outbox. The Stop hook's `_relay_gate` reads only
`_relay_roots(workspace)`: the session workspace roots plus the governance clone
(`environment/agents/adapters/claude-code/hooks/memory_writeback.py:393-410`). So the record is never drained, and P6 cannot
pass for any worktree publish. Observed in CG#1957: record `1b82cf9dad0ac9d2` stayed queued in
`/root/.l9/gov-worktrees/claude-mem-probe__mem-lifecycle-qual`.

Not in scope: the switch being off in the Stop hook's env (`:542`, `draining = writes_enabled()`). That is the canary
protocol's per-command switch, not a defect. Do not change it.

## SPEC

Spec file: docs/campaigns/mem-conv-12-10/lanes/MEM-RELAY-WORKTREE.md (this brief verbatim plus `Brief-SHA256: <hex>`).

Smallest correction (architecture frozen):
- Extend `_relay_roots` so it also yields the agent worktrees of the session's repositories. Source them from git's own
  worktree list (`git worktree list --porcelain`) for each workspace root and for the governance clone, or from the existing
  `.l9/agent-tasks/` records if a reader for them already exists. Reuse existing helpers; add no new store.
- Keep the existing cap and the dedup by resolved path.
- Keep the fail-open behaviour: a git error yields the old roots.
- Keep the Stop hook's latency budget: bounded git calls, and no outbox scan beyond `relay.pending(root)`.
- No change to drain semantics, the token budget (§8.15) or the switch.

Acceptance criteria:
- Regression witnesses under `tests/ops/memory/` (or the existing tests of this hook, if they live elsewhere; name where
  you put them):
  (a) a pending record in a linked worktree of the workspace is drained when the switch is on;
  (b) with the switch off, nothing drains (unchanged);
  (c) a git failure falls back to the old roots;
  (d) worktree roots are deduplicated and capped.
- (a) fails on main before the fix (show the red run) and passes after.
- Targeted tests and the nearest group pass; full suite NOT RUN (gate) is reported as such.
- If the hook's tests live outside the granted paths, STOP and send a CTO-QUESTION with the exact path before writing.
- All checks green at the live head; no file outside WRITE PATHS changes.

## WRITE PATHS

- `docs/campaigns/mem-conv-12-10/lanes/MEM-RELAY-WORKTREE.md`
- `environment/agents/adapters/claude-code/hooks/memory_writeback.py`
- `tests/ops/memory/**`

## PUBLISH

Fresh worktree off origin/main (`agent_worktree_start.sh`). Scoped commits, then
`l4_local.py begin --contract-id MEM-RELAY-WORKTREE`, then `authorize-release`. Then, as a separate call,
`PR_REMEDIATE=0 make pr`. Subscribe and drive green. Report
`CTO-STATUS: ready-to-merge Quantum-L9/Cursor-Governance#<n> <head>` and `CTO-STATUS: idle`. Never merge.
<!-- brief:end -->

## Implementation record (builder, base `origin/main` @ `7d98f4d8`)

### Change

`environment/agents/adapters/claude-code/hooks/memory_writeback.py`:

- `_linked_worktrees(root)` runs `git -C <root> worktree list --porcelain` once. Its argv is fixed and it uses no shell.
  It times out after `RELAY_WORKTREE_GIT_TIMEOUT_S = 5`. Any exception or non-zero exit returns `[]`, so the hook fails
  open to the old roots.
- `_relay_roots(workspace)` builds the old roots exactly as before: the workspace roots (`cap=64`) plus the governance
  clone, deduplicated by resolved path. It then appends the linked worktrees of those repositories:
  - Each worktree is deduplicated by resolved path. Directories that no longer exist (pruned worktrees) are skipped.
  - At most `RELAY_WORKTREE_CAP = 64` worktrees are added.
  - git is called once per repository, not once per root: a root that a sibling's listing already named is not listed
    again. The added cost is at most one bounded git call per repository that the session put in scope.
- What is unchanged: `_relay_gate` and the drain semantics, `writes_enabled()` (the canary switch, `draining`), the
  token budget (§8.15), and the notice. The outbox scan stays `relay.pending(root)` per root.

### Decisions (lane-local)

- **Where the worktrees come from:** git's own worktree list. I found no existing reader of the `.l9/agent-tasks/`
  records that the hook could reuse. The parsers in `ops/autonomy/branch_inventory.py` and `ops/scripts/*` are private
  to CLI modules, and the `branch_inventory` one raises on error. Importing either into the Stop hook would couple the
  hook to a CLI module. A 10-line local listing that fails open keeps the hook self-contained and adds no store.
- **How the cap is applied:** worktrees get their own cap (64), separate from the existing workspace-root cap (64,
  unchanged). This keeps the old roots exactly as they were and bounds the additions.

### Tests

New file: `tests/ops/memory/test_relay_worktree_roots.py`. It uses real `git init` and `git worktree add` repositories
in `tmp_path`.

| Witness | Test | On main @ `7d98f4d8` | After |
|---|---|---|---|
| (a) record in a linked worktree drained, switch on | `test_a_record_queued_in_a_linked_worktree_is_drained` | **FAILED** | pass |
| (b) switch off: nothing drains | `test_with_the_switch_off_nothing_drains` | pass (unchanged behaviour) | pass |
| (c) git failure (exit 128, timeout) yields the old roots | `test_a_git_failure_falls_back_to_the_old_roots` | pass (old roots by construction) | pass |
| (d) dedup, cap, one git call per repository | `test_worktree_roots_are_deduplicated_and_capped` | **FAILED** | pass |

Red run on main: `2 failed, 2 passed`. After the fix the nearest group passes: `190 passed, 22 subtests`. It covers this
file, `tests/ops/memory/test_hook_token_issuance.py`, `tests/ops/memory/test_hook_envelope.py`, and these files under
`environment/agents/adapters/claude-code/tests/`: `test_memory_relay_gate.py`, `test_post_publish_stop_state_machine.py`,
`test_memory_writeback_multi_repo.py` and `test_memory_writeback_announcement.py`. The full suite was not run (the gate
leaves it to CI).
