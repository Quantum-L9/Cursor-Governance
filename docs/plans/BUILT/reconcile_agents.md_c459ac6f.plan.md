---
name: Reconcile AGENTS.md
overview: Rewrite AGENTS.md into one thin operating brief that points at the owners
  already refreshed. The recursive-alignment audit of this plan removed the second
  constitution, the unsafe layer lines, and the install-order sentence that disagrees
  with the current config.
todos:
- id: rewrite-agents
  content: Replace AGENTS.md with the thin brief. Keep existing layer-comment lines,
    skill names, intelligence phrases, and the formatter block. Do not restate invariants,
    install order, or new layer lines.
  status: completed
- id: fix-runtime-test
  content: Point test_agents_md_records_the_owners at the living Testing section without
    weakening the Makefile and script assertions, then run the named checks.
  status: completed
isProject: false
built: true
status: built
---

# Reconcile AGENTS.md

Kernel: [Recursive Alignment.md](.cursor-commands/kernels/Recursive Alignment.md) `recursive_architecture_alignment_auditor` 1.0, audit-only against this plan. Implementation of [AGENTS.md](AGENTS.md) stays unauthorized until you accept this revision.

## Alignment record

- **Target.** This plan, `/Users/ib-mac/.cursor/plans/reconcile_agents.md_c459ac6f.plan.md`. The implementation target it authorizes is [AGENTS.md](AGENTS.md) plus the one test lookup in [tests/test_runtime_test_ownership.py](tests/test_runtime_test_ownership.py).
- **Status.** Audit succeeded. Readiness of the rewrite is NotReady until the file exists and the checks below have been run. Convergence of the plan audit is Converged. No pytest was run; do not treat this record as a test result.
- **Authority, in order.** Your instruction to remove superseded lines and freeze the file. [INVARIANTS.md](INVARIANTS.md) owns invariant text. [ops/config/root-file-protection.json](ops/config/root-file-protection.json) owns the `additive_only` rule. [ARCHITECTURE.md](ARCHITECTURE.md) owns module roles. [filetree.md](filetree.md) owns the tree. [config/odoo_module_order.yaml](config/odoo_module_order.yaml) owns install order. [ci/core-toolchain-lock.json](ci/core-toolchain-lock.json) owns tool pins. [skills/PLASTICOS_SKILLS_MANIFEST.yaml](skills/PLASTICOS_SKILLS_MANIFEST.yaml) owns skill descriptions. Git history owns the correction diary after it leaves the file.
- **Adapters.** PlasticOS invariants: Applied, by citation only. Root-file protection: Applied, rule unchanged. Recursive Alignment: Applied to this plan. L9 formatter block: Applied, copy through, do not edit.

### Findings folded into the instructions below

- **RA-01, High, Confirmed.** The first draft restated `POS-INV-01` through `POS-INV-21` inside AGENTS.md. That is a second constitution and will drift from [INVARIANTS.md](INVARIANTS.md). The brief points at the file and names `BAN001`. It does not paraphrase the invariants.
- **RA-02, High, Confirmed.** `plasticos_crm_sync` is in `HANDWRITTEN_MODULES` and its README has no `layer` key. A new `` `plasticos_crm_sync/ # Layer `` line makes [tests/test_module_readme_index.py](tests/test_module_readme_index.py) fail. The same risk applies to any new `plasticos_*/ # Layer N:` line. Keep the existing layer-comment lines unchanged. Do not add any.
- **RA-03, High, Confirmed.** The workspace [config/odoo_module_order.yaml](config/odoo_module_order.yaml) lists `plasticos_partner_import` after `plasticos_security_base` and `plasticos_crm_bridge`. The earlier plan repeated the opposite order from commit `e44858f4`. AGENTS.md must not restate an install sequence. Point at the yaml.
- **RA-04, Medium, Confirmed.** A freeze sentence inside AGENTS.md would compete with `root-file-protection.json`. Do not write one. The protection rule stays `additive_only`. The commit that lands the rewrite carries `ALLOW-ROOT-DELETION: AGENTS.md — one-time reconciliation of the correction diary into the living brief`. Git history keeps the diary.
- **RA-05, Medium, Confirmed.** `test_agents_md_records_the_owners` is a text lock on the diary tail. Retarget that one lookup. Leave the Makefile and `scripts/pr_check_run.sh` assertions in the same test module alone. The string match does not prove runtime behavior; those other tests do.

### Unknown, and left unknown

[ARCHITECTURE.md](ARCHITECTURE.md) still says `plasticos_partner_import` is listed before `plasticos_security_base`. The current yaml does not. This plan does not edit ARCHITECTURE.md. The brief must not copy that sentence.

### Skipped kernel passes

Security, reliability, and schema passes are NotApplicable beyond these constraints: do not spell the BAN001 sequence, do not write secrets or SSH endpoints, and do not add `falling back to local`.

## Rewrite

Replace [AGENTS.md](AGENTS.md) in place. Absorb the uncommitted 2026-11-25 material-profile note into the import commands. Delete the stale body and the correction diary. Do not edit `INVARIANTS.md`, `ARCHITECTURE.md`, `filetree.md`, `config/`, requirements files, the Makefile, `CLAUDE.md`, or module READMEs.

