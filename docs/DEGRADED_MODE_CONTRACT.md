# Degraded-mode contract — what still works with the capability broker retired

**Findings:** mobile bootstrap audit B-09, B-10; capability-broker retirement 2026-08-29
**Status:** in force on every model-controlled surface

The capability-broker experiment **never shipped**. `capability_client.py`
reports every registered capability `UNAVAILABLE`. That is not a
misconfiguration and not an outage, and no environment field will change it.
This document says exactly what remains valid.

## <a id="hosted-surface-identity"></a>Why: the broker is gone, not waiting

The former architecture needed a platform-issued session identity the broker
could verify (`ccpool_*` JWT or a projected workload identity). An
Anthropic-hosted `cloud_default` environment issues neither. Independently,
`broker.quantumaipartners.com` was never deployed.

Retirement closes both questions: do not set `L9_CAPABILITY_BROKER_URL`, do not
probe a never-shipped host, and do not paste a reusable secret into a
model-controlled sandbox to "enable" Sonar / Semgrep / Context7.

Canonical memory is package-owned `l9-graphite-memory` (stdio MCP +
`python -m ops.memory.cli`). A surface that cannot bind the interpreter is
**memory-blind**. That is reported (`make memory-binding` / `make memory-readiness`),
not repaired by pasting `GRAPHITI_MCP_URL` or a bearer. Cursor on this machine
does not hold a provider tunnel as the front door.

Archived implementation: `ops/secrets/_archived/capability-broker/RETIRED.md`.

## What IS valid

This is the supported operating envelope, not a list of things that happen to
work today.

| Works | Notes |
|---|---|
| `git` fetch/push | Anthropic's git proxy authenticates; no PAT anywhere |
| `gh api` (REST) | Proxy-injected. `gh auth status` reports a false negative — use `gh api user` |
| `uv`, `uv sync --locked` | The locked toolchain is the SSOT and needs no broker |
| `pre-commit` | The CANONICAL_LAW §12 gate |
| `node`, `npm` | Public registry always. `@quantum-l9/*` on GitHub Packages uses `gh auth token` (`ops/secrets/gh_npm.sh`); do not paste `NODE_AUTH_TOKEN` |
| Local `semgrep` CE, `bandit`, `pip-audit` | Credential-free rulesets |
| `gitleaks` | Once provisioned; the security gate fails closed without it |
| Every `l9-*` skill that does not call a capability | |
| Canonical memory (`ops.memory.cli` / MCP stdio) | Unbound = memory-blind; do not paste a URL or bearer |

| Does not work | Consequence |
|---|---|
| `gh pr view/list/checks/merge/comment`, `gh api graphql` | Session gateway returns 403 — use `gh api` REST. For review threads, auto-merge and draft/ready the gateway ships dedicated `ccr/*` REST routes; see the 2026-09-19 row for the list and their verification |
| Autonomous merge | `gh pr merge` is GraphQL, so it 403s here anyway; and there is no autonomous-merge env boolean — merge needs the scoped `/l9-pr-remediation` receipt (or human `L9_MERGE_AUTHORIZED`) |
| `sonar.read_issues` | No brokered Sonar. `sonar_fetch.py` authenticates only with a `SONAR_TOKEN` the operator environment already supplies (2026-09-04 directive: resolve Sonar fully, never merge-blocking); otherwise public reads |
| `semgrep.appsec_scan`, `semgrep.mcp` | No authenticated AppSec; CE unaffected |
| `context7.mcp` | No library docs retrieval via the retired broker |
| `gitguardian.mcp` | No brokered secret scanning; `gitleaks` still runs locally |
| `github.mcp`, `github.packages_read` | Platform GitHub MCP (where connected) covers most of this |
| Infisical bind | Bound as this surface's Infisical machine identity (`L9_INFISICAL_CLIENT_ID` + `L9_INFISICAL_CLIENT_SECRET` in the environment settings) — see "Secrets plane, 2026-09-24" below. Without that identity the plane FAILS and names the fix; there is no AWS step and no surface is exempt |

## Observed GitHub transports

Rows are **dated and per-container measurements**, not a standing claim. A container
that contradicts a row is new evidence: add a dated row, do not silently rewrite an
old one. The contract these measure against lives in `ops/autonomy/surface_profile.yaml`
under `surface_capabilities.github`, and in rule 62's surface-transport section.

### 2026-08-29, re-verified 2026-08-30 — Claude Code cloud container, `Quantum-L9/Cursor-Governance`

First measured at `a2f78b5`; every row below re-probed unchanged at `450b7d0`.

| Probe | Result |
|---|---|
| `gh` binary | **present**, `/usr/bin/gh` v2.98.0 |
| `gh api user` | **works** — resolves `cryptoxdog` |
| `gh api repos/Quantum-L9/Cursor-Governance` | **works** |
| `mcp__github__*` tools | **work** |
| `gh auth status` | reports `The token in GH_TOKEN is invalid` — **and exits 0** |
| `gitleaks` | present, `/root/.local/bin/gitleaks` |
| `pre-commit` | present, `/root/.local/bin/pre-commit` |
| `uv` | present, `/root/.local/bin/uv` |
| `semgrep` | **absent** |

Two consequences worth stating plainly.

**`gh auth status` is a misleading detector.** It reports failure and exits 0. A script
branching on its exit code takes the success path while its own output says the
opposite, and a human reading only the text concludes GitHub is unreachable when the
REST route works. Probe the endpoint you need instead.

**The session prompt on this surface asserts there is no `gh` CLI.** That assertion is
false here, as the first row shows. It is harness-owned and there is no in-repo lever
for it (P307 CI-001 R1), so it is recorded rather than fixed: trust the probe, not the
prompt.

### 2026-08-31 — Claude Code cloud container, `Quantum-L9/Cursor-Governance` @ `a221142`

Re-probed while integrating this change. Every row above reproduces **except one**.

| Probe | Result | vs. the row above |
|---|---|---|
| `gh` binary | **present**, `/usr/bin/gh` v2.98.0 | same |
| `gh api user` | **works** — resolves `cryptoxdog`, exit 0 | same |
| `gh api repos/Quantum-L9/Cursor-Governance` | **works**, exit 0 | same |
| `gh auth status` | reports `The token in GH_TOKEN is invalid` — **and exits 1** | **contradicts** |
| `gitleaks` | present, `/root/.local/bin/gitleaks` | same |
| `pre-commit` | present, `/root/.local/bin/pre-commit` | same |
| `uv` | present, `/root/.local/bin/uv` | same |
| `semgrep` | **absent** | same |

