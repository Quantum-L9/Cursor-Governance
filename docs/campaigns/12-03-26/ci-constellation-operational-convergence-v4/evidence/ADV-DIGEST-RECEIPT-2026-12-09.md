# ADV-DIGEST receipt — 2026-12-09

Status: **live digest produced on nightly-sink run `48023458856`, admitted by CTO ruling.** T04: **NOT_RUN**
(D23) until a different agent regenerates the same digest hash.

Advisory only (D06/D26): this receipt gates nothing, opens nothing in any consumer repository, claims no
prevention effectiveness or corpus support, and adds no rule ids. A `candidate shared upstream cause` stays a
candidate until Meta/TOP read-only intelligence (NF22) or Intelligence evidence confirms it.

## Coordinates

- Lane spec: [`lanes/ADV-DIGEST.md`](../lanes/ADV-DIGEST.md). Decisions D06, D19, D22, D23 and D26 are in [`DECISIONS.md`](../DECISIONS.md).
- Cursor-Governance base: `origin/main` @ `d999f5b53d259a909c43fe5a080c85a5e8ec3fa0`, branch `agent/claude-code/ADV-DIGEST`.
- Core read at `main` @ `39b03ba` (brief base `e59d14cb153bb84a08267ff907baf1a95772092d` is in its history).
  SDK read at `main` @ `342f80b547eb`.
- Coding-agent mode: ACTIVE, `l9.projection/coding-agent-execution@1` ADMITTED_AND_CURRENT (bundle `acbd296b0714`).
- Core REST access: attached with `add_repo` push on the CTO's 2026-12-09 answer, used for GETs only.
  No write was made in Core or in any consumer repository.
- Canary set (`l9-ci-core:.l9/promotion-canary.json`): Cursor-Governance, Cognitive.Engine.Graphs,
  Enrichment.Inference.Engine, l9-ci-sdk, l9-ci-core. `Quantum-L9/.github` is `nightly: false` and excluded.
- Canonical id: `l9_ci.identity.resolve_rule_identity` (`l9-ci-sdk:l9_ci/identity/resolver.py:85`) never
  synthesizes an id. Each bundle finding carries the resolver's output (`canonical_rule_id` plus
  `attributes.identity_resolution_status`). In run `48023458856` there are 88 `trusted_metadata` findings,
  5 `explicit_mapping` findings and 0 `unresolved`. A null id is refused.

## Run selection

`gh api "repos/Quantum-L9/l9-ci-core/actions/workflows/nightly-sink.yml/runs?per_page=20"` exited 0.

- Every scheduled run from `45045102416` (2026-11-22) to `48023458856` (2026-12-08) has `conclusion: failure`.
- The newest `success` is `44932737998` (2026-11-21, `workflow_dispatch`). It is 18 days old, outside the
  14-day retention.

`48023458856` is the newest completed run (2026-12-08T08:50:43Z, attempt 1, Core head `a4f5df5e`).
`gh api ".../actions/runs/48023458856/jobs?per_page=100"` exited 0. Its jobs:

| Job | Conclusion | Failing step |
|---|---|---|
| Plan the nightly sink | success | |
| Enrichment.Inference.Engine | success | |
| Cursor-Governance | failure | Update the nightly findings issue and apply the ratchet |
| Cognitive.Engine.Graphs | failure | Update the nightly findings issue and apply the ratchet |
| l9-ci-sdk | failure | Upload SARIF to code scanning |
| l9-ci-core | failure | Upload SARIF to code scanning |

Every failing step runs after the bundle and `validate-bundle` steps. All 20 artifacts are `expired: false`.
The lane spec cites failed run `47301120016` as the first consumer signal. Whether a run with a `failure`
conclusion and successful bundle steps satisfies "latest successful" was decided by the CTO (see Run admission).

Main heads at run time come from the plan job log
(`gh api --allow-escape-sequences repos/Quantum-L9/l9-ci-core/actions/jobs/147330079783/logs`, exit 0, lines 124–128):

