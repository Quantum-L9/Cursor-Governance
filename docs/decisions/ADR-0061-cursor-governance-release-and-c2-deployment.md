# ADR-0061: Cursor-Governance is a tagged release deployed as a container to C2

## Status

Accepted

## Date

2026-12-18

## Context

Cursor-Governance had tags (`v3.0.0`, `v3.1.0`, `v3.1.1`) but no release
declaration. Its `pyproject.toml` still said `2.0.0`, and nothing in the
repository could cut a release or deploy one.

Its one runtime service is the governance MCP. It ran as the `l9-governance`
systemd unit with a session-binding `ExecStartPre` (`ops/systemd/`), installed
by hand on a single host. That unit serves streamable HTTP on 8787 with bearer
auth.

The feedback gateway was an intake library here, not a server. It was retired
from this repository on 2026-12-22 (PR #2301) and lives in
`Quantum-L9/l9-feedback-gateway`.

The Founder ruled on 2026-12-18, as relayed by the CTO: "regardless where
Cursor-Governance is deployed to now it will need to go to c2 once released
again." C2 is declared in l9-deploy by C2-PROVISION (l9-deploy #157, ADR 0013).

## Decision

**Release.** Core's release engine releases Cursor-Governance:

- `.l9/release.json` is `l9.release/v1` with adapter `python-uv`, the version
  authority `pyproject.toml`, and the notes `CHANGELOG.md`.
- The first release is `3.2.0`, an annotated `v3.2.0` tag on main.
- The governance MCP reports that same version on `/health`.

**Deployment.** The governance MCP is the only deployed service. It runs as an
image, `ghcr.io/quantum-l9/cursor-governance`, deployed by l9-deploy to C2 as
a `container-service` (`.l9/deployment.yaml`):

- `ops/container/entrypoint.sh` replaces the systemd unit.
- The `Quantum-L9/.github` authority checkout is baked into the image at the
  admitted revision and is read-only.
- The bearer token comes from a dedicated Infisical project, not the
  operator's `cursor-governance` project.
- Production is the only target, with human approval (`autonomy: human`).

**Removal.** Removing the old units from their current host is a separate step
after the C2 deploy is verified. It goes through l9-deploy, never by hand.

## Options Considered

1. **Keep the systemd units and deploy them to C2.** This matches how the
   service runs today. But l9-deploy's profile schema admits only container
   runtimes (`container-service`, `worker-service`, `stateful-container`). A
   systemd deploy would have no l9-deploy path, no immutable artifact and no
   rollback. Rejected.
2. **Release a container image through Core, deployed by l9-deploy.** This is
   the path Constellation.Gate and Enrichment.Inference.Engine use: an
   immutable digest, a protected-environment approval, and automatic rollback.
   Chosen.
3. **Fetch the authority checkout when the container starts, instead of baking
   it.** The image would stay smaller and the projection current. But start-up
   would need network and write access, and the bytes served would no longer
   be fixed by the digest. Rejected (CTO ANSWER, Q4).

## Consequences

**The release edge into Core.** `.github/workflows/l9-release.yml` calls Core's
`analyze-semgrep.yml` (job `analysis`) and the `container-release` action (job
`release`), as Constellation.Gate's caller does. That is the one Core edge
sanctioned in this repository (CTO ANSWER, CG-RELEASE-C2, option 1):

- `ops/scripts/tests/test_l9_analysis_governance.py` exempts exactly that file
  and those two jobs. Any other Core reference is still a repo-local caller
  (#732 option B).
- The pins are moved only by the binding engine, through the `core` core-ref
  binding in `.l9/bindings.yaml`, to the revision Core main qualified.
- The engine acts only for a consumer that Core's `.l9/release-plane.yaml`
  (`core_release.optional_integration_channel.consumers`) lists. Adding
  Cursor-Governance there is an l9-ci-core change.

**Still to land.** Two pieces must land before any deploy:

1. The `Dockerfile` and `.dockerignore`. These are protected and need the
   Founder's approval.
2. The `targets` block of `.l9/deployment.yaml`. It waits on the Founder's
   ingress ruling, and on C2's address and SSH host key, which exist only after
   the C2 apply.

Until both exist, l9-deploy refuses any request. The release workflow also
holds every run until the Founder sets `L9_CG_C2_TARGET_CONFIRMED=true`.

**Removal follow-ups.** After the C2 deploy is verified, each of these is
removed through l9-deploy:

- the `l9-governance` unit;
- its `10-session-binding.conf` drop-in;
- `/usr/local/bin/l9-session-binding`;
- `/etc/l9/governance.token`.

`l9-cog`, `l9-ops` and `l9-splitwisely` belong to other products and are not
part of this decision.

## Amendment (2026-12-20) — one container with the command center; public authenticated ingress

Founder decisions of 2026-12-20 (PR #2214 production closure). They extend
the Deployment decision and settle both "Still to land" items above.

- **One container.** l9-deploy renders one service, one port and one ingress
  per repository (l9-deploy `src/l9_deploy/execution/compose.py`). The image
  therefore runs three things:
  - the governance MCP;
  - the command center collector in the background (ADR-0062 amendment);
  - the dashboard on the MCP port, 8787.
- **Ingress is public and authenticated.** `governance.quantumaipartners.com`
  sits behind Caddy (`ingress.mode: caddy`). Every request except `/health`
  needs the bearer token. The dashboard also takes it as the HTTP Basic
  password, so a browser can authenticate.
- **The Dockerfile has landed** (Founder-approved). Its inputs are pinned:
  - the base image by digest, uv and gh by sha256, Python dependencies from
    `uv.lock`;
  - `Quantum-L9/.github`: a full checkout, detached at the revision the
    tree's own lock pins
    (`generated/governance/operating_plane_v2/bundle.lock.json`). A lock
    bump moves the image without an edit to the Dockerfile. The build fails
    if any bundle lock's revision is missing from the checkout.
- **Two persistent volumes, read-only root.**
  - `command-center` holds the snapshots.
  - `scratch` holds `TMPDIR` and the admission evidence store
    (`L9_PROJECTION_EVIDENCE_DIR`). Without that store every start
    re-derived every historical admission.
  - Measured on the image: 88 s for a cold first start, 8 s for a restart.
    The startup probe allows 300 s.
- **No new credential.** Infisical project `cursor-governance-runtime`,
  `prod`, holds copies of two existing ones:
  - `L9_GOVERNANCE_TOKEN`: the same value as the governance bearer,
    `L9_BOX_GOVERNANCE_BEARER_TOKEN`;
  - `GITHUB_TOKEN`: the sole PAT (CANONICAL_LAW §14 forbids a second). The
    entrypoint hands it to the collector alone and unsets it before the MCP
    starts.

  Each is rotated in place, with its vault copy.
- **Clients.** Cursor and Claude Code reach the server through vault bridge
  `l9-governance`. It binds the existing `L9_BOX_GOVERNANCE_BEARER_TOKEN` from the operator's
  `cursor-governance` project. The Claude Code entry renders once
  `L9_GOVERNANCE_MCP_HOSTED=1` is set.

**Go-live, in order** (operator actions; none is an agent dispatch):

1. Copy the two existing values into `cursor-governance-runtime/prod`.
2. Read C2's SSH host key through Host Ops Read. Create the DNS record for
   `governance.quantumaipartners.com`.
3. Land `targets.production`. The block is in
   `docs/campaigns/cg-drain-12-16/lanes/CG-RELEASE-C2.md`.
4. List Cursor-Governance as an l9-ci-core release-plane consumer.
5. Set `L9_CG_C2_TARGET_CONFIRMED=true`, then approve the l9-deploy
   protected run.
6. Set `L9_GOVERNANCE_MCP_HOSTED=1` and qualify end to end.
7. Remove the old host's units through l9-deploy.

## Amendment (2026-12-22) — the container runs the governance MCP only

Command Center is its own service, deployed from `Quantum-L9/l9-command-center`
(ADR-0062 amendment 2026-12-22). This supersedes the parts of the 2026-12-20 amendment
that put it in this container:

- the container no longer runs the collector or serves the page. The `Dockerfile` still
  installs `gh` and creates the old mount point, both now unused: that file is add-only,
  so removing them needs a human `ALLOW-ROOT-DELETION`;
- `scratch` is the only persistent volume;
- `cursor-governance-runtime` needs only `L9_GOVERNANCE_TOKEN`. Nothing here reads a
  GitHub token, and the entrypoint still unsets one if it is delivered.
