# Validation record — revision 4

## Structural validators (run 2026-12-04, after review corrections)

```text
$ python3 tools/verify_campaign.py
PASS (structural only): 19 phases, 31 edges, 20 orders, 77 dispositions, 116 acceptance cases (all NOT_RUN)
$ python3 tools/verify_campaign.py --self-test
34 negative controls, each REJECTED with its expected error; SELF-TEST PASS
$ python3 tools/render_lanes.py --check
RENDER CHECK PASS
```

The self-test first requires a clean baseline. Each control must fail with its own named error, not with
some other error. The controls are:

- drop a V3 case
- claim PASS without evidence
- add a requires cycle
- drop a V3 edge
- remove an F or NF disposition
- remove a known-bad witness
- invent a work unit
- add a duplicate writer
- add a prefix (directory) collision
- add a multi-path write entry
- cite an unknown test
- flip a V3 gate class
- use a nonexistent base SHA
- set WAITS_ORDER with no dependency
- tamper with the predecessor digest

**What PASS means here:** the predecessor is intact; the graph has the V3 shape and no cycle; every order
has the required fields and a witness, cites only known work units, tests and findings, and has a pinned
base; launchable orders do not collide; every finding has a disposition; every case has an owner.

**What PASS does not mean:** that any acceptance case passed (D23). All 116 are `NOT_RUN`.

## Source-grounded check (run 2026-12-04)

```text
$ python3 tools/verify_sources.py --repos /home/user
SOURCE CHECK PASS (10 writing orders)
$ python3 tools/verify_sources.py --repos /home/user --self-test
8 negative controls (6 source, 2 live PR-head), each REJECTED with its expected error; SOURCE SELF-TEST PASS
```

This check reads each repository at the order's pinned base. It uses `git show` locally, and the REST
contents API for PR heads that are not in the local checkout. For every launchable order that writes:

- each write path exists at the base, or is marked `(new)`;
- a path marked `(new)` must not already exist;
- a path marked `(delete)` must exist;
- each `make <target>` is defined by the repository's Makefile or Repo.mk at the base. For PR-ACTIVATE,
  whose stamp writes the Makefile, the targets come from Core's `make-v2` facade at the Core pin.

A path or commit that cannot be read is `UNVERIFIABLE` and fails the check.

The first run failed on four unmarked new files: RES-FEEDBACK's test, LSP-PKG's wheel test, and
PR-ACTIVATE's `Repo.mk` and `deep-plan.yml`. They are now marked `(new)`.

The controls are:

- a nonexistent Make target
- an unmarked missing path
- a path marked `new` that already exists
- a delete of an absent file
- a target missing from the Core facade
- a base at an unknown commit

Two gaps the first review found by probing are now caught: a nonexistent Make target, and a nonexistent
path.

## Known-bad witnesses reproduced (scratch copies via `git archive`, read-only; 2026-12-04)

| Order | Base | Known-bad | Result |
|---|---|---|---|
| INT-DEEP | `3838b5a6` | add an untracked `.venv/lib/x/cacert.pem` | `test_private_keys_are_not_repository_files` FAILED (1 failed, 2 passed). Without the file: 3 passed. |
| SDK-154 | PR #154 head `221da6ed` | add an unselected `tests/hidden/test_hidden.py` and hide it with `collect_ignore` in `tests/conftest.py` | The guard PASSED: the defect, a self-confirming oracle. Without the `collect_ignore`: the guard FAILED. Run with the governance venv's pytest, because the SDK checkout's venv has none. |

These runs show each defect exists at its base. They do not show any fix, and the acceptance cases stay
`NOT_RUN`.

## Not performed (NOT RUN)

- Native validation commands in the target repositories.
- Known-bad repros for the other eight launchable orders.
- The textual-conflict probe against open PRs outside the campaign. `make pr` runs it in each lane.
- Org-level rulesets, the sibling campaign's reservation state, and the PR Repair nightly startup text. All
  three are UNKNOWN through REST.

## Independent review (separate agent; it was given the pack, not the author's conclusions)

The review found 4 blockers, 9 should-fix items and 4 nits. Each is dispositioned below.

