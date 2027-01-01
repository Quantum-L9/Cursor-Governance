# CG-FEED-WITHDRAWAL: the feed ends what earlier runs left in the graph

Brief-SHA256: c1e1989ae537623b464cd38bb63a95df4f1a6ecd7f0fefd343a5d24cb734b78e

Campaign L9-DOMAIN-OPERATIONALIZATION-01. The CTO supplied this digest with the brief. The campaign's other lane specs in
this repository are in `docs/campaigns/L9-DOMAIN-OPERATIONALIZATION-01/lanes/`; this path is the one the brief names.

## Objective

Every new packet adds a full set of relations and nothing ends the older set. Answers stay equal, but at about 20 sets
the live version's questions fail at 25 s. `ops/autonomy/topology_ceg.py feed` and `send` get an opt-in that ends older
sets with the withdrawal that Cognitive.Engine.Graphs (CEG) already has. L9-Ops-MCP #68 then uses it.

## Acceptance criteria

| # | Criterion | Shown by |
|---|---|---|
| 1 | Without the opt-in, every output and request is as before | the tests of `test_topology_ceg.py`, unchanged; `test_without_the_option_the_lowering_is_called_as_before` |
| 2 | Withdrawals follow the batches; a run is `complete` only after CEG accepted the last one | `test_withdrawals_follow_the_batches_and_complete_comes_last` |
| 3 | A run stopped before any of its requests blocks the next one, and sending it again repairs it | `test_a_stopped_run_blocks_the_next_one_until_it_is_sent_again` (fake), `test_an_interrupted_run_is_repaired_by_sending_it_again` (Neo4j, every request) |
| 4 | A missing, changed, foreign or incomplete earlier run ends red and says what to do | `test_an_earlier_run_that_lacks_a_file_is_refused`, `test_an_earlier_run_of_another_environment_or_changed_is_refused`, `test_the_earlier_run_is_named_in_exactly_one_way` |
| 5 | First use ends all sets of earlier plain runs, not only the newest | `test_all_sets_of_plain_runs_are_ended_at_the_first_use` (Neo4j, two different sets) |
| 6 | A publishing run that failed after it had stored packets, and a missing repository, end red before anything is sent | `test_a_publishing_run_that_failed_half_way_is_red`, `test_a_missing_repository_is_red_before_anything_is_sent` |
| 7 | Three runs with new packets: older sets ended, answers equal, a repeat changes nothing | `test_three_runs_end_the_older_sets_and_keep_every_answer` (Neo4j) |

## How it is used

```text
feed --ceg CEG --work DIR --reconcile ENV  --previous KEPT | --sent RUN [--sent RUN ...] | --empty-graph
     [--absent OWNER/NAME] [--live]
send --run DIR/run --reconcile ENV [--live]
```

`ENV` is `staging` or `prod`. Exactly one way to say what the graph holds is required. CEG needs
`RELATIONSHIP_WITHDRAWAL_ENABLED`, `WITHDRAWN_EDGES_EXCLUDED_ENABLED` and `SYNC_STALE_ROW_GUARD_ENABLED`. Today they are
off everywhere, and CEG then refuses the rows (tested).

**What is kept.** The run directory, whole. `reconcile.json` in it names the environment, binds the five files by digest
and holds `state`: `lowered`, `sending`, `complete`. It says `sending` before the first request goes out.

**Who decides what ends.** Only CEG's lowering. This module never looks at whether a fact is still stated. For several
plain runs it hands the lowering their union as one earlier run, because the tool takes one. CEG's own rule for a plain
run then holds: its evidence has no known coverage, so it is ended where a newer packet states the fact again and is
never retired for being absent. A fact that only an old plain set states stays, `unconfirmed`.

## Decisions in this lane

1. **A withdrawal CEG answers but does not apply leaves the run open** (`INCOMPLETE`). `withdrawal_evidence_not_found`
   means that a named run never reached this graph, so the real older set may still be live. The way out is `--sent` with
   the runs the environment really received, this one included.
2. **`--absent OWNER/NAME`.** A repository that is really gone would otherwise block every later run. Saying so retires
   nothing. It is needed once: the next run is compared with that run.
3. **Names stay private.** `feed` prints counts and publishing run ids. Missing repositories are named in `absent.json`
   in the work directory.
