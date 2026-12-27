<!-- L9_META
l9_schema: 1
parent: l9-issue-remediation
layer: reference
role: cross_repo_routing
tags: [issues, cross-repo, owner, ssot]
owner: igor_beylin
status: active
version: 1.1.0
updated: 2026-12-24
/L9_META -->

# Cross-Repo Routing

Pick the **obvious owning repo** before mutating. Wrong-owner fixes deepen drift.

## Preference order (highest first)

1. **Declared SSOT** — package publishes from repo X; consumers depend on X
2. **Shared library / template** — `l9-*` package, Gate SDK, router package home
3. **Governance** — only when the defect is governance wiring/law/skills
4. **Issue-filing repo** — last resort when the behavior is truly local

## Evidence required before mutate

Collect at least two of:

- Issue body names the shared artifact and the other repo
- `package.json` / pyproject dependency points at a Quantum-L9 package
- Import paths or lockfile entries show consumer vs publisher
- README / ADR declares ownership

If evidence conflicts → STOP; ask; do not patch both sides.

## Multi-issue comment rule

When fixing CROSS_REPO, comment on **every** issue in the cluster (same
canonical unblock body, per-repo `owner_repo` + PR/commit links). CROSS_REPO
is automatable only when the shared cause is a codebase defect.
A link alone does not union two issues. Union them only when both are open
and they share one defect: the same owning repository, and overlapping
inspected paths or the same verified defect key. Otherwise keep them in
separate clusters and record the other id on `related_issues`.
`owner_repo` is the member owning repository. A cluster that still spans
repositories keeps `member_owners` and sets `owner_repo` to the shared
owning repository only when every open member names the same one.
`context_issues` lists only the closed links of that cluster.
Links of a standing tracker or a bot-managed issue are not followed. A link
that cannot be read marks the issue that names it `linkage: UNREADABLE`; the
inventory is still complete.
A shorthand such as `SCE#167` is not fetched unless the same text also
names `owner/repo`. Record it on `unresolved_refs`.

When a body names another Quantum-L9 repository as `owner/repo`, as a
repository slug in a plan, report, or rule citation, or as a GitHub blob
URL, record that repository on `observation_owners`. Do not fetch a missing
issue for an observation owner. Copy `observation_owners` onto the cluster.
Do not union issues merely because they share an observation owner.
Observation owners are not mutation owners unless the existing ownership
evidence also names that repository as the defect owner.

## Anti-patterns

- Copying the same fix into two consumers instead of fixing the publisher
- “Updating both bots” without a shared version bump
- Closing consumer issues while the SSOT still drifts
