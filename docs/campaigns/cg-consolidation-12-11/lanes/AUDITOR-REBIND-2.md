# Lane AUDITOR-REBIND-2 — scope addition to AUDITOR-WORKS-PROOF, campaign cg-consolidation-12-11

Coordinator: CTO session `session_017xwbxvJ7QdzetnFhzKPGCJ` (master M-ASN-CG-140). Builder's copy of
the assignment; the original is in the CTO workspace. Parent lane:
`docs/campaigns/cg-consolidation-12-11/lanes/AUDITOR-WORKS-PROOF.md` (PR #2031).

## Foundation's map (master)

- `l9.projection/auditor-execution@2` is ADMITTED (Semantic Foundation v3.55.0, ADR-046,
  `.github` `projection_profiles.yaml:3606`), but `governance/auditor-mode/MODE.yaml` still bound `@1`.
- There is no `pr-audit` domain-consumer binding on `.github` main; the candidate is `.github#363`.
- Org policy has no auditor role (`org_policy_binding.py:54`, `ROLE_UNKNOWN`).

## Additions and result

| # | Item | Result |
|---|---|---|
| 1 | Apply the pre-staged `AUD-SUCC-BIND-PRESTAGE` rebind (MODE.yaml to `auditor-execution@2`) and its two pin patches | Applied `rebind.patch` (13 files, bundle regenerated through the producer, not by hand) and both test pin patches; the `@2` decision record is activated with `decided_at: 2026-12-11`. `auditor_mode.py on` against the real authority reports ACTIVE with no blockers and `auditor-execution@2` ADMITTED_AND_CURRENT. The two pin patches touch `test_auditor_mode.py` and `test_g28_contracts_conformance_v2_rebind.py`, which the prestage lane lists as auditor-authored; neither carries an `L9-Session-Role: auditor` trailer in this checkout's history, and the binding gate admitted the edit. If the master classifies them as auditor-owned, hold those two hunks. |
| 2 | Declare a skill version in `skills/l9-pr-audit/SKILL.md` | `metadata.version: "1.0.0"` (the convention the coding-agent skill and `domain_consumer_bindings.yaml` use). The number is a lane-local choice; the owner may raise it. |
| 3 | `evidence/pr_audit_equivalence.json` | NOT DONE. Foundation's tool (`.github#363`, `binding_equivalence.py`) writes that file inside `.github`; running it needed a checkout of the unmerged PR head, and the host classifier denied that action. The file already exists in `.github#363` at `docs/candidates/specialist-bindings/evidence/`. Reported to the CTO instead of worked around. |
| 4 | Proofs (a)-(d) against `@2` | See PR #2031 and its findings file; (a)-(c) are rerun on the merged tree. |

## Landed with the repo-wide compiler repin (AUDITOR-REBIND-REPIN, 2026-12-13, CG-4)

The single-compiler invariant (`ops/scripts/semantic_compiler_pin.py consumer_pin()`) is kept by moving
**every** bundle to compiler `5226b027546ae3b4693d594421e7fb53ed506583` (0.20.0, compiler #176). It is
the earliest compatible qualified revision: the operator directive asks for the earliest, and the
Semantic Compiler agent confirmed it works for auditor-execution@2.

- All 16 bundles are re-produced by `tools/authority/produce_projection_bundle.py`, each at its own
  locked authority revision. auditor-execution@2 is produced at its admission revision `88f6f96c`
  (ADR-046). `--check` reports every bundle current.
- Semantic payloads are byte-identical to the `eeac5d28` output. Only the embedded producer version and
  the digests derived from it move.
- This patch's per-profile compiler override (`SUCCESSORS`) is therefore unnecessary. g28 pins the one
  compiler, and lists auditor-execution@2 under `REPINNED` with its own admission record.
- `tests/ops/scripts/test_semantic_compiler_pin.py` (the red check that held this PR) passes, along with
  the auditor, g28, extract and producer tests (146 passed).
