# Test-first re-audit handoff

Read FINDINGS.md first. No automatic remediation, publication or merge authority. Rebind heads, verify native fixtures and actual validation procedures before running anything. The following are proposed native acceptance tests, not executed repository code. The offline replay is executable proof only for the excerpts. Keep prior red tests intact; any necessary amendment to auditor-owned tests must be made by or authorized by the auditor and recorded. Do not use green CI as evidence of closure if these tests still fail.

## 1. #1332 native final readback test

In `tests/ops/autonomy/test_stack_safe_merge_queue_mqa.py`, use the existing `ssm`, REPO, PR, A, B, MERGE_COMMIT. Stub actual final REST endpoint, not the lossy helper:

```python
def test_final_merge_readback_must_bind_the_granted_head(monkeypatch):
    monkeypatch.setattr(
        ssm,
        "queue_state",
        lambda *_: {
            "merged": True,
            "head": A,
            "queued": False,
            "armed": False,
        },
    )
    monkeypatch.setattr(ssm, "_probe_file_entry", lambda *_: None)
    monkeypatch.setattr(
        ssm,
        "_gh_rest_json",
        lambda *_: {
            "merged": True,
            "head": {"sha": B},
            "merge_commit_sha": MERGE_COMMIT,
            "merged_by": {"login": "operator"},
        },
    )
    assert ssm.watch_step(REPO, PR, A)["status"] != "MERGED"
```

Add missing final head and valid final head controls. Never label a synthetic provider contradiction a confirmed live GitHub incident.

## 2. #1338 landing receipt tests

Existing `_unverified(record)` helper in `test_cto_land.py` exercises actual wrapper. Construct valid row with exact repo, pr 7, granted_head SHA, merge_commit_sha MERGE_SHA and status MERGED. Parameterize:

* Both outer and row repo absent.
* Row carries both `granted_head=SHA` and `head_sha=other_full_sha`.
* One valid row plus another row for PR 7 naming other head (or contradictory status).
* Valid positive control with producer envelope; preserve direct path.

Expected every negative returns MERGE_UNVERIFIED, no merge SHA, never a success receipt. Count same-PR rows before filtering their validity.

## 3. #1335 train tests

Existing `test_cto_train_queue.py` helpers `_parsed`, `_row`, `_envelope`, `_runner`, `_train`, `QueueGitHub`. Use real parsed stdout for envelope, not flat fixture. Remove identity fields by deletion, not setting matching values; use exact same PR. Test row lacks both head aliases; row status MERGE_PENDING with line MERGED and exit 0; readback lacks merge SHA; readback has another head; invalid nonempty merge SHA. Add missing repo, contradictory aliases, status and exit combinations; verified direct success still works. For readback cases use a fake/subclass that returns separately controlled final `pull()` state after merge; the default QueueGitHub updates state from the line, so it masks contradictions. Assert no merge in summary, deferred reason names failed evidence, and no dependent merge if predecessor unverified. For actual queue-unbound exit 5, test stop of subsequent enqueue while unresolved; additional verification obligation.

Combined-tree acceptance: in a disposable combined tree with #1332, #1335, #1338, use actual `_report_queue` and capture stdout and rc via capsys. Feed the captured output through existing consumer harness and actual wrapper. Check row identity, status line, exit code, readback identity and commit agree. Test valid MERGED, QUEUED with pending exit, REFUSED, DEQUEUE_UNSUPPORTED, UNBOUND_QUEUE_ENTRY, direct nonqueue control. Do not replace this with another handcrafted `_envelope` helper. All effects simulated; no real merge.

## 4. #1322 config contract

Use existing `_run(tmp_path, queues=..., events=..., remote="accept")` in `test_open_pr_after_gate_queue.py`. Input a wrong schema with empty queues, wildcard base `ma*`, malformed repo `too/many/parts`; expect nonzero and pushes == 0. Assert same validator disposition as #1320 `load_merge_queues` for extra top-level keys, malformed row fields, wrong types, duplicates, wildcard branch, valid case-insensitive repo and case-sensitive branch. For missing config and no timeline events obtain explicit policy if unresolved; do not impose a blanket deny on known plain repositories. First publication and known plain base must remain unaffected. Re-read before retry test already added; preserve it.

## 5. #1341 dependency graph

Test `lane_graph.parse_matrix(MATRIX.read_text())` against actual campaign matrix. Walk `depends_on` graph; reject/report any cycle with participating lane names, or prove an acyclic graph after owner clarifies actual dependency intent. Synthetic matrix with G1 depends G2 and G2 depends G1 must not masquerade as ordinary waiting. Test G28-before-G26 reverse-edge stays intact, separate external admission gating, no arbitrary precedence deletion, and explicit unknown/contradiction diagnostics. Do not auto-edit the campaign matrix to bypass a real dependency; route semantic decisions to owner.

## 6. Scope and final gates

#1324 original counterexamples addressed; keep existing new CLI tests. For #1346 fix actual Ruff and Biome failures without weakening tools. For unchanged heads use PRIOR_OPEN_OBLIGATIONS.md. Rebind current repository and global admitted authority, run current skill's deterministic prepare/finalize, all five beyond-CI probes, independent verification lane, exact-head CI and review closure. No merge or queue activation before authorized. No schema-valid canonical remediation contract was produced by this partial audit.
