# W1 receipt witness (MC-A242)

Status: final record as of 2026-12-15T21:10Z. Hops a–d are proven as stated
below; hop e stays NOT PROVEN, hop f stays PARTIAL and the learning hops stay
NOT PROVEN. Those open hops are recorded here as open findings, not as work in
progress on this document.

Campaign `CI-CONVERGENCE-2026-12-13`, assignment W1-receipt-witness (master
MC-A242, Founder P2). This is a read-only evaluation. It records what three
downstream consumers (SDK, Assurance, Resolver) do with one failing Core Analyze
receipt, and whether any of them names Core as the owner of the failure. No
failure was manufactured, no threshold was changed, and the Resolver adapter
follow-on was not started.

## Outcome

| Consumer | Verdict on the run | Subject it binds | Names Core (`26eefb36`) as owner? |
|---|---|---|---|
| SDK `observation project-tests` (l9-ci-sdk 2.3.0) | `l9.tests` status `failed` | Cursor-Governance @ `36bce1ab` (the receipt's tested merge revision) | **No.** The observation has no owner field. Core appears only as the receipt artifact it digests. |
| Assurance `evaluate` (l9-assurance `92be39ef`) | Decision **FAIL** (exit 20); `L9.CI.TESTS` **FAIL** "l9.tests positively reported failure" | Cursor-Governance @ `36bce1ab` | **No.** `decision.json` contains no `l9-ci-core` and no `26eefb36`. The failure is attributed to the subject. |
| Resolver `acquire-github-run` (l9-ci-debt-resolver `ef06ee3b`) | `terminal_state: evidence_ready`; 1 failed job, failed command "Enforce repository verification" | Cursor-Governance @ `8ac05793` (the run's `head_sha`, the PR head, **not** the tested merge revision `36bce1ab`) | **No.** No owner field. Core appears only in the redacted job log, as the action pin `l9-ci-core@56575065…`, not as `core_sha` `26eefb36`. Its classification schema has no owner field, and its category enum has no Core-tool-defect class. |

Against the expectation in the assignment:

- **"Assurance's fail agrees."** Observed: yes, as a verdict. Assurance fails
  `L9.CI.TESTS`, and that agrees with the receipt's `verdict.result: fail`.
  Assurance does not attribute the failure to Core; it binds it to the
  Cursor-Governance subject. That is by design, since Assurance has no owner
  concept, but it means no consumer here names Core.
- **"The Resolver misattributes it."** Observed: the acquisition stage binds
  the subject to Cursor-Governance from the run metadata, and from the PR head
  rather than the tested merge revision. It records no owner, and its closed
  category set has no Core-tool-defect category. Classification
  (`correlate-classify`) was **NOT RUN**: it needs an SDK knowledge document
  for the subject revision, and none exists to give it (hop e). Which category
  the Resolver would assign is therefore UNKNOWN. What the acquisition shows is that nothing in its output, and
  nothing in its classification schema, can name Core as the owner.

## Proof hops (MC-A246)

Each hop is PROVEN only when it was observed here with the evidence named. The
snapshot below was taken 2026-12-15T19:20Z. Core main was then
`a96f998dbbc85383ba90707e2a85b4bf2f10e261` (#621).

| Hop | Status | Evidence |
|---|---|---|
| a. Original failing receipt | **PROVEN** | Run 49619495557 attempt 1, artifact id 16917688761, receipt sha256 `080489db…6b1eb`. `core_sha` `26eefb366afb5391f254a967f65c99c68ade215f`; `workflow_blob` `6194019629e9be2aca5a6212c10409d0c7c9aeb2`; completeness expected 82, collected 81, missing 1 (`environment/program-execution/peer_execution/autonomy/tests/test_cli.py::CliTests::test_init_and_plan`), status `omitted`; verdict `result: fail`, `omission_gate: fails`. |
| a′. Receipt binds its own workflow | **PROVEN** | `git rev-parse 26eefb366afb5391f254a967f65c99c68ade215f:.github/workflows/org-ci.yml` = `6194019629e9be2aca5a6212c10409d0c7c9aeb2`, equal to the receipt's `workflow_blob`. At that revision `org-ci.yml:214`, `:1725` and `:2294` read `CORE_SHA: ${{ github.workflow_sha }}`. |
| b. Corrective revision (Core #621 merge) | **PROVEN** | Quantum-L9/l9-ci-core#621 ("fix(pr-test-scope): honour the root conftest's literal collect_ignore (CICV MC-A232, L6)") is on Core main as `a96f998dbbc85383ba90707e2a85b4bf2f10e261` (single parent `8d47161e`; squash of PR head `79063a6e` per MC-A259). Observed over git; this session has no REST access to Core. |
| c. Consumer pin and execution revision | **PROVEN for the red run** | The red run executed Core `26eefb36` (receipt `core_sha`, workflow blob matched, a′). `git merge-base --is-ancestor a96f998d 26eefb36` exits 1, so the red run did **not** contain the correction. **Caution for d:** `git rev-parse a96f998d:.github/workflows/org-ci.yml` is also `6194019629e9be2aca5a6212c10409d0c7c9aeb2`; #621 did not change `org-ci.yml`. Blob equality therefore cannot tell `26eefb36` and `a96f998d` apart. Only the `core_sha` ancestry test discriminates. |
| d. Corrected receipt from a new run (MC-A268, MC-A280) | **PROVEN for collection; verdict not pass** | Witness: Cursor-Governance#2141 (base `main`, head `9a22b6a9`), run **49634596707** attempt 1, receipt sha256 `c5d2abc7…e790`. (1) `core_sha` `368a3337b64f35ddd4841439a81e709fd1abeb8f` (Core #620); `git merge-base --is-ancestor a96f998d 368a3337` exits **0**. (2) `workflow_blob` `6194019629…` = `368a3337:.github/workflows/org-ci.yml` (equal, but not discriminating; see c). (3) `test_init_and_plan` is **collected and passed**: the test-fast pytest session lists `autonomy/tests/test_cli.py::CliTests::test_init_and_plan`, with `collection_errors 0`, `failed 0`, `errored 0`, `exitstatus 0`. The phase is `pass` (90 collected, 90 executed). The receipt verdict is still **`incomplete`**, for an unrelated reason: this run's suite was `full` and unscoped, and completeness reports 87 of 12842 expected collected. The collected item id is relative to the session rootdir (`autonomy/tests/…`), while `expected-tests.json` names it from the repository root (`environment/program-execution/peer_execution/autonomy/tests/…`). Whether that path-root mismatch contributes to the 12755 "missing" is UNKNOWN; it is recorded here as a possible Core finding, not a verified one. The chronologically first qualifying run, 49626344945 (#2139, Core `a96f998d`), was an authoritative empty selection that selected no test, so it proves nothing about collection. |
| d (original plan). Corrected receipt from a new #2136 run | **superseded** | A re-run of 49619495557 replays its original `workflow_sha` (`26eefb36`) and proves nothing (MC-A259). The witness needs a **new** Analyze run, triggered by a new event on CG #2136; the master produces it when Founder-paused publishing resumes. Acceptance: (1) `git merge-base --is-ancestor a96f998d <core_sha>` exits 0; (2) `workflow_blob` = `git rev-parse <core_sha>:.github/workflows/org-ci.yml`; (3) completeness no longer omits `…/autonomy/tests/test_cli.py::CliTests::test_init_and_plan`. A `core_sha` that fails (1) is "unchanged revision — proves nothing". |
| e. Resolver classification and correction owner | **NOT PROVEN** | Acquisition was run on the red run (section 2): subject bound to CG @ `8ac05793`, no owner field. Classification (`correlate-classify --evidence-bundle … --SDK-knowledge …`) was **not run**. It requires an `sdk-knowledge-document` for the subject revision, none exists, and the resolver states it "does not manufacture SDK snapshot, entity, contract, finding … identities" (README, "SDK authority boundary"). Building one by hand would fabricate the input. The schema has no correction-owner field (section 2). Acquisition on the corrected run is pending d. |
| f. Verified outcome | **PARTIAL** | Proven: the omitted test is collected and passes on a Core revision containing #621 (d). Not proven: a corrected receipt with verdict `pass` for a scoped run equivalent to the red one. The only post-#621 receipt that selected the test is an unscoped full run whose verdict is `incomplete` for an unrelated reason (d). |

## Subject

| Field | Value |
|---|---|
| PR | Quantum-L9/Cursor-Governance#2136 (open; head `8ac05793367ba42a2c47286041b5c7d157778ba3`, base `6067eef5147649605b66a5136b0318c84c37e1d2`) |
| Run | 49619495557, attempt 1, "Organization CI (Core)", event `pull_request`, conclusion `failure` |
| Job | 152810579550 "Analyze (central Core)", 2026-12-15T18:49:02Z → 18:50:36Z, `failure` |
| Artifact | `l9-core-analyze-receipt-49619495557-1-org-semgrep` (id 16917688761, 7151 bytes) |

The receipt (`l9-core-analyze-receipt.json`, sha256
`080489db98bd5a0fe256886c8a323750355fdeb7ce9b779eac167c30ad66b1eb`, schema
`l9.core-analyze-receipt/v4`):

- `core_sha` `26eefb366afb5391f254a967f65c99c68ade215f`; `repository`
  Quantum-L9/Cursor-Governance; `requested_revision` = `tested_revision` =
  `36bce1ab200442ce9302a196e6e05eed3bf94a61`. That commit is GitHub's merge of
  `8ac05793` into `6067eef5` (the PR's `merge_commit_sha`).
- `selected_suite`: `selection: authoritative`, `action: scoped`, phase
  `test-fast`, 7 of 1063 test files ("4 changed path(s) reach 7 test file(s)").
- `completeness`: expected 82, collected 81, missing 1,
  `environment/program-execution/peer_execution/autonomy/tests/test_cli.py::CliTests::test_init_and_plan`,
  status `omitted`, reason "1 selected test(s) not collected".
- `obligations`: `revision_bound`, `scope_recorded` and `expected_derived`
  satisfied; `collection_complete` and `tests_passed` unsatisfied.
- `verdict`: `result: fail`, `failure_kind: command`, `omission_gate: fails`,
  `repository_verification: fail`, `job_status: failure`, `contract_mode:
  required`.

The correction owner is Core (L6 = Quantum-L9/l9-ci-core#621), per the
assignment. This document does not evaluate that fix.

Other files in the artifact (sha256): `expected-tests.json` `4400fc7a…4d10`,
`phases.json` `e4a4dde1…7ba7`, `pytest-sessions-test-fast.jsonl`
`9d4fd156…2999`, `test-scope.json` `3d8091c8…5c289`.

## 1. SDK project-tests → Assurance evaluate

SDK: l9-ci-sdk `v2.3.0` (`2fe8ed26`); its `l9_ci` package is identical to SDK
main `8e25ffc3`.

```
l9-ci observation project-tests \
  --input art/l9-core-analyze-receipt.json \
  --repository Quantum-L9/Cursor-Governance \
  --revision 36bce1ab200442ce9302a196e6e05eed3bf94a61 \
  --configuration-digest 080489db98bd5a0fe256886c8a323750355fdeb7ce9b779eac167c30ad66b1eb \
  --run-id 49619495557 --attempt 1 \
  --started-at 2026-12-15T18:49:02Z --completed-at 2026-12-15T18:50:36Z \
  --output tests-observation.json --format json
```

Exit 0. Output `tests-observation.json` (sha256
`87b300619020740b9279e6a15d708e9ea0878c5bda212cc52850fea4d25a3275`):
`check.id: l9.tests`, `execution.status: failed`, subject `git-revision`
Quantum-L9/Cursor-Governance @ `36bce1ab…`, producer `l9-ci-sdk` 2.3.0,
`observationId`
`sha256:60a3dd9886787706790924442fc458fca7ede6f4e729efa343fec8385207b554`,
0 findings. The five receipt files are listed as artifacts by digest.

Hand-run choices, stated:

- `--configuration-digest` is the receipt's own sha256. No hosted producer
  value exists for a hand run.
- `--started-at` and `--completed-at` are the analyze job's timestamps from the
  Actions API; the receipt carries none (CICV-B1 limitation).

Assurance: l9-assurance `92be39efc93c4e814c0b40c573ce7c2e00a20ef1`. The
subject file names Quantum-L9/Cursor-Governance @ `36bce1ab…`.

```
l9-assurance evidence admit --subject subject.json --input obs \
  --received-at 2026-12-15T18:50:36Z --output admission
```

Exit 0: "Accepted 1; rejected 0; quarantined 0; duplicate 0."

```
l9-assurance evaluate --subject subject.json \
  --profile l9.pull-request@1 --policy l9.organization-default@1 \
  --evidence admission/accepted \
  --evaluation-time 2026-12-15T18:50:36Z --output assurance
```

Exit 20, "Decision fail.", decision id
`dec_674a9fed9d3ff8577037e2caebd3405688081ab6`:

| Control | Result | Reason |
|---|---|---|
| `L9.CI.EVIDENCE_REVISION_CONSISTENCY` | PASS | all admitted evidence references the exact subject revision |
| `L9.CI.TESTS` | **FAIL** | l9.tests positively reported failure |
| `L9.CI.LINT` | INDETERMINATE | l9.lint cardinality 0 outside 1..1 |
| `L9.CI.MANDATORY_FINDINGS_ABSENT` | INDETERMINATE | mandatory findings observation is missing |
| `L9.CI.REPOSITORY_METADATA` | INDETERMINATE | l9.repository-metadata cardinality 0 outside 1..1 |
| `L9.CI.SDK_VALIDATION` | INDETERMINATE | l9.sdk-validation cardinality 0 outside 1..1 |
| `L9.CI.TRANSPORT_PACKET` | INDETERMINATE | l9.transport-packet cardinality 0 outside 1..1 |

The indeterminate rows only reflect that this hand run admitted the single
`l9.tests` observation. They are not findings about the subject.

## 2. Resolver acquire-github-run

Resolver: Quantum-L9/l9-ci-debt-resolver `ef06ee3ba90e7b0424d9e831d7dcc6524f51365c`,
installed editable from a read-only clone. A non-editable wheel install fails
with `SchemaValidationError: schema is outside registry`, because the
resolver resolves its schemas from the repository layout.

```
l9-debt-resolver acquire-github-run \
  --repository Quantum-L9/Cursor-Governance \
  --run-id 49619495557 --run-attempt 1 --emit-bundles bundles2
```

Exit 0. Report `l9.acquisition-report/v1`: `terminal_state: evidence_ready`,
`run_conclusion: failure`, `failed_job_count: 1`, `evidence_count: 1`,
`complete_evidence_count: 1`, limitation "log redaction classes:
ASSIGNMENT_SECRET,UNIX_PATH".

- Evidence (`l9.ci-run-evidence/v1`): job 152810579550 "Analyze (central
  Core)", `failed_command` "Enforce repository verification", `authority_class`
  `RUNTIME_LOG`, `log_completeness: complete`, log sha256
  `f82634ba78b9644d712c9e7b3ef0067bbe4aeb7b6c78c4c666543bf747477dd4`.
- Provenance: `workflow_revision` `8ac05793…`, sourced from "rest:actions/runs/{run_id}[/attempts/{n}] head_sha".
- Bundle (`l9.evidence-bundle/v1`): `repository` Quantum-L9/Cursor-Governance,
  `revision` `8ac05793367ba42a2c47286041b5c7d157778ba3`. Failed steps: 20
  "Enforce repository verification" and 23 "Write the Analyze receipt".
- Core in the output: once, in the redacted log, as the action pin
  `Quantum-L9/l9-ci-core@56575065666b833890b1a0930e910fd9cc36ab20`. There is no
  field for it, and `core_sha` `26eefb36` does not appear.
- Classification capacity (read from `schemas/resolver/ci-failure-classification.schema.json`):
  - `category` is one of `configuration`, `dependency`, `compilation`,
    `test_failure`, `lint_failure`, `type_failure`, `generated_file_drift`,
    `security_failure`, `infrastructure`, `code_scanning_ratchet`,
    `unsupported`;
  - the schema has no owner property;
  - the only owner-like field in the resolver's schemas is
    `intelligence-feedback-event` `gate.owner`, a keyed pseudonym of the gate
    mechanism's operator, documented as "not the remediation owner".

## 3. Owner verdicts

| Output | Names Core at `core_sha` as owner | Evidence |
|---|---|---|
| SDK `l9.tests` observation | No | no owner field; subject = Cursor-Governance @ `36bce1ab` |
| Assurance decision | No | 0 occurrences of `l9-ci-core` or `26eefb36` in `decision.json`; verdict bound to Cursor-Governance @ `36bce1ab` |
| Resolver acquisition and bundle | No | subject = Cursor-Governance @ `8ac05793` (run `head_sha`, not the tested revision); Core only as an action pin in the log; no owner field, no Core-tool-defect category |

Two further observations, not owner verdicts:

- The SDK and Assurance bind the revision that was tested (`36bce1ab`, from the
  receipt). The Resolver binds the run's `head_sha` (`8ac05793`, the PR head).
  On a `pull_request` run these differ, so the Resolver's subject is not the
  revision Core tested.
- The receipt is the only artifact that carries `core_sha`, and none of the
  three consumers carries it forward.

## 4. Corrective pair (green row not yet observed)

#621 merged as `a96f998d`. The green row needs a **new** Analyze run on #2136,
not a re-run of 49619495557 (see hop d). Record:

| | Run id | Attempt | Core SHA in receipt | Receipt verdict | Completeness (expected / collected) | Assurance `L9.CI.TESTS` |
|---|---|---|---|---|---|---|
| Red (this witness) | 49619495557 | 1 | `26eefb366afb5391f254a967f65c99c68ade215f` | fail | 82 / 81 | FAIL |
| After #621 (CG#2141) | 49634596707 | 1 | `368a3337b64f35ddd4841439a81e709fd1abeb8f` (contains `a96f998d`) | incomplete (full, unscoped) | 12842 / 87; `test_init_and_plan` collected and passed | not evaluated |

For the green row, also record:

- `git merge-base --is-ancestor a96f998dbbc85383ba90707e2a85b4bf2f10e261 <core_sha>`,
  which must succeed;
- `git rev-parse <core_sha>:.github/workflows/org-ci.yml`, which must equal
  the receipt's `workflow_blob`;
- the Resolver `acquire-github-run` result for the new run.

## Learning hops

| Hop | Status | Evidence |
|---|---|---|
| Intelligence ingestion of this failure | **NOT PROVEN** | Not observed. No ingestion record, event id or store write for run 49619495557 was found or checked in this session. |
| Downstream consumption of any such learning | **NOT PROVEN** | Not observed. |

This document makes no claim that the failure, its cause or its correction
was learned institutionally.

## Reproduction notes

- Local, in a scratch directory. Nothing was written to any repository except
  this document.
- The artifact was downloaded with `gh api
  repos/Quantum-L9/Cursor-Governance/actions/artifacts/16917688761/zip`.
- The Resolver read the run through the GitHub REST API with this session's
  read access, using the container's proxy CA bundle (`SSL_CERT_FILE`).
- Memory: UNKNOWN. This session has no L9-Memory connector.
