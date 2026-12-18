# `make release` — front door to Core's release engine

The release engine and the release runner are Core's: `tools/l9_release`
(`plan` / `build` / `publish` / `verify`, declaration schema `l9.release/v1`) and
`.github/workflows/release-runner.yml` in Quantum-L9/l9-ci-core
(docs/RELEASING.md there). Cursor-Governance holds no engine code and never tags
or publishes. `make release` is only the operator's entry point to them, used
like `make pr`:

```bash
l9 release                 # Core engine `plan` (read-only): what would be released
l9 release DRY_RUN=1       # `plan` + reproducible `build`, locally; publishes nothing
l9 release DISPATCH=1      # dispatch the factory's release schedule for this repository
make -C "$HOME/.cursor-governance" release WS="$PWD" [DRY_RUN=1] [DISPATCH=1]
```

| Piece | Path |
|---|---|
| Make target | `ops/make/release.mk` (composed by `Repo.mk`; `release` is CONSUMER_SAFE) |
| Front door | `ops/scripts/l9_release.py` |
| Core pin | `ops/config/release-core.json` |
| Tests | `tests/ops/scripts/test_l9_release.py` |

## Core resolution

`ops/config/release-core.json` pins Core by exact commit, the way Cursor-Governance
pins every other Core tool (workflow `uses:` SHAs, `ops/ci_parity/tools.yaml`). The
front door fetches exactly that commit into
`${XDG_CACHE_HOME:-~/.cache}/l9-release/core/<sha>`, verifies `HEAD` and the presence
of `tools/l9_release`, and reuses the cache afterwards. A revision that is not
fetchable is a transport failure (exit 3); one that lacks the engine is refused
(exit 1). Re-pinning is a one-line change to `revision`.

## Modes

| Mode | What runs |
|---|---|
| default | `python -m tools.l9_release --workspace WS --repository <origin slug> plan` |
| `DRY_RUN=1` | `plan`, then `build --out … --scratch … --phases run` (Core runs the repository's make-v1 phases and two reproducible build rounds). Artifacts land in `${XDG_CACHE_HOME:-~/.cache}/l9-release/build/<owner>__<name>/<commit>/dist`, outside the workspace. |
| `DISPATCH=1` | `POST repos/Quantum-L9/l9-repo-template/actions/workflows/release-schedule.yml/dispatches` with `ref=main` and `inputs.repo=<origin slug>` over `gh api` (REST), then prints the run URL. That factory workflow calls Core's reusable `release-runner.yml` at a pinned Core commit; Core's runner is `workflow_call` only and is never dispatched directly (pin keys `runner_repository`, `runner_workflow`, `runner_input`, `runner_ref`). |

`DRY_RUN=1` and `DISPATCH=1` are exclusive. The engine runs with Core as its
working directory and with the governance invocation state removed from its
environment (`MAKEFLAGS`, `PYTHON`, `PYTHONPATH`, `VIRTUAL_ENV`, `UV_PROJECT`,
`UV_PROJECT_ENVIRONMENT`, …), so the released repository's own phases never see
the governance interpreter or uv project. The engine's own `plan` needs
`GH_TOKEN`/`GITHUB_TOKEN` for the Releases API; the front door passes the caller's
environment through and adds no credential.

Exit codes: the engine's (`0` done, `1` refused by a precondition, `2` tool,
transport or contract failure); the front door adds `1` for its own input checks and
`3` when Core cannot be fetched or the dispatch is refused.

## Publication

Publication is Core's release runner, under the authority Core configures for it
(the factory's existing `repo-birth` environment supplies the repo-birth App credential to Core's reusable runner; per-repository App token). `DISPATCH=1` asks it to
run; it does not grant or carry any publication authority itself. A repository
releases only once it carries a `.l9/release.json` that conforms to Core's
`l9.release/v1` (`tools/l9_release/release.schema.json` in Core).

## Release on merge (MC-A544)

`ops/autonomy/stack_safe_merge.py --run` dispatches the release of the
repository it just merged, through the same `dispatch` as `DISPATCH=1`
(`ops/autonomy/merge_release_dispatch.py`). After the merge is read back from
GitHub, it runs Core's `plan` (the pinned engine above) on the merge commit
and dispatches that one repository only when the plan says it is declared
(`.l9/release.json`) and the merge commit is an untagged version bump
(`create_tag` true). An undeclared repository, an already-tagged head, a version
that is not ahead of the latest release, or a plan that fails is not
dispatched. No other repository is planned or dispatched, no credential is
added beyond the caller's own `gh`, and nothing is scheduled.

A dispatch never fails or reverts the merge. Every outcome is one stderr line,
`RELEASE-DISPATCH slug=<owner/name> head=<merge commit> result=<dispatched|skipped|failed> run=<url>|reason=<why>`,
and the same record (`release_dispatch`) is part of the MERGED receipt.

**Gap: merges this tool does not make are not seen.** A merge through the
GitHub UI, through `stack_safe_merge.py --queue` (every repository in
`ops/config/merge-queue.json`, Cursor-Governance and `.github` among them), or
through GitHub auto-merge is not planned or dispatched. That includes the
binding engine's auto-merged proposals (MC-A543, Core `tools/l9_bindings`
`_auto_merge`, which enables GitHub's own auto-merge). Those are Gate core
bumps: they move Core pins in a workflow, not a version, so they are never
release preparation and a missed dispatch there loses nothing. Recovery for any
missed release-prep merge is `l9 release DISPATCH=1` from a checkout of that
repository.
