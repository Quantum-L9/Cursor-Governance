"""Mediated, attributed byte-exact writes (lane P1-B, campaign pec-hardening-2026-12).

Spec: docs/campaigns/pec-hardening-2026-12/lanes/P1-B.md. Both directions:

* accepted: a git-sourced byte-exact write (receipt sha256 equals the blob), a
  write from a declared other repository through its verified checkout, and a
  declared generator's in-scope outputs;
* refused: a destination outside the write scope, an unknown revision, an
  undeclared repository, a checkout whose origin is not the declared one, a
  generator output outside its patterns (the refusal names the command), and a
  plain cp-style write, which the campaign mediation gate still refuses;
* E4: the rendered contract states the mediated-write rule and both operations.
"""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import os
import shutil
import signal
import subprocess
import sys
import types
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

PE_ROOT = Path(__file__).resolve().parents[2]
CONTROLLER = PE_ROOT / "core/program-execution-controller-template"
PEC = CONTROLLER / "scripts/pec.py"
TASK = "TASK-001"


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


helpers = _load("pec_mediated_writes_helpers", CONTROLLER / "scripts/tests/helpers.py")


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def _commit(repo: Path, files: dict[str, str | bytes], message: str = "add") -> str:
    for rel, content in files.items():
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(content, encoding="utf-8")
    _git(repo, "add", *files)
    _git(repo, "commit", "-q", "-m", message)
    return _git(repo, "rev-parse", "HEAD")


def pec(*args: str) -> tuple[int, dict[str, Any]]:
    """Run the controller CLI; (exit code, JSON payload)."""
    env = {**os.environ, "L9_ALLOW_PEC_DIRECT": "1"}
    completed = subprocess.run(
        [sys.executable, str(PEC), *args],
        cwd=CONTROLLER,
        text=True,
        capture_output=True,
        check=False,
        timeout=120,
        env=env,
    )
    return completed.returncode, json.loads(completed.stdout or "{}")


GENERATOR_OK = (
    "from pathlib import Path\n"
    "Path('gen').mkdir(exist_ok=True)\n"
    "Path('gen/out.txt').write_text('generated\\n')\n"
)
GENERATOR_STRAY = (
    "from pathlib import Path\n"
    "Path('gen').mkdir(exist_ok=True)\n"
    "Path('gen/out.txt').write_text('generated\\n')\n"
    "Path('stray.txt').write_text('outside\\n')\n"
)
# Ledger G P15 (A04c-r4): the three shapes a Write-only worker was refused for.
GENERATOR_GOLDENS = (
    "import json\n"
    "from pathlib import Path\n"
    "Path('goldens').mkdir(exist_ok=True)\n"
    "for name in ('a', 'b'):\n"
    "    Path(f'goldens/{name}.golden.json').write_text(json.dumps({'case': name}) + '\\n')\n"
)
GENERATOR_GOLDENS_EXTRA = GENERATOR_GOLDENS + (
    "Path('compiled').mkdir(exist_ok=True)\nPath('compiled/extra.json').write_text('{}\\n')\n"
)
GENERATOR_ZLIB = (
    "import zlib\n"
    "from pathlib import Path\n"
    "target = Path('fixtures/gen/objects/ab')\n"
    "target.mkdir(parents=True, exist_ok=True)\n"
    "(target / 'cdef').write_bytes(zlib.compress(b'blob 9\\x00line\\r\\nend'))\n"
)


def _loose_object(content: bytes) -> bytes:
    """A real zlib-compressed git loose object for `content`."""
    import zlib

    return zlib.compress(b"blob %d\x00" % len(content) + content)


#: An authority file over 20 KB with CRLF line endings: any text normalization shows.
LARGE_AUTHORITY = "".join(
    f'{{"rule": {index}, "text": "line {index}"}}\r\n' for index in range(900)
)
LOOSE_OBJECT = _loose_object(b"tree contents\r\n\x00\xff binary")

# Codex review findings on #1503: a generator that writes another generator,
# a generator that deletes, and a generator that prints to stdout.
GENERATOR_CHAIN = (
    "from pathlib import Path\n"
    "Path('gen').mkdir(exist_ok=True)\n"
    "Path('gen/next.py').write_text(\n"
    "    \"from pathlib import Path\\nPath('gen/chained.txt').write_text('chained\\\\n')\\n\"\n"
    ")\n"
)
GENERATOR_DELETE = "from pathlib import Path\nPath('gen/keep.txt').unlink()\n"
GENERATOR_DELETE_OUT_OF_SCOPE = "from pathlib import Path\nPath('authority/spec.md').unlink()\n"
STDOUT_MARKER = "generator-diagnostic-" + "".join(chr(ord("k") + i) for i in range(8))
# Auditor findings on #1503: writes git status cannot see.
GENERATOR_IGNORED_IN_SCOPE = (
    "from pathlib import Path\n"
    "Path('gen').mkdir(exist_ok=True)\n"
    "Path('gen/out.cache').write_text('cached\\n')\n"
)
GENERATOR_IGNORED_OUT_OF_SCOPE = (
    "from pathlib import Path\n"
    "Path('build').mkdir(exist_ok=True)\n"
    "Path('build/out.o').write_text('object\\n')\n"
)
GENERATOR_WRITES_HOME = (
    "import os\nfrom pathlib import Path\n"
    "Path(os.environ['HOME'], 'leaked.txt').write_text('outside\\n')\n"
)
GENERATOR_LEAVES_TMP = "import tempfile\nhandle, _name = tempfile.mkstemp(suffix='.leftover')\n"
GENERATOR_LOUD = (
    "from pathlib import Path\n"
    "Path('gen').mkdir(exist_ok=True)\n"
    "Path('gen/loud.txt').write_text('loud\\n')\n"
    f"print({STDOUT_MARKER!r})\n"
)
# PEC-GENERATORS-2 [M-118]: a pip/uv-backed generator leaves cache residue in its
# private HOME (pip's http-v2 cache, uv's cache, other XDG caches) beside its output.
GENERATOR_PIP_CACHE = (
    "import os\nfrom pathlib import Path\n"
    "Path('gen').mkdir(exist_ok=True)\n"
    "Path('gen/pip.txt').write_text('built with pip\\n')\n"
    "home = os.environ['HOME']\n"
    "for root in (\n"
    "    os.environ.get('PIP_CACHE_DIR') or os.path.join(home, '.cache', 'pip'),\n"
    "    os.environ.get('UV_CACHE_DIR') or os.path.join(home, '.cache', 'uv'),\n"
    "    os.path.join(os.environ.get('XDG_CACHE_HOME') or os.path.join(home, '.cache'), 'tool'),\n"
    "):\n"
    "    leaf = Path(root, 'http-v2', 'a', 'b', 'c')\n"
    "    leaf.mkdir(parents=True, exist_ok=True)\n"
    "    (leaf / 'entry.body').write_bytes(b'cached response')\n"
)
# A refused run that touched every kind of worktree path before it was refused.
GENERATOR_MESSY = (
    "from pathlib import Path\n"
    "Path('gen/deep/x').mkdir(parents=True, exist_ok=True)\n"
    "Path('gen/deep/x/new.txt').write_text('new\\n')\n"
    "Path('gen/pre.txt').write_text('rewritten\\n')\n"
    "Path('gen/keep.txt').unlink()\n"
    "Path('authority/spec.md').write_text('clobbered\\n')\n"
    "Path('stray.txt').write_text('outside\\n')\n"
)


#: The built campaign, once per test process; empty until a build is complete.
_BUILT: dict[str, Any] = {}


