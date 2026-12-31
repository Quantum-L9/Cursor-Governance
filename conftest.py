"""Root pytest configuration.

Additive collection controls kept OUT of pyproject.toml, which is a protected
file (see ORG_INVARIANTS.yaml `protected_paths` and CODEOWNERS): it is only
appended to under governed change-control, never overwritten by tooling.

The Program Execution adapter layer
(`environment/program-execution/{adapters,integrations,conformance,tests}`) is
unittest-based and runs via its own loader `make program-execution-conformance`
(`scripts/run_conformance.py`) with `PYTHONPATH=environment/program-execution`.
Sibling adapters intentionally ship same-named test files (`test_driver.py`,
`test_provider.py`, `test_bridge.py`) with no package `__init__.py`, which
collide under root pytest's prepend import mode; and their
`from adapters.common...` imports require the subsystem PYTHONPATH, not repo
root. Keep the whole adapter-layer test surface out of root discovery. `core/`
tests use repo-root-compatible imports and remain in the default suite.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

# Tests drive the real installer, SessionStart hook and ensure_gov_python.sh
# against this checkout while xdist workers execute from its .venv. While any
# controller registered here is alive, ensure_uv_environment.sh only verifies
# this checkout's environment: no test can lock, mark, seal or re-sync it. One
# file per controller pid, so overlapping or nested sessions each hold their own
# registration and one exiting never lifts another's protection. Files, because
# those tests scrub their child environments.
_UV_PROTECTED = Path(__file__).resolve().parent / ".l9" / "uv-environment.protected.d"


def pytest_configure(config: pytest.Config) -> None:
    if hasattr(config, "workerinput"):  # xdist worker: the controller registers
        return
    try:
        _UV_PROTECTED.mkdir(parents=True, exist_ok=True)
        (_UV_PROTECTED / str(os.getpid())).touch()
    except OSError:
        # Best-effort: a read-only checkout cannot be protected, and failing
        # the whole session over it would be worse than running unprotected.
        pass


def pytest_unconfigure(config: pytest.Config) -> None:
    if hasattr(config, "workerinput"):
        return
    try:
        (_UV_PROTECTED / str(os.getpid())).unlink()
    except OSError:
        # Already gone, or never written: nothing to release. A file left
        # behind is harmless once this pid exits; the script ignores dead holders.
        pass


def _git_in(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@pytest.fixture
def stacked_repo(tmp_path: Path) -> Path:
    """Provide a committed feature branch for all autonomy gate tests.

    This fixture must be root-visible. The scoped publication runner selects
    test files from multiple top-level roots; keeping it in one child
    ``conftest.py`` made the fixture unavailable in that legitimate composite
    selection even though each autonomy module passed in isolation.
    """
    repo = tmp_path / "repo"
    repo.mkdir()
    _git_in(repo, "init")
    _git_in(repo, "config", "user.email", "test@example.com")
    _git_in(repo, "config", "user.name", "test")
    (repo / "README.md").write_text("x\n", encoding="utf-8")
    _git_in(repo, "add", "README.md")
    _git_in(repo, "commit", "-m", "init")
    _git_in(repo, "branch", "-M", "main")
    _git_in(repo, "checkout", "-b", "feat/l4-stack")
    (repo / "a.txt").write_text("a\n", encoding="utf-8")
    _git_in(repo, "add", "a.txt")
    _git_in(repo, "commit", "-m", "local work")
    return repo


collect_ignore = [
    "environment/program-execution/peer_execution",
    # Owned Claude autonomy suite (python-contract.json claude-code-autonomy).
    "environment/agents/adapters/claude-code/autonomy",
    "environment/program-execution/adapters",
    "environment/program-execution/integrations",
    "environment/program-execution/conformance",
    "environment/program-execution/tests",
    # Program Execution is an eviction target (CANONICAL_LAW
    # PUBLISH_ASSURANCE_DECOUPLING_V1): the generic root suite collects none of
    # its tests. Remove with the eviction slice.
    # Correction 2026-12-29 (this file is append-only; the three lines above
    # stay as written and are superseded): Program Execution's own suites in
    # ops/config/python-contract.json own these tests, so a recursive root run
    # does not collect them a second time.
    # This is not an eviction: CANONICAL_LAW "Program Execution eviction
    # withdrawn (2026-11-13)" item 1, "No eviction is planned." The ignore does
    # not apply to a path named explicitly (CANONICAL_LAW "Program Execution
    # test roots run in the bounded PR selection (2026-12-03)" item 3).
    "environment/program-execution",
    "tests/environment/program_execution",
    # Local runtime / nested worktrees — never root-suite collection targets.
    ".l9",
    # Skill self-check scripts share basename `self_test.py` and collide under
    # pytest prepend import mode. They are invoked by skill tooling, not root CI.
    "skills/l9-repository-renovation/scripts/self_test.py",
    "skills/l9-structured-reasoning/scripts/self_test.py",
    "skills/l9-audit-plans/scripts/self_test.py",
    "skills/l9-plan/scripts/self_test.py",
    "skills/l9-code-maintenance/scripts/self_test.py",
    "skills/l9-pipeline-audit/scripts/self_test.py",
    "skills/l9-pipeline-audit/scripts/audit_plans_self_test.py",
    "skills/l9-repo-sync/scripts/self_test.py",
    "skills/l9-update-agent-docs/scripts/self_test.py",
    "skills/l9-pr-remediation/scripts/self_test.py",
    "skills/l9-skill-compiler/scripts/self_test.py",
    "skills/l9-dag-authoring/scripts/self_test.py",
    "skills/l9-issue-remediation/scripts/self_test.py",
    "skills/l9-ynp/scripts/self_test.py",
    "skills/l9-wire-into-repo/scripts/self_test.py",
    "skills/l9-idea-execute/scripts/self_test.py",
    "skills/l9-plan-simple/scripts/self_test.py",
    "skills/l9-intelligence-harvest/scripts/self_test.py",
    "skills/_archived/l9-pe-campaign-activate/scripts/test_compile_activation_files.py",
    "skills/_archived/l9-pe-campaign-activate/scripts/test_compile_brief.py",
    "skills/_archived/l9-pe-campaign-activate/scripts/test_skill_contract.py",
    "skills/_archived/l9-pe-nuggets/scripts/test_extract_nuggets.py",
    "skills/l9-pr-digest/scripts/self_test.py",
    "skills/l9-pr-audit/scripts/self_test.py",
    # Local PE/PR worktrees must never enter root discovery (import collisions).
    ".l9",
]


@pytest.fixture(autouse=True)
def _merge_authority_strict(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pin the merge-authority switch to ``strict`` for every test.

    ``ops/config/merge-authority.json`` ships ``disabled`` (CANONICAL_LAW
    §6.2.16); the merge-gate, grant and recorder suites prove the strict system
    unchanged. Gate subprocesses inherit the override. Tests of the switch
    itself set their own mode.
    """
    monkeypatch.setenv("L9_MERGE_AUTHORITY_MODE", "strict")


