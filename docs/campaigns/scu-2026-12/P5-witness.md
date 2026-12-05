# P5 witness — bounded replanning in scu-2026-12-governance

Campaign `scu-2026-12-governance` (parent `scu-2026-12`) on `Quantum-L9/Cursor-Governance`.
This is a public-record witness of `L9-AUTONOMY-002` (`Quantum-L9/.github`
`semantics/invariants.yaml` @ `acbd296b0714d83000e4262c737e4aa34ace32d3`, the revision of the
bound `l9.projection/technical-coordination@1` bundle). Its statement is not restated here.
`cto_mode.py on` prints it under `projected_operating_protocol.bounded_replanning`.

Every claim below is a GitHub REST record: an id plus its timestamp (UTC), reproducible with
the command shown. No telemetry, logs or session transcripts are used. Times were read on
2026-12-05.

## The blocker and its closure

| What | Record | Time | Reproduce |
|---|---|---|---|
| AUDIT FAIL on lane G1, PR #1523 at head `e3183167affc23b8b301fa5f817628c527e74f39` (finding G1-3) | issue comment `7446004927` | 2026-12-05T21:47:19Z | `gh api repos/Quantum-L9/Cursor-Governance/issues/comments/7446004927 --jq '.created_at,.body[0:90]'` |
| Auditor's failing test committed to the lane | commit `4987f86e12b062c828f24ae1059c26a13aa7767e` | 2026-12-05T21:56:46Z | `gh api 'repos/Quantum-L9/Cursor-Governance/pulls/1523/commits?per_page=100' --jq '.[]\|[.sha,.commit.committer.date]'` |
| Builder repair | commit `251ac7b54f5b2f454a7f1ba2e5543ee17dfe9f0b` | 2026-12-05T21:57:52Z | same command |
| AUDIT PASS at `251ac7b` (blocker cleared) | issue comment `7446399622` | 2026-12-05T22:09:40Z | `gh api repos/Quantum-L9/Cursor-Governance/issues/comments/7446399622 --jq '.created_at,.body[0:90]'` |
| #1523 merged | timeline event `38347567253`, merge `e94ed3973b3f1a59741f8fb090ec0aaabb3b9941` | 2026-12-05T22:22:54Z | `gh api 'repos/Quantum-L9/Cursor-Governance/issues/1523/timeline?per_page=100' --jq '.[]\|select(.event=="merged")\|[.id,.created_at]'` |

The blocker's dependency closure was lane G1 (`ops/autonomy/auditor_mode.py`,
`tests/ops/autonomy/test_auditor_mode.py`). The work on that lane during the blocker
window (21:47:19Z–22:09:40Z) was the repair itself.

## Unaffected lanes that continued during the blocker window

| Lane | PR @ head | Record | Time | Reproduce |
|---|---|---|---|---|
| A1 | #1524 @ `55e8041e2384aa6f7d301c7ae8409f305ace23d8` | AUDIT PASS, issue comment `7446045891` | 2026-12-05T21:49:42Z | `gh api repos/Quantum-L9/Cursor-Governance/issues/comments/7446045891 --jq '.created_at,.body[0:90]'` |
| A1 | #1524 | added to merge queue, timeline event `38346201868` | 2026-12-05T22:01:34Z | `gh api 'repos/Quantum-L9/Cursor-Governance/issues/1524/timeline?per_page=100' --jq '.[]\|select(.event=="added_to_merge_queue" or .event=="merged")\|[.id,.created_at]'` |
| V0 | #1526 @ `ead6d5295f3e2b135c6a7f05defca05a9433986d` | check run `145838124265` "Analyze (central Core)" success | 2026-12-05T21:48:58Z | `gh api repos/Quantum-L9/Cursor-Governance/check-runs/145838124265 --jq '.name,.conclusion,.completed_at'` |
| V0 | #1526 | AUDIT PASS, issue comment `7446116502` | 2026-12-05T21:53:34Z | `gh api repos/Quantum-L9/Cursor-Governance/issues/comments/7446116502 --jq '.created_at,.body[0:90]'` |
| P4a | #1527 @ `8ca5e96e8f923197e2df6bd0f8b6ded435d9e1f4` | PR opened | 2026-12-05T22:01:38Z | `gh api repos/Quantum-L9/Cursor-Governance/pulls/1527 --jq '.created_at,.head.sha'` |
| P4a | #1527 | check run `145844621874` "Test Suite" success | 2026-12-05T22:01:51Z | `gh api repos/Quantum-L9/Cursor-Governance/check-runs/145844621874 --jq '.name,.conclusion,.completed_at'` |
| P4a | #1527 | check run `145844622106` "CodeQL" success | 2026-12-05T22:04:39Z | `gh api repos/Quantum-L9/Cursor-Governance/check-runs/145844622106 --jq '.name,.conclusion,.completed_at'` |

All 38 check runs on #1527's head that finished inside the window concluded `success` or
`skipped`:
`gh api 'repos/Quantum-L9/Cursor-Governance/commits/8ca5e96e8f923197e2df6bd0f8b6ded435d9e1f4/check-runs?per_page=100' --jq '.check_runs[]|[.id,.name,.conclusion,.completed_at]'`.

## Continued after the blocker cleared, before the blocked lane merged

| Lane | PR | Record | Time |
|---|---|---|---|
| P4a | #1527 | AUDIT PASS, issue comment `7446434764` | 2026-12-05T22:11:29Z |
| A1 | #1524 | merged, timeline event `38346962681`, merge `820a0c0c81654501030b098bc1d9d2631c40fed6` | 2026-12-05T22:13:23Z |

The blocked lane, #1523, merged at 22:22:54Z, after #1524. It merged in the same second as
V0 #1526 (merge `b637d081bbf342be1e4f2a378e90c22daade2079`), and #1527 merged at 22:24:57Z
(merge `b8aff95b8b65cb111ee5908ea1a095e5841e8d08`). Reproduce each with
`gh api repos/Quantum-L9/Cursor-Governance/pulls/<n> --jq '.merged_at,.merge_commit_sha'`.

## Unaffected lane with no record inside the window

- P4-census #1525 @ `9b2b3328e203318038f794c463f31562854d7f8e`: CI green before the
  blocker, with check run `145836356698` "Test Suite" success at 2026-12-05T21:33:52Z. It
  has no public record inside the window, and it is still open. It was not blocked by G1,
  but this witness cannot show activity for it during the window.

## Not evidenced

- **The host-refused merge of #1524.** No refusal appears in #1524's public timeline or
  comments. The only public records are AUDIT PASS at 21:49:42Z and the merge-queue entry
  at 22:01:34Z (timeline event `38346201868`). A refusal by the host left no GitHub REST
  record, so this witness states it as UNKNOWN rather than asserting it.