def _build_started(tmp_path: Path) -> dict[str, Any]:
    """A started task whose contract declares a git source and its generators."""
    blueprint = helpers.make_blueprint(tmp_path / "blueprint")
    repo = helpers.make_repo(tmp_path / "repo")
    base = _commit(
        repo,
        {
            "authority/spec.md": "# authority\nbyte exact é\n",
            "authority/large.json": LARGE_AUTHORITY.encode("utf-8"),
            "fixtures/objects/12/3456": LOOSE_OBJECT,
            "tools/gen_ok.py": GENERATOR_OK,
            "tools/gen_stray.py": GENERATOR_STRAY,
            "tools/gen_goldens.py": GENERATOR_GOLDENS,
            "tools/gen_goldens_extra.py": GENERATOR_GOLDENS_EXTRA,
            "tools/gen_zlib.py": GENERATOR_ZLIB,
            "tools/gen_chain.py": GENERATOR_CHAIN,
            "tools/gen_delete.py": GENERATOR_DELETE,
            "tools/gen_delete_out.py": GENERATOR_DELETE_OUT_OF_SCOPE,
            "tools/gen_loud.py": GENERATOR_LOUD,
            "gen/keep.txt": "tracked\n",
            ".gitignore": "*.cache\nbuild/\n",
            "tools/gen_ignored_in.py": GENERATOR_IGNORED_IN_SCOPE,
            "tools/gen_ignored_out.py": GENERATOR_IGNORED_OUT_OF_SCOPE,
            "tools/gen_home.py": GENERATOR_WRITES_HOME,
            "tools/gen_tmp.py": GENERATOR_LEAVES_TMP,
            "tools/gen_pip_cache.py": GENERATOR_PIP_CACHE,
            "tools/gen_messy.py": GENERATOR_MESSY,
        },
    )
    workspace = tmp_path / "runtime"
    helpers.run_cli("bootstrap", "--workspace", str(workspace), "--blueprint", str(blueprint))
    helpers.run_cli("reconcile", "--workspace", str(workspace), "--repository", f"repo-a={repo}")
    contract = helpers.source_contract(TASK, "docs/result.txt")
    contract["writable_paths"] = [
        "docs/result.txt",
        "docs/copied.md",
        "vendor/**",
        "gen/**",
        "goldens/**",
        "compiled/**",
        "fixtures/**",
    ]
    contract["git_sources"] = [{"repository_id": "acme/authority"}]
    contract["generators"] = [
        {"command": "python3 tools/gen_ok.py", "outputs": ["gen/**"]},
        {"command": "python3 tools/gen_stray.py", "outputs": ["gen/**"]},
        {"command": "python3 tools/gen_goldens.py", "outputs": ["goldens/**"]},
        {"command": "python3 tools/gen_goldens_extra.py", "outputs": ["goldens/**"]},
        {"command": "python3 tools/gen_zlib.py", "outputs": ["fixtures/gen/**"]},
        {"command": "python3 tools/gen_chain.py", "outputs": ["gen/**"]},  # 5
        {"command": "python3 gen/next.py", "outputs": ["gen/**"]},  # 6
        {"command": "python3 tools/gen_delete.py", "outputs": ["gen/**"]},  # 7
        {"command": "python3 tools/gen_delete_out.py", "outputs": ["gen/**"]},  # 8
        {"command": "python3 tools/gen_loud.py", "outputs": ["gen/**"]},  # 9
        {"command": "python3 tools/gen_ignored_in.py", "outputs": ["gen/**"]},  # 10
        {"command": "python3 tools/gen_ignored_out.py", "outputs": ["gen/**"]},  # 11
        {"command": "python3 tools/gen_home.py", "outputs": ["gen/**"]},  # 12
        {"command": "python3 tools/gen_tmp.py", "outputs": ["gen/**"]},  # 13
        {"command": "python3 tools/gen_pip_cache.py", "outputs": ["gen/**"]},  # 14
        {"command": "python3 tools/gen_messy.py", "outputs": ["gen/**"]},  # 15
    ]
    source = helpers.write_json(tmp_path / "source.json", contract)
    helpers.run_cli(
        "register-contract",
        TASK,
        "--workspace",
        str(workspace),
        "--file",
        str(source),
        "--actor",
        "operator",
    )
    helpers.run_cli("claim", TASK, "--workspace", str(workspace), "--holder", "worker")
    prepared = helpers.run_cli("prepare", TASK, "--workspace", str(workspace))
    rendered = helpers.run_cli("render-contract", TASK, "--workspace", str(workspace))
    helpers.run_cli("start", TASK, "--workspace", str(workspace), "--actor", "worker")
    return {
        "repo": repo,
        "workspace": workspace,
        "worktree": Path(prepared["worktree"]),
        "base": base,
        "rendered": rendered,
        "tmp": tmp_path,
    }


def _stop_processes_in(root: Path) -> None:
    """Stop what a test left running in its copy: the next test uses the same path."""
    for entry in Path("/proc").glob("[0-9]*"):
        try:
            if Path(os.readlink(entry / "cwd")).is_relative_to(root):
                os.kill(int(entry.name), signal.SIGKILL)
        except OSError:  # it ended by itself, or belongs to somebody else
            continue


@pytest.fixture
def started(tmp_path_factory: pytest.TempPathFactory) -> Iterator[dict[str, Any]]:
    """The started task of `_build_started`, as a fresh copy for each test.

    Building it takes seven controller starts, so it is built once and kept in `clean`.
    Every test gets a whole new copy at the one path it was built at, because git and the
    campaign record store absolute paths. A failed build is not kept: each test that needs
    it builds again and fails with the build's own error.
    """
    if not _BUILT:
        home = tmp_path_factory.mktemp("started")
        built = _build_started(home / "live")
        shutil.copytree(home / "live", home / "clean", symlinks=True)
        _BUILT.update(built)
    live: Path = _BUILT["tmp"]
    # Removed before the copy, not after the test: a test that was stopped leaves nothing either.
    if live.exists():
        shutil.rmtree(live)
    shutil.copytree(live.with_name("clean"), live, symlinks=True)
    with patch.dict(os.environ):
        yield copy.deepcopy(_BUILT)
    _stop_processes_in(live)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# --------------------------------------------------------------------------- write-from-git


def test_git_write_is_byte_exact_with_a_receipt(started: dict[str, Any]) -> None:
    code, receipt = pec(
        "write-from-git",
        TASK,
        "--workspace",
        str(started["workspace"]),
        "--source",
        f"git:repo-a@{started['base']}:authority/spec.md",
        "--dest",
        "docs/copied.md",
    )
    assert code == 0, receipt
    written = started["worktree"] / "docs/copied.md"
    blob = subprocess.run(
        [
            "git",
            "-C",
            str(started["repo"]),
            "cat-file",
            "blob",
            f"{started['base']}:authority/spec.md",
        ],
        check=True,
        capture_output=True,
    ).stdout
    assert written.read_bytes() == blob
    assert receipt["dest_sha256"] == hashlib.sha256(blob).hexdigest() == _sha256(written)
    assert receipt["source"]["rev_sha"] == started["base"]
    assert receipt["source"]["blob_sha"] == _git(
        started["repo"], "rev-parse", f"{started['base']}:authority/spec.md"
    )
    assert receipt["task_id"] == TASK and receipt["dest"] == "docs/copied.md"
    code, attributions = pec("attributions", TASK, "--workspace", str(started["workspace"]))
    assert code == 0, attributions
    assert [item["path"] for item in attributions["attributed"]] == ["docs/copied.md"]


def test_a_file_changed_after_the_write_is_no_longer_attributed(started: dict[str, Any]) -> None:
    pec(
        "write-from-git",
        TASK,
        "--workspace",
        str(started["workspace"]),
        "--source",
        f"git:repo-a@{started['base']}:authority/spec.md",
        "--dest",
        "docs/copied.md",
    )
    (started["worktree"] / "docs/copied.md").write_text("tampered\n", encoding="utf-8")
    _code, attributions = pec("attributions", TASK, "--workspace", str(started["workspace"]))
    assert attributions["attributed"] == []
    assert [item["path"] for item in attributions["stale"]] == ["docs/copied.md"]


@pytest.mark.parametrize(
    ("source", "dest", "code_name"),
    [
        ("git:repo-a@{base}:authority/spec.md", "outside/spec.md", "MEDIATED_WRITE_OUT_OF_SCOPE"),
        (
            "git:repo-a@no-such-rev:authority/spec.md",
            "docs/copied.md",
            "MEDIATED_WRITE_REV_UNKNOWN",
        ),
        (
            "git:other/repo@{base}:authority/spec.md",
            "docs/copied.md",
            "MEDIATED_WRITE_SOURCE_UNDECLARED",
        ),
        ("git:repo-a@{base}:missing.md", "docs/copied.md", "MEDIATED_WRITE_SOURCE_PATH_UNKNOWN"),
    ],
)
def test_git_write_refusals(
    started: dict[str, Any], source: str, dest: str, code_name: str
) -> None:
    code, payload = pec(
        "write-from-git",
        TASK,
        "--workspace",
        str(started["workspace"]),
        "--source",
        source.format(base=started["base"]),
        "--dest",
        dest,
    )
    assert code != 0
    assert payload["error"].startswith(code_name), payload
    assert not (started["worktree"] / dest).exists()


def _authority_clone(tmp: Path, origin: str) -> tuple[Path, str]:
    clone = helpers.make_repo(tmp / f"authority-{abs(hash(origin))}")
    rev = _commit(clone, {"policy/rules.yaml": "rules: [a, b]\n"})
    _git(clone, "remote", "add", "origin", origin)
    return clone, rev