@pytest.fixture(autouse=True)
def _no_ambient_authority_or_role(
    monkeypatch: pytest.MonkeyPatch, tmp_path_factory: pytest.TempPathFactory
) -> None:
    """Isolate every test from two machine-level stores SessionStart provisions.

    ``~/.l9/authority/.github`` (ops/scripts/ensure_authority_checkout.sh) is a real
    authority checkout the shared resolver tries before workspace guesses, so a test
    asserting "no authority checkout" saw one and went ACTIVE. ``~/.l9/cto/roles``
    (ops/autonomy/session_role.py) would let a developer's own registered role leak into
    gate tests. Both point at empty per-TEST directories (a SessionStart test provisions
    a real checkout into whatever root it inherits, so a shared root leaks into later
    tests); tests of those stores set their own paths. Gate subprocesses inherit the
    override.
    """
    isolated = tmp_path_factory.mktemp("isolated-machine-stores")
    monkeypatch.setenv("L9_AUTHORITY_MANAGED_ROOT", str(isolated / "authority" / ".github"))
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(isolated / "roles"))


@pytest.fixture(autouse=True)
def _hook_carrier_local(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pin the memory hook carrier to ``local`` for every test.

    ``ops/memory/hook_carrier.py`` defaults to ``relay`` on a Claude Code cloud
    container (``CLAUDE_CODE_REMOTE=true``), so the same suite would test the
    local transport on CI and the relay outbox in a cloud session. A host
    marker must not choose what a test proves. Relay tests set
    ``L9_MEMORY_HOOK_CARRIER=relay`` themselves; hook subprocesses inherit the pin.
    """
    monkeypatch.setenv("L9_MEMORY_HOOK_CARRIER", "local")


#: Where friction intake goes under pytest: a repository that does not exist, so a
#: delivery that slips past the in-process guard 404s instead of filing an issue.
TEST_FRICTION_SINK = "l9-test-sink/no-such-intake"


@pytest.fixture(autouse=True)
def _no_live_handoff_delivery(monkeypatch: pytest.MonkeyPatch) -> None:
    """No test delivers a handoff or friction report to the live GitHub tracker.

    The post-publish Stop hooks deliver through ``ops.reports.handoff_delivery``,
    whose default transport is the real ``gh``. A harness that did not stub it filed
    fixture friction (``Org/website-bot#42``, ``sess-state-machine``) as real
    ``[session-friction]`` issues in Cursor-Governance (#846-#855). Two layers:
    the intake points at a repository that does not exist (subprocesses inherit it),
    and the default ``GhApi`` refuses to resolve the real ``gh``. A test that wants a
    transport passes one, or a stub ``gh`` path, explicitly.
    """
    monkeypatch.setenv("L9_FRICTION_INTAKE_REPO", TEST_FRICTION_SINK)
    # nosemgrep: l9.baseline.python.broad-except -- no module, nothing to guard
    try:
        from ops.reports import handoff_delivery as hd
    except Exception:  # noqa: BLE001 - a tree without the module has nothing to guard
        return
    original = hd.GhApi.request

    def guarded(self: object, method: str, path: str, body: object = None) -> object:
        if getattr(self, "gh", None) is None and hd.shutil.which("gh"):
            raise hd.TransportError(
                f"{method} {path}: live GitHub delivery is disabled under pytest "
                "(conftest._no_live_handoff_delivery); pass a transport or a stub gh"
            )
        return original(self, method, path, body)  # type: ignore[arg-type]

    monkeypatch.setattr(hd.GhApi, "request", guarded)


# 2026-11-13 (CANONICAL_LAW PROGRAM_EXECUTION_EVICTION_WITHDRAWN_V1): the
# "Program Execution is an eviction target ... Remove with the eviction slice"
# comment above is superseded. Program Execution is registered (`make
# campaign`) and its tests are owned by the claude-code-autonomy and
# program-execution-controller suites in ops/config/python-contract.json. The
# collect_ignore entries stay: they keep root pytest from double-collecting or
# shadowing those suites' packages. They are not scheduled for removal.


#: Environment the organization's central Core sets on its scoped test phase
#: (Quantum-L9/l9-ci-core run-repository-verification/run.py, PR-TEST-SCOPE):
#: PYTEST_ADDOPTS carries the scope's argsfile (the selected test files), and
#: L9_ANALYZE_REPORT plus the l9_analyze_report entry of PYTEST_PLUGINS write the
#: phase's Analyze report. pytest reads them once, at startup.
_CORE_SCOPE_ENV = ("PYTEST_ADDOPTS", "L9_ANALYZE_REPORT")
_CORE_REPORT_PLUGIN = "l9_analyze_report"


@pytest.fixture(autouse=True)
def _no_inherited_core_test_scope(monkeypatch: pytest.MonkeyPatch) -> None:
    """A nested pytest a test spawns never inherits Core's scope or report.

    Tests that run ``python -m pytest <file>`` in a subprocess inherited
    PYTEST_ADDOPTS, so the nested run also collected every file Core selected for
    the parent and ran them serially: test_auditor_contribution_publication and
    test_w1_commissioning hit the 300 s timeout in Core run 49135325579 (job
    151147644147) while passing in 1.5 s without the scope. The inherited
    PYTEST_PLUGINS and L9_ANALYZE_REPORT would also have the nested run write the
    parent phase's Analyze report. The parent consumed all three at startup, so
    removing them here changes only what subprocesses inherit; a test that wants
    them sets them itself.
    """
    for name in _CORE_SCOPE_ENV:
        monkeypatch.delenv(name, raising=False)
    plugins = os.environ.get("PYTEST_PLUGINS")
    if plugins is not None:
        kept = [p for p in plugins.split(",") if p.strip() and p.strip() != _CORE_REPORT_PLUGIN]
        if kept:
            monkeypatch.setenv("PYTEST_PLUGINS", ",".join(kept))
        else:
            monkeypatch.delenv("PYTEST_PLUGINS")


# --- tests of an optional consumer (2026-12-31, lane P1-TESTS) --------------------------
#
# ops/config/python-contract.json names each optional consumer of this repository: the
# folder a suite gives as its optional_consumer_root. A test of the consumer itself says so,
# with @pytest.mark.optional_consumer or, for a whole folder, in that folder's conftest.py.
# It is skipped, with the reason, only while the consumer is uninstalled: its folder and its
# entry in the consumer manifest are both gone. While either is there the test runs, so a
# consumer that is broken or half removed fails it. A test of root governance never carries
# the marker; one that fails without the consumer has found a real dependency.

import functools  # noqa: E402 - this file is append-only
import json  # noqa: E402
from collections.abc import Callable, Iterable  # noqa: E402

_REPO = Path(__file__).resolve().parent


@functools.cache
def uninstalled_consumer() -> str | None:
    """The optional consumer's folder when it is uninstalled, else None.

    A contract or manifest that cannot be read raises: it does not show that the consumer
    is uninstalled.
    """
    import yaml  # noqa: PLC0415

    contract = json.loads((_REPO / "ops/config/python-contract.json").read_text(encoding="utf-8"))
    roots = {suite.get("optional_consumer_root") for suite in contract["suites"]} - {None}
    if not roots:
        return None
    if len(roots) > 1:
        raise pytest.UsageError(
            f"the optional_consumer marker means one consumer, the contract names {sorted(roots)}"
        )
    (root,) = roots
    folder = _REPO / root
    if folder.exists() or folder.is_symlink():
        return None
    manifest = yaml.safe_load(
        (_REPO / "environment/contracts/autonomy/MANIFEST.yaml").read_text(encoding="utf-8")
    )
    registered = (str(entry.get("canonical_path") or "") for entry in manifest["artifacts"])
    return None if any(f"{path}/".startswith(f"{root}/") for path in registered) else root


_NOT_INSTALLED = "optional consumer not installed: "


def _uninstalled_reason() -> str | None:
    root = uninstalled_consumer()
    return f"{_NOT_INSTALLED}{root} and its manifest entry" if root else None


class _UninstalledModule(pytest.Module):
    """A test file of an uninstalled consumer: skipped whole, never imported."""

    def collect(self) -> Iterable[pytest.Item | pytest.Collector]:
        pytest.skip(str(_uninstalled_reason()))


def uninstalled_module(module_path: Path, parent: pytest.Collector) -> pytest.Module | None:
    """For a folder's ``pytest_pycollect_makemodule``: a skipped module, or None to go on."""
    if uninstalled_consumer() is None:
        return None
    return _UninstalledModule.from_parent(parent, path=module_path)


def pytest_sessionstart(session: pytest.Session) -> None:
    session.config.addinivalue_line(
        "markers", "optional_consumer: tests an optional consumer; skipped while it is uninstalled"
    )


@pytest.hookimpl(trylast=True)  # after a folder's conftest.py has marked its tests
def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    marked = [item for item in items if item.get_closest_marker("optional_consumer")]
    reason = _uninstalled_reason() if marked else None
    if reason:
        for item in marked:
            item.add_marker(pytest.mark.skip(reason=reason))


@pytest.fixture
def installed_only() -> Callable[[Iterable[str]], list[str]]:
    """Drop the repository paths an uninstalled consumer owned; keep every other path.

    For a test of root governance that walks a list naming a file of the consumer. While
    the consumer is installed every path stays, so a missing file still fails the test.
    """

    def keep(paths: Iterable[str]) -> list[str]:
        root = uninstalled_consumer()
        return [path for path in paths if not (root and f"{path}/".startswith(f"{root}/"))]

    return keep


def pytest_terminal_summary(terminalreporter: pytest.TerminalReporter) -> None:
    """Say how many tests were skipped for an uninstalled consumer, without needing ``-rs``."""
    skipped = [str(report.longrepr) for report in terminalreporter.stats.get("skipped", [])]
    count = sum(_NOT_INSTALLED in text for text in skipped)
    if count:
        terminalreporter.write_line(f"{count} skipped: {_uninstalled_reason()}")
