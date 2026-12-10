# Lane RETIRE-SUPERSEDED — retire superseded workflows and scripts

Authority: Convergence Day §5 DONE, "The superseded workflow is removed"
(`docs/campaigns/convergence-qualification-activation/01-december-10-convergence-day.md:262-266`).
Architecture frozen, no new features. Superseded work is retired only when
preservation evidence exists.

Excluded: the legacy CTO-audit workflow (`auditor_mode.py`,
`governance/auditor-mode/`, `audit_verdict.py`, auditor launch path). The
operator suspended it on 2026-12-10, pending the successor scoped in PR #1848.

Base: `origin/main` @ `828ee72ea58914cfb30fdc2a9d23b61f1957b2da`.
Coding-agent projection: `l9.projection/coding-agent-execution@1`, bundle
`@acbd296b0714`, ADMITTED_AND_CURRENT at `Quantum-L9/.github@55eb7aad`.

## Discovery method

1. Tombstone scan over `ops/`, `tools/`, `.github/workflows/`, `ops/make/`:
   `git grep -lE "RETIRED|TOMBSTONE|DEPRECATED|superseded by"`, and a second
   scan for scripts that only print `RETIRED` and exit.
2. Repo-wide caller search for each candidate:
   `git grep -n -I <basename> -- . ':!WIP'`. This covers workflows, hooks,
   Makefile, `ops/make`, settings and generated manifests.
3. Org-wide caller search:
   `gh api -X GET search/code -f q="<basename> org:Quantum-L9"`, with
   text-match fragments read for every hit outside this repository.
4. Overlap check against open PRs #1681, #1850, #1854, #1855 and #1859 via
   `GET repos/Quantum-L9/Cursor-Governance/pulls/<n>/files`. None of them
   touches a deleted path.

## Candidate table

| path | superseded-by | supersession evidence | callers (search) | verdict |
|---|---|---|---|---|
| `ops/scripts/show_context.sh` | `python -m ops.memory.cli hydrate` (`ops/memory/cli.py`); CANONICAL_LAW §8.9 | Header `RETIRED 2026-08-28 — Suite-6 local session JSON display`; body is `echo RETIRED; exit 0` | 0. Repo: `filetree.md` (regenerable projection) and a docstring in `intelligence/context-memory/show_context_graphiti.py:1` (prose, no invocation). Org: 3 hits, all in this repo | **deleted** |
| `ops/scripts/session_init.sh` | `ops/hooks/session_start_bootstrap.sh` (AGENTS.md §2: SessionStart is the only activation path) | Header `RETIRED 2026-08-28 — Pre-Graphiti terminal session_init (unused by ops/hooks)`; body is `echo RETIRED; exit 0` | 0. Repo: `filetree.md` and three plan documents (prose). Org: `Cognitive.Engine.Graphs:memory-bank/{progress,tasks}.md` (notes) and `L9-Prompt-Generator:.cursor/rules/integrity-and-ops.mdc` (an `mdc:` link to that repo's own path). None invokes this file | **deleted** |
| `ops/scripts/process_context.sh` | Graphiti hydrate / sessionEnd archive | RETIRED 2026-08-28 header | Org: `script: "ops/scripts/process_context.sh"` in `setup-new-workspace.yaml` of emma_v1.0, Enrichment.Inference.Engine, l9-codegen and Constellation.Gate | held: cross-repo manifest reference (CTO-QUESTION) |
| `ops/scripts/export_chats.sh` | S3 closed-chat archive (CANONICAL_LAW "Closed-chat word archive (2026-08-13)") | RETIRED header | CANONICAL_LAW.md:348,634; `ops/scripts/verify-setup-alignment.sh:79` | held: named in protected-root law; live loop caller |
| `ops/scripts/install_export_job.sh` | same as above | RETIRED header | CANONICAL_LAW.md:338,352,634 | held: named in protected-root law |
| `ops/scripts/process_learnings.sh` | same as above | RETIRED header | `ops/scripts/operational-oversight.py:318`, `ops/scripts/verify-setup-alignment.sh:79` | held: live callers |
| `ops/hooks/session_end_repo_hygiene.sh` | `session_end_preserve.py` (rule 49 §8) | RETIRED no-op header | `tests/ops/scripts/test_session_end_dirt_close.py:317` asserts its content | held: hook with a live test contract |
| `ops/make/security.mk` `capability-broker-preflight`, `broker-serve` | none (broker never shipped) | recipes print "retired" and exit 2 | AGENTS.md:1033, `ops/secrets/README.md:209` | held: documented in protected root |

No `.github/workflows/` file has a documented successor. The only
"superseded" mentions there are `concurrency` comments.

## Preservation evidence per deletion

### `ops/scripts/show_context.sh`

- Last commit containing the file: `828ee72ea58914cfb30fdc2a9d23b61f1957b2da`
  (origin/main at the start of this lane). Last commit modifying it: `98319c26`.
  Recover with `git show 828ee72e:ops/scripts/show_context.sh`.
- Successor: `ops/memory/cli.py` `hydrate`, which is the on-demand resume path
  under CANONICAL_LAW §8.9 ("SessionStart is memory health-only").
- Successor coverage: `tests/ops/memory/test_cli.py`.
- Behaviour lost: none. The deleted file printed a RETIRED notice and exited 0.
- Tests removed: none. No test exercised it.

### `ops/scripts/session_init.sh`

- Last commit containing the file: `828ee72ea58914cfb30fdc2a9d23b61f1957b2da`.
  Last commit modifying it: `98319c26`.
  Recover with `git show 828ee72e:ops/scripts/session_init.sh`.
- Successor: `ops/hooks/session_start_bootstrap.sh`, the SessionStart activation
  path (AGENTS.md §2).
- Successor coverage: `tests/ops/hooks/test_session_start_memory_binding.py`.
- Behaviour lost: none. The deleted file printed a RETIRED notice and exited 0.
- Tests removed: none. No test exercised it.

## Generated inventories

`filetree.md` (tier `regenerable` in `ops/config/root-file-protection.json`)
still lists both paths. Its generator,
`skills/l9-update-agent-docs/scripts/doc_filetree.py`, was run. It rewrote
about 1,500 lines that have nothing to do with this lane: the projection was last
regenerated on 2026-12-03 (`98319c26`), and the generator's module-kind
vocabulary has changed since then. That rewrite was reverted, not committed.
No gate (Makefile, `ops/make`, workflows or `run_pr_gate.sh`) reads
`filetree.md` freshness. A full refresh belongs to the `l9-update-agent-docs`
owner. No other generated manifest names either deleted path.

## Exit criteria

- Every deleted file has supersession evidence, a zero-caller search result
  (repo and org) and its last-containing commit sha (above).
- Nothing was deleted from the excluded legacy-audit path, protected roots,
  verification hooks, Docker/infra, or files owned by open PRs.
- Every check on the PR is green.
