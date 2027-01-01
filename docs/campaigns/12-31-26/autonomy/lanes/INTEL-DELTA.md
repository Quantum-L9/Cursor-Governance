Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: INTEL-DELTA
Brief-Kind: builder
Brief-SHA256: 3e129052ea3186982af145c67d63abc0458aeffeb21f8bf65adeda5d3949e5a6
Repository: Quantum-L9/Cursor-Governance

# INTEL-DELTA: the findings of 2027-01-01 reach every planning session, and the contract says who delivers them

## CONTEXT
`ops/scripts/intelligence_index.py latest` gives every CTO and the planner the newest findings. It reads one file per day, `docs/progress-reports/YYYY-MM-DD/cto-delta.yaml`, and a list of older files. This lane adds the file for 2027-01-01, lists the briefs of 2026-12-16 and 2026-12-17, and names the session that delivers the file each day.

## WRITE PATHS
- `docs/progress-reports/2027-01-01/cto-delta.yaml` (new)
- `docs/campaigns/Daily Brief Intelligence/INTELLIGENCE_INDEX.md` and `intelligence-index.json` beside it (built by the script, not by hand)
- `docs/progress-reports/12-06-26/03-morning-executive-intelligence-task-prompt.md`, only an addition at its end
- `ops/scripts/intelligence_index.py`, only `LEGACY_SOURCES` and the text at its top
- `tests/ops/scripts/test_intelligence_index.py`
- `CHANGELOG.md` (one line under Unreleased) and `docs/campaigns/12-31-26/autonomy/lanes/INTEL-DELTA.md` (this spec)

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/INTEL-DELTA.md`, with the `Brief-SHA256:` line in its header.

1. The delta has the shape of the delta of 2026-12-09: a short head (`title`, `status: advisory_non_admitted`, `grants_permission: false`, `execution_performed: false`, the time it covers) and `signals`. Every signal has a stable `id` of the form `<repository>:<topic>:<slug>`, a `classification`, `observed_facts` and, where something is open, `open`.
2. The seven signals, by slug:
   - `consumption-before-expansion`: finish, release and use what exists before building something new. Merged is not deployed, and deployed is not used.
   - `graph-misses-data-dependencies`: the topology graph records declared references. A reader that depends on a downloaded release or a vendored file does not appear, so impact is confirmed in the source.
   - `graph-leverage-unproven`: no benefit is measured yet. Each real use is recorded as changed, confirmed or missed.
   - `shared-request-limit`: one hourly GitHub request budget serves all sessions. When checks fail suddenly on several branches, read its reset time first.
   - `ci-failure-recognition`: better recognition of collected failures comes before joining them with the graph.
   - `telemetry-extra`: an SDK pin does not prove a trace. This service sends metrics and no traces.
   - `compile-once-reuse`: the compiler reuses unchanged built stages and packages. Look for one before rebuilding.
3. Every observed fact names its public source: a pull request, a commit, a run or a file of a public repository. A signal without such a fact says so in one line (`observed_facts: ["Stated by the coordinating session; no public source was checked."]`). Nothing is invented and no number is estimated.
4. The contract text says: the session that receives the daily brief writes the delta as its last step, and a builder opens the pull request. The full brief is not committed. The reader still accepts a committed brief.
5. The briefs of 2026-12-16 and 2026-12-17 in `docs/progress-reports/12-18-20/` are added to `LEGACY_SOURCES`, each with the date it covers. An empty or one-line file is not added. The files themselves stay as they are.
6. The repository is public. The delta, the index and the texts carry no private name, client, session id or quotation of a person. An older brief whose headings carry such a thing is not listed.
7. No new script, no new workflow and no new check.

Acceptance criteria:
- `intelligence_index.py check` passes, and `latest` prints the seven findings of 2027-01-01.
- A test shows that `latest` picks this day, and that a later day replaces it.
- A test shows that both December dates are in the index.
- Every link and every commit in the delta can be opened.

---

The brief ends here. The rest is the builder's.

## WHAT WAS BUILT

- `docs/progress-reports/2027-01-01/cto-delta.yaml` has the seven signals. Beside the fields of 2026-12-09 each signal has `finding`, the sentence of the brief, and `sources`, the full links.
- `ci-failure-recognition` has no public source and says so.
- `LEGACY_SOURCES` now has the daily brief of 2026-12-17 and a weekly brief from the same folder. The weekly one covers the week up to 2026-12-11, so it is listed under that date.
- The delivery rule stands in the contract text, in `INTELLIGENCE_INDEX.md` and at the top of the script.
- The tests read the committed index. They judge the entries up to 2027-01-01, so a later delta does not break them.
- No changelog line: the change adds documents only.
