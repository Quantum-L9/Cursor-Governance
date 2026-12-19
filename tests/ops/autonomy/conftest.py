"""Autonomy test namespace.

`stacked_repo` is intentionally declared in the repository-root ``conftest.py``.
The scoped publication runner selects test files across multiple top-level roots;
the root fixture remains available to that composite selection while this local
module stays free of a duplicate fixture definition.

Every test runs against its own empty operator-instruction store. The merge
gate, ``authorize_merge.py`` and ``stack_safe_merge.py`` read the account's
receipt store, so without this a cancellation the host hook recorded in the
developer's own session (CANONICAL_LAW §6.2.14 item 6: a cancellation never
lapses) turned unrelated merge tests red. A test that needs receipts still
writes its own store and points the code at it.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_AUTONOMY = Path(__file__).resolve().parents[3] / "ops" / "autonomy"


@pytest.fixture(autouse=True)
def _isolated_operator_instruction_store(
    tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch
) -> Path:
    store = tmp_path_factory.mktemp("operator-instructions") / "operator-merge-instructions.json"
    # Gate subprocesses inherit this hook-environment override.
    monkeypatch.setenv("L9_OPERATOR_INSTRUCTION_FILE", str(store))
    if str(_AUTONOMY) not in sys.path:
        sys.path.insert(0, str(_AUTONOMY))
    import authorize_merge  # noqa: PLC0415
    import operator_merge_instruction  # noqa: PLC0415

    monkeypatch.setattr(operator_merge_instruction, "account_store_path", lambda: store)
    monkeypatch.setattr(authorize_merge, "account_instruction_path", lambda: store)
    return store


#: MQ-a queue suites whose fakes present a live merge queue on this repository's main.
_LIVE_QUEUE_SUITES = frozenset({"test_stack_safe_merge_queue", "test_stack_safe_merge_queue_mqa"})
#: Merge-authority switch suites that model a base without a merge queue (MQ-d activation).
_NON_QUEUE_SUITES = frozenset({"test_merge_authority_switch", "test_merge_gate_swarm_child"})


@pytest.fixture(autouse=True)
def _declared_queue_for_live_queue_suites(
    request: pytest.FixtureRequest,
    tmp_path_factory: pytest.TempPathFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Declare Quantum-L9/Cursor-Governance@main in the committed queue file for the MQ-a suites.

    MQ-f refuses a live queue the committed ``ops/config/merge-queue.json`` is silent about,
    because the activation order puts the file entry before the ruleset rule. The MQ-a suites
    fake a live queue on that base, so the state they model includes the file entry. This
    supplies it through ``L9_MERGE_QUEUE_FILE`` without changing those test files. Every other
    module reads the shipped file.
    """
    module = getattr(request.module, "__name__", "").rpartition(".")[2]
    if module in _NON_QUEUE_SUITES:
        # These suites prove the merge-authority switch on a base WITHOUT a merge queue.
        # Since MQ-d activation the shipped file lists Quantum-L9/Cursor-Governance@main, and
        # §6.2.17 denies the CLI merge there whatever the switch says. Their subject is the
        # switch, not the queue, so they read an empty queue list (the non-queue state they
        # model); the queue-base denial is proven by test_merge_gate_enqueue.py.
        empty = tmp_path_factory.mktemp("merge-queue-none") / "merge-queue.json"
        empty.write_text('{"schema": "l9.merge-queue.v1", "queues": []}\n', encoding="utf-8")
        monkeypatch.setenv("L9_MERGE_QUEUE_FILE", str(empty))
        return
    if module not in _LIVE_QUEUE_SUITES:
        return
    path = tmp_path_factory.mktemp("merge-queue") / "merge-queue.json"
    path.write_text(
        '{"schema": "l9.merge-queue.v1", '
        '"queues": [{"repo": "Quantum-L9/Cursor-Governance", "base": "main"}]}\n',
        encoding="utf-8",
    )
    monkeypatch.setenv("L9_MERGE_QUEUE_FILE", str(path))


@pytest.fixture(autouse=True)
def _merge_policy_off(
    tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Evaluate no merge precondition (D10) unless a test chooses a mode.

    The shipped ``ops/config/merge-policy.json`` puts Cursor-Governance in ``report`` mode, which
    reads the PR's verdict and live checks from GitHub. Merge-path tests model GitHub with their
    own fakes, so they run with every repository ``off``; the precondition's own tests set
    ``L9_MERGE_POLICY_FILE`` themselves. Subprocesses inherit the variable.
    """
    path = tmp_path_factory.mktemp("merge-policy") / "merge-policy.json"
    path.write_text(
        '{"schema": "l9.merge-policy.v1", "default": "off", "repos": {}}\n', encoding="utf-8"
    )
    monkeypatch.setenv("L9_MERGE_POLICY_FILE", str(path))


@pytest.fixture(autouse=True)
def _launch_spec_suites_run_without_a_host_caller(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The launch-spec content suites model a host that names no calling session.

    PROTO-NEST: ``cto_mode.py launch-spec`` refuses a ``--cto-session`` other than the calling
    session (``CLAUDE_CODE_REMOTE_SESSION_ID``). These suites judge the brief and the printed
    spec with fixed session ids, so run in a cloud session they would read that session's own
    id and fail for a reason that is not theirs. Parentage is proven by test_cto_proto_nest.py,
    which sets the caller itself.
    """
    module = getattr(request.module, "__name__", "").rpartition(".")[2]
    if module.startswith("test_cto_mode_launch_spec"):
        monkeypatch.delenv("CLAUDE_CODE_REMOTE_SESSION_ID", raising=False)


@pytest.fixture(autouse=True)
def _stack_safe_merge_extras_offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """SSM-FRICTION: the queue-progress, earlier-ejection, child-retarget and containment
    reads in stack_safe_merge.py read nothing while ``L9_STACK_SAFE_MERGE_EXTRAS_OFFLINE`` is set.

    The merge-path suites model GitHub with fakes and probe files that know nothing about those
    reads, and their CLI subprocesses inherit this environment, so without it a test could reach
    the real API. test_stack_safe_merge_friction.py unsets it and fakes each read itself.
    """
    monkeypatch.setenv("L9_STACK_SAFE_MERGE_EXTRAS_OFFLINE", "1")


@pytest.fixture(autouse=True)
def _no_hosted_memory_writes_from_tests(monkeypatch: pytest.MonkeyPatch) -> None:
    """MEM-CTO-SNAPSHOT: ledger commands write cto-state records to hosted memory.

    ``cto_memory_snapshot.hosted_agent_writer`` reaches the hosted ``memory.write_agent``
    only when ``L9_MEMORY_REMOTE_URL`` is set. A developer or cloud session may have it
    set, and a test must never write to the real store, so every autonomy test runs
    without it (the writer then reports ``unavailable``). Tests that exercise the
    snapshot pass a fake writer.
    """
    monkeypatch.delenv("L9_MEMORY_REMOTE_URL", raising=False)
