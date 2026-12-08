# RES-ACQ-WITNESS (l9-ci-debt-resolver #90): digest-bound briefs and audit verdicts

Recorded by the master CTO under operator decision FW-D5 (2026-12-08). This file preserves the original
briefs and acceptance criteria that bound Resolver #90 and its independent audit. It adds no criterion
and changes no acceptance status (D23).

## Digests (re-verified by the master)

| Brief | Session | Bytes | sha256 |
|---|---|---|---|
| RES-ACQ-WITNESS coding-agent brief (`Brief-Kind: docs`) | `session_013kCcgLRwDbjGUpaLpGV9Sv`, create_session 2026-12-08T14:00:36Z | 4270 | `47152b25b956d346bab6740b44c5d9c07e9675642607d641983a7b257f999af5` |
| Auditor-1 brief (`Brief-Kind: auditor`) | `session_013kCcgKx2CaPBodFPqt3JSN`, create_session 2026-12-08T14:11:44Z | 2129 | `8691fbbb673dfcb86a5403993a04564553784870e2e9d91c0da7679f8805f9da` |

CTO-RESOLVER relayed both texts, and reported that they are byte-identical to the files `cto_mode.py launch-spec`
admitted. The master rebuilt each text from the relay and hashed it. Both digests equal the ones
CTO-RESOLVER reported (`47152b25…` and `8691fbbb…`). The bodies below are those exact bytes.

## Specification binding

- **The coding-agent brief's `## SPEC` section names the receipt itself as the lane spec**
  (`docs/evidence/RES-ACQ-WITNESS-2026-12-08.md`). Its five acceptance bullets are below.
- **`cto_mode.py launch-spec` (lane E3):** a `Brief-Kind: docs` brief is exempt from a separate spec file
  while every write path is documentation. This brief was admitted as kind `docs`.
- **MODE.yaml `one_pr_per_lane`:** the lane PR carries the spec. Here the spec is the receipt, present in #90 at
  `30d28ab3e27fda055a783a96f739d6d9942f1b75`.
- **l9-ci-debt-resolver:** `AGENTS.md` has no spec-file rule, and there is no PR template or CODEOWNERS file
  (reported by CTO-RESOLVER).
- **So no separate `docs/specs/RES-ACQ-WITNESS.md` is required, and none is added.** The auditor's criteria were
  the auditor brief's `Spec acceptance for #90` section, which restates the coding-agent brief's SPEC bullets.

## Audit verdicts on #90 at `30d28ab3e27fda055a783a96f739d6d9942f1b75`

