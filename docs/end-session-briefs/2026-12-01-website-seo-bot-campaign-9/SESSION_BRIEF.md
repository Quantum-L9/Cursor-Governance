# Session brief: Website-Bot and SEO-Bot, Campaigns 8 and 9

Date: 2026-12-01. CTO session: `session_01X2K62HFQRsA8xiS9Sp3fsP`. Repositories: `Quantum-L9/Website-Bot`, `Quantum-L9/SEO-Bot`. Operator: Igor.

## Outcome

Campaign 8 closed. Campaign 9 was wound down unfinished when the operator's account budget ran out. The pipeline has completed a live build of the five-page Quantum AI Partners site twice, but not twice in a row, and the operator has not yet approved a design.

The repository-side handoff is `docs/campaigns/campaign-9-handoff.md` on Website-Bot pull request #389, which the operator asked to leave unmerged. Audit findings are Website-Bot issue #387.

## What shipped

- Campaign 8: every lane merged; offline proof green; the secrets lane for both bots closed (runtime identities read from Infisical, acceptance test in Docker).
- Campaign 9, merged: SEO-Bot #189, #191 to #203, #205; Website-Bot #367 to #376, #378, #380, #381, #384, #385. These cover eight live-run defects, the combined cost report, the QAP screenshot gallery, the "Get AI Here" call to action, and a committed live-run harness.

## Live state at stand-down

| Gate                                                   | State                                                                                       |
| ------------------------------------------------------ | ------------------------------------------------------------------------------------------- |
| One live run completes                                 | Met (runs 5 and 7-resume)                                                                   |
| Two consecutive live runs complete, both judges report | Not met                                                                                     |
| Operator has seen screenshots and decided              | Partly: gallery 3 seen, call to action and four visual changes chosen, new screenshots owed |
| Cost report matches provider records                   | Not checked                                                                                 |

Twelve pull requests are open and unmerged: Website-Bot #379, #386, #391, #388, #392, #393, #394, #395, #390; SEO-Bot #206, #207, #208. All are green except #395. Only #379, #386 and #388 have an audit verdict (merge). Merge order and the questions each agent left are in the handoff file.

## The finding that matters

Live runs 3 to 8 each stopped on one new defect. A read-only audit found the common cause in about twenty minutes: Website-Bot's rendered-site quality check applies six rules to written copy that SEO-Bot never checks, so copy SEO-Bot accepted fails at the end of the build, where no repair can act. Nineteen findings were ranked; the fix for the main one is published as SEO-Bot #207 and Website-Bot #390.

A second finding came from replaying saved live content through unmerged code: the design pull request printed a section's internal name as its heading. It was caught before merge.

A third is still open: the visual judge returned 15 and 14 inconclusive verdicts out of 17 on two real builds after its fix merged.

## Open items

1. Audit and merge the twelve open pull requests in the order given in the handoff.
2. Replay saved content on the merged code before any full live run. Six of ten approved live runs are used.
3. Visual judge: the cause of the inconclusive verdicts is not found. Ruled out: a model that cannot read images, the output cap, all-or-nothing parsing. Unproven hypothesis from the cost agent: full-page screenshots of about 13:1 are sent without an image detail setting and are downscaled below legibility. Its evidence change (a per-evaluation report with screenshot dimensions) would confirm or refute this on the next live run.
4. Not started: audit findings F6, F7, F8, S7f, the rest of S8, part of F12.
5. Decisions the agents are waiting on, each of which left a partial pull request:
   - which lane adds the selector to the business-name heading finding, and reads the contact email in the rendered checker;
   - whether a line equal to exactly one route title is exempt from the pasted-navigation rule, mirrored in both bots;
   - an optional nav-label field in the shared quality rules;
   - a route title of seven or more title-case words fails the run-on rule as link text, including titles in the golden fixture: short link label, checker exemption, or template change;
   - changes to the shared contract package for proof satisfiability and fact variants; Website-Bot sending the spec's forbidden claims;
   - whether two re-recorded preflight fixtures are acceptable.
6. Two of the cost agent's branches (`f12/visual-label-regex`, `vqa-3/visual-qa-evidence`) were held back by the overlap gate on the stage-version manifest. State at the time of writing: both published under a CTO waiver for the manifest-only overlap, as Website-Bot #394 (green) and #395 (stacked on #394; GitHub reports a merge conflict with its base, checks running). Neither is audited.
7. New screenshots to the operator, then the visual-regression baseline, then the final build.

## Operator decisions owed

- The Cognito Forms address for the contact form.
- Approval of six guardrail phrase lists, and whether to audit the other ten.
- Website-Bot issue #377 for the Infisical keeper.
- Whether to merge the handoff pull request #389.
- Dependabot pull requests SEO-Bot #190, #204 and Website-Bot #366, #382.

## Not recoverable

Built sites, quality reports and scrubbed logs from the live runs and the four replays lived in the CTO container. Evidence records for live runs 3 to 8 are committed; the four replays of 2026-12-01 are recorded only in the handoff file.

## Recommendations from the agents worth acting on first

- Add title-case and nav-label fixtures to the replay: every late failure escaped because the recorded fixtures are sentence-case.
- An exemption added to SEO-Bot's gate must land with the same exemption in Website-Bot's rendered checker, or accepted copy fails later with no repair.
- Have SEO-Bot report its revision at preflight, and rebuild its image before the next live run.
- Commit each run's site-quality report and judge report beside its outcome record.
- One command for a contract-package bump: rebuild both builds, regenerate the manifest, re-record the preflight fixtures.
