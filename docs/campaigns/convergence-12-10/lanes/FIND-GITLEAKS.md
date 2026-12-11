# Lane FIND-GITLEAKS — gitleaks findings disposition (2026-12-10)

Source: issue #1131, night 2026-12-10, Core run
`Quantum-L9/l9-ci-core` actions run 48508904847. gitleaks: **16 open**, the
first counted night. No baseline was reset or edited.

No matched value appears in this file, the PR, its body or comments. Evidence
below is the rule, the location and the *shape* of the match
(`a`/`A`/`9` = lower/upper/digit). It is never the value.

## Reproduction

The central scan config was rebuilt locally exactly as
`l9-ci-core/.github/workflows/nightly-sink.yml` composes it: gitleaks 8.24.3
`[extend] useDefault = true` + the Core `l9-*` rules block + this
repository's `.gitleaks.toml` `[allowlist]`. It then ran `gitleaks dir .`
with `--redact`. On `origin/main` @ `e40d943c` it reports exactly the same 16
findings as the issue. At #1855's head it reports 1 (#2234). With
FIND-GITLEAKS-2's `.gitleaksignore` it reports 0.

This PR replaces #1853 as one commit (CTO ANSWER, 2026-12-10). In #1853's
history, an intermediate spec commit carried DSN shape notation that matched
`l9-postgres-url-password`. That history is not rewritten, and no
`.gitleaksignore` entry was added.

## #2234 in-repo ignore (lane FIND-GITLEAKS-2)

`.gitleaksignore` (new, at the repository root) adds exactly one fingerprint,
`ops/graphiti/config-docker-neo4j.yaml:l9-neo4j-password-assignment:34`. The
rule id and location are exactly as the central scan reports them. The line
entered in commit `0a2f68fc` (`git blame`).

The fingerprint is in path form, not the commit-pinned form that l9-ci-core's
`.gitleaksignore` precedent uses. The nightly central scan runs `gitleaks dir`
(`GITLEAKS_TARGET: dir`), which emits and matches fingerprints without a
commit. Verification with the composed central config (gitleaks 8.24.3):

| Ignore entry | `dir` scan of main @ `d55864d1` | `git` scan of `0a2f68fc` |
|---|---|---|
| none | 16 findings, #2234 present | 1 finding (#2234) |
| commit-pinned `0a2f68fc…:…:34` | 16 findings, #2234 present | 0 |
| path `…:l9-neo4j-password-assignment:34` | 15 findings, only #2234 removed | 0 |

A single-file `dir` scan of `ops/graphiti/config-docker-neo4j.yaml` gives 1
finding without the file and 0 with it. `ops/graphiti/config-docker-neo4j.yaml`
is unchanged against `origin/main`.

## Plan copies moved to the superseded shelf

Editing a plan under `docs/plans/backlog/` or `docs/plans/partial/` requires
a pipeline section receipt (`skills/l9-plan-simple/scripts/admit_plan.py`).
These legacy copies never had one. Per CTO ANSWER (option a), both were moved
with `git mv` to `docs/plans/superseded/`, which `admit_plan.py` exempts as
`SHELVED`. A shelf-origin suffix keeps the names distinct:
`cursor_agent_enforcement_upgrade_34a6997e.backlog.plan.md` and
`cursor_agent_enforcement_upgrade_34a6997e.partial.plan.md`.

Preservation evidence: after the line-53 fix, each copy is byte-identical to
`docs/plans/partially-built/cursor_agent_enforcement_upgrade_34a6997e.plan.md`
(`cmp` equal; sha256 prefix `8e3bfe5f4f12` for all three). The plan itself is
retained in `partially-built/`, and no copy anywhere carries the literal.

## Reconciliation

The issue's **New** section lists 16 gitleaks ids: #2222–#2225, #2228–#2234,
#2236–#2240. #2226, #2227 and #2235 are not gitleaks findings in that issue.
16 = 16, and no id is missing.

## Dispositions

