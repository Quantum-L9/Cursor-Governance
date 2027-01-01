---
name: l9-release-publication
description: Release an L9 repository and prove it runs on the host it declares - check enrollment, version, dated changelog and host, pass the mandatory `DRY_RUN=1` trial in a Python 3.12 container, `DISPATCH=1` Core's release engine, verify the remote release and read its deploy with `DEPLOY_RESULT`. Legacy repository workflows only where applicable. Use for a release or deploy request or a CTO-delegated release. Not for release notes, undeclared hosts, consumer rebinds, or tagging by hand.
disable-model-invocation: true
metadata:
  skill_schema: 1
  layer: control_plane
  role: skill_entrypoint
  tags: [l9, release, tag, publication, github, versioning, release-runner]
  owner: igor_beylin
  status: active
  version: "3.1.1"
  updated: "2027-01-01"
  license: Proprietary
---

# Release publication

## Purpose

Release one repository by asking Core's release runner to publish it, never by tagging
or creating a Release yourself. The runner releases whatever sits at the tip of the
repository's `main`.

A repository that declares a host in `.l9/deployment.yaml` is deployed from its release
tag. A workflow of its own, the one that uses Core's `container-release`, builds the
image and requests the deploy, and `Quantum-L9/l9-deploy` carries it out. This skill
has no other deploy command.

For an enrolled repository, the preferred path, this skill:

1. checks enrollment, the version, the dated changelog and the host;
2. qualifies the release in a trial run;
3. dispatches the runner;
4. verifies exactly what it published;
5. proves the release is running on its host, when the repository declares one.

A repository that is not enrolled, or whose release is held on a receipt gate, keeps
its own workflow (see Legacy repository workflows).

The release engine (`tools/l9_release`, declaration schema `l9.release/v1`) and the
runner live in `Quantum-L9/l9-ci-core`. The front door runs the engine at the exact
commit real releases run, which it reads from the factory's release schedule;
`ops/config/release-core.json` records the fallback it announces when that cannot be
read. The one entry point is `make release` (`ops/make/release.mk`,
`docs/L9_RELEASE.md`):

| Step | Command | Effect |
|---|---|---|
| Plan | `l9 release` | engine plan, read-only |
| Trial | `l9 release DRY_RUN=1` | plan plus local build; publishes nothing |
| Dispatch | `l9 release DISPATCH=1` | dispatches Core's runner |
| Deploy result | `l9 release DEPLOY_RESULT=<tag>` | read-only: does that release run on its host? |

Cursor-Governance never tags or publishes. Core's own policy is in Core's
`docs/RELEASING.md`.

## Activation boundary

Explicit invocation only, because publishing is irreversible. Use it when:

- the operator names a repository and asks to cut, ship, publish, deploy or verify a
  release, or asks whether a release runs on its host;
- a CTO ASSIGN delegates a release that relays the operator's order for a named
  repository, or names the repository under the operator's general order (Authority 1).

Do not use it for:

- drafting release notes;
- deploying to a host the repository does not declare, or a rollback outside Rollback;
- consumer rebinds (`skills/l9-memory-consumer-rebind`);
- npm or PyPI registry publication;
- any request to push, move, delete or recreate a tag, including a major tag.

## Authority

1. The operator's latest instruction naming the repository, and the host when it is to
   be deployed, directly or in a CTO ASSIGN that quotes the operator's words and their
   date (CANONICAL_LAW §6.2.25 item 1). It is the only publication authority. It covers
   that one release until it is verified, the repeats under Repeating safely included.
   Another repository or host needs a new instruction, except under **a general order**:
   one the operator typed, not limited to one product (CANONICAL_LAW §6.2.28). It covers the
   qualified releases in its scope that the master CTO named in a CTO ASSIGN (product,
   version, host, the operator's words and date), or, without a master, the session that
   received it. Nobody else adds one. It lifts no freeze, exclusion or pause, and ends when
   §6.2.28 item 3 says: with its window or set, and after 24 hours at the latest.
2. Core's release engine and runner at the revision releases run at.
3. The repository's `.l9/release.json` (Core schema
   `tools/l9_release/release.schema.json`, `l9.release/v1`), its version authority and
   its CHANGELOG.
