# ADM-CANONICAL-FORM — the binding verifier accepts .github's canonical admission ADR form

Lane: ADM-CANONICAL-FORM (builder), 2026-12-11. Authority: master CTO ANSWER M-A-ADM (2026-12-11 02:50Z), a FIX-FIRST
consumer-defect lane. The architecture is frozen. There is no new verification path and strictness stays equal. Coding-agent
mode ACTIVE: `l9.projection/coding-agent-execution@1` ADMITTED_AND_CURRENT, bundle @acbd296b0714, authority origin/main
@e2e0bab9fbc3. Source classes read: invariants (L9-ADMISSION-001, L9-PROMOTION-001, L9-MONOTONIC-001, L9-UNKNOWN-001),
contracts (`l9.contract/admission-and-promotion@1`) and authority model (`admission_rules`).

## Defect

`_admission_authority` in `skills/l9-coding-agent/scripts/verify_canonical_binding.py` (R3, formerly `:1977-1978`) returned
`ADMISSION_AUTHORITY_NOT_ACCEPTED` unless the ADR `**Status:**` body started `Accepted` and contained the literal word
`admitted`. From ADR-046 (v3.55.0) on, Quantum-L9/.github writes admission as follows:

> **Status:** Accepted for semantic-foundation v3.55.0. The repository owner confirmed admission on 2026-12-09 for the exact
> subject `ADMIT-SUBJECT v3.55.0 4ab86c40… sha256:d9de38a8… verify=PASS` … (`session_0144YsS2u9QRagLBMTLstqma`) …

