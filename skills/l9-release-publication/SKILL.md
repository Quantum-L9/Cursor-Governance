---
name: l9-release-publication
description: Release an L9 repository through Core's release runner via `make release` — check the preconditions (current registry member, `.l9/release.json`, merged to main), pass the mandatory `DRY_RUN=1` trial in a Python 3.12 Docker container, then `DISPATCH=1` and verify the tag and GitHub Release. Use when the operator asks to cut, ship or publish a release. Do not use for release notes, deployment, consumer rebinds, or pushing or moving a tag by hand.
disable-model-invocation: true
metadata:
  skill_schema: 1
  layer: control_plane
  role: skill_entrypoint
  tags: [l9, release, tag, publication, github, versioning, release-runner]
  owner: igor_beylin
  status: active
  version: "2.0.0"
  updated: "2026-12-09"
  license: Proprietary
---

# Release publication

## Purpose

Release one repository by asking Core's release runner to publish it, never by tagging
or creating a Release yourself. The runner releases whatever sits at the tip of the
repository's `main`. This skill:

1. checks that the runner will accept the repository;
2. proves the release builds in a trial run;
3. dispatches the runner;
4. verifies what it published.

The release engine (`tools/l9_release`, declaration schema `l9.release/v1`) and the
runner live in `Quantum-L9/l9-ci-core`, pinned by exact commit in
`ops/config/release-core.json`. The one entry point
is `make release` (`ops/make/release.mk`,
`docs/L9_RELEASE.md`), used in three steps:

| Step | Command | Effect |
|---|---|---|
| Plan | `l9 release` | engine plan, read-only |
| Trial | `l9 release DRY_RUN=1` | plan plus local build; publishes nothing |
| Dispatch | `l9 release DISPATCH=1` | dispatches Core's runner |

Cursor-Governance never tags or publishes.

## Activation boundary

Explicit invocation only: publishing is irreversible. Use it when the operator names a
repository and asks to cut, ship, publish or verify a release.

Do not use it for:

- drafting release notes;
- deploying to an environment;
- consumer rebinds (`skills/l9-memory-consumer-rebind`);
- registry publication;
- any request to push, move, delete or recreate a tag, including a major tag.

## Authority

1. The operator's latest instruction, naming the repository.
2. Core's release engine and runner at the pinned revision (`ops/config/release-core.json`).
3. The canonical repository registry, `Quantum-L9/.github`
   `semantics/repository_registry.yaml`, read by Core's registry reader
   (`tools/l9_release/runner.py`).
4. The repository's `.l9/release.json` (Core schema
   `tools/l9_release/release.schema.json`, `l9.release/v1`).
5. The output of `make release` and of the runner run.
6. `scripts/verify_release_tag.py` and `scripts/verify_github_release.py` output against
   the host.
7. `Unknown`. Inference never supplies a version, tag, SHA or publication claim.

## Preconditions

Check all three before the first `l9 release`. Report a failed precondition to the
operator as the blocker. Never work around it: do not add the repository to the
registry, write a `.l9/release.json`, or release a branch yourself.

- **(a) The repository is a `current` registry member.**
  - The runner releases only an owner's `lifecycle: current` members of `Quantum-L9/.github`
    `semantics/repository_registry.yaml`.
  - Archived or disabled members are excluded, and Core itself is never released.
  - Ask the runner itself, using Core's `members` command at the pinned revision (see
    Verification commands). `refused: … is not a current member` means stop.
- **(b) The repository carries `.l9/release.json` on `main`.**
  - The file conforms to Core's `l9.release/v1` (`tools/l9_release/release.schema.json`,
    documented in Core's `docs/RELEASING.md`).
  - Check with `git cat-file -e origin/main:.l9/release.json`. The engine's
    `refused: no .l9/release.json` says the same.
- **(c) What ships is `main`'s tip.**
  - The runner releases the tip of `main`, never a branch, a PR head or a local commit,
    so the change must be merged to `main` first.
  - Read the tip with `git ls-remote origin refs/heads/main`. Run the trial from a
    checkout whose `HEAD` is exactly that commit.

## Python 3.12 and the container

The release runner runs the engine on **Python 3.12**. The source is Core's
`.github/workflows/release-runner.yml`: both its discovery job and its release job set
`actions/setup-python` with `python-version: "3.12"` (lines 51-53 and 109-111 at the
pinned revision `499268ce`). Core's `pyproject.toml` only says
`requires-python = ">=3.11"`, so the 3.12 requirement is the runner's, not the package
metadata's.

