# Lane G15: Settle and state the `semgrep-l9` lane in `make pr`

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G15` (SEMGREP_IN_MAKE_PR), priority P3-LOW, wave 3.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `9d8be07b`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: B5 (D8).
- Dependencies: D8.

## OBJECTIVE

`make pr` blocks on the SDK Semgrep lane and calls it an Analyze (central Core) check, but Core now runs Semgrep only nightly, so a local block has no PR-time CI counterpart.

## EVIDENCE (rev1 citations verified 2026-11-30 at `23e69af7`; rev2 citations 2026-12-01 at `9d8be07b`. Between the two only `AGENTS.md` (append), `governance/cto-mode/MODE.yaml` (#1207), `tests/ops/autonomy/test_cto_reports_to_master.py`, `environment/program-execution/scripts/run_campaign.py` and brief folders changed; recheck MODE.yaml line numbers at bootstrap)

- `ops/scripts/run_pr_gate.sh:998-1030` (lanes `biome,semgrep-l9`), `:999` echo text, `:1022-1025`.
- `ops/ci_parity/README.md:92-96` (`d557466e`): Core moved Semgrep to `central-semgrep.yml` nightly (2026-11-21).
- `ops/ci_parity/tools.yaml:233-255` `semgrep-l9` `block: [error]`.
- `AGENTS.md` § `make pr` runs Analyze (central Core)'s Biome and SDK Semgrep gate (2026-11-06).

## PROPOSED FIX (one bounded change)

After D8: (a) keep as deliberate shift-left and correct the wording in `run_pr_gate.sh:999` and the tools.yaml comment (the AGENTS.md correction is appended by G21); or (b) make it advisory (`block: []` / WARN).

## WRITE PATHS

- `ops/scripts/run_pr_gate.sh` (echo text only under a)
- `ops/ci_parity/tools.yaml`
- `tests/ops/ci_parity/` (lane-list assertions)

## TESTS

- ci_parity manifest validation
- root-file append-only gate
- lane-list test

## DECISION

D8 (option b loosens what `make pr` blocks).

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
