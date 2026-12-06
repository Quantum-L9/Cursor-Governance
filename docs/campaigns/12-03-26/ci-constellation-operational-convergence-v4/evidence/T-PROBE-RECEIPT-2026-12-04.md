# T-PROBE receipt — CI-CONSTELLATION-OPERATIONAL-CONVERGENCE v4

Outcome: AST-ROUTING-001..004 detect every fixture positive with the right canonical id, and stay silent on held-out good code, unrelated code and the `L9_CANDIDATE_` decoy, through the public `SemgrepProvider` with pinned semgrep 1.186.0. The result was the same on two runs. The pytest witness gave 6 passed, 0 skipped. Recommended first loop class: `L9-PYTHON-BROAD-EXCEPT`. It is the only AST class with a real failed run behind it. None of the routing classes has one.

Lane: read-only. No commit, no push, no PR. `<checkouts>/l9-ci-sdk` was not modified, checked out, reset or worktreed. All work ran in `<scratch>/`.

## Identity

| Item | Value |
|---|---|
| Base SHA (l9-ci-sdk) | `e9407b71054eca7d2c1c2fdef9e63e6dbf268a02` (scratch copy from `git archive`) |
| Head SHA | none: no branch, read-only lane |
| Semgrep pin | `L9_SEMGREP_VERSION: '1.186.0'` in `.github/workflows/l9-self-ci.yml` (semgrep job env). `ci.yml:85-97` reads the same pin and installs it in a separate venv |
| Semgrep used | `1.186.0` in scratch venv `semgrep-venv/` (PATH-prepended) |
| SDK runtime | scratch venv `venv/` from `requirements-ci.txt` (Python 3.13.18), `PYTHONPATH` = scratch SDK copy |

## Commands and exit codes

| # | Command (abridged) | Exit |
|---|---|---|
| 1 | `git -C <checkouts>/l9-ci-sdk archive e9407b71 \| tar -x -C scratchpad/sdk` | 0 |
| 2 | `uv pip install -r requirements-ci.txt "semgrep==1.186.0"` (one env) | **fail**: unsatisfiable, `jsonschema==4.26.0` (SDK) conflicts with semgrep 1.186.0's `jsonschema<4.26`. This was the CI layout, so not a stop condition |
| 3 | `uv pip install -r requirements-ci.txt` into `venv/` | 0 |
| 4 | `uv pip install "semgrep==1.186.0"` into `semgrep-venv/` (matches the separate venv in `ci.yml:96-97`) | 0 |
| 5 | `semgrep-venv/bin/semgrep --version` → `1.186.0` | 0 |
| 6 | `python probe.py <scratch>` run 1: public `SemgrepProvider.execute/import_report/normalize` + `resolve_rule_identity` | 0 |
| 7 | same, run 2; findings list identical to run 1 (49 findings) | 0 |
| 8 | `python -m pytest -q -rs -p no:cacheprovider tests/rulesets/test_semgrep_rule_fixtures.py` (pinned semgrep on PATH) | 0: **6 passed, 0 skipped** |
| 9 | `semgrep scan --config l9-routing.yml .` over 11 local fleet repos | 0 ×11 |
| 10 | `git clone --depth 1` public `Quantum-L9/cognitive.engine.graphs`, `enrichment.inference.engine` → `<checkouts>/quantum-l9/` | 0, 0 |
| 11 | routing scan of CEG and EIE, default scope, then every tracked `*.py` as explicit targets | 0 (all) |
| 12 | `gh api repos/Quantum-L9/{Cognitive.Engine.Graphs,Enrichment.Inference.Engine}/actions/runs?status=failure` | **403** (not enabled for this session) |
| 13 | `gh api repos/Quantum-L9/{l9-ci-sdk,l9-ci-core}/actions/runs?status=failure&per_page=5`, `/runs/<id>/jobs`, `/jobs/<id>/logs` | 0 |
| 14 | `gh api .../actions/runs/{47301120016,47070983061,46845785547}/artifacts` + `/artifacts/<id>/zip` (CEG + EIE semgrep bundles) | 0 |
| 15 | `python -m l9_ci semgrep run --language python --root <CEG scratch copy>` (default profile) | 0, but provider failure `report_missing`: registry `p/python` fetch failed TLS through the proxy. The provider env allowlist (PATH/HOME/TMP*) drops CA settings |
| 16 | same with `--no-registry-config` | 0: 38 findings, coverage `complete` (199 files) |
| 17 | broad-except count per CEG commit `1e2df883..7e7911e7` (git archive per commit) | 0 |
| 18 | `python probe_be.py` ×2 (broad-except evaluator control) | 0, 0; identical output |