The contradicting row is recorded, not merged into the earlier one, per the rule at the
top of this section. It does not weaken the conclusion drawn from it — it hardens it.
The earlier row supported "never gate on `gh auth status`" because the exit code
disagreed with the message. Two containers of the same surface class now return
**different** exit codes for the same message and the same working `gh api`, so the
exit code is not a stable signal in either direction, and a script gating on it fails
unpredictably rather than consistently.

What must not be read into this: the 2026-08-29/30 row is not retracted, and neither
row licenses asserting a mechanism. `gh api` succeeding while the session's own
`GH_TOKEN` is an invalid sentinel remains the only claim either row supports.

### 2026-09-04 — Claude Code cloud container, `Quantum-L9/Cursor-Governance` @ `a4a311e`

Probed during a `/l9-pr-remediation` Converge run over PRs #488 and #489.

| Probe | Result |
|---|---|
| `gh api user` | **works** — resolves `cryptoxdog` |
| `gh api graphql` (any query) | **403** — "only the pinned set of PR-review operations is served" |
| `gh pr list` / `gh pr view` | **403** — both are GraphQL clients |
| `gh api repos/{owner}/{repo}/pulls/{n}` | **works** |
| `gh api repos/{owner}/{repo}/rules/branches/main` | **works** — returns the org ruleset |
| `gh api repos/{owner}/{repo}/branches/main/protection` | **403** "Resource not accessible by integration" |
| `gh api repos/{owner}/{repo}/commits/{sha}/check-runs` | **works** |

**The consequence was a board that could never answer.** `ops/autonomy/pr_board.py`
is the merge authority, and two of its inputs were reachable only by routes this
container refuses: `_pr_view` called `gh pr view` (GraphQL), and
`protection_required` treated the 403 on classic protection as lost telemetry.
Either one alone degraded every verdict to `wait / telemetry unavailable`, so no
PR in the repo could ever be merged by the sanctioned path — an unclearable gate,
which teaches bypassing rather than safety.

