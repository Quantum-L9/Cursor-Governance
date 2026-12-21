# CG-RELEASE-C2: Cursor-Governance becomes a tagged, released product deployable on C2

Campaign: `cg-drain-12-16`. Repository: `Quantum-L9/Cursor-Governance`.
Decision record: [ADR-0061](../../../decisions/ADR-0061-cursor-governance-release-and-c2-deployment.md).

## Brief (CTO ASSIGN; design first, then build)

- **Goal:** Cursor-Governance becomes a tagged, released and deployable product
  on C2.
- **Step 1:** a design note, with no code. It covers the version scheme and tag,
  what is deployed, the shape of `release.json` and `deployment.yaml` following
  Gate and EIE, and every protected file the build needs.
- **Step 2:** the build, after the CTO answers. Publish with
  `PR_REMEDIATE=1 make pr`.
- **Hard limits:**
  - never dispatch a release or deploy;
  - removing the old services is a later step through l9-deploy;
  - every published port binds to 127.0.0.1 or the private network;
  - ingress goes through Caddy;
  - no workflow checks out an unproven ref;
  - CodeQL actions stay clean.

## Rulings

**Founder, 2026-12-18:** "regardless where Cursor-Governance is deployed to now
it will need to go to c2 once released again."

**CTO ANSWER, 2026-12-18:**

| Question | Ruling |
|---|---|
| Q3 | Production only, with manual approval. |
| Q4 | Bake the authority checkout into the image, pinned and read-only. |
| Q5 | A dedicated Infisical path for the token. |
| Q6 | Version 3.2.0. |
| Q1 | Dockerfile: with the Founder. |
| Q2 | Ingress: with the Founder. |

## What this PR lands

| Item | Where |
|---|---|
| Release declaration | [`.l9/release.json`](../../../../.l9/release.json), re-included in [`.gitignore`](../../../../.gitignore) |
| Version 3.2.0 | [`pyproject.toml`](../../../../pyproject.toml), `uv.lock`, the dated section in [`CHANGELOG.md`](../../../../CHANGELOG.md) |
| `/health` version = the release version | [`mcp_server.py`](../../../../environment/agents/adapters/manus/mcp_server.py) `governance_version()`, [`test_server_version.py`](../../../../environment/agents/adapters/manus/tests/test_server_version.py) |
| Container entrypoint | [`ops/container/entrypoint.sh`](../../../../ops/container/entrypoint.sh), [`test_entrypoint.py`](../../../../tests/ops/container/test_entrypoint.py) |
| Deployment profile, without `targets` | [`.l9/deployment.yaml`](../../../../.l9/deployment.yaml), [`test_release_declarations.py`](../../../../tests/ops/container/test_release_declarations.py) |
| Release workflow, the one sanctioned Core edge (CTO ANSWER, option 1) | [`l9-release.yml`](../../../../.github/workflows/l9-release.yml), the `core` core-ref binding in [`.l9/bindings.yaml`](../../../../.l9/bindings.yaml), the scoped exception in [`test_l9_analysis_governance.py`](../../../../ops/scripts/tests/test_l9_analysis_governance.py), [`test_release_workflow.py`](../../../../tests/ops/container/test_release_workflow.py) |
| Decision | [ADR-0061](../../../decisions/ADR-0061-cursor-governance-release-and-c2-deployment.md) |

## Held out of this PR (separable commits)

- **`Dockerfile` and `.dockerignore`.** These are protected files and wait for
  the Founder's approval (Q1). The entrypoint fixes the image layout they must
  build:
  - the governance tree at `/opt/l9/cursor-governance`, with its locked
    `.venv`;
  - `Quantum-L9/.github` at `/opt/l9/authority/.github`, pinned to the admitted
    revision;
  - the non-root user `l9`;
  - `ENTRYPOINT ["/opt/l9/cursor-governance/ops/container/entrypoint.sh"]`.