The trial therefore runs inside a Docker container with Python 3.12, never on the host
interpreter. The image is the governance sandbox image from
`ops/scripts/docker_sandbox.py` `ensure`,
built with `--core-ref` set to the release pin's revision:

- **Base:** the official `python:<version>-slim`, pinned by registry digest.
- **Python version:** read from Core's own toolchain lock
  (`.github/actions/install-consumer-ci/toolchain-lock.json`, `"python": "3.12.14"` at
  the pinned revision).
- **Tools:** it carries `git` and `make`. The trial adds `uv` at the version Core's
  runner installs (`astral-sh/setup-uv` `version: "0.11.32"`, same workflow) for the
  `python-uv` adapter.

If `docker_sandbox.py ensure` fails, or Docker is unavailable on the surface, report
**BLOCKED** with its error. Never fall back to the host Python or any other interpreter.

## Sequence

1. **Bind the target.** Check out the repository at `main`'s tip (precondition (c)) and
   record that commit.
2. **Check preconditions (a) and (b).** Stop on the first failure and report it.
3. **Plan.** `make -C "$GOV" release WS=<checkout>` (`l9 release`) runs the engine's
   read-only `plan`. Read what it would release: version, tag and commit.
4. **Trial run (mandatory).** Run `make release DRY_RUN=1` inside the Python 3.12
   container (see Verification commands).
   - It runs `plan`, then `build`: the repository's phases and two reproducible build
     rounds. It publishes nothing.
   - It must exit 0, and its output is quoted in the report.
   - No `DISPATCH=1`, and no tag, without a passing trial run at the same `main` tip. If
     `main` moves after the trial, run the trial again.
5. **Dispatch.** `make -C "$GOV" release WS=<checkout> DISPATCH=1`.
   - It dispatches the factory's `release-schedule.yml` (`Quantum-L9/l9-repo-template`),
     which calls Core's reusable `release-runner.yml` for this one repository.
   - It prints the run URL.
   - It grants no publication authority; that authority belongs to Core's runner
     environment.
6. **Watch the run** to its conclusion. A job waiting on an environment approval is a
   **human step**: report the run URL, job, environment and required reviewer, then
   wait. Never approve on the operator's behalf.
7. **Verify after the runner.**
   - Run `scripts/verify_release_tag.py --remote <owner/name> --tag <tag> --kind any
     --peeled-commit <main tip> --require-remote`.
   - Then run `scripts/verify_github_release.py --remote <owner/name> --tag <tag>
     --peeled-commit <main tip>`.
   - Add `--major-tag <vN>` only when the repository's declaration maintains one.
   - Report `RELEASE_VERIFIED` only when both exit 0.
8. **Close out.** Report the trial output, the run URL, the tag, the Release URL and the
   commit. If there is a release issue, close it with the same facts.

## Stops

- A failed precondition (a), (b) or (c).
- A trial run that did not exit 0, or one run at a different commit than the one being
  dispatched.
- Docker or the sandbox image unavailable: **BLOCKED**, with no host-Python fallback.
- An environment approval: a human step; report it and wait.
- A failed runner run: report its run URL and failing job. Do not re-dispatch without
  the operator's order.
- `MISMATCH` or `TRANSPORT_BLOCKED` from a verifier: stop and report.
- Pushing a tag, creating a GitHub Release, or moving a major tag yourself: never. The
  runner owns them.

## Verification commands

Run host-side commands with the governance locked venv. The trial runs only in the
container.

