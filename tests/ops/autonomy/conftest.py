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

The same fixture redirects the recorder's WRITE path (``default_store_path``). A
test that reaches ``capture_*`` without a ``path`` therefore writes the temporary
store, never the account's (2026-12-24: one test file did, and left eight test
receipts in the real store). ``test_operator_instruction_store_isolation.py``
fails if either path resolves inside the real home during a test.
"""

from __future__ import annotations

import sys
from collections.abc import Iterator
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
    monkeypatch.setattr(operator_merge_instruction, "default_store_path", lambda: store)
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


@pytest.fixture(autouse=True)
def _no_ambient_state_backend_in_tests(monkeypatch: pytest.MonkeyPatch) -> None:
    """CTO-STATE-BACKEND: ``L9_CTO_STATE_BACKEND`` on makes ledger commands use live State.

    A cloud session may carry the switch on ambiently (#2256). A test inheriting it either
    stops with ``STATE_REQUIRED`` (no ``l9_state`` in the venv) or reaches the real State
    through Gate, so every autonomy test starts with the switch off. Tests of the State
    path turn it on themselves, with an in-process State double as the port.
    """
    monkeypatch.delenv("L9_CTO_STATE_BACKEND", raising=False)


@pytest.fixture(autouse=True)
def _auditor_protection_on_in_tests(
    tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """FO-8: the shipped ``ops/config/auditor-hold.json`` disables the G13 auditor-test
    protection while the operator's AUDITOR HOLD stands. The G13 suites prove that
    protection, so every autonomy test runs with the narrowing record pointed at a missing
    file (protection on); subprocess gates inherit it. ``test_auditor_hold.py`` sets its
    own record to prove the hold."""
    missing = tmp_path_factory.mktemp("auditor-hold") / "absent.json"
    monkeypatch.setenv("L9_AUDITOR_HOLD_FILE", str(missing))


@pytest.fixture(autouse=True)
def _command_center_offline(
    tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every ``cto_campaign.py tick`` reads Command Center, and a session may hold its token.

    The client takes a token file before any other source and stops when it is unreadable, so a
    missing file keeps a tick, and every CLI subprocess that inherits this environment, off
    the network: the tick reports UNKNOWN. A test of the read passes its own reader.
    """
    missing = tmp_path_factory.mktemp("command-center") / "absent-token"
    monkeypatch.setenv("L9_COMMAND_CENTER_TOKEN_FILE", str(missing))


#: git subcommands that reach a remote. No autonomy unit test may run one through the
#: release path: in CI there is no ~/.cache/l9-release, so the fetch hung to pytest-timeout.
_NETWORK_GIT = frozenset({"fetch", "clone", "pull", "push", "ls-remote"})

#: The offline release plan every autonomy test gets unless it passes its own planner:
#: what Core's ``plan`` reports for a repository without ``.l9/release.json``.
OFFLINE_RELEASE_PLAN: tuple[int, dict[str, str], str] = (
    0,
    {"configured": "false"},
    "no .l9/release.json (hermetic test planner)",
)


def offline_release_planner(
    repo: str, sha: str, pin: dict[str, str]
) -> tuple[int, dict[str, str], str]:
    """Stand-in for ``merge_release_dispatch.live_plan``: plans nothing, fetches nothing."""
    return OFFLINE_RELEASE_PLAN[0], dict(OFFLINE_RELEASE_PLAN[1]), OFFLINE_RELEASE_PLAN[2]


def offline_pull_facts(repo: str, pr: str) -> dict[str, dict[str, str]]:
    """Stand-in for the pull request ``--run`` reads before a merge: one into ``main``."""
    return {"base": {"ref": "main"}}


def offline_changed_files(repo: str, pr: str, count: int | None) -> list[str]:
    """Stand-in for the changed-file read ``--run`` makes before a merge: nothing named."""
    return []


def offline_declaration(repo: str, ref: str) -> None:
    """Stand-in for the base's ``.l9/release.json``: the repository declares no release."""


@pytest.fixture(autouse=True)
def _merge_release_dispatch_offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """MC-A544: a merge read back by ``stack_safe_merge --run`` plans a release.

    Without a probe file ``merge_release_dispatch.after_merge`` calls ``live_plan``, which
    materializes the pinned Core and checks out the merged head with real ``git fetch``es,
    and may call ``l9_release.dispatch`` (``gh`` workflow_dispatch). Every merge-driving
    fixture (``_run_merge``, ``run_case`` and the like) would reach GitHub. Here the planner
    is the offline stand-in above, a dispatch fails the test, and any network git command
    on the release path fails the test with its argv. Failures are ``pytest.fail``
    (BaseException), so ``after_merge``'s never-raise ``except Exception`` cannot swallow
    them. test_merge_release_dispatch.py passes its own planner and dispatcher.
    """
    if str(_AUTONOMY) not in sys.path:
        sys.path.insert(0, str(_AUTONOMY))
    import merge_release_dispatch  # noqa: PLC0415

    release = merge_release_dispatch.l9_release
    real_git = release._git

    def _guarded_git(cwd: Path, *args: str):  # noqa: ANN202 - mirrors l9_release._git
        if _NETWORK_GIT.intersection(args):
            pytest.fail(
                f"hermetic violation: a unit test ran network git on the release path: "
                f"git {' '.join(args)} (cwd={cwd})",
                pytrace=False,
            )
        return real_git(cwd, *args)

    def _no_dispatch(pin: dict[str, str], slug: str, **_: object) -> str:
        pytest.fail(
            f"hermetic violation: a unit test dispatched a real release for {slug}",
            pytrace=False,
        )

    def _no_github(*args: str) -> None:
        pytest.fail(
            f"hermetic violation: a unit test ran gh on the release path: gh {' '.join(args)}",
            pytrace=False,
        )

    # Before the merge ``--run`` reads the pull request, its files and the declaration. Every
    # merge-driving fixture stands for a repository without one, as the planner above does.
    monkeypatch.setattr(merge_release_dispatch, "_pull_facts", offline_pull_facts)
    monkeypatch.setattr(merge_release_dispatch, "_changed_files", offline_changed_files)
    monkeypatch.setattr(merge_release_dispatch, "_declaration", offline_declaration)
    monkeypatch.setattr(release, "_gh", _no_github)
    monkeypatch.setattr(release, "released_pin", lambda pin: pin)
    monkeypatch.setattr(merge_release_dispatch, "live_plan", offline_release_planner)
    monkeypatch.setattr(release, "_git", _guarded_git)
    monkeypatch.setattr(release, "dispatch", _no_dispatch)


@pytest.fixture
def undeclared_plan_projection() -> Iterator[None]:
    """The planner reads a projection without the v3.64.0 Strategic Plan declarations."""
    import strategic_plan_fixture

    with strategic_plan_fixture.undeclared_projection():
        yield