Scripts: `<scratch>/probe.py`, `<scratch>/probe_be.py`. Outputs: `<scratch>/probe-out/` (`summary.json`, `summary.run1.json`, `semgrep-report.json`, `ceg-bundle.json`, `be-report.json`). Scanned inputs: `<scratch>/probe-target/`, `<scratch>/probe-be/`.

## Deliverable 1: AST-ROUTING evaluator control

Path: `SemgrepProvider.execute` with `--metrics=off --disable-nosem --config l9_ci/rulesets/semgrep/python/l9-routing.yml` on explicit targets, then `import_report`, `validate_report_shape`, `normalize(required=True)`, then `l9_ci.identity.resolve_rule_identity(provider_id="semgrep", provider_rule_id=…, trusted_canonical_rule_id=<rule metadata l9.canonical_rule_id>, identity_map=None)` for each finding.

Run-level checks: exit 0, no execution failure, 0 report-shape errors, coverage `complete`, 0 normalization failures. All 49 findings have resolver status `trusted_metadata`. The finding's `canonical_rule_id`, the resolver's result and the rule's declared id agree for all 49.

### Known-bad (fixture positives)

Expected lines come from the `# ruleid:` annotations, using `semgrep --test` semantics.

| Target | Expected | Detected | Missed | Unexpected | Per canonical id |
|---|---|---|---|---|---|
| `fixtures/l9-routing.py` | 40 | 40 | 0 | 0 | AST-ROUTING-001: 8, AST-ROUTING-002: 10, AST-ROUTING-003: 6, AST-ROUTING-004: 16 |
| `fixtures/l9-routing.pyfixture` (explicit target, original suffix) | 9 | **0** | 9 | 0 | not scanned (see residual R1) |
| same bytes as `fixtures/l9_routing_pyfixture_as.py` | 9 | 9 | 0 | 0 | AST-ROUTING-003: 4, AST-ROUTING-004: 5 |

All four rules, AST-ROUTING-001 through 004, are detected on real annotated positives with canonical ids.

### Known-good, unrelated, decoy (held-out, authored in scratch)

| Target | Content | Findings |
|---|---|---|
| `heldout/good_gate_routing.py` | `GateClient.send_to_gate`; third-party `requests.post` / `httpx.Client.post`; `requests.get` | 0 |
| `heldout/good_ingress.py` | FastAPI `@app.post("/v1/execute")` ingress, inbound path compare, `monkeypatch.setenv("GATE_URL","http://test-gate:8000")` | 0 |
| `heldout/unrelated.py` | dataclass arithmetic, no HTTP | 0 |
| `heldout/decoy_candidate_marker.py` | literal `L9_CANDIDATE_0123456789abcdef` in a string and a comment | 0 |

Contrast: the Intelligence placeholder regex `L9_CANDIDATE_<fingerprint[:16]>` (`l9-ci-debt-intelligence` `src/l9_debt_intelligence/compilation/emitters.py:46`) **matches** the decoy. The SDK AST rules do not. This is the T02 distinction: a historical marker match is not source evaluation.

Pytest witness: `tests/rulesets/test_semgrep_rule_fixtures.py` gave 6 passed, 0 skipped with semgrep 1.186.0 on PATH. `test_packaged_python_rules_pass_their_fixtures` ran: 1 passed with `-k`.

## Deliverable 2: failure-class recommendation

### Evidence for the routing classes