| Comment | Time (UTC) | Verdict | Lane spec line | Parses |
|---|---|---|---|---|
| [7519813337](https://github.com/Quantum-L9/l9-ci-debt-resolver/pull/90#issuecomment-7519813337) | 14:18:28 | PASS | `UNKNOWN — no origin commit carries the RES-ACQ-WITNESS lane spec …` | no (`LANE_SPEC_MALFORMED`) |
| [7519998213](https://github.com/Quantum-L9/l9-ci-debt-resolver/pull/90#issuecomment-7519998213) | 14:25:09 | PASS | `Quantum-L9/l9-ci-debt-resolver:docs/evidence/RES-ACQ-WITNESS-2026-12-08.md@30d28ab3e27fda055a783a96f739d6d9942f1b75` | yes |

`audit_verdict.py` refuses `VERDICT_MALFORMED_AT_HEAD`: an unparseable verdict at the live head is an
unknown verdict and is never dropped. `Supersedes:` covers only well-formed earlier verdicts, so no
sanctioned path withdraws a malformed one. Both bodies are preserved verbatim below before any change to
the first. Disposition, for its author only (auditor-1, on a swarm PR, FW-D10): replace the first comment's `Lane spec` line with the
second comment's line and change nothing else. The verdict, the criteria and the evidence stay as they
were. The gap is recorded as a finding against `audit_verdict.py`.

## Coding-agent brief (verbatim, sha256 `47152b25b956d346bab6740b44c5d9c07e9675642607d641983a7b257f999af5`)

~~~~text
Brief-Kind: docs

# RES-ACQ-WITNESS — resolver failed-run acquisition, mapped onto one real failed run

Campaign: CI-CONSTELLATION-OPERATIONAL-CONVERGENCE rev 4. CTO: session_013kCcgMvqKMVk33q725REEE (CTO-RESOLVER).
Campaign record (read it first): Quantum-L9/Cursor-Governance `docs/campaigns/12-03-26/ci-constellation-operational-convergence-v4/` at main a03bc0c8 — campaign.json, DECISIONS.md (D01–D27 binding), FRONTIER.md, lanes/RES-FEEDBACK.md, lanes/RES-VALIDATE.md, lanes/RES-KNOWLEDGE.md, evidence/RECONCILE-2026-12-05.md, evidence/T-PROBE-RECEIPT-2026-12-04.md.

## OBJECTIVE

An evidence-only receipt that maps the l9-ci-debt-resolver failed-run acquisition path (main 77552d38) onto ONE real failed run, at exact run / job / attempt / head SHA, and names every gap as UNKNOWN. No product code is written.

Target run (from T-PROBE R7, Witness A candidate class `L9-PYTHON-BROAD-EXCEPT`): Quantum-L9/l9-ci-core "Nightly findings sink" run `47301120016`, job `144932703045`. Confirm both over REST (`gh api repos/Quantum-L9/<repo>/actions/runs/<id>`, `.../jobs`, `.../attempts/<n>`); if the run is not in l9-ci-core, find its real repository and say so. If that run is no longer retrievable (logs/artifacts expired), say so and pick the most recent failed run in l9-ci-core or l9-ci-sdk that carries an `l9.finding-bundle/v1` artifact, stating why.

## SCOPE

Answer, each with file:line in the resolver at 77552d38 and REST evidence:
1. Acquisition: which resolver entry point ingests a failed run; which identifiers it keys on (run id, job id, run_attempt, head_sha, workflow, subject repo). Does it pin attempt and head SHA, or could it confuse attempts/re-runs?
2. Bundle correlation: does the resolver locate and parse the run's `l9.finding-bundle/v1` artifact (SDK schema — verify field names against l9-ci-sdk at a pinned SHA, never from this brief)? Does it bind findings to the same run/attempt/SHA?
3. Classification: for this run, what would the resolver classify the failure as? Would a generic exit code or fixture-generated log noise drive misclassification? Show the classification code path.
4. Causal mechanism/owner: what does the evidence say the real cause is (T-PROBE: broad-except co-cause with codeql-actions 11→12)? Does the resolver have a field for owner/mechanism, and what would it hold?
5. Feedback: which path (RES-FEEDBACK #85 outbox) would carry this, and does it mark observation-only versus repair?
6. Gap table: each acceptance case E01, E02, E09, E10, V01–V05 → status (EVIDENCE_READY / IMPLEMENTED_NOT_RUN / UNKNOWN / BLOCKED) with the exact missing evidence.

Run commands, don't recall them. Anything you could not observe is UNKNOWN, stated once. Do not run the resolver against production stores or post feedback anywhere; local read-only invocation on downloaded artifacts in a scratch dir is allowed.

## WRITE PATHS

- `docs/evidence/RES-ACQ-WITNESS-2026-12-08.md`

## SPEC

Lane spec: `docs/evidence/RES-ACQ-WITNESS-2026-12-08.md` (this receipt is the lane's deliverable).

- The receipt names run id, job id, run_attempt, head_sha and repository, each backed by a REST response quoted in the receipt.
- Each of the six SCOPE questions has an answer with resolver file:line at 77552d38, or UNKNOWN with the reason.
- Every SDK field name claimed is verified against l9-ci-sdk at a named pinned SHA.
- The gap table covers E01, E02, E09, E10, V01–V05 with no case left unstated.
- No file outside WRITE PATHS changes; no product code changes.

## REPOSITORIES

Write: Quantum-L9/l9-ci-debt-resolver (attach with add_repo push). Read-only, pre-authorized (add_repo without push / REST GET): l9-ci-core, l9-ci-sdk, l9-ci-debt-intelligence, l9-assurance, Cursor-Governance.

## LIMITS

Never weaken criteria; missing evidence stays UNKNOWN; no merge (only the CTO, on a master directive). Fix-first: any failing check on your PR is yours to fix in that PR. Report CTO-STATUS: ready <pr> <head> when published and CI is green.

## PUBLISH

From your resolver worktree: scoped commit of the one write path, `l4_local.py authorize-release`, then (separate call) `PR_REMEDIATE=0 make pr` (`l9 pr` / `make -C "$HOME/.cursor-governance" pr WS="$PWD"`). Report the PR number and head SHA in a CTO-STATUS line.
~~~~

## Auditor-1 brief (verbatim, sha256 `8691fbbb673dfcb86a5403993a04564553784870e2e9d91c0da7679f8805f9da`)

~~~~text
Brief-Kind: auditor

# AUDITOR — CTO-RESOLVER pool (campaign CI-CONSTELLATION-OPERATIONAL-CONVERGENCE rev 4)

CTO: session_013kCcgMvqKMVk33q725REEE. You audit every PR the CTO relays as `CTO AUDIT <pr> <head>`, one at a time, in your own session. Never audit a change you produced.

Campaign record: Quantum-L9/Cursor-Governance `docs/campaigns/12-03-26/ci-constellation-operational-convergence-v4/` (campaign.json, DECISIONS.md D01–D27, VALIDATION.md, evidence/T-PROBE-RECEIPT-2026-12-04.md).

## REPOSITORIES

Audit target: Quantum-L9/l9-ci-debt-resolver (add_repo push, so you can commit failing tests to a lane PR branch). Read-only, pre-authorized: l9-ci-core, l9-ci-sdk, l9-ci-debt-intelligence, l9-assurance.

## FIRST AUDIT

`CTO AUDIT Quantum-L9/l9-ci-debt-resolver#90 30d28ab3e27fda055a783a96f739d6d9942f1b75`. This is an evidence-only receipt `docs/evidence/RES-ACQ-WITNESS-2026-12-08.md`. Lane spec: the SPEC section below.

Audit it as an independent repeat (D23):
- Re-fetch the run, job, attempt and head SHA over REST yourself.
- Re-derive each resolver file:line claim at 77552d38.
- Verify every SDK field name against l9-ci-sdk at the pinned SHA the receipt names.
- Reproduce at least the classification result (all four jobs labelled `compilation` at 0.45) and the SnapshotMismatchError by local read-only invocation in a scratch directory.

Any claim you cannot reproduce is a FAIL finding. Name the claim and what you observed instead.

Spec acceptance for #90:
- Run id, job id, run_attempt, head_sha and repository are each backed by a quoted REST response.
- Each of the six questions (acquisition, bundle correlation, classification, cause and owner, feedback, gap table) has a file:line answer, or UNKNOWN with the reason.
- SDK field names are verified at a named pinned SHA.
- The gap table covers E01, E02, E09, E10 and V01–V05.
- Only the one docs path changed.

## VERDICT

Post the verdict as one issue comment on the PR, in the audit-verdict grammar your system prompt gives. Then write `CTO-STATUS: audit <PASS|FAIL> <pr> <head>` and end your turn. The next head arrives as `CTO AUDIT`.
~~~~

## Verdict comment 7519813337 (verbatim, as posted, body sha256 `ce64bf36b0ec3295797f44310fb41a1d12a537608bc1d2ccb545db6f2fdac61b`)

~~~~text
AUDIT PASS Quantum-L9/l9-ci-debt-resolver#90@30d28ab3e27fda055a783a96f739d6d9942f1b75

Auditor: session_013kCcgKx2CaPBodFPqt3JSN
Required CI at 30d28ab3e27fda055a783a96f739d6d9942f1b75: 2/2 success
Lane spec: UNKNOWN — no origin commit carries the RES-ACQ-WITNESS lane spec. The criteria applied are the CTO's inline auditor brief (sha256 8691fbbb673dfcb86a5403993a04564553784870e2e9d91c0da7679f8805f9da), the `Spec acceptance for #90` section. The campaign record `Quantum-L9/Cursor-Governance:docs/campaigns/12-03-26/ci-constellation-operational-convergence-v4/campaign.json@ff8501e0b86e8a5e7ea203cf9c3c41de08f775ce` (origin/main b973fb05) has no RES-ACQ-WITNESS entry.

## Basis
Independent repeat (D23), run in this auditor session. Auditor mode was ACTIVE. Projections `l9.projection/auditor-execution@1` (bundle @acbd296b0714, authority `Quantum-L9/.github@0203266d336e` = origin/main) and `l9.projection/pr-audit@1` (composition sha256:a99e3450…) were both ADMITTED_AND_CURRENT. The contracts applied were `l9.contract/independent-audit@1`, `evidence-and-receipt@1` and `validation-and-correctness@1`, under invariants L9-EVIDENCE-001, L9-ASSURANCE-001 and L9-UNKNOWN-001.

## Reproduced (REST GET + local read-only invocation, scratch only, 2026-12-08)
- **Run identity.** `GET l9-ci-core/actions/runs/47301120016` → `{"id":47301120016,"path":".github/workflows/nightly-sink.yml","event":"schedule","run_number":18,"run_attempt":1,"head_sha":"e59d14cb153bb84a08267ff907baf1a95772092d","conclusion":"failure","repo":"Quantum-L9/l9-ci-core"}`.
- **Attempts.** `attempts/1` → `{"id":47301120016,"run_attempt":1,"head_sha":"e59d14cb…","conclusion":"failure"}`. `attempts/2` → HTTP 404.
- **Jobs.** `jobs?filter=all` gives total 6: …045, …011, …055 and …067 failed; plan …623207 and EIE …046 succeeded. Job `144932703045` has run_attempt 1 and head e59d14cb, and its failed step is 53, "Update the nightly findings issue and apply the ratchet".
- **Job log.** 3442 lines, sha256 `078b6dad…c973`, identical to the resolver's `log_sha256`.
  - Line 622 shows `--repository Quantum-L9/Cognitive.Engine.Graphs --revision 7e7911e7…`.
  - Line 3432 shows `"new": [1197…1201]` and `"ratchet": "fail"`, with python 36→40 and codeql-actions 11→12.
  - Lines 3433-3434 hold the quoted `##[error]` lines.
- **Artifact.** `15824114727`: zip sha256 `049a4f2b…5267`, member `finding-bundle.json` sha256 `c5b05a1c…85f7`. It holds 40 findings, 38 of them `L9-PYTHON-BROAD-EXCEPT`, with `snapshot.revision` 7e7911e7.
- **`acquire-github-run` at 77552d38.** Exit 0, `evidence_ready`, 4 failed jobs, 4 bundles. The CEG bundle `evidence_927e9577…` has repository `Quantum-L9/l9-ci-core` and revision `e59d14cb…`.
- **`build-sdk-knowledge`.** Exit 0: revision 7e7911e7, 40 findings, 19 entities.
- **`correlate-classify`.** Exit 1 with `SnapshotMismatchError: SDK snapshot does not match repository revision` (`document_adapter.py:61`).
- **Classification with `AbsentSDKKnowledge("revision_unbound")`.** All 4 jobs come out `compilation` at 0.45, with eligibility `unsupported` and fingerprint `failure_b05d9e67…`.
  - `compiler_error` matches `'error\n2026'` at lines 1102 and 3294.
  - `ruff_failure` matches 30 times, the first at line 324 (`sha256…`).
  - The tie is broken by `sorted(key=(-score, name))`. The conflict rule needs a runner-up of at least 0.70.
  - The ratchet line matches no rule.
- **`build-feedback-event`.** Built locally with a throwaway key and not published. It gives `new_failure`, `category: compilation`, `confidence_bucket: low`, `remediation_class: null` and `validation.result: not_run`, with limitation `no SDK evidence: no_analysis_run`.
- **Command 12.** 20 runs at e59d14cb, 0 with `path == .github/workflows/l9-analysis.yml`.
- **Command 13.** Core at e59d14cb has 28 workflows, and `git grep -e resolver-feedback -e workflow_run` finds no match.
- **SDK at `Quantum-L9/l9-ci-sdk@7de738e9d33193f2ca72bbd6f8de4d1b92f5011c`.**
  - `finding-bundle.schema.json`: `schema` const at L23, `snapshot` at L38-58 (requires `snapshot_id` and `repository_root`; `revision` optional), `findings` at L93.
  - `finding.schema.json`: `canonical_rule_id` at L73, optional.
  - `source-location.schema.json`: requires `normalized_path`.
  - The CEG bundle validates with 0 errors (Draft 2020-12, pinned `$ref` registry).
- **Resolver file:line citations at 77552d38, all re-read and holding:**
  - `cli.py`: 153, 355-387, 449-453, 517, 635, 706-767, 737-749, 775
  - `acquisition/service.py`: 100, 122-129, 191-195
  - `providers/github/provider.py`: 88-91, 109-115 (`filter=latest` at L112), 150-155, 177-188, 220-235
  - `providers/github/parser.py`: 24-57 (no `run_attempt` read anywhere in `providers/github` or `acquisition`)
  - `acquisition/evidence_bundle.py`: 104-111
  - `acquisition/models.py`: 146-167
  - `sdk/finding_bundle_adapter.py`: 61, 109, 132-145, 319-341
  - `sdk/document_adapter.py`: 51-63
  - `correlation/service.py`: 33-36
  - `classification/engine.py`: 44-66, 80-86, 141-161
  - `classification/rules.py`: 53-63, 82-90
  - `feedback/delivery.py`: 52-63
  - `feedback/outbox.py`: 28-42
  - `feedback/observation.py`: 38-44
  - `resolver-feedback.yml`: 1-6, 30-34, 50 (`RESOLVER_REF 0e392ae5`), 169-186, 195, 245, 361
  - `classification-trace.schema.json`: 36-48
  - `intelligence-feedback-event.schema.json`: 90-92
- **Ancestry.** #87 `75f656c0` is an ancestor of `77552d38` (compare: ahead_by 2, behind_by 0).
- **T-PROBE citation.** The 34/34 counts appear in the T-PROBE receipt table at L102-103. They were cited from that table, not re-observed: true as stated.

## Spec acceptance
- **REST-backed identity:** met. Run id, job id, run_attempt, head_sha and repository are each backed by a quoted REST response.
- **Six questions answered:** met. Each has a file:line answer or an explicit UNKNOWN with its reason.
- **SDK names pinned:** met. SDK field names are verified at the named pin.
- **Gap table:** met. It covers E01, E02, E09, E10 and V01-V05.
- **Diff scope:** met. The diff is exactly 1 path, `docs/evidence/RES-ACQ-WITNESS-2026-12-08.md`, added.

## Nits (non-blocking; the values reproduce)
- **N1, SDK-pin log lines.** The receipt cites lines 212, 266, 330 and 354 as `sdk-revision:` lines. Lines 266 and 354 actually read `INPUT_SDK_REVISION:` and `L9_PLAN_SDK_REVISION:`. The value 7de738e9 is the same on all four. The literal `sdk-revision:` key is at 212, 330, 1055 and 1173.
- **N2, adapter field list.** "The adapter reads exactly these names" lists a subset. The adapter also reads `severity`, `provider_rule_id`, `evidence_ids`, `locations`, and top-level `findings`, `evidence`, `limitations`, `SDK_version` and `providers[].provider_id`. All of these exist at SDK 7de738e9, so there is no wire mismatch.
- **Observation for the D-series.** `finding_bundle_adapter.py:320-327` skips any finding without `severity`, but `finding.schema.json@7de738e9` does not require `severity`. That is a second case of the adapter being stricter than the schema, beside the `snapshot.revision` case the receipt names. It has no effect on this bundle, where 40 of 40 findings are projected.

## CI
- **Required checks: 2/2 success at head.**
  - Status check `Analyze (central Core)`: success.
  - Required workflow `.github/workflows/org-ci.yml` ("Organization CI (Core)"): success.
- **All 25 check runs:** 22 success, 3 skipped (conditional `Publish analysis (Core)` jobs), 0 failing. There are no red checks.

## Auditor-authored tests
None. There was no FAIL finding to encode, so there is no byte-identity entry.


---
_Generated by [Claude Code](https://claude.ai/code)_
~~~~

## Verdict comment 7519998213 (verbatim, as posted, body sha256 `d14c7a2871af5059a584ee63016457606953f2bc8f6d584d8f3c9248ebd54b1c`)

~~~~text
AUDIT PASS Quantum-L9/l9-ci-debt-resolver#90@30d28ab3e27fda055a783a96f739d6d9942f1b75

Auditor: session_013kCcgKx2CaPBodFPqt3JSN
Required CI at 30d28ab3e27fda055a783a96f739d6d9942f1b75: 2/2 success
Lane spec: Quantum-L9/l9-ci-debt-resolver:docs/evidence/RES-ACQ-WITNESS-2026-12-08.md@30d28ab3e27fda055a783a96f739d6d9942f1b75

This corrected verdict is carried from the audit posted at https://github.com/Quantum-L9/l9-ci-debt-resolver/pull/90#issuecomment-7519813337 at the same head. There was no re-audit. It supersedes that comment, whose `Lane spec:` line was malformed.

- **Lane spec.** The CTO confirmed that the lane's deliverable is the receipt itself, so the spec line points at it. The acceptance criteria I applied came from the CTO auditor brief (sha256 8691fbbb673dfcb86a5403993a04564553784870e2e9d91c0da7679f8805f9da). They did not come from the candidate.
- **CI, re-checked 2026-12-08 at the head.** These are all of the required contexts. The ruleset's `required_status_checks` holds one, `Analyze (central Core)`, and it succeeded. The ruleset's `workflows` rule holds one, `.github/workflows/org-ci.yml`, and it succeeded. Classic branch protection lists no contexts.
- **Every check run at the head is success or skipped.** There are 25: 22 success and 3 skipped. The 3 skipped are the conditional `Publish analysis (Core)` jobs `publish-check`, `suppressed` and `invalid-mode`. None failed.

## Basis
Independent repeat (D23), run in this auditor session. Auditor mode was ACTIVE. Projections `l9.projection/auditor-execution@1` (bundle @acbd296b0714, authority `Quantum-L9/.github@0203266d336e` = origin/main) and `l9.projection/pr-audit@1` (composition sha256:a99e3450…) were both ADMITTED_AND_CURRENT. The contracts applied were `l9.contract/independent-audit@1`, `evidence-and-receipt@1` and `validation-and-correctness@1`, under invariants L9-EVIDENCE-001, L9-ASSURANCE-001 and L9-UNKNOWN-001.

## Reproduced (REST GET + local read-only invocation, scratch only, 2026-12-08)
- **Run identity.** `GET l9-ci-core/actions/runs/47301120016` → `{"id":47301120016,"path":".github/workflows/nightly-sink.yml","event":"schedule","run_number":18,"run_attempt":1,"head_sha":"e59d14cb153bb84a08267ff907baf1a95772092d","conclusion":"failure","repo":"Quantum-L9/l9-ci-core"}`.
- **Attempts.** `attempts/1` → `{"id":47301120016,"run_attempt":1,"head_sha":"e59d14cb…","conclusion":"failure"}`. `attempts/2` → HTTP 404.
- **Jobs.** `jobs?filter=all` gives total 6: …045, …011, …055 and …067 failed; plan …623207 and EIE …046 succeeded. Job `144932703045` has run_attempt 1 and head e59d14cb, and its failed step is 53, "Update the nightly findings issue and apply the ratchet".
- **Job log.** 3442 lines, sha256 `078b6dad…c973`, identical to the resolver's `log_sha256`.
  - Line 622 shows `--repository Quantum-L9/Cognitive.Engine.Graphs --revision 7e7911e7…`.
  - Line 3432 shows `"new": [1197…1201]` and `"ratchet": "fail"`, with python 36→40 and codeql-actions 11→12.
  - Lines 3433-3434 hold the quoted `##[error]` lines.
- **Artifact.** `15824114727`: zip sha256 `049a4f2b…5267`, member `finding-bundle.json` sha256 `c5b05a1c…85f7`. It holds 40 findings, 38 of them `L9-PYTHON-BROAD-EXCEPT`, with `snapshot.revision` 7e7911e7.
- **`acquire-github-run` at 77552d38.** Exit 0, `evidence_ready`, 4 failed jobs, 4 bundles. The CEG bundle `evidence_927e9577…` has repository `Quantum-L9/l9-ci-core` and revision `e59d14cb…`.
- **`build-sdk-knowledge`.** Exit 0: revision 7e7911e7, 40 findings, 19 entities.
- **`correlate-classify`.** Exit 1 with `SnapshotMismatchError: SDK snapshot does not match repository revision` (`document_adapter.py:61`).
- **Classification with `AbsentSDKKnowledge("revision_unbound")`.** All 4 jobs come out `compilation` at 0.45, with eligibility `unsupported` and fingerprint `failure_b05d9e67…`.
  - `compiler_error` matches `'error\n2026'` at lines 1102 and 3294.
  - `ruff_failure` matches 30 times, the first at line 324 (`sha256…`).
  - The tie is broken by `sorted(key=(-score, name))`. The conflict rule needs a runner-up of at least 0.70.
  - The ratchet line matches no rule.
- **`build-feedback-event`.** Built locally with a throwaway key and not published. It gives `new_failure`, `category: compilation`, `confidence_bucket: low`, `remediation_class: null` and `validation.result: not_run`, with limitation `no SDK evidence: no_analysis_run`.
- **Command 12.** 20 runs at e59d14cb, 0 with `path == .github/workflows/l9-analysis.yml`.
- **Command 13.** Core at e59d14cb has 28 workflows, and `git grep -e resolver-feedback -e workflow_run` finds no match.
- **SDK at `Quantum-L9/l9-ci-sdk@7de738e9d33193f2ca72bbd6f8de4d1b92f5011c`.**
  - `finding-bundle.schema.json`: `schema` const at L23, `snapshot` at L38-58 (requires `snapshot_id` and `repository_root`; `revision` optional), `findings` at L93.
  - `finding.schema.json`: `canonical_rule_id` at L73, optional.
  - `source-location.schema.json`: requires `normalized_path`.
  - The CEG bundle validates with 0 errors (Draft 2020-12, pinned `$ref` registry).
- **Resolver file:line citations at 77552d38, all re-read and holding:**
  - `cli.py`: 153, 355-387, 449-453, 517, 635, 706-767, 737-749, 775
  - `acquisition/service.py`: 100, 122-129, 191-195
  - `providers/github/provider.py`: 88-91, 109-115 (`filter=latest` at L112), 150-155, 177-188, 220-235
  - `providers/github/parser.py`: 24-57 (no `run_attempt` read anywhere in `providers/github` or `acquisition`)
  - `acquisition/evidence_bundle.py`: 104-111
  - `acquisition/models.py`: 146-167
  - `sdk/finding_bundle_adapter.py`: 61, 109, 132-145, 319-341
  - `sdk/document_adapter.py`: 51-63
  - `correlation/service.py`: 33-36
  - `classification/engine.py`: 44-66, 80-86, 141-161
  - `classification/rules.py`: 53-63, 82-90
  - `feedback/delivery.py`: 52-63
  - `feedback/outbox.py`: 28-42
  - `feedback/observation.py`: 38-44
  - `resolver-feedback.yml`: 1-6, 30-34, 50 (`RESOLVER_REF 0e392ae5`), 169-186, 195, 245, 361
  - `classification-trace.schema.json`: 36-48
  - `intelligence-feedback-event.schema.json`: 90-92
- **Ancestry.** #87 `75f656c0` is an ancestor of `77552d38` (compare: ahead_by 2, behind_by 0).
- **T-PROBE citation.** The 34/34 counts appear in the T-PROBE receipt table at L102-103. They were cited from that table, not re-observed: true as stated.

## Spec acceptance
- **REST-backed identity:** met. Run id, job id, run_attempt, head_sha and repository are each backed by a quoted REST response.
- **Six questions answered:** met. Each has a file:line answer or an explicit UNKNOWN with its reason.
- **SDK names pinned:** met. SDK field names are verified at the named pin.
- **Gap table:** met. It covers E01, E02, E09, E10 and V01-V05.
- **Diff scope:** met. The diff is exactly 1 path, `docs/evidence/RES-ACQ-WITNESS-2026-12-08.md`, added.

## Nits (non-blocking; the values reproduce)
- **N1, SDK-pin log lines.** The receipt cites lines 212, 266, 330 and 354 as `sdk-revision:` lines. Lines 266 and 354 actually read `INPUT_SDK_REVISION:` and `L9_PLAN_SDK_REVISION:`. The value 7de738e9 is the same on all four. The literal `sdk-revision:` key is at 212, 330, 1055 and 1173.
- **N2, adapter field list.** "The adapter reads exactly these names" lists a subset. The adapter also reads `severity`, `provider_rule_id`, `evidence_ids`, `locations`, and top-level `findings`, `evidence`, `limitations`, `SDK_version` and `providers[].provider_id`. All of these exist at SDK 7de738e9, so there is no wire mismatch.
- **Observation for the D-series.** `finding_bundle_adapter.py:320-327` skips any finding without `severity`, but `finding.schema.json@7de738e9` does not require `severity`. That is a second case of the adapter being stricter than the schema, beside the `snapshot.revision` case the receipt names. It has no effect on this bundle, where 40 of 40 findings are projected.

## CI
- **Required checks: 2/2 success at head.**
  - Status check `Analyze (central Core)`: success.
  - Required workflow `.github/workflows/org-ci.yml` ("Organization CI (Core)"): success.
- **All 25 check runs:** 22 success, 3 skipped (conditional `Publish analysis (Core)` jobs), 0 failing. There are no red checks.

## Auditor-authored tests
None. There was no FAIL finding to encode, so there is no byte-identity entry.


---
_Generated by [Claude Code](https://claude.ai/code)_
~~~~