| Repository | main head at run |
|---|---|
| Cursor-Governance | `62f67c7996ddf3a5d0fb2e86a6c72845c53307a3` |
| Cognitive.Engine.Graphs | `d5493ec9ae6acf6c48d861595fc43a7add952a38` |
| Enrichment.Inference.Engine | `d7f7b810c35a3fd0fce73b0464a428d6960fca6b` |
| l9-ci-sdk | `342f80b547eb228b394cb70464d34ac0897ec2bc` |
| l9-ci-core | `a4f5df5e8864beecd6df55b23c6a9164a643a757` |

## Run admission (CTO master ruling, 2026-12-09)

The lane's "latest successful" criterion is **waived for this run only**, by CTO answer from session
`session_013kCcgKNmScTeBK6B9T9fpE`:

- Run id: `48023458856`.
- Run attempt: `1`.
- Head SHA: `a4f5df5e8864beecd6df55b23c6a9164a643a757`, from `gh api repos/Quantum-L9/l9-ci-core/actions/runs/48023458856`, exit 0.
- Event: `schedule`, 2026-12-08.
- Conclusion: **`failure`**.

Per-repository bundle artifacts in this run. `finding-bundle.raw*.json` files are excluded.

| Repository | Artifact (id) | `finding-bundle.json` present | `schema == l9.finding-bundle/v1` | revision == main head at run |
|---|---|---|---|---|
| Cursor-Governance | `l9-semgrep-nightly-quantum-l9-cursor-governance-48023458856-1` (16151295888) | yes | pass | yes |
| Cursor-Governance | `l9-instance-bundles-nightly-quantum-l9-cursor-governance-1` (16149733766) | yes: `consumer-…`, `typescript/` | pass, pass | yes, yes |
| Cognitive.Engine.Graphs | `l9-semgrep-nightly-quantum-l9-cognitive-engine-graphs-48023458856-1` (16151056204) | yes | pass | yes |
| Cognitive.Engine.Graphs | `l9-instance-bundles-nightly-quantum-l9-cognitive-engine-graphs-1` (16150038003) | yes: `consumer-…` | pass | yes |
| Enrichment.Inference.Engine | `l9-semgrep-nightly-quantum-l9-enrichment-inference-engine-48023458856-1` (16151501743) | yes | pass | yes |
| Enrichment.Inference.Engine | `l9-instance-bundles-nightly-quantum-l9-enrichment-inference-engine-1` (16151455974) | yes: `consumer-…` | pass | yes |
| l9-ci-sdk | `l9-semgrep-nightly-quantum-l9-l9-ci-sdk-48023458856-1` (16151606516) | yes | pass | yes |
| l9-ci-sdk | `l9-instance-bundles-nightly-quantum-l9-l9-ci-sdk-1` (16150283127) | **no**: `aggregate.json`, `inventory.json`, `plan.json`, `results/semgrep-python.json` only | UNKNOWN (no bundle) | UNKNOWN |
| l9-ci-core | `l9-semgrep-nightly-quantum-l9-l9-ci-core-48023458856-1` (16151216216) | yes | pass | yes |
| l9-ci-core | `l9-instance-bundles-nightly-quantum-l9-l9-ci-core-1` (16150158536) | **no**: same four files | UNKNOWN (no bundle) | UNKNOWN |

Result: 9 bundles present, 9 pass, 0 refused. The two instance-bundle artifacts without a bundle are UNKNOWN;
they are named here, not omitted.

## Regeneration (T04), exact commands, all run 2026-12-09 with exit 0

1. `gh api "repos/Quantum-L9/l9-ci-core/actions/runs/48023458856/artifacts?per_page=100"` lists the artifacts.
2. For each artifact id `16151606516 16151501743 16151295888 16151216216 16151056204 16151455974 16150283127 16150158536 16150038003 16149733766`:
   `gh api repos/Quantum-L9/l9-ci-core/actions/artifacts/<id>/zip > a<id>.zip`, then extract into `a<id>/`.
   `16150283127` (l9-ci-sdk) and `16150158536` (l9-ci-core) are instance-bundle artifacts that contain no
   `finding-bundle.json`, only `results/semgrep-python.json`, `aggregate.json`, `plan.json` and
   `inventory.json`. Bandit and shadow-observation artifacts are not finding bundles and are out of scope.
