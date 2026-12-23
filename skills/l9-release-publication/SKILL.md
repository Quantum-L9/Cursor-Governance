---
name: l9-release-publication
description: Release an L9 repository. Preferred path for enrolled repositories is Core's release engine through the `make release` front door - check enrollment, version and dated changelog, pass the mandatory `DRY_RUN=1` trial in a Python 3.12 container, then `DISPATCH=1` and verify the exact remote release. Legacy repository workflows only where applicable. Use for a release request or a CTO-delegated release. Not for release notes, deployment, consumer rebinds, or tagging by hand.
disable-model-invocation: true
metadata:
  skill_schema: 1
  layer: control_plane
  role: skill_entrypoint
  tags: [l9, release, tag, publication, github, versioning, release-runner]
  owner: igor_beylin
  status: active
  version: "2.1.0"
  updated: "2026-12-09"
  license: Proprietary
---

# Release publication

## Purpose

Release one repository by asking Core's release runner to publish it, never by tagging
or creating a Release yourself. The runner releases whatever sits at the tip of the
repository's `main`.

For an enrolled repository, the preferred path, this skill:

1. checks enrollment, the version and the dated changelog;
2. qualifies the release in a trial run;
3. dispatches the runner;
4. verifies exactly what it published.

A repository that is not enrolled, or whose release is held on a receipt gate, keeps
its own workflow (see Legacy repository workflows).

The release engine (`tools/l9_release`, declaration schema `l9.release/v1`) and the
runner live in `Quantum-L9/l9-ci-core`, pinned by exact commit in
`ops/config/release-core.json`. The one entry point is `make release`
(`ops/make/release.mk`, `docs/L9_RELEASE.md`):

| Step | Command | Effect |
|---|---|---|
| Plan | `l9 release` | engine plan, read-only |
| Trial | `l9 release DRY_RUN=1` | plan plus local build; publishes nothing |
| Dispatch | `l9 release DISPATCH=1` | dispatches Core's runner |

Cursor-Governance never tags or publishes. Core's own policy is in Core's
`docs/RELEASING.md`.

## Activation boundary

Explicit invocation only, because publishing is irreversible. Use it when:

- the operator names a repository and asks to cut, ship, publish or verify a release;
- a CTO ASSIGN delegates a release that relays the operator's order for a named
  repository.

Do not use it for:

- drafting release notes;
- deploying to an environment;
- consumer rebinds (`skills/l9-memory-consumer-rebind`);
- npm or PyPI registry publication;
- any request to push, move, delete or recreate a tag, including a major tag.

## Authority

1. The operator's latest instruction naming the repository, directly or relayed
   verbatim in a CTO ASSIGN. It is the only publication authority.
2. Core's release engine and runner at the pinned revision (`ops/config/release-core.json`).
3. The canonical repository registry: `Quantum-L9/.github`
   `semantics/repository_registry.yaml`, read by Core's registry reader
   (`tools/l9_release/runner.py`).
4. The repository's `.l9/release.json` (Core schema
   `tools/l9_release/release.schema.json`, `l9.release/v1`), its version authority and
   its CHANGELOG.
5. The output of `make release` and of the runner run.
6. The output of `scripts/verify_release_tag.py` and `scripts/verify_github_release.py`
   against the host.
7. `Unknown`. Inference never supplies a version, tag, SHA or publication claim.

Immutable release-tag protection holds on every path:

- An exact tag `vX.Y.Z` that exists is never moved, deleted or recreated.
- A major tag only ever moves forward, and only Core's engine moves it.

## Preconditions

Check all three before the first `l9 release`. Together they are enrollment, the
runner's acceptance and what ships. A failed one is reported to the operator as the
blocker. Never work around it: do not add the repository to the registry, write a
`.l9/release.json`, or release a branch yourself.

If (a) or (b) fails and the repository has its own release workflow, the request is a
legacy release (see Legacy repository workflows): say which precondition failed and
why that route applies.

- **(a) Enrollment: the repository is a `current` registry member.**
  - The runner releases only an owner's `lifecycle: current` members of
    `Quantum-L9/.github` `semantics/repository_registry.yaml`.
  - Archived or disabled members are excluded, and Core itself is never released.
  - Ask the runner itself, using Core's `members` command at the pinned revision (see
    Verification commands). `refused: … is not a current member` means stop.
- **(b) Enrollment: the repository carries a valid `.l9/release.json` on `main`.**
  - It conforms to Core's `l9.release/v1` (`tools/l9_release/release.schema.json`).
  - The document is closed. All four fields are required: `adapter` (`python-uv` or
    `node-npm`), `version_authority`, `changelog` and `major_tag`. An unknown field,
    another schema or a mismatched authority fails closed.
  - Check presence with `git cat-file -e origin/main:.l9/release.json`. The engine's
    `plan` validates the contents, and `refused: no .l9/release.json` means the
    repository is not enrolled.