4. The repository's `.l9/deployment.yaml`: the only host it can be deployed to.
5. The output of `make release` and of the runner run.
6. The output of `scripts/verify_release_tag.py` and `scripts/verify_github_release.py`
   against GitHub, and of `DEPLOY_RESULT` for the host.
7. `Unknown`. Inference never supplies a tag, a SHA, or a publication or deploy claim.

Immutable release-tag protection holds on every path:

- An exact tag `vX.Y.Z` that exists is never moved, deleted or recreated.
- A major tag only ever moves forward, and only Core's engine moves it.

## Preconditions

Check all four before the first `l9 release`. Together they are enrollment, the
runner's acceptance, what ships and where it runs. A failed one is reported to the
operator as the blocker. Never work around it: do not edit the registry, write a
`.l9/release.json`, or release a branch yourself.

If (a) or (b) fails and the repository has its own release workflow, the request is a
legacy release (see Legacy repository workflows): say which precondition failed and
why that route applies.

- **(a) Enrollment: nothing excludes the repository.**
  - Its own declaration (b) enrolls it. It needs no registry entry.
  - The runner excludes Core itself, an archived or disabled repository, one its
    release App cannot read, and one that `Quantum-L9/.github`
    `semantics/repository_registry.yaml` marks `superseded` or `retired`.
  - It decides this in its discovery job, before it changes anything, and names the
    reason there. That reason means stop.
- **(b) Enrollment: the repository carries a valid `.l9/release.json` on `main`.**
  - It conforms to Core's `l9.release/v1` (`tools/l9_release/release.schema.json`).
  - The document is closed. Five fields are required: `schema`, `adapter` (`python-uv`
    or `node-npm`), `version_authority`, `changelog` and `major_tag`;
    `package_digest_path` is optional. An unknown field, another schema or a
    mismatched authority fails closed.
  - Check presence with `git cat-file -e origin/main:.l9/release.json`. The engine's
    `plan` validates the contents. Its `no .l9/release.json; this repository does not
    release` means the repository is not enrolled, and it exits 0 all the same.
- **(c) What ships is `main`'s tip.**
  - The runner releases the tip of `main` at run time, never a branch, a PR head or a
    local commit, so the change must be merged to `main` first.
  - Read the tip with `git ls-remote origin refs/heads/main`.
  - Dispatch right after the version bump merges. Whatever merges before the runner
    reads the tip ships in the same version.
- **(d) Where it runs is the host the repository declares.**
  - Read `targets` in `.l9/deployment.yaml` on `main`: `server.address` and
    `ingress.hostnames` of the environment name the one host. C2 is `10.90.20.10`
    (l9-deploy `docs/adr/0013-two-host-topology-and-security-baseline.md`); C1 is
    `46.62.243.82` (`rules/93-c1-server-protection.mdc`).
  - The operator named another host: stop before releasing and say which host the
    repository declares. A release cannot be pointed elsewhere; moving a product is a
    pull request of its own.
  - No `.l9/deployment.yaml`: the release is published and deployed nowhere. Say so
    before you release when the operator asked for a deploy.

## Version authority and changelog

- **Version authority.** The version comes from the adapter's one version source,
  which `version_authority` must name:
  - `pyproject.toml` `[project].version` (static) for `python-uv`;
  - `package.json` `version` for `node-npm`.

  A nested layout names the file's path, for example `service/pyproject.toml`. It is a
  consistency assertion, not a choice. A mismatch is refused.
- **Version grammar.** Strict SemVer core `MAJOR.MINOR.PATCH`, with no leading zeros
  and no prerelease or build metadata. The exact tag is `vX.Y.Z`; the major tag is
  `vX`.
