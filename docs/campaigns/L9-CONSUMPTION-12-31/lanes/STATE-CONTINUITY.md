# Lane STATE-CONTINUITY: the State client at start, and scope inside a tenant

Campaign: L9-CONSUMPTION-12-31. Assigned by the CTO, session_01X2K62LPs1QWoDYU3XjrXYi, on 2026-12-31.

Brief-SHA256: 32254be740e380469656918b4ca170956d4bcd676cb75fe334cee21d5bcf150e

The digest is the one the CTO recorded for this lane in the campaign's State record.

## Objective

Every session has the State client at start without an agent step, and State can enforce scope
inside a tenant when the operator turns it on. No new framework and no second mechanism.

## A. Why the State client is missing (seam S5, #2487)

**Cause: the installer gets a different GitHub token depending on how the container started, and
only one of them can read the private release.**

`install_state_client.py` asks `capability_bind.py` for `GITHUB_TOKEN`. That takes the environment's
value first and asks Infisical only when the environment has none.

| Where the installer runs | Token it gets | Answer |
|---|---|---|
| Setup script | none: no GitHub token and no Infisical identity | `please run: gh auth login` |
| SessionStart while the host builds a checkpoint | none in the environment, so the one in Infisical | installed |
| SessionStart of a session at work | the host's placeholder, which the host limits to the session's own repositories | `GitHub access to this repository is not enabled for this session` |

So `bound source=env` in #2487 was the placeholder, not a real token.

### What each kind of start shows

| Start | Evidence | Client |
|---|---|---|
| Fresh, from a checkpoint | This lane's session, 2026-12-31T21:49Z. Host log: `Restored saved setup`, `checkpoint_built_at 16:12:15Z`. In the restored image Setup's last file is from 16:11:12Z, SessionStart began at 16:11:13Z, and the client was installed at 16:11:18Z and 16:11:45Z. The log of that SessionStart says `GITHUB_TOKEN=infisical`; this session's own says `GITHUB_TOKEN=env`. | present |
| Fresh, cold | The CTO's session, same environment, 21:37Z. Host log: `session_mode: new`, no restore line. Setup ran in full and printed the `gh auth login` refusal. SessionStart then got the `not enabled for this session` refusal (the CTO's observation). After read access was attached, the same installer succeeded. | missing |
| Replaced | Three later container starts of other sessions, 2026-12-25, 2026-12-27 and 2026-12-31. Host log: `session_mode: resume`, `Using existing repository clones`, no restore line. The [matrix](../../L9-STATE-CAMPAIGN-CONTINUITY-01/L27-EVIDENCE-MATRIX.md) (point 6) recorded the installer's refusal in three replaced containers. | missing |

This explains the difference the matrix left open. A fresh launch has the client when the host
restores a checkpoint and lacks it when the host starts cold. A replaced container was never seen
to restore one.

### What is still unknown

- Why the host started the CTO's session cold while a checkpoint of the same environment existed.
- What disk a replaced container starts from. The host log does not say.
- The host logs of the matrix's own replaced sessions were not read; the three resumed starts above
  are other sessions.

### Why no code changes here

Setup has no usable token. SessionStart has one that the host limits on purpose. The only cure in
code is to use the Infisical token instead of the placeholder, which reads a repository the host
did not enable for that session. That is the operator's decision, so nothing here does it and it
was not tried. The question is with the CTO.

Two other routes do not cure it:

- **The environment's Repositories list.** The campaign's [lane spec](../../L9-STATE-CAMPAIGN-CONTINUITY-01/LANE-SPEC.md)
  (S5) records that it already names l9-state and that this does not widen a session launched with
  one source.
- **Publishing the wheel somewhere more widely readable.** Ruled out by the brief.

Until it is decided, the remedy of #2455 stands: the session attaches read access and runs the
installer once.

## B. Scope inside a tenant

Delivered as a pull request in l9-state under this lane id. It is built and tested offline and is
not live: no deployed configuration selects it. Turning it on also needs a second signing identity,
which is the operator's.

A merge to l9-state main releases and deploys nothing. The workflows that run on a push to main are
two read-only checks, and the container release starts only by hand (`workflow_dispatch`). The five
merges of 2026-12-29 and 2026-12-30 started only those two checks, and no release followed. A
package release needs a new version, which the pull request does not set.

## C. Retention

A decision text for the operator, written in the lane's transcript. Nothing was run or deleted.

## D. Gate 1.6.0

See [`GATE-1.6.0-RECHECK.md`](../../L9-STATE-CAMPAIGN-CONTINUITY-01/GATE-1.6.0-RECHECK.md).

## Acceptance criteria

- AC-1. The cause of the missing client is stated with log evidence for a fresh and a replaced
  container, and the unexplained part is named.
- AC-2. Code does not cure it without the operator's decision, so no workaround is in the diff and
  the exact smallest step is written out for the CTO.
- AC-3. With the l9-state policy selected, a test shows a principal refused outside its scope and
  accepted inside it, and an unknown principal refused.
- AC-4. With no policy selected, the existing l9-state tests pass unchanged.
- AC-5. Each matrix point is listed for Gate 1.6.0 as "prove again" or "still holds", with the
  reason and the result of each check.

## Write paths used

- `docs/campaigns/L9-CONSUMPTION-12-31/lanes/STATE-CONTINUITY.md`
- `docs/campaigns/L9-STATE-CAMPAIGN-CONTINUITY-01/GATE-1.6.0-RECHECK.md`
- `docs/campaigns/L9-STATE-CAMPAIGN-CONTINUITY-01/L27-EVIDENCE-MATRIX.md`
- `docs/campaigns/L9-STATE-CAMPAIGN-CONTINUITY-01/LANE-SPEC.md`
