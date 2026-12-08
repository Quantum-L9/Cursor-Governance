---
description: Before opening any PR, the pre-open overlap gate must pass; a branch conflicting with its own base is blocked outright, and work overlapping an open PR routes into that PR or stacks on its head, never a sibling PR that conflicts.
---

# PR overlap guardrail (PR_OVERLAP_GUARDRAIL_V1)

The only sanctioned publish path (`make pr` → `open_pr_after_gate.sh`) runs
`ops/scripts/pr_overlap_check.py` between the L4 release check and `git push`.
The gate detects whether the current branch textually conflicts with its own
base or with any already-open PR in the same repo, and blocks BEFORE the push
with routing instructions. A raw `git push` of a branch with no open PR, or
`gh pr create`, is denied as a first publication (CANONICAL_LAW §6.2.8); a push
advancing an open PR is not blocked (§6.2.4). Prefer `make pr` because it runs
this gate.

## Base probe (runs first)

Before any open-PR reasoning, `base_conflicts()` probes HEAD against the
freshly fetched `PR_BASE` with the same `git merge-tree --write-tree` test and
blocks on non-generated conflicts.

It runs **first** because the open-PR path short-circuits: with nothing else
open the gate used to print `PASS: no other open PRs to overlap` and return —
and that is exactly the state a branch duplicating already-merged work arrives
in. Merged work is not an open PR any more, so the open-PR probe is
structurally blind to it. PR #319 was that case: a second architecture compiler
built in parallel with the one already on `main`, add/add-conflicting with its
base on 28 paths, published clean and caught only by reading the diff by hand.

Unlike the open-PR probe there is no changed-files filter. A conflict against
the base is by construction one this branch's own side caused; the only paths
merge-tree can name outside the three-dot diff are directory/file collisions,
which must block too. Generated paths stay exempt.

`PR_OVERLAP` governs it identically (`block` / `warn` / `ignore`), and an
unavailable probe is a telemetry failure under the same policy below. On a hit:
refresh from the base and resolve, or close the branch if the work is already
merged. Do not route around it — a base conflict is not a stacking candidate.

## Overlap gate

| Knob | Behavior |
|------|----------|
| `PR_OVERLAP=block` (default) | Fail closed pre-push on a non-generated textual conflict with an open PR; names the PR, head branch, files, and routing options |
| `PR_OVERLAP=warn` | Same detection, but proceeds with a WARN (exit 0) |
| `PR_OVERLAP=ignore` | Skips the gate — only with stated justification |
| `PR_STACK=` (`make pr` default since 2026-09-19) | Do not stack: keep `PR_BASE` (usually `origin/main`); overlap still blocks |
| `PR_STACK=auto` | Opt in. Instead of blocking, re-resolves the PR base to the overlapping open PR's head branch (never main) when the blocking set is one unambiguous chain; ambiguous sibling chains still block |

Detection is REST-only (`gh api`): open PR list → per-PR file lists →
filename intersection with `git diff --name-only $PR_BASE...HEAD` →
`git merge-tree --write-tree` textual probe (git ≥ 2.38) to distinguish
same-file/disjoint hunks from a real conflict.

Failure policy: **autonomous publication fails closed on missing telemetry**
(gh absent, api failure, unresolvable repo identity, unreadable changed files)
— an undeterminable collision state is not publishable
(`96-multi-agent-main-bound-execution`, E6). Only the push is blocked; local
isolated work stays valid. An interactive human run still degrades to a WARN,
since a person can read it and judge. Override either way with
`PR_OVERLAP_TELEMETRY=closed|open`. Fail-open on precision, fail-closed on the
decision (no probe ⇒ filename overlap still blocks); fail-closed on a detected
non-generated textual conflict.

`PR_STACK=auto` binds the unique open-PR chain tip at **pr-preflight /
run_pr_gate.sh start** (`ops/scripts/lib/resolve_pr_stack.sh`), not only after
the gate.
Empty `PR_STACK=` keeps `PR_BASE`. `open_pr_after_gate.sh` reuses the
stack-base receipt so the opened PR targets the same parent the gate used.

