# Lane L1-P1A — PEC path matching anchored at the repository root
Brief-Kind: builder

## EVIDENCE
`environment/program-execution/core/program-execution-controller-template/scripts/pec/contracts.py:68-77` `path_allowed` falls back to `PurePosixPath(normalized).match(pattern)`, which is right-anchored, so the do_not_build pattern `.github/**` also matched `authority/admitted/.github/*` in the compiler campaign. A bare-directory scope such as `tests/` is accepted at intake and refused at write time.

## WRITE PATHS
- `environment/program-execution/core/program-execution-controller-template/scripts/pec/contracts.py`
- `environment/program-execution/scripts/campaign_input.py` (the `--check-input` front door) and any intake validator it calls for scope/DNB patterns (name it in a CTO-STATUS before editing a file not listed here)
- new test file `environment/program-execution/scripts/tests/test_pec_path_anchoring.py`, and a test under the controller template's tests if it has its own
- `docs/campaigns/pec-hardening-2026-12/lanes/L1-P1A.md` (spec)

## SPEC
Spec file: `docs/campaigns/pec-hardening-2026-12/lanes/L1-P1A.md`
- Every write-scope pattern and every do_not_build pattern is matched from the repository root: `.github/**` matches `.github/workflows/x.yml` and does NOT match `authority/admitted/.github/x.yml`; `docs/*.md` does not match `a/docs/x.md`.
- `**` semantics stay as today for root-anchored paths (`a/**` matches `a/b/c.py`; exact file patterns match only that file).
- A bare-directory scope entry (`tests/` or `tests`) is rejected at `run_campaign.py --check-input` with a message naming the fix `tests/**`; it is no longer accepted at intake and refused at write time.
- Regression tests cover both directions: the false match is gone, a true match still matches, a true DNB hit is still refused, the bare-directory entry is refused at check-input.
- No other caller of `path_allowed` changes behaviour for root-anchored inputs; list every caller in the PR body with the evidence.