- **Monotonic.** When the exact tag is absent, the version must be strictly greater
  than every existing `vX.Y.Z` tag, otherwise the release is refused. Report the
  refusal; never change a version to get past one.
- **Next version.** When `main`'s version is already released and `main` has changed
  since its tag, prepare the next one in a pull request: the bump, its lockfile and its
  changelog section, nothing else. A number the operator named wins. Otherwise the
  changes since the last tag decide it: breaking is major, a feature is minor, anything
  else is patch. Say which number you chose and why.
- **Dated changelog.** Whenever work is pending, the file named by `changelog` must
  carry a dated section for the version at the released commit: `## X.Y.Z - YYYY-MM-DD`
  (`## [X.Y.Z] - YYYY-MM-DD` is also accepted). The Release notes come from that
  section, so it has to be true of everything since the last tag. A missing section is
  a precondition failure. Add it through a PR to `main`, never at release time.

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

- An exact tag that already exists **at another commit** means that version is taken. It
  is not an error and not a reason to move the tag.
- A publication that stopped after its tag, while `main` moved on, is finished at the
  tagged commit: `plan` names that commit and its `reason` starts with `resuming`. When
  `plan` cannot resume it, `reason` says why, and the run still ends green.
- The engine creates the exact tag create-only and never replaces an existing asset.
- A major tag at the same version is held. A major tag ahead of this version refuses
  the release.
- The engine advances the major tag only with a lease bound to the SHA it read. The
  agent never moves a major tag.

## Python 3.12 and the container

The release runner runs the engine on **Python 3.12**. The sources, at the revision
releases run at (`ops/scripts/l9_release.py --core-revision` prints it; read at
`56b0bc6b`):

- Core's `.github/workflows/release-runner.yml` sets `actions/setup-python` with
  `python-version: "3.12"` in its discovery job and `python-version: "3.12.14"` in its
  release job. The release job's selection is a copy of Core's toolchain lock.
- Core's `pyproject.toml` requires `requires-python = ">=3.12"`.

The trial therefore runs inside a Docker container with Python 3.12, never on the host
interpreter. The image is the governance sandbox image from
`ops/scripts/docker_sandbox.py` `ensure`, built with `--core-ref` set to that same
revision:

- **Base:** the official `python:<version>-slim`, pinned by registry digest.
- **Python version:** read from Core's own toolchain lock
  (`.github/actions/install-consumer-ci/toolchain-lock.json`, `"python": "3.12.14"`).
- **Node:** `node` and `npm` from the official image of `NODE_VERSION`, the version on
  the ubuntu-24.04 machine that Core's runner uses. Core pins none, so a release run
  that shows a newer image is the reason to raise it.
- **Tools:** it carries `curl`, `gh`, `git`, `jq`, `make`, `ps` and a system
  `python3` with its `venv` module (`SYSTEM_PACKAGES`). The trial adds `uv` at the
  version Core's runner installs (`astral-sh/setup-uv` `version: "0.13.8"`, the same
  value as the lock's `"uv"`) for the `python-uv` adapter. The make-v1 phases' stamped `uv.toml` refuses any other uv.
- **A phase that fails only because the image lacks a command** says nothing about the
  product. Add the command's Debian package to `SYSTEM_PACKAGES`, publish that change,
  and run the trial again. Never skip the phase.

If `docker_sandbox.py ensure` fails, or Docker is unavailable on the surface, report
**BLOCKED** with its error. Never fall back to the host Python or any other interpreter.

## Sequence (enrolled repository)

1. **Bind the target.** Check out the repository at `main`'s tip (precondition (c)), or
   at the head of the pull request that carries the version bump, and record that commit.
2. **Check enrollment and the host** with preconditions (a), (b) and (d). Stop on the
   first failure and report it, or take the legacy route where it applies.