| # | Finding | Disposition |
|---|---|---|
| R01 | RES-FEEDBACK fed `l9.evidence-bundle/v1` to a `l9.finding-bundle/v1` adapter, and needed CLI changes. It also bumped `RESOLVER_REF` inside the same PR. | **Fixed.** RES-FEEDBACK now covers only the per-bundle loop, inside the workflow (E01, E02). The knowledge-document work is split into the new RES-KNOWLEDGE order (PROOF_REQUEST, E09, E10). The `RESOLVER_REF` bump is a follow-up commit. |
| R02 | The PR-ACTIVATE stamp writes far more files than its scope allowed, and used the wrong command form. `deep-plan.yml` was missing. | **Fixed.** The order uses the exact command with `--inherit all` and lists every path it writes, including `.l9/core-stamp.json` (`stamp.py:95`). `deep-plan.yml` and the #58-equivalent hunk are added. The order stops if the stamp writes any other path. |
| R03 | PR-ACTIVATE overlaps open PRs #102, #96 and #97–#100. | **Fixed.** The overlap is now recorded in LANE_MATRIX and D18. The stop condition is now "textual conflict per the `make pr` merge-tree probe" (rule 53). Same-file overlap alone does not stop the lane. #102 is the operator's PR, so the lane is not stacked on it. |
| R04 | Briefs for existing or stacked PRs sent agents to `agent_worktree_start.sh`. | **Fixed.** The renderer now writes the head ref, the `worktree_add_wired.sh` in-place checkout, or `L9_TASK_BASE_AUTHORIZED` with the parent branch. |
| R05 | The verifier missed prefix and multi-path collisions, NF dispositions, gate classes, bad bases and predecessor tampering. | **Fixed.** All are now checked, each with a negative control. Checking Make targets stays NOT RUN (see above). |
| R06 | V3 case and node fields were dropped; 76 cases had no owner; finding titles were generic. | **Fixed.** Every V3 case and node field is carried. Every case has an owner (an order, or its phase). U and AR titles now come from the V3 tables. The README says that `predecessor-v3/` stays authoritative for V3 prose. |
| R07 | The PR Repair nightly cause was overstated. | **Fixed.** The cause is now UNKNOWN in NF10, F18, PR-ACTIVATE and the README. A correction note was added to the part-2 discovery file. |
| R08 | CORE-DEEP-ADMIT scope missed the contract document, and "eight siblings" was wrong. | **Fixed.** The contract document section is in scope, and the count is now 11 entries. |
| R09 | CORE-SHADOW acceptance contradicted #420's v1 handling. | **Fixed.** The order adds a v3 schema on top of #420's v2. A v2 snapshot converts losslessly. A v1 snapshot keeps #420's behaviour, with totals restarting from the log rescan. |
| R10 | The CORE-419 D19 statement covered only the delta. | **Fixed.** A D19 statement over the full diff is now required, with a stop if any consumer would newly fail. |
| R11 | LSP-PKG named a nonexistent symbol and an undeclared build tool, and the schema move was unbounded. | **Fixed.** The order now names `schema_root()` and installs with `pip install <checkout>` through the declared hatchling backend. Schemas stay in place via `force-include`, and existing tests are not edited. |
| R12 | LSP-EMIT's dependency was inconsistent across files. | **Fixed.** It now reads "LSP-PKG merged" everywhere, with base LSP main after the merge. |
| R13 | VALIDATION.md was missing. | **Fixed.** This file. |
| R14 | Receipt-only briefs told the agent to publish, and the repository field was malformed. | **Fixed.** Receipt-only briefs are read-only with no PR. T-PROBE's repository is `l9-ci-sdk`. |
| R15 | SDK-154's write scope was too tight. | **Fixed.** It now allows one new on-disk helper. `UNSELECTED_ON_PR` and lines 170–288 stay unchanged. |
| R16 | RES-VALIDATE needed `models.py` and `protocol.py`. | **Fixed.** Both are added to its scope. |
| R17 | SDK-EVAL-API's deliverable was circular. | **Fixed.** Drafting the Proposed ADR is now launchable. Accepting it stays the SDK owner's decision (D24). |

