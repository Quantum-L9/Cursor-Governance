<!-- autonomous compile from open_pr_after_gate.sh -->
<!-- l9-derived: head=888888888888 type-of-change=ae2136f7b49d503f fix=adfd440a58d8b2d4 risk=91a63881221307ba gates=a3b54f038732ff74 semantic-change=849e3ecc52ac1bb0 -->
<!-- L9_PROTECTED_ROOT_PR -->
<!--
  The stamp above is required in the PR body when any additive_only root file
  is in the diff (ops/config/root-file-protection.json). make pr fills the
  Protected-root block at the end of this template. When no additive_only path
  is touched, the composer marks that section N/A.

  Prefer append-only edits. A rewrite/deletion also needs a commit line:
    ALLOW-ROOT-DELETION: <path> — <reason with proof of necessity>

  Machine-owned regions sit between a pair of HTML-comment markers named
  NAME:START and NAME:END (the real ones are below; they are never written
  inside another comment). make pr (Cursor-Governance
  ops/scripts/compose_pr_body.py) fills them, and the governance-pr workflow
  refreshes them on every push. Text outside the regions is yours and
  survives every refresh.
-->

## Files touched

<!-- Machine-owned: make pr and the governance-pr workflow refresh it from the
     diff on every push. Do not edit by hand. -->

<!-- FILES-TOUCHED:START -->
**1 file** — 1 files changed

`src/compiler/`
- `closure.py` — modified
<!-- FILES-TOUCHED:END -->

## Changes by intent

<!-- Machine-owned path list: one `path — why` line per diff row, refreshed on
     every push. Edit the text after a path; it survives refresh. -->

<!-- CHANGES-BY-INTENT:START -->
<!-- Paths are machine-owned: one row per `git diff -M -C --name-status base...head` entry, refreshed on every push. The text after a path is yours; it survives refresh. A new path starts from the subject of the newest commit that touched it. -->
_Text after each path is the subject of the newest commit in this branch that touched it (commit context); text written after a path survives refresh._

**Added**
- n/a

**Modified**
- `src/compiler/closure.py` — _no own commit in this range touched this path — it arrived through a merge_

**Deleted**
- n/a
<!-- CHANGES-BY-INTENT:END -->

## Problem

<!-- REQUIRED. The error, bug, or gap this fixes. Lead with the symptom a human saw.
     Paste the actual traceback, failing assertion, alert, or log line.
     Name an issue with a closing keyword only when this PR closes it. -->

MEMBERSHIP_CLOSURE_ADMISSION (None until the merged revision is relayed).

| Dependency | State |
|---|---|
| #315 @ad53cb1 | not merged: the relay has not landed |

## Type of Change

- [ ] Bug fix — not indicated by this branch's commit types
- [x] Feature / enhancement
- [ ] Refactor (no behavior change) — not indicated by this branch's commit types
- [ ] Documentation — not indicated by this branch's commit types
- [ ] CI / governance change — not indicated by this branch's commit types
- [ ] Breaking change (see rollback below) — not indicated by this branch's commit types

## Fix

- feat: first
- feat: second

## Risk

<!-- Pick exactly one. This routes how hard reviewers look. -->

- [ ] Low — additive, reversible, no data or contract change — n/a — not this change
- [x] Medium — touches shared code, config, or a public interface
- [ ] High — breaking change, migration, IAM/network, or irreversible — n/a — not this change

Blast radius: 1 changed file (Files touched) in `src/`; 1 files changed
Rollback: revert this PR; measured: no migration path in this diff, so a revert restores the prior state

_Risk tick measured from the diff: High on an ALLOW-ROOT-DELETION marker or a changed workflow permission; Low on a docs-only or test-only diff; Medium otherwise._

## Evidence

<!-- Show the problem is gone. Pasted output or a CI link. Not "tests pass".
     The EVIDENCE block is machine-owned (make pr receipts, each marked BOUND,
     STALE or UNVERIFIED against the head it describes). Add your own evidence
     below it. -->

<!-- EVIDENCE:START -->
```
composed at head 8888888888888888888888888888888888888888
gate-receipt.json absent — local gate result not measured here
L4 receipt absent — release authorization not measured here
```
<!-- EVIDENCE:END -->

## Gates

<!-- Leave unchecked. make pr checks a box only when a measurement exists
     and marks every other box not measured. -->

- [ ] Regression test added that fails without this fix — measured: no test file in this diff
- [ ] No secrets, tokens, or customer data in code, tests, fixtures, or logs — unmeasured here: no local receipt bound to this head records a secret scan
- [ ] `semgrep` clean, or findings triaged below — unmeasured here: semgrep runs in Organization CI (Core) on this PR and no local receipt bound to this head records it
- [x] New IAM / workflow permissions are least privilege and enumerated — measured: no workflow, IAM or infrastructure file in this diff
- [x] Third-party actions pinned to a full commit SHA — measured: no action or reusable-workflow reference added
- [x] Public interface change is documented and versioned — measured: no API schema, proto, package manifest or entry-point file in this diff
- [ ] Observability exists for the new path (metric, log, trace, or alert) — unmeasurable from a diff: whether a metric, log, trace or alert covers the new path is not visible in changed lines

## Semantic change

- [x] N/A — no canonical semantic artifact or release record changed (measured: no `semantics/` or `docs/semantic-foundation/` path and no `product-topology.yaml`, `release-work/product-manifest.json` or `release-work/product-release-binding.yaml` in this diff)

## Reviewer focus

<!-- REVIEWER-FOCUS-INTENT:START -->
Look at the admission gate.
<!-- REVIEWER-FOCUS-INTENT:END -->

## Protected-root

### Paths

<!-- One path per line. Must match the additive_only diff. Composer fills. -->

<!-- PROTECTED-ROOT-PATHS:START -->
- N/A — no additive_only root files
<!-- PROTECTED-ROOT-PATHS:END -->

### Edit mode (pick one per path)

- [ ] **Append-only** — existing lines kept; only new lines added (no `ALLOW-ROOT-DELETION`) — n/a — not this change
- [ ] **Justified rewrite** — commit contains `ALLOW-ROOT-DELETION: <path> — <reason>` — n/a — not this change

### Why a root file

N/A — no additive_only root files in this diff.

### Proof of necessity (rewrites only)

N/A — append-only — none.
