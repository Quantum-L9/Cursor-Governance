# Reconciliation and read-only lanes — 2026-12-04 (amendment A1)

Read over REST only (`gh api`) and in scratch copies made with `git archive`; no repository was
modified. Every acceptance case stays `NOT_RUN` (D23): the receipts below are repeatable evidence
for the order that owns each case, not a status change.

## R1 Heads and PR ownership (reconciliation)

| Repository | V4 pin | `main` 2026-12-04 | Changed |
|---|---|---|---|
| l9-ci-core | `e59d14cb` | `e59d14cb` | no |
| l9-ci-sdk | `e9407b71` | `e9407b71` | no |
| l9-ci-debt-intelligence | `3838b5a6` | `3838b5a6` | no |
| l9-ci-debt-resolver | `4da3302d` | `4da3302d` | no |
| l9-ci-debt-lsp | `2f912a7d` | `2f912a7d` | no |
| l9-assurance | `42fd8d57` | `42fd8d57` | no |
| l9-pr-repair | `921b2fc4` | `921b2fc4` | no |
| l9-observability-core | `45d925fc` | `45d925fc` | no |
| Cursor-Governance | `e8c1bdcd` | `65dd5329` | yes (V4 pack merged via #1494; no campaign file changed since `33846b4`) |

Recorded PR heads are unchanged: Core #419 `91bf5d12`, Core #420 `ad1f9e6d`, SDK #154 `221da6ed`.
Core #418 (`9bddb5ee`, owner builder-a) is still open and not campaign-owned (D20). New since V4:
Core #426 `c532d5a6` (Blue Sky pack, docs only). No wave-1 order has a branch or PR: the campaign
is still undispatched, so nothing is restarted or replaced. l9-harness was not re-read (not attached).

## R2 Blue Sky destination (Core #426 `c532d5a6`, `docs/roadmap/12-04-2026/`)

Three analyses: `01` CI constellation (destination "L9 Engineering Intelligence and Assurance",
01:770), `02` constellation-intelligence integration, `03` self-improving engineering constellation.
All three put proving the R→L loop first (01:778–805). Mapping onto V4: placeholder emitters
(01:417) → F22/D22/INT-EMIT/T-PROBE; self-confirming validation (01:453) → F21/NF14/RES-VALIDATE;
PR Repair standalone (01:485) → D04/PR-ACTIVATE; knowledge from SDK evidence (01:546) → RES-KNOWLEDGE;
Memory stays distinct from the corpus and advisory (01:541, 02:299, 03:693) → D27; CI must never depend on
Memory being up (02:346). Conflict: TOP-driven verification selection in Core (02:71, 02:89–119)
would change fleet behaviour → D28. Metrics are qualitative only; the decisive test is "demonstrably
faster, safer and less repetitive without reducing verification quality" (01:862). The documents
claim no authority (01:832, 02:401).

## R3 Finding-bundle producer and failed-run correlation (resolves the RES-KNOWLEDGE proof request)

- Core `org-ci.yml` uploads no artifact; `central-semgrep.yml` is `workflow_call` with no caller;
  `nightly-sink.yml` scans only the `.l9/promotion-canary.json` repositories on Core's own runs
  (`:574-582`, retention 14 d); `create-artifact-handoff` is an output, never uploaded
  (`nightly-sink.yml:601-616`). None of them attaches a bundle to a consumer's failed run.
- **Producer:** each consumer's own `L9 Analysis` workflow (`.github/workflows/l9-analysis.yml`,
  Resolver copy: normalize `:128-135`, upload `:235-245`) uploads
  `l9-semgrep-pr-semgrep-<run_id>-<attempt>` containing `l9/pr-semgrep/finding-bundle.json`
  (`l9.finding-bundle/v1`, emitted by SDK `l9-ci semgrep run|normalize`, `l9_ci/commands/semgrep.py:126,140`).
- **Correlation witness:** Resolver run `46599440005` (Organization CI, failure, head `5ea41a6b`, 0
  artifacts) → `actions/runs?head_sha=5ea41a6b…` → L9 Analysis run `46599440582` → artifact
  `15462163690` → `l9.finding-bundle/v1`, 0 findings, `snapshot.revision` `325237cf` (the PR merge
  commit, not `head_sha`). Correlation must key on the run's `head_sha`.
- **Gaps:** failed L9 Analysis runs lose the bundle (upload has no `if: always()`; runs
  `45486659952`, `45460125849`); push/schedule failures have no PR analysis; pr-repair's L9 Analysis
  ends in `startup_failure`; artifacts expire after 14 days. No sample bundle with findings was
  observed (both downloaded bundles had 0 findings).
- **Change needed:** in Resolver `resolver-feedback.yml:112-131`, replace the hand-written document with
  the lookup above and `l9-debt-resolver build-sdk-knowledge <bundle> --repository "$REPOSITORY"`;
  no match → explicit no-SDK-evidence outcome. Resolver-owned, no Core change (D19 untouched).

## R4 Intelligence deep suite (INT-DEEP evidence)