The brief stays an operating pointer, well under the current 1,080 lines.

- **Read first.** [INVARIANTS.md](INVARIANTS.md) is the constitution (`POS-INV-01` through `POS-INV-21`, and `BAN001`). Apply that file. Do not follow a layer diagram, an integer-foreign-key workaround, a local matcher fallback, or a universal `noupdate` rule from older text. BRS chapters and `SUPERSESSION.md` are not required reading. On any line that is not itself a prohibition, do not write `5 layers`, `Layer Isolation`, `Integer not Many2one`, `18 invariants`, `architectural draft`, `wrap all reference data in noupdate`, `make update-all`, or `read` plus a BRS or `SUPERSESSION.md` path. Those phrases fail [tests/test_agent_rule_alignment.py](tests/test_agent_rule_alignment.py).
- **Owners.** Module roles and Dashboards placement: [ARCHITECTURE.md](ARCHITECTURE.md). Tree: [filetree.md](filetree.md). Install order: [config/odoo_module_order.yaml](config/odoo_module_order.yaml), with no sequence copied into this file. Indexes: `docs/reports/repo-index/`, regenerated by `python3 scripts/repo_generators/export_repo_indexes.py`.
- **Commands.** `ruff`, `pre-commit`, and `make pr` as the only publication into `Staging`. `make pr-check` is the local gate. GitHub `ci.yml` is the merge verdict. The PR Python lane is pr-fast. Unfiltered `pytest tests/` is the nightly Staging workflow. `make test` is the local full Odoo-free suite. Runtime tests run in the `make pr-check` smoke stage, or as `make runtime-test m=<modules>` when `l9-pr-integration-testing` or `plasticos-pr-integration` is invoked. Do not run `make test-module` or `make test-odoo` ad hoc. Docker is `docker-compose.yml`: PostgreSQL 16 on `odoo_pgdata16` and Odoo. `make import-erp` and `make import-erp-material-profiles` write the Odoo.sh production database over SSH unless `TEST_ENV_VERIFIED_CLONE` names that database. `DRY` and `LIMIT` are clone-only; the production path refuses both before the permit. Material profiles are derived from worksheet SQL (`BuySell`, `WKSDetail`, `Address`). A blank Alternate classifies from `GradeDescription`. `make import-vanillasoft` writes production only and is not rehearsed. Do not copy the campaign decision list.
- **Tooling.** `requirements-dev.txt` is the local venv only. Workflows pin tools from [ci/core-toolchain-lock.json](ci/core-toolchain-lock.json) and do not read that file. `requirements-ci.txt` stays retired. `pr-repair` stays a local pin. No `[project]` table and no `uv.lock`.
- **Project structure.** Keep every existing `plasticos_*/ # Layer N:` line unchanged. [tests/test_module_readme_index.py](tests/test_module_readme_index.py) parses them. Add no new layer line. `plasticos_website` and `plasticos_dev_tools` stay non-installable. `plasticos_semantic_kernel` stays off the default install path, as the yaml `excluded_modules` list already says.
- **Boundaries.** One Always / Ask / Never list: version bump on PlasticOS runtime changes, no `pipeline_v2.py`, local matcher and enrichment engines are not architectural intelligence authority (`ADR-003-single`), material profiles belong to the site (ADR-132), and the commercial pursuit owner is the native `crm.lead` opportunity. The intelligence sentence must contain `ADR-003-single` and `architectural intelligence authority`, and must not contain `remove local matcher fallback in Phase 1`.
- **Skills.** Name every `skills/plasticos-*` directory so [scripts/check_plasticos_skills_registry.py](scripts/check_plasticos_skills_registry.py) passes. Descriptions stay in the manifest. Do not relist retired L9 packs.
- **Formatter block.** Copy the existing `<!-- BEGIN L9 FORMATTER OWNERSHIP -->` … `END` block through unchanged.

## Test lookup

In [tests/test_runtime_test_ownership.py](tests/test_runtime_test_ownership.py), `test_agents_md_records_the_owners` must read the living Testing section instead of the tail after `2026-11-06 correction`. It still requires `make runtime-test`, `l9-pr-integration-testing`, and `smoke stage`. Do not change the other tests in that module.

After the rewrite, run:

```bash
python3 scripts/check_plasticos_skills_registry.py
python3 -m pytest tests/test_runtime_test_ownership.py tests/test_agent_rule_alignment.py tests/test_module_readme_index.py tests/contracts/test_external_intelligence_authority.py -q
```

Those commands are the closing evidence. They have not been run.

## Build evidence (auto)

- detected_at: `2026-11-25T17:14:05Z`
- conversation_id: `bfde0371-9f68-4fdd-8a3e-b878a79cf3a1`
- generation_id: `48403184-924c-42cd-874a-bba3deb2a8a6`
- transcript: `/Users/ib-mac/.cursor/projects/Users-ib-mac-IB-Odoo-19-LOCAL-IB-Odoo-19/agent-transcripts/bfde0371-9f68-4fdd-8a3e-b878a79cf3a1/bfde0371-9f68-4fdd-8a3e-b878a79cf3a1.jsonl`
- todos at build time:
- `rewrite-agents`: completed
- `fix-runtime-test`: completed

