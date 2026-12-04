# V4 source discovery — 2026-12-03 (late ET), read-only

Every head below was re-resolved through `gh api repos/Quantum-L9/<repo>/commits/main` and equals the local
checkout and the V3 pin. **No in-scope repository moved since V3**, so V3 source coordinates remain current.
Method: one read-only verification lane per repository group (source reads at the pinned head, REST GETs of
runs/jobs/check-runs, and scratch-copy reproductions made with `git archive HEAD`; no checkout was modified, no
workflow re-run, no secret read). Verdicts: CONFIRMED / INVALIDATED / ALREADY_FIXED / UNKNOWN(missing proof).

| Repository | main (== V3 pin) | Latest GitHub release |
|---|---|---|
| l9-ci-core | `e59d14cb153bb84a08267ff907baf1a95772092d` | v2.0.0 (2026-08-29) |
| l9-ci-sdk | `e9407b71054eca7d2c1c2fdef9e63e6dbf268a02` | v1.0.0 (2026-07-31) |
| l9-ci-debt-intelligence | `3838b5a6f41a00a056aab55a220fc94041874282` | none |
| l9-ci-debt-resolver | `4da3302d8f2aa9fad35d47ac589c216fd9627ed5` | none |
| l9-ci-debt-lsp | `2f912a7dee0cdeba27f2d5479c310eedcc05fecb` | v1.0.0 (2026-11-24): wheel, sdist, SHA256SUMS; **no VSIX** |
| l9-assurance | `42fd8d578601b1517d6449ad565f3ba4a336f321` | none |
| l9-harness | `dcd461c26417020523cf0fa26b2a9ba119ee5360` | none |
| l9-pr-repair | `921b2fc48d8f7aad7b87c4a7fe99a6d2b41eae93` | none |
| l9-observability-core | `45d925fc10a2b75d7973879ca3e754f44dd61201` | none |
| Quantum-L9/.github | `95015fcb19fa5125073d38b1f706088676853598` | — |
| Cursor-Governance | `e8c1bdcdfce333682e3a0b7db44d62fc462c495d` | v3.0.0 |

## Control plane (observed by the planner session directly)

- `repos/Quantum-L9/<repo>/rules/branches/main`, all nine: org ruleset `21895545` supplies the required-workflow
  rule (`.github/workflows/org-ci.yml@refs/heads/main` in l9-ci-core) and the required check
  `Analyze (central Core)` with `strict_required_status_checks_policy: false`. **No `merge_queue` rule** on any of
  the nine. **DX02 CONFIRMED at current state.**
- l9-ci-sdk additionally carries repository ruleset `20147356`: required check `Lint, type-check, test, coverage`,
  `strict=true`. (New; V3 did not record it. Relevant to G: SDK already has a strict native check.)
- `orgs/Quantum-L9/rulesets/*` is not reachable from this session (gateway scopes REST to repositories). Org-level
  ruleset readback stays with the organization control-plane owner.
- Memory (cursor-governance namespace) carries operator constraint record `33621db0-d4cf-4019-8abb-160d96092731`
  (2026-11-15): *"if any changes to l9-ci-core will make downstream consumers fail ci or need a version bump or
  repin DO NOT DO IT"*. Binding on every Core order (D19).
- The hosted memory principal is **not authorized to read** namespace `l9-ci-debt-intelligence` (refusal observed).
  Recorded as an environment gap, not a campaign blocker.

## Intelligence (`3838b5a6`)

1. **DX01 CONFIRMED, reproduced.** `tests/architecture/test_publication_boundary.py:31-44` walks `ROOT.rglob("*")`,
   excluding only `.git` (line 42). `Repo.mk:16-23` creates `$(CURDIR)/.venv`; `.github/workflows/deep-plan.yml:142-145`
   runs `make setup` then `make test`. Scratch copy: clean tree `1 passed`; with an untracked `.venv/lib/x/cacert.pem`
   `1 failed`. **New:** no nightly after run 47058828209; all 10 deep-apply runs 2026-11-24..12-03 failed (9 on
   `3838b5a6`) — the deep suite has been red for nine days. No `git ls-files`/tracked-inventory helper exists to reuse.
