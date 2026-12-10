# Operator audit queue — 2026-12-09 (CTO DIRECTIVE M-FR01-017)

Committed verbatim at the CTO's direction (master M-FR01-017, relayed by CTO
session_0144YsRzwidan5yND3hXgRHp at 2026-12-09T00:57Z) so it survives the container.
Each PR it names is mapped into `findings.yaml` with its wave and disposition
(findings carrying a `wave` field). The text between the rules is unedited.

---

CTO DIRECTIVE M-FR01-017: OPERATOR AUDIT IS YOUR REMAINING-WORK QUEUE.

The operator typed this in my session, verbatim: "Fix first don't rush". They pasted an external evidence review of all 48 CG PRs. It is not a certified audit (it is NOT_CONVERGED). Use it as the disposition queue. It supersedes M-FR01-016 points 1-2 only where they conflict: correctness before throughput. Do not close PRs hastily. Never lose an auditor test. No new infrastructure. No duplicate fixes. Preserve every authorization invariant while removing friction.

Commit this whole directive verbatim into findings.yaml / docs/campaigns/FACTORY-RELIABILITY-01/ so it is durable.

ALREADY MERGED, so their dispositions are done: #1692, #1697, #1717, #1719, #1722, #1723, #1731, #1738. In my merge queue: #1704, #1711, #1715. #1710 moved to c1832e68, so it leaves the queue; re-audit it at that head.

WAVE 2, P0 (the factory fixing itself):
- #1727 @3cc7b790. Its diff is ONLY the lane spec; the fix is absent. Restore auditor commit 717e4e94 via the authorized auditor route. In tests/ops/scripts/test_core_binary_lock.py, replace Path.exists() with a symlink-aware check (is_symlink() or os.path.lexists). Validate with and without dangling links, including /bin aliasing /usr/bin. Converge it first; then refresh the affected branches. One fix, not one per PR.
- #1743 @3f8f23b1, potential AUTHORIZATION DEFECT. first_publication_gate.py _lane_remediation() reads acceptance paths from the remote branch and removes them from the expanded footprint before the auditor-receipt check, and the builder can publish that spec itself. That is a two-publication scope-expansion path. Bind acceptance-path authorization to the CTO-issued assignment or the immutable commissioned spec (brief sha), never to a document on the remote branch. Required negative controls: a modified spec, a forged trailer, a self-issued assignment, the wrong auditor identity, and unrelated implementation files. Reproduce the bypass executably first.
- #1733: qualify the real cross-repo flow in a consumer repo (grant generation, validation, auditor contribution). Brief digests must match the commissioned brief; malformed or unauthorized grants must still be refused.
- #1736, then #1740 (effect-based gates): resolve #1736 first, then audit #1740 against it. Use a combined proof (cto_integrate) with #1685, #1692 and #1743. Verify: auditor sections stay byte-identical while builder sections stay editable; disposable clones cannot redirect destructive ops into protected worktrees; read-only patch inspection is not treated as mutation; branch deletion cannot remove unmerged or protected work; shell variable resolution cannot disguise protected writes.

WAVE 3 (concrete defects):
- #1681: the MODE file says 7 minutes, but the test still pins 60. Fix the builder-owned pin only; Core is red.
- #1695: apply auditor b3f01b17 unchanged; get a new PASS.
- #1732: deliver the two auditor contributions unchanged; verify the full merge-policy path.
- #1725: state/campaign.json is absent and snapshot_sha256 is null. Complete the snapshot, the digest verification and the workstream mapping.
- #1742: A4 was added without regenerating 33 dependent documents. Fix the Foundation SHA and regenerate through the owning renderer.
- #1729: credential-shaped fixtures trip the scanners. Prove they are synthetic and disposition them through the security process. Never disable a scanner or rewrite history.

RE-AUDIT ONLY (their fixes are already written; do not send builders back): #1685 @d6ccd647 (escape tests; reconcile the git-guardrail overlap), #1690 @8fdf9781 (combine with #1728), #1691 @b7100bc6 (exact index restoration of clean, staged, dirty and new paths).

STACKS (parent → child; never squash a parent in a way that loses or duplicates its child): 1685→1696, 1690→1728, 1691→1712, 1695→1714, 1708→1724, 1717→1720, 1721→1725, 1726→1734, 1729→1735, 1736→1740.
- #1712: byte-identical generated outputs.
- #1724: the real commissioned-auditor launch path.
- #1728: all-or-nothing merge-list parsing.
- #1734: test against real host session records.
- #1735: an authorized dispatch plus a refusal.

QUALIFICATION:
- #1708: an authentic operator-typed commissioning event; reject self-commissioning, forged events and wrong parents.
- #1721: no duplicate execution, no new exclusions.
- #1726: prompt digest fidelity, and a 5 s response with the registry unavailable.
- #1730: base-ref grammar, HALT, and continuation limited to its own PR.
- #1737: reparent bound to the instruction, identity and destination; reject replay.
- #1739: host-side stack resolution; refuse substituted or stale records.
- #1741: its title says stacked on #1730, but it targets main and carries #1730's changes. Isolate its delta, and prove the archived markdown compiler path is actually consumed.

CROSS-PR SURFACES needing a combined proof:
- merge auth: 1690, 1728, 1737
- git guardrails: 1685, 1692, 1736, 1740, 1743
- CTO protocol: 1681, 1695, 1708, 1724, 1726
- PEC compile: 1730, 1739, 1741
- audit-test integrity: 1685, 1696, 1732
- generators: 1691, 1712

WAVE 5 (backlog):
- #1744: design receipt only.
- #1614: reconcile with active assignments; no duplicate ownership.
- #1676: preserve the fail-closed n8n draft; merging it is not rollout authorization.
- #1608: quarantine (328 docs); review for duplicates, superseded authority and secrets.
- #1601 and #1602: reconcile CodeQL pins together.
- #1603: manifest and lock alignment.

Sequence: waves 2 and 3 first, with #1727 and the auditor-publication seam as the critical path. Ready lines only on READY with our auditor at the live head; I merge. Echo M-FR01-017.

---
