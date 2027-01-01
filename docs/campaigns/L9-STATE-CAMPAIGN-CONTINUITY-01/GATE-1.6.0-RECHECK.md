# The evidence matrix on Gate 1.6.0

The [matrix](L27-EVIDENCE-MATRIX.md) was measured on Gate 1.5.0. This says which of its points the
Gate change affects, and what was measured again. Lane STATE-CONTINUITY, 2026-12-31.

## What is live

| Part | Evidence |
|---|---|
| Gate 1.6.0 | its own `/v1/health` on 2026-12-31: `healthy`, `prod`, `1.6.0`; l9-deploy run `52997309617`, success, 2026-12-31T16:12Z |
| State | no State deployment among l9-deploy's dispatched runs from 2026-12-30T03:00Z on, so still v0.1.3. State does not report its own version through Gate. |

## What changed in Gate

Three changes between the tags v1.5.0 and v1.6.0 touch a request to State in production:

- **A changed body under a known operation id now reaches State.** Gate 1.5.0 answered it with the
  first receipt.
- A `state.get` of a missing record is counted as `not_found` instead of `failed`. The answer is the
  same.
- A failed answer's code is put on Gate's trace. The answer is the same.

The rest is staging's node list, a runbook and a key script. The check of who may sign for which
tenant and actor did not change.

## The points

The unchanged [`l27-live-probe.py`](l27-live-probe.py) was run again through Gate 1.6.0, run
`20261231T215811Z`. It read `ADOPT-12-27` and wrote only `work.L27-20261231T215811Z` in the witness
campaign `L9-STATE-CAMPAIGN-CONTINUITY-01-WITNESS-B`.

| # | Point | Verdict | Reason | Result on 1.6.0 |
|---|---|---|---|---|
| 1 | Exact identity, full digests | still holds | State computes and stores the digest | `ADOPT-12-27` rev 15: the digest recomputed from the payload is equal, and the named revision is identical |
| 2 | Another tenant or actor refused by Gate | still holds | that check did not change | HTTP 403 for both |
| 2 | A foreign consumer refused by State | still holds | State did not change | `SCOPE_FORBIDDEN` |
| 2 | A second principal of the same tenant | still not proven | needs a second signing identity (owner: operator) | not run |
| 3 | Stale writer refused | still holds | State did not change | `REVISION_CONFLICT`, `STATE_DIGEST_CONFLICT`, `CLAIM_STALE_FENCE`, `CLAIM_REQUIRED`; the record was unchanged |
| 4 | A retry writes once | **prove again** | Gate's response cache changed | proven: same receipt twice, one revision added; one revision added after each injected loss |
| 4 | A changed body under a known id | **prove again** | this is the behaviour that changed | `IDEMPOTENCY_COLLISION` seconds after the first answer, and on the five-day-old operation |
| 5 | Retention policy and schema must be admitted | still holds | State did not change | `RETENTION_POLICY_NOT_ADMITTED`, `SCHEMA_DIGEST_MISMATCH`; nothing was created |
| 5 | Earlier revisions readable, scopes separate | still holds | State did not change | revision 0 readable; `OBJECT_NOT_FOUND`, `CURSOR_SCOPE_MISMATCH` |
| 5 | Expiry and erasure | still not proven | nothing runs them | not run |
| 6 | Recovery after the container was replaced | still holds | the client install and the hook decide it, not Gate's version | not run again |
| 7 | A fresh child bound by its launch prompt | still holds | the same | seen once more: this lane's session had the client, and its first prompt was `HYDRATED` through Gate 1.6.0 |

**Nothing is left to prove again for Gate 1.6.0.** The gap the matrix named under point 4, where
Gate told a caller that a changed write had committed, is closed.