Overlap still fetches that bound base immediately beforehand, so the probe is
judged against the *current* parent tip rather than the task's original
BASE_SHA (E5) — not against a stale `origin/main` while stacked.

## On overlap: required order

**Wait for merge is forbidden.** It is not a fourth option.

1. **Commit into the overlapping open PR branch this turn** — same-agent
   or the PR the user already named as owning the path. "Do not put X in
   *this* PR" means put X in the PR that already has X.
2. **Stack** — opt in with `PR_STACK=auto make pr` when the overlapping
   path genuinely belongs to the open PR's chain. It is no longer the
   `make pr` default: auto resolves a base only for one unambiguous
   chain, so with several sibling chains open it fails preflight and the
   caller passes `PR_STACK=` anyway. Publishing against `PR_BASE` is the
   default; this option stays for a deliberate train.
   Policy: rebase and conflict resolution forbidden; bottom-up merge
   order. A stack parent must use `--merge` or children must land first.
3. **`PR_OVERLAP=ignore`** — only with a stated justification. Not a wait.

## MUST NOT

- Finish with wait / defer-until-#N-merges / "after those PRs land"
- Drop the overlapping path from this branch so a sibling can publish,
  then park the dropped work as a future follow-up
- Treat `session_debt.py defer` as converting a live overlap into an
  acceptable later task

## Generated artifacts

Paths under `GENERATED_PATH_PREFIXES` (`ops/scripts/sync_generated_artifacts.py`
— run `--print-generated-prefixes` for the live list) are exempt from overlap
blocking: their conflicts self-resolve.

- `.gitattributes` attributes them `merge=l9-generated`; the driver
  (`ops/scripts/git_merge_driver_generated.sh`) keeps ours and appends the
  path to `.l9/pr/regen-required.txt`.
- `ops/scripts/ensure_git_merge_drivers.sh` registers the driver per-clone
  (git config is not tracked); `check_governance_wiring.sh` self-heals it
  every session.
- **Regen obligation:** whenever `.l9/pr/regen-required.txt` lists paths, or
  any merge touched generated paths, run
  `python3 ops/scripts/sync_generated_artifacts.py --force`, stage, and commit
  before opening or updating a PR. A merge is not complete while the marker
  is non-empty.
- `skills/AUTONOMY_MANIFEST.yaml` is intentionally NOT attributed to the
  driver: it is the hand-authored routing SSOT (only orphan-heal mutates it),
  and keep-ours could silently drop hand-authored tier edits regeneration
  cannot restore. Concurrent same-line edits to it still block via the gate's
  probe.

### GitHub runs no custom merge driver (merge queue, 2026-12-07)

The keep-ours driver lives in each clone's git config. GitHub never runs it: PR
mergeability and merge-group builds use git's text merge. Two PRs that both
regenerated a `merge=l9-generated` file therefore conflict ON GITHUB even though
they merge cleanly in a clone, and the merge queue ejects the second.

- Probe the way GitHub merges: `ops/autonomy/github_merge_probe.py` (no driver;
  `--ahead` builds the queue tip). `pr_board` and `stack_safe_merge` use it.
- `stack_safe_merge.py --queue` holds a PR that would conflict with the queue
  tip and names the blocking PR; an eject carries `eject_cause`.
- A generated-only conflict is repaired by
  `ops/autonomy/regen_refresh.py --repo <o/n> --pr <n>` (merge base, regenerate
  with the owning generators, validate, push the PR branch). Never by hand.
- `stack_safe_merge.py --train <pr>...` runs the whole loop to merged/stopped.
- `make pr` regenerates the Program Execution manifests when PE changed.

## Guardrail, not proof

The gate is a guardrail, not a correctness proof: rename/semantic conflicts
can slip past a clean merge-tree probe, and CI plus remediation remain the
final word. Disabling without justification is a violation.

<!-- generated-from: rules/53-pr-overlap-guardrail.mdc; do-not-edit -->
