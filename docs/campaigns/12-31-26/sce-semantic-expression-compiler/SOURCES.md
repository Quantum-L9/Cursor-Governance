# Immutable source coordinates

## Primary witnesses

- Engagement-Bot: https://github.com/Quantum-L9/l9-wip/pull/86 — head `815bc75ec119c06de7112189e48bb51580505017`, branch claude/engagement-bot, base nodes. Folder `Engagement-Bot/`: FINDINGS.md, baseline/, evidence/, authoring/, spec/core, spec/service. https://github.com/Quantum-L9/l9-wip/blob/815bc75ec119c06de7112189e48bb51580505017/Engagement-Bot/FINDINGS.md
- Engagement-Bot, recursive run (added 2026-12-31): https://github.com/Quantum-L9/l9-wip/pull/87 — head `bf2ea50119992dc3e096facd34c539b005f35b9e`, branch claude/engagement-bot-recursive, stacked on #86. Folder `Engagement-Bot/recursion/`: README.md (RC-1 to RC-10, every stage, how to run it again), CONSUMED.yaml, stage-reads.txt, recurse.sh, outputs and reports for core, service-attempt-5 and service-revised, conformance/, factory/, runtime/, MANIFEST.sha256.
- Communication: https://github.com/Quantum-L9/l9-wip/pull/85 — head `7e62e945a96b2e9285a0103823690db1dbf921ec`, branch claude/l9-communication-compiled, base nodes. Folder `l9-communication-next/`: GAPS.yaml, REPORT.md, PROVENANCE.yaml, README.md, compiled/canonical, compiled/first-attempt, compiled/diagnostic, evidence, spec, authoring. Original donor l9-wip@14b5e3e1958474a610c04f672971bb42361e5cb1, l9-communication/. https://github.com/Quantum-L9/l9-wip/blob/7e62e945a96b2e9285a0103823690db1dbf921ec/l9-communication-next/GAPS.yaml
- Advertising-Bot: https://github.com/Quantum-L9/l9-wip/pull/83 — head `11dcff382eb6c211e8d61fdcad25e380f0e91243`, Advertising-Bot/ (README.md, MANUAL-IMPLEMENTATION.md, CORE-ADMISSION.md, evidence, authoring, spec, compiled). Core admission source `49572b37326a1aabb4960a5f5b5d15b63b6149e0` reported in CORE-ADMISSION.md. No authorization implied.

## Owner repositories

- https://github.com/Quantum-L9/Cursor-Governance — skills/l9-architecture-expression; witness skill v1.3.2 at a50e0c2188924ebf2ea5606ab1270d0d04125bfd as Communication provenance reports.
- https://github.com/Quantum-L9/l9-semantic-compiler-engine — main snapshot 4828e6a307461c0b23925d9ff2f46641c803f177 (post-0.26.0). Existing docs/campaigns/SCE-FULL-PRODUCT-REALIZATION-01/blockers.yaml and MANUAL-IMPLEMENTATION.md. Compiler release PR https://github.com/Quantum-L9/l9-semantic-compiler-engine/pull/276 (recheck status at launch).
- https://github.com/Quantum-L9/.github — Foundation v3.67.1 at d00784301547a2e3fd97ff2fbb36b22093d7deff (historical compiler pin); v3.68.2 at 5d390a219ad8abec7e9824e110fc28b5094cc183 reported newer and refused on the pinned compiler. Resolve current authority live.
- https://github.com/Quantum-L9/l9-conformance — exact historical versions/revisions in each witness report. Recheck current version and profiles. On 2026-12-31: release 0.5.1 at `cf8472faeee6a5782b4c23921f2fba2772d951bd`, main at `6b7bd9680024998123077c9cd5d072b33b6ac74e`; both give the same results on both products.
- https://github.com/Quantum-L9/l9-repo-template — the factory, owner of RC-1 and RC-3; run at `ab89645536088c61d1c3692de8c5f939944c3ded`, which pins compiler 0.26.0 (`e50edfc1b969414712d7f525087c4287711cd25b`).

Checked on 2026-12-31: compiler main and Foundation main are still the revisions above, #276 is still a held draft, #83 is merged, #85, #86 and #87 are open.

In this public copy only the compiler's two reports are bundled; the witnesses' reports are pinned in [sources/README.md](sources/README.md). They are not a substitute for reading the full original evidence paths and current upstream sources. The original WIP branches are intentionally left unchanged; this handoff does not start any work.

## Existing recursive composition architecture

All following paths were inspected at compiler snapshot `4828e6a307461c0b23925d9ff2f46641c803f177`; recheck current owner revision at launch.

- [ADR 0023 — compiled packages as inputs](https://github.com/Quantum-L9/l9-semantic-compiler-engine/blob/4828e6a307461c0b23925d9ff2f46641c803f177/docs/adr/0023-compiled-packages-as-inputs.md).
- [ADR 0025 — closure v3, consumed packages and admitted authority](https://github.com/Quantum-L9/l9-semantic-compiler-engine/blob/4828e6a307461c0b23925d9ff2f46641c803f177/docs/adr/0025-closure-v3-consumed-packages-and-admitted-authority.md).
- [ADR 0031 — generated outbound adapters](https://github.com/Quantum-L9/l9-semantic-compiler-engine/blob/4828e6a307461c0b23925d9ff2f46641c803f177/docs/adr/0031-generated-outbound-adapters.md).
- `src/l9_semantic_compiler/product/consumed_packages.py`, `src/l9_semantic_compiler/product/compiler.py`.
- `tests/test_consumed_packages.py`, `tests/test_composed_closure.py`, `tests/test_composed_service.py`, `tests/test_adapter_composition.py`, `tests/synthetic_composed_product.py`, `docs/PRODUCT-REHEARSAL-GUIDE.md`.
- Advertising-Bot #83, `Advertising-Bot/README.md`, `CORE-ADMISSION.md`, `MANUAL-IMPLEMENTATION.md` at witness pin above; prior two-layer composition, not proof of arbitrary depth.
