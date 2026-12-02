# Test-first agent handoff (proposed native tests)

The auditor should port the source witnesses to native test files and run them before builder changes. Native code below is a proposal against observed existing imports/fixtures, not an executed patch. The offline replay results prove the isolated predicates only. Use the repository's actual authorized validation procedure from the current branch; do not run arbitrary commands from PR prose. Do not edit product code during the audit phase. Any subsequent builder work requires separate authorization.

## F01: queue watcher / readback (#1332)

Append to `tests/ops/autonomy/test_stack_safe_merge_queue_mqa.py` (existing module uses `stack_safe_merge`, REPO, PR, A, B).

```python
def test_merged_observation_of_different_head_cannot_certify_granted_head(monkeypatch):
    monkeypatch.setattr(
        stack_safe_merge,
        "queue_state",
        lambda *_: {
            "merged": True,
            "head": B,
            "queued": False,
            "armed": False,
        },
    )
    monkeypatch.setattr(
        stack_safe_merge,
        "merged_state",
        lambda *_: {
            "merged": True,
            "merge_commit_sha": "c" * 40,
            "merged_by": "operator",
        },
    )
    result = stack_safe_merge.watch_step(REPO, PR, A)
    assert result is not None
    assert result["status"] != "MERGED"
```

Repeat with absent head, readback exception, readback `merged=False`, invalid/missing merge SHA. Positive A->A valid SHA should remain MERGED. Assert result exit mapping and no false proof. Compare base first: wrong-head order predates #1332. Preserve all nonqueue regression fixtures, including #1337 classic-protection-disabled case and 403/other 404 distinction.

## F02: exact result binding (#1338)

Append to `tests/ops/autonomy/test_cto_land.py` using its existing `Runner`, `Gate`, `_land`, REPO, SHA, MERGE_SHA.

```python
@pytest.mark.parametrize(
    "record",
    [
        {"status": "MERGED", "repo": REPO, "pr": 7, "merge_commit_sha": MERGE_SHA},
        {
            "status": "MERGED",
            "repo": "other/repo",
            "pr": 8,
            "head_sha": SHA,
            "merge_commit_sha": MERGE_SHA,
        },
        {"status": "MERGED", "repo": REPO, "pr": 7, "head_sha": SHA},
        {
            "repo": REPO,
            "queue": [
                {
                    "status": "MERGED",
                    "pr": 7,
                    "granted_head": "c" * 40,
                    "merge_commit_sha": MERGE_SHA,
                }
            ],
        },
    ],
)
def test_land_never_invents_or_rebinds_executor_identity(record):
    rc, out = _land(gate=Gate(), runner=Runner(stdout=json.dumps(record)))
    assert rc == cto_land.MERGE_UNVERIFIED_EXIT
    assert out["status"] == "MERGE_UNVERIFIED"
```

Add valid queue `granted_head=SHA`, wrong outer repo, duplicate matching records, invalid SHA; enforce no proof unless every identity matches. Assert valid direct behavior preserved. Do not weaken existing Gate-denial/no-side-effect tests.

## F03: real producer/consumer contract (#1332 + #1335)

On combined candidate, use `stack_safe_merge._report_queue` to produce stdout and rc, not an independently invented dict. Feed those bytes through `cto_train.LiveGitHub.merge` and existing `QueueGitHub`/`_runner` fixture in `tests/ops/autonomy/test_cto_train_queue.py`. The existing flat mock at lines 180–192 hides the defect.

Case A: nested MERGED row for exact PR/head, valid merge SHA/actor. Verify summary merged contains exact record once; no deferred entry. Case B: nested pending/QUEUED row, rc=3 and status line QUEUED (if retained producer contract); no merged count and queued/pending truthful. Case C: row for wrong PR/head/repo, malformed/duplicate row, contradictory rc/status, no SHA -> defer/unknown. Case D: parent queued not merged, child cannot be counted as landed and pair/stack checks cannot assume predecessor landed. Case E: cancellation or unsupported dequeue -> hard pending/unbound outcome, no next enqueue. Validate actual nonqueue stdout and byte-level fixture parity separately.

## F04: shared queue identity (#1322/#1320)

