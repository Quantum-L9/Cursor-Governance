# Lane G27: Campaign pack publication enforced: no lane, launch, verdict or close without a published pack spec

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G27` (PACK_PUBLICATION_ENFORCED), priority P1-HIGH, wave 4.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `9d8be07b`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: operator ruling 2026-12-01 (pack publication).
- Dependencies: sequenced after G04a, G03a, G03b and G20 for their files (one writer at a time); its new module can land first.

## OBJECTIVE

A campaign's lane briefs, decisions and proofs can live only in a transcript, a scratchpad or a `.l9/` working file, where nothing can audit or validate against them (the gov-cto-01 lanes in `LANE_STATUS.md` were dispatched from relayed text, not a pack).

Operator instruction (verbatim): "CTO's must publish their campaign pack so its formalized and retained and can be audited and validated against. Nothing remains only in the scratch pad. That's the equivalent of a black hole. And it violates many org laws."

## EVIDENCE (rev1 citations verified 2026-11-30 at `23e69af7`; rev2 citations 2026-12-01 at `9d8be07b`. Between the two only `AGENTS.md` (append), `governance/cto-mode/MODE.yaml` (#1207), `tests/ops/autonomy/test_cto_reports_to_master.py`, `environment/program-execution/scripts/run_campaign.py` and brief folders changed; recheck MODE.yaml line numbers at bootstrap)

- Basis in existing law (no new law): `Quantum-L9/.github` `semantics/invariants.yaml` L9-PROV-001 (`:107-110`, provenance must resolve authoritative inputs), L9-COORD-001 (`:114-116`, a result is valid only against its declared coordinates), L9-UNKNOWN-001 (`:84-86`, unproven inputs stay explicit), L9-EVIDENCE-001 (`:68-70`) @ `d0d2927`; `ORG_INVARIANTS.yaml` L9-ORG-004 (`:564-565`, one canonical source) and L9-ORG-009 (`:827-828`, enforcement claims must be evidence-backed); `CANONICAL_LAW.md` §5 GitHub SSOT (`:162`) and §6.2.9 receipts bind to artifacts (`:1071`).
- Campaign state is local and unpublished today: `ops/autonomy/cto_campaign.py:11-14,61` (`.l9/cto-mode/`), `.gitignore:119`; `cto_campaign.py:742-801` registers lanes and pool entries with no spec path or commit; `ops/autonomy/projection_mode.py:447-475` `build_launch_spec` carries no spec reference.

## PROPOSED FIX (one bounded change)

New `ops/autonomy/campaign_pack.py`: `resolve(spec_path)` returns the spec's repository, path and the commit at which it is pushed (present on `origin`), or UNPUBLISHED. Then, at call sites owned by other lanes and edited here only after they merge: `cto_campaign lane add/dispatch` refuses a lane without a pack spec at a pushed commit (after G04a); `cto_mode.py launch-spec` for a builder or auditor embeds that spec path and commit in the prompt (after G03a); the G20 verdict record cites it and `verify` fails when it is absent (after G20); `cto_campaign close` fails while pack content is unpublished (after G04a); `MODE.yaml` and `lcto.md` state "nothing a decision or proof depends on may live only in a transcript, scratchpad or `.l9/` working file" (after G03b).

## WRITE PATHS

- `ops/autonomy/campaign_pack.py` (new)
- `tests/ops/autonomy/test_campaign_pack.py` (new)
- `ops/autonomy/cto_campaign.py` (call sites only, after G04a)
- `ops/autonomy/projection_mode.py` (launch-spec field only, after G03a)
- `ops/autonomy/audit_verdict.py` (spec field only, after G20)
- `governance/cto-mode/MODE.yaml and commands/lcto.md` (one sentence, after G03b)

## TESTS

- spec path not on origin ⇒ dispatch refused
- launch-spec output carries path@commit
- verdict without a spec reference ⇒ INVALID
- close with unpublished pack content ⇒ refused

## DECISION

none (narrows; law basis cited).

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