- Local fleet (11 repos in the session checkouts, `semgrep scan` with `l9-routing.yml`): **0 findings** in every repo.
- CEG `7e7911e7` and EIE `856901f8`, default scope (`.semgrepignore` excludes `tests/`): **0 findings**.
- The same repos with every tracked `.py` as an explicit target: CEG 2 findings, EIE 7. All are under `tests/`:
  - EIE `tests/e2e/gate_loop/driver/gate_loop_driver.py:183`: `httpx.AsyncClient().post(f"{GATE_URL}/v1/execute", …)`, matched by AST-ROUTING-002 and AST-ROUTING-004. This is a real shape match in a test harness that posts to the Gate itself.
  - EIE `tests/e2e/gate_loop/rail.py:1942,2054,2067` and `tests/services/test_gate_registration.py:73,141`: AST-ROUTING-003 on `"internal_url": "http://…:8000"` test registry data.
  - CEG `tests/e2e/constellation_odoo/scripts/odoo_driver.py:551` (`gate_url="http://enrichment-engine:8000"`, AST-ROUTING-003).
  - CEG `tests/unit/test_shell_scripts_parse.py:112` (AST-ROUTING-003 on `assert "API (http://localhost:8000)..." in proc.stdout`). This is a likely false positive: the rule excludes `assert X == "…"` but not an `in` membership check.
- Failed runs: none of the routing ids appears in any fetched log or artifact. The only historical routing "failures" in the record are false positives of earlier rule versions: EIE `12d8b351` and CEG PR #409, according to the rule comments in `l9-routing.yml`. Those are evidence about the rule's precision, not about the defect class.

### Recommended class: `L9-PYTHON-BROAD-EXCEPT`

Provider rule `l9.baseline.python.broad-except`, `l9_ci/rulesets/semgrep/python/l9-baseline-security.yml:163-180`. This is an existing rule ID; no new ID is proposed.

**(a) Source-detectable by an existing SDK rule through the public evaluator.**
- `python -m l9_ci semgrep run --language python --no-registry-config` on a scratch copy of CEG `7e7911e76e139d6c35d4d5e15c6190502327a753` gives 38 `L9-PYTHON-BROAD-EXCEPT` findings, coverage `complete`.
- Those 38 path:line pairs are **identical** to the CI nightly artifact for the same revision.
- In the supplementary evaluator control through `SemgrepProvider` (two identical runs), bare `except:` and `except Exception:` are detected with canonical id via `resolve_rule_identity` (`trusted_metadata`). `except ValueError` / `except (KeyError, IndexError)` and a decoy (the handler text inside a string, plus an `L9_CANDIDATE_` literal) give 0 findings.
- The rule is unchanged between the SDK used in CI (`7de738e9`, an ancestor of `e9407b71`) and `e9407b71`. `git diff` touches only another rule in that file.

