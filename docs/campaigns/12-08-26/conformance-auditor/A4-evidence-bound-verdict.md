# A4: evidence-bound audit verdict and criterion preservation

Campaign `conformance-auditor-2026-12-08`, lane A4, repository `Quantum-L9/Cursor-Governance`.

## Objective

Make `l9.audit-verdict/v1` evidence-bound, and make the merge precondition consume that evidence.
The existing verdict format is amended in place: there is no parallel schema (ruling CA-D12).

1. **Closure record.** Each finding a verdict describes is parsed into a closure record with these
   optional fields:
   - exact failing subject;
   - causal mechanism;
   - owner;
   - minimum fix;
   - negative regression witness, with each test path and full sha256 it names extracted;
   - independent verification;
   - consumer census;
   - live recovery evidence;
   - prevention opportunity;
   - UNKNOWNs.
2. **Reachable evidence.** A verdict may name the auditor-contributed tests it rests on in an
   `Audit tests:` block. `ops/autonomy/merge_policy.py` (the evaluator `cto_campaign.py
   ready-check` already calls) re-reads each one at the live head. It refuses READY when a test is
   any of these:
   - missing;
   - byte-changed;
   - collected by no required check;
   - skipped, xfailed or dropped from collection.
3. **Composition obligations** (master directive, folded in). A verdict may carry obligation lines
   for:
   - admitted subjects still verifiable;
   - owner authority;
   - predecessor identity;
   - candidate/admitted classification;
   - native consumer evidence;
   - integrated-subject review.

   An open obligation precludes PASS.

Never: a green verdict for an intentionally failing criterion, or a verdict stated anywhere but the
PR comment counted as evidence.

## The amended grammar (`ops/autonomy/audit_verdict.py`)

Every line below is optional. A verdict that states none of them parses exactly as before, and its
record has exactly the old keys.

```text
**Finding F1: <title>**
- **Exact failing subject:** <text>
- **Causal mechanism:** <text>
  <indented continuation lines, e.g. nested bullets>
- **Negative regression witness:** File: `tests/x_audit.py`, sha256 `<64-hex>` ...
Audit tests:
- tests/ops/autonomy/test_x_audit.py sha256:<64-hex>
- tests/ops/autonomy/test_y_audit.py sha256:<64-hex> expect:fail
Obligation admitted_subjects_verifiable: PASS — <note>
Obligation integrated_subject_review: NOT_APPLICABLE
```

- **Closures are lenient.** They are read from the `- **Field:** value` bullets auditors already
  write; unknown labels and prose are ignored, never refused. `render_closure` emits the same
  shape, and `_closures` parses it back to an equal record.
- **`Audit tests:` is strict.** Each entry is a repository-relative path with no `..` and a full
  sha256, optionally `expect:fail`. `Audit tests: none` is an empty list. A malformed block is
  `AUDIT_TESTS_MALFORMED`.
- **Obligation lines are strict.** The six names match the swarm-auditor profile's composition
  obligations (lane A5); the states are `PASS|FAIL|UNKNOWN|NOT_APPLICABLE`. A malformed line or a
  duplicate is `OBLIGATION_MALFORMED`.
- **A PASS cannot rest on an unmet criterion.**
  - A PASS naming an `expect:fail` audit test is `PASS_WITH_FAILING_CRITERION`.
  - A PASS listing an obligation that is FAIL or UNKNOWN is `OBLIGATION_NOT_CLOSED`.
  - `verify()` therefore never returns such a PASS; it is a malformed verdict at the head, and
    unknown is never PASS.
- **New record keys** (`closures`, `audit_tests`, `obligations`) appear only when the comment
  states them. `governance/cto-mode/schemas/audit_verdict.schema.json` gains them as optional
  properties (an additive amendment; the schema stays `v1`).

## Narrow supersede (directive M-A4-3)

Before this change, a FAIL and a later PASS at the same head were always `VERDICT_CONTRADICTED`.
That forced a synthetic head move after a CTO grant cleared a scope-only FAIL. A later verdict may
now supersede an earlier one when it carries both of these lines:

```text
Supersedes: <comment id of the earlier verdict>
Grant: <decision id, e.g. CA-D15> — <the scope the grant cleared>
```

- **The two lines travel together.** Either one alone, a non-numeric id, a grant with no scope, or
  more than one of either line is `SUPERSEDE_MALFORMED`.
- **The supersede holds only when** the target is an earlier verdict on the same PR, at the same
  head, by the same auditor.
- **A different auditor's supersede is ignored**, so the two verdicts still contradict:
  `VERDICT_CONTRADICTED`.
- **These targets are refused (`SUPERSEDE_REFUSED`):** no verdict on this PR (another PR's comment
  is never on this PR), a verdict at another head, or a verdict that is not earlier.
- **A grant never clears a red criterion.** A FAIL that names an executable failing criterion is
  still red at the same head, and superseding it is `SUPERSEDE_REFUSED`. The criterion can be:
  - an `expect:fail` audit test;
  - a closure's negative regression witness test;
  - since M-A4-4 F1, a stated witness the parser cannot extract a test from. That criterion is
    unknown, and unknown is never cleared. Only an empty witness, or one saying `none` / `n/a`,
    names no criterion.
- **merge_policy honors only the latest verdict that has not been superseded,** because it reads
  `verify()`.