- **(c) What ships is `main`'s tip.**
  - The runner releases the tip of `main` at run time, never a branch, a PR head or a
    local commit, so the change must be merged to `main` first.
  - Read the tip with `git ls-remote origin refs/heads/main`. Run the trial from a
    checkout whose `HEAD` is exactly that commit.
  - Dispatch right after the version bump merges, so the tag lands on the bump commit.

## Version authority and changelog

- **Version authority.** The version comes from the adapter's one version source,
  which `version_authority` must name:
  - `pyproject.toml` `[project].version` (static) for `python-uv`;
  - `package.json` `version` for `node-npm`.

  It is a consistency assertion, not a choice. A mismatch is refused.
- **Version grammar.** Strict SemVer core `MAJOR.MINOR.PATCH`, with no leading zeros
  and no prerelease or build metadata. The exact tag is `vX.Y.Z`; the major tag is
  `vX`.
- **Monotonic.** When the exact tag is absent, the version must be strictly greater
  than every existing `vX.Y.Z` tag, otherwise the release is refused. Report the
  refusal; never choose a version for the operator.
- **Dated changelog.** Whenever work is pending, the file named by `changelog` must
  carry a dated section for the version at the released commit: `## X.Y.Z - YYYY-MM-DD`
  (`## [X.Y.Z] - YYYY-MM-DD` is also accepted). The Release notes come from that
  section. A missing section is a precondition failure. Add it through a PR to `main`,
  never at release time.

## Existing release and major-tag policy

The engine's `plan` decides each side effect on its own, so a rerun after a partial
publication finishes only what is missing:

| Side effect | Pending when |
|---|---|
| exact tag `vX.Y.Z` | it is absent remotely |
| GitHub Release | it is absent for the exact tag |
| assets | there is no Release, or the Release has no `SHA256SUMS` yet |
| major tag `vX` (`major_tag: true`) | absent (create), or at an older version (advance) |

The policy around those side effects:

- An exact tag that already exists **at another commit** means "nothing to release". It
  is not an error and not a reason to move the tag.
- The engine creates the exact tag create-only and never replaces an existing asset.
- A major tag at the same version is held. A major tag ahead of this version refuses
  the release.
- The engine advances the major tag only with a lease bound to the SHA it read. The
  agent never moves a major tag.

## Python 3.12 and the container

The release runner runs the engine on **Python 3.12**. The sources, at the pinned
revision `c11817bc`:

- Core's `.github/workflows/release-runner.yml` sets `actions/setup-python` with
  `python-version: "3.12"` in its discovery job (line 99) and `python-version: "3.12.14"`
  in its release job (line 171). The release job's selection is a copy of Core's
  toolchain lock (the workflow comment above line 171).
- Core's `pyproject.toml` requires `requires-python = ">=3.12"` (line 5).

The trial therefore runs inside a Docker container with Python 3.12, never on the host
interpreter. The image is the governance sandbox image from
`ops/scripts/docker_sandbox.py` `ensure`, built with `--core-ref` set to the release
pin's revision:

- **Base:** the official `python:<version>-slim`, pinned by registry digest.
- **Python version:** read from Core's own toolchain lock
  (`.github/actions/install-consumer-ci/toolchain-lock.json`, `"python": "3.12.14"` at
  the pinned revision).
