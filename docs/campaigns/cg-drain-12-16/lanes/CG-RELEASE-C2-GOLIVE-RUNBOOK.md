# CG-RELEASE-C2 go-live runbook (for a Cursor agent on the operator's machine)

Run this from Cursor on the operator's Mac, signed in to Infisical, Cloudflare and Hetzner
as the operator. A Claude Code cloud session could not do these steps:

- it cannot create an Infisical project or grant project access;
- it is refused (auto mode, "Unauthorized Access") when using stored credentials against
  Cloudflare or Hetzner.

**Hard rules for the agent running this:**

- Never print, log, echo or write a secret value to a file. Pass a value only through a pipe
  or a process substitution (`<(...)`).
- Verify a copy by comparing hashes, never by displaying the value.
- Stop and report on any unexpected result. Do not improvise around a refusal.

Already done (2026-12-21):

- **C2's host key is pinned.** l9-deploy Host Ops Read run 50788032357 (probe `c2-host-key`)
  scanned it, and it is in `.l9/deployment.yaml` `targets.production`.
- **C2's firewall needs no change.** It already admits tcp 80/443 from anywhere and tcp 443
  outbound (l9-deploy `infrastructure/opentofu/environments/production/main.tf`, module
  `c2_firewall`).

## 1. Create the runtime Infisical project

l9-deploy's deploy renders every secret in the project's `prod` environment onto C2
(l9-deploy `scripts/infisical-oidc-env.sh`, `infisical export --path /`). The project must
therefore hold only these two names. Never point the profile at `cursor-governance`.

1. In https://app.infisical.com (org `infiscal-l9`), create the project **Cursor-Governance
   Runtime** with slug `cursor-governance-runtime`. Keep its `prod` environment. If the slug
   comes out different, report it: `.l9/deployment.yaml` `secrets.project_slug` must match it.
2. Open project `constellation-gate`, then Access Control, then Machine Identities. Note the
   l9-deploy OIDC identity and its role there. In `cursor-governance-runtime`, add that same
   identity with the same role.
3. Record the new project's id as `RT`. The source project, `cursor-governance`, is
   `9f92179d-3caa-4d7a-90a9-bb896499bfe6`.

## 2. Copy two existing values (no new credential)

Check which command form the installed CLI accepts:

```bash
infisical --version
infisical secrets set --help >/dev/null 2>&1 && echo legacy || echo secrets-manager
```

**Legacy form:**

```bash
SRC=9f92179d-3caa-4d7a-90a9-bb896499bfe6
RT=<runtime project id>
get() { infisical secrets get "$2" --projectId "$1" --env prod --plain --silent; }

infisical secrets set --projectId "$RT" --env prod \
  "L9_GOVERNANCE_TOKEN=@<(get "$SRC" L9_BOX_GOVERNANCE_BEARER_TOKEN)" >/dev/null
infisical secrets set --projectId "$RT" --env prod \
  "GITHUB_TOKEN=@<(get "$SRC" GITHUB_TOKEN)" >/dev/null
```

**`secrets-manager` form:** replace `infisical secrets set` with
`infisical secrets-manager secrets create`, and `infisical secrets get` with
`infisical secrets-manager secrets get`. The flags are the same.

The `NAME=@path` form, which reads a value from a file, is documented for
`secrets-manager secrets create`. If the installed CLI's `--help` does not list it for the
command you use, stop and report the CLI version. Never fall back to `NAME=value` on the
command line, where the value would land in shell history and the process list.

Verify each copy by hash. The output is only `same` or `DIFFERENT`:

```bash
same() { cmp -s <(get "$SRC" "$1" | sha256sum) <(get "$RT" "$2" | sha256sum) && echo "$2: same" || echo "$2: DIFFERENT"; }
same L9_BOX_GOVERNANCE_BEARER_TOKEN L9_GOVERNANCE_TOKEN
same GITHUB_TOKEN GITHUB_TOKEN
```

Then list the project's names only (the Infisical UI shows names without values). The list
must be exactly `GITHUB_TOKEN` and `L9_GOVERNANCE_TOKEN`. Any other name would be rendered
onto C2.

## 3. Find C2's public IPv4

Read it from either source:

- **OpenTofu.** In l9-deploy, run `infrastructure/opentofu/environments/production`
  `tofu output -json servers | jq -r '.c2.public_ip'`. This needs the state backend
  credentials the operator already uses.
- **Hetzner.** Open https://console.hetzner.cloud, find server `c2`, and read its public IPv4.

## 4. Create the DNS record

In https://dash.cloudflare.com, open zone `quantumaipartners.com`, then DNS, and add a record:

- **Type:** `A`
- **Name:** `governance`
- **Content:** the IPv4 from step 3
- **Proxy status:** DNS only (grey cloud). Caddy on C2 obtains the certificate itself; a
  proxied record would break its challenge and the end-to-end bearer path.
- **TTL:** Auto

Check it with `dig +short governance.quantumaipartners.com A`. It must return the step 3
address.

## 5. Report back to the Claude Code session

Report, with no values:

- the runtime project slug and id;
- the two secret names present;
- the result of each `same` check;
- the IPv4 used and the Cloudflare record id;
- the `dig` result.

## After this runbook (operator)

1. Set `L9_CG_C2_TARGET_CONFIRMED=true` at
   https://github.com/Quantum-L9/Cursor-Governance/settings/variables/actions. This releases
   the held release workflow. Then approve the l9-deploy `production` run.
2. After the deploy, set `L9_GOVERNANCE_MCP_HOSTED=1` in the environment Claude Code starts
   with. Cursor's entry is already in `environment/mcp/master.mcp.json`.
3. The Claude Code session then runs the hosted qualification:
   - three hourly snapshots;
   - one digest across the dashboard, MCP and export;
   - 401 without the token;
   - fresh Cursor and Claude Code sessions calling both tools.
