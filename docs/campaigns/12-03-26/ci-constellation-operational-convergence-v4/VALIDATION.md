# Validation record — revision 4

## Structural validators (run 2026-12-04, after review corrections)

```text
$ python3 tools/verify_campaign.py
PASS (structural only): 19 phases, 31 edges, 20 orders, 77 dispositions, 116 acceptance cases (all NOT_RUN)
$ python3 tools/verify_campaign.py --self-test
16 negative controls, each REJECTED with its expected error; SELF-TEST PASS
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
6 negative controls, each REJECTED with its expected error; SOURCE SELF-TEST PASS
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

## Publication gate note

The first `make pr` run stopped on the `trailing-whitespace` hook. It had removed one trailing space from
`predecessor-v3/execution/01-discovery.md` and `02-work-orders.md`. The governance hook configuration was not
changed. `PREDECESSOR_DIGESTS.txt` now records the stored digest of each file and its original ZIP-member
digest, and the verifier checks the stored digests.
- The security gate (gitleaks `generic-api-key`) flagged two git blob ids in V3 `execution/baseline.json`, under the keys
  `.l9/public-api.yaml` and `docs/architecture/public-api.md`. They are false positives: 40-hex blob ids, not
  credentials. No suppression was added. The file is recorded as digest-only, like the V3 scripts, and the V3
  ZIP member stays authoritative.
