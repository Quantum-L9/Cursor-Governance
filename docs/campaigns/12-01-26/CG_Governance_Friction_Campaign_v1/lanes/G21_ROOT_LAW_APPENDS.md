# Lane G21: Dated appended sections in CANONICAL_LAW.md and AGENTS.md for the single merge path and the audit verdict

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G21` (ROOT_LAW_APPENDS), priority P1-HIGH, wave 3.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `9d8be07b`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: operator merge-tool ruling (law level); audit verdict; superseded merge text.
- Dependencies: G19, G02 (law describes shipped behaviour); D10.

## OBJECTIVE

Root files carry merge text that the new law supersedes, and they are append-only.

## EVIDENCE (rev1 citations verified 2026-11-30 at `23e69af7`; rev2 citations 2026-12-01 at `9d8be07b`. Between the two only `AGENTS.md` (append), `governance/cto-mode/MODE.yaml` (#1207), `tests/ops/autonomy/test_cto_reports_to_master.py`, `environment/program-execution/scripts/run_campaign.py` and brief folders changed; recheck MODE.yaml line numbers at bootstrap)

- `ops/config/root-file-protection.json:29-31` (AGENTS.md additive_only), `:39-41` (CANONICAL_LAW.md additive_only).
- Superseded text: `AGENTS.md:2364-2371` ("… `--run` (or `gh pr merge`)"); `CANONICAL_LAW.md:505-511`, `:690-712`, `:1529-1530`, `:1794-1796`.

## PROPOSED FIX (one bounded change)

Append to CANONICAL_LAW.md one dated section: "`stack_safe_merge.py` is the only merge path on every surface; `merge_gate.py` denies every other transport; where `merge-policy.json` says `audit_required`, a merge needs a valid audit verdict for the exact head", naming each superseded section/line. Append to AGENTS.md a dated section superseding `:2364-2371`. No existing line changes; no deletion marker. If D8 = a, also append G15's Semgrep wording correction here (single AGENTS.md writer).

## WRITE PATHS

- `CANONICAL_LAW.md` (append only)
- `AGENTS.md` (append only)

## TESTS

- Root-file append-only gate green
- the PR body carries the protected-root stamp

## DECISION

D10 (operator approves the law text).

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