3. **Plan.** `make -C "$GOV" release WS=<checkout>` (`l9 release`) runs the engine's
   read-only `plan`.
   - Read the version, the tag, the commit and each pending side effect.
   - Check the version authority, the monotonic version and the dated changelog
     section.
   - Nothing pending means `main`'s version is already released, unless `reason` says
     that its GitHub Release is not complete: report that with the reason. Prepare the
     next version when `main` has changed since (Version authority and changelog), and
     continue from its merge. Otherwise there is nothing to release: go to step 8 when
     the operator asked for a deploy, or report that and stop.
4. **Trial run (mandatory).** Run `make release DRY_RUN=1` inside the Python 3.12
   container (see Verification commands). This qualifies the release.
   - It stops before any phase unless the checkout's local `main` is the one on GitHub
     and the head contains it. Prepare one as the trial notes below say.
   - It runs `plan`, then `build` of the commit that plan names: the repository's
     make-v1 phases (`setup validate check test`) in a clean clone, and two reproducible
     build rounds that must be byte-identical. It publishes nothing.
   - It must exit 0, and its output is quoted in the report.
   - Its `Quantum-L9/l9-ci-core@<revision>` lines must name the revision releases run
     at. A trial that announces the recorded fallback did not qualify this release.
   - No `DISPATCH=1`, and no merge of a version bump, without a passing trial of that
     version: the merge may start the release (step 5).
   - Record the operator's words, their date and this session before that merge or
     `DISPATCH=1` (CANONICAL_LAW §6.2.25 item 2, §6.2.27, §6.2.28). Read the
     repository's visibility first: `gh api repos/<owner>/<name> --jq .visibility`.
     - `private`: in the version's pull request, in its description or a comment; under a
       general order as below.
     - Anything else, and every release under a general order: in the private
       `Quantum-L9/l9-state`, as `release-approvals/<repository>-<version>.md`. The pull
       request then says only "approved by the operator on <date>, record kept privately".
       When the private record cannot be written, stop.
     - You write it: the operator's recorded words, date, session and any event, repository,
       version, host, and under a general order the assignment, or this session, that named it.
     - The private record counts once its pull request is merged to `main` there. Read it
       back (`gh api repos/<owner>/<name>/contents/<path>`): wrong or absent, no release.
   - Try a bump at its pull request's head, with `main` merged in when the trial starts.
     Try a bump that is already on `main` at `main`'s tip. Any later commit to the pull
     request needs a new trial.
   - Other merges to `main` meanwhile do not void the trial. At the exact commit it
     releases, the runner repeats `setup`, `validate` and `check`, and `test` too unless
     Core's nightly suite passed on that commit in the last 7 days. It publishes nothing
     when one fails, so such a merge can cost the run. List them in the report.
5. **Dispatch (authorized).** Dispatch only on the operator's order for this repository
   (Authority 1): `make -C "$GOV" release WS=<checkout> DISPATCH=1 WAIT=1`.
   - `stack_safe_merge.py --run` already asks for the release when it merges a version
     bump. Its `RELEASE-DISPATCH … result=dispatched run=<url>` line is this step done:
     follow that run and dispatch nothing. Any other result, and any merge made another
     way, still needs the dispatch, unless a run for this version is already under way.
     So does a version that is already on `main`: a later merge starts its release only
     when it brings what the engine lacked (the dated changelog section, a valid
     `.l9/release.json`), and that merge's line then says `dispatched`.
   - It dispatches the factory's `release-schedule.yml` (`Quantum-L9/l9-repo-template`),
     which calls Core's reusable `release-runner.yml` for this one repository.
   - It prints the run URL. `WAIT=1` follows that run and exits non-zero unless it
     succeeds (4: the run failed; 5: still running after `L9_RELEASE_WAIT_S`, default
     9000 s). A build can outlast one tool call: run it in the background, or
     dispatch without `WAIT=1` and read the run by its URL.
   - It grants no publication authority; that authority belongs to Core's runner
     environment.
   - Dispatch once per release commit, and again only as Repeating safely says.