- **`targets` in `.l9/deployment.yaml`.** This waits for the Founder's ingress
  ruling (Q2), and for C2's public address and SSH host key, which exist only
  after the C2 apply (l9-deploy #157).
- **Core's release-plane entry (an l9-ci-core change, not this repository).** The
  binding engine moves a `core-ref` pin only for a consumer listed in l9-ci-core
  `.l9/release-plane.yaml` `core_release.optional_integration_channel.consumers`.
  The entry Cursor-Governance needs mirrors Constellation.Gate's:
  `{repository: Quantum-L9/Cursor-Governance, workflow:
  .github/workflows/l9-release.yml, permitted_surfaces:
  [.github/workflows/analyze-semgrep.yml, .github/actions/container-release]}`.
  Until it lands, the pins stay at `705ce837`, the revision Core main qualifies
  today, and the engine proposes no move.

## Go-live, in order

Each step is a human or CTO action. None is an agent dispatch.

1. **The Founder approves the `Dockerfile`.** It lands as its own commit.
2. **The Founder rules on ingress, and C2 is applied.** Then `targets.production`
   lands:
   - `server`: C2's address, SSH user and verified host key;
   - `host`: `{docker: verify, backup_tools: none}`;
   - `ingress`: per the ruling;
   - `allowed_source_refs: [refs/tags/v*]`;
   - `secrets_environment: prod`.
3. **The Infisical project `cursor-governance-runtime` is created**, with
   `L9_GOVERNANCE_TOKEN` in `prod`. If the slug differs, the profile changes to
   match.
4. **l9-ci-core lists Cursor-Governance** as a release-plane consumer, so the
   binding engine keeps the Core pins current.
5. **The Founder sets `L9_CG_C2_TARGET_CONFIRMED=true`.** Core's release engine
   tags `v3.2.0`, the workflow builds and requests the deploy, and l9-deploy's
   protected environment approves it.
6. **After the C2 deploy is verified,** the old host's units are removed
   through l9-deploy (ADR-0061, Consequences).

## Verification

Targeted tests pass:

- `tests/ops/container/`
- `environment/agents/adapters/manus/tests/test_server_version.py`,
  `test_mcp_server.py`, `test_manus_adapter.py`
- `ops/scripts/tests/test_l9_analysis_governance.py`

`.l9/deployment.yaml` validates against l9-deploy
`schemas/v2/deployment-profile.schema.json`. The only error is the absent
`targets`.

Full suite NOT RUN (gate).

## Production closure (2026-12-20)

The Founder's decisions:

- the `Dockerfile` is approved;
- ingress is public with fail-closed auth at `governance.quantumaipartners.com`;
- the collector runs inside the one container.

What landed, in order:

| Commit | What |
|---|---|
| `efdc2d55` | Command center MCP tools refuse on a tokenless server |
| `b4bbad72` | Dashboard: Bearer/Basic auth, public bind needs a token, 60 s reload, comparisons |
| `822138ff` | Dashboard routes on the MCP port (one service per repository) |
| `dd4c58c1` | The entrypoint runs the collector. The GitHub token reaches the collector only |
| `b1bbdcdf` | Persistent `command-center` and `scratch` volumes; 300 s startup probe |
| `7897b321` | `Dockerfile`, `.dockerignore` |
| `ec8fe2a2` | Fixes for the 11 Semgrep findings that blocked the release gate (no waiver, no `nosemgrep`) |
| `40589d14` | Vault bridge `l9-governance` for Cursor and Claude Code |

Measured on the built image:

- the session binds BOUND at the lock's revision;
- a cold start takes 88 s and a warm one 8 s;
- the dashboard, the MCP and `cc-export` serve one digest;
- requests without the token get 401.

### `targets.production` to land once its two inputs exist

This repository cannot read either input:

- C2's SSH host key, from Host Ops Read (l9-deploy HOST-OPS-C2KEY);
- the DNS record for `governance.quantumaipartners.com`.

```yaml
targets:
  production:
    server:
      address: 10.90.20.10          # C2 on l9-management (l9-deploy C2-PROVISION)
      ssh: {user: l9deploy, port: 22}
      host_key: "<ssh-ed25519 ... from Host Ops Read>"
    host: {docker: verify, backup_tools: none}
    ingress:
      mode: caddy
      hostnames: [governance.quantumaipartners.com]
    allowed_source_refs: [refs/tags/v*]
    secrets_environment: prod
```

`ssh` is l9-deploy ADR 0013's declared C2 login (`user: l9deploy`, `port: 22`,
`docs/adr/0013-two-host-topology-and-security-baseline.md:76`).

### Go-live progress (2026-12-21)

- **`targets.production` landed.** The host key was pinned from l9-deploy Host Ops Read run
  50788032357. The profile passes `l9-deploy contract validate` and its `DeploymentProfile`
  model.
- **Infisical runtime project, its two value copies, and the DNS record:**
  [`CG-RELEASE-C2-GOLIVE-RUNBOOK.md`](CG-RELEASE-C2-GOLIVE-RUNBOOK.md), for Cursor on the
  operator's machine.
- **C2's firewall already admits 80/443.**