**(b) Real failed run.**
- l9-ci-core "Nightly findings sink (Core)" run `47301120016` (4 failed jobs: `144932703011` core, `144932703045` CEG, `144932703055` SDK, `144932703067` Cursor-Governance); the CEG job is `144932703045`. The log ends `##[error]ratchet failed: a tool's open count rose …` (issue #642). The `python` category went from open 36 to 40 (`"rose": true`); new alerts are 1197–1201 across categories.
- Count attribution from the CEG semgrep artifacts:

  | Run | Artifact | CEG revision | L9-PYTHON-BROAD-EXCEPT | logger-credential-disclosure | dangerous-subprocess-use-tainted-env-args |
  |---|---|---|---|---|---|
  | 46845785547 | 15586946062 | `1f849d23` | 34 | 1 | 1 |
  | 47070983061 | 15701993071 | `1e2df883` | 34 | 1 | 1 |
  | 47301120016 | 15824114727 | `7e7911e7` | **38** | 1 | 1 |

  The whole +4 rise in the `python` category is this rule.
- Introducing commits, from a count per CEG commit: `8d9a6b56` (#659, M2-L7) 34→36, `576b2df6` (#664) 36→37, `7e7911e7` (#665) 37→38.
- EIE has 3 more real occurrences (nightly artifact 15823528462, revision `856901f8`).

**(c) Why it is a good first target.**
- It is deterministic and runs offline: no registry is needed.
- SARIF `ruleId` is the canonical id itself, so the mapping from failure to rule is privacy-safe: canonical id plus path and line, with no source content.
- The failing run, the producing revision and the introducing PRs are all pinned.
- One finding in this lane also gives the first iteration a concrete prevention defect to close (R2 below).

**Caveats; the class is not fully clean:**
- `codeql-actions` also rose (11→12) in the same run, so the run fails even without this class. Broad-except is a co-cause, not the sole cause.
- The rule is INFO severity, `mode: shadow`, category correctness. The failure is a ratchet failure, not a test or runtime failure.
- Recall gap: `except Exception as exc:` is **not** matched (BAD-3 was missed on both runs). Neither are `except BaseException:` and `except (Exception, KeyError):`. CEG has 83 `except Exception as X:` handlers in `engine/ chassis/ tools/` that the rule does not see.

**Closest routing candidate:** AST-ROUTING-004/002 at EIE `tests/e2e/gate_loop/driver/gate_loop_driver.py:183`. Evaluator control is proven, and the occurrence is real. Missing evidence: an in-scope occurrence, since `tests/` is outside central scope, and any real failed run attributable to these ids.

## Acceptance status (D23: only with evidence another agent can repeat)

| Case | Proposed status | Basis |
|---|---|---|
| T01 | **EVIDENCE_READY, not PASS**. Needs a different-agent verifier repeat and the owner's acceptance of `L9-PYTHON-BROAD-EXCEPT` as the selected class | Run `47301120016` / job `144932703045`; artifacts `15824114727`, `15701993071`, `15586946062`; local repro at `7e7911e7` (38/38 locations equal); exact rule, provider and config named above |
| T02 | **PARTIAL**. Evaluator-control half repeatable (two identical runs). Placeholder-refusal half NOT_RUN: it belongs to INT-EMIT / K under D22 | Section "Deliverable 1"; the decoy matches the placeholder regex but no AST rule |
| T03 | **BLOCKED** on I-READBACK, unchanged | Real corpus support is not claimed |

## Residual blockers and findings

- **R1 (SDK provider, coverage honesty):** an explicit `.pyfixture` target is silently not scanned by semgrep 1.186.0: it is absent from `paths.scanned`, with no error and no `skipped` entry. `SemgrepProvider.normalize` still reports coverage `complete`: 6 analyzed of 7 declared targets. `_coverage_paths` (`l9_ci/providers/semgrep/provider.py:533-586`) does not reconcile against the request's targets. Whether the pipeline-level required-scope check catches this: NOT RUN. Owner: l9-ci-sdk (SDK-EVAL-API lane).
- **R2 (rule recall, no fixture):** `L9-PYTHON-BROAD-EXCEPT` misses `except Exception as X:`, `except BaseException:` and tuples containing `Exception`. It has no `ruleid` or `ok` fixture under `tests/fixtures/semgrep/rules/python/`. Fixing it is a rule change under the same ID, and it would raise counts across the fleet (CEG +83 candidates). Owner: l9-ci-sdk rule owner; decision needed before INT-EMIT targets this class.
- **R3 (likely AST-ROUTING-003 false positive):** CEG `tests/unit/test_shell_scripts_parse.py:112`, an `assert "<url>" in …` membership check. Out of central scope, so it has no CI effect today. Owner: l9-ci-sdk.
- **R4 (access):** REST for `Cognitive.Engine.Graphs` and `Enrichment.Inference.Engine` returns 403 in this session. Code-scanning alerts 1197–1201 and the PR CI for #659/#664/#665 were not read, so attribution is by artifact count diff, not by alert API. Next owner: a session with those repositories attached.
- **R5 (environment, not product):** the registry ruleset `p/python` cannot be fetched through the agent proxy, because the provider strips CA env vars. Local repro therefore used `--no-registry-config`. The 2 registry findings in the CI artifact were not reproduced locally.
- **Next owner:**
  - INT-EMIT / SDK-EVAL-API decision: accept or reject `L9-PYTHON-BROAD-EXCEPT` as the first class, and resolve R2 first.
  - A different agent repeats T01/T02 under D23.
  - T03 waits on I-READBACK.