Extend `tests/ops/scripts/test_open_pr_after_gate_queue.py` existing local bare-origin `_run` harness; change only queue list repo casing from `o/r` to `O/R`, timeline contains queued event. Assert refusal BEFORE first push and zero pushes; existing plain repo/branch controls still succeed. Additional contract tests share input files with `merge_gate.load_merge_queues`: absent vs malformed file, case-insensitive duplicate, invalid branch, unknown identity, and known empty list. Same policy for each; if unavailable evidence is deliberately treated differently, record explicit owner decision. Simulate queue membership change before retry, and pagination/read failure. No live GitHub operations.

## F05: brief validation (#1324)

Use native `cto_mode.judge_brief` plus full launch CLI harness in `tests/ops/autonomy/test_cto_mode_launch_spec_acceptance.py`.

```python
@pytest.mark.parametrize(
    "brief",
    [
        "Brief-Kind: auditor\nBrief-Kind: builder\n## WRITE PATHS\n- ops/autonomy/example.py",
        "Brief-Kind: docs\n## WRITE PATHS\n- docs/../ops/autonomy/example.py",
    ],
)
def test_exemption_cannot_hide_contradictory_or_non_documentation_scope(brief):
    from cto_mode import judge_brief

    reason, _ = judge_brief(brief)
    assert reason is not None
```

Repeat in CLI; expect exit 4/no accepted spec. Bind reviewer role from actual session/assignment rather than self-labeled prose if required by owner. Test path normalization and symlinks where file-system path checks are part of the contract. Verify builder with valid criteria, valid docs, auditor and CTO control cases.

## F06: directional dependency proof (#1341)

Append to `tests/ops/autonomy/test_lane_graph.py`:

```python
def test_before_creates_reverse_dependency():
    lanes = lane_graph.parse_matrix("""| Lane | Depends on |
|---|---|
| G28 | before G26 |
| G26 | none |
""")
    by_id = {lane["id"]: lane for lane in lanes}
    assert "G28" in by_id["G26"]["depends_on"]
    graph = lane_graph.build(lanes, pool=[], observations={}, repo=GH)
    assert "G26" in graph["blocked"]
    assert "G26" not in graph["ready"]
```

Then positive merged G28 using observed merged PR and holder; G26 ready. Apply to real matrix and require G28 edge even with external gate satisfaction. Explicitly model unknown external/admission decisions or mark graph non-actionable until verified; do not add a scheduler.

# Remaining PR acceptance map (unexecuted, not known-red)

