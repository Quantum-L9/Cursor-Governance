<!-- L9_META
l9_schema: 1
parent: l9-pr-remediation
layer: reference
role: merge_queue
tags: [pr, converge, merge-queue, merge-train]
owner: igor_beylin
status: active
version: 1.0.0
updated: 2026-12-18
/L9_META -->

# Merge Queue (Converge step 10)

**Load condition.** `runtime/MANIFEST.yaml` `optional_load.merge_queue`: the base branch's rules carry `merge_queue`. Moved out of [hot-path.md](hot-path.md) step 10 at pack 6.1.0; a base without the rule never loads it and keeps `stack_safe_merge.py --run`.

When the base branch's rules carry `merge_queue`, the same executor enqueues instead of merging directly, and a set of PRs goes in one batch call, not PR by PR: take every PR in `merge_now` whose board is `merge` at its live head, and run ONE `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo {owner}/{repo} --queue {n}@{head} ...` in `merge_order` (bottom-up). It enqueues each PR, accepts it only when GitHub shows it queued at the granted head (otherwise disarms it: auto-merge is never left armed), then watches the set. The last output line is the run's status: `QUEUED`, `MERGED`, `REFUSED <reason>` or `DEQUEUE_UNSUPPORTED`. `MERGED` carries `merge_commit_sha` and `merged_by` read back from GitHub; `EJECTED` → back to remediation, then re-enqueue once green; a head that moves while queued is dequeued and reported MERGE_PENDING. A dequeue is never assumed: when GitHub still shows the PR queued after the dequeue call, the tool reports `DEQUEUE_UNSUPPORTED` (non-zero), and `UNBOUND_QUEUE_ENTRY` (exit 5) means no further enqueue runs for that repository until it leaves the queue. Unknown queue membership is unknown, never "withdrawn". A queue whose method would squash a stack parent refuses that parent with the reason, as the direct path does. While a PR is queued: never push to its branch (a push ejects the entry; `make pr` refuses it), and a `BEHIND` head is `board=wait` — the queue rebuilds the merge group, so do not catch it up by hand. A base without the rule keeps `--run`, byte-identical to today. Before enqueuing, `--queue` probes each PR against the queue tip the way GitHub merges (no custom merge driver: `ops/autonomy/github_merge_probe.py`); a PR that would collide with an entry ahead is held `MERGE_PENDING` with `held: true`, the blocking PR and the paths, instead of being enqueued and ejected. An `EJECTED` record carries `eject_cause` (`conflict`, `check_failed`, `no_visible_cause`, `undetermined`); `--requeue N` unblocks a same-head `conflict`/`check_failed` removal and re-enqueues `no_visible_cause` up to N times. A conflict that is generated-only is repaired with `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/regen_refresh.py" --repo {owner}/{repo} --pr {n}`, never by hand. Where no per-head grant is required (merge authority disabled, or every PR routine), `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo {owner}/{repo} --train {n} ...` runs board, refresh, enqueue and eject handling to merged or stopped. `--queue` and `--train` are batch forms of the one executor, not a second merge route. [merge-advise.md](merge-advise.md).
