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

## Frontier (amendment A1)

- Rank: 3 (with SDK-EVAL-IMPL, LSP-SDK-BIND, E2E-EDITOR-SDK)
- Objective: Implement accepted ADR 0026 and bind the editor to it (operator decision D10)
- Unlocks: B01-B03, B05-B07; INT-EMIT executability (D22); a real LSP diagnostic
- First real consumer: l9-debt-lsp AnalysisSession
- Remaining blocker: each waits for the previous one to merge (owner: SDK owner, then LSP owner)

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