```bash
GOV="$HOME/.cursor-governance"; GOV_PY="$GOV/.venv/bin/python"  # locked venv
SKILL_DIR="$GOV/skills/l9-release-publication"
WS=<absolute path of a checkout at main's tip>
CORE_REV="$("$GOV_PY" -c 'import json,sys;print(json.load(open(sys.argv[1]))["revision"])' "$GOV/ops/config/release-core.json")"

# (c) main's tip, and the checkout is at it
git -C "$WS" ls-remote origin refs/heads/main
git -C "$WS" rev-parse HEAD
# (b) the declaration is on main
git -C "$WS" fetch origin main && git -C "$WS" cat-file -e origin/main:.l9/release.json

# The Python 3.12 image, from the pinned Core's toolchain lock (exit non-zero: BLOCKED)
"$GOV_PY" "$GOV/ops/scripts/docker_sandbox.py" ensure --core-ref "$CORE_REV" --json > "$HOME/.l9/release-sandbox.json"
IMAGE="$("$GOV_PY" -c 'import json,sys;print(json.load(open(sys.argv[1]))["image_tag"])' "$HOME/.l9/release-sandbox.json")"
CA="$("$GOV_PY" -c 'import json,sys;print(json.load(open(sys.argv[1]))["runner_ca_bundle"] or "")' "$HOME/.l9/release-sandbox.json")"
CA_ARGS=(); [ -n "$CA" ] && CA_ARGS=(-v "$CA:/etc/l9-ca.crt:ro" -e SSL_CERT_FILE=/etc/l9-ca.crt -e GIT_SSL_CAINFO=/etc/l9-ca.crt -e PIP_CERT=/etc/l9-ca.crt)

# (a) Core's runner decides membership, at the pinned Core
CORE_DIR="$(mktemp -d)"
git -C "$CORE_DIR" init -q && git -C "$CORE_DIR" fetch -q --depth 1 https://github.com/Quantum-L9/l9-ci-core "$CORE_REV" && git -C "$CORE_DIR" checkout -q --detach FETCH_HEAD
docker run --rm --network host -v "$CORE_DIR:$CORE_DIR:ro" "${CA_ARGS[@]}" \
  -e GH_TOKEN -e HTTPS_PROXY -e https_proxy -e NO_PROXY -w "$CORE_DIR" \
  --entrypoint python3 "$IMAGE" -m tools.l9_release.runner members --owner <owner> --repository <name>

# Plan (read-only)
make -C "$GOV" release WS="$WS"

# Trial run: the same `make release DRY_RUN=1` entry point, inside the Python 3.12 container
docker run --rm --network host -v "$WS:$WS" -v "$GOV:$GOV:ro" "${CA_ARGS[@]}" \
  -e GH_TOKEN -e HTTPS_PROXY -e https_proxy -e NO_PROXY -e XDG_CACHE_HOME=/tmp/l9-cache \
  -w "$GOV" --entrypoint sh "$IMAGE" -c \
  'git config --global --add safe.directory "*" \
   && pip install --quiet --root-user-action=ignore --disable-pip-version-check uv==0.11.32 \
   && make release PYTHON=python3 WS="$0" DRY_RUN=1' "$WS"

# Dispatch, only after the trial passed at this same main tip
make -C "$GOV" release WS="$WS" DISPATCH=1

# After the runner
"$GOV_PY" "$SKILL_DIR/scripts/verify_release_tag.py" --remote <owner/name> --tag <tag> --kind any --peeled-commit <sha> --require-remote
"$GOV_PY" "$SKILL_DIR/scripts/verify_github_release.py" --remote <owner/name> --tag <tag> --peeled-commit <sha> [--major-tag <vN>]
```

Notes on the trial command:

- Both trees are mounted at their real absolute paths, so a git worktree's `.git` file
  still resolves.
- `--network host` and the proxy variables reach a host-side HTTPS proxy. The sandbox's
  CA bundle is mounted only when the surface has one.
- `GH_TOKEN` passes through from the environment. Never paste a token.
- The `node-npm` adapter needs Node, which the sandbox image does not carry. Report
  BLOCKED rather than building on the host.

Exit codes:

| Command | Codes |
|---|---|
| `make release` | The engine prints its own: `0` done, `1` refused by a precondition, `2` tool, transport or contract failure. The front door adds `3` when Core cannot be fetched or the dispatch is refused. `make` itself exits `2` on any recipe failure, so read the `l9 release` / `l9-release` lines. |
| `verify_release_tag` | `0` MATCH, `1` MISMATCH, `2` REMOTE_ABSENT, `3` TRANSPORT_BLOCKED |
| `verify_github_release` | `0` RELEASE_VERIFIED, `1` MISMATCH, `2` RELEASE_ABSENT, `3` TRANSPORT_BLOCKED |

## After use

This pack was compiled by `skills/l9-skill-compiler` through `extract_expertise` and the
compiler's `enforcement-gates`.
[skill_intelligence_report.yaml](skill_intelligence_report.yaml) records activation,
heuristics and failure controls; it is not publication authority.

When a run misses or false-triggers, or the operator corrects a step:

1. change the smallest step;
2. add a regression test under `tests/skills/l9_release_publication/`;
3. rerun `validate_skill_pack.py` and `validate_exemplary_skill.py` from
   `skills/l9-skill-compiler/scripts/`.
