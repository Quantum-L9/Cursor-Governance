# Network access — L9 Claude Code cloud environment (Web · Mobile)

Paste guidance for claude.ai/code → environment → Network access.
Same environment is used by Web, Mobile, Desktop cloud, and `claude --cloud`.

## Option A — Full (fastest proof)

Network access → **Full**.

## Option B — Custom (least privilege)

Network access → **Custom**, include the default package-manager list, plus the
hosts below. Every entry is justified by a capability the adapter actually
invokes — nothing is listed speculatively. Drop a host and you disable exactly
the capability named beside it.

```
github.com
*.githubusercontent.com
api.github.com
codeload.github.com
cli.github.com
objects.githubusercontent.com
pypi.org
files.pythonhosted.org
registry.npmjs.org
astral.sh
*.astral.sh
semgrep.dev
*.semgrep.dev
app.infisical.com
mcp.context7.com
sonarcloud.io
api.osv.dev
```

Amended 2026-09-24 (`AGENTS.md` INFISICAL_MACHINE_IDENTITY_V1 and
CI_PARITY_HOSTED_CLAUDE_V1): the hosted surface binds its secrets from Infisical
as its own least-privilege machine identity, so `app.infisical.com` is required;
the CI-parity scanners add `sonarcloud.io` (read-only) and `api.osv.dev`.

### Host → owning capability

| Host | Capability that requires it |
|---|---|
| `github.com`, `codeload.github.com`, `*.githubusercontent.com` | governance clone/fetch; `pre-commit` hook repos; **gh and gitleaks release downloads** (Core's binary locks, digest-verified, once per cached environment) |
| `api.github.com` | `gh` auth, PR/CI reads, `l9-pr-remediation` |
| `cli.github.com` | `gh` apt package install |
| `objects.githubusercontent.com` | GitHub release asset redirects (gitleaks tarball) |
| `pypi.org`, `files.pythonhosted.org` | `uv sync --locked` (governance `uv.lock`), `uvx` for bandit / semgrep / pip-audit, `pre-commit`, `uv` itself |
| `astral.sh`, `*.astral.sh` | `uv`-managed CPython download when the sandbox lacks the pinned interpreter (`.python-version` = 3.12). Not needed when a system 3.12 is already present |
| `registry.npmjs.org` | consumer workspaces with `package.json` |
| _(none for memory)_ | Memory 3.0 is native OAuth. Auth0 is the issuer and Memory is the resource server. The published resource identifier is `https://memory.quantumaipartners.com/mcp`. Cursor's client and the Claude account connector perform that flow outside this sandbox. The hosted agent still opens no memory HTTPS egress and holds no bearer, client secret, or access token. The issuer host stays off this list. A stdio-only package is `UPSTREAM_BLOCKED` and is not a substitute. |
| `semgrep.dev`, `*.semgrep.dev` | Semgrep registry rulesets (`p/python`, `p/secrets`) for CE, and the org policy for the Semgrep Pro `semgrep ci --dry-run` lane (`ops/secrets/capability_exec.py`; no scan is created) |
| `app.infisical.com` | Machine-identity login + in-process secret binds (`capability_bind.py`, `vault_mcp_bridge.py`) |
| `mcp.context7.com` | Context7 docs through the vault-bound stdio bridge |
| `sonarcloud.io` | Read-only PR quality gate / issues (`ops/ci_parity/sonar_status.py`); never a scanner run |
| `api.osv.dev` | `osv-scanner` vulnerability lookups for changed lockfiles (`ops/ci_parity`) |
| `github.com` release assets (via `*.githubusercontent.com`) | CI-parity tool downloads pinned by sha256 in `ops/ci_parity/tools.yaml` (CodeQL bundle, actionlint, shellcheck, osv-scanner, Biome) |

### Egress the agent must not need (contract §16)

Least privilege is a second, independent line of defence behind the capability
architecture. Even with no credential in the environment, an agent container
that can reach a secret backend is one mistake away from using one.

| Host | Who reaches it | Why not the agent |
|---|---|---|
| AWS Secrets Manager endpoints | **nobody** | The AWS bootstrap path is removed entirely (contract S1). Do not re-add it |

Broker egress allow-list (if a broker is ever deployed — it is **not** the
Graphiti health plane): `app.infisical.com`, `sonarcloud.io`, `semgrep.dev`,
plus any host a newly registered capability declares. The retired Graphiti
route is not on it. Native Memory Streamable HTTP is the selected transport.
Its resource identifier is published; its Auth0 issuer host is not. Neither
host is added to this list.

### Deliberately absent

- **AWS Secrets Manager endpoints** — the AWS credential bootstrap is removed,
  not merely unused. Agent surfaces must never obtain Universal Auth credentials
  from an instance profile (contract S1).
- Any host not tied to a capability above. Do not widen this list to make a
  test pass — a capability that cannot reach its host must report DEGRADED.

### Historical — not required, do not allowlist

- `https://memory.quantumaipartners.com/graphiti/mcp` — the retired Graphiti
  route. It is not the Memory resource identifier. The published identifier
  is `https://memory.quantumaipartners.com/mcp`. Keep this host out of the
  hosted-agent allowlist: account OAuth happens outside the sandbox, and
  ADR-100 still has no live PKCE receipt. Absence here is not a reason to
  put stdio back. Raw provider HTTP stays forbidden.
