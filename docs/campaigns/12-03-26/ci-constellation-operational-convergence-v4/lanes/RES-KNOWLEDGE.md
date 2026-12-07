<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# RES-KNOWLEDGE — phase E, wave 2, WAITS_ORDER

- Repository: `l9-ci-debt-resolver`
- Base: `Resolver main at execution`
- PR ownership: merged: l9-ci-debt-resolver#86, l9-ci-debt-resolver#88
- Order dependencies: RES-FEEDBACK merged
- Work units (V3): RE-02, SD-03
- Acceptance cases: E09, E10
- Findings: NF08, NF17, NF18, F09

## Lane state

- State: MERGED (as of 2026-12-05; evidence `evidence/RECONCILE-2026-12-05.md`)
- l9-ci-debt-resolver#86: merged as `0e392ae57a4dd2eb5dbe4cb114f6a4ae90f74e44` into main; PR head `2b3681df98e582be5803de402a0cbf90cf137846`, audited head `2b3681df98e582be5803de402a0cbf90cf137846`
- l9-ci-debt-resolver#88: merged as `a0c000ca9ca0fdccc8f61e47c4f731915679c8a2` into main; PR head `ec5f8542198faaf16a91a17bd54099f331a25853`, audited head `974e00b09cd9afe1ad99932d0efd06764320cccd` (the PR head is a merge of main onto the audited commit; nothing else)

## Frontier (amendment A2)

- Rank: 2 (with RES-FEEDBACK, RES-KNOWLEDGE)
- Objective: Real SDK evidence in failed-run feedback (producer found, NF17)
- Unlocks: E09/E10 on a real failed run; knowledge documents with real findings for Intelligence
- First real consumer: Intelligence corpus via resolver-feedback-listener
- Remaining blocker: merged (#85 fbad1941; #86 0e392ae5, #88 a0c000ca); no bundle with >=1 finding has reached feedback, so E01/E02/E09/E10 stay IMPLEMENTED_NOT_RUN (owner: any consumer with a real finding; independent repeat (D23))

## Required behaviour

Replace the hand-written knowledge document (`resolver-feedback.yml:112-131`) with the existing producer (NF17): from the failed run's `head_sha`, list `actions/runs?head_sha=<sha>` filtered to `path == .github/workflows/l9-analysis.yml`, download its `l9-semgrep-pr-semgrep-<run_id>-<attempt>` artifact and run `l9-debt-resolver build-sdk-knowledge l9/pr-semgrep/finding-bundle.json --repository "$REPOSITORY"` (same-repository `github.token`, `actions: read`). Key on the run's `head_sha`, never the bundle's `snapshot.revision` (a merge commit). When no bundle matches (push/schedule failures, analysis failed before upload, expired after 14 days) record an explicit no-SDK-evidence outcome; that needs a field in the `l9.intelligence-feedback-event/v1` schema ingested by l9-ci-debt-intelligence, which is a cross-repository change for the Intelligence owner.

## Allowed write scope

- .github/workflows/resolver-feedback.yml
- src/l9_debt_resolver/cli.py
- tests/feedback/

## Read-only dependencies

- src/l9_debt_resolver/sdk/finding_bundle_adapter.py

## Prohibited

- fabricated knowledge documents
- feeding `l9.evidence-bundle/v1` to the finding-bundle adapter

## Witnesses

- Known-bad: at the pin the workflow hand-writes `findings: []` for every failed run; Resolver run 46599440005 (head 5ea41a6b) gets an empty document although L9 Analysis run 46599440582 carries a finding bundle
- Known-good: run 46599440005 yields a knowledge document built from artifact 15462163690 (findings equal the bundle's, here 0); a push-triggered failure yields an explicit no-SDK-evidence outcome; a bundle with >=1 finding is needed for the non-empty witness

## Native validation (resolve from the target's Repo.mk before running)

- make test-fast
- make test

## Acceptance

E09 and E10 on a real failed run (run id).

## Stop conditions

- No L9 Analysis bundle with >=1 finding exists for any real failed run within 14 days: record the no-evidence outcome only and report
- The feedback-event schema field is refused by the Intelligence owner
- The lookup needs a cross-repository token or a Core change (D19)

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
