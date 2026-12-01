# Governance friction brief: ERP worksheet material profiles, 2026-11-24

Friction met during the campaign, with the evidence observed and the fix proposed.
Nothing here is authority. Each proposal becomes binding only through a pull request
to the rung that owns it. Campaign record: [SESSION_BRIEF.md](SESSION_BRIEF.md).

## F1. `make runtime-bootstrap` cannot admit the Enterprise fixture on a fresh machine

**Observed.** In `cryptoxdog/IB-Odoo_19`, the first fixture build failed while
installing 75 modules: Enterprise `ai` raised `extension "vector" is not available`.
The `db` service is stock `postgres:16`, which has no pgvector. The nightly workflow
`.github/workflows/nightly-enterprise-runtime.yml` solves this by pulling a pinned
`pgvector/pgvector` image and tagging it `postgres:16`. `scripts/runtime_bootstrap.sh`
does not. The CTO repeated the nightly step by hand; no repository file changed.

**Side effect.** The database volume had been created by the stock image, so every
later command printed a collation-version warning.

**Proposed.** `runtime_bootstrap.sh` performs the nightly job's pgvector step before
the fixture build, from one shared pin. Owner: `IB-Odoo_19`.

## F2. A cloud container cannot build the Odoo image without the bootstrap

**Observed.** `scripts/test_env.sh status` first failed in the image build:
`server certificate verification failed` on a git clone inside `docker build`. The
session proxy CA is not trusted inside the build. `make runtime-bootstrap` handles it
by rebuilding the base image with the CA trusted. The `plasticos-pr-integration` skill
says to stop when the template is not ready and does not name the bootstrap.

**Proposed.** The skill's Enterprise reference names `make runtime-bootstrap` as the
one step allowed when the pinned template is absent on a cloud session. Owner:
`IB-Odoo_19` `skills/plasticos-pr-integration`.

## F3. GitHub CI cannot see an Enterprise-only defect

**Observed.** PR #659 was green on GitHub and failed one Odoo test on Enterprise: an
action copied from Community CRM lacked the map view that `crm_enterprise` adds.
`ci.yml` runs no Odoo. The nightly Enterprise job runs on `Staging` after merge.

**Proposed.** Before a stack merges, the CTO protocol's existing integration step is
the only pre-merge Enterprise proof. Keep it mandatory and say so where the campaign
pack lists acceptance. A lighter option for the owner to weigh: run the nightly job's
steps on demand for a named pull request.

## F4. An agent's classifier refused a commit that law permits

**Observed.** Lane B's commit carrying the `ALLOW-ROOT-DELETION` marker for the
`Makefile` was refused three times by the session's action classifier. The operator
approved the change in chat and told the CTO to push; the CTO pushed that one commit
from a scratch clone through `make pr`. That is the only time the CTO wrote to a lane
branch.

**Proposed.** `MODE.yaml` states the escalation in one line: a marker commit the lane
agent cannot make goes to the operator, and the CTO may push it only on the operator's
recorded instruction. That is what happened; today it is unwritten.

## F5. Squash merges of a stack leave children unmerged on GitHub's terms

**Observed.** `stack_safe_merge.py` chose squash for every tip with no open child. The
stacks were collapsed top-down (child into parent branch, then parent into `Staging`),
which worked and produced a tree identical to the tested one. Each collapse changed the
parent's head, so CI ran again on the parent: three extra CI cycles of about ten
minutes each for two three-deep stacks and one two-deep stack.

**Proposed.** Record the top-down collapse as the sanctioned way to land an
integration-tested stack, with its cost, in `l9-pr-remediation` or `rules/48`. An
alternative for the owner to weigh: one integration pull request from the tested tree.

## F6. Green CI does not wake a subscribed session

**Observed.** `subscribe_pr_activity` delivered failures, comments and merges. A
completed green suite arrived for some heads and not others. The CTO set its own
check-ins (`send_later`, three to five minutes) to continue merging, under the
`cto_wakeup` exception in `MODE.yaml`.

**Proposed.** None for governance. Recorded so the next CTO arms a check-in while
merging a stack.

## F7. Review bot on a free tier

**Observed.** CodeRabbit reported its review limit on #652 and #656 during the merge
sequence and completed `neutral`. It blocked nothing. Same as F5 of the 2026-11-16
brief.

## F8. Root-file validator fails on every branch of `IB-Odoo_19`

**Observed.** `ops/scripts/validate_root_file_protection.py --base <Staging>` reports
`FAIL LICENSE: root file not registered in ops/config/root-file-protection.json` on any
branch. A real finding is harder to read next to a standing one.

**Proposed.** Register `LICENSE` in the `IB-Odoo_19` protection config with a tier.

## F9. A long session loses its tools and clock across resumes

**Observed.** The built-in GitHub MCP tools were retired during the session; `gh api`
REST replaced them with no loss. Interim times the CTO reported in EST drifted by about
25 minutes until it read the container clock.

**Proposed.** None for governance. A CTO reporting times reads `date -u` first.

## F10. A production default arrived inside a revised pull request

**Observed.** PR #647 makes the bare ERP import commands target Odoo.sh production
unless a verified test clone is named. The swarm revised it onto the stack without
changing that intent. The CTO found the behaviour by reading the `Makefile` diff during
the Enterprise run and told the operator before any merge.

**Proposed.** None. Recorded as the reason the CTO reads the diff of a pull request it
did not brief, and does not rely on the lane agent's summary.
