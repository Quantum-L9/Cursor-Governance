Brief-Kind: docs

# Lane MEM-DOCS-NARROW — narrow the Convergence-Day memory activation docs to remaining steps

Campaign: mem-conv-12-10 (Convergence Day 2026-12-10, sub-CTO MEMORY session_01X2K62JGXC5EbPGMKJzDqH8).
Repository: Quantum-L9/Cursor-Governance (write: the two docs below only). Master directive item 5.

Operator mandate (binding): ARCHITECTURE FROZEN. NO NEW FEATURES. NO PEC. Documentation only.
ACTIVE AUTONOMY DIRECTIVE (L9-AUTONOMY-001..003) applies.

## SPEC

Lane spec file the PR carries: `docs/campaigns/mem-conv-12-10/lanes/MEM-DOCS-NARROW.md` (this brief verbatim plus
`Brief-SHA256: <hex>`).

Targets (both merged on CG main via #1848):
- `docs/campaigns/12-10-26/cto-protocol/03-memory-activation-graphiti-shared-intelligence-layer.md`
- `docs/campaigns/12-10-26/cto-protocol/04-memory-activation-common-agent-runtime.md`

For each doc, insert directly under its title a section `## Status at 2026-12-10 (campaign mem-conv-12-10)` with
two tables — DONE (item, evidence link/run id/commit) and REMAINING (step, owner, blocker) — and a one-line note
that the body below is the original briefing kept for provenance. Do not delete or rewrite the body; where a body
claim is now wrong, add an inline `> **Correction (2026-12-10):** …` blockquote directly under that heading.

Facts to record (verify each yourself over `gh api` / `curl` before writing it; anything you cannot verify is
written as UNVERIFIED, never asserted):
- DONE: v3.4.7 tag v3.4.7 → f7e3df4fdf0b1b02b550d07cfec3fa0eac9b0347; admission receipt l9-graphiti-memory#316;
  PyPI publish run 48491482546; GitHub Release v3.4.7 created by release.yml run 48609663167 on 2026-12-10
  (04 §1 claimed it existed earlier with two assets — those were the tag's source archives: correction);
  release-container run 48609983398; production deploy l9-deploy run 48622463207 (deploy record
  source_commit_sha f7e3df4); `https://memory.quantumaipartners.com/readyz` package_version 3.4.7, store postgres
  healthy, graph healthy; l9-graphiti-memory#317 (corpus projection to authority 55eb7aa) and #315
  (release-runner onboarding, with 3.4.7 CHANGELOG) merged.
- IN FLIGHT: Cursor-Governance pin 3.4.5 → 3.4.7 (lane MEM-REBIND-347; cite its PR number if open when you write).
- REMAINING, in Convergence-Day order: (a) effective grants 62 read / 60 write — UNKNOWN until an authenticated
  memory.health/capabilities read through the L9-Memory connector (operator item CNV-6); (b) hook qualification
  canaries S5/S7/P5/P6 (lane MEM-HOOK-CANARY, after the rebind), Cursor SessionEnd canary GAP (no Cursor surface),
  operator records S8/P7; (c) activate qualified surfaces one at a time (needs (b) + operator records);
  (d) retrieval reaches cognition and (e) one cross-agent handoff by record id — both need the L9-Memory
  connector (CNV-6) in a freshly launched session; (f) MEM-GQ1 phase 2 (C1 `l9_graph_reader`, operator).
- Section 8 of doc 03 ("Four important blockers") and §12 of doc 04: annotate each blocker as resolved (with
  evidence) or still open (with owner).

Acceptance criteria:
- Both docs carry the Status section at the top; DONE rows each cite a verifiable run id, commit or PR.
- No body text deleted; corrections are additive blockquotes.
- No file outside WRITE PATHS changes; the docs gate of `make pr` passes.

## WRITE PATHS

- `docs/campaigns/12-10-26/cto-protocol/03-memory-activation-graphiti-shared-intelligence-layer.md`
- `docs/campaigns/12-10-26/cto-protocol/04-memory-activation-common-agent-runtime.md`
- `docs/campaigns/mem-conv-12-10/lanes/MEM-DOCS-NARROW.md`

## PUBLISH

Scoped commits, `l4_local.py begin --contract-id MEM-DOCS-NARROW`, `authorize-release`, then as a separate call
`PR_REMEDIATE=0 make pr`. Subscribe, drive green, report `CTO-STATUS: ready-to-merge
Quantum-L9/Cursor-Governance#<n> <head>` and `CTO-STATUS: idle`. Never merge.

Brief-SHA256: 76d7d1161995421cf7857bf47f87062dc81fd6bc95a9f9c20d876668e3e4ec1e

## Builder decisions (recorded per DECISIONS)

- The brief arrived with `<` and `>` HTML-escaped by the message transport (`&lt;hex&gt;`). It is stored above
  with them decoded; the digest is over exactly the bytes above the `Brief-SHA256` line, excluding the blank line
  that separates them.
- Each blocker in doc 03 §8 and each row of doc 04 §12 is annotated with an additive
  `> **Status (2026-12-10):** …` blockquote directly under it; `Correction` is used only where a body claim is now
  wrong.
- Owners in the REMAINING tables are the ones the brief names. Where the brief names none, the cell says
  "not assigned in mem-conv-12-10" rather than guessing one.
