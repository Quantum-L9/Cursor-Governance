<!-- L9_META
l9_schema: 1
parent: l9-issue-remediation
layer: reference
role: finding_classifier
tags: [issues, classify, cluster, severity, leverage]
owner: igor_beylin
status: active
version: 1.4.0
updated: 2026-12-24
/L9_META -->

# Finding Classifier

Ownership first, then severity, then cluster by shared root cause, then
**leverage rank the whole queue**.

## Order

1. **Ownership** — CODEBASE / CROSS_REPO / CI_PIPELINE / HUMAN / EXTERNAL / FALSE_POSITIVE / UNKNOWN
2. **Severity** — critical > high > medium > low (string labels, GitHub object labels, title keywords, blast)
3. **Cluster** — group linked issues only when they share one defect: the
   same owning repository, and overlapping inspected paths or the same
   verified defect key. A link alone does not union two issues.
4. **Rank** — `scripts/cluster_rank.py` (not a single sticky pick)

When labels are absent, classify credential or secret exposure language as
critical. Keep the keyword set narrow enough that ordinary bug titles stay
at their labeled or default severity. Unlabeled credential exposure,
including issue `#2075`, must not rank low.

Raise a low severity only when bound verification observed facts show
blocking impact, such as a held publication, a blocked witness, or a blocked
activation. A bare `blocks` phrase does not raise severity. Standing
surfaces stay at their current severity. Rank critical severity and
credential exposure first, then ask_human and patch clusters, then other
non-standing clusters, then standing surfaces. A standing surface ranks last
even when its text mentions a credential: it quotes other work, and the flag
stays on the cluster for the report. Nightly candidates keep
counted findings and omit rules that start with `lint/` and biome advisory
notes. Credential-like candidates keep only `rule`, `path`, and `alert_id`.

Keyword classification is the ingest first pass. After verification,
`classify_after_verification` writes the owning class onto the issue row.
An unlabeled source, test, pin, or script defect becomes CODEBASE when the
repair does not require a workflow edit. Fetch linked Quantum-L9 issues
before clustering. After verification, raise low severity to high when the
title or body contains blocking language such as `cannot birth`,
`cannot activate`, `cannot reproduce`, or `blocks`. Standing surfaces keep
their current severity. A nightly tracker body that lists counted findings
with source paths writes `candidate_findings` with rule, path, and alert id, and
with the line when the session may read code-scanning alerts.

## Clustering signals

- Explicit refs: `owner/repo#n`, full GitHub URLs
- Comment bodies after redaction
- Paired titles: “diverged between A and B”, “shared X”
- Same package/module name in titles/bodies
- Blocking language: “blocks”, “cannot install”, “unblocks”

Cluster ids are stable hashes of sorted member issue ids.

## Queue (Converge)

Default `max_clusters_per_invoke: all`. Drain every automatable cluster
highest leverage first:

1. Critical severity and credential or secret exposure
2. Shared root cause that unblocks the most linked issues
3. Cross-repo blast (one owner fix, many consumers)
4. Severity
5. Oldest updated as tie-break

Ignore UNKNOWN / HUMAN / EXTERNAL / CI_PIPELINE / ARCHITECTURE-only clusters
for mutation (Diagnose may still list them). They remain OPEN unless
evidence-closed. HUMAN, EXTERNAL and settings blockers are recorded with an
owner and an unblocking action ([human-blocker-mcq.md](human-blocker-mcq.md)); a
workflow defect is handed to `l9-pr-remediation`. The run waits for neither.

Independent owning repos may run in parallel; dependent clusters stay serial.

## Output shape (internal)

```json
{
  "clusters": [
    {
      "id": "cluster-a1b2c3d4e5f6",
      "ownership": "CROSS_REPO",
      "severity": "high",
      "root_cause": "shared-defect",
      "owner_repo": "Quantum-L9/…",
      "issues": ["Quantum-L9/SEO-Bot#5", "Quantum-L9/Website-Bot#…"],
      "leverage_rank": 1,
      "automatable": true
    }
  ]
}
```