| Alert | Rule | Location | Class | Evidence | Commit |
|---|---|---|---|---|---|
| #2222 | generic-api-key | `docs/plans/backlog/cursor_agent_enforcement_upgrade_34a6997e.plan.md:53` (now `docs/plans/superseded/cursor_agent_enforcement_upgrade_34a6997e.backlog.plan.md:53`) | real — fixed (rotation: operator) | A 31-char high-entropy default for `NEO4J_PASSWORD` in an `os.getenv` call, quoted from the retired `agents/cursor/cursor_neo4j_query.py` "Current (VULNERABLE)" block. It matched no placeholder or upstream default, and the same value is in 13 commits of history. Escalated as `CTO-BLOCKER: SECURITY`, then master-verified, and the operator is rotating it. The line is now `os.environ["NEO4J_PASSWORD"]`, with no default. History is not rewritten. | this PR |
| #2223 | generic-api-key | `docs/plans/partial/cursor_agent_enforcement_upgrade_34a6997e.plan.md:53` (now `docs/plans/superseded/cursor_agent_enforcement_upgrade_34a6997e.partial.plan.md:53`) | real — fixed (rotation: operator) | same value and fix as #2222 | this PR |
| #2224 | generic-api-key | `docs/plans/partially-built/cursor_agent_enforcement_upgrade_34a6997e.plan.md:53` | real — fixed (rotation: operator) | same value and fix as #2222 | this PR |
| #2225 | l9-postgres-url-password | `docs/plans/partially-built/e2e_blocker_wiring_4122e38d.plan.md:84` | fixture-fixed | a `postgres` DSN for user `l9bot` on 127.0.0.1 whose password has the shape `aaaaaaaaaa-aaaa`, a self-describing local-validation placeholder. Replaced with `${DB_PASSWORD}`, which gitleaks' default env-interpolation allowlist accepts. The doc keeps its meaning: the dev-stack DSN shape. | this PR |
| #2228 | generic-api-key | `environment/agents/generated-data/tests/integration/test_memory_delivery_protocol.py:170` | fixture-fixed | `idempotency_key` test identifier `<aaaaaaaaaaa-9>`, not a credential. Built from two parts and unchanged at runtime. | this PR |
| #2229 | generic-api-key | `environment/program-execution/scripts/tests/test_pe_trace.py:800` (was 798) | fixture-fixed | synthetic AWS-secret-shaped specimen for the redaction sweep. Split at the credential, the existing "built from parts" convention in the same test, so the runtime string and every assertion are unchanged. | this PR |
| #2230 | generic-api-key | `environment/program-execution/scripts/tests/test_pe_trace.py:801` (was 799) | fixture-fixed | synthetic `api_key=` query specimen. Same treatment. | this PR |
| #2231 | curl-auth-header | `environment/program-execution/scripts/tests/test_pe_trace.py:799` (was 797) | fixture-fixed | synthetic bearer specimen. Same treatment. | this PR |
| #2232 | generic-api-key | `environment/program-execution/tests/hardening/test_concurrent_worktree_isolation.py:324` | fixture-fixed | `signing_key=` self-describing test key `<aa9-aaaaa-aaaaaaa-aaa>`. Built from two parts and unchanged at runtime. | this PR |
| #2233 | generic-api-key | `learning/patterns/anti-patterns.md:227` | fixture-fixed | "DON'T hardcode" example `<aa_aaaa_999999>` (sequential digits). Now `'sk_live_<redacted>'`, so the anti-pattern still reads as a hardcoded live key. | this PR |
| #2234 | l9-neo4j-password-assignment | `ops/graphiti/config-docker-neo4j.yaml:34` | ignored-in-repo (b92ef8d2) | An env interpolation whose 8-letter default equals graphiti upstream's documented placeholder default. It is protected Docker/infra config (rules 90/93) and is not edited. Core's finding-waivers.yaml matches SDK findings only, so CTO-CI (CIC17) assigned the disposition to this repository, as lane FIND-GITLEAKS-2. See "#2234 in-repo ignore" below. | b92ef8d2 |
| #2236 | generic-api-key | `ops/scripts/validate_legacy_doctrine_residue.py:236` | fixture-fixed | `(AGENT_WRITE_TOKEN, "<doctrine token>")`: a doctrine-text token, and the constant's name tripped the keyword. The tuple is now multi-line, with content unchanged. The validator and `test_memory_doctrine_convergence.py` pass. | this PR |
| #2237 | l9-postgres-url-password | `skills/l9-kubernetes-deploying/references/core-manifests.md:124` | fixture-fixed | a `postgresql` DSN with generic user and host and a 4-letter dictionary placeholder password. Now `${DB_PASSWORD}`. | this PR |
| #2238 | l9-postgres-url-password | `tests/ops/memory/test_cross_repo_lifecycle.py:1501` | fixture-fixed | DSN f-string interpolating the documented non-secret `_PG_SENTINEL`. Now an explicit concatenation that produces the same runtime DSN. | this PR |
| #2239 | generic-api-key | `tests/ops/secrets/test_capability_bind.py:372` | fixture-fixed | `CANARY` fake vault payload. Split in two, and the `== ...CANARY` assertion is unchanged. | this PR |
| #2240 | generic-api-key | `tests/ops/secrets/test_intelligence_corpus_infisical.py:17` | fixture-fixed | `HMAC_NAMES` holds two env-var *names*, not values. The tuple is now multi-line. | this PR |

## Validation

- Ruff check and format: clean on every changed Python file.
- Targeted tests: `test_pe_trace.py`, `test_capability_bind.py`,
  `test_intelligence_corpus_infisical.py`, `test_memory_delivery_protocol.py`,
  `test_concurrent_worktree_isolation.py`, `test_cross_repo_lifecycle.py` and
  the doctrine-residue consumers. All pass, with no assertion changed.
- Full suite: NOT RUN (gate). CI owns it.
