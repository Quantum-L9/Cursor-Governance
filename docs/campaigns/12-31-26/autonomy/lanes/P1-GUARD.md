Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: P1-GUARD
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance

# P1-GUARD: ratchet the root-to-Program-Execution boundary guard

## CONTEXT
"PEC" means the whole Program Execution (PE) subsystem under `environment/program-execution/`. Law already requires a one-way dependency: PE consumes root governance, root never needs PE. The current guard (`tests/ops/autonomy/test_autonomy_contracts_validate.py`, `test_root_autonomy_and_the_gate_still_do_not_reach_program_execution`) reads only lines that start with `import` or `from`, and only in `autonomy/` and `ops/autonomy/`. Root reaches PE by path strings, `spec_from_file_location`, subprocesses, hashed inputs, make files, config and CI, and all of that passes the guard.

This is the first lane of the campaign. Later lanes cut the references; this one measures them and stops new ones. Nobody is evicting PE: do not plan, propose or perform its removal.

Background to read: `docs/campaigns/12-31-26/autonomy/` on branch `docs/autonomy-grants-packs-12-31-26` (Dev-Pack zip only; do not open L9-ROLE-GRANTS-Design-Pack.zip), audit section 4 "Minimal cut set". The audit read main at a50e0c21; re-check what you use against current origin/main. Do not repeat the audit.

## WRITE PATHS
- `tests/ops/autonomy/test_root_pe_boundary.py` (new)
- `tests/ops/autonomy/root_pe_boundary_allowlist.json` (new)
- `tests/ops/autonomy/test_autonomy_contracts_validate.py` (only to point the old test at the new guard, or leave it; never weaken it)
- `docs/campaigns/12-31-26/autonomy/lanes/P1-GUARD.md` (this spec)
- `docs/campaigns/12-31-26/autonomy/DISPOSITION-LEDGER.tsv` (new)
- `ops/config/python-contract.json` only if the repository requires a new test file to be registered there

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/P1-GUARD.md` in the same pull request.

Build the guard as an ordinary pytest test that uses existing helpers where they exist. No new framework, no new gate, no hook, no startup check.

- The guard scans tracked files outside `environment/program-execution/`: Python, shell, make fragments, YAML, JSON and TOML config, `.gitattributes`, and `.github/workflows/`. It detects imports, path literals, path parts joined at run time, `spec_from_file_location` loads, subprocess and make invocations, hashed or generated inputs, and config or CI listings that reach PE.
- Every reference found is classified in the allowlist as one of: `required`, `optional-registered`, `historical-or-test`, `stale`, `invalid`. Each entry carries the file, the kind of reach, a count or a stable text fragment (never a bare line number, which drifts), the audit cut-set item it belongs to (1 to 10, or `none`), and a one-line reason.
- A new reference that no entry covers fails the test and names the file, the text and what to do instead.
- An allowlist entry that no longer matches anything is reported by the test without failing it, so parallel lanes that remove references do not all have to edit this one file. The closing lane prunes it and turns that report into a failure.
- `required` entries carry the maximum count found today, so the count can only fall.
- Documentation (`*.md`, `*.mdc`, `docs/`, `reports/`) is out of the executable scan; record its count once in the ledger as a class, not line by line.
- `DISPOSITION-LEDGER.tsv` has the columns: seam id, path and revision, capability, owner, consumers, activation evidence, dependency direction, disposition, rationale, pull request, tests, residual risk. Fill one row for each of the ten cut-set items at the current revision. Dispositions: PRESERVE, REBIND/ISOLATE, CONVERGE, EXTRACT_WITH_PROOF, RETIRE_WITH_PROOF, ALREADY_SATISFIED, INVALID, BLOCKED. Do not add grant or authority-grant columns or rows: grant work is outside this campaign.

Acceptance criteria:
- The guard fails, with a readable message, on a planted reference of each kind: a path literal, a path built from joined parts, a `spec_from_file_location` load, a subprocess or make call, and a config listing. Each is a test using a temporary tree, not an edit to a real file.
- The guard passes on current origin/main with the recorded allowlist, and the pull request states the measured totals: references by class, files, and executable references by cut-set item.
- The old import-line test still passes with its assertions unchanged or strengthened.
- No production file changes behaviour; the diff contains only tests, test data and documentation, plus test registration if required.
- The guard's own run time is stated and is under ten seconds.

## NON-GOALS
- Cutting or moving any reference. That is the work of later lanes.
- Any change to `make pr`, `ops/scripts/run_pr_gate.sh`, `ops/scripts/open_pr_after_gate.sh`, gates, hooks, grants, `ops/config/merge-authority.json`, `CANONICAL_LAW.md` or `AGENTS.md`.
- Removing or relocating Program Execution.

## PUBLISH
Run the targeted tests, commit your own paths, then in two separate calls: `python3 ops/autonomy/l4_local.py authorize-release`, and `PR_REMEDIATE=1 make pr`. Own the pull request until CI is green, threads are resolved and it has no conflict, then write `CTO-STATUS: ready-to-merge` with the pull request number and head. Never merge.

## REPORT
Your first CTO-STATUS carries the coding-agent mode JSON. Do not change code before it says ACTIVE. The mode and any blocker come first; after that report blockers, questions and completion only.
