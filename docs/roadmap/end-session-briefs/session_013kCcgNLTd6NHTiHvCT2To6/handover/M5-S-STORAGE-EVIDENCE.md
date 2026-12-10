# Lane S-STORAGE-EVIDENCE (STATE-FIRST M5): live replica-set evidence for State storage

Campaign STATE-FIRST. Lane owner CTO-COMPILER (session_013kCcgNLTd6NHTiHvCT2To6). Claude proof lane,
launched by the master. One PR in Quantum-L9/l9-state. Carry this brief verbatim as
`docs/campaigns/state-first/S-STORAGE-EVIDENCE/LANE-SPEC.md` in the PR.

## WHY

`docs/MONGODB_RUNTIME.md` (lines ~87-104) lists ten behaviours that must be proven against a real,
transaction-capable replica set. It calls them release-blocking evidence obligations. Lane S-RSET
added the suite `tests/test_mongodb_replica_set_evidence.py` (9 nodes, gated on
`L9_STATE_MONGO_URI`) and the map `docs/MONGODB_RUNTIME_EVIDENCE.md`. Nothing has run them against a
replica set yet. State's own test text accepts a local `mongo:8.0 --replSet rs0` replica set with no
Atlas or credentialed deployment, so this lane needs no operator activation. Production and Atlas
stay out of scope until the operator decides Q10.

## PRECONDITION

The S-RSET PR is merged on l9-state main; record that SHA. If it is not merged, stop and report
CTO-BLOCKER to CTO-COMPILER.

## SPEC

1. Start an ephemeral, local, single-node replica set. Use no credentials, no external host and no
   persisted volume. The container image is a public `mongo` image.
   - Prefer a 9.0.x server, because the compiler evidence records State's compatible range as
     `[9.0, 9.1)` (GAP-V).
   - If no 9.0.x image is available, use the newest available and record that it is outside the range.
   - Start the server binary `mongod` (not `mongo`, the legacy shell) with
     `--replSet rs0 --bind_ip_all --setParameter enableTestCommands=1`, then run `rs.initiate()`
     through `mongosh`.
   - Record the exact image digest and `db.version()`.
2. Set `L9_STATE_MONGO_URI` to the local connection string, in the process environment only. Never
   write it to a file, the report or a commit; it holds no secret, but the rule is the same. Then run
   `python -m pytest -v -p no:cacheprovider tests/test_mongodb_replica_set_evidence.py
   tests/test_replay_timestamp_precision.py` from a clean checkout of the main SHA, in a fresh venv with
   `.[dev]`.
3. A failing test is evidence. Classify it as one of:
   - State defect: becomes State's next lane.
   - Test defect: fix the test in this PR, with the reason.
   - Environment.
   Never skip, xfail or weaken an assertion to get green. A fail-point test that skips because the
   server refused `configureFailPoint` is a configuration error in this lane (enableTestCommands must
   be on). Fix it and rerun.
4. Run the manual procedure of `docs/MONGODB_RUNTIME_EVIDENCE.md` (restart/failover) where a
   single-node set allows it. Record honestly what a single-node set cannot prove (a true election
   needs three members). If three local members are practical, use them and say so.
5. Correct `docs/MONGODB_RUNTIME_EVIDENCE.md`: its run instructions say `mongo --replSet rs0`. The
   server binary is `mongod`, and `rs.initiate()` runs in `mongosh`. Change only those instructions,
   and add the exact command sequence this lane used.
6. Commit the evidence under `docs/evidence/storage/<main SHA>/`:
   - the image digest and server version;
   - the pytest output (`-v`, plus junit XML);
   - the manual-procedure transcript;
   - a `SUMMARY.md` that maps each of the ten obligations to PASS, FAIL or NOT PROVEN, with the
     reason.
7. State plainly in `SUMMARY.md` and the PR body that this is LOCAL evidence on server version X.
   - It is not production qualification.
   - GAP-V (State's deployed server version) stays open until the operator names the production
     deployment.
   - Q10 (an external runtime run) is still required for operational qualification.
8. Write `docs/campaigns/state-first/S-STORAGE-EVIDENCE/REPORT.md` with every command and its exit
   code.

## NON-GOALS

Any credentialed or remote MongoDB, Atlas, deployment, Gate admission, `src/` changes (a State defect
becomes a new lane), any `.github` change, merge.

## REPORTING

Send CTO-STATUS / CTO-BLOCKER / CTO-QUESTION lines to CTO-COMPILER (session_013kCcgNLTd6NHTiHvCT2To6)
and the master. Publish only with `PR_REMEDIATE=0 make pr`. Report the PR number and head the moment it
opens.