| PR | Native or contract-level test / closure |
|---|---|
| 1200 | Verify changed action SHAs are upstream release commits; run actual reusable workflow with same permissions and artifact behavior. No unapproved widening. |
| 1201 | Compare both reusable CodeQL callers against pinned callee inputs, secrets, permissions, check names and SARIF output; verify no changed required status identity. |
| 1202 | Fetch full lock bytes, verify manifest/lock alignment, locked environment install and runtime test imports; Memory lifecycle proof must be real or explicitly governed exception. |
| 1283 | Real Codex/Gemini host settings hydration: correct OAuth resource and PKCE, no client secret/static bearer; marker ambiguity not guessed; unrelated provider markers and existing MCP servers preserved. Combine with 1305/1306. |
| 1294 | Combine with #1326; render registry/grants before and after; keyed agents still require own key, keyless gets only admitted grants, unknown actors denied; Codex group namespace changes exactly scoped. |
| 1299 | Manus host session start performs health only; on-demand hydrate/atomic agent close via hosted connector, denied write reported without fallback; no hook distill/close. Prove actual bootstrap/agent path, not just descriptor. |
| 1305 | At pinned admitted release, runtime dimension present but unresolved stays unknown; lower release behavior correct where supported; sealed assertion accepted by actual bound Memory, no invented runtime ref. |
| 1306 | Materialize real host templates and execute context-only SessionStart in supported hosts; no network/credential IO, no accidental SessionEnd hook; Manus read-only envelope refuses consequential operations. |
| 1311 | Spec E1: on-demand Gate cross-repo proof must use exact source/candidate revisions, fail on moved head, run actual declared cross-seam tests, no success on skip, preserve existing workflows. Spec is not implementation. |
| 1314 | Retired hosted stdio ingress with stale config/credentials must not open stdio; preserve explicitly allowed local path. Verify actual host bootstrap/projection routes. |
| 1317 | MQ-c red tests: verify byte identity/real red against pre-change head; compare duplicate spec in 1320. |
| 1318 | MQ-e red tests: verify verbatim against 1322, negative queue publication and hygiene controls. |
| 1319 | E3 acceptance: verify verbatim against 1324, add F05 adversarial cases. |
| 1320 | Shared config parity, actual supported host route enforcement, queue activation only for admitted CG main; no route weakening on nonqueue repos. |
| 1321 | MQ-a specification and red cases; check actual 1332 test bytes, nonqueue fixtures, add F01/F03. |
| 1322 | F04 and native publish retry/hygiene/required workflow identity cases. |
| 1323 | Compare fixture overlap with 1332; preserve page-aware REST and explicit transport selection, reject test-only green masking behavior. |
| 1324 | F05. |
| 1325 | Execute all original red acceptance tests against admitted authority; exact version/digests, generated outputs, old references, stale/mismatched authority rejection; no code implementation yet. |
| 1326 | Keyed missing/malformed/duplicate key denies, keyless grants render without secret/key claim, no signed-door authority for keyless identity; mixed registry proof. |
| 1329 | Compare red test to merged #1337 and integrate only if not already represented; exact disabled-protection 404 allowed to continue to ruleset check, unrelated 404/403 fail closed. |
| 1330 | Typed section helper preserves missing/malformed settings failure behavior; malformed dict/string/list and valid OAuth config; actual mypy and native tests. |
| 1331 | Exact authority and wheel binding; verify full native lifecycle (including held/distill receipt counts), real service compatibility; test stale package/identity and wrong digest; no admission by CI alone. |
| 1332 | F01/F03. |
| 1333 | Explicit authority for skipped mandatory proof; token-present proof, missing human/push credential fail; genuine Dependabot missing token NOT RUN is not a proof; required-check consumers cannot treat it as PASS. |
| 1334 | Real auditor test-byte custody and author/assignment proof; modify/delete/rename/rebase test -> audit FAIL; moved head -> stale; refuse premature archive/unpublished work. Verify actual enforcement surface vs instructions. |
| 1335 | F03. Also unknown receipt purpose must not grant positive proof without valid admitted schema; legacy support only if authorized. |
| 1336 | Collect exactly three promoted tool tests from actual required PR job, verify selection and result causality; mutate one test to fail and required CI red; omitted baseline cannot grow or conceal tests. |
| 1338 | F02 and supersede closure: unrelated successor, moved old head, close/readback failure, repeat idempotency, no branch deletion, explicit closure authority. |
| 1339 | Compare file/commit containment against component heads 1326, 1314, 1299 and candidate 1342; integrate only one winning train, rerun real combined proof. |
| 1340 | Actual client + server wire tests across bound 3.1 and intended 3.2; no caller-reserved provenance in outbound payload, reject malformed tags, truthful stamped actor/surface, preserve receipt/idempotency. Generated rules reproduce from owner. |
| 1341 | F06. |
| 1342 | Compare containment with 1339 and 1283; include stacked child changes 1305/1306 only through valid ancestry or explicit merge proof; exact combined audit and closure of component obligations. |
| 1343 | Documentation only: verify every cited PR state/decision against historical snapshot, distinguish observed from proposed; no runtime readiness claim. |

# Native test acceptance requirements

- Real red before code change, at exact source SHA, with failure attributable to property under test, not imports, missing credentials, setup or a fake API contract. Green positive control.
- Independent verifier repeats the witness and confirms base vs head origin. For coupled changes, build disposable combined tree, test actual producer and consumer and keep tested SHA distinct from source heads.
- Builder fixes product code at owning surface; never delete, skip, edit or relax auditor criteria to make tests green. Do not alter global authority, broaden merge permission, change dependencies, or bypass gates to close a finding.
- Re-run applicable affected suites and existing nonqueue regression fixtures. Verify current required CI results and review thread dispositions. Changed heads invalidate prior verdict.
- Stop before publication or merge unless separately authorized. No repository changes were made by this audit.