Review evidence confirmed true:

- the tags
- LSP has no VSIX
- the `strict=false` ruleset, with no merge queue
- `bundles[0]` at line 91 of the workflow
- `SCHEMA_ROOT` at `server.py:60`
- advisory mypy
- #420's overlap
- #418, #419 and #420 merge into main without conflict
- the AST-ROUTING rules and the public `SemgrepProvider`
- the INT-DEEP root cause
- all 11 source heads

## Second independent review (fresh agent; 2026-12-04)

This review checked the R01–R17 fixes, looked for new defects in the 12 launchable orders, and tried 19
mutations of its own against the verifier. Its verdicts on R01–R17: 9 FIXED, 7 PARTIAL, 1 NOT FIXED
(R02). The verifier accepted all 19 mutations. Each item is dispositioned below.

| # | Finding | Disposition |
|---|---|---|
| Q01 | Blocker. PR-ACTIVATE's stamp exits with code 2 at the pins: `requirements-ci.txt` and `.pre-commit-config.yaml` are not Core-owned bytes. Core's `ruff.toml` reports 26 findings in `src/pr_repair/`, and Core's `pytest.ini` drops `pythonpath`. The #58 mirror missed `.gitignore` and the full pytest step. The witnesses could not be reached before merge. | **Fixed.** The order deletes both files before stamping and lists exactly what the stamp writes and records as inherited. It allows lint-only fixes in `src/pr_repair/`, with stops for a pytest import failure and for any fix that changes behaviour. It applies only hunks present in #58 to the Core-managed `l9-analysis.yml`. The deep-dispatch proof moves to CORE-DEEP-ADMIT. The known-bad witness is now the stamp failing at the pin. |
| Q02 | CORE-SHADOW's fold lost PR identity and re-run attempts. Its "exit window" was undefined, and its acceptance needed a merge. | **Fixed.** The aggregate keeps the PR-key set, per-verdict counts, first/last timestamps and the folded `(run_id, attempt)` pairs. `RETAIN_DAYS` is a constant separate from `EXIT_HOURS`. The invariant is that `tally` over aggregate plus window equals `tally` over the full history. New witnesses cover a PR whose runs straddle the fold and a re-run attempt. The scheduled-run proof is recorded as follow-up evidence. |
| Q03 | LSP-PKG's `force-include` breaks the editable install that `repo-setup` uses. Witnesses were written as passing conditions. | **Fixed.** Resolution order: the packaged resource, else the repo `schemas/lsp` located from the package source path. The known-good witness covers both install modes. The known-bad witness is red at the pin. |
| Q04 | SDK-EVAL-API: a new ADR makes `make validate` fail on a stale `MANIFEST.md`. The ADR ledger was unnamed. | **Fixed.** The scope adds `docs/adr/README.md` and `MANIFEST.md`, regenerated with the exact command from `Repo.mk:191`. |
| Q05 | RES-FEEDBACK: two bundles with the same failure fingerprint share one `event_id` (`builder.py:76-87`). | **Fixed.** The order states that this collapse is intended. The witness uses bundles with distinct fingerprints. A new stop applies if a distinct event per same-fingerprint bundle is required. |
| Q06 | RES-VALIDATE has no analyzer to compute deltas with. | **Fixed.** The scope adds a new `validation/graph.py`, with a defined edge and boundary format. Contract ids stop and route to SDK-EVAL-API. The `policy.py` path is corrected. |
| Q07 | RES-KNOWLEDGE: owner drift on E09/E10, a missing RES-FEEDBACK dependency, an unscoped schema change, and a witness that was already true at base. | **Fixed.** Owners are recomputed from the orders, and the verifier now enforces agreement in both directions. The dependency is added. The cross-repository `l9.intelligence-feedback-event/v1` change is named. The known-bad witness is red at the pin. NF08's disposition names both orders. E09 carries a `v4_note`; the V3 scenario is kept. |
| Q08 | INT-OUTCOME: the write and read-only scopes overlapped, and "verified pack catalog" named no artifact. | **Fixed.** The order now writes the new `effectiveness/outcomes.py` and `tests/effectiveness/test_outcomes.py`, reads with full paths, and names the catalog as `publication/assembler.py`. |
| Q09 | S-MYPY's repository field was a comma-separated list, its command was vague, and its stop was `none` (the hardened verifier caught the stop). | **Fixed.** `repo` is now a single repository, plus a `repos` list. The commands are exact: the `Repo.mk` `repo-check` line, and pyproject `[tool.mypy]`. There are two real stop conditions. |
| Q10 | CORE-SHADOW's brief did not pass `--base`, so `PR_STACK=auto` would resolve an ambiguous chain tip. | **Fixed.** The brief passes `--base origin/agent/builder-d/ci-class-base-fetch` with `L9_TASK_BASE_AUTHORIZED`. |
| Q11 | Nits: SDK-154's read-only range, phase M's readiness text, E02's owner, and the README's "file-for-file" claim. | **Fixed.** The range is now 155–288. Phase M's text is corrected. Owners are recomputed. The README names the five digest-only members and the `SHA256SUMS.json` mismatch. |
| Q12 | The verifier accepted all 19 mutations. | **Fixed.** 18 of them are now negative controls, each rejected with its own error. The 19th (unverified existing-PR heads) is covered two ways: recorded `pr_heads` in `campaign.json`, and a live REST comparison in `verify_sources.py`, with "PR head moved" and "PR closed" controls. |