6. **Watch the run** to its conclusion. No job on this path waits for a person:
   independent approval is retired (l9-deploy `docs/adr/0010-sole-operator-approval.md`),
   and the factory's `repo-birth` environment holds the release credential for `main`
   only. If GitHub nevertheless holds a job for an approval, that is a **human step**:
   report the run URL, the job and the environment. Never approve on the operator's
   behalf. A failure at token minting means the environment's secrets are missing; report
   it as an operator setup blocker.
7. **Verify exactly, after the runner.**
   - The engine's `publish` ends with its own `verify`: it re-downloads every asset,
     checks `SHA256SUMS`, and checks that the exact tag peels to the commit.
   - `<commit>` is the one the release run's plan printed. It is the bump's merge commit
     or a later one on `main`.
   - Confirm it from here with `scripts/verify_release_tag.py --remote <owner/name>
     --tag <tag> --kind any --peeled-commit <commit> --require-remote`.
   - Then run `scripts/verify_github_release.py --remote <owner/name> --tag <tag>
     --peeled-commit <commit>`, adding `--major-tag <vN>` when `major_tag` is true.
   - Report `RELEASE_VERIFIED` only when both exit 0.
8. **Prove the deploy**, when the repository carries `.l9/deployment.yaml`:
   `make -C "$GOV" release WS=<checkout> DEPLOY_RESULT=<tag> WAIT=1`.
   - The workflow that requests the deploy normally starts on the tag by itself. Where
     its `on:` names no `push: tags`, start it on the tag once, with the inputs it
     declares: `gh api -X POST
     repos/<owner>/<name>/actions/workflows/<file>/dispatches -f ref=<tag>
     -f "inputs[<name>]=<value>"`.
   - The tag workflow ends when GitHub accepts its deploy request, so a green release
     run, a green tag workflow and `RELEASE_VERIFIED` say nothing about the host.
   - `DEPLOY_RESULT` finds the l9-deploy run for this tag, follows it and reads the
     receipt it left. `DEPLOYED` (exit 0) means that l9-deploy saw the host run this
     tag's image at the time shown as `checked`, that the service reported this version
     where the contract names a version field, and that no later deploy or rollback can
     have changed it. It reads no host itself: a container that stopped since does not
     show. It prints the host, version, image, that time and the run.
     Compare the host with the one the operator named, and report the time with the
     verdict.
   - Report `DEPLOY_VERIFIED` only when it prints `DEPLOYED:`. Until then it is
     `DEPLOY_REQUESTED`, never deployed.
   - `DEPLOY NOT VERIFIED` names what failed and the run. A later deploy of the same
     product counts too, and so does a later rollback unless its title names another
     deploy: the host may no longer run this release. Go to Repeating safely.
   - This skill runs no host command. Rollback aside, it sends no deploy request of its own.
   - **How it behaves is a second question.** From one hour after the deploy, for 24
     hours, Command Center compares the release's first hour with the hour before it:
     `make -C "$GOV" cc-read VIEW=health METRIC=infra.observability REPOSITORY=<owner/name>`,
     field `since_deploy`. `worse`: read `METRIC=infra.traces` for the failed requests of
     that version, report both, and repair the cause in a pull request; a rollback is the
     operator's decision (Rollback). `not measured`, or no answer: say so. It is never "no
     worse". Neither answer changes `DEPLOY_VERIFIED`, and nothing waits for it.
9. **Close out.** Report the trial output, the run URL, the tag, the Release URL and the
   commit, and for a deploy its host, version, image and run. If there is a release
   issue, close it with the same facts. Add them to step 4's record, also after a stop.

## Repeating safely

The operator's instruction covers finishing the release it started. Read the failed job's
log first. Only a passing cause is repeated: a GitHub or registry outage, a host that did
not answer, a timeout, a lost runner. A limit the operator set, such as "once only", wins.