2. **Placeholder prevention rules CONFIRMED.** `compilation/emitters.py:38-56` emits `language: generic`,
   `rule.kind: candidate_placeholder`, regex literal `L9_CANDIDATE_<fingerprint[:16]>`; `regression.py:11-14` only
   asserts event-class and fingerprint equality (self-matching). Candidates come from recurrence-fingerprint rows
   (`candidates.py:64-131`).
3. **No telemetry→effectiveness path CONFIRMED.** LSP telemetry goes `http_ingress.py:179-221` →
   `LspTelemetryAdapter.project` → corpus only. `effectiveness` is imported only by `cli.py:16-20`;
   `OutcomeStore.ingest` is reachable only via the `ingest-effectiveness-outcome` CLI over a hand-supplied JSON
   with pack/rule ids prefilled (`effectiveness/validation.py:65-79`). No materializer exists.
4. **Signed pack publisher CONFIRMED, never run.** `.github/workflows/publish-defense-pack.yml` (dispatch-only):
   verify-compilation → assemble → sign → verify → immutable release `defense-v<version>`; key secret name
   `L9_DEFENSE_PACK_PRIVATE_KEY_B64` in environment `defense-<channel>`. Runs total 0; releases 0. Secret presence UNKNOWN.
5. **Listener: delivery CONFIRMED, durable storage UNKNOWN.** Run 47058892963 job 144089093693 POSTed to
   `https://feedback.quantumaipartners.com/api/v1/events`: status `delivered`, provider 201. No readback endpoint or
   `verify_store` evidence exists in the repository.
6. Execution contract: `l9.repo-execution/v2`, `make-v2`, phases setup/validate/check/test-fast/test. `repo-check`
   runs ruff only — **no mypy** although repository `CLAUDE.md` names mypy as part of the local gate (new finding).

## SDK (`e9407b71`; PR #154 head `221da6ed`)

1. **DX04 CONFIRMED, root cause located.** Check-runs `Lint, type-check, test, coverage` (job 143620416215) and
   `Analyze (central Core)` (job 143620416758) fail on
   `test_audit_a_file_hidden_by_a_conftest_fails_the_guard` (1 failed, 906 passed, 31 skipped). Guard baseline is
   `every = _collected_files("-o", "addopts=")` (`tests/repository/test_pr_test_coverage.py:88`, pytest
   `--collect-only`, lines 58-79): conftest `pytest_collection_modifyitems`/`collect_ignore` removes the file from
   both `every` and `selected`, so the oracle confirms itself. The `collect_ignore` subcase (lines 247-256) is
   unreached (loop stops at first assert). Fix: derive `every` from on-disk `python_files` under `testpaths`
   (lines 82-104 only); auditor tests at lines 170-288 are not to be edited.
2. **No public evaluator CONFIRMED.** `.l9/public-api.yaml` lists 11 packages; none exposes a session, overlay or
   source-string evaluator. Nearest public, file-based path: `l9_ci.providers.SemgrepProvider` +
   `ProviderExecutionRequest(repository_root, output_path, …, targets)` (`l9_ci/providers/spi.py:21-34`),
   `l9_ci.identity.resolve_rule_identity`, `l9_ci.rulesets.semgrep.ruleset_dir(language)`.
   Lane B therefore needs an SDK public-API decision (versioned `.l9/public-api.yaml` change).
3. **Teachable rule family CONFIRMED with caveats.** `l9_ci/rulesets/semgrep/python/l9-routing.yml` AST-ROUTING-001..004
   at lines 10/112/321/365, **all `mode: shadow`**. Semgrep is an external binary (runtime deps are jsonschema,
   referencing, PyYAML). `tests/rulesets/test_semgrep_rule_fixtures.py` skips when semgrep is absent (line 35) and
   pins only `gateclient-bypass-execute`; `.pyfixture` annotates only 003/004.
4. **No repair-validation producer** in `l9_ci` (nearest: non-public `l9_ci/baseline/comparison.py`,
   `l9_ci.gates.evaluate_gate`). Resolver owns its own validation document (D05 holds).
5. `l9.finding-bundle/v1`, schema 1.2.0, `l9_ci/contracts/bundle.py:15-16,116`; schema
   `l9_ci/schemas/v1/finding-bundle.schema.json`.