3. Build the manifest with one entry per `a*/**/finding-bundle.json`. Exclude `*.raw*.json`.
   - The repository comes from the artifact name.
   - `artifact_name` is `<artifact name>:<path inside zip>`.
   - `expected_revision` comes from the table above.
   - `run_id` is `48023458856`.

   That gives 9 bundles, all `schema == l9.finding-bundle/v1`, with every `snapshot.revision` equal to the
   main head at run.
4. `python3 -I adv_digest.py manifest.json > digest.json` exited 0. Output:
   `schema_failures: []`, `refused: []`.
5. `sha256sum digest.json` gives **`fc8df4e86e9267ac18999cac493066c21e0e87d7beb5a9ad1d65c3cbfd76e3e1`**.
   A second run piped to `sha256sum` gave the identical hash.
   The hash is stable only when `bundle_path` values are the same: they are absolute paths and appear in
   no output field. The auditor compares this hash.

## Digest script (verbatim; sha256 `b0be2337aa1fdc903e65cb021cc6fe080659e551e8f950005d3c60dc6398ada5`)

Ruff-formatted, because CI formats Python blocks in Markdown. The witness hash (`31c3848e…`) and the digest hash (`fc8df4e8…`) were re-verified identical after formatting.

```python
#!/usr/bin/env python3
"""ADV-DIGEST: advisory digest over nightly-sink l9.finding-bundle/v1 artifacts.

Input: a manifest JSON list of entries
  {"repository", "run_id", "artifact_id", "artifact_name", "bundle_path", "expected_revision"}
where expected_revision is the repository's main head the nightly-sink plan
resolved for that run. Output: deterministic JSON digest on stdout.

Exit codes: 0 digest emitted; 2 a bundle failed the schema check (lane stop
condition). Refused bundles/findings (known-bad witness) are listed, never
admitted, and do not change the exit code.
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict

SCHEMA = "l9.finding-bundle/v1"
CAMPAIGNS = {
    "CEG": ["Quantum-L9/Cognitive.Engine.Graphs"],
    "EIE": ["Quantum-L9/Enrichment.Inference.Engine"],
    "Governance": ["Quantum-L9/Cursor-Governance"],
    "SDK/Core stabilization": ["Quantum-L9/l9-ci-sdk", "Quantum-L9/l9-ci-core"],
}


def main(manifest_path: str) -> int:
    with open(manifest_path, encoding="utf-8") as fh:
        entries = json.load(fh)
    schema_failures, refused, rows, clean = [], [], [], []
    for e in sorted(entries, key=lambda x: (x["repository"], x["artifact_name"], x["bundle_path"])):
        with open(e["bundle_path"], encoding="utf-8") as fh:
            bundle = json.load(fh)
        prov = {k: e[k] for k in ("repository", "run_id", "artifact_id", "artifact_name")}
        if bundle.get("schema") != SCHEMA:
            schema_failures.append({**prov, "schema": bundle.get("schema")})
            continue
        rev = (bundle.get("snapshot") or {}).get("revision")
        prov["bundle_revision"] = rev
        if rev != e["expected_revision"]:
            refused.append(
                {
                    **prov,
                    "reason": "snapshot.revision != main head at run",
                    "expected_revision": e["expected_revision"],
                }
            )
            continue
        findings = bundle.get("findings") or []
        if not findings:
            clean.append(prov)
        for f in findings:
            # Canonical id as emitted into the bundle by l9_ci.identity.resolve_rule_identity
            # (trusted metadata or explicit mapping). Never synthesized here.
            cid = f.get("canonical_rule_id")
            path = ((f.get("locations") or [{}])[0]).get("normalized_path")
            if not cid:
                refused.append(
                    {
                        **prov,
                        "reason": "finding without canonical id",
                        "finding_id": f.get("finding_id"),
                        "provider_rule_id": f.get("provider_rule_id"),
                    }
                )
                continue
            rows.append(
                {
                    **prov,
                    "canonical_rule_id": cid,
                    "severity": f.get("severity"),
                    "path": path,
                    "finding_id": f.get("finding_id"),
                }
            )
    repos_by_id = defaultdict(set)
    for r in rows:
        repos_by_id[r["canonical_rule_id"]].add(r["repository"])
    for r in rows:
        r["scope"] = (
            "candidate shared upstream cause"
            if len(repos_by_id[r["canonical_rule_id"]]) >= 2
            else "local"
        )
    digests = {}
    for camp, repos in CAMPAIGNS.items():
        agg = defaultdict(lambda: {"count": 0, "severities": set(), "paths": set()})
        for r in rows:
            if r["repository"] in repos:
                k = (
                    r["repository"],
                    r["canonical_rule_id"],
                    r["scope"],
                    r["run_id"],
                    r["artifact_id"],
                    r["bundle_revision"],
                )
                agg[k]["count"] += 1
                agg[k]["severities"].add(r["severity"])
                agg[k]["paths"].add(r["path"])
        digests[camp] = {
            "label": "ADVISORY (D06/D26): not a gate, not an effectiveness or corpus claim",
            "items": [
                {
                    "repository": k[0],
                    "canonical_rule_id": k[1],
                    "scope": k[2],
                    "run_id": k[3],
                    "artifact_id": k[4],
                    "bundle_revision": k[5],
                    "count": v["count"],
                    "severities": sorted(s for s in v["severities"] if s),
                    "paths": sorted(p for p in v["paths"] if p),
                }
                for k, v in sorted(agg.items(), key=lambda kv: tuple(str(x) for x in kv[0]))
            ],
            "clean_signals": [c for c in clean if c["repository"] in repos],
        }
    out = {
        "schema_failures": schema_failures,
        "refused": refused,
        "shared_candidates": sorted(k for k, v in repos_by_id.items() if len(v) >= 2),
        "digests": digests,
    }
    json.dump(out, sys.stdout, indent=1, sort_keys=True)
    sys.stdout.write("\n")
    return 2 if schema_failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
```