- **CTO ruling CA-D17 (D4 narrowing, M-A4-4): a supersede never clears a FAIL yet.** Until lane
  A3's verified auditor identity lands, the `Auditor:` line and the `Grant:` id are
  self-declared.
  - The grammar and its validation stay.
  - merge_policy treats the head as NOT READY when **any** verdict at the head supersedes a FAIL
    or a target it cannot read back: `SUPERSEDE_IDENTITY_UNVERIFIED`, failing closed. Checking
    only the latest verdict is not enough (M-A4-5 F3): a later plain PASS must not launder a FAIL
    that an earlier granted PASS superseded.
  - **Follow-up to enable it:** bind the `Auditor:` line to A3's verified auditor attestation, and
    resolve the `Grant:` decision id against a recorded CTO decision whose scope covers the
    finding. Until both hold, no supersede clears a FAIL.

The schema gains `supersedes` and `grant` as optional properties.

## The evidence check (`ops/autonomy/merge_policy.py`)

`evaluate()` checks the audit tests only after `audit_verdict.verify` accepts a PASS at the live
head, including a PASS carried forward by a pure base merge. It then re-reads each named audit test
at the live head and adds one finding per failure:

| Finding | When |
|---|---|
| `AUDIT_TEST_MISSING` | the path is absent at the live head (also covers a merged tree that lost the test) |
| `AUDIT_TEST_CHANGED` | the bytes' sha256 differs from the one the verdict names |
| `AUDIT_TEST_UNCOLLECTED` | no required check collects it: not under a `REPO_TEST_FAST_PATHS` entry in `Repo.mk` or a pytest path that `governance-self-check` names; a `norecursedirs` component; or not a `test_*.py` / `*_test.py` name |
| `AUDIT_TEST_DISABLED` | a skip, xfail or `__test__ = False` marker in the file; a pytest `addopts` `--ignore`, `--ignore-glob` or `--deselect` covering it, or any `-k` / `-m` selection (M-A4-4 F2); an ancestor `conftest.py` whose `collect_ignore` / `collect_ignore_glob` covers it, that defines a collection hook (`pytest_ignore_collect`, `pytest_collection_modifyitems`, `pytest_deselected`), or that does not parse. This covers a builder who keeps the bytes but disables collection |
| `AUDIT_TEST_UNREADABLE` | any read fails; or the pytest configuration in force (pytest's precedence: `pytest.ini`, `.pytest.ini`, `pyproject.toml` with a `[tool.pytest]` table, `tox.ini` with `[pytest]`, `setup.cfg` with `[tool:pytest]`) is not `pyproject.toml`, or does not parse (M-A4-4 F2). Unknown is never a pass |
| `SUPERSEDE_IDENTITY_UNVERIFIED` | the PASS stands only by superseding a FAIL (CA-D17) |

The collectors are the coverage guard's own
(`tests/ops/scripts/test_required_ci_collects_all_tests.py`). A parity test holds
`merge_policy.fast_paths` and `self_check_paths` equal to the guard's functions on this tree.

Files are read at the live head through `tree_client`. Failing that, the verdict client is used
when it can read files; otherwise GitHub REST contents with the raw media type, where a 404 means
absent. `cto_campaign.py` is not edited: its existing `evaluate` call gains the check through the
default.

## Acceptance criteria

1. Every existing verdict comment format of this campaign still parses. The fixture is the seven
   real verdict comments from CG #1611, #1612 and #1613 in
   `tests/ops/autonomy/a4_campaign_verdicts.json`. Their verdicts are unchanged, and their findings
   become closure records.
2. merge_policy refuses READY when a named audit test is absent at head, sha256-changed,
   uncollected by required CI, or skip/xfail-marked, with one negative test for each. Collection
   disabled through a conftest or pytest options is also tested. It allows READY when every
   condition holds.
3. A PASS listing an UNKNOWN (or FAIL) applicable obligation is rejected, and so is a PASS whose
   named audit test is intentionally failing (`expect:fail`).
4. Closure fields, audit tests and obligations round-trip through parse and render.
5. (M-A4-3) A granted supersede by the same auditor at the same head stands, and merge_policy
   honors it. Negative tests cover: a different auditor (still contradicted); no `Supersedes`
   line (contradicted); a target at another head or on no verdict of this PR, or a target that is
   not earlier (refused); a superseded FAIL whose criterion is red (refused); and malformed lines.
6. (M-A4-4) A FAIL whose witness cannot be extracted is red, so its supersede is refused, and
   every real campaign FAIL that describes a finding names a red criterion. `-k` and `-m` in
   addopts refuse. A non-pyproject pytest configuration in force, or one that does not parse,
   refuses, while a pyproject pytest table outranks `tox.ini` and `setup.cfg`. A PASS that
   supersedes a FAIL is NOT READY (`SUPERSEDE_IDENTITY_UNVERIFIED`). The auditor's criteria live
   in the empty placeholders `tests/ops/autonomy/test_audit_verdict_evidence_audit.py` and
   `tests/ops/autonomy/test_merge_policy_audit_tests_audit.py`, which the builder never edits
   and which `REPO_TEST_FAST_PATHS` collects (CA-D15).
7. The targeted tests pass; the full suite is NOT RUN (gate). The new tests are in
   `tests/ops/autonomy`, which `REPO_TEST_FAST_PATHS` already collects, so `Repo.mk` needs no
   change.

## Decisions (lane-local)

- **Lenient closures, strict new blocks.** Closure parsing never refuses, because real comments are
  prose around the fields. The `Audit tests:` and `Obligation` blocks are new syntax, so they are
  strict.
- **Markers in the test file itself count.** The bytes are pinned, so a marker in them is the
  auditor's. A skip or xfail is still not evidence, and the spec counts it as a refusal.
- **Collection hooks refuse conservatively.** Their effect on a given item cannot be proven by
  reading. The root conftest and `tests/ops/autonomy/conftest.py` define none.
- **Required CI still decides pass/fail.** merge_policy does not run the audit tests. That they
  pass is the live required checks' job, which this module already re-reads.