def test_declared_repository_needs_its_own_verified_checkout(started: dict[str, Any]) -> None:
    clone, rev = _authority_clone(started["tmp"], "https://github.com/acme/authority.git")
    base_args = [
        "write-from-git",
        TASK,
        "--workspace",
        str(started["workspace"]),
        "--source",
        f"git:acme/authority@{rev}:policy/rules.yaml",
        "--dest",
        "vendor/rules.yaml",
    ]
    code, payload = pec(*base_args)
    assert code != 0 and payload["error"].startswith("MEDIATED_WRITE_SOURCE_CHECKOUT_REQUIRED")
    code, receipt = pec(*base_args, "--source-checkout", str(clone))
    assert code == 0, receipt
    assert (started["worktree"] / "vendor/rules.yaml").read_text() == "rules: [a, b]\n"
    impostor, impostor_rev = _authority_clone(
        started["tmp"], "https://github.com/evil/authority.git"
    )
    code, payload = pec(
        "write-from-git",
        TASK,
        "--workspace",
        str(started["workspace"]),
        "--source",
        f"git:acme/authority@{impostor_rev}:policy/rules.yaml",
        "--dest",
        "vendor/other.yaml",
        "--source-checkout",
        str(impostor),
    )
    assert code != 0 and payload["error"].startswith("MEDIATED_WRITE_SOURCE_IDENTITY")


# --------------------------------------------------------------------------- generators


def test_declared_generator_outputs_are_attributed(started: dict[str, Any]) -> None:
    code, record = pec(
        "run-generator", TASK, "--workspace", str(started["workspace"]), "--generator", "0"
    )
    assert code == 0, record
    assert [item["path"] for item in record["outputs"]] == ["gen/out.txt"]
    assert record["script"]["provenance"] == "base_tree"
    _code, attributions = pec("attributions", TASK, "--workspace", str(started["workspace"]))
    assert attributions["attributed"] == [
        {"path": "gen/out.txt", "writer": "python3 tools/gen_ok.py", "requires_mediation": []}
    ]


def test_a_generated_file_changed_after_its_generator_ran_is_stale(
    started: dict[str, Any],
) -> None:
    code, record = pec(
        "run-generator", TASK, "--workspace", str(started["workspace"]), "--generator", "0"
    )
    assert code == 0, record
    (started["worktree"] / "gen/out.txt").write_text("changed by hand\n", encoding="utf-8")
    _code, attributions = pec("attributions", TASK, "--workspace", str(started["workspace"]))
    assert attributions["attributed"] == []
    assert attributions["stale"] == [
        {
            "path": "gen/out.txt",
            "writer": "python3 tools/gen_ok.py",
            "reason": "changed since generated",
        }
    ]


def test_generator_output_outside_its_patterns_is_refused_naming_the_command(
    started: dict[str, Any],
) -> None:
    code, payload = pec(
        "run-generator", TASK, "--workspace", str(started["workspace"]), "--generator", "1"
    )
    assert code != 0
    assert payload["error"].startswith("GENERATOR_REFUSED")
    assert "python3 tools/gen_stray.py" in payload["error"] and "stray.txt" in payload["error"]
    _code, attributions = pec("attributions", TASK, "--workspace", str(started["workspace"]))
    assert attributions["attributed"] == []
    assert {"path": "stray.txt", "writer": "python3 tools/gen_stray.py"}.items() <= next(
        item for item in attributions["refused"] if item["path"] == "stray.txt"
    ).items()


def test_undeclared_generator_index_is_refused(started: dict[str, Any]) -> None:
    code, payload = pec(
        "run-generator", TASK, "--workspace", str(started["workspace"]), "--generator", "99"
    )
    assert code != 0 and payload["error"].startswith("GENERATOR_UNDECLARED")


def test_a_generator_script_written_in_the_window_needs_mediation(
    started: dict[str, Any],
) -> None:
    script = started["worktree"] / "tools/gen_ok.py"
    script.write_text(GENERATOR_OK + "# edited in the window\n", encoding="utf-8")
    code, record = pec(
        "run-generator", TASK, "--workspace", str(started["workspace"]), "--generator", "0"
    )
    assert code == 0, record
    assert record["script"]["provenance"] == "worktree_change"
    _code, attributions = pec("attributions", TASK, "--workspace", str(started["workspace"]))
    assert attributions["attributed"][0]["requires_mediation"] == ["tools/gen_ok.py"]


# --------------------------------------------------------------------------- the gate


class _StubGrants:
    """The real grant accounting, with the hook's decision store replaced."""

    def __init__(self, hook_paths: set[str], shell_commands: list[str] = ()) -> None:
        self.module = _load(
            "pec_mediated_writes_grant",
            PE_ROOT / "integrations/autonomy-control-plane/grant.py",
        )
        self.module.authorized_resources = lambda grant, capability=None, phase=None: set(
            hook_paths
        )
        self.module.lease_decisions = lambda grant, capability=None, **_: [
            {"metadata_json": json.dumps({"command": command})} for command in shell_commands
        ]


@pytest.fixture
def campaign() -> Any:
    return _load("pec_mediated_writes_campaign", PE_ROOT / "scripts/run_campaign.py")


def _unit(campaign: Any, started: dict[str, Any], baseline: dict[str, str]) -> dict[str, Any]:
    return {
        "task_id": TASK,
        "worktree": str(started["worktree"]),
        "grant": {"lease_id": "LEASE-TEST"},
        "pre_dispatch_baseline": baseline,
    }