## Witnesses (run 2026-12-09)

Input is a real `l9.finding-bundle/v1` bundle (schema 1.2.0) that Core carries as a fixture:
`l9-ci-core:tests/fixtures/assurance-observations/finding-bundle.json`. Its revision is `0275d035…` and it
holds one finding, `L9-PYTHON-EXEC-EVAL-USE`. The mutations below are **synthetic witness inputs, not
nightly data**. The repository labels are assigned only to exercise the per-campaign and cross-repo logic.

| Input (manifest entry) | Mutation | Observed |
|---|---|---|
| CEG, EIE | none | admitted, scope `candidate shared upstream cause` (same id in 2 repos) |
| Cursor-Governance | `snapshot.revision` set to `000…0` | **refused**: `snapshot.revision != main head at run` |
| l9-ci-sdk | `findings[0].canonical_rule_id = null` | **refused**: `finding without canonical id` |
| l9-ci-core | `findings = []` | reported as a clean signal under SDK/Core stabilization |
| l9-ci-core (separate manifest) | `schema = l9.finding-bundle/v0` | exit **2** (schema stop condition) |

Commands, run from `.l9/adv-digest/` in the task worktree:

- `python3 -I adv_digest.py witness.json > witness.out` exited 0.
  Output sha256: `31c3848e7dc689d27b7c4f29bc5ce8899da387a43250b7e5be637b4838a33d20`.
- `python3 -I adv_digest.py witness.json | sha256sum` exited 0 and gave the identical hash, so the output is
  deterministic.
- `python3 -I adv_digest.py witness_schema.json` exited 2.

The witness inputs were made with `copy.deepcopy` of the fixture, applying only the mutation named in each
row. Every manifest entry uses `expected_revision = 0275d03511b9498ab6c689459b46497c6ded40d6` and
`run_id = "WITNESS"`.