- **Tools:** it carries `git` and `make`. The trial adds `uv` at the version Core's
  runner installs (`astral-sh/setup-uv` `version: "0.13.8"`, line 174, the same value as
  the lock's `"uv"`) for the `python-uv` adapter. The make-v1 phases' stamped `uv.toml`
  refuses any other uv.

If `docker_sandbox.py ensure` fails, or Docker is unavailable on the surface, report
**BLOCKED** with its error. Never fall back to the host Python or any other interpreter.

## Sequence (enrolled repository)

1. **Bind the target.** Check out the repository at `main`'s tip (precondition (c)) and
   record that commit.
2. **Check enrollment** with preconditions (a) and (b). Stop on the first failure and
   report it, or take the legacy route where it applies.
3. **Plan.** `make -C "$GOV" release WS=<checkout>` (`l9 release`) runs the engine's
   read-only `plan`.
   - Read the version, the tag, the commit and each pending side effect.
   - Check the version authority, the monotonic version and the dated changelog
     section.
   - "Nothing pending" means there is nothing to release. Report that and stop.
4. **Trial run (mandatory).** Run `make release DRY_RUN=1` inside the Python 3.12
   container (see Verification commands). This qualifies the release.
   - It runs `plan`, then `build`: the repository's make-v1 phases
     (`setup validate check test`) in a clean clone, and two reproducible build rounds
     that must be byte-identical. It publishes nothing.
   - It must exit 0, and its output is quoted in the report.
   - No `DISPATCH=1`, and no tag, without a passing trial run at the same `main` tip. If
     `main` moves after the trial, run the trial again.
5. **Dispatch (authorized).** Dispatch only on the operator's order for this repository
   (Authority 1): `make -C "$GOV" release WS=<checkout> DISPATCH=1 WAIT=1`.
   - It dispatches the factory's `release-schedule.yml` (`Quantum-L9/l9-repo-template`),
     which calls Core's reusable `release-runner.yml` for this one repository.
   - It prints the run URL. `WAIT=1` follows that run and exits non-zero unless it
     succeeds (4: the run failed; 5: still running after `L9_RELEASE_WAIT_S`, default
     9000 s). A build can outlast one tool call: run it in the background, or
     dispatch without `WAIT=1` and read the run by its URL.
   - It grants no publication authority; that authority belongs to Core's runner
     environment.
   - Dispatch once per release commit. A rerun needs a new order.
6. **Watch the run** to its conclusion. A job waiting on an environment approval
   (Core's `release-runner` environment, deployable from `main` only, or the factory's
   `repo-birth` environment) is a **human step**:
   - report the run URL, the job, the environment and the required reviewer;
   - wait for the operator.

   Never approve on the operator's behalf. A failure at token minting means the
   environment's secrets are missing; report it as an operator setup blocker.
7. **Verify exactly, after the runner.**
   - The engine's `publish` ends with its own `verify`: it re-downloads every asset,
     checks `SHA256SUMS`, and checks that the exact tag peels to the commit.
   - Confirm it on the host with `scripts/verify_release_tag.py --remote <owner/name>
     --tag <tag> --kind any --peeled-commit <main tip> --require-remote`.
   - Then run `scripts/verify_github_release.py --remote <owner/name> --tag <tag>
     --peeled-commit <main tip>`, adding `--major-tag <vN>` when `major_tag` is true.
   - Report `RELEASE_VERIFIED` only when both exit 0.
8. **Deployment is a separate result.** A repository with `.l9/deployment.yaml` has a
   tag workflow that builds the image and sends a deploy request to
   `Quantum-L9/l9-deploy`. That workflow ends when GitHub accepts the request, so a
   green release run and `RELEASE_VERIFIED` say nothing about the host.
   - This skill does not deploy, approve a deployment or run a host command.
   - Report deployment as `DEPLOY_REQUESTED`, with the tag workflow's run URL, and
     never as deployed. The host result belongs to l9-deploy.
9. **Close out.** Report the trial output, the run URL, the tag, the Release URL and the
   commit. If there is a release issue, close it with the same facts.

## Legacy repository workflows

Use a repository's own release workflow only where the preferred path does not apply.
That is:

- the repository is not enrolled (precondition (a) or (b) fails) and has its own
  release workflow; or
- its release is held on a receipt gate, a release the repository admits only through
  its own merged receipt.

For example, `Quantum-L9/l9-graphiti-memory` publishes through its own
`.github/workflows/release.yml`. That workflow is a `workflow_dispatch` that takes
`version` and the receipt's `admitted_commit`, and it refuses unless a merged receipt
`docs/receipts/l9-memory-release-<version>.md` admits that version at that commit.

Then:

1. Say in the report why the legacy route applies: which precondition failed, or which
   receipt gate holds the release.
2. Follow that repository's release documentation. Its gate is the qualification step:
   for a receipt gate, the merged receipt and the workflow's own receipt check. The
   container trial applies once the repository is enrolled.
3. Dispatch its workflow only on the operator's order, over REST:
   `gh api -X POST repos/<owner>/<name>/actions/workflows/<file>/dispatches -f ref=main
   -f "inputs[<name>]=<value>"`, with the input values taken from the admitting record.
4. Watch the run, report environment approvals as human steps, and verify with the same
   two verifiers.

The agent still never pushes, moves or recreates a tag and never creates a Release by
hand: the workflow owns them. If the repository has neither enrollment nor a release
workflow, stop and report that it cannot release yet.

## Stops

- A failed precondition (a), (b) or (c) with no applicable legacy route.
- A version that is not monotonic, a version authority that does not match, or a
  missing dated changelog section.
- A trial run that did not exit 0, or one run at a different commit than the one being
  dispatched.
- Docker or the sandbox image unavailable: **BLOCKED**, with no host-Python fallback.
- No operator order for this repository: no dispatch.
- An environment approval: a human step; report it and wait.
- A failed runner run: report its run URL and failing job. Do not re-dispatch without
  the operator's order.
- `MISMATCH` or `TRANSPORT_BLOCKED` from a verifier: stop and report.
- Pushing a tag, creating a GitHub Release, or moving a major tag yourself: never. The
  runner, or the legacy workflow, owns them.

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
   && pip install --quiet --root-user-action=ignore --disable-pip-version-check uv==0.13.8 \
   && make release PYTHON=python3 WS="$0" DRY_RUN=1' "$WS"

# Dispatch, only on the operator's order and after the trial passed at this same main tip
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