Workflow "Deep nightly" (id 429460533): the 10 apply runs at `3838b5a6` (2026-11-25 … 12-04:
`45567577233`, `45774863623`, `45957949840`, `46120667025`, `46237479295`, `46373664210`,
`46599292978`, `46833560238`, `47058828209`, `47288645832`) each fail `1 failed, 278 passed`, all on
`tests/architecture/test_publication_boundary.py::test_private_keys_are_not_repository_files`
tripping `.venv/lib/python3.12/site-packages/pip/_vendor/certifi/cacert.pem` (`Repo.mk:14` puts
`.venv` in the root; the test scans `ROOT.rglob("*")`, `:37-43`). Classification: test defect.
Scratch reproduction: red at base (exit 1); with the test deselected 278 passed (exit 0); with
`git ls-files -z` enumeration the untracked cacert passes and a force-added `fixtures/x.pem` fails.
The fix fits INT-DEEP's single write path. The full suite was not run locally (the session gate refuses
full-suite runs) and the scratch ran Python 3.13 against CI's 3.12: acceptance still needs a deep-apply
dispatch on the fixed head.

## R5 Listener readback (I-READBACK)

All 10 listener runs succeeded (`45567654054` … `47288716490`), each `provider_status: 201`. A 201 is
admission, not readback. The ingress (`ingestion/http_ingress.py:61,321`) exposes only
`POST /api/v1/events`; there is no read endpoint, and the sender keeps only a hash of the response so
the returned `record_id` is lost. Store: `FilesystemCorpusStore` (`ingestion/storage.py:18-53`,
`ledger/events.jsonl`, `records/<record_id>.json`); stored `event_id` equals the sender's
feedback-event id (`resolver_feedback.py:92,95`). Owner-run proof on the ingress host:
`l9-intelligence verify-store --storage-root <root>` exits 0; the ledger contains
`feedback_event_14eb419d6237b3a43b9c6d5f9b8798fc66b95ccc3560d182507f7575d1d8d97b` (job `144891623354`)
with an existing record file; an unknown id is absent. The host owner and storage root are UNKNOWN
in both repositories.

## R6 Memory and read-only intelligence surfaces

- NF15 widened: the hosted memory principal is refused `l9-ci-debt-intelligence` **and** `l9-ci-sdk`
  (2026-12-04); `cursor-governance` and `l9-ci-core` are readable, and the D19 record is current.
- `L9-Memory` graph tools report `ready: true`; relations are untyped. TOP and Meta Injector are not
  attached to this session (REST 403) and the Meta CLI is declared in `L9-Ops-MCP/package.json:10-15`
  but not installed: Meta/TOP read-only intelligence is UNKNOWN here, not runnable.
- Sibling campaign `docs/campaigns/12-03-26/constellation-intelligence/DECISIONS.yaml`
  (`CONSTELLATION-INTELLIGENCE-CURRENTNESS`, `wave_1_running`): TOP owns the typed blast-radius view
  (33–39); CI-side Core work ships disabled behind a Core-held admission list (72–75).

## R7 T-PROBE receipt (read-only lane; full receipt `T-PROBE-RECEIPT-2026-12-04.md`)

- SDK `e9407b71`, pinned semgrep `1.186.0` (`l9-self-ci.yml`), separate semgrep venv as CI does.
  Through the public `SemgrepProvider` `execute/normalize` and `resolve_rule_identity`: AST-ROUTING-001..004
  detect 40/40 positives in `l9-routing.py` and 9/9 in `l9-routing.pyfixture` (renamed `.py`), all
  `trusted_metadata`; held-out good routing, good ingress, unrelated source and the literal
  `L9_CANDIDATE_` decoy produce 0. Two runs identical. `pytest -q tests/rulesets/test_semgrep_rule_fixtures.py`:
  6 passed, 0 skipped.
- **Selected failure class (proposal, owner acceptance pending): `L9-PYTHON-BROAD-EXCEPT`**
  (`l9.baseline.python.broad-except`, existing id). Real failed run: Core "Nightly findings sink" run
  `47301120016`, Cognitive.Engine.Graphs job `144932703045`, `ratchet failed` with `python` 36→40;
  bundle counts for the rule 34, 34, 38 across runs `46845785547`, `47070983061`, `47301120016`;
  introducing commits `8d9a6b56` (#659), `576b2df6` (#664), `7e7911e7` (#665); local reproduction at
  `7e7911e7` matches all 38 path:line pairs. Co-cause only (`codeql-actions` 11→12 in the same run);
  INFO severity, shadow mode. Enrichment.Inference.Engine shows 3 occurrences.
- Routing classes: no in-scope occurrence and no failed run in the fleet; closest is AST-ROUTING-004/002
  in an EIE test driver excluded by `.semgrepignore`.
- New findings: NF23 (coverage reported complete when a requested target is silently skipped), NF24
  (the broad-except rule misses `except Exception as e:` and related forms).
- Status: T01 evidence ready, T02 half (evaluator control), T03 blocked on I-READBACK; all stay
  `NOT_RUN` until a different agent repeats this (D23). CEG/EIE REST is refused in this session, so
  attribution rests on artifact count diffs, not the alert API.