4. **The failed-publishing rule** reads the publisher's last 30 completed runs, as the packet reader does. A run that did
   not succeed and stored a unit's packet or record is open until a later successful run records that unit. On 2026-12-31
   a run stored 29 packets and no record; the feed used older ones without a word until the next publication, 7 hours
   later.

## Measured on real packets, 2027-01-01 (dry runs, nothing sent)

- 29 units, 30 repositories, 510 relations. No publishing run is open now.
- **Today's form is byte-identical** (`batches.jsonl`, `manifest.jsonl`) when lowered by CEG `fd66a027` and by main
  `fe722b28` (with #972). So L9-Ops-MCP can move the CEG pin without changing what the plain form sends.
- **Staging's set can be rebuilt.** Lowering the packets that were newest at publishing run 52806328722 gives
  `sha256:52f0ecd4a1c02d2e47610752a82382e37be4f906f2e456745389cf2038f23c07`, the digest in the receipts of staging's live
  runs 52838379474 and 52838773133. The first of them created 66 of 510 relations, so the other 444 were already there
  from the same packets. Two earlier live runs of that evening (52823364433, 52824640635) fit that.
- UNKNOWN: whether staging also holds a set that was sent by hand. Count its live relations before the first use: 510 if
  not.
- **Real sets on a local Neo4j:** staging's rebuilt set, then the newest packets. In today's form 989 relations are live;
  with `--sent` 527 are, after 462 withdrawals, all applied. Providers with order, score and status, and the dependents of
  all 30 repositories, are equal in both. Sent again: 0 created, 0 ended. Of the 527, 510 are the newest set and 17 belong
  to 16 facts that only the older set states: they stay, `unconfirmed`, and such a remainder can grow slowly.
- The kept run directory is 1.1 MB.

## Tests and where they run

- `tests/ops/autonomy/test_topology_ceg_reconcile.py`: a fake graph, 2 s, wherever this repository's tests run.
- `tests/ops/autonomy/test_topology_ceg_on_neo4j.py`: CEG's real lowering, handlers and `l9-ops` pack 0.10.0 on Neo4j,
  45 s. It needs a CEG checkout with its own environment and Docker, which no check of this repository has. It is skipped
  without `L9_CEG_CHECKOUT` and **runs by hand**; its first lines give the command. Run on CEG `ef44ac61` and `fe722b28`: 6 passed.
- Not covered by either: Gate between the feed and CEG, and a live environment.

## What L9-Ops-MCP #68 needs (next lane)

**One pull request, merged after #59.** The daily run stays behind the variable `L9_OPS_FEED_SCHEDULE`.

| Need | Value |
|---|---|
| Pin of this repository, in both jobs | the merge commit of this pull request |
| Pin of CEG | `fe722b287ca4de8901251a71404eec6964f87886` or later: it has `--reconcile` and #972 (CTO, 2027-01-01) |
| New permission | `actions: read`, to fetch the kept run of an earlier workflow run |
| New inputs by hand | the form (plain or reconciled); for a first use the runs the environment received, or "the graph is empty"; repositories known to be gone |
| Environment names | `production` there is `prod` here |

**What is stored where.** All of it in artifacts of that private repository, because the rows name files of private
repositories.

| Artifact | Written | Kept |
|---|---|---|
| `topology-feed-run-<env>-lowered` | before the sending job starts, live runs only | 90 days |
| `topology-feed-run-<env>-sent` | after sending, also when it failed | 90 days |
| `topology-feed-dry` | dry runs and pull requests; never an earlier run | 1 day |

**Order of a live run.** Find the newest kept run of the environment; `-sent` counts before `-lowered` of the same
workflow run. If it is not `complete`, the job that holds the Gate key sends it again, whole. Then read and lower, store,
send, store. If there is none the run ends red: after 90 days without a run the chain is broken and a person names the
runs again.

**Before the first use**

1. The first live production load runs in today's form and its lowered rows are kept for one day only. Download them that
   day. Rebuilding them from Topology's packets works for 7 days at most: staging's expire on 2027-01-06.
2. The three flags are on in the receiving CEG. That is the operator's decision.
3. Staging first: `--sent` with the rebuilt set, then a second run that must end and create nothing.
