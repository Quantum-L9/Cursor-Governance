# Lane GITLEAKS-RULES: the local secret scan extends gitleaks' default rules

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, group (a). Ruling GITLEAKS-RULES: A (keep the config local, extend the defaults). Steps under Q-1334-RED: A (spec first, then the auditor's red test, then the fix on GATE).
- Builder: b3. The auditor writes the red test; the builder never edits it.

## Finding

`/.gitleaks.toml` on `main` (`3208766c`) has a `title` and a global `[allowlist]` of paths. It has no `[[rules]]` and no `[extend]`. A custom config with no rules and no extend loads zero detection rules, so the local secret step of `make pr` cannot find anything. CI's scan uses gitleaks' built-in default config (including `generic-api-key`), so a leak is caught only after it has been pushed.

Reproduced read-only with gitleaks 8.24.3 against a temp tree holding one never-valid, run-time-generated `ghp_`-shaped token:

| Config | Exit | Leaks |
|---|---|---|
| `.gitleaks.toml` as on `main` | 0 | 0 |
| same file plus `[extend]` / `useDefault = true` | 1 | 1 |
| the extended file, token under an allowlisted `reports/` path | 0 | 0 |

So the extended file detects the token, and the existing path allowlist still applies on top of the default rules.

## Invocation site

- `make pr` reaches `ops/scripts/run_pr_gate.sh:989`, which runs `ops/scripts/run_pr_security.sh --mode gate "$WS"`. `make pr-security` and `make pr-security-full` reach the same script from `ops/make/publish.mk:52,57`.
- `run_pr_security.sh:55` sets `GITLEAKS_CONFIG="${GITLEAKS_CONFIG:-$GOV_ROOT/.gitleaks.toml}"`. `GOV_ROOT` is the governance checkout that runs the script (`:18`, two directories above `ops/scripts`), not the workspace. The same file therefore governs the local scan for every consumer repository that publishes through the governance `make pr`.
- `run_pr_security.sh:250` passes `-c "$GITLEAKS_CONFIG"` only when the file exists. `:265` runs `gitleaks dir --redact --exit-code=1 --no-banner -c … <temp tree of changed files>`, and the job is started as a wave job at `:513`.
- Version: gitleaks `8.24.3`, pinned once at `ops/scripts/bootstrap_agent_environment.sh:47` (`GITLEAKS_PIN`). The script warns, and does not fail, on a mismatch.

## Verified key

The gitleaks `v8.24.3` README (configuration section) says, verbatim: `useDefault will extend the default gitleaks config built in to the binary`, shown as `[extend]` / `useDefault = true`. It also says `useDefault and path can NOT be used at the same time`. The global `[allowlist]` (singular) is still documented in that version as "a global allowlist which has a higher order of precedence than rule-specific allowlists". Context7 was not reachable from this surface (its MCP server is unauthorized), so the official README at tag `v8.24.3` is the source. The table above confirms the behaviour against the pinned binary.

## Change (builder, after GATE)

- `/.gitleaks.toml` (root-protected, append-only per `ops/config/root-file-protection.json`): append an `[extend]` table with `useDefault = true`. Keep `title` and every `[allowlist]` path byte-identical. Add no `disabledRules`, no new allowlist entry and no `path`.
- Then run the extended config once over the whole repository tree. Report every new hit, classified as true secret, fixture or false positive. Report any true secret to the CTO by path only, never by value.

## Acceptance

1. Auditor's red test, committed first on this PR: it plants a run-time-generated, never-valid token in the default rules' shape in a temp tree and runs `make pr`'s secret step (`run_pr_security.sh`'s gitleaks job, with the repository's `.gitleaks.toml`). The step must FAIL. It is red at the spec head and green after the change.
2. The existing path allowlist still suppresses a planted token under an allowlisted path.
3. The scan uses no repository-wide allowlist widening, `nosemgrep`, `--no-verify` or bypass variable.
4. `ops/scripts/tests/test_pr_security_speed.sh` and the targeted tests that own `run_pr_security.sh` stay green. Full suite NOT RUN (gate).

## Non-goals

`run_pr_security.sh` behaviour, the gitleaks pin, CI's gitleaks workflow (l9-ci-core), and history-wide secret scanning.

## runtime-impact

Every `make pr` run, in this repository and in any consumer that publishes through the governance `make pr`, starts finding default-rule secrets in changed files before the push. A file that holds such a token today fails the local gate on its next change, so the full-tree hit report in the change step must come before merge.