| What stopped | Repeat | Why it is safe |
|---|---|---|
| The release run | `l9 release DISPATCH=1 WAIT=1` | The engine never moves an exact tag or replaces an asset, and adds only what is missing (Existing release and major-tag policy) |
| The tag's own workflow, when `DEPLOY_RESULT` says no deploy was requested | re-run its failed job: `gh api -X POST repos/<owner>/<name>/actions/runs/<id>/rerun-failed-jobs` | The tag does not move, so the same commit is built again |
| The deploy run | re-run its failed job: `gh api -X POST repos/Quantum-L9/l9-deploy/actions/runs/<id>/rerun-failed-jobs` | The jobs that passed keep their result, so the request, plan and image stay the same. A release that is already live is never deployed over itself |

- Re-run only the failed job of a deploy. Re-running every job makes a new plan, and a
  new request makes a new deploy.
- Then read the outcome again with step 7 or step 8. A repeat is not a result.
- A cause in the code, the contract or the host's setup is repaired through a pull
  request in the repository that owns it. A changed product needs its next version.
- The same cause twice: stop and report it, with the run URL and the failing step.
- What a failed deploy left on the host is in its receipt, and `DEPLOY_RESULT` prints it.
  `rollback PASS`: the previous release is back and answers its health check. `cleanup
  PASS`: a first deploy was stopped, so nothing runs. Another value, or neither line:
  nobody has shown what the host runs. Put that first in the report. A deploy that was
  refused before it changed anything, for example because another one held the host's
  lock, prints neither line too: the run says so.

## Rollback

It needs the operator's own instruction, or a running general order that includes rollback
and made this release (CANONICAL_LAW §6.2.28 items 3 and 4). Then do not ask:

1. **Demonstrate the regression** on the new release, not the one before. `worse` is no proof.
2. **Show that it is safe** from both releases' migrations and stored formats. If the older
   one cannot read stored data the newer one changed, or you cannot tell, stop and report.
3. **Deploy the release verified on that host before it**, only as l9-deploy's
   `docs/runbooks/rollback.md` says; it also names the route when `Rollback` leads elsewhere.
4. **Report and record** (step 4) host, versions, evidence, run and receipt, failed or not.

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
Merging its version bump with `stack_safe_merge.py --run` starts no release, and
`l9 release DISPATCH=1` refuses it (`RECEIPT_GATED` in `ops/scripts/l9_release.py`).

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
   two verifiers and, for a repository that declares a host, `DEPLOY_RESULT`.

The agent still never pushes, moves or recreates a tag and never creates a Release by
hand: the workflow owns them. If the repository has neither enrollment nor a release
workflow, stop and report that it cannot release yet.

## Stops

- A failed precondition (a), (b) or (c) with no applicable legacy route.
- The operator named a host the repository does not declare (precondition (d)).
- A version that is not monotonic, a version authority that does not match, or a
  missing dated changelog section.
- A trial run that did not exit 0, or none for the version being released (step 4).
- Docker or the sandbox image unavailable: **BLOCKED**, with no host-Python fallback.
- No operator order that covers this repository (Authority 1): no dispatch.
- A job GitHub holds for an approval: a human step; report it.
- A failed run whose cause is not a passing one, or that failed twice for the same
  cause: report its run URL and failing job (Repeating safely).
- `MISMATCH` or `TRANSPORT_BLOCKED` from a verifier: stop and report.
- Pushing a tag, creating a GitHub Release, or moving a major tag yourself: never. The
  runner, or the legacy workflow, owns them.

## Verification commands

Run host-side commands with the governance locked venv. The trial runs only in the
container.