6. Execution contract `make-v2`; `PYTEST_FAST_PATHS` (Repo.mk:56) excludes `tests/commands` and `tests/rulesets` on main.

## Resolver (`4da3302d`)

1. **Self-confirming validation CONFIRMED (partial).** `validation/json_gateway.py:101-111` passes every `graph_delta`
   step without running anything; `calculate_graph_delta` (131-137) copies `expected_*` from the plan; only
   `changed_paths` (124) is observed. `finalize_validation` (158-169) returns `passed` with the **supplied**
   `validation_result_id`. Real steps (`original_failure`, `targeted_test`, `affected_contract`) do run through the
   allowlisted `ValidationCommandRunner` (`validation/runner.py:14-30,80-116`), but commands come from the supplied
   document and **there is no pre-patch reproduction** (`runtime/remediation_service.py:60-62`). Sole caller:
   `remediate-offline` (`cli.py:349`); no workflow uses it.
2. **Evidence intake defect CONFIRMED (new specificity).** `sdk/finding_bundle_adapter.py` correctly accepts only
   `l9.finding-bundle/v1` and imports no SDK private module, **but the workflow does not use it**:
   `.github/workflows/resolver-feedback.yml:86,91` take `bundles[0]`; `:112-131` hand-write an
   `l9.sdk-knowledge-document/v1` with empty `entities/tests/contracts/findings`. `RESOLVER_REF 4e0ecf05` (`:46`) is
   7 commits behind main. Sole caller: Intelligence `resolver-feedback-listener.yml:35` →
   `resolver-feedback.yml@37300d0f` (`secrets: inherit`). Core does not call it.
3. Remote push code (`remote/git.py:139-149`) is reachable only from `RemoteResolutionService`, which nothing calls;
   no PR creation anywhere. Branch policy refuses main/master/trunk/production/release and requires `resolver/`
   prefixes; protected paths in `remediation/policy.py:46-58`. Delegation to PR Repair sends
   `remote_authority_granted: False` and is unreached.
4. Feedback: `l9.intelligence-feedback-event/v1`, idempotency key hash of pseudonym/fingerprint/attempt/state/rerun/
   validation ids, 409 = duplicate, `Retry-After` honoured; outbox durable only on the runner (uploaded on failure).
5. `make-v2`; **`Repo.mk:29-32` runs mypy as `-@mypy`** (failures ignored) — new finding. Main CI: last 10 runs success.

## LSP (`2f912a7d`)

1. **Binding fail-closed CONFIRMED.** Only implementation of `AnalysisSession` (`analysis/sdk_protocol.py:9-75`) is
   `UnavailableAnalysisSession` (`analysis/null_sdk.py:7,65-73`), hard-wired at
   `runtime/analysis_service.py:38-39` / `server.py:66`. An opened document gets exactly one warning
   `l9.analysis.incomplete` at 0:0 (`diagnostics/limitations.py:21-31`).
2. **No rule execution CONFIRMED.** Packs install only via CLI `install-pack` (`cli.py:54-65,121-130`); Ed25519 verify
   (`packs/signature.py:13-41`), checksum/compat/retirement checks with quarantine; activation via
   `ActivationManager`; retirement registry is read-only (no writer). `rules/compiled_rules.json` written by
   `server/corpus_refresh.py` is read by nothing.
3. **Telemetry schema complete; nothing emits.** `schemas/lsp/telemetry-event.schema.json` carries pack id/version and
   canonical rule id (attribution-capable). Emission only via client request `l9/telemetry/report`
   (`server.py:295-322`), which the in-repo VS Code client never sends; `rule_outcome`, `pack_activated`,
   `pack_rollback` are never emitted although `runtime/capabilities.py:62` claims `rule_outcomes: True`.
4. **New packaging defect:** `SCHEMA_ROOT = Path("schemas/lsp").resolve()` (`server.py:60`, `cli.py:22`) is
   cwd-relative while the wheel packages only `src/l9_debt_lsp`: an installed server started outside the checkout
   cannot find its schemas. Extension `vscode/` v0.2.0 launches `python3 -m l9_debt_lsp.server`; settings
   `l9CiDebt.pack.activeVersion` / `l9CiDebt.telemetry.enabled` are unread.
5. `make-v2`; **`Repo.mk:32` runs `-@mypy`** (ignored). Main CI all success.
