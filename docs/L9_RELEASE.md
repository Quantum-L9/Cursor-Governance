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
l9 release DISPATCH=1 WAIT=1          # ...and follow that run to its conclusion
# did its deploy run it on its host, unchanged since?
l9 release DEPLOY_RESULT=v1.2.3 [WAIT=1] [DEPLOY_ENV=staging]
make -C "$HOME/.cursor-governance" release WS="$PWD" [DRY_RUN=1] [DISPATCH=1] [WAIT=1]
```

| Piece | Path |
|---|---|
| Make target | `ops/make/release.mk` (composed by `Repo.mk`; `release` is CONSUMER_SAFE) |
| Front door | `ops/scripts/l9_release.py` |
| Core and runner coordinates | `ops/config/release-core.json` |
| Tests | `tests/ops/scripts/test_l9_release.py` |

## Core resolution

Local stages run the engine at the exact Core commit real releases run at. The front
door reads it from the `uses:` of the factory's release schedule (`runner_repository`,
`runner_workflow` in `ops/config/release-core.json`), which Core's binding engine moves.
`python ops/scripts/l9_release.py --core-revision` prints it. When the schedule cannot be
read, the front door says so and uses the recorded `revision` instead, which may plan
differently.

It fetches exactly that commit into `${XDG_CACHE_HOME:-~/.cache}/l9-release/core/<sha>`,
verifies `HEAD` and the presence of `tools/l9_release`, and reuses the cache afterwards.
A revision that is not fetchable is a transport failure (exit 3); one that lacks the
engine is refused (exit 1).

## Modes

| Mode | What runs |
|---|---|
| default | `python -m tools.l9_release --workspace WS --commit HEAD --repository <origin slug> plan` |
| `DRY_RUN=1` | `plan`, then `build --out … --scratch … --phases run` with `--commit` set to the commit that plan names (Core runs the repository's make-v1 phases and two reproducible build rounds). Artifacts land in `${XDG_CACHE_HOME:-~/.cache}/l9-release/build/<owner>__<name>/<commit>/dist`, outside the workspace. |
| `DISPATCH=1` | `POST repos/Quantum-L9/l9-repo-template/actions/workflows/release-schedule.yml/dispatches` with `ref=main` and `inputs.repo=<origin slug>` over `gh api` (REST), then prints the run URL. That factory workflow calls Core's reusable `release-runner.yml` at a pinned Core commit; Core's runner is `workflow_call` only and is never dispatched directly (pin keys `runner_repository`, `runner_workflow`, `runner_input`, `runner_ref`). |
| `DEPLOY_RESULT=<tag>` | Read-only. Finds the `Quantum-L9/l9-deploy` run titled for that tag and environment (`DEPLOY_ENV`, default `production`), checks the receipt it left against its own digest and prints the host, version, image and run. |

`WAIT=1` follows the dispatched run, or the deploy, for up to `L9_RELEASE_WAIT_S` seconds
(default 9000).

`DRY_RUN=1`, `DISPATCH=1` and `DEPLOY_RESULT` are exclusive. The engine runs with Core as its
working directory and with the governance invocation state removed from its
environment (`MAKEFLAGS`, `PYTHON`, `PYTHONPATH`, `VIRTUAL_ENV`, `UV_PROJECT`,
`UV_PROJECT_ENVIRONMENT`, …), so the released repository's own phases never see
the governance interpreter or uv project. The engine's own `plan` needs
`GH_TOKEN`/`GITHUB_TOKEN` for the Releases API; the front door passes the caller's
environment through and adds no credential.

Exit codes: the engine's (`0` done, `1` refused by a precondition, `2` tool,
transport or contract failure). The front door adds:

| Code | Meaning |
|---|---|
| `1` | its own input checks, or a tag that declares no host |
| `3` | Core, the dispatch or a GitHub read failed |
| `4` | the followed run failed, or the release is not proven to run on its host |
| `5` | it has not finished yet |

`make` itself exits `2` on any recipe failure, so read the `l9 release` line.

## Deploy result

A repository with `.l9/deployment.yaml` is deployed from its release tag: a workflow of
its own builds the image and asks `Quantum-L9/l9-deploy` to deploy it. It normally starts
on the tag by itself; where it does not, it is started on the tag once (step 8 of skill
`l9-release-publication`). It ends when GitHub accepts the request, so it says nothing
about the host. `DEPLOY_RESULT` prints one of:

- `DEPLOYED` (exit 0): the tag's last deploy succeeded, and its receipt shows the tag's
  commit, the released image running and, where the contract names a version field, this
  version reported by the service. No later deploy or rollback run can have changed that
  host. It is what l9-deploy saw at the time shown as `checked`, not a new look at the host.
- `DEPLOY PENDING` (exit 5): the tag workflow, a staging deploy before it, the deploy, or
  another run that may change the host is not finished.
- `DEPLOY NOT VERIFIED` (exit 4): what failed, what it left on the host, and the run.

A later deploy or rollback counts as a change unless something proves otherwise: its title
names another product, environment or deploy, its job on the host ran in none of its
attempts, or its receipt is for another product or older. A rollback leaves no such receipt.
When that cannot be read, the answer is not `DEPLOYED`.

While it waits, `WAIT=1` asks again after a read that got lost or hit a rate limit, and says
so. Any other refusal (401, 403 or 404) ends the wait at once with exit 3. GitHub deletes
receipts after a while. From then on the deploy cannot be proven: the command names the run
that has no receipt and ends with exit 4.

An empty `DEPLOY_RESULT=` is refused. l9-deploy titles its runs since
Quantum-L9/l9-deploy#190. Older runs all share one generic title and cannot be looked up by
tag.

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
GitHub, it runs Core's `plan` (the same engine as above) on the merge commit
and dispatches that one repository only when the plan says it is declared
(`.l9/release.json`) and its version is untagged (`create_tag` true), and only
when the commit the merge was made on did not have that version waiting: the
merge brought the version, or what the engine needs to release it (its dated
changelog section, a valid `.l9/release.json`). Before such a merge it looks for the
recorded approval of that version (CANONICAL_LAW §6.2.25, §6.2.27) and merges only when
one covers it. An undeclared repository, an
already-tagged head, or a version that is not ahead of the latest release is not
dispatched, nor is a pull request that was merged before this call. A plan that
fails starts nothing either, and the record says `failed`; it says so too when
nobody can tell whether this call made the merge. No other repository is planned
or dispatched, no credential is added beyond the caller's own `gh`, and nothing
is scheduled.

A repository that releases only through its own merged receipt
(`RECEIPT_GATED` in `ops/scripts/l9_release.py`, today `Quantum-L9/l9-graphiti-memory`)
is skipped too, and `l9 release DISPATCH=1` refuses it: Core's runner reads no receipt,
so it would tag without one. The trial, `DRY_RUN=1`, works there as elsewhere.

A version that was already waiting on the commit the merge was made on is
skipped. Its release is still running (the engine tags only after its build), it
stopped, or nobody asked for it yet, and it may deploy to production. An
unrelated merge does not start it: `l9 release DISPATCH=1` does, when no run for
it is under way.

A release that stopped after its tag is skipped as well: the reason then says that
its GitHub Release is not complete and that "it is not resumed". That is only this
step's view, which holds one commit: `l9 release DISPATCH=1` finishes it where Core
can resume it.

A dispatch never fails or reverts the merge. Every outcome is one stderr line,
`RELEASE-DISPATCH slug=<owner/name> head=<merge commit> result=<dispatched|skipped|failed> run=<url>|reason=<why>`,
and the same record (`release_dispatch`) is part of the MERGED receipt.

**Gap: merges this tool does not make are not seen.** A merge through the
GitHub UI, through a merge queue, or through GitHub auto-merge is not planned
or dispatched. `ops/config/merge-queue.json` names the repositories meant to
have a queue, Cursor-Governance and `.github` among them. While GitHub reports
no queue for one of them, `--run` merges it directly and does dispatch its
release: there, merging a version bump starts the release. The gap includes the
binding engine's auto-merged proposals (MC-A543, Core `tools/l9_bindings`
`_auto_merge`, which enables GitHub's own auto-merge). Those are Gate core
bumps: they move Core pins in a workflow, not a version, so they are never
release preparation and a missed dispatch there loses nothing. Recovery for any
missed release-prep merge is `l9 release DISPATCH=1` from a checkout of that
repository.
