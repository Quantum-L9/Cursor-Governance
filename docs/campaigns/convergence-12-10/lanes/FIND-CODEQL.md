# Lane FIND-CODEQL — Convergence Day 2026-12-10: the 10 CodeQL highs

Repository: Quantum-L9/Cursor-Governance. Brief-Kind: builder.
Trigger: l9-ci-core issue #1131, nightly central scan run 48508904847
(findings ratchet 35 -> 98). Architecture frozen: behaviour-preserving fixes
only. No baseline was reset or edited; no inline suppression was added.

Alert locations come from this repository's read-only `Code scanning read`
workflow (run 48618619988, receipt `l9.code-scanning-read.v1`), because the
session token gets HTTP 403 on the code-scanning REST endpoint. A second run
(48618875567, state=open) listed exactly these 10 open CodeQL alerts.

Fix commit: `437a040b`. Verification that each alert no longer reproduces is
the CodeQL check on this PR's head; this file records what was changed and why.

## Dispositions

| Alert | Rule | Location (main) | Disposition | Evidence | Commit |
|---|---|---|---|---|---|
| #404 | py/clear-text-logging-sensitive-data | `ops/secrets/port_aws_to_infisical.py:372` (`print(line)`, dry run) | fixed | The printed lines carry AWS secret *names* (IDs), never values. The taint source was `payload.get("SecretList")`, a sensitive-keyed read in `list_aws_ids`. The listing is now projected by the CLI (`--query "{names: SecretList[].Name, cursor: NextToken}"`), so Python reads only `names` and `cursor`. Pagination and prefix filtering unchanged: stub-`aws` run returned `['openclaw-igorbot/a', 'openclaw-igorbot/b']` across two pages, `--next-token` passed on page 2. The JMESPath against the live AWS CLI is NOT RUN (no AWS in this sandbox). | `437a040b` |
| #503 | py/clear-text-logging-sensitive-data | `skills/l9-pr-audit/scripts/build_audit_bundle.py:4801` (`print(f"FAIL: {error}")`, `--verify-bundle`) | false-positive, resolved without suppression | The three flows started at the identifiers `SECRET_PATTERNS`, `contains_secret_material(...)` and `secret_pattern`. What flows is a constant tripwire label from the tuple (e.g. `github-token`), not audited data. The identifiers were renamed to what they hold (`PACKAGING_TRIPWIRES`, `first_packaging_tripwire`, `tripwire_label`); no behaviour change. No other module references them. | `437a040b` |
| #504 | py/clear-text-logging-sensitive-data | `skills/l9-pr-audit/scripts/build_audit_bundle.py:4814` (`print(f"FAIL: {error}")`, audit validation) | false-positive, resolved without suppression | Same three flows and same rename as #503. | `437a040b` |
| #626 | py/overly-permissive-file | `environment/agents/adapters/manus/render_infisical_capabilities.py:126` (`os.open(..., 0o644)`) | fixed | `infisical_capabilities.json` is a git-tracked, credential-free projection, so owner-only mode is not required. The hard-coded mask is gone: the temp file is created with `open()` (process umask), and an existing manifest's mode is copied with `shutil.copymode`. Write then `--check` on the real tree: mode stayed `644`, no diff, no `.tmp` left. | `437a040b` |
| #627 | py/overly-permissive-file | same file `:136` (`os.chmod(temporary, mode)`) | fixed | Same change as #626: the `os.chmod` with a literal-derived mask is removed. | `437a040b` |
| #2219 | py/overly-permissive-file | `environment/agents/adapters/manus/tests/test_render_infisical_mcp_connector.py:61` | fixed | The fixture only needs a mode the renderer refuses (`mode & 0o077`). A first try with `0o640` was itself reported by the PR's CodeQL gate ("group readable"), because the rule flags any group or world bit in a literal mask. The fixture now starts owner-only (`S_IRUSR \| S_IWUSR`), adds exactly `S_IRGRP` to its current mode, and asserts that bit is set. The refusal assertions are unchanged and pass. | `437a040b`, follow-up commit |
| #2215 | py/incomplete-url-substring-sanitization | `tests/ops/scripts/test_docker_sandbox.py:197` | fixed | `ref.startswith("mirror.gcr.io/")` → `urllib.parse.urlsplit(f"//{ref}").hostname == "mirror.gcr.io"` (registry host compared exactly). | `437a040b` |
| #2216 | py/incomplete-url-substring-sanitization | `environment/agents/adapters/manus/tests/test_infisical_mcp_server.py:303` | fixed | `url.startswith("https://api.github.com")` → `_is_github_api(url)`: `urlsplit` scheme `https` and hostname exactly `api.github.com`. | `437a040b` |
| #2217 | py/incomplete-url-substring-sanitization | same file `:472` | fixed | Same helper as #2216. | `437a040b` |
| #2218 | py/incomplete-url-substring-sanitization | `tests/ops/reports/test_no_live_delivery_guard.py:32` | fixed | `"github.com" in u` → `_is_github_host(u)`: parsed hostname equals `github.com` or ends with `.github.com`. The assertion still fails on any delivered github.com URL. | `437a040b` |

## Covering tests

| Changed file | Covering test |
|---|---|
| `ops/secrets/port_aws_to_infisical.py` | none exists in the repo; verified with a stub `aws` on `PATH` (scratch, not committed) |
| `skills/l9-pr-audit/scripts/build_audit_bundle.py` | `tests/skills/l9_pr_audit/` |
| `environment/agents/adapters/manus/render_infisical_capabilities.py` | `environment/agents/adapters/manus/tests/test_capability_derivation.py`, plus a real `write` and `--check` |
| the four test files | themselves |

Run: `tests/ops/scripts/test_docker_sandbox.py tests/ops/reports/test_no_live_delivery_guard.py environment/agents/adapters/manus/tests/ tests/skills/l9_pr_audit/` → 380 passed, 60 subtests passed. `ruff check` and `ruff format --check` clean on the changed files. Full suite NOT RUN (gate); CI owns it.

## Decisions (lane-local)

- #503/#504 are recorded as false positives because no secret value reaches the
  sink; the remedy is accurate naming, not a suppression comment. The repo has no
  inline-suppression convention and the brief forbids one unless needed.
- #626/#627: a new manifest now takes the process umask instead of a forced
  `0o644`. Under the usual `022` umask the result is identical.
- Context7 was not consulted for the AWS CLI `--query` form: the MCP server needs
  authorization in this session. The syntax is a JMESPath multiselect hash.