## Per-campaign advisory digest — run 48023458856

Cross-repository candidates (same canonical id in two or more repositories):

- `L9-PYTHON-BROAD-EXCEPT`: Cursor-Governance, Cognitive.Engine.Graphs, Enrichment.Inference.Engine, l9-ci-sdk.
- `l9:semgrep:python.lang.security.audit.dangerous-subprocess-use-tainted-env-args.dangerous-subprocess-use-tainted-env-args`:
  Cognitive.Engine.Graphs, l9-ci-core.

### CEG — ADVISORY (D06/D26)

| Repository | Canonical rule id | Scope | Count | Severity | Run | Artifact | Bundle revision |
|---|---|---|---|---|---|---|---|
| Cognitive.Engine.Graphs | `L9-PYTHON-BROAD-EXCEPT` | candidate shared upstream cause | 25 | informational | 48023458856 | 16151056204 | `d5493ec9ae6a` |
| Cognitive.Engine.Graphs | `l9:semgrep:python.lang.security.audit.dangerous-subprocess-use-tainted-env-args.dangerous-subprocess-use-tainted-env-args` | candidate shared upstream cause | 1 | high | 48023458856 | 16151056204 | `d5493ec9ae6a` |
| Cognitive.Engine.Graphs | `l9:semgrep:python.lang.security.audit.logging.logger-credential-leak.python-logger-credential-disclosure` | local | 2 | medium | 48023458856 | 16151056204 | `d5493ec9ae6a` |

- Paths, Cognitive.Engine.Graphs `L9-PYTHON-BROAD-EXCEPT`: `chassis/chassis_app.py`, `chassis/handler_registration.py`, `engine/compliance/pii.py`×2, `engine/feedback/graph_inference_trigger.py`, `engine/gds/scheduler.py`×2, `engine/handlers.py`×11, `engine/inference_rule_registry.py`, `engine/kge/beam_search.py`, `engine/kge/pareto_ensemble.py`, `engine/traversal/multihop.py`, `engine/traversal/pseudo_query.py`×3
- Paths, Cognitive.Engine.Graphs `l9:semgrep:python.lang.security.audit.dangerous-subprocess-use-tainted-env-args.dangerous-subprocess-use-tainted-env-args`: `tools/scanner_outcomes.py`
- Paths, Cognitive.Engine.Graphs `l9:semgrep:python.lang.security.audit.logging.logger-credential-leak.python-logger-credential-disclosure`: `chassis/auth/auth.py`×2
- Clean signals (empty bundle, reported, not omitted): artifact 16150038003 `consumer-quantum-l9.cognitive.engine.graphs/finding-bundle.json` @ `d5493ec9ae6a`

### EIE — ADVISORY (D06/D26)

| Repository | Canonical rule id | Scope | Count | Severity | Run | Artifact | Bundle revision |
|---|---|---|---|---|---|---|---|
| Enrichment.Inference.Engine | `L9-PYTHON-BROAD-EXCEPT` | candidate shared upstream cause | 3 | informational | 48023458856 | 16151501743 | `d7f7b810c35a` |

- Paths, Enrichment.Inference.Engine `L9-PYTHON-BROAD-EXCEPT`: `chassis/middleware.py`, `odoo_modules/plasticos_research_enrichment/models/perplexity_client.py`, `tools/audit_engine.py`
- Clean signals (empty bundle, reported, not omitted): artifact 16151455974 `consumer-quantum-l9.enrichment.inference.engine/finding-bundle.json` @ `d7f7b810c35a`

### Governance — ADVISORY (D06/D26)

| Repository | Canonical rule id | Scope | Count | Severity | Run | Artifact | Bundle revision |
|---|---|---|---|---|---|---|---|
| Cursor-Governance | `L9-PYTHON-BROAD-EXCEPT` | candidate shared upstream cause | 59 | informational | 48023458856 | 16151295888 | `62f67c7996dd` |

