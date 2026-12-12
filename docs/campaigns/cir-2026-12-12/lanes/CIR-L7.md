# CIR-L7 — Night Two sink ratchet: new L9-PYTHON-BROAD-EXCEPT finding from #2022

Campaign `cir-2026-12-12` (CTO-CI-RELIABILITY). CTO ASSIGN msg CIR-A15.
Brief-SHA256: `5203b77eb4fefc40b58c5ce56c22a8ec4990b841e39454fc625d43c6e7b7a71f`.

Base: `origin/main` @ `8659c747`. Governing projection:
`l9.projection/coding-agent-execution@1`, bundle `@acbd296b0714`.

## Evidence

- **Failing run.** l9-ci-core "Nightly findings sink (Core)" run 48954469846, job
  "Nightly Quantum-L9/Cursor-Governance" 150569155532: `ratchet failed: a
  tool's open count rose` (issue #1131). The `python` count rose: previous 1,
  open [2594, 2647], new [2594], with 2647 accepted.
- **The new finding.** Issue #1131 names it: code-scanning #2594
  `L9-PYTHON-BROAD-EXCEPT` (note) in `ops/autonomy/merge_policy.py`.
- **Which handlers.** The code-scanning API returns 403 here, so the line was
  established by running the same rule locally:
  - Rule: `l9.baseline.python.broad-except` from
    `Quantum-L9/l9-ci-sdk:l9_ci/rulesets/semgrep/python/l9-baseline-security.yml:163`
    (read-only clone), canonical id `L9-PYTHON-BROAD-EXCEPT`, severity INFO,
    `mode: shadow`. Each finding is anchored on the `try` statement.
  - `merge_policy.py` at `96896c7d5^1` (before #2022): **10** findings.
  - At `origin/main` `8659c747`: **12** findings.
  - The two new ones are exactly #2022's two added handlers
    (`git show 96896c7d5 -- ops/autonomy/merge_policy.py`):

| Site | Code at origin/main | Stated semantics |
|---|---|---|
| A | `_malformed_verdict_at`: `try` at L359, `except Exception:` at L361 around `verdict_client.issue_comments(...)` | "unreadable is unresolved, never absent" → returns `True` (malformed) |
| B | `base_merge_chain_carry`: `try` at L392, `except Exception as exc:` at L450 around the chain walk (`merge_facts.parents/on_base/changed_paths`, `audit_verdict.verify`, `_merge_base`) | "unproven is never an exemption" → `(None, "chain of base merges into … unproven: …")` |

Issue #1131 gives only the file, not the line, and the sink accepted one of the
two new fingerprints (2647). Both sites are new `except Exception` handlers from
#2022, so both are repaired.

## Repair: narrowing, not suppression (CIR-005)

Both handlers now catch `merge_policy._REMOTE_READ_FAULTS`, a named tuple:
`(RuntimeError, OSError, subprocess.SubprocessError, ValueError, KeyError,
TypeError, AttributeError)`. These are the failures a remote read through
`MergeFacts` / `VerdictClient` raises when it cannot answer:

| Fault | Source |
|---|---|
| `RuntimeError` | `GhMergeFacts._get` on a non-zero `gh` exit; `changed_paths` on a capped list; `merge_base` naming none; `audit_verdict`'s client on a failed or non-list read (`audit_verdict.py` `_gh`, `issue_comments`) |
| `OSError` | no `gh` binary, or a filesystem fault |
| `subprocess.SubprocessError` | `TimeoutExpired` from the 60 s `gh` call |
| `ValueError` | `json.JSONDecodeError` on a non-JSON body |
| `KeyError`, `TypeError`, `AttributeError` | a JSON body of the wrong shape (`["base"]["ref"]`, `.get` on a list, iterating `None`) |

- **Both sites keep their stated semantics.** A tolerated fault still makes
  site A return `True` (unresolved), and site B return no carry with
  "unproven".
- **A fault outside the set is a defect, not an unreadable fact.** It
  propagates out of `merge_policy.evaluate`. The only production caller,
  `stack_safe_merge.py:1495`, has no handler around it, so the merge command
  fails and no merge happens. That is also closed.
- **No suppression of any kind:** no `# nosemgrep`, no file-level or
  rule-level suppression, no waiver-ledger entry, no baseline reset. Nothing
  here needed the per-site convention used at L929 and L1357, because both
  sites could be enumerated.
- **The rule at the head.** It reports **10** findings, the pre-#2022 set with
  shifted lines. Neither #2022 site is reported.

## Tests (additive, `tests/ops/autonomy/test_merge_policy.py`)

| Test | What it pins |
|---|---|
| `test_the_tolerated_read_faults_are_exactly_the_named_set` | the tuple, and that `Exception` / `BaseException` are not in it |
| `test_an_unreadable_chain_carries_nothing[7 faults]` | site B: each tolerated fault → `record is None`, reason starts `chain of base merges into … unproven:` |
| `test_an_unreadable_comment_list_counts_as_malformed[7 faults]` | site A: each tolerated fault → `True` (unresolved, never absent) |
| `test_a_fault_outside_the_named_set_is_not_swallowed_as_unreadable` | an `ArithmeticError` propagates from both sites |

The new tests against the pre-change `merge_policy.py` (`origin/main`, scratch
tree with this test file):

```text
FAILED test_the_tolerated_read_faults_are_exactly_the_named_set
FAILED test_a_fault_outside_the_named_set_is_not_swallowed_as_unreadable
2 failed, 14 passed
```

- The 14 fail-closed tests pass both before and after: the fail-closed outcome
  is unchanged.
- The two tests that pin the narrowing fail only on the old catch-all.

## Runs (lane head)

```text
tests/ops/autonomy/test_merge_policy.py tests/ops/autonomy/test_merge_policy_audit_tests.py -> 182 passed (166 before + 16 new)
semgrep l9.baseline.python.broad-except on ops/autonomy/merge_policy.py                -> 10 findings (pre-#2022 count; both #2022 sites gone)
ruff check / ruff format --check (both files)                                          -> clean
full suite                                                                             -> NOT RUN (gate)
```

`tests/ops/autonomy/test_merge_policy.py` is the SAFE-MERGE-CHAIN test file:
the `FakeChainFacts` tests and the PR audit F01 tests.

## Finding: why #2022's pull-request checks did not stop it

The rule never blocks a pull request:

- **Org policy.** Core's org default policy
  (`l9-ci-core:.github/actions/resolve-governance/semgrep-policy.yaml:10-17`)
  classifies `l9.baseline.python.broad-except` (both keys) as
  `policy_key: hygiene.python.broad-except`, `mode: advisory`. Its note says
  "the SDK baseline broad-except hygiene rule (informational; no security
  effect)".
- **SDK metadata.** The rule's own metadata is `severity: INFO`,
  `mode: shadow`.
- **The nightly ratchet differs.** It counts a repository's open code-scanning
  findings per tool regardless of severity or mode, so an advisory finding
  merged at PR time raises the nightly count.

**Result:** a PR can add a broad except and pass every required check, and the
nightly sink then fails on the count. That is a policy gap between the two
lanes, not a defect in this lane. It is reported here and Core is not changed.

## Lessons (recorded here, not in memory, per operator directive 2026-12-12)

- An advisory PR-time rule plus a count ratchet at night means advisory is not
  free. Any repository in the sink can be turned red by a finding its PR checks
  allowed.
- Repository convention for a broad handler: narrow first, to a named tuple of
  the faults the body can raise. Keep `# nosemgrep: … -- <reason>` for genuine
  catch-all boundaries only.
