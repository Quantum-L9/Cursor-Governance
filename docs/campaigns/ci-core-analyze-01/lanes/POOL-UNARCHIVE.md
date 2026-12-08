# POOL-UNARCHIVE: actionable refusal for an archived child

Campaign `ci-core-analyze-01`. Builder lane, assigned by the CTO on 2026-12-08, scope
narrowed by CTO ANSWER POOL-UNARCHIVE.

## Problem

The CTO pool gate (`ops/autonomy/swarm_role_gate.py`) refuses to unarchive an archived
child: `archive_session` removes it from the pool record, so it is "not in this CTO's
pool". Three CTOs hit the bare refusal. The remedy already exists: since #1644, a host
`get_session` on the child (or a `list_sessions(children: true)` sweep) whose
`parent_session_id` is this CTO re-records it (`swarm_pool_posttool.py`), after which the
unarchive is admitted. CTOs never learned it.

## Decision (CTO ANSWER)

- The refusal stays: a child whose host record has not been read is refused. The
  auditor's assertion in `tests/ops/autonomy/test_cto_planned_assignment.py`
  (`test_an_archived_child_can_be_unarchived_after_get_session`) is unchanged.
- **(1)** When every refused target is one this CTO archived (its `pool_archive` record),
  the refusal names the remedy: `get_session` with that `session_id` (or a children
  sweep), then retry. It still starts "denied: the target is not in this CTO's pool".
- **(2)** A `list_sessions(children: true)` result that lists archived children re-records
  them. Checked: it already does (the observer matches `parent_session_id`, not status);
  a guard test pins it.
- Foreign children, a foreign host parent and an unreadable archive record keep the
  plain refusal. Nothing admits a session the pool does not list.

## Tests

`tests/ops/autonomy/test_swarm_role_gate_unarchive.py`:

| Requirement | Test | On main |
|---|---|---|
| (1) refusal names the `get_session` remedy | `test_refusing_your_archived_child_names_the_get_session_remedy` | fails |
| get_session proving parentage admits the unarchive | `test_get_session_proving_parentage_then_admits_the_unarchive` | passes |
| foreign child, plain refusal | `test_a_foreign_child_gets_the_plain_refusal`, `test_a_child_archived_by_another_cto_is_refused` | passes |
| foreign host parent does not recover | `test_a_foreign_host_parent_does_not_recover_the_child` | passes |
| unreadable record refused, never allowed | `test_an_unreadable_archive_record_is_refused_never_allowed` | passes |
| (2) children sweep re-records archived children | `test_a_children_sweep_listing_archived_children_re_records_them` | passes (guard) |
| one live auditor per pool | `test_a_recovered_archived_auditor_still_cannot_return_beside_a_live_auditor` | passes |

The `get_session` fixture uses the host's real response shape
(`{"ccr": {"id", "parent_session_id", "session_status"}}`).