- Paths, Cursor-Governance `L9-PYTHON-BROAD-EXCEPT`: `conftest.py`, `docs/campaigns/12-01-26/Cursor-Governance-reaudit-round-2-2026-12-01/replay_current.py`, `environment/agents/adapters/claude-code/hooks/governance_handoff_writeback.py`, `environment/agents/adapters/claude-code/hooks/local_execution_gate_wrap.py`, `environment/agents/adapters/claude-code/hooks/memory_prefetch.py`×2, `environment/agents/adapters/claude-code/hooks/memory_writeback.py`×8, `environment/agents/adapters/claude-code/hooks/session_debt_wrap.py`, `environment/agents/adapters/claude-code/memory/post_publish.py`×2, `environment/agents/adapters/manus/render_infisical_mcp_connector.py`, `environment/program-execution/core/program-execution-controller-template/scripts/pec/runtime.py`, `ops/autonomy/coding_agent_binding_gate.py`, `ops/autonomy/cto_campaign.py`×2, `ops/autonomy/first_publication_gate.py`×3, `ops/autonomy/l4_local.py`×4, `ops/autonomy/merge_gate.py`, `ops/autonomy/merge_policy.py`, `ops/autonomy/queue_train.py`, `ops/autonomy/session_role.py`×6, `ops/autonomy/swarm_role_gate.py`×2, `ops/hooks/before_mcp_merge_gate.py`×3, `ops/hooks/pr_publish_memory_write.py`, `ops/memory/cli.py`×2, `ops/memory/control_plane_client.py`, `ops/memory/hook_carrier.py`×2, `ops/memory/relay.py`, `ops/scripts/claude_bootstrap_receipt.py`, `ops/scripts/claude_projection.py`×2, `ops/scripts/emit_claude_readiness.py`, `ops/scripts/reconcile_claude_l9_skills.py`, `ops/scripts/session_start_runtime_report.py`×2, `ops/secrets/capability_bind.py`, `ops/secrets/session_start_secrets.py`
- Clean signals (empty bundle, reported, not omitted): artifact 16149733766 `consumer-quantum-l9.cursor-governance/finding-bundle.json` @ `62f67c7996dd`; artifact 16149733766 `typescript/finding-bundle.json` @ `62f67c7996dd`

### SDK/Core stabilization — ADVISORY (D06/D26)

| Repository | Canonical rule id | Scope | Count | Severity | Run | Artifact | Bundle revision |
|---|---|---|---|---|---|---|---|
| l9-ci-core | `l9:semgrep:python.lang.security.audit.dangerous-subprocess-use-tainted-env-args.dangerous-subprocess-use-tainted-env-args` | candidate shared upstream cause | 2 | high | 48023458856 | 16151216216 | `a4f5df5e8864` |
| l9-ci-sdk | `L9-PYTHON-BROAD-EXCEPT` | candidate shared upstream cause | 1 | informational | 48023458856 | 16151606516 | `342f80b547eb` |

- Paths, l9-ci-core `l9:semgrep:python.lang.security.audit.dangerous-subprocess-use-tainted-env-args.dangerous-subprocess-use-tainted-env-args`: `.github/actions/run-repository-verification/run.py`, `.github/actions/validate-bundle/validate.py`
- Paths, l9-ci-sdk `L9-PYTHON-BROAD-EXCEPT`: `l9_ci/evaluation/source.py`
- Clean signals (empty bundle, reported, not omitted): none

## Residual

- **Run admissibility:** decided by the CTO master ruling above; the waiver covers this run only.
- **Nightly-sink failures:** `failure` on every scheduled run since 2026-11-22 (ratchet and SARIF-upload
  steps). This is a Core observation, outside this lane's write scope; the owner is the CTO.
- **Prior signal:** the lane brief records 38 `L9-PYTHON-BROAD-EXCEPT` in CEG at run `47301120016`; this run
  shows 25. The count is reported as observed. No cause or effectiveness is claimed.
- **Open items:** Meta/TOP attribution UNKNOWN (NF22). T04 NOT_RUN. CI run ids: none yet. PR: through `make pr`.
