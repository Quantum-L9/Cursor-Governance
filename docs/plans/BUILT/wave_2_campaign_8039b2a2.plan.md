---
name: Wave 2 campaign
overview: Admit a Meta Injector-only Wave 2 campaign (pipeline extractor and checkout-repository
  assertions) the same way Wave 1 was admitted, with the executor instructed to write
  the code and leave checks to Program Execution, then publish a stacked PR with remediation
  off.
todos:
- id: emit-plan
  content: Write the Wave 2 PLAN_DOCUMENT, validate it, project the .plan.md, and
    admit CAMPAIGN_SOURCE.yaml
  status: completed
- id: stamp-kernel
  content: Stamp the kernel receipt and hand back the make campaign line plus the
    stacked make pr finish line
  status: completed
isProject: false
built: true
status: built
---

# Wave 2 producer campaign

After you confirm, emit and admit the campaign. Do not run `make campaign` and do not run `make pr`.

## What gets written

Same renderer path as Wave 1:

- PLAN_DOCUMENT at [`.l9/plans/mi-wave2-producer-consumer/PLAN_DOCUMENT.json`](.l9/plans/mi-wave2-producer-consumer/PLAN_DOCUMENT.json)
- Projection via `render_plan_pe_autonomy.py`
- `render_campaign_source.py` must print `ADMITTED` and stamp the plan with `campaign_source`, `campaign_source_sha256`, and `campaign_blueprint`
- Kernel receipt must PASS
- Target `Quantum-L9/l9-meta-injector`, source `repository_origin_main` only as the recorded identity. The work branch parents the Wave 1 head, not `main`.

## Scope

Producer slices only. S07 stays in Constellation Topology.

- **T1 / S05 / D-01.** New extractor for `.l9/pipeline.yaml` in [`src/extractors/`](src/extractors/), registered from [`src/extractors/index.ts`](src/extractors/index.ts). Predicates, each with an exact line: `pipeline.stage`, `pipeline.stage.depends_on`, `pipeline.stage.target_repository`, `pipeline.stage.requires_packet_type`, `pipeline.stage.output_packet_type`. `depends_on` stays stage-to-stage. Unknown YAML is a diagnostic. A fixture shaped like Topology's file must yield `compile-repository-model`, `compile-topology`, `Quantum-L9/l9-meta-injector`, `Quantum-L9/l9-constellation-topology`, `l9.repository-model`, and the stage dependency. This repo has no `.l9/pipeline.yaml`; the test fixture carries that shape. ADR-098. Profile moves one step past Wave 1's final version.
- **T2 / S06 / D-02**, after T1. Extend [`src/extractors/workflows.ts`](src/extractors/workflows.ts) (`workflow-structure/v1`, currently ignores `with.repository`). Emit `workflow.checkout.repository` only for an `actions/checkout` step whose `with.repository` is a literal. Record workflow path, job/step, repository coordinate, line, and literal ref. Expression values stay unresolved. A checkout is not a service or packet dependency. Existing `uses`, `needs`, and reusable-workflow behavior stays. Local proof is [`.github/workflows/topology-conformance.yml`](.github/workflows/topology-conformance.yml) line 50 (`Quantum-L9/l9-constellation-topology`). A second fixture matches Topology `compile.yml` (`Quantum-L9/l9-meta-injector`). ADR-099. One more profile bump.

Goldens, `dist/` for the touched modules, changelog, decision log, and decisions index move with the code. Frozen packets under [`docs/evidence/11-20-26/`](docs/evidence/11-20-26/) stay byte-for-byte. The dirty llm files stay out.

## Executor instruction, written into both tasks

Write the code and the tests. Do not run lint, Vitest, Biome, or `npm run validate`. Do not re-read the recovery charter. Do not write a ledger or a self-review. Program Execution runs the declared commands (`npm ci`, `npm run build`, Biome `ci`, `npm run lint`, `npm run validate`, plus `git diff --exit-code` on the frozen evidence and the llm paths). Those commands exist so admission succeeds. They are not a second ritual for the model.

## Stacked PR

GitHub right now: Wave 1 has no open PR. The only open PR is [#162](https://github.com/Quantum-L9/l9-meta-injector/pull/162) (`chore/governance-sync`). That is not the parent. `PR_STACK=auto` fails closed when two chains are open.

Finish line, once, after the campaign's local commits, from the governance checkout:

`PR_BASE=origin/<wave-1-head> PR_REMEDIATE=0 make pr`

`<wave-1-head>` is the branch that contains ADR-096 / `artifact.declared_status`. Then stop. No remediation loop, no second push, no merge. If that branch does not exist yet, stop and name that fact. Do not parent `main` and do not parent #162.

## Build evidence (auto)

- detected_at: `2026-11-22T00:22:39Z`
- conversation_id: `3bb7ae65-9e27-4ae9-89ec-b95697e0f40d`
- generation_id: `71e3a859-f7c6-4b40-964e-6081b55828a3`
- transcript: `/Users/ib-mac/.cursor/projects/Users-ib-mac-Dropbox-Repo-Dropbox-IB-l9-meta-injector-1/agent-transcripts/3bb7ae65-9e27-4ae9-89ec-b95697e0f40d/3bb7ae65-9e27-4ae9-89ec-b95697e0f40d.jsonl`
- todos at build time:
- `emit-plan`: completed
- `stamp-kernel`: completed