def test_gate_counts_attributed_writes_and_still_refuses_a_plain_copy(
    started: dict[str, Any], campaign: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    baseline = campaign.worktree_effect_baseline(started["worktree"])
    pec(
        "write-from-git",
        TASK,
        "--workspace",
        str(started["workspace"]),
        "--source",
        f"git:repo-a@{started['base']}:authority/spec.md",
        "--dest",
        "docs/copied.md",
    )
    # A plain cp-style write: no hook decision, no receipt.
    (started["worktree"] / "docs/result.txt").write_text("ok\n", encoding="utf-8")
    stub = _StubGrants(hook_paths=set(), shell_commands=["cp authority/spec.md docs/result.txt"])
    monkeypatch.setattr(campaign, "_grant_module", lambda: stub.module)
    with pytest.raises(campaign.CampaignError) as refused:
        campaign._require_mediated_effects(
            _unit(campaign, started, baseline), trace=None, workspace=started["workspace"]
        )
    message = str(refused.value)
    assert '"docs/result.txt"' in message and '["docs/result.txt"]' in message
    assert "cp authority/spec.md docs/result.txt" in message
    # The same plain write, now authorized by the hook: accepted, and the
    # attributed copy is accepted with it.
    stub = _StubGrants(hook_paths={"docs/result.txt"})
    monkeypatch.setattr(campaign, "_grant_module", lambda: stub.module)
    changed = campaign._require_mediated_effects(
        _unit(campaign, started, baseline), trace=None, workspace=started["workspace"]
    )
    assert sorted(changed) == ["docs/copied.md", "docs/result.txt"]


def test_gate_names_the_generator_that_wrote_a_refused_path(
    started: dict[str, Any], campaign: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """PEC-GENERATORS-2 [M-118]: a refused run is restored, so its output reaches the
    gate only when it appears again unmediated. The gate still names the generator its
    ledger refusal recorded for that path."""
    worktree = started["worktree"]
    baseline = campaign.worktree_effect_baseline(worktree)
    code, payload = pec(
        "run-generator", TASK, "--workspace", str(started["workspace"]), "--generator", "1"
    )
    assert code != 0 and not (worktree / "stray.txt").exists(), payload
    (worktree / "stray.txt").write_text("outside\n")  # a plain, unmediated re-write
    stub = _StubGrants(hook_paths=set())
    monkeypatch.setattr(campaign, "_grant_module", lambda: stub.module)
    with pytest.raises(campaign.CampaignError) as refused:
        campaign._require_mediated_effects(
            _unit(campaign, started, baseline), trace=None, workspace=started["workspace"]
        )
    assert "python3 tools/gen_stray.py" in str(refused.value)


def test_an_ignored_file_a_refused_run_rewrote_is_named_not_restored(
    started: dict[str, Any],
) -> None:
    """Ignored files are stat-fingerprinted, never snapshotted: one a refused run
    rewrote cannot be restored, and the refusal says so by name."""
    worktree = started["worktree"]
    (worktree / "build").mkdir(exist_ok=True)
    (worktree / "build/out.o").write_text("the worker's ignored build output\n")
    code, payload = pec(
        "run-generator", TASK, "--workspace", str(started["workspace"]), "--generator", "11"
    )
    assert code != 0 and "NOT restored: ['build/out.o']" in payload["error"], payload


def test_gate_passes_once_a_refused_run_is_restored(
    started: dict[str, Any], campaign: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """PEC-GENERATORS-2 [M-118]: the refused outputs are gone, so nothing is left for
    the gate to count as an unmediated write."""
    baseline = campaign.worktree_effect_baseline(started["worktree"])
    code, _payload = pec(
        "run-generator", TASK, "--workspace", str(started["workspace"]), "--generator", "1"
    )
    assert code != 0
    stub = _StubGrants(hook_paths=set())
    monkeypatch.setattr(campaign, "_grant_module", lambda: stub.module)
    campaign._require_mediated_effects(
        _unit(campaign, started, baseline), trace=None, workspace=started["workspace"]
    )


def test_gate_refuses_generator_outputs_whose_script_was_not_mediated(
    started: dict[str, Any], campaign: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    baseline = campaign.worktree_effect_baseline(started["worktree"])
    (started["worktree"] / "tools/gen_ok.py").write_text(
        GENERATOR_OK + "# edited\n", encoding="utf-8"
    )
    pec("run-generator", TASK, "--workspace", str(started["workspace"]), "--generator", "0")
    stub = _StubGrants(hook_paths=set())
    monkeypatch.setattr(campaign, "_grant_module", lambda: stub.module)
    with pytest.raises(campaign.CampaignError) as refused:
        campaign._require_mediated_effects(
            _unit(campaign, started, baseline), trace=None, workspace=started["workspace"]
        )
    assert "gen/out.txt" in str(refused.value) and "tools/gen_ok.py" in str(refused.value)
    stub = _StubGrants(hook_paths={"tools/gen_ok.py"})
    monkeypatch.setattr(campaign, "_grant_module", lambda: stub.module)
    changed = campaign._require_mediated_effects(
        _unit(campaign, started, baseline), trace=None, workspace=started["workspace"]
    )
    assert sorted(changed) == ["gen/out.txt", "tools/gen_ok.py"]


# --------------------------------------------------------------------------- E4


def test_rendered_contract_states_the_mediated_write_rule(started: dict[str, Any]) -> None:
    contract = json.loads(Path(started["rendered"]["contract"]).read_text(encoding="utf-8"))
    terms = contract["mediated_writes"]
    assert "unmediated write" in terms["rule"] and "write-from-git" in terms["rule"]
    operations = [item["operation"] for item in terms["operations"]]
    assert operations == ["write-from-git"] + ["run-generator"] * len(contract["generators"])
    assert f"write-from-git {TASK} --workspace" in terms["operations"][0]["command"]
    assert terms["operations"][1]["runs"] == "python3 tools/gen_ok.py"
    brief = Path(started["rendered"]["worker_brief"]).read_text(encoding="utf-8")
    assert "Mediated writes:" in brief and "run-generator" in brief


def test_source_contract_rejects_a_malformed_generator(tmp_path: Path) -> None:
    blueprint = helpers.make_blueprint(tmp_path / "blueprint")
    repo = helpers.make_repo(tmp_path / "repo")
    workspace = tmp_path / "runtime"
    helpers.run_cli("bootstrap", "--workspace", str(workspace), "--blueprint", str(blueprint))
    helpers.run_cli("reconcile", "--workspace", str(workspace), "--repository", f"repo-a={repo}")
    contract = helpers.source_contract(TASK, "docs/result.txt")
    contract["generators"] = [{"command": "python3 tools/gen.py"}]
    source = helpers.write_json(tmp_path / "bad.json", contract)
    code, payload = pec(
        "register-contract",
        TASK,
        "--workspace",
        str(workspace),
        "--file",
        str(source),
        "--actor",
        "operator",
    )
    assert code != 0 and "generators[0]" in payload["error"]


# ------------------------------------------------------- E4: the hook records the command


@pytest.fixture
def authority() -> Any:
    return _load(
        "pec_mediated_writes_program_authority",
        PE_ROOT / "integrations/autonomy-control-plane/program_authority.py",
    )


def test_recorded_shell_command_is_redacted_and_capped(authority: Any) -> None:
    assert authority.recorded_shell_command("python3 tests/_a04b_helper.py") == (
        "python3 tests/_a04b_helper.py"
    )
    # A fake token, assembled at runtime so no credential-shaped literal sits in
    # the source for the secret scanner to report.
    fake_token = "".join(chr(ord("a") + index) for index in range(26))
    redacted = authority.recorded_shell_command(
        "curl -H 'Authorization: " + "Bearer " + fake_token + "' https://example.invalid"
    )
    assert fake_token not in redacted and "<redacted>" in redacted
    fake_value = "not" + "-a-real-value-" + str(123)
    assert fake_value not in authority.recorded_shell_command(f"API_KEY={fake_value} make")
    capped = authority.recorded_shell_command("x" * 5000)
    assert len(capped) == authority.RECORDED_COMMAND_LIMIT
    assert authority.recorded_shell_command("   ") is None
    assert authority.recorded_shell_command(None) is None


def test_a_shell_decision_records_its_command_and_a_write_does_not(authority: Any) -> None:
    authorizer = object.__new__(authority.ProgramBoundEffectAuthorizer)
    authorizer.authority = {"task_id": TASK}

    class Parent:
        lease_id = "LEASE-1"

    shell = authorizer._effect_metadata(
        Parent(), tool_name="Bash", arguments={"command": "python3 tests/_a04b_helper.py"}
    )
    assert shell["command"] == "python3 tests/_a04b_helper.py"
    assert shell["authorization_phase"] == authority.AUTHORIZATION_PHASE_EFFECT
    write = authorizer._effect_metadata(
        Parent(), tool_name="Write", arguments={"file_path": "a.py", "content": "x"}
    )
    assert "command" not in write


# ------------------------------------------------------- campaign source to task card


def test_campaign_source_carries_generators_and_git_sources_to_the_task_card(
    tmp_path: Path,
) -> None:
    import yaml

    compiler = _load("pec_mediated_writes_compiler", PE_ROOT / "scripts/compile_campaign_source.py")
    validator = _load(
        "pec_mediated_writes_blueprint_validator",
        PE_ROOT / "core/program-execution-blueprint-template/scripts/validate_blueprint.py",
    )
    fixture = PE_ROOT / "campaigns/bounded-replanning-v1/CAMPAIGN_SOURCE.yaml"
    source = yaml.safe_load(fixture.read_text(encoding="utf-8"))
    for index, task in enumerate(source["tasks"], start=1):
        if not task.get("paths") and not task.get("outputs"):
            task["paths"] = [f"docs/program-execution/notes/task-{index:03d}.md"]
    declared = source["tasks"][0]
    declared["git_sources"] = [{"repository_id": "acme/authority"}]
    declared["generators"] = [
        {"command": "python3 tools/gen.py", "outputs": ["docs/program-execution/notes/**"]}
    ]
    path = tmp_path / "CAMPAIGN_SOURCE.yaml"
    path.write_text(yaml.safe_dump(source, sort_keys=False), encoding="utf-8")
    proof = tmp_path / "stack-proof.json"
    proof.write_text(
        json.dumps(
            {
                "schema": "l9.program-execution.stack-proof.v1",
                "campaign_id": "bounded-replanning-v1",
                "status": "pass",
                "tools": [],
                "fetched_at": "2026-08-16T00:00:00Z",
                "validator": {"ok": True, "errors": []},
            }
        ),
        encoding="utf-8",
    )
    target = tmp_path / "blueprint"
    compiler.compile_source(path, target, stack_proof=proof)
    cards = yaml.safe_load((target / "TASK_CARDS.yaml").read_text(encoding="utf-8"))["tasks"]
    card = next(item for item in cards if item["id"] == declared["id"])
    assert card["git_sources"] == [{"repository_id": "acme/authority"}]
    assert card["generators"] == declared["generators"]
    assert all("generators" not in item for item in cards if item["id"] != declared["id"])
    assert validator.validate(target, "template") == []


# ------------------------------------------------------- ledger G P15 (A04c-r4)


def _blob_bytes(repo: Path, rev: str, path: str) -> bytes:
    return subprocess.run(
        ["git", "-C", str(repo), "cat-file", "blob", f"{rev}:{path}"],
        check=True,
        capture_output=True,
    ).stdout


def test_p15a_large_authority_file_is_copied_byte_exactly(started: dict[str, Any]) -> None:
    """(a) a replay copy over 20 KB: sha256 equals the blob's, CRLF intact."""
    blob = _blob_bytes(started["repo"], started["base"], "authority/large.json")
    assert len(blob) > 20_000 and b"\r\n" in blob
    code, receipt = pec(
        "write-from-git",
        TASK,
        "--workspace",
        str(started["workspace"]),
        "--source",
        f"git:repo-a@{started['base']}:authority/large.json",
        "--dest",
        "vendor/authority/large.json",
    )
    assert code == 0, receipt
    written = (started["worktree"] / "vendor/authority/large.json").read_bytes()
    assert written == blob
    assert receipt["dest_sha256"] == hashlib.sha256(blob).hexdigest()
    # Undeclared counterpart: the same copy outside the write scope is refused.
    code, payload = pec(
        "write-from-git",
        TASK,
        "--workspace",
        str(started["workspace"]),
        "--source",
        f"git:repo-a@{started['base']}:authority/large.json",
        "--dest",
        "authority-copy/large.json",
    )
    assert code != 0 and payload["error"].startswith("MEDIATED_WRITE_OUT_OF_SCOPE")


def test_p15b_generated_goldens_are_attributed_and_an_extra_output_is_refused(
    started: dict[str, Any],
) -> None:
    """(b) compiled goldens through a declared generator; an undeclared extra is refused."""
    code, record = pec(
        "run-generator", TASK, "--workspace", str(started["workspace"]), "--generator", "2"
    )
    assert code == 0, record
    assert [item["path"] for item in record["outputs"]] == [
        "goldens/a.golden.json",
        "goldens/b.golden.json",
    ]
    for item in record["outputs"]:
        assert item["sha256"] == _sha256(started["worktree"] / item["path"])
    # Undeclared counterpart: compiled/extra.json is in the write scope but not
    # in the generator's declared outputs, so the run is refused and named.
    code, payload = pec(
        "run-generator", TASK, "--workspace", str(started["workspace"]), "--generator", "3"
    )
    assert code != 0 and payload["error"].startswith("GENERATOR_REFUSED")
    assert "python3 tools/gen_goldens_extra.py" in payload["error"]
    assert "compiled/extra.json" in payload["error"]


def test_p15c_binary_zlib_object_fixtures_are_written_byte_exactly(
    started: dict[str, Any],
) -> None:
    """(c) zlib git-object fixtures, from git and from a generator, never normalized."""
    import zlib

    code, receipt = pec(
        "write-from-git",
        TASK,
        "--workspace",
        str(started["workspace"]),
        "--source",
        f"git:repo-a@{started['base']}:fixtures/objects/12/3456",
        "--dest",
        "fixtures/replay/objects/12/3456",
    )
    assert code == 0, receipt
    copied = (started["worktree"] / "fixtures/replay/objects/12/3456").read_bytes()
    assert copied == LOOSE_OBJECT
    assert receipt["dest_sha256"] == hashlib.sha256(LOOSE_OBJECT).hexdigest()
    assert zlib.decompress(copied).startswith(b"blob ")
    code, record = pec(
        "run-generator", TASK, "--workspace", str(started["workspace"]), "--generator", "4"
    )
    assert code == 0, record
    generated = (started["worktree"] / "fixtures/gen/objects/ab/cdef").read_bytes()
    assert zlib.decompress(generated) == b"blob 9\x00line\r\nend"
    assert record["outputs"] == [
        {"path": "fixtures/gen/objects/ab/cdef", "sha256": hashlib.sha256(generated).hexdigest()}
    ]
    # Undeclared counterpart: a binary fixture outside the write scope is refused.
    code, payload = pec(
        "write-from-git",
        TASK,
        "--workspace",
        str(started["workspace"]),
        "--source",
        f"git:repo-a@{started['base']}:fixtures/objects/12/3456",
        "--dest",
        "objects/12/3456",
    )
    assert code != 0 and payload["error"].startswith("MEDIATED_WRITE_OUT_OF_SCOPE")


def test_p15_plain_copies_of_each_shape_are_still_refused_by_the_gate(
    started: dict[str, Any], campaign: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The protection stays: the same bytes written by a plain copy are unmediated."""
    import shutil

    baseline = campaign.worktree_effect_baseline(started["worktree"])
    for args in (
        ("authority/large.json", "vendor/authority/large.json"),
        ("fixtures/objects/12/3456", "fixtures/replay/objects/12/3456"),
    ):
        pec(
            "write-from-git",
            TASK,
            "--workspace",
            str(started["workspace"]),
            "--source",
            f"git:repo-a@{started['base']}:{args[0]}",
            "--dest",
            args[1],
        )
    pec("run-generator", TASK, "--workspace", str(started["workspace"]), "--generator", "2")
    worktree = started["worktree"]
    (worktree / "vendor/copied").mkdir(parents=True)
    shutil.copyfile(worktree / "authority/large.json", worktree / "vendor/copied/large.json")
    shutil.copyfile(worktree / "fixtures/objects/12/3456", worktree / "fixtures/copied-object")
    (worktree / "goldens/c.golden.json").write_text('{"case": "c"}\n', encoding="utf-8")
    stub = _StubGrants(hook_paths=set())
    monkeypatch.setattr(campaign, "_grant_module", lambda: stub.module)
    with pytest.raises(campaign.CampaignError) as refused:
        campaign._require_mediated_effects(
            _unit(campaign, started, baseline), trace=None, workspace=started["workspace"]
        )
    unmediated = json.loads(str(refused.value).split("root authorization: ", 1)[1].split(";")[0])
    assert unmediated == [
        "fixtures/copied-object",
        "goldens/c.golden.json",
        "vendor/copied/large.json",
    ]


# ------------------------------------------------- Codex review findings (#1503)


def test_a_rendered_contract_edited_on_disk_is_refused(started: dict[str, Any]) -> None:
    """The digest is recomputed: keeping the old `contract_digest` field is not enough."""
    path = Path(started["rendered"]["contract"])
    contract = json.loads(path.read_text(encoding="utf-8"))
    contract["writable_paths"] = [*contract["writable_paths"], "elsewhere/**"]
    path.write_text(json.dumps(contract), encoding="utf-8")
    code, payload = pec(
        "write-from-git",
        TASK,
        "--workspace",
        str(started["workspace"]),
        "--source",
        f"git:repo-a@{started['base']}:authority/spec.md",
        "--dest",
        "elsewhere/spec.md",
    )
    assert code != 0 and payload["error"].startswith("MEDIATED_WRITE_CONTRACT_DRIFT"), payload
    assert not (started["worktree"] / "elsewhere/spec.md").exists()
    code, payload = pec(
        "run-generator", TASK, "--workspace", str(started["workspace"]), "--generator", "0"
    )
    assert code != 0 and payload["error"].startswith("MEDIATED_WRITE_CONTRACT_DRIFT"), payload


def test_a_generated_generator_inherits_its_producers_mediation_needs(
    started: dict[str, Any], campaign: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    worktree = started["worktree"]
    baseline = campaign.worktree_effect_baseline(worktree)
    producer = worktree / "tools/gen_chain.py"
    producer.write_text(GENERATOR_CHAIN + "# unmediated edit\n", encoding="utf-8")
    code, record = pec(
        "run-generator", TASK, "--workspace", str(started["workspace"]), "--generator", "5"
    )
    assert code == 0, record
    code, record = pec(
        "run-generator", TASK, "--workspace", str(started["workspace"]), "--generator", "6"
    )
    assert code == 0, record
    assert record["script"]["provenance"] == "mediated_write"
    assert record["script"]["requires_mediation"] == ["tools/gen_chain.py"]
    # Restore the producer and remove the intermediate script: only the chained
    # output is left, and it still depends on the unmediated producer edit.
    producer.write_text(GENERATOR_CHAIN, encoding="utf-8")
    (worktree / "gen/next.py").unlink()
    _code, attributions = pec("attributions", TASK, "--workspace", str(started["workspace"]))
    assert {
        "path": "gen/chained.txt",
        "writer": "python3 gen/next.py",
        "requires_mediation": ["tools/gen_chain.py"],
    } in attributions["attributed"]
    stub = _StubGrants(hook_paths=set())
    monkeypatch.setattr(campaign, "_grant_module", lambda: stub.module)
    with pytest.raises(campaign.CampaignError) as refused:
        campaign._require_mediated_effects(
            _unit(campaign, started, baseline), trace=None, workspace=started["workspace"]
        )
    assert "gen/chained.txt" in str(refused.value)


def _write_next_script(started: dict[str, Any], source: str) -> bytes:
    """Write gen/next.py, the script of generator 6, from git; its bytes."""
    code, receipt = pec(
        "write-from-git",
        TASK,
        "--workspace",
        str(started["workspace"]),
        "--source",
        f"git:repo-a@{started['base']}:{source}",
        "--dest",
        "gen/next.py",
    )
    assert code == 0, receipt
    return (started["worktree"] / "gen/next.py").read_bytes()


def _next_script_record(started: dict[str, Any]) -> dict[str, Any]:
    """What a run of generator 6 records about its script."""
    code, record = pec(
        "run-generator", TASK, "--workspace", str(started["workspace"]), "--generator", "6"
    )
    assert code == 0, record
    return record["script"]


def test_a_script_changed_by_hand_after_its_mediated_write_is_a_worktree_change(
    started: dict[str, Any],
) -> None:
    written = _write_next_script(started, "tools/gen_ok.py")
    changed = written + b"# changed by hand\n"
    (started["worktree"] / "gen/next.py").write_bytes(changed)
    assert _next_script_record(started) == {
        "path": "gen/next.py",
        "provenance": "worktree_change",
        "sha256": hashlib.sha256(changed).hexdigest(),
    }


def test_a_script_put_back_to_an_earlier_mediated_write_is_a_mediated_write(
    started: dict[str, Any],
) -> None:
    """The record follows the content: any mediated write of these bytes attributes them."""
    first = _write_next_script(started, "tools/gen_ok.py")
    assert _write_next_script(started, "tools/gen_loud.py") != first
    (started["worktree"] / "gen/next.py").write_bytes(first)
    assert _next_script_record(started) == {
        "path": "gen/next.py",
        "provenance": "mediated_write",
        "sha256": hashlib.sha256(first).hexdigest(),
        "requires_mediation": [],
    }


def test_a_generator_deleting_a_clean_tracked_file_is_attributed(
    started: dict[str, Any],
) -> None:
    code, record = pec(
        "run-generator", TASK, "--workspace", str(started["workspace"]), "--generator", "7"
    )
    assert code == 0, record
    assert record["outputs"] == [{"path": "gen/keep.txt", "sha256": None}]
    _code, attributions = pec("attributions", TASK, "--workspace", str(started["workspace"]))
    assert [item["path"] for item in attributions["attributed"]] == ["gen/keep.txt"]


def test_a_generator_deleting_outside_its_scope_is_refused(started: dict[str, Any]) -> None:
    code, payload = pec(
        "run-generator", TASK, "--workspace", str(started["workspace"]), "--generator", "8"
    )
    assert code != 0 and payload["error"].startswith("GENERATOR_REFUSED"), payload
    assert "python3 tools/gen_delete_out.py" in payload["error"]
    assert "authority/spec.md" in payload["error"]


def test_generator_stdout_never_enters_the_receipt_or_the_ledger(
    started: dict[str, Any],
) -> None:
    code, record = pec(
        "run-generator", TASK, "--workspace", str(started["workspace"]), "--generator", "9"
    )
    assert code == 0, record
    assert [item["path"] for item in record["outputs"]] == ["gen/loud.txt"]
    assert STDOUT_MARKER not in json.dumps(record)
    ledger = started["workspace"] / "ledger" / "events.jsonl"
    assert ledger.is_file()
    assert STDOUT_MARKER not in ledger.read_text(encoding="utf-8")


# ------------------------------------------------- auditor findings (#1503)


@pytest.fixture
def renderer() -> Any:
    # Appended, never prepended: `scripts` is a top-level name both Program
    # Execution and the repository root define (test_pe_scripts_package_binding).
    for path in (str(PE_ROOT), str(CONTROLLER / "scripts")):
        if path not in sys.path:
            sys.path.append(path)
    return _load(
        "pec_mediated_writes_renderer", PE_ROOT / "adapters/claude-code/permission_renderer.py"
    )


WORKER_PROFILE = {"allowed_actions": ["inspect", "local_write"], "denied_actions": ["push"]}


def _rendered_for_renderer(started: dict[str, Any]) -> dict[str, Any]:
    """The rendered contract, minus the fixture's inline-code validation command.

    The shared fixture validates with `python3 -c ...`, which the renderer's
    validation ceiling refuses on its own; these tests are about the mediated
    operations only.
    """
    contract = json.loads(Path(started["rendered"]["contract"]).read_text(encoding="utf-8"))
    contract["validation_commands"] = []
    return contract


def test_a_worker_is_granted_exactly_the_two_controller_operations(
    started: dict[str, Any], renderer: Any
) -> None:
    contract = _rendered_for_renderer(started)
    allowed = renderer.render_permissions(WORKER_PROFILE, contract)["allowed"]
    controller = f"python3 {PEC.resolve()}"
    workspace = str(started["workspace"])
    mediated = [grant for grant in allowed if "pec.py" in grant]
    assert f"Bash({controller} write-from-git {TASK} --workspace {workspace}:*)" in mediated
    for index in range(len(contract["generators"])):
        assert (
            f"Bash({controller} run-generator {TASK} --workspace {workspace} --generator {index})"
            in mediated
        )
    assert len(mediated) == 1 + len(contract["generators"])
    # Nothing that copies, and never a generator's own script.
    for grant in allowed:
        assert not grant.startswith(("Bash(cp", "Bash(cat", "Bash(tee", "Bash(python3 tools/"))


@pytest.mark.parametrize(
    "mutate",
    [
        lambda command: command.replace(TASK, "TASK-999"),
        lambda command: command.replace("python3 /", "python3 ./", 1),
        lambda command: command.replace("run-generator", "run-anything"),
        lambda command: command.replace("--generator 0", "--generator 99"),
        lambda command: command + " && cp a b",
    ],
)
def test_a_mediated_grant_not_bound_to_the_controller_and_task_is_refused(
    started: dict[str, Any], renderer: Any, mutate: Any
) -> None:
    contract = _rendered_for_renderer(started)
    operation = next(
        item
        for item in contract["mediated_writes"]["operations"]
        if item["command"].endswith("--generator 0")
    )
    operation["command"] = mutate(operation["command"])
    with pytest.raises(ValueError):
        renderer.render_permissions(WORKER_PROFILE, contract)


def test_a_generator_write_to_an_ignored_path_in_scope_is_attributed(
    started: dict[str, Any],
) -> None:
    code, record = pec(
        "run-generator", TASK, "--workspace", str(started["workspace"]), "--generator", "10"
    )
    assert code == 0, record
    assert [item["path"] for item in record["outputs"]] == ["gen/out.cache"]


def test_a_generator_write_to_an_ignored_path_out_of_scope_is_refused(
    started: dict[str, Any],
) -> None:
    code, payload = pec(
        "run-generator", TASK, "--workspace", str(started["workspace"]), "--generator", "11"
    )
    assert code != 0 and payload["error"].startswith("GENERATOR_REFUSED"), payload
    assert "python3 tools/gen_ignored_out.py" in payload["error"]
    assert "build/out.o" in payload["error"]


@pytest.mark.parametrize(("index", "named"), [("12", "$HOME/leaked.txt"), ("13", "$TMP/")])
def test_a_generator_write_outside_the_worktree_is_refused(
    started: dict[str, Any], index: str, named: str
) -> None:
    code, payload = pec(
        "run-generator", TASK, "--workspace", str(started["workspace"]), "--generator", index
    )
    assert code != 0 and payload["error"].startswith("GENERATOR_REFUSED"), payload
    assert named in payload["error"]


def test_a_source_checkout_serving_altered_bytes_is_refused(started: dict[str, Any]) -> None:
    clone, rev = _authority_clone(started["tmp"], "https://github.com/acme/authority.git")
    blob = _git(clone, "rev-parse", f"{rev}:policy/rules.yaml")
    loose = clone / ".git/objects" / blob[:2] / blob[2:]
    assert loose.is_file()
    import zlib

    forged = b"rules: [forged]\n"
    loose.chmod(0o644)
    loose.write_bytes(zlib.compress(b"blob %d\x00" % len(forged) + forged))
    code, payload = pec(
        "write-from-git",
        TASK,
        "--workspace",
        str(started["workspace"]),
        "--source",
        f"git:acme/authority@{rev}:policy/rules.yaml",
        "--dest",
        "vendor/rules.yaml",
        "--source-checkout",
        str(clone),
    )
    assert code != 0 and payload["error"].startswith("MEDIATED_WRITE_SOURCE_CORRUPT"), payload
    assert not (started["worktree"] / "vendor/rules.yaml").exists()


def test_every_mediated_write_refusal_code_is_in_the_taxonomy() -> None:
    import re

    reasons = _load("pec_mediated_writes_reasons", CONTROLLER / "scripts/pec/reasons.py")
    source = (CONTROLLER / "scripts/pec/controller.py").read_text(encoding="utf-8")
    emitted = set(re.findall(r'"((?:MEDIATED_WRITE|GENERATOR)_[A-Z_]+)"', source)) - {
        "MEDIATED_WRITE_ATTRIBUTED",
        "MEDIATED_WRITE_REFUSED",
    }
    assert emitted and emitted <= reasons.ALL_REASON_CODES, emitted - reasons.ALL_REASON_CODES


# ------------------------------------------- the granted prefix pins its flags (#1503)


def _pec_stderr(*args: str) -> tuple[int, str]:
    completed = subprocess.run(
        [sys.executable, str(PEC), *args],
        cwd=CONTROLLER,
        text=True,
        capture_output=True,
        check=False,
        timeout=120,
        env={**os.environ, "L9_ALLOW_PEC_DIRECT": "1"},
    )
    return completed.returncode, completed.stderr


@pytest.mark.parametrize(
    ("extra", "named"),
    [
        (["--workspace", "{ws}"], "argument --workspace: given more than once"),
        (["--works", "{ws}"], "unrecognized arguments: --works"),
        (["--dest", "docs/other.md"], "argument --dest: given more than once"),
        (["--source", "{src}"], "argument --source: given more than once"),
    ],
)
def test_a_flag_appended_to_the_granted_prefix_is_refused_by_name(
    started: dict[str, Any], extra: list[str], named: str
) -> None:
    source = f"git:repo-a@{started['base']}:authority/spec.md"
    fill = {"{ws}": str(started["workspace"]), "{src}": source}
    code, stderr = _pec_stderr(
        "write-from-git",
        TASK,
        "--workspace",
        str(started["workspace"]),
        "--source",
        source,
        "--dest",
        "docs/copied.md",
        *(fill.get(item, item) for item in extra),
    )
    assert code != 0 and named in stderr, stderr
    assert not (started["worktree"] / "docs/copied.md").exists()


def test_a_repeated_generator_index_is_refused(started: dict[str, Any]) -> None:
    code, stderr = _pec_stderr(
        "run-generator",
        TASK,
        "--workspace",
        str(started["workspace"]),
        "--generator",
        "0",
        "--generator",
        "1",
    )
    assert code != 0 and "argument --generator: given more than once" in stderr, stderr
    assert not (started["worktree"] / "gen/out.txt").exists()


def test_the_granted_prefix_with_each_flag_once_still_writes(started: dict[str, Any]) -> None:
    """The other direction: the exact granted form, each flag once, is accepted."""
    code, receipt = pec(
        "write-from-git",
        TASK,
        "--workspace",
        str(started["workspace"]),
        "--source",
        f"git:repo-a@{started['base']}:authority/spec.md",
        "--dest",
        "docs/copied.md",
    )
    assert code == 0, receipt
    assert receipt["dest"] == "docs/copied.md"


# ------------------------- the worker never inherits a PYTHONPATH (#1503, CTO answer b)


class _Resolution:
    def __init__(self, env: dict[str, str]) -> None:
        self.env = env


def _provider_with_resolution(env: dict[str, str]) -> Any:
    """The Claude provider module, its exec_env resolution replaced by ``env``."""
    for path in (str(PE_ROOT), str(CONTROLLER / "scripts")):
        if path not in sys.path:
            sys.path.append(path)
    provider = _load("pec_mediated_writes_provider", PE_ROOT / "adapters/claude-code/provider.py")
    fake = types.SimpleNamespace(
        resolve_exec_env=lambda _worktree: _Resolution(env),
        ExecEnvError=RuntimeError,
        _IMPORT_PATH_INJECTORS=("PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP", "PYTHONUSERBASE"),
    )
    provider.load_module = lambda _path, _name: fake
    return provider


def test_an_inherited_pythonpath_never_reaches_the_worker(tmp_path: Path) -> None:
    provider = _provider_with_resolution({"PATH": "/venv/bin", "VIRTUAL_ENV": "/venv"})
    inherited = {"L9_PE_PYTHON": "/venv/bin/python3", "PYTHONPATH": "/inherited/site"}
    with patch.dict(os.environ, inherited):
        overrides = provider.worker_exec_environment(tmp_path)
        merged = {**os.environ, **overrides}
    assert overrides["PYTHONPATH"] == ""
    assert merged["PYTHONPATH"] == ""
    assert overrides["VIRTUAL_ENV"] == "/venv"


def test_a_pythonpath_the_resolution_sets_is_kept(tmp_path: Path) -> None:
    """The other direction: a PYTHONPATH the resolution itself sets reaches the worker."""
    provider = _provider_with_resolution(
        {"PATH": "/venv/bin", "VIRTUAL_ENV": "/venv", "PYTHONPATH": "/resolved/src"}
    )
    inherited = {"L9_PE_PYTHON": "/venv/bin/python3", "PYTHONPATH": "/inherited/site"}
    with patch.dict(os.environ, inherited):
        overrides = provider.worker_exec_environment(tmp_path)
    assert overrides["PYTHONPATH"] == "/resolved/src"


def test_outside_a_pec_context_the_worker_environment_is_untouched(tmp_path: Path) -> None:
    provider = _provider_with_resolution({"PATH": "/venv/bin"})
    with patch.dict(os.environ, {"PYTHONPATH": "/inherited/site"}):
        os.environ.pop("L9_PE_PYTHON", None)
        assert provider.worker_exec_environment(tmp_path) == {}


# ------------------------------------------- PEC-GENERATORS-2 [M-118] (fix-first)
# Evidence: run pec-campaign_source-20261208T201059Z-c4ee65, ledger
# MEDIATED_WRITE_REFUSED. (a) pip's HOME cache residue refused every pip-backed
# generator; (b) a refused run left its worktree outputs behind, which then failed
# the task as unmediated writes.


def _tree(root: Path) -> tuple[dict[str, bytes], set[str]]:
    """Every file's bytes and every directory under the worktree, .git excluded."""
    files: dict[str, bytes] = {}
    dirs: set[str] = set()
    for path in root.rglob("*"):
        rel = path.relative_to(root).as_posix()
        if rel == ".git" or rel.startswith(".git/"):
            continue
        if path.is_dir() and not path.is_symlink():
            dirs.add(rel)
        else:
            files[rel] = path.read_bytes()
    return files, dirs


def test_a_pip_backed_generator_leaving_cache_residue_is_admitted(
    started: dict[str, Any],
) -> None:
    code, record = pec(
        "run-generator", TASK, "--workspace", str(started["workspace"]), "--generator", "14"
    )
    assert code == 0, record
    assert [item["path"] for item in record["outputs"]] == ["gen/pip.txt"]
    # The residue is discarded with the sandbox and counted, never silently.
    assert record["cache_residue_discarded"] == 3


def test_the_sandbox_points_pip_and_uv_caches_into_the_discarded_cache_root(
    tmp_path: Path,
) -> None:
    """pip and uv honour their own cache variables before XDG on every OS (macOS pip
    uses ~/Library/Caches otherwise), so the sandbox points both into the cache root
    it discards."""
    scripts = str(CONTROLLER / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    from pec import controller  # noqa: PLC0415

    probe = (
        "import os, json; json.dump({k: os.environ.get(k) for k in "
        "('HOME', 'XDG_CACHE_HOME', 'PIP_CACHE_DIR', 'UV_CACHE_DIR')}, open('env.json', 'w'))"
    )
    run = controller._run_declared_generator([sys.executable, "-c", probe], tmp_path, [])
    assert run["exit_code"] == 0 and run["outside"] == []
    seen = json.loads((tmp_path / "env.json").read_text())
    cache = seen["XDG_CACHE_HOME"]
    assert cache == f"{seen['HOME']}/.cache"
    assert seen["PIP_CACHE_DIR"] == f"{cache}/pip"
    assert seen["UV_CACHE_DIR"] == f"{cache}/uv"


def test_a_write_elsewhere_in_home_is_still_refused_beside_cache_residue(
    started: dict[str, Any],
) -> None:
    code, payload = pec(
        "run-generator", TASK, "--workspace", str(started["workspace"]), "--generator", "12"
    )
    assert code != 0 and payload["error"].startswith("GENERATOR_REFUSED"), payload
    assert "$HOME/leaked.txt" in payload["error"]


def test_a_generator_writing_an_undeclared_worktree_path_is_still_refused(
    started: dict[str, Any],
) -> None:
    code, payload = pec(
        "run-generator", TASK, "--workspace", str(started["workspace"]), "--generator", "15"
    )
    assert code != 0 and payload["error"].startswith("GENERATOR_REFUSED"), payload
    assert "stray.txt" in payload["error"] and "authority/spec.md" in payload["error"]


def test_a_refused_run_leaves_the_worktree_byte_identical(started: dict[str, Any]) -> None:
    worktree = started["worktree"]
    # A task edit that exists before the generator runs: dirty, untracked, in scope.
    (worktree / "gen").mkdir(exist_ok=True)
    (worktree / "gen/pre.txt").write_text("the worker's own edit\n", encoding="utf-8")
    before = _tree(worktree)
    status_before = _git(worktree, "status", "--porcelain=v1", "--untracked-files=all")
    code, payload = pec(
        "run-generator", TASK, "--workspace", str(started["workspace"]), "--generator", "15"
    )
    assert code != 0 and payload["error"].startswith("GENERATOR_REFUSED"), payload
    assert _tree(worktree) == before
    assert _git(worktree, "status", "--porcelain=v1", "--untracked-files=all") == status_before
    # Nothing the refused run wrote is left for the gate to count as unmediated.
    _code, attributions = pec("attributions", TASK, "--workspace", str(started["workspace"]))
    assert attributions["attributed"] == []


def test_a_refused_run_that_exits_non_zero_also_restores(started: dict[str, Any]) -> None:
    worktree = started["worktree"]
    script = worktree / "tools/gen_ok.py"
    original = script.read_bytes()
    script.write_text(GENERATOR_OK + "raise SystemExit(3)\n", encoding="utf-8")
    before = _tree(worktree)
    code, payload = pec(
        "run-generator", TASK, "--workspace", str(started["workspace"]), "--generator", "0"
    )
    assert code != 0 and "exited 3" in payload["error"], payload
    assert _tree(worktree) == before  # gen/out.txt it wrote before exiting is gone
    script.write_bytes(original)


def test_the_reproducibility_rerun_stays_intact_for_a_pip_backed_generator(
    started: dict[str, Any],
) -> None:
    """The verify-time re-run in a clean checkout still proves the result: the pip
    generator's cache residue does not make it fail, and a hand edit is still caught."""
    scripts = str(CONTROLLER / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    from pec import controller  # noqa: PLC0415

    worktree = started["worktree"]
    code, record = pec(
        "run-generator", TASK, "--workspace", str(started["workspace"]), "--generator", "14"
    )
    assert code == 0, record
    contract = {
        "generators": [{"command": "python3 tools/gen_pip_cache.py", "outputs": ["gen/**"]}]
    }
    assert controller._generator_findings(worktree, contract, ["gen/pip.txt"]) == []
    (worktree / "gen/pip.txt").write_text("hand edited\n", encoding="utf-8")
    findings = controller._generator_findings(worktree, contract, ["gen/pip.txt"])
    assert [(f["gate"], f["path"]) for f in findings] == [
        ("generators_reproducible", "gen/pip.txt")
    ]


# ------------------------------------------------ [M-123] scope addition (c)
# Evidence: run 20261208T202535Z-3dbb62, gate generators_reproducible. Both generator
# paths ran with the controller's {**os.environ} and the caller's PATH, so a generator
# that needs the target's own dependencies passed run-generator in one interpreter and
# failed the verify replay in another. Both now run through pec.exec_env.

GENERATOR_TARGET_DEP = (
    "import target_only_dependency\n"
    "from pathlib import Path\n"
    "Path('gen').mkdir(exist_ok=True)\n"
    "Path('gen/target.txt').write_text(target_only_dependency.VALUE + '\\n')\n"
)


def _target_venv(root: Path) -> Path:
    """A venv holding a module importable ONLY from it; returns its python3."""
    import venv  # noqa: PLC0415

    home = root / "target-venv"
    venv.EnvBuilder(with_pip=False, symlinks=True).create(home)
    python = home / "bin" / "python3"
    site = subprocess.run(
        [str(python), "-c", "import sysconfig; print(sysconfig.get_paths()['purelib'])"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    Path(site, "target_only_dependency.py").write_text("VALUE = 'from the target venv'\n")
    return python


def test_a_generator_needing_the_targets_dependencies_passes_run_and_replay(
    started: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    python = _target_venv(started["tmp"])
    worktree = started["worktree"]
    (worktree / "tools/gen_target_dep.py").write_text(GENERATOR_TARGET_DEP, encoding="utf-8")
    command = "python3 tools/gen_target_dep.py"
    # The controller's own interpreter cannot import it: only the target's can.
    assert (
        subprocess.run(
            [sys.executable, "-c", "import target_only_dependency"], capture_output=True
        ).returncode
        != 0
    )
    monkeypatch.setenv("L9_PE_PYTHON", str(python))
    scripts = str(CONTROLLER / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    from pec import controller  # noqa: PLC0415

    # run-generator side: the worker's run, in the task worktree.
    run = controller._run_declared_generator(
        controller._generator_argv(command),
        worktree,
        [],
        exec_env=controller.resolve_exec_env(worktree),
    )
    assert run["exit_code"] == 0, run
    assert (worktree / "gen/target.txt").read_text() == "from the target venv\n"
    # Verify side: the replay in a clean checkout of the result, same environment.
    contract = {"generators": [{"command": command, "outputs": ["gen/**"]}]}
    findings = controller._generator_findings(
        worktree, contract, ["tools/gen_target_dep.py", "gen/target.txt"]
    )
    assert findings == [], findings


def test_both_generator_sides_resolve_one_environment(
    started: dict[str, Any], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Like with like: the replay's interpreter and PATH head are the worker run's."""
    python = _target_venv(started["tmp"])
    monkeypatch.setenv("L9_PE_PYTHON", str(python))
    scripts = str(CONTROLLER / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    from pec import controller  # noqa: PLC0415

    probe = (
        "import os, sys, json; json.dump({'python': sys.executable, "
        "'path_head': os.environ['PATH'].split(os.pathsep)[0]}, open('probe.json', 'w'))"
    )
    worktree = started["worktree"]
    resolved = controller.resolve_exec_env(worktree)
    controller._run_declared_generator(["python3", "-c", probe], worktree, [], exec_env=resolved)
    worker = json.loads((worktree / "probe.json").read_text())
    (worktree / "probe.json").unlink()
    replay_dir = tmp_path / "checkout"
    replay_dir.mkdir()
    controller._run_declared_generator(
        ["python3", "-c", probe],
        replay_dir,
        [],
        exec_env=controller._replay_exec_env(resolved, worktree, replay_dir),
    )
    replay = json.loads((replay_dir / "probe.json").read_text())
    assert worker == replay
    assert worker["path_head"] == str(python.parent)


def test_a_refused_run_that_staged_a_new_file_is_restored(tmp_path: Path) -> None:
    """Audit #1691 companion: the pre-run index comes back first, so a new file the
    refused run `git add`ed is untracked again and removed, and the index is as before."""
    scripts = str(CONTROLLER / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    from pec import controller  # noqa: PLC0415

    worktree = tmp_path / "wt"
    worktree.mkdir()
    _git(worktree, "init", "-q", "-b", "main")
    _git(worktree, "config", "user.email", "t@example.invalid")
    _git(worktree, "config", "user.name", "t")
    (worktree / "kept.txt").write_text("base\n")
    _git(worktree, "add", "kept.txt")
    _git(worktree, "commit", "-qm", "base")
    status_before = _git(worktree, "status", "--porcelain=v1", "--untracked-files=all")
    before = controller._worktree_fingerprint(worktree)
    saved = controller._snapshot_dirty(worktree, before)
    dirs_before = controller._worktree_directories(worktree)
    (worktree / "new").mkdir()
    (worktree / "new/staged.txt").write_text("staged by a refused generator\n")
    _git(worktree, "add", "new/staged.txt")
    after = controller._worktree_fingerprint(worktree)
    outputs = sorted(rel for rel in after if after.get(rel) != before.get(rel))
    assert controller._restore_refused_run(worktree, before, saved, dirs_before, outputs) == []
    assert not (worktree / "new").exists()
    assert _git(worktree, "status", "--porcelain=v1", "--untracked-files=all") == status_before
    assert _git(worktree, "diff", "--cached", "--name-only") == ""


def test_a_refused_run_that_staged_a_pre_run_dirty_path_restores_its_index(
    tmp_path: Path,
) -> None:
    """Audit #1691 (b), second case: a path already dirty before the run comes back
    with its pre-run bytes AND its pre-run index entry, so the refused run's staging
    of it is undone too."""
    scripts = str(CONTROLLER / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    from pec import controller  # noqa: PLC0415

    worktree = tmp_path / "wt"
    worktree.mkdir()
    _git(worktree, "init", "-q", "-b", "main")
    _git(worktree, "config", "user.email", "t@example.invalid")
    _git(worktree, "config", "user.name", "t")
    (worktree / "dirty.txt").write_text("base\n")
    _git(worktree, "add", "dirty.txt")
    _git(worktree, "commit", "-qm", "base")
    (worktree / "dirty.txt").write_text("edited before the run, unstaged\n")
    status_before = _git(worktree, "status", "--porcelain=v1", "--untracked-files=all")
    before = controller._worktree_fingerprint(worktree)
    saved = controller._snapshot_dirty(worktree, before)
    dirs_before = controller._worktree_directories(worktree)
    (worktree / "dirty.txt").write_text("rewritten and staged by a refused generator\n")
    _git(worktree, "add", "dirty.txt")
    after = controller._worktree_fingerprint(worktree)
    outputs = sorted(rel for rel in after if after.get(rel) != before.get(rel))
    assert controller._restore_refused_run(worktree, before, saved, dirs_before, outputs) == []
    assert (worktree / "dirty.txt").read_text() == "edited before the run, unstaged\n"
    assert _git(worktree, "status", "--porcelain=v1", "--untracked-files=all") == status_before
    assert _git(worktree, "diff", "--cached", "--name-only") == ""


def test_a_restored_snapshot_keeps_its_mode_but_never_world_write(tmp_path: Path) -> None:
    """FIND-SEMGREP #2601: a snapshotted file comes back with its captured permission
    bits (0o644, 0o664 and 0o755 unchanged); only the world-write bit is never restored."""
    scripts = str(CONTROLLER / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    from pec import controller  # noqa: PLC0415

    worktree = tmp_path / "wt"
    worktree.mkdir()
    _git(worktree, "init", "-q", "-b", "main")
    modes = {"a.txt": 0o644, "b.txt": 0o664, "run.sh": 0o755, "open.txt": 0o666}
    for name, mode in modes.items():
        (worktree / name).write_bytes(name.encode())
        (worktree / name).chmod(mode)
    before = controller._worktree_fingerprint(worktree)
    saved = controller._snapshot_dirty(worktree, before)
    dirs_before = controller._worktree_directories(worktree)
    for name in modes:
        (worktree / name).write_text("rewritten by a refused generator\n")
        (worktree / name).chmod(0o600)
    restored = controller._restore_refused_run(worktree, before, saved, dirs_before, sorted(modes))
    assert restored == []
    expected = {"a.txt": 0o644, "b.txt": 0o664, "run.sh": 0o755, "open.txt": 0o664}
    for name, mode in expected.items():
        assert (worktree / name).read_bytes() == name.encode()
        assert (worktree / name).stat().st_mode & 0o7777 == mode, name