Both are now fixed in the helper rather than worked around at the call site: the
view falls back to a REST reconstruction of the same nine fields, and an
unreadable classic-protection source is treated as naming nothing (rulesets still
answer, and GitHub's own `mergeStateStatus` still refuses BLOCKED). The fail-closed
property is unchanged — when *no* transport answers, the verdict is still
`BoardError` → `wait`, never `merge`.

What must not be read into this row: GraphQL being refused here is not a claim
that it is refused everywhere, and the REST fallback is not a licence to prefer
REST where GraphQL answers. The board tries GraphQL first and uses REST only when
that call fails.

### 2026-09-05 — Claude Code cloud container, `Quantum-L9/Cursor-Governance` @ `91daac4`

Probed during the mobile environment audit (`docs/CLAUDE_CODE_MOBILE_ENVIRONMENT_AUDIT.md`),
on a **12-repository container** rooted at `/home/user` rather than a single checkout.

| Probe | Result | vs. the rows above |
|---|---|---|
| `gh api user` | **works** — resolves `cryptoxdog`, exit 0 | same |
| `gh api repos/Quantum-L9/Cursor-Governance` | **works** — `default=main` | same |
| `git ls-remote origin main` | **works** — returns `91daac4…` | new probe |
| `gh auth status` | reports `The token in GH_TOKEN is invalid` — **and exits 1** | matches 2026-08-31, contradicts 2026-08-29/30 |
| `gitleaks` | present, `/root/.local/bin/gitleaks` | same |
| `pre-commit` | present, `/root/.local/bin/pre-commit` | same |
| `uv` | present, `/root/.local/bin/uv` v0.8.17 | same |
| `semgrep` | **absent** | same |

The exit code lands on `1` for the second time out of three measurements. That does not
resolve the split — it confirms the conclusion the 2026-08-31 row already drew: two
values have now been observed for the same message and the same working `gh api`, so the
exit code is unusable in either direction. Nothing here retracts the 2026-08-29/30 row.

**New in this row: the sentinel is measurably one value across five names.**
`GH_TOKEN`, `GITHUB_TOKEN`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` and
`CLOUDSDK_AUTH_ACCESS_TOKEN` all hold a 14-character value with the identical SHA-256
prefix `f07d7417`. Five unrelated providers cannot share one credential, so this is a
placeholder occupying five credential-shaped names — not five degraded credentials. It
strengthens "`gh api` succeeds while the session's own `GH_TOKEN` is an invalid
sentinel" without asserting any mechanism for why.

The Graphiti row in the capability table above ("No bearer; session may be memory-blind")
also reproduces here: `GRAPHITI_MCP_TOKEN` is absent, the CLI adds `Authorization` only
when it is set, and the rendered `.mcp.json` carries `url` with no `headers` — which is
what `mcp.template.json` intends via `_optional_headers`. The audit's F-01 is therefore
scoped to the readiness receipt **labelling** that plane
`Graphiti_authenticated_health: READY`, not to the posture this row already
records. That label is now fixed: the dimension is `Graphiti_reachability`, and
a separate `graphiti_transport_auth` observation reports `UNAUTHENTICATED` here
from the presence of `GRAPHITI_MCP_TOKEN` — the same signal the client and
`mcp.template.json` already branch on. This row's posture is unchanged.

### 2026-09-05 (same container, later probe) — the mechanism, now verified

The row above says the sentinel "strengthens `gh api` succeeds while the
session's own `GH_TOKEN` is an invalid sentinel **without asserting any
mechanism for why**". A later probe in the same container settles the why, with
a control that makes it assertable rather than theorised.

| Probe | Result |
|---|---|
| `gh api user` with `GH_TOKEN`/`GITHUB_TOKEN` **unset** | refuses — "To get started with GitHub CLI, please run: gh auth login" |
| `gh api user` with a deliberately **wrong** token (`ghp_000…`) | **`cryptoxdog`** |
| `curl https://api.github.com/user`, **no `Authorization` header**, via proxy | **200**, `login: cryptoxdog` |
| the same curl with **`--noproxy '*'`** — the control | **401** |
| `$HTTPS_PROXY/__agentproxy/status` | `installedProxyPreconfiguredClis: ["gh"]`, `gitConfigInjection: true`, `gitSshRewrite: true` |

**The egress proxy injects the credential in transit.** Identical request,
identical host; the only variable is the proxy, and authentication appears.
`GH_TOKEN` must merely be *non-empty* for `gh` to consider itself configured —
its **value** never reaches GitHub, which is exactly why the sentinel and a
deliberately wrong token behave alike, and why `gh auth status` can call the
token invalid while `gh api` works.

**What this changes, and what it does not.** `rules/62` says "do not assert a
mechanism the repository cannot verify — record the probe, not a theory." The
repository **can** verify this one: the `--noproxy` control is the verification,
and it is reproducible in any container of this class. So the mechanism may be
stated, provided the control is stated with it. What does not change: the
sanctioned transports (`gh api` REST, `mcp__github__*`), the publication path,
merge authority, and the standing rule that a capability reporting `UNAVAILABLE`
is never a reason to paste a secret.

**Graphiti, probed the same way, gives the opposite answer.** Proxy-bypassed and
direct from the public internet: unauthenticated `GET` → `406` (content
negotiation, not auth); a bogus bearer → identical `406`; no `WWW-Authenticate`;
`tools/list` → `Bad Request: Missing session ID`, a protocol error, never `401`.
The proxy is not gating that host, and the host demands nothing. Whether IP
allow-listing exists that happens to include this container is untested — the
bypassed request still originated here — and settling it needs a different
network. No `initialize` handshake was completed and no group's memory was read.

### 2026-09-19 — Claude Code cloud container, `Quantum-L9/Cursor-Governance` @ `5f9f713`

GraphQL was probed directly for the first time. The refusal is **not** silent: the
403 body names its own replacements, and this row exists because no rule or doc
carried them — which made a transport swap read as a lost capability.

| Probe | Result |
|---|---|
| `gh api user` (REST) | **works**, exit 0 — resolves `cryptoxdog` |
| `gh api graphql -f query='query{viewer{login}}'` | **403** — `GitHub GraphQL is not available from Claude Code sessions` |
| `GET  /repos/{o}/{r}/pulls/{n}/ccr/review_threads` | **works** — returns `{resolved, outdated, path, line, comment_ids[]}` |
| `POST /repos/{o}/{r}/pulls/{n}/ccr/comments/{cid}/resolve` | **works** — returns `{comment_ids, resolved: true}` |
| `POST /repos/{o}/{r}/pulls/{n}/ccr/comments/{cid}/unresolve` | **works** — restores `resolved: false` |

Resolve/unresolve were verified with a reversible round-trip on one thread of
PR #612; state was restored (all seven threads back to `resolved: false`).

**The 403 is above the token, not a scope failure.** The same PAT succeeds on REST
in the same shell. So no credential change, no `add_repo`, and no second PAT
affects it — rule 62 already forbids reaching for one, and this row says why that
prohibition costs nothing.

**The documented replacements**, from the 403 body verbatim:

| GraphQL-only operation | REST route |
|---|---|
| list review threads | `GET  /repos/{o}/{r}/pulls/{n}/ccr/review_threads` |
| resolve / unresolve | `POST /repos/{o}/{r}/pulls/{n}/ccr/comments/{cid}/resolve` \| `/unresolve` |
| auto-merge | `PUT` \| `DELETE /repos/{o}/{r}/pulls/{n}/ccr/auto_merge` |
| ready for review | `POST /repos/{o}/{r}/pulls/{n}/ccr/ready_for_review` |
| convert to draft | `POST /repos/{o}/{r}/pulls/{n}/ccr/convert_to_draft` |

**`ccr/review_threads` emits no GraphQL node id.** That is the load-bearing
consequence, not a detail: the CCR routes key on `comment_id`, so a `thread_id`
(`PRRT_…`) is *unobtainable* on this surface. Any tool requiring one — including
`mcp__github__resolve_review_thread`, whose schema demands a node id — cannot be
made to work here, however the transport is configured. Ledgers key on
`comment_id` instead (`skills/l9-pr-remediation/scripts/`).

**The shell guard did not cover subprocess callers.**
`ops/scripts/lib/gh_graphql.sh` intercepts `gh api graphql` with a *bash function*,
so any Python calling `subprocess.run(["gh","api","graphql",…])` bypassed it
entirely and failed at the network. `gh pr comment` was a second hole — a
GraphQL-backed `gh pr` form absent from that library's guard list, so it failed
while looking allowed. Both are now classified in-process by `_rest_only()`.

### Relationship to the P307 pack

`WIP/8-26-26/environment_experience_improvement_pack_p307_revised` records **CR-105**
("GH_TOKEN and GITHUB_TOKEN are set, but no gh CLI exists to consume them") and
**CR-124** ("Core CLI tooling absent; GitHub work rerouted — gh, gitleaks, semgrep,
pre-commit not installed"). Both carry `status: OBSERVED_CONTEXT_SPECIFIC`, and both
stand: they describe containers that were measured. The table above is a **dated
counter-observation for a different container**, not a correction of theirs. In this
one, `gh`, `gitleaks` and `pre-commit` are present and only `semgrep` is absent.

### 2026-10-21 — Claude Code cloud container, `Quantum-L9/Cursor-Governance` @ `60aee3b`

Measured with the new per-transport probe (`gh_capability_probe` in
`ops/scripts/lib/gh_auth_probe.sh`), which now records each verdict in the Claude
bootstrap receipt as `github_capabilities`. `GH_TOKEN` is the `proxy-injected`
placeholder.

| Probe | Result | vs. the rows above |
|---|---|---|
| `gh api user` (REST) | **works**, exit 0 — resolves `cryptoxdog` | same |
| `gh api repos/Quantum-L9/.github/contents/.github/pull_request_template.md` | **works** — the org PR template `make pr` composes from is readable | new probe |
| `gh api graphql -f 'query={viewer{login}}'` | **refused**, non-zero exit | same |
| `curl https://api.github.com/user` with `Bearer $GH_TOKEN`, through `HTTPS_PROXY` | **200** | **contradicts** the "direct `api.github.com` with the literal string gets 401" note in `environment/agents/adapters/claude-code/web/setup.bootstrap.sh` |
| `gh auth status` | exit **1** while REST works | same (never a capability probe) |

**The direct-API 401 is not universal.** A client that goes through the session
proxy is authenticated by it even with the placeholder token. The 401 recorded for
tools such as zizmor plausibly belongs to clients that bypass `HTTPS_PROXY`; that
is unverified and is recorded as such, not asserted. The receipt's `direct_api`
verdict is now measured per container rather than assumed.

**"Authenticated" was never one fact.** In the same container `rest_user` and
`org_template_read` are OK while `graphql` is refused, so a single boolean could
report a session ready to publish whose template read had never been tried. `make
pr` now proves the template read before pushing (`compose_pr_body.py
--check-template`).

## The rule that does not bend

A capability reporting `UNAVAILABLE`, `DEGRADED`, or `BLOCKED_BY_PLATFORM` is
**never** a reason to paste a credential into this surface. Not `SONAR_TOKEN`,
not `SEMGREP_APP_TOKEN`, not `INFISICAL_CLIENT_SECRET`, not a Graphiti bearer.

The one sanctioned exception (2026-09-24) is the surface's own Infisical machine
identity, `L9_INFISICAL_CLIENT_SECRET`, set once by the operator in the
environment settings — never pasted into a chat, never another agent's
identity, never a second credential. Every other secret is bound from Infisical
in-process and stays out of the environment.

**And there is no containment boundary below the session.** Measured 2026-09-05:
a Task subagent receives **168 of 168** environment variables with identical
digests — every `L9_*`, `GRAPHITI_MCP_URL`, and every credential-shaped name
including `CLAUDE_CODE_MESSAGING_TOKEN`. Child shells inherit the same, across
login, non-login, POSIX and Python-subprocess boundaries alike. Nothing filters
them, and nothing in this repository can: Claude Code's agent definitions carry
`tools` and `model`, not an environment scope.

Nothing real leaks today only because the GitHub, AWS and GCP names all hold one
14-character sentinel. The moment a real credential is proxied here it reaches
every subagent and every child process, unfiltered, whatever any contract says
about which of them may see it. So the rule above is not a preference about
tidiness — it is the only containment this surface has.
Everything an LLM can execute can read that LLM's environment. An unavailable
capability is a delivery problem; a pasted secret is a permanent compromise on
this surface.


## Context7 row after the gate removal (2026-09-19) — supersedes the `context7.mcp` row above

Dated counter-observation, not a rewrite of the row above. `context7` in
`mcp.template.json` was `_requires_env`-gated on `CONTEXT7_API_KEY`, and the
SessionStart hook stripped that variable before projecting on governance
checkouts. Together they turned a missing secret into a silently absent server:
every hosted session lost the docs MCP with nothing failing, and rule 22
mandated a tool that did not exist. Measured on this container at `5f9f713`:
`CONTEXT7_API_KEY` absent, projection receipt `gated_out_servers: ["context7"]`,
no `mcp__context7__*` on the tool surface, SessionStart line blaming
`SKIP_PLUGIN_MARKETPLACE`.

The server now renders unconditionally with its `${CONTEXT7_API_KEY}` header
and the hook no longer strips the variable. With the secret unpopulated the
server **fails to authenticate**, and SessionStart says so and names the fix:
the secret populating (Infisical inventory key `CONTEXT7_API_KEY`, proxied into
the session environment). That is a delivery problem to fix, never a server to
gate out again, and — as everywhere in this contract — never a reason to paste
the value into the account variables field or any file.


## Memory rows after the realignment (2026-09-06) — supersedes the Graphiti rows above

Dated counter-observation, not a rewrite of the rows above. Since campaign
stage C9/C11 (ADR-0030) no surface reaches `GRAPHITI_MCP_URL` and no surface
adds an `Authorization` header for memory: the memory plane is the canonical
`l9-graphite-memory` control plane over **stdio** to the runtime this checkout
binds (`ops/config/memory-binding.json`). What the readiness receipt now
reports is `memory_control_plane_status` from `ops/memory/diagnostics.py`
(`cli` / `control_plane` / `mcp`) and the posture `memory_transport:
stdio-control-plane`; the `Graphiti_reachability` dimension and the
`graphiti_transport_auth` observation described above no longer exist. A
model-controlled surface with the memory package unbound is `memory-blind` for
the honest reason "no runtime bound", never "no bearer", and is still never a
reason to paste a credential.


## Secrets plane, 2026-09-19 — Claude Code cloud container, `Quantum-L9/Cursor-Governance` @ `5f9f713`

A dated row, not a rewrite of any row above.

| Probe | Observed |
|---|---|
| `CLAUDE_CODE_REMOTE_ENVIRONMENT_TYPE` | `cloud_default` |
| `CLAUDE_CODE_REMOTE_ENVIRONMENT_ID` | no `ccpool_` prefix |
| `command -v aws` | absent |
| `aws_cli_preflight.probe()` | `AWS_CLI_NOT_FOUND` |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | hold the 14-character `proxy-injected` sentinel — no credential material |
| `session_start_secrets.py` | `state: unavailable_by_surface`, `surface_class: model_controlled`, exit 0 |
| `SEMGREP_APP_TOKEN`, `SONAR_TOKEN` | `infisical-machine-absent` (unbound) |
| `GITHUB_TOKEN` | bound from `env` |

The AWS CLI is absent here **by design**: a model-controlled surface holds no
Infisical bind, no PAT and no bearer, so there is no login seed for the plane to
read. Before this row, `bootstrap_agent_environment.sh` counted that absence as
DEGRADED, and `shared_bootstrap` — and with it `overall` — read DEGRADED on an
otherwise clean hosted bootstrap. That is a false DEGRADED: the same class of
lie as a false READY, and just as expensive to chase.

The plane now carries a tri-state, so the probe stays truthful and only the
scoring is classified:

| State | Meaning | Exit | Counts DEGRADED |
|---|---|---|---|
| `ok` | AWS authorized, Infisical profile seeded | 0 | no |
| `unavailable_by_surface` | model-controlled surface holds no credential plane | 0 | **no** |
| `failed` | a surface that *should* bind, did not | 1 | yes |

Only `model_controlled` earns the carve-out. A `ccpool_` self-hosted pool and an
operator machine *can* hold credentials, so AWS absence there is a real fault
and still degrades. A present-but-broken CLI (`AWS_NOT_AUTHORIZED`, `TIMEOUT`)
is a fault on **every** surface, hosted included.

The plane stays visible either way: the SessionStart report renders the state as
`aws-cli: n/a — unavailable by surface`, distinct from both `ok` and `FAILED`,
and the receipt's `ok` field still reads `false`, because the plane did not bind.
Nothing here is a reason to install a CLI or paste a credential — see **The rule
that does not bend** above.

## Secrets plane, 2026-09-24 — supersedes the 2026-09-19 carve-out above

A dated section, not a rewrite. The operator decided that Infisical is the agent
secret vault, that secrets are not optional on any surface, and that the
bootstrap diverges by peer.

- **Claude (this surface): one bootstrap secret, no AWS.** It binds through its
  own Infisical machine identity: `L9_INFISICAL_CLIENT_SECRET` plus the
  non-secret `L9_INFISICAL_CLIENT_ID`, set once in the environment settings. No
  AWS preflight runs here and no AWS code is imported.
- **Cursor / operator: unchanged.** AWS CLI preflight, then the existing profile
  or the AWS login seed that writes it; the `aws-cli` line still reports it.
- **No carve-out.** `unavailable_by_surface` is retired. This surface without its
  identity reports `state: failed` and the fix; the reporter's
  `infisical-identity` line is FAILED. The tri-state table above is historical.
- **What the model can read.** On this surface the bootstrap secret is visible
  to the session like every environment value (there is no containment boundary
  below the session, as measured above). The control is scope: a dedicated,
  least-privilege, revocable identity per surface. Bound secrets are held
  in-process by `capability_bind` and never exported.
- **HTTP/1.1.** `ops/lib/safe_https.exchange` sent HTTP/1.0, which this
  container's egress answers with `426 Upgrade Required` for every origin tried
  (Infisical, Context7), so no Infisical bind could have succeeded here. It now
  sends HTTP/1.1.

| Probe (this container, 2026-09-24) | Observed |
|---|---|
| `safe_https` HTTP/1.0 → `app.infisical.com/api/status` | `426 Upgrade Required` |
| same, HTTP/1.1 | `200` |
| HTTP/1.1 Universal Auth login with a fake identity | `401 Invalid credentials` (the path reaches auth) |
| Context7 through `vault_mcp_bridge` (no key) | `initialize` + `tools/list` answered |
| `CONTEXT7_API_KEY` via `capability_bind --check` (no identity set) | `infisical-machine-absent` |

## Org `.github` reads, 2026-10-21 — Claude Code cloud container, `Quantum-L9/Cursor-Governance` @ `adc654f`

`make pr` could not open a PR from this surface: the body composer read the org
PR template only over REST, and the gateway scopes REST to the session's own
repositories. `add_repo` cannot widen that scope for `Quantum-L9/.github`
(dot-named repositories are refused). Git is not scoped the same way.

| Probe (this container, 2026-10-21) | Observed |
|---|---|
| `gh api repos/Quantum-L9/.github` | `403` — "GitHub access to this repository is not enabled for this session" |
| `curl https://api.github.com/repos/Quantum-L9/.github` via proxy | `403`, same body |
| `add_repo Quantum-L9/.github` (`access: push`) | refused: name begins with `.` |
| `git ls-remote https://github.com/Quantum-L9/.github HEAD` | `c52b4f7f…` |
| `raw.githubusercontent.com/Quantum-L9/.github/HEAD/.github/pull_request_template.md` | `200` |

**Consequence.** Every read of `<owner>/.github` goes through
`ops/scripts/org_dotgithub.read_org_file`: REST first, then the same path at the
same default-branch head commit over git (`ls-remote` + shallow fetch into a
throwaway bare repository). Both transports failing is still an error. Callers:
`compose_pr_body.resolve_template` (PR template) and
`compose_issue_body._fetch_org_form` (issue forms, which had silently fallen
back to the governance fork's copy on this surface). The guard in
`ops/scripts/tests/test_org_dotgithub.py` fails any other module that calls the
REST route directly.

## Org `.github` reads, 2026-11-16 — `Quantum-L9/.github` is private; supersedes the git and raw rows of 2026-10-21

The owner made `Quantum-L9/.github` private. The 2026-10-21 git row (`ls-remote`
answered with no credential) and raw row (`200`) held only because the repository
was public, so the anonymous transport the reader fell back to no longer exists.

| Probe | Session started **without** `.github` (owner's screenshot, 2026-11-16) | Session started **with** `.github` (this container, `Quantum-L9/Cursor-Governance` @ `890c2ba`) |
|---|---|---|
| `gh api repos/Quantum-L9/.github/contents/.github/pull_request_template.md` | `403` — "GitHub access to this repository is not enabled for this session" | `200`; `repos/Quantum-L9/.github` reports `private: true` |
| `git ls-remote https://github.com/Quantum-L9/.github HEAD`, `GIT_TERMINAL_PROMPT=0` | `fatal: could not read Username for 'https://github.com': terminal prompts disabled` | `dd780b9…` |
| `add_repo Quantum-L9/.github` | refused: name begins with `.` | not needed |
| same `ls-remote` with `-c credential.helper='!gh auth git-credential'` | not probed | `dd780b9…` (the helper does not disturb the proxy's own git credential) |
| `gh api repos/Quantum-L9/.github/actions/permissions/access` | not probed | `403` — "Access to this GitHub Actions path is not permitted through this proxy" |

**Consequence.**

- On a Claude Code cloud session `<owner>/.github` is reachable only when the
  session was **started** with it selected; nothing inside the session can widen
  that. `org_dotgithub.read_org_file` now says so in its error when REST reports
  the session-scope refusal and git also fails.
- Both readers (`org_dotgithub.git_read`, `ensure_authority_checkout.sh`) offer
  `gh auth git-credential` after any helper already configured, so local surfaces
  whose `gh` can read the repository keep working. Still fail-closed; still no
  stale fallback.
- In GitHub Actions a repository's `GITHUB_TOKEN` cannot read `.github`. Trusted
  (non-PR) checkouts pass `secrets.GH_TOKEN`, never persisted. PR-triggered verify
  jobs hold no secret by contract and cannot read it; that needs an owner decision.
- GitHub serves org-wide default community-health files only from a **public**
  `.github` (GitHub docs, "Creating a default community health file"). Repositories
  without their own copies stop inheriting them.
- Reusable workflows under `Quantum-L9/.github/.github/workflows/` resolve for
  other repositories only when the repository's Actions access setting is
  "Accessible from repositories in the organization" — a human setting this
  surface cannot read or change.

## Swarm child launch, 2026-11-17 — coding-agent mode binds only when the child starts from `.github`

Evidence for the `child_launch` rule and the `repositories_attached_at_launch`
invariant in `governance/cto-mode/MODE.yaml` 1.3.0, and for
`cto_mode.py launch-spec`. Rows record what each session observed; earlier rows
stand as written. This section contradicts three statements of the protocol v2
text it amends: that a child is launched with its primary repository as the
session source, that `.github` reaches every pool agent through the campaign
environment's repository list, and that a child never calls `add_repo` for
Cursor-Governance.

| Session | Sources at start | Observed |
|---|---|---|
| `session_017xwbxuuFEgQyuo4WWHaGNH` | `[l9-graphiti-memory]` | coding-agent mode BLOCKED on `l9.projection/coding-agent-execution@1`: no reachable `Quantum-L9/.github` authority checkout (as reported to the CTO session) |
| `session_017xwbxuvTfannDBGFVqH8ct` | `[.github]`, then `cursor-governance` via `add_repo` | `.github` reachable at `dd780b9` (as reported to the CTO session) |
| `session_017xwbxuvn1zQGzdYT5aPg5e` (this lane) | `[.github]`, created in environment `env_01MraPSE4aEFGiZ9G917SNR6`, whose repository list is `[.github, Cursor-Governance]` (environment listing as reported by the CTO session) | Only `.github` was attached at start, so the environment's repository list did not attach Cursor-Governance to this `create_session` child. SessionStart governance refresh `fetch-failed`; `/root/.cursor-governance` at the snapshot `1d79d50`, lacking `ops/autonomy/session_role.py`; `ff.sh --ssot` failed `could not read Username for 'https://github.com': terminal prompts disabled` until Cursor-Governance was attached. The first `add_repo Quantum-L9/Cursor-Governance` (push), issued on a system-notification turn, was refused by the auto-mode classifier; after the operator allowed `add_repo` it attached. `ff.sh --ssot` then reached `005f3ca`; `ensure_authority_checkout.sh` printed `AUTHORITY: PROVISIONED path=/root/.l9/authority/.github main=dd780b9`, non-shallow, HEAD = origin/main; `coding_agent_mode.py on` reported `ACTIVE`, `ADMITTED_AND_CURRENT`, bundle `@f8e44d1536cb` at origin/main `@dd780b957b30` |

**Consequence.**

- A Claude Code cloud swarm child is created with `source_url`
  `https://github.com/Quantum-L9/.github`. Nothing inside a session can add it later
  (`add_repo` refuses dot-named repositories; scope is fixed at start), and an
  environment's repository list does not attach it.
- In the bootstrap sitting, before role registration, the child attaches its
  primary repository (push) and Cursor-Governance (read, or push when primary) with
  `add_repo`, then catches its governance clone up with `ff.sh --ssot` when
  `session_role.py` is missing. Attachment stays in the bootstrap sitting, never
  mid-lane.
- The authority checkout is resolved in the same order as
  `ops/scripts/coding_projection_status.py`: an explicit path, then
  `L9_AUTHORITY_ROOT`, then `L9_AUTHORITY_MANAGED_ROOT` or the managed
  `$HOME/.l9/authority/.github`, then `.github` inside or beside the workspace.
  The child passes that resolved path to both the non-shallow check and
  `--authority-root`. `ensure_authority_checkout.sh` does not create the default
  path when `L9_AUTHORITY_ROOT` is set, and it provisions `L9_AUTHORITY_MANAGED_ROOT`
  when that variable relocates the managed checkout. The row above records the
  default path this container provisioned; that path is the fallback. The child
  never clones `.github` itself.
- A Cursor Task is not a Claude Code cloud session. It does not call `add_repo`
  or `register_repo_root`. It registers its role from the local lane checkout the
  Task was given. The attachment bullets above are the Claude Code cloud path.
- `add_repo` may still prompt or be refused by the host's permission layer
  (observed above). That is the `permission_precondition` in the contract: reported
  once at launch, not worked around.

## Swarm child launch, 2026-11-20 — one bootstrap path; supersedes the launch source and child bootstrap of 2026-11-17

Operator decision, 2026-11-20: "child coding agents must bootstrap using the same
bootstrap you use to bootstrap i do NOT want a parallel bootstrap script or
pipeline" and "remove the parallel child bootstrap script entirely i want ONE path
for agents". This section supersedes, in the 2026-11-17 section above, the
`.github` launch source, the governance `add_repo` attach, the `ff.sh --ssot`
catch-up, and the DEGRADED start with `l9-materialize-governance`.

| Session | Sources at start | Observed |
|---|---|---|
| `session_017xwbxxspzyYrgdmJ6qyzwV` (CTO) | `[Website-Bot]`, environment `env_01MraPSE4aEFGiZ9G917SNR6` | Setup cloned governance; SessionStart provisioned `/root/.l9/authority/.github` (non-shallow, HEAD `c788b99` = origin/main); architect and CTO mode `ACTIVE` |
| `session_017xwbxy1eHaEhir9EvqXXUd`, `session_017xwbxveWk5awtt6H4w9Ksy` | `[.github]`, same environment | Setup started DEGRADED; the environment's stored Setup stub (`L9_STUB_REVISION=2026-11-20.2`, condensed to the field limit) carried no `l9_install_child_bootstrap`, so `$HOME/.l9/bin/l9-materialize-governance` never existed; both children held at CTO-BLOCKER before role registration |
| `session_017xwbxvHpnzTWw3vcxnoVVo` | `[Website-Bot]`, same environment, no `add_repo` | `$HOME/.cursor-governance` at `7921359`; `$HOME/.l9/authority/.github` non-shallow, HEAD `c788b99` = origin/main; `bootstrap-state.json` `READY` |

**Consequence.**

- A Claude Code cloud swarm child is created with its lane's primary repository as
  `source_url`, exactly as the CTO session is started. The environment's Setup
  script and SessionStart are its whole bootstrap: they provide the governance
  clone and the `Quantum-L9/.github` authority checkout.
- There is no child-only bootstrap. `l9_install_child_bootstrap`,
  `l9-materialize-governance`, its user-scope allow rules and the DEGRADED start
  are removed from the Setup stub; a session whose Setup finds no governance
  source fails closed, child or not.
- A child calls `add_repo` only for further repositories in its campaign set, never
  for governance. A missing governance clone or authority checkout is CTO-BLOCKER,
  never a workaround, and no brief carries a bootstrap step.

## Swarm child launch, 2026-11-20 (later) — Cursor-Governance is every child's session source; supersedes the launch source of the section above

Operator ruling, 2026-11-20 (verbatim): "the way you just launched [the EIE and CEG
canary] agents is how all agents must be launched using swarm protocol - they loaded
Perfectly." This section supersedes, in the 2026-11-20 section above, the rule that a
child's `source_url` is its lane's primary repository, and the rule that a child calls
`add_repo` only for further repositories. The one-bootstrap-path rule stands unchanged.

| Session | Launch arguments | Observed (as reported by the CTO session `session_017xwbxvn4RrcFtW27s3aYG4`) |
|---|---|---|
| `session_017xwbxwRYfYS9DoHzuPpL5n`, `session_017xwbxvNFTA46kLjbBF3E7P` (EIE and CEG canaries, 19:34Z) | `source_url` = `https://github.com/Quantum-L9/Cursor-Governance`; `effort` `medium`; `permission_mode` `auto`; tags `cto:`, `lane:`, `campaign:`; `append_system_prompt` = the role contract; lane repository attached by the child with `add_repo` (push) | Setup cloned governance from the session's Cursor-Governance checkout and ran its normal `web/setup.sh`; both loaded cleanly |

**Why Cursor-Governance and not the lane repository.** The Setup stub clones
governance from github.com and, when it holds no credential for it, from the
session's own Cursor-Governance checkout. A lane repository as session source
therefore works only while Cursor-Governance stays publicly clonable; with
Cursor-Governance as source it works either way.

**Consequence.**

- `cto_mode.py launch-spec` emits `source_url` =
  `https://github.com/Quantum-L9/Cursor-Governance` for every lane, `model` (from
  `--model`; the contract pins no model identifier), `effort` and `permission_mode`
  from `governance/cto-mode/MODE.yaml`, and every lane repository except
  Cursor-Governance under `add_repo` with push. A contract declaring any other source
  is refused (`CHILD_SESSION_SOURCE_UNSUPPORTED`).
- The child confirms `$HOME/.cursor-governance/.git` and
  `$HOME/.cursor-governance/ops/autonomy/session_role.py`, else CTO-BLOCKER; then
  attaches its lane repository with `add_repo` (push), clones it and calls
  `register_repo_root`. A lane in Cursor-Governance attaches nothing.
- `launch-spec` and `child-prompt` refuse (exit 4,
  `LAUNCH_PREFLIGHT_STUB_REVISION_DRIFT`) while the running session's
  `L9_STUB_REVISION` differs from the repository stub's, using
  `verify_account_env.py`'s revision logic. The environment's field at
  `2026-11-20.2` against the repository's `2026-11-20.3` is how children started
  degraded. `--allow-stub-drift "<reason>"` is the logged operator override.
- The Setup field text is `docs/account-fields/SETUP_FIELD.txt`, rendered from
  stub revision `2026-11-20.4` (81 lines, comments and blank lines stripped). The
  stub now only obtains the governance clone, fail-closed, and hands off;
  normalization, scrubbing, the durable env and the notes run from
  `web/setup.bootstrap_steps.sh` inside `web/setup.sh`, unchanged and in order.
  Re-paste that file before launching children, or the preflight refuses.

## Host and environment conditions, 2026-12-01 — one dated row per condition

Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane G10, written at `Quantum-L9/Cursor-Governance`
`7ae4290`. Each row names a condition a session met with no documented response, how to
confirm it, and the sanctioned action. **Source** is the campaign item that reported it
(`docs/campaigns/12-01-26/CG_Governance_Friction_Campaign_v1/SOURCE_EVIDENCE.md`); a row is a
reported condition, not a measurement from this container. A session that observes
something different adds a new dated row; it does not edit this one.

| Condition | Symptom | Confirm | Sanctioned action | Source |
|---|---|---|---|---|
| Repository `.venv` missing or broken after a container restart | Imports fail; `.venv/bin/python` absent or does not start, while the fingerprint stamp under `~/.l9/claude/` survives | `<repo>/.venv/bin/python -c ''` exits non-zero | `bash "$HOME/.cursor-governance/environment/agents/adapters/claude-code/hooks/session_deps_cloud.sh" --workspace <repo> --budget 0` repairs in the foreground (G07, #1212, on `main` since `cc22c20`): it waits for a background worker holding that repository, exits 1 when a repository stays unproven and 2 when it refuses. Never `pip install` into the host interpreter. A `REFUSED python3 -m venv` line (also in `~/.l9/claude/deps-refusals.log`) means the host does not satisfy `.python-version`/`requires-python`: provide `uv` or the pinned interpreter; do not build on the host minor | B1, B6, T10 |
| Consumer services (Postgres, Redis) down after a restart | Integration tests fail on connection refused | The consumer repository's own health or status target | Run the consumer repository's own service target (the consumer names `make services-up`; not verifiable from this repository). Governance holds no service logic. A test that fails for this reason is an environment defect under rule 95: report it, never skip or mock it away | B2, B6 |
| A computer folder is listed but not offered to the cloud session | `request_computer_folder` cannot be called for it | `list_computer_folders` shows it under `cannot_be_used` with a reason, or the computer `online: false` | Relay that reason and its explanation once. Do the work in a session that runs on that computer. Never clone or copy around the boundary | C5 |
| Memory connector does not connect (`CONNECT_TIMEOUT`) | Memory MCP tools absent or failing; SessionStart memory line not OK | The connector's tool call fails, or the SessionStart memory status line is not `OK` | Report `memory: UNAVAILABLE` once and continue: repository work needs no memory receipt (CANONICAL_LAW §8.9). Retry by calling the connector's tool later. Never paste a provider URL or bearer, and never reroute a model write through the operator CLI (memory rows of 2026-09-06 above) | T2 |
| `codeload.github.com` or a GitHub archive URL refused (403) | A dependency install that downloads `…/archive/…` or `codeload.github.com/…` fails | The `[agent-proxy]` lines name the host and status | Report the blocked host; do not retry or route around it (`/root/.ccr/README.md`, "403 / 407 from the proxy"). Source-equivalent alternative: `git fetch` the pinned commit over the git proxy and record that sha as source-equivalent. Allowing `codeload.github.com` in the environment is operator decision D5 (OPEN); no session changes the environment for it | T12 |
| GitHub Actions outage | Checks stay queued, or jobs fail with GitHub-side errors unrelated to the diff | The same job is queued or red on the base `main` and on unrelated PRs (`gh api repos/{o}/{r}/actions/runs?head_sha=<sha>`) | Show it is not the PR's: red on the base too. At most one re-run (`POST …/actions/runs/{run_id}/rerun-failed-jobs`). Never an empty commit or close-and-reopen to restart CI. Report the blocker once and wait for the next event | S16 |
| Worker restart drops in-flight calls | A turn or background task is lost; SessionStart runs again with `resume` | Background processes are gone; the last tool result never arrived | Re-read current state first (`git status`, the PR, the notification queue). Re-issue only idempotent calls. A push, comment or cross-session message is re-sent only after confirming it did not land | S25 |
| Green CI does not wake the session | Every check on the head completed, no event arrived | `gh api repos/{o}/{r}/commits/<sha>/check-runs` shows every run completed | Keep one `send_later` check-in about 50 minutes after the last activity (a CTO uses `cto_wakeup` in `governance/cto-mode/MODE.yaml`); on waking, re-read the PR. Never poll with `sleep` | S34 |
| Clock drift, or a retired MCP tool | Times in a notification disagree with the local clock; an `mcp__github__*` tool is absent | `date -u` against the notification's queued-at time | Run `date -u` before reporting any time, and quote server times as server times. An absent GitHub MCP tool is a transport swap to `gh api` REST (rule 62), not a lost capability | S36 |
| Read-only baseline worktree refused | `git worktree add --detach` is denied by the worktree isolation gate | The gate's denial names `worktree_add_wired.sh` | `bash ops/scripts/worktree_add_wired.sh --detach <path> <rev>` (same arguments as `git worktree add`). The isolation escape variables are human/ops only | S59 |

### Merge transport — supersedes the "Autonomous merge" row of "What IS valid" above

That row says merge needs a scoped receipt and that `gh pr merge` is GraphQL. The
GraphQL half still holds; the transport has moved. The merge transport is
`ops/autonomy/stack_safe_merge.py` with `--repo`, `--pr`, `--head-sha` and `--run`, which
merges over REST (`PUT repos/{o}/{r}/pulls/{n}/merge`) first and refuses a moved head.
Who may run it is merge authority, unchanged by this row: CANONICAL_LAW §6.2.13–§6.2.16,
`ops/autonomy/merge_gate.py`, and, inside this campaign, decision D1 (only the master
merges).

## Memory rows, 2026-12-01 — the hosted OAuth memory door; supersedes the stdio rows of 2026-09-06 and the "Canonical memory" row of "What IS valid" above

Campaign `memory-last-mile-v1`, lane CG-DOCS, written at `Quantum-L9/Cursor-Governance`
`78cc374`. Dated counter-observation: the rows above stay as the record of what was true
when they were written. The 2026-09-06 section's "stdio to the runtime this checkout binds",
and the "Canonical memory (`ops.memory.cli` / MCP stdio)" row, no longer describe the agent
lane. CANONICAL_LAW §8.10 makes the agent MCP transport native authenticated Streamable
HTTP to the one C1 Memory 3.0 `MemoryService`; stdio and any local bridge are not that
transport, and a package that only knows stdio is `UPSTREAM_BLOCKED`, never installed as a
fallback. The operator CLI `python -m ops.memory.cli` is not the agent transport
(§8.10 item 7). Unbound or failing is still `memory: UNAVAILABLE`, never a reason to paste a
URL, bearer or client secret.

The door is the resource `https://memory.quantumaipartners.com/mcp` (its own audience),
issuer `https://quantum-ai-partners.us.auth0.com/`, PKCE S256, scopes `memory.read` and
`memory.write` (`ops/config/memory-auth0-onboarding.yaml`). Every agent client below is a
public client: no client secret exists for it, and none belongs in any file.

### Agent lane, per actor

**Source** distinguishes what this repository records on disk from what the campaign
reported. "Bound" means the actor binding on the operator subject in
`L9_MEMORY_OAUTH_ACTORS_JSON` (Infisical project `l9-graphite-memory`), written by
`ops/secrets/provision_memory_operator_grants.py` (mapping `ACTOR_BINDINGS`,
`OPERATOR_ANCHORS`). That binding was applied in production on 2026-12-01 at 18:06 UTC for
all five actors below, all to **one** operator subject (decision D9). That is a campaign
report, not a measurement from this container: no production read was made for this row.

| Actor (`l9.actor-registry/global@1#…`) | Surface | Onboarding client | Client id recorded on disk | Binding | Source |
|---|---|---|---|---|---|
| `cursor` | `cursor-ide` | `cursor-native` | yes | operator anchor (identifies the subject) | onboarding file; D9 |
| `claude-code` | `claude-code-web`, `claude-code-cli` | `claude-account-connector` (account-managed connector; `project_mcp_entry: false`) | yes | operator anchor | onboarding file; D9 |
| `manus` | `manus-cloud` | `manus-native` (`app_type: spa`, `grant_subject_type: user`) | yes | bound | onboarding file; D9 |
| `codex` | `codex-cli` only | `codex-native` (loopback `http://127.0.0.1:8788/callback`) | `null` on `main` @ `78cc374`; recorded by PR #1292 | bound | D9; D4C |
| `gemini` | `gemini-cli` | `gemini-native` (loopback `http://localhost:8789/oauth/callback`) | `null` on `main` @ `78cc374`; recorded by PR #1292 | bound | D9 |

A binding names the actor the service attributes a write to; it grants no namespace. Write
grants are the actor's `assigned_groups` in `environment/agents/agent_registry.yaml`,
whatever door is used (rule 03). From this date codex holds `cursor-governance`,
`l9-graphiti-memory` and `l9-node-template` (decision D4C); gemini is unchanged.

For codex and gemini the hosted OAuth door is canonical (decision D18). Their per-agent
memory bearers `L9_MEMORY_TOKEN__CODEX` and `L9_MEMORY_TOKEN__GEMINI` are retired and no
longer named in the registry (PR #1283 retires them in the adapters). Their `assigned_groups`
remain the grants of the local signed-agent fallback door.

### Limitation — codex cloud

`codex-cloud` has **no** memory door. The codex scope is `codex-cli` only (decision D4C).
The onboarding file declares no codex-cloud callback, because Codex cloud does not host the
`codex-native` client (its remote MCP for ChatGPT web routes through plugins). A Codex cloud
task is therefore memory-blind: it reports `memory: UNAVAILABLE` once and continues. It does
not borrow the `codex-native` client, another actor's connector, or the operator CLI.
The registry still lists `codex-cloud` among codex's `surface_refs`; that is an identity
assignment and grants no door.

### Hook lane — M2M quota exhaustion, 2026-12-01

| Condition | Symptom | Confirm | Sanctioned action | Source |
|---|---|---|---|---|
| Auth0 machine-to-machine quota exhausted for the `l9-memory-hooks` client | The hosted hook carrier's token request is refused with `M2M quota has been fully utilized for this calendar month`; every hook record parks in `.l9/memory/relay/outbox.jsonl` with outcome `RELAYED` | `python -m ops.memory.relay status` lists owed entries whose reason is the token refusal | Nothing is asked of the agent and no record is dropped (CANONICAL_LAW §8.15, which supersedes §8.12 items 3 and 4; §8.15 items 4 and 5). The token stays cached **in-process only** (§8.15 item 1; decision D3: no disk cache). The mitigation is lazy issuance plus bounded batching, CANONICAL_LAW §8.15 (Master-CTO decisions D3, D7 and D17 (memory-last-mile-v1), approved by the operator on 2026-12-01; ADR-0055 amendment of 2026-12-01; PR #1287): a process asks for a token only when it sends a record, so an empty Stop or SessionStart asks for none, and a refused request is not repeated by that process; records from envelopes that do not admit `close` are queued and flushed through one token at the first of session close, the oldest record reaching 15 minutes, or 20 records. A failing flush holds the next attempt off 15 minutes. The quota itself is not raised and no `read:logs` / `read:stats` grant is added (D3). On `main` since #1287 (`810224e`); before it, §8.12 items 3 and 4 ran as written | Campaign `memory-last-mile-v1`, lane HOOK-TOKEN |

A cloud container reclaimed before the session close loses the records queued since the last
flush (CANONICAL_LAW §8.15 item 5). While the hosted service accepts flushes, the maximum is one window per session: fewer than 20 records. While every flush is refused (for example an exhausted token quota), the queue is not bounded and a reclaimed container can lose all of it; those records were never reported OK.