After these fixes:

- `verify_campaign.py`: PASS, with 34 controls in its self-test.
- `verify_sources.py`: PASS, with 8 controls in its self-test.
- `render_lanes.py --check`: PASS.

Not checked by either review:

- native `make` runs in the target repositories;
- whether Core's central gates block on the ruff findings in pr-repair;
- whether `validate_repo_mk_text` accepts the extra `pr-fix*` targets. PR-ACTIVATE runs Core's `validate`; a refusal there is a stop.

## Publication gate note

The first `make pr` run stopped on the `trailing-whitespace` hook. It had removed one trailing space from
`predecessor-v3/execution/01-discovery.md` and `02-work-orders.md`. The governance hook configuration was not
changed. `PREDECESSOR_DIGESTS.txt` now records the stored digest of each file and its original ZIP-member
digest, and the verifier checks the stored digests.
- The security gate (gitleaks `generic-api-key`) flagged two git blob ids in V3 `execution/baseline.json`, under the keys
  `.l9/public-api.yaml` and `docs/architecture/public-api.md`. They are false positives: 40-hex blob ids, not
  credentials. No suppression was added. The file is recorded as digest-only, like the V3 scripts, and the V3
  ZIP member stays authoritative.

## Amendment A2 (2026-12-05)

Run from this folder after the V4-RECONCILE update:

```text
$ python3 tools/verify_campaign.py
PASS (structural only): 19 phases, 31 edges, 30 orders, 92 dispositions, 123 acceptance cases (BLOCKED 13, FAIL 1, IMPLEMENTED_NOT_RUN 26, NOT_RUN 79, PASS_INDEPENDENT 4)
$ python3 tools/verify_campaign.py --self-test
SELF-TEST PASS            # 44 controls rejected, 0 accepted (8 new A2 controls)
$ python3 tools/render_lanes.py --check
RENDER CHECK PASS
$ python3 tools/verify_sources.py --repos <checkouts>
SOURCE CHECK PASS (15 writing orders)
$ python3 tools/verify_sources.py --repos <checkouts> --self-test
SOURCE SELF-TEST PASS
```

**What PASS still does not mean.** No acceptance case passes because the verifier passes.

- The four `PASS_INDEPENDENT` cases carry a GitHub-bound independent repeat (an audit comment or a run id), and revision-bound receipts. B06 was moved to `IMPLEMENTED_NOT_RUN` after audit, because its repeat existed only as a transcript.
- `IMPLEMENTED_NOT_RUN` means merged code that has not been independently run on the acceptance witness.
- Details: [`evidence/RECONCILE-2026-12-05.md`](evidence/RECONCILE-2026-12-05.md).
