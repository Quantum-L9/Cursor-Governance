# ADV-DIGEST receipt — 2026-12-09

Status: **BLOCKED — real-data digest NOT RUN.** T04: **NOT_RUN** (D23). The witnesses below were run.
They do not cover the live nightly-sink data. Advisory only (D06/D26): this receipt gates nothing,
claims no prevention effectiveness or corpus support, and adds no rule ids.

## Coordinates

- Lane spec: [`lanes/ADV-DIGEST.md`](../lanes/ADV-DIGEST.md). Decisions D06, D19, D22, D23 and D26 are in [`DECISIONS.md`](../DECISIONS.md).
- Cursor-Governance base: `origin/main` @ `d999f5b53d259a909c43fe5a080c85a5e8ec3fa0`, branch `agent/claude-code/ADV-DIGEST`.
- Core read at `main` @ `39b03ba` (shallow clone; brief base `e59d14cb153bb84a08267ff907baf1a95772092d` is present in its history).
  SDK read at `main` @ `342f80b`.
- Coding-agent mode: ACTIVE, `l9.projection/coding-agent-execution@1` ADMITTED_AND_CURRENT (bundle `acbd296b0714`,
  authority `origin/main` `4054cd829a6c`).
- Canary set (`l9-ci-core:.l9/promotion-canary.json`): Cursor-Governance, Cognitive.Engine.Graphs,
  Enrichment.Inference.Engine, l9-ci-sdk, l9-ci-core. `Quantum-L9/.github` is `nightly: false` and excluded.
- Artifact sources (`l9-ci-core:.github/workflows/nightly-sink.yml`):
  - central set `l9-semgrep-nightly-<slug>-<run_id>-<attempt>` (line 213);
  - instance bundles `l9-instance-bundles-nightly-<slug>-<attempt>` (line 596);
  - retention 14 days.
- Canonical id: `l9_ci.identity.resolve_rule_identity` (`l9-ci-sdk:l9_ci/identity/resolver.py:85`) never
  synthesizes an id. The bundle's `findings[].canonical_rule_id` is that resolver's output. A null value is
  `UNRESOLVED`, and the digest refuses it.

## Blocker

Every Core REST read was refused by the session gateway with HTTP 403 "GitHub access to this repository is
not enabled for this session". The refused reads are `actions/workflows`, `actions/runs` and
`runs/<id>/artifacts`. The same 403 came back with `gh api` and with anonymous `curl`.

`add_repo` with `access:"read"` provides anonymous git only. Attaching credentials requires `access:"push"`,
and write access outside the lane set is a CTO-QUESTION. Raised to the CTO on 2026-12-09.

The nightly run id, artifact ids, bundle revisions and main heads at run are therefore **UNKNOWN** for all
five repositories. CEG and EIE are UNKNOWN on the same ground.

Next owner: the CTO (decide on REST credentials), then this lane re-runs the commands below.

## Procedure, ready to run once REST GET is available

1. Select the run:
   `gh api "repos/Quantum-L9/l9-ci-core/actions/workflows/nightly-sink.yml/runs?status=success&per_page=20"`.
   Take the newest run with `created_at` inside 14 days. If there is none, that is a stop condition.
2. List its artifacts: `gh api "repos/Quantum-L9/l9-ci-core/actions/runs/<run_id>/artifacts?per_page=100"`.
   Record `id`, `name` and `expired`.
3. Download each artifact:
   `gh api "repos/Quantum-L9/l9-ci-core/actions/artifacts/<artifact_id>/zip" > <artifact_id>.zip`.
   Unzip each into its own empty directory.
4. Get each repository's main head at that run. It is the plan job's matrix `revision`
   (`gh api repos/Quantum-L9/l9-ci-core/actions/runs/<run_id>/jobs`, then the plan job log). Cross-check
   with `gh api "repos/<repo>/commits?sha=main&until=<run created_at>&per_page=1"`.
5. Write `manifest.json` with one entry per `finding-bundle.json`:
   `{repository, run_id, artifact_id, artifact_name, bundle_path, expected_revision}`.
6. Run `python3 -I adv_digest.py manifest.json > digest.json`. Exit 2 means a schema failure, which is a stop
   condition to report. Then run `sha256sum digest.json`. An auditor re-runs steps 2–6 on the same run id and
   compares the hashes (T04).

## Digest script (verbatim; sha256 `d3a22802bf1443694cb67b0c56e21376550148773649e4f688229a4042307a16`)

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
            refused.append({**prov, "reason": "snapshot.revision != main head at run",
                            "expected_revision": e["expected_revision"]})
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
                refused.append({**prov, "reason": "finding without canonical id",
                                "finding_id": f.get("finding_id"),
                                "provider_rule_id": f.get("provider_rule_id")})
                continue
            rows.append({**prov, "canonical_rule_id": cid, "severity": f.get("severity"),
                         "path": path, "finding_id": f.get("finding_id")})
    repos_by_id = defaultdict(set)
    for r in rows:
        repos_by_id[r["canonical_rule_id"]].add(r["repository"])
    for r in rows:
        r["scope"] = ("candidate shared upstream cause"
                      if len(repos_by_id[r["canonical_rule_id"]]) >= 2 else "local")
    digests = {}
    for camp, repos in CAMPAIGNS.items():
        agg = defaultdict(lambda: {"count": 0, "severities": set(), "paths": set()})
        for r in rows:
            if r["repository"] in repos:
                k = (r["repository"], r["canonical_rule_id"], r["scope"], r["run_id"],
                     r["artifact_id"], r["bundle_revision"])
                agg[k]["count"] += 1
                agg[k]["severities"].add(r["severity"])
                agg[k]["paths"].add(r["path"])
        digests[camp] = {
            "label": "ADVISORY (D06/D26): not a gate, not an effectiveness or corpus claim",
            "items": [
                {"repository": k[0], "canonical_rule_id": k[1], "scope": k[2], "run_id": k[3],
                 "artifact_id": k[4], "bundle_revision": k[5], "count": v["count"],
                 "severities": sorted(s for s in v["severities"] if s),
                 "paths": sorted(p for p in v["paths"] if p)}
                for k, v in sorted(agg.items(), key=lambda kv: tuple(str(x) for x in kv[0]))
            ],
            "clean_signals": [c for c in clean if c["repository"] in repos],
        }
    out = {"schema_failures": schema_failures, "refused": refused,
           "shared_candidates": sorted(k for k, v in repos_by_id.items() if len(v) >= 2),
           "digests": digests}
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

## Per-campaign advisory digest (live nightly data)

| Campaign | Repositories | Status |
|---|---|---|
| CEG | Cognitive.Engine.Graphs | UNKNOWN: Core REST refused |
| EIE | Enrichment.Inference.Engine | UNKNOWN: Core REST refused |
| Governance | Cursor-Governance | UNKNOWN: Core REST refused |
| SDK/Core stabilization | l9-ci-sdk, l9-ci-core | UNKNOWN: Core REST refused |

The lane brief's prior signal is reported context only, not reproduced here: run `47301120016`, 38
`L9-PYTHON-BROAD-EXCEPT` in CEG and 3 in EIE. Meta/TOP attribution stays UNKNOWN (NF22).

## Residual

- T04: NOT_RUN. CI run ids: none. PR: not published (stop condition: no live bundle could be read).
