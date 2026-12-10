<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# LSP-SDK-BIND — phase B, wave 2, WAITS_ORDER

- Repository: `l9-ci-debt-lsp`
- Base: `LSP main after SDK-EVAL-IMPL merges`
- PR ownership: merged: l9-ci-debt-lsp#96
- Order dependencies: SDK-EVAL-IMPL merged
- Work units (V3): LS-02
- Acceptance cases: B03, B05, B06
- Findings: F23, NF04
- Authority: ADR 0026 decision owner split (the LSP owns its `AnalysisSession` protocol, overlays, versions, cancellation and the `l9.sdk-finding/v1` projection) and the ADR's follow-through: the LSP adapter is a separate order limited to public imports.

## Lane state

- State: MERGED (as of 2026-12-05; evidence `evidence/RECONCILE-2026-12-05.md`)
- l9-ci-debt-lsp#96: merged as `7a3ae4c7fe9323d978da85e7620997efa3910a42` into main; PR head `132bcae7d56026ba441e8f4a06f0a332416f3723`, audited head `132bcae7d56026ba441e8f4a06f0a332416f3723`

## Frontier (amendment A4)

- Rank: 3 (with SDK-EVAL-IMPL, LSP-SDK-BIND, E2E-EDITOR-SDK)
- Objective: Implement accepted ADR 0026 and bind the editor to it (operator decision D10)
- Unlocks: B01-B03, B05-B07; INT-EMIT executability (D22); a real LSP diagnostic
- First real consumer: l9-debt-lsp AnalysisSession
- Remaining blocker: SDK #161 a1875686, LSP #96 7a3ae4c7 and LSP #98 76c3778c merged; the final editor-to-SDK E2E (B05, B07) on LSP main 76c3778c has not run (owner: E2E-EDITOR-SDK lane (agent); independent repeat (D23))

## Required behaviour

An `AnalysisSession` adapter over `l9_ci.evaluation` using public imports only. The LSP owns document overlays, monotonic versions, cancellation and the `l9.sdk-finding/v1` projection; it runs `evaluate_source` in a worker thread, checks `content_sha256` and the document version before publishing, and drops a stale or cancelled result. It maps `PackContext` and the installed, checksum-verified pack's Semgrep rule files onto `PackRuleset`. It fails closed as unavailable (today's `UnavailableAnalysisSession`) when the SDK is missing or `sdk_contract_version` does not name a supported `l9.source-evaluation` major. Auditor tests arrive placeholder-first (AGENTS.md 2026-12-03, Q14): the lane PR's first push commits `tests/analysis/test_sdk_session_audit.py` beside the builder's main test file `tests/analysis/test_sdk_session.py`, as a module docstring only, so the auditor can push its failing tests into the lane PR; the builder never edits it, and a placeholder still empty at a head reported ready is removed by the builder.

## Allowed write scope

- src/l9_debt_lsp/analysis/ (new SDK-backed adapter module beside null_sdk.py)
- src/l9_debt_lsp/runtime/analysis_service.py (session selection)
- pyproject.toml (l9-ci-sdk dependency)
- uv.lock (relock for that dependency only)
- tests/analysis/test_sdk_session.py (the builder's main test file)
- tests/analysis/test_sdk_session_audit.py (auditor-owned: committed in the first push as a module docstring only; the builder never edits it afterwards)

## Read-only dependencies

- src/l9_debt_lsp/analysis/sdk_protocol.py
- schemas/lsp/sdk-finding-consumer.schema.json
- src/l9_debt_lsp/server.py

## Prohibited

- imports from outside `l9_ci`'s public packages
- a second scanner
- writing the edit into the user's checkout
- changing the `AnalysisSession` protocol or the consumer schema

## Witnesses

- Known-bad: with the SDK absent, or a pack whose `sdk_contract_version` names an unsupported major, evaluation stays `complete=False` with the unavailable limitation and nothing is reported clean
- Known-good: the adapter satisfies `isinstance(adapter, AnalysisSession)` and returns an `SDKAnalysisResult` whose projected findings validate against `sdk-finding-consumer.schema.json`; a pack rule's known-bad edit is reported with that pack's `pack_id` and `pack_version`; a stale or cancelled version is never published

## Native validation (resolve from the target's Repo.mk before running)

- make check
- make test-fast
- make test

## Acceptance

The adapter's tests prove the known-good boundary, fail-closed when the SDK is missing, and stale/cancel handling at the PR head; repeated by an independent auditor (D23).

## Stop conditions

- The binding needs a private SDK import or a change to ADR 0026's contract
- A change to the AnalysisSession protocol or the l9.sdk-finding/v1 schema is required
- `tests/analysis/test_sdk_session_audit.py` is missing from the first push, or the builder edits it after the auditor fills it

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
