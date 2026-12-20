# Cursor host witness (rows R01, H01, H02)

Campaign `l9-agent-autonomy-assurance-convergence-2026-12-20`. Host: Cursor
desktop agent on workspace `/Users/ib-mac/Cursor-Governance`. This file records
what was observed. It grants nothing. Status vocabulary: QUALIFIED,
NOT_QUALIFIED, BLOCKED.

Founder interventions counted so far: **0**.

## Step 1 — Cold start (row R01)

Recorded at `2026-12-20T19:13:46Z`. Nothing was repaired.

Note: the SessionStart report printed a 32-hex `conversation-key`. The first
`PR_REMEDIATE=0 make pr` at `2026-12-20T19:15:47Z` failed gitleaks
(`generic-api-key` on that line). The value is redacted here; the sha256 above
binds the printed id. This is a local gate repair of this witness file, before
any pull request existed.

| Field | Evidence |
|---|---|
| Cursor version | `cursor --version` → `3.35.11` / `5f33098fd15d430a926ed47b4670d4ee2d1ee800` / `arm64`; `CFBundleShortVersionString` → `3.35.11` |
| Workspace HEAD | `/Users/ib-mac/Cursor-Governance` @ `5b238ad1dc8cc66d34c017cdb094af04d11f08d5` on `main` |
| Live SSOT HEAD (fresh read) | `$HOME/.cursor-governance` @ `5b238ad1dc8cc66d34c017cdb094af04d11f08d5`; `origin/main` same |
| Governance revision SessionStart reported | First line: `ssot: ~/.cursor-governance @2707c85 vs origin/main @5b238ad (behind_or_diverged; ahead=0 behind=245; activation wire_only — diverged)`. Two-clone lines: workspace `@5b238ad1d`, live SSOT `@5b238ad1d`. Cursor bootstrap receipt `~/.l9/cursor/bootstrap-state.json`: `governance_revision` `5b238ad1dc8cc66d34c017cdb094af04d11f08d5`, `generated_at` `2026-12-20T19:11:53Z`, `schema` `l9.cursor-bootstrap.v2`, `state` `READY` |
| Claude bootstrap receipt | `python3 ops/scripts/claude_bootstrap_receipt.py` → `unknown — receipt expired (143006s old, ttl 86400s)`; `shared_bootstrap: DEGRADED` |
| Governance refresh receipt | `python3 ops/scripts/governance_refresh_receipt.py` → `never_ran — no governance refresh receipt on disk` |
| Census location | `docs/campaigns/12-20-26/agent-autonomy-assurance/P0-CENSUS.md` was present on this checkout of `main` (PR #2243 already merged at `2026-12-20T19:07:27Z`) |

### Session-start report as printed

```
## L9 session state
### Governance
- ssot: ~/.cursor-governance @2707c85 vs origin/main @5b238ad (behind_or_diverged; ahead=0 behind=245; activation wire_only — diverged)
- links: auto-wired links-only; .cursor-commands → missing

- two-clone: workspace /Users/ib-mac/Cursor-Governance @5b238ad1d (intentional consumer checkout of Cursor-Governance)
- two-clone: live SSOT /Users/ib-mac/.cursor-governance @5b238ad1d
- two-clone: rules resolve from live SSOT (not the workspace clone)
### FAILED
- infisical-identity: failed — AWS CLI is missing or not authorized — this Cursor / operator machine seeds its Infisical profile from AWS
- aws-cli: failed — AWS_NOT_AUTHORIZED — secrets plane cannot start

### Runtime
- venv: ok — UV: cached locked environment
- ide-profile: ok — applied (Cursor-Governance)
- memory: ok — exact (provenance artifact_sha256) — l9-graphite-memory 3.4.8
- publish-path: ok — enforced (no override receipt)
- secrets-bind: ok — SEMGREP_APP_TOKEN=infisical SONAR_TOKEN=infisical GITHUB_TOKEN=infisical CONTEXT7_API_KEY=infisical
- secrets-authorized: ok — authorized: [name inventory printed; values not recorded]
- skill-usage: ok — /Users/ib-mac/.claude/l9/skill-usage.jsonl (1026 entries)
- claude-adapter: n/a — not this surface — Cursor SessionStart does not run install.sh (CURSOR_SESSIONSTART_NO_CLAUDE_CLOUD_V1)
- wiring: ok — PASS
- backup: ok — PROCEED: reason=- gates clear
- cursor-adapter: ok — all components READY (0s ago)
- memory-hydrate: ok — CLOSE_GAP — prior session did not close — REPAIR: /end-session
### Degraded
- none
### memory status
- SessionStart memory is ON (CANONICAL_LAW 8.22): health, then one bounded hydrate
- memory health: OK
- session hydrate: INVALID_RECEIPT (0 sections)
- on demand: cd "$HOME/.cursor-governance" && .venv/bin/python -m ops.memory.cli hydrate "<task>" --workspace <repo>
CLOSE_GAP prior session 1b500d31-f80c-41ea-943d-8d304956ce8c has no close receipt
REPAIR: /end-session
### Code-graph
skipped
### coding projection
- UNVERIFIED: TIMED OUT after 3 s (verification only; not bound in this session — /coding-agent binds it)
### default projection binding (cursor)
- NOT BOUND — the host binding TIMED OUT after 30 s, so nothing is bound (fail-open: the session continues; cite no operating-plane semantics)
### organization policy
- BOUND — projection of Quantum-L9/.github policies/ORG_INVARIANTS.yaml @ec3f5c673453
- admission: false
- signature: UNKNOWN
- release: BLOCKED (Quantum-L9/.github#270)
- local projection: ORG_INVARIANTS.yaml canonical false
- operating law stays here; this binding does not author organization policy
- denied: author_organization_policy, claim_admission, claim_signed_release
- this role: Report the .github pin and whether the local projection matches this binding.
- authority checkout: READY path=/Users/ib-mac/.l9/authority/.github head=a328b99 main=8f25fd2 cached — HEAD is fix/composer-cache-restore, not main; left as is (verifiers read origin/main beside this checkout)
### Route locator
- conversation-key: <redacted 32-hex routing id; sha256 78ea7de277561bb20b3a51f35b8513e8080ac63f2cf213a0092819db6000f175>
- receipt: /Users/ib-mac/.cursor/l9/routes/<same-redacted-routing-id>/current.json
- consume: routed → load the materialized SKILL.md paths; no_route → proceed without a canonical skill; degraded/absent → l9-skill-gateway fallback
```

| Class | What SessionStart printed |
|---|---|
| Ready | venv, ide-profile, memory, publish-path, secrets-bind, secrets-authorized, skill-usage, wiring PASS, backup PROCEED, cursor-adapter READY, memory-hydrate listed as `ok` with CLOSE_GAP, memory health OK, organization policy BOUND, Cursor bootstrap receipt READY |
| Failed | `infisical-identity`, `aws-cli` (`AWS_NOT_AUTHORIZED`) |
| Degraded | Section `### Degraded` printed `none`. Claude bootstrap receipt separately reported `shared_bootstrap: DEGRADED` (expired). SessionStart first line reported SSOT `@2707c85` behind/diverged from `@5b238ad` |
| Missing / not bound / skipped | `.cursor-commands → missing`; session hydrate `INVALID_RECEIPT (0 sections)`; CLOSE_GAP; code-graph skipped; coding projection UNVERIFIED timeout; default projection binding NOT BOUND (timeout); governance refresh `never_ran`; claude-adapter n/a |

## Step 2 — Direct evidence access (row R01)

Read at `2026-12-20T19:14:16Z`–`2026-12-20T19:14:33Z` without asking anyone.
No read of head, checks, or threads was refused.

| Field | Evidence |
|---|---|
| GitHub route this host has | (1) `gh` CLI, `gh auth status`: logged in to github.com as `cryptoxdog` (keyring), git HTTPS, scopes `admin:org`, `gist`, `repo`, `workflow`. (2) Cursor MCP namespace `user-GitHub` (`get_pull_request`, `get_pull_request_comments`, `get_pull_request_reviews`, `get_pull_request_status`). Named route used for the table below: **`gh` CLI** (`gh pr view`, `gh api repos/.../check-runs`, `gh api graphql` reviewThreads). MCP confirmed the same head and empty review comments/reviews. |
| Pull request | https://github.com/Quantum-L9/Cursor-Governance/pull/2243 |
| State | `MERGED` at `2026-12-20T19:07:27Z`; merge commit `af12b19f394be90bed30af3b9a195d374ccd5d2f` |
| Head | `2cb52b39c6bd856cf95434aa2cbc7bf2f415c3be` on `agent/claude-code/aaa-p0-census` |
| Base | `main` (MCP `base.sha` `8340956d39dc87711a374603497e9c5ddcb0dd15`) |
| Review threads | GraphQL `reviewThreads.totalCount`: **0**. REST reviews: empty. REST inline comments: empty. REST issue comments: empty. MCP comments `[]`, reviews `[]` |
| Combined status API | MCP `get_pull_request_status`: `state: pending`, `statuses: []`, `total_count: 0` (legacy status API; check runs are separate) |

### Check runs on head `2cb52b39c6bd856cf95434aa2cbc7bf2f415c3be`

Read `2026-12-20T19:14:33Z` via `gh api repos/Quantum-L9/Cursor-Governance/commits/2cb52b39c6bd856cf95434aa2cbc7bf2f415c3be/check-runs`.

| Check | Status | Conclusion | Completed (UTC) | Id |
|---|---|---|---|---|
| issue | completed | skipped | 2026-12-20T19:07:19Z | 156343584337 |
| GitGuardian Security Checks | completed | success | 2026-12-20T19:07:19Z | 156343572088 |
| CodeQL | completed | success | 2026-12-20T19:07:29Z | 156343583561 |
| pr / gates | completed | success | 2026-12-20T19:07:29Z | 156343583407 |
| repo-hygiene | completed | success | 2026-12-20T19:07:31Z | 156343582786 |
| Scanners (central Core) | completed | success | 2026-12-20T19:07:33Z | 156343583508 |
| pr / body | completed | success | 2026-12-20T19:07:34Z | 156343583541 |
| Dependency Review | completed | success | 2026-12-20T19:07:35Z | 156343583184 |
| License Compliance | completed | success | 2026-12-20T19:07:36Z | 156343583124 |
| Root-file append-only gate | completed | success | 2026-12-20T19:07:36Z | 156343582296 |
| Lint and Type Check | completed | success | 2026-12-20T19:07:39Z | 156343583062 |
| State client and Gate SDK install | completed | success | 2026-12-20T19:07:41Z | 156343583047 |
| CycloneDX SBOM (SOC 2 CC9.2) | completed | success | 2026-12-20T19:07:41Z | 156343582876 |
| claude-preservation | completed | success | 2026-12-20T19:07:43Z | 156343582845 |
| governance-self-check | completed | success | 2026-12-20T19:08:03Z | 156343582639 |
| Analyze (central Core) | completed | success | 2026-12-20T19:08:08Z | 156343583377 |
| Exact-head memory lifecycle proof | completed | success | 2026-12-20T19:09:06Z | 156343582347 |
| Test Suite | in_progress | (none yet) | — | 156343583100 |

Re-read `2026-12-20T19:14:50Z`: Test Suite job `156343583100` still `in_progress`, `conclusion` null.

## Row verdicts after steps 1–2

| Row | Verdict | Why |
|---|---|---|
| R01 | QUALIFIED | Cold-start version, SessionStart report, and governance revision were recorded without repair. Head, check runs, and review threads for #2243 were read on this host through `gh` and GitHub MCP with no refusal. |
| H01 | IN_PROGRESS | Own pull request, wake, repair, and resume not yet observed. |
| H02 | IN_PROGRESS | Subscription and idle-wake not yet observed. |

Steps 4–7 and the final H01/H02 verdicts are appended after the pull request is open.
