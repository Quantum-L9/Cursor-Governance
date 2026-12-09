<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# E2E-EDITOR-SDK — phase B, wave 3, WAITS_ORDER

- Repository: `l9-ci-debt-lsp`
- Base: `LSP main after LSP-SDK-BIND merges`
- PR ownership: new branch
- Order dependencies: LSP-SDK-BIND merged
- Work units (V3): LS-04, SD-05
- Acceptance cases: B07
- Findings: F23
- Authority: CTO ruling: end-to-end proof of the editor binding by an agent independent of SDK-EVAL-IMPL and LSP-SDK-BIND (D23).

## Lane state

- State: IN_PROGRESS (as of 2026-12-05; evidence `evidence/RECONCILE-2026-12-05.md`)
- l9-ci-debt-lsp#98: merged as `76c3778c2e5006870f58a95ee7ca6ccb96881423` into main; PR head `acf75bdabc18463160e263b776a9c50f35f84041`, audited head `acf75bdabc18463160e263b776a9c50f35f84041` (LSP-PUBLISH-FIX, run without a lane file: the E2E on 7a3ae4c7 failed; #98 publishes fresh diagnostics)
- Blocker: the final editor-to-SDK E2E on LSP main 76c3778c (B05, B07) has not run (owner: E2E-EDITOR-SDK lane (agent), then an independent repeat (D23))

## Frontier (amendment A4)

- Rank: 3 (with SDK-EVAL-IMPL, LSP-SDK-BIND, E2E-EDITOR-SDK)
- Objective: Implement accepted ADR 0026 and bind the editor to it (operator decision D10)
- Unlocks: B01-B03, B05-B07; INT-EMIT executability (D22); a real LSP diagnostic
- First real consumer: l9-debt-lsp AnalysisSession
- Remaining blocker: SDK #161 a1875686, LSP #96 7a3ae4c7 and LSP #98 76c3778c merged; the final editor-to-SDK E2E (B05, B07) on LSP main 76c3778c has not run (owner: E2E-EDITOR-SDK lane (agent); independent repeat (D23))

## Required behaviour

An independent agent installs the LSP with the SDK into a fresh environment and drives a real LSP stdio session (initialize, didOpen, didChange of an unsaved buffer): a known-bad edit for a packaged L9 rule yields that rule's SDK diagnostic at the edited line, and the known-good counterpart yields none. Evidence only: no code change in any repository.

## Allowed write scope

- none in any repository: the session transcript goes to the lane receipt

## Read-only dependencies

- src/l9_debt_lsp/
- l9_ci/evaluation/

## Prohibited

- a fake or mocked AnalysisSession
- an agent that built SDK-EVAL-IMPL or LSP-SDK-BIND
- writing to the user's checkout

## Witnesses

- Known-bad: with the SDK uninstalled the same session publishes no diagnostic and reports the unavailable limitation, never a clean result
- Known-good: with the SDK installed the known-bad unsaved edit yields the packaged rule's canonical ID at the edited line, and the known-good edit clears it

## Native validation (resolve from the target's Repo.mk before running)

- pip install <lsp checkout> and the SDK into a fresh venv
- drive l9-debt-lsp over stdio from an empty temp directory and record the JSON-RPC transcript

## Acceptance

A recorded stdio transcript shows the known-bad diagnostic and its clearing, plus the SDK-missing fail-closed case, from installed packages outside any checkout.

## Stop conditions

- The session needs a test-only adapter or a mock to produce the diagnostic
- LSP-SDK-BIND is not merged

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