```bash
GOV="$HOME/.cursor-governance"; GOV_PY="$GOV/.venv/bin/python"  # locked venv
SKILL_DIR="$GOV/skills/l9-release-publication"
WS=<absolute path of a checkout at the commit step 1 bound>
WS_GIT="$(git -C "$WS" rev-parse --path-format=absolute --git-common-dir)"  # outside $WS for a worktree
CORE_REV="$("$GOV_PY" "$GOV/ops/scripts/l9_release.py" --core-revision)"  # the Core releases run

# (c) main's tip, and the commit the checkout is at
git -C "$WS" ls-remote origin refs/heads/main
git -C "$WS" rev-parse HEAD
# (b) the declaration is on main
git -C "$WS" fetch origin main && git -C "$WS" cat-file -e origin/main:.l9/release.json
# (d) the host it declares: targets.<environment>.server.address and ingress.hostnames
git -C "$WS" show origin/main:.l9/deployment.yaml

# The Python 3.12 image, from that Core's toolchain lock (exit non-zero: BLOCKED)
"$GOV_PY" "$GOV/ops/scripts/docker_sandbox.py" ensure --core-ref "$CORE_REV" --json > "$HOME/.l9/release-sandbox.json"
IMAGE="$("$GOV_PY" -c 'import json,sys;print(json.load(open(sys.argv[1]))["image_tag"])' "$HOME/.l9/release-sandbox.json")"
CA="$("$GOV_PY" -c 'import json,sys;print(json.load(open(sys.argv[1]))["runner_ca_bundle"] or "")' "$HOME/.l9/release-sandbox.json")"
CA_ARGS=(); [ -n "$CA" ] && CA_ARGS=(-v "$CA:/etc/l9-ca.crt:ro" -e SSL_CERT_FILE=/etc/l9-ca.crt -e GIT_SSL_CAINFO=/etc/l9-ca.crt -e PIP_CERT=/etc/l9-ca.crt -e NODE_EXTRA_CA_CERTS=/etc/l9-ca.crt)

# Plan (read-only)
make -C "$GOV" release WS="$WS"

# Trial run: the same `make release DRY_RUN=1` entry point, inside the Python 3.12 container
docker run --rm --network host -v "$WS:$WS" -v "$WS_GIT:$WS_GIT" -v "$GOV:$GOV:ro" "${CA_ARGS[@]}" \
  -e GH_TOKEN -e HTTPS_PROXY -e https_proxy -e NO_PROXY -e XDG_CACHE_HOME=/tmp/l9-cache \
  -w "$GOV" --entrypoint sh "$IMAGE" -c \
  'git config --global --add safe.directory "*" \
   && git config --global credential.https://github.com.helper \
        "!f() { echo username=x-access-token; echo password=\$GH_TOKEN; }; f" \
   && pip install --quiet --root-user-action=ignore --disable-pip-version-check uv==0.13.8 \
   && make release PYTHON=python3 WS="$0" DRY_RUN=1' "$WS"

# Dispatch, only on the operator's order and after this version's trial passed
make -C "$GOV" release WS="$WS" DISPATCH=1 WAIT=1

# After the runner
"$GOV_PY" "$SKILL_DIR/scripts/verify_release_tag.py" --remote <owner/name> --tag <tag> --kind any --peeled-commit <commit> --require-remote
"$GOV_PY" "$SKILL_DIR/scripts/verify_github_release.py" --remote <owner/name> --tag <tag> --peeled-commit <commit> [--major-tag <vN>]

# After the tag workflow: is that release running on its host?
make -C "$GOV" release WS="$WS" DEPLOY_RESULT=<tag> WAIT=1
```

Notes on the trial command:

- Fresh checkout: `git clone https://github.com/<owner/name> "$WS"`, then for an open bump
  `git -C "$WS" switch <branch>`. An older one: run the named repair; if git refuses it, clone.
- Both trees and the checkout's git directory are mounted at their real absolute paths, so
  a git worktree works too.
- `--network host` and the proxy variables reach a host-side HTTPS proxy. The sandbox's
  CA bundle is mounted only when the surface has one.
- `GH_TOKEN` passes through from the environment, and git inside the container uses it to
  read the private factory repository. Never paste a token.

Exit codes:

| Command | Codes |
|---|---|
| `make release` | The engine prints its own: `0` done, `1` refused by a precondition, `2` tool, transport or contract failure. The front door adds `3` when Core, the dispatch or a GitHub read fails, `4` when the followed run failed or the deploy is not proven, and `5` when it has not finished. `make` itself exits `2` on any recipe failure, so read the `l9 release` / `l9-release` lines. |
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
