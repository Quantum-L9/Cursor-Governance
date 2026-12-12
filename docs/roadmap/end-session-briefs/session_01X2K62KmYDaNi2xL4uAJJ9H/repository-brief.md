# Repository brief — sub-CTO CEG / EIE / Gate, Convergence Day 2026-12-10 (campaign conv1210)

CTO session: session_01X2K62KmYDaNi2xL4uAJJ9H · master: session_01X2K62Gh7V5LnmLoJUTdmBV

## Outcome (Done criteria met, with evidence)
- **CEG released.** v2.5.0 is an annotated tag (bc1896d5) on CEG main fe6a5d07. The GitHub Release was published 2026-12-10T19:53:53Z by l9-repo-template run 48632694520; the engine log reads "reproducible across 2 rounds". Assets: wheel sha256 6ef9f6d5…, sdist 1c8acbca…, SHA256SUMS, l9-release.json.
- **CEG is EIE-compatible.** The CEG 2.5.0 x EIE v3.0.0 qualification record is CEG #757 (merged 00427680).
- **Gate live seam qualified.** Run 48621328020 on Constellation.Gate main 95da0215: both the default and the two-writer jobs succeeded.

## Root causes found and fixed
- **CEG release test failure** (l9-repo-template run 48480391456). Exactly one test failed: `tests/contracts/test_domain_spec_schema_ledger_history.py::test_published_ledger_entries_are_unchanged`, because there was no `main` ref. This is an environment defect in l9-ci-core: release-runner.yml:193-202 checks out a detached HEAD, and `clean_clone --no-local` copies only refs/heads. CTO-CI fixed it at Core 5e0bc0fe, pinned by l9-repo-template#92 (699a0dd5). The CEG test stayed intact; evidence is in CEG #758.
- **Gate seam, two-writer** (run 48482185848). The Neo4j password came from `secrets.token_urlsafe(24)` and began with '-' one time in 64, so `neo4j-admin set-initial-password` read it as an option and the container exited. Fix: `token_hex(24)`, plus service logs on failure and a secret scan only of secrets that were produced. Gate #120 (d9420016). The cause was fixed, not the wait.
- **Gate_SDK gate-5 dep-audit** (#97/#98). Six cryptography suppressions expired 2026-12-01; main had already fixed this in #101. Each advisory was re-evaluated: installed 50.0.2 is at or above every fixed version, so all six were dropped and none renewed. Gate_SDK #103.

## Merged in this campaign
Constellation.Gate #120, #46, #115, #116, #119, #123 · Cognitive.Engine.Graphs #757, #758, #759, #760 · Gate_SDK #102, #98, #97, #80, #103 · Enrichment.Inference.Engine #588 · (master) l9-repo-template #92.

## Open / parked (resume conditions)
- **EIE #488** (head 36ab450a) and **#587** (eb7866f8): parked. H1=A (alert #2 stays open, no suppression) conflicts with the blocking Core CodeQL changed-line judge (`py/weak-sensitive-data-hashing`, app/core/auth.py:65). Resume when the operator amends H1 or rules on a per-finding Core accept. Not on the critical path.
- **CEG #736/#737/#738** (dependabot): "Analyze (central Core)" gets a 403 on private cryptoxdog/IB-Odoo_19. Needs the operator to add the Dependabot secret `L9_EXTERNAL_READ_TOKEN` (CNV-9, deferred), then re-run jobs 47862584382, 47863005677 and 47863047063.
- **CEG alert #1197** (`actions/unpinned-tag`, nightly.yml:142, `install-consumer-ci@v2`): the Core contract forbids pinning, and the Core waiver ledger cannot carry it (CTO-CI CIC17). It is now an operator dismissal item. Record: CEG #759.
- **Production evidence for CEG/EIE:** there is no deployed production surface. CEG has no deployments and its k8s-deploy has been red since 03-11; EIE has only `staging` (08-07). A deploy is operator-reserved.
- **Gate_SDK pins:** Gate, CEG and EIE all resolve v1.3.4 (census #123, #760, #588). The moving tag `v1` is policy D-7 and was left unchanged.
