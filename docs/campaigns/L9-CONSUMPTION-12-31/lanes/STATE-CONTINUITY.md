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
| Replaced | Three later container starts of other sessions, 2026-12-25, 2026-12-27 and 2026-12-31. Host log: `session_mode: resume`, `Using existing repository clones`, no restore line. The [matrix](../../L9-STATE-CAMPAIGN-CONTINUITY-01/L27-EVIDENCE-MATRIX.md) (point 6) recorded the installer's refusal in three replaced containers. | missing in the matrix's three; not checked in the other sessions |
| Resumed, disk kept | Two sessions on 2026-12-31. The host log of the 22:01Z and 22:23Z starts has the same lines as the row above. The CTO's session, start of 22:20Z: `STATE CLIENT: l9-state 0.1.3 already installed from the pinned wheel`, with files from 21:39:34Z, before the restart (the CTO's reading). Its 22:01Z start also had the client. This lane's session, start of 22:23Z: the same line, client files from 16:11Z, and the lane's own worktrees were still there. | present |

This explains the difference the matrix left open for fresh launches: they have the client when the
host restores a checkpoint and lack it when the host starts cold. On the two resumed starts whose
bootstrap log was read, the disk was kept and the client with it.

### What is still unknown

- Why the host started the CTO's session cold while a checkpoint of the same environment existed.
- Why the matrix's three replaced containers lacked the client. Their host logs were not read. For one
  of them the matrix found the local marker directory new and concluded that no old disk was used.
- When the host keeps the disk of a resumed session and when it does not.

### Is the client already published where a session can read it?

**No.** Checked read-only on 2026-12-31, without credentials unless noted:

| Place | Result |
|---|---|
| `ghcr.io/quantum-l9/cursor-governance`, public | all four published images (`c0caf649`, `861d6896`, `50df5e07`, `f1e0555a`), every layer listed: no `l9_state` package and no such wheel |
| Cursor-Governance release v5.2.1, wheel and source archive | not in either |
| Cursor-Governance's public client proof workflow | uploads no artifact |
| `ghcr.io/quantum-l9/l9-state` | refused without a login (401) |
| PyPI and npm, name `l9-state` | do not exist (404) |
| Code search over the organization, with this session's access | no other repository names the wheel or imports the client |

A session cannot list the organization's packages, so a package under a name nobody mentions in
code would not have been found.

### What the code change does, and what it does not

**A session without the client is now told what to do, whatever it works on.** Before, only a
session bound to a campaign was told; an ordinary one saw `client not installed` and nothing more,
which is the case of #2487. `session_state.py` now adds the existing remedy text to that line, once
per hook output. Nothing changes when the client is present or State fails for another reason.

**It does not give a session the client.** Setup has no usable token. SessionStart has one that the host limits on purpose. The only cure in
code is to use the Infisical token instead of the placeholder, which reads a repository the host
did not enable for that session. That is the operator's decision, so nothing here does it and it
was not tried. The question is with the CTO.

### The ways compared

| Way | Works? | What it opens |
|---|---|---|
| A published copy | no: none exists (table above), and publishing one is ruled out by the brief | - |
| The environment's Repositories list | not tried with l9-state, which is not in the list (below) | sessions that start with l9-state could read all of it |
| The Infisical token at SessionStart | not tried. It works while a checkpoint is built; the host may refuse it inside a session | each start without the client reads one pinned file from a repository the host did not enable for that session |
| Today's remedy (#2455) | yes, each time it was used | read access to l9-state for that session, after an agent step |

**The Repositories list.** On 2026-12-31 it holds Cursor-Governance and Quantum-L9/.github (read by
the master CTO). l9-state is not in it. The campaign's
[lane spec](../../L9-STATE-CAMPAIGN-CONTINUITY-01/LANE-SPEC.md) said on 2026-12-26 that it was; that
does not hold today.

Whether adding it helps is open. One sign against it: Quantum-L9/.github is listed, but it is not
among the repositories of this lane's session, which another session launched with one source. The
operator is asked to add l9-state. The CTO then starts one test session with only
Cursor-Governance. The test counts only if that start is cold (`session_mode: new`), because a
restored checkpoint already holds the client.

Until that is settled, the remedy of #2455 stands: the session attaches read access and runs
the installer once.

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
  the exact smallest step is written out for the CTO. A session without the client is told the
  remedy once per hook output, in a campaign or not (`test_session_state_campaign.py`,
  `test_the_skipped_line_names_the_remedy_once_when_the_client_is_missing`).
- AC-3. With the l9-state policy selected, a test shows a principal refused outside its scope and
  accepted inside it, and an unknown principal refused.
- AC-4. With no policy selected, the existing l9-state tests pass unchanged.
- AC-5. Each matrix point is listed for Gate 1.6.0 as "prove again" or "still holds", with the
  reason and the result of each check.

## Write paths used

- `ops/autonomy/session_state.py`
- `tests/ops/autonomy/test_session_state_campaign.py`
- `docs/campaigns/L9-CONSUMPTION-12-31/lanes/STATE-CONTINUITY.md`
- `docs/campaigns/L9-STATE-CAMPAIGN-CONTINUITY-01/GATE-1.6.0-RECHECK.md`
- `docs/campaigns/L9-STATE-CAMPAIGN-CONTINUITY-01/L27-EVIDENCE-MATRIX.md`
- `docs/campaigns/L9-STATE-CAMPAIGN-CONTINUITY-01/LANE-SPEC.md`
