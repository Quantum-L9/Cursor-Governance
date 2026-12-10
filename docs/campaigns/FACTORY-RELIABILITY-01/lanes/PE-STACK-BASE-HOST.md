# PE-STACK-BASE-HOST — resolve the stack base on the host

Campaign FACTORY-RELIABILITY-01 · lane PE-HARDEN · CTO session
`session_0144YsRzwidan5yND3hXgRHp`

Brief-SHA256: 38350ffeab62 (PE-HARDEN brief; scope added by CTO ANSWER FR-M7,
master M-FR01-010)

## Task (CTO ANSWER FR-M7, item 1)

PE-STACK-BASE-HOST, as a new PR: resolve the stack base host-side and pass its
SHA into the container, because the container has no gh credential. This also
removes Topology's need for a PR_OVERLAP waiver.

## Acceptance

- The host resolves `STACK_ON` / `targets[].base_ref` to the exact PR head and
  branch while it plans the run, and passes that record into the container as
  `PEC_STACK_BASE`.
- Inside the container the runner binds the campaign to that record and makes
  no GitHub call.
- A record for another base, or a malformed one, is refused.
- A base the host cannot resolve blocks the run before a container starts.
- An unstacked campaign reads nothing remote.