ADR-047 (v3.56.0, .github#368) uses the same form. Neither record contains `admitted`, and .github cannot edit either one
without voiding the admission (L9-REVISION-001). The verifier therefore refused both successor bindings (#1945, #1947) and
would refuse every later admission.

## Change

The R3 test moves into `_accepted_admission(body)`. The body passes only in one of these two forms:

| Form | Requirement |
|---|---|
| legacy (unchanged) | starts `Accepted` AND contains `admitted` |
| canonical | starts `Accepted for semantic-foundation v<X>` AND contains `confirmed admission` AND contains at least one `ADMIT-SUBJECT v<X>`, with every `ADMIT-SUBJECT v…` in the body equal to `<X>` |

A version is matched whole (`v(\d+\.\d+\.\d+)` not followed by a word character or `.<digit>`). As a result, `v3.55.01` and
`v3.55.0.1` never match `v3.55.0`, and a sentence-ending period is allowed. Every other body returns the existing reason code
`ADMISSION_AUTHORITY_NOT_ACCEPTED`. This includes Candidate, Proposed and Superseded statuses, a missing subject, a mismatched
subject, and a body without `confirmed admission`.

The session check (R4) is unchanged. The diff touches only the R3 condition line:

```diff
-    if not body.startswith("Accepted") or "admitted" not in body:
+    if not _accepted_admission(body):
         return "ADMISSION_AUTHORITY_NOT_ACCEPTED", {"adr": adr_path, "adr_status": status}
     cited = authority_ref.split("bound for", 1)[0]
```

`cited`, `_ADMISSION_SESSION`, `absent` and `ADMISSION_AUTHORITY_MISMATCH` are byte-identical. Both forms still have to pass
R4, so every session cited as the admission session must appear in the Status line.

### Why strictness is equal

The two forms require the same three things from the same line. Each requires an accepted status (a leading `Accepted`).
Each requires an explicit owner admission: the word `admitted`, or the phrase `confirmed admission`. Each also faces the same
R4 session binding. The canonical form adds a further condition that the legacy form never had: the line must name the exact
admitted subject (`ADMIT-SUBJECT`), and that subject's version must equal the accepted release. That is the
`exact_subject_identity` / `exact_subject_revision_or_digest_when_revisioned` requirement of `admission_rules`.

No new pass path, route or reason code was added. The canonical form is a second spelling evaluated inside the same R3 step.
The same R1, R2 and R4 steps and the same grandfather list surround it, and it is reached only through `resolve_admission`.
The legacy branch is unchanged, so nothing it refused before is accepted now.

## Tests

The new file is `tests/skills/l9_coding_agent/test_admission_canonical_form.py`, the path listed in the lane brief.
`tests/skills/l9_coding_agent/` did not exist before this lane. The pack's own `skills/l9-coding-agent/tests/` also holds
verifier tests, but a file added there must be classified in the pack's manifest, which is outside this lane's write paths.
The brief's listed path was therefore used.

Fixtures in `tests/skills/l9_coding_agent/fixtures/admission_adr/` are copied byte for byte. A test re-hashes each fixture
against its source git blob id:

| Fixture | Source | Blob | sha256 |
|---|---|---|---|
| `ADR-046-admission-of-v3.55.0-cumulative-successor-and-f-hist-01-identities.md` | Quantum-L9/.github `88f6f96c2c1d7b61d7be3ede05df603f2174110b` | `00d4d8bd7ffaf9b3b231272f0b014ecbd273e243` | `0afb442638cb60bd66fca36f4086d86f03923de5bf0af2b86fbd3b3848a8718b` |
| `ADR-047-autonomy-activation-successors-technical-coordination-v2-and-operating-plane-v3.md` | Quantum-L9/.github main `8dfbd788cd76d92ee2861ddd891815f8237baaea` (merge of #368; same blob as its head `b7e9e5d907296b3c7bed6ef113a57af03b5baa72`) | `921d44ded69c67b5a73eec80b14b7037df6fec66` | `1186cb163f53918affb80ac8afe818b871c3cb4b80f478c6716ea3c981049644` |

The cases below run `_admission_authority` against a real git repository pinned through `PinnedTree`:

| Case | Expected |
|---|---|
| real ADR-046 @88f6f96c, cited session `session_0144YsS2u9QRagLBMTLstqma` | accepted |
| real ADR-047 (.github main 8dfbd788), both relaying sessions cited | accepted |
| legacy `Accepted … admitted …` (ADR-033 shape) | accepted |
| body not starting `Accepted` | `ADMISSION_AUTHORITY_NOT_ACCEPTED` |
| `ADMIT-SUBJECT` missing | `ADMISSION_AUTHORITY_NOT_ACCEPTED` |
| `ADMIT-SUBJECT v3.54.0` against `Accepted for … v3.55.0` | `ADMISSION_AUTHORITY_NOT_ACCEPTED` |
| `ADMIT-SUBJECT v3.55.01` / `v3.55.0.1` (version prefix) | `ADMISSION_AUTHORITY_NOT_ACCEPTED` |
| `Proposed for …` | `ADMISSION_AUTHORITY_NOT_ACCEPTED` |
| `Superseded by ADR-099. Accepted for …` | `ADMISSION_AUTHORITY_NOT_ACCEPTED` |
| `confirmed admission` absent | `ADMISSION_AUTHORITY_NOT_ACCEPTED` |
| cited admission session absent from the ADR-046 Status line | `ADMISSION_AUTHORITY_MISMATCH` |
| ADR-047 with one relaying session swapped | `ADMISSION_AUTHORITY_MISMATCH` |

### Pinned auditor tests

No existing test pins a refusal of the canonical form. The G29 tests in
`tests/skills/l9_global_architect/test_architecture_intelligence_binding.py` use the legacy ADR-033 Status (still accepted)
and the ADR-043 Candidate Status (still refused), and all of them pass unchanged. No test id moves, so no patch is staged
under `docs/campaigns/convergence-12-10/lanes/ADM-CANONICAL-FORM/`. The rule comment in that file (`:568`, "R3 … contains
"admitted"") now describes only the legacy form. Updating it is the owner's decision and is left untouched.

## Results (2026-12-11, worktree base origin/main 45f3e356)

- `tests/skills/l9_coding_agent/test_admission_canonical_form.py`: 15 passed.
- The following targeted suites: 241 passed in total, the new file included.
  - `tests/skills/l9_global_architect/test_architecture_intelligence_binding.py`
  - `tests/skills/l9_pr_audit/test_canonical_authority_binding.py`
  - `tests/test_coding_projection.py`
  - `tests/ops/autonomy/test_coding_agent_binding_gate.py`
  - `tests/ops/autonomy/test_projection_mode_reuse.py`
  - `tests/tools/authority/test_produce_binding_bundle.py`
- `skills/l9-coding-agent/tests`: 73 passed.
- Full suite NOT RUN (gate). CI is the record.

Observation outside lane paths: `skills/l9-coding-agent/scripts/validate_runtime_alignment.py` fails with
`unclassified packaged file` (`scripts/selector_parity.json`, `tests/test_selection_*.py`, `tests/fixtures/selector_evaluator/*`).
It fails identically on unmodified main@45f3e35 and is unaffected by this lane. It is reported to the CTO, not repaired here.

## Post-merge fix (CTO REMEDIATE, 2026-12-11)

#1959 merged at 7d98f4d8 and added a new test directory, `tests/skills/l9_coding_agent`, that no required check collected.
From then on, the `Analyze (central Core)` test-fast phase failed on every pull request and in the merge queue. Example:
run 48707658645 on #1974, which failed two tests:

- `tests/ops/scripts/test_required_ci_collects_all_tests.py::test_every_test_directory_is_collected_by_a_required_check`
- `tests/ops/scripts/test_pr_ci_test_coverage.py::test_every_collected_test_file_runs_on_pull_requests_or_is_pinned`

The fix adds `tests/skills/l9_coding_agent` to `REPO_TEST_FAST_PATHS` in `Repo.mk` as one literal, appended line. Neither the
allowlist nor the pinned baseline is used. Both guards fail on unmodified main @ecff4d4. With the fix, both guards and
`test_admission_canonical_form.py` pass: 52 passed.

### Why #1959's own CI did not catch it

The `Analyze (central Core)` run on #1959 (job 149706035705, head d571beb7) used changed-path test scoping:

> pr-test-scope: run 17 of 1031 test file(s) (7 changed path(s) reach 17 test file(s))

The two guard tests read `Repo.mk` and the test tree as a whole, so no path that #1959 changed reaches them. Changed-path
scoping therefore deselected them, and the phase passed: 502 passed, 140 deselected. The guards ran only on later PRs whose
changed paths reach `tests/ops/scripts`, and in the merge queue.

The gap is that adding a new test directory does not reach the collection guards in pr-test-scope. That gap is outside this
lane's paths and is reported to the CTO, not changed here.
