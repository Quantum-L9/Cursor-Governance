#!/usr/bin/env python3
"""Run CI-parity scanners at the right moment, off the working tree.

Modes (see README.md for the timing table):

    run.py --file PATH...      edit time: fast lanes on the edited files, in the
                               workspace, findings on lines changed vs HEAD only
    run.py --commit SHA [--background]
                               commit time: every applicable lane on the commit,
                               in a snapshot clone, receipts written; background
                               detaches and cancels an older commit's run
    run.py --gate SHA          pre-push: reuse receipts for SHA (waiting on an
                               in-flight run), run missing lanes, exit 2 when a
                               NEW finding blocks, exit 3 when the verdict is
                               incomplete (unresolved base, failed base scan,
                               a lane that did not finish): unknown never passes
    run.py --status            receipts and in-flight state for this repository

Scans never touch the working tree: commit and gate runs check SHA out into a
`git clone --shared` under ~/.cache/l9-ci-parity/<repo>/clone, serialized by
an flock, and every receipt lives beside it. Lanes run concurrently under a
weighted CPU budget of nproc slots at nice 10, so pytest in make pr keeps
priority. L9_CI_PARITY=0 disables everything.
"""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import hashlib
import io
import json
import os
import shlex
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
for _path in (HERE, HERE.parent / "secrets"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import findings as fnd  # noqa: E402
import fixtures as fixture_contract  # noqa: E402
import manifest  # noqa: E402

RUNNER_VERSION = "1"
YAMLLINT_CONFIG = HERE / "lanes" / "yamllint.yaml"
FILE_MODE_TIMEOUT = 8
LANE_TIMEOUT = 1800
KEEP_RECEIPTS = 5
ADVISORY_PRINT_CAP = 15
DEFAULT_WAIT = 600
#: --gate exits: 2 a new finding blocks; 3 incomplete (fails closed).
EXIT_BLOCK = 2
EXIT_INCOMPLETE = 3


# --- repository context ------------------------------------------------------


def _git(repo: Path, *args: str, check: bool = True) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=check
    )
    return proc.stdout.strip()


def toplevel(path: Path) -> Path:
    start = path if path.is_dir() else path.parent
    return Path(_git(start, "rev-parse", "--show-toplevel"))


def repo_slug(repo: Path) -> str:
    url = _git(repo, "remote", "get-url", "origin", check=False)
    tail = url.rstrip("/").removesuffix(".git")
    parts = tail.replace(":", "/").split("/")
    if len(parts) >= 2 and parts[-1] and parts[-2]:
        return f"{parts[-2]}/{parts[-1]}"
    return f"local/{repo.name}"


def open_pr_base(repo: Path, slug: str) -> str | None:
    """origin/<base> of the open PR for this branch (REST GET), when resolvable.

    A stacked branch's PR is judged by CI against its parent branch, not main;
    diffing against main would attribute the parent's lines to this change.
    """
    branch = _git(repo, "rev-parse", "--abbrev-ref", "HEAD", check=False)
    gh = shutil.which("gh")
    if not branch or branch == "HEAD" or gh is None or slug.startswith("local/"):
        return None
    owner = slug.split("/", 1)[0]
    try:
        proc = subprocess.run(
            [
                gh,
                "api",
                "--method",
                "GET",
                f"repos/{slug}/pulls",
                "-f",
                f"head={owner}:{branch}",
                "-f",
                "state=open",
                "--jq",
                ".[0].base.ref // empty",
            ],
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    ref = proc.stdout.strip()
    if proc.returncode != 0 or not ref:
        return None
    candidate = f"origin/{ref}"
    return candidate if _git(repo, "rev-parse", "--verify", "-q", candidate, check=False) else None


def resolve_base(repo: Path, sha: str, base: str | None) -> str | None:
    """Merge-base of the requested ref and sha, or None when it cannot be evaluated.

    A missing base or a shallow history that cannot see the base is cannot-evaluate.
    Never substitutes ``sha^`` or ``sha``: that would hide earlier commits of a
    multi-commit change.
    """
    ref = (
        base
        or os.environ.get("L9_CI_PARITY_BASE")
        or os.environ.get("PR_BASE")
        or open_pr_base(repo, repo_slug(repo))
        or "origin/main"
    )
    return _git(repo, "merge-base", ref, sha, check=False) or None


@dataclass
class Context:
    loaded: manifest.Manifest
    workspace: Path
    slug: str
    cache: Path
    scan_dir: Path
    sha: str
    base: str
    changed: list[str]
    ranges: dict[str, list[tuple[int, int]]]
    nice: bool
    timeout: int
    notices: list[str] = field(default_factory=list)
    #: Inputs a lane resolved at run time (e.g. the Core commit whose governance
    #: it applied); recorded in the receipt so reuse can check them.
    facts: dict[str, str] = field(default_factory=dict)
    #: Snapshot of the merge-base, for lanes classified by a base re-scan.
    base_dir: Path | None = None
    #: Renamed files, head path -> merge-base path (``git diff -M``).
    renames: dict[str, str] = field(default_factory=dict)


def cache_dir(loaded: manifest.Manifest, slug: str) -> Path:
    path = loaded.cache_root / slug.replace("/", "__")
    path.mkdir(parents=True, exist_ok=True)
    return path


# --- process helpers ---------------------------------------------------------


#: Seconds a scanner's process group gets between SIGTERM and SIGKILL.
KILL_GRACE = 5.0

#: Process groups of the scanners this process started and has not reaped yet.
_LIVE_GROUPS: set[int] = set()
_GROUPS_LOCK = threading.Lock()


def _scanners_dir(cache: Path) -> Path:
    """One file per live scanner group, named by pgid, holding its owner's pid.

    The record lets a newer run (`cancel_older`) or a later one (`reap_orphans`)
    find a scanner whose owning run died before it could clean up.
    """
    return cache / "scanners"


def _group_alive(pgid: int) -> bool:
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True  # exists, owned by someone else: never ours to signal
    return True


def _signal_target(target: tuple[str, int], sig: int) -> None:
    kind, ident = target
    try:
        if kind == "pg":
            os.killpg(ident, sig)
        else:
            os.kill(ident, sig)
    except (ProcessLookupError, PermissionError):
        pass


def _target_alive(target: tuple[str, int]) -> bool:
    kind, ident = target
    if kind == "pg":
        return _group_alive(ident)
    return _alive(ident)


def terminate(targets: Sequence[tuple[str, int]], grace: float | None = None) -> None:
    """SIGTERM every target, then SIGKILL whatever is still alive after `grace`.

    A target is ``("pg", pgid)`` for a whole process group or ``("pid", pid)``
    for one process. All targets share one grace period, so cancelling several
    scanners costs one grace, not one per scanner.
    """
    live = [t for t in targets if _target_alive(t)]
    for target in live:
        _signal_target(target, signal.SIGTERM)
    deadline = time.monotonic() + (KILL_GRACE if grace is None else grace)
    while live and time.monotonic() < deadline:
        time.sleep(0.05)
        live = [t for t in live if _target_alive(t)]
    for target in live:
        _signal_target(target, signal.SIGKILL)


def _register_group(cache: Path, pgid: int) -> Path | None:
    with _GROUPS_LOCK:
        _LIVE_GROUPS.add(pgid)
    record = _scanners_dir(cache) / str(pgid)
    try:
        record.parent.mkdir(parents=True, exist_ok=True)
        record.write_text(str(os.getpid()), encoding="utf-8")
    except OSError:
        return None  # in-process cleanup still covers it; only cross-run recovery is lost
    return record


def _unregister_group(pgid: int, record: Path | None) -> None:
    with _GROUPS_LOCK:
        _LIVE_GROUPS.discard(pgid)
    if record is not None:
        record.unlink(missing_ok=True)


def recorded_groups(cache: Path) -> dict[int, int]:
    """Recorded scanner groups: pgid -> owning run's pid."""
    found: dict[int, int] = {}
    directory = _scanners_dir(cache)
    if not directory.is_dir():
        return found
    for path in directory.iterdir():
        try:
            found[int(path.name)] = int(path.read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            continue
    return found


def _is_group_leader_alive(pgid: int) -> bool:
    """The pgid's leader still exists and still leads its group.

    Guards pid reuse: a recycled pid is a group leader only if it also started
    its own session or group, so a reused number is not taken for a scanner.
    """
    try:
        return os.getpgid(pgid) == pgid
    except (ProcessLookupError, PermissionError):
        return False


def reap_orphans(cache: Path, grace: float | None = None) -> list[int]:
    """Terminate recorded scanner groups whose owning run is gone.

    A run killed with SIGKILL cannot clean up after itself; its scanners would
    keep the CPU (and the next gate waiting) for as long as they like.
    """
    orphans: list[int] = []
    for pgid, owner in recorded_groups(cache).items():
        if _alive(owner):
            continue
        if _is_group_leader_alive(pgid):
            orphans.append(pgid)
        else:
            (_scanners_dir(cache) / str(pgid)).unlink(missing_ok=True)
    terminate([("pg", pgid) for pgid in orphans], grace)
    for pgid in orphans:
        (_scanners_dir(cache) / str(pgid)).unlink(missing_ok=True)
    return orphans


def terminate_live_groups(grace: float | None = None) -> None:
    """Terminate every scanner group this process started (signal-handler safe)."""
    with _GROUPS_LOCK:
        groups = sorted(_LIVE_GROUPS)
    terminate([("pg", pgid) for pgid in groups], grace)


@contextlib.contextmanager
def cleanup_on_signal(cache: Path) -> Iterator[None]:
    """While active, SIGTERM/SIGINT take every scanner down with this run.

    Each scanner runs in its own process group (so a lane timeout can kill the
    scanner's whole tree without killing the run), which also means a signal to
    the run's group no longer reaches it. The handler closes that gap: it
    terminates every live scanner group (SIGTERM, then SIGKILL after
    KILL_GRACE), clears this run's in-flight record, and - when this run leads
    its own process group, as a background run does - SIGKILLs that group too,
    taking any helper started outside `_run` with it. The previous handlers come
    back on exit. Off the main thread, where Python cannot install a handler,
    this is a no-op.
    """
    if threading.current_thread() is not threading.main_thread():
        yield
        return

    def handler(signum: int, _frame: object) -> None:
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        terminate_live_groups()
        current = read_inflight(cache)
        if current and current.get("pid") == os.getpid():
            _inflight_path(cache).unlink(missing_ok=True)
        sys.stdout.flush()
        if os.getpgid(0) == os.getpid():
            os.killpg(os.getpid(), signal.SIGKILL)
        os._exit(128 + signum)

    previous = {sig: signal.signal(sig, handler) for sig in (signal.SIGTERM, signal.SIGINT)}
    try:
        yield
    finally:
        for sig, old in previous.items():
            signal.signal(sig, old)


def _run(
    argv: Sequence[str], cwd: Path, ctx: Context, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    """Run one scanner in its own process group; no descendant outlives it.

    On a timeout the whole group gets SIGTERM, then SIGKILL after KILL_GRACE:
    killing only the direct child (what `subprocess.run` does) left semgrep's
    `semgrep-core` workers running, reparented, for minutes.
    """
    child_env = dict(os.environ if env is None else env)
    child_env.pop("SEMGREP_APP_TOKEN", None)  # only capability_exec may place it
    proc = subprocess.Popen(
        list(argv),
        cwd=cwd,
        env=child_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
        preexec_fn=(lambda: os.nice(10)) if ctx.nice else None,
    )
    record = _register_group(ctx.cache, proc.pid)
    try:
        try:
            stdout, stderr = proc.communicate(timeout=ctx.timeout)
        except BaseException:
            terminate([("pg", proc.pid)])
            try:
                proc.communicate(timeout=KILL_GRACE + 1)
            except subprocess.TimeoutExpired:
                pass  # a descendant escaped the group and holds the pipe: stop reading
            raise
        terminate([("pg", proc.pid)], grace=0.5)  # descendants the scanner left behind
    finally:
        _unregister_group(proc.pid, record)
    return subprocess.CompletedProcess(proc.args, proc.returncode, stdout, stderr)


class WeightedSemaphore:
    """nproc slots shared by concurrently running lanes."""

    def __init__(self, capacity: int) -> None:
        self.capacity = max(1, capacity)
        self.used = 0
        self._cond = threading.Condition()

    def acquire(self, weight: int) -> int:
        weight = min(max(1, weight), self.capacity)
        with self._cond:
            while self.used + weight > self.capacity:
                self._cond.wait()
            self.used += weight
        return weight

    def release(self, weight: int) -> None:
        with self._cond:
            self.used -= weight
            self._cond.notify_all()


# --- lanes -------------------------------------------------------------------

LaneFn = Callable[[Context, manifest.Lane, Path, list[str]], list[fnd.Finding]]


def _lane_ruff(
    ctx: Context, lane: manifest.Lane, binary: Path, files: list[str]
) -> list[fnd.Finding]:
    proc = _run(
        [str(binary), "check", "--output-format=json", "--no-fix", *files], ctx.scan_dir, ctx
    )
    return fnd.parse_ruff(proc.stdout, ctx.scan_dir, files)


def _lane_shellcheck(
    ctx: Context, lane: manifest.Lane, binary: Path, files: list[str]
) -> list[fnd.Finding]:
    proc = _run([str(binary), "--format=json1", "-x", *files], ctx.scan_dir, ctx)
    return fnd.parse_shellcheck(proc.stdout or "{}", ctx.scan_dir, files)


def _lane_actionlint(
    ctx: Context, lane: manifest.Lane, binary: Path, files: list[str]
) -> list[fnd.Finding]:
    proc = _run([str(binary), "-format", "{{json .}}", *files], ctx.scan_dir, ctx)
    return fnd.parse_actionlint(proc.stdout or "[]", ctx.scan_dir, files)


def _lane_zizmor(
    ctx: Context, lane: manifest.Lane, binary: Path, files: list[str]
) -> list[fnd.Finding]:
    proc = _run([str(binary), "--offline", "--format", "sarif", *files], ctx.scan_dir, ctx)
    return fnd.parse_sarif(json.loads(proc.stdout or "{}"), "zizmor", ctx.scan_dir, files)


def _lane_yamllint(
    ctx: Context, lane: manifest.Lane, binary: Path, files: list[str]
) -> list[fnd.Finding]:
    proc = _run(
        [str(binary), "-f", "parsable", "-c", str(YAMLLINT_CONFIG), *files], ctx.scan_dir, ctx
    )
    return fnd.parse_yamllint(proc.stdout, ctx.scan_dir, files)


def _lane_biome(
    ctx: Context, lane: manifest.Lane, binary: Path, files: list[str]
) -> list[fnd.Finding]:
    proc = _run([str(binary), "ci", "--reporter=sarif", "--colors=off", *files], ctx.scan_dir, ctx)
    try:
        data = json.loads(proc.stdout or "{}")
    except json.JSONDecodeError:
        return []
    return fnd.parse_sarif(data, "biome", ctx.scan_dir, files)


def _lane_codeql(
    ctx: Context, lane: manifest.Lane, binary: Path, files: list[str]
) -> list[fnd.Finding]:
    threads = str(max(1, lane.weight))
    db = ctx.cache / "codeql-db"
    sarif = ctx.cache / "codeql.sarif"
    config = ctx.scan_dir / str(lane.extra.get("config") or "")
    languages = ",".join(lane.extra.get("languages") or ["python"])
    create = [
        str(binary),
        "database",
        "create",
        str(db),
        f"--language={languages}",
        "--build-mode=none",
        f"--source-root={ctx.scan_dir}",
        f"--threads={threads}",
        "--overwrite",
    ]
    if config.is_file():
        create.append(f"--codescanning-config={config}")
    proc = _run(create, ctx.scan_dir, ctx)
    if proc.returncode != 0:
        ctx.notices.append("codeql: database create failed")
        return []
    analyze = [
        str(binary),
        "database",
        "analyze",
        str(db),
        "--format=sarif-latest",
        f"--output={sarif}",
        f"--threads={threads}",
    ]
    proc = _run(analyze, ctx.scan_dir, ctx)
    if proc.returncode != 0 or not sarif.is_file():
        ctx.notices.append("codeql: analyze failed")
        return []
    return fnd.parse_sarif(
        json.loads(sarif.read_text(encoding="utf-8")), "codeql", ctx.scan_dir, files
    )


#: Languages the SDK's packaged Semgrep rulesets cover, by changed-file suffix.
SDK_LANGUAGES = {
    ".py": "python",
    ".pyi": "python",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".js": "typescript",
    ".jsx": "typescript",
}
#: What a proxied host needs to reach the Semgrep registry. The SDK hands
#: semgrep only PATH/HOME/TMP*, so behind a proxy semgrep exits 2 and writes no
#: report; a shim first on PATH restores these for that one process.
PROXY_ENV = (
    "HTTPS_PROXY",
    "https_proxy",
    "HTTP_PROXY",
    "http_proxy",
    "NO_PROXY",
    "no_proxy",
    "SSL_CERT_FILE",
    "REQUESTS_CA_BUNDLE",
)
GATE_EXIT = {0: "pass", 1: "fail", 6: "incomplete"}


def sdk_languages(files: Sequence[str]) -> list[str]:
    return sorted({SDK_LANGUAGES[s] for f in files if (s := Path(f).suffix) in SDK_LANGUAGES})


def provider_path(directory: Path, semgrep: Path, env: dict[str, str]) -> str:
    """PATH for the SDK: a proxy shim when needed, then the pinned semgrep's directory."""
    entries = [str(semgrep.parent)]
    exported = {k: env[k] for k in PROXY_ENV if env.get(k)}
    if exported:
        shim_dir = directory / "semgrep-shim"
        shim_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        shim = shim_dir / "semgrep"
        lines = ["#!/bin/sh"]
        lines += [f"export {k}={shlex.quote(v)}" for k, v in sorted(exported.items())]
        lines.append(f'exec {shlex.quote(str(semgrep))} "$@"')
        shim.write_text("\n".join(lines) + "\n", encoding="utf-8")
        shim.chmod(0o700)
        entries.insert(0, str(shim_dir))
    return os.pathsep.join([*entries, env.get("PATH", "")])


def sdk_blocking_findings(gate: dict[str, Any], bundle: dict[str, Any]) -> list[fnd.Finding]:
    """Core's blocking findings, located through the SDK's own finding bundle."""
    by_id = {f.get("finding_id"): f for f in bundle.get("findings") or []}
    out: list[fnd.Finding] = []
    for finding_id in gate.get("blocking_finding_ids") or []:
        found = by_id.get(finding_id) or {}
        where = (found.get("locations") or [{}])[0]
        out.append(
            fnd.Finding(
                "semgrep-l9",
                str(found.get("provider_rule_id") or finding_id),
                "error",
                str(where.get("normalized_path") or "?"),
                int(where.get("start_line") or 0),
                str(found.get("message") or "blocking finding"),
            )
        )
    return out


def sdk_disabled_findings(bundle: dict[str, Any]) -> list[fnd.Finding]:
    """Findings Core's policy classified `disabled`: reported, never blocking.

    For a repository that is not a Constellation node, Core's scoped policy
    disables exactly the Gate routing rules; the SDK still runs them and records
    the classification, which is the only thing read here.
    """
    disabled = {
        c.get("finding_id"): str(c.get("policy_key") or "disabled")
        for c in bundle.get("classifications") or []
        if c.get("mode") == "disabled"
    }
    out: list[fnd.Finding] = []
    for found in bundle.get("findings") or []:
        key = disabled.get(found.get("finding_id"))
        if key is None:
            continue
        where = (found.get("locations") or [{}])[0]
        out.append(
            fnd.Finding(
                "semgrep-l9",
                str(found.get("provider_rule_id") or found.get("finding_id")),
                DISABLED_SEVERITY,
                str(where.get("normalized_path") or "?"),
                int(where.get("start_line") or 0),
                f"{found.get('message') or 'finding'} (Core policy {key}: reported, not blocking)",
            )
        )
    return out


def _provider_failure(bundle_path: Path) -> str:
    try:
        bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return "no finding bundle"
    failures = bundle.get("provider_failures") or []
    return "; ".join(str(f.get("message") or f.get("failure_type")) for f in failures) or "unknown"


#: Where org-ci provisions the SDK and stages Core's governance, relative to the
#: checkout. Semgrep names a rule after its config file's path from the working
#: directory, so Core's policy keys read `l9.runtime.sdk.source.l9_ci...`: the
#: SDK source has to sit at this same relative path for those keys to match.
SDK_SOURCE = Path(".l9/runtime/sdk/source")
ORG_GOVERNANCE = Path(".l9/runtime/org-governance")
GOVERNANCE_ROOT = ".github/actions/resolve-governance"
#: Runs the SDK's CLI from SDK_SOURCE inside the pinned tool's environment (the
#: role Core's `.pth` edge plays), so the packaged rulesets resolve under the
#: checkout instead of the tool's site-packages.
SDK_BOOTSTRAP = (
    "import sys; sys.path.insert(0, sys.argv.pop(1)); "
    "from l9_ci.__main__ import main; raise SystemExit(main())"
)


#: Core's consumer-metadata action: reads `.l9/ci.json` and emits `product-kind`,
#: which org-ci hands to resolve-governance as its `product-kind` input.
METADATA_ROOT = ".github/actions/resolve-consumer-metadata"
#: The org-ci event class the lane's Core profile is evaluated under.
DEFAULT_CORE_EVENT = "pull_request"
#: A rule Core's scoped policy classified `disabled` (the Gate routing rules for
#: a repository that is not a Constellation node) runs and is reported, but
#: cannot fail Core's gate; the lane reports it at this non-blocking severity.
DISABLED_SEVERITY = "note"


@dataclass(frozen=True)
class CoreGovernance:
    """What resolve-governance emits for one Core profile and one consumer."""

    core_sha: str
    strict: bool
    required: bool
    policy: Path  # staged, relative to the checkout
    identity_maps: Path  # staged directory, relative to the checkout
    #: `node` or `non-node`: Core's Gate routing scope for this consumer.
    scope: str = ""
    enabled: bool = True
    digest: str = ""


class CoreRefusal(Exception):
    """A Core governance action refused this consumer: Core fails the job."""

    def __init__(self, action: str, message: str) -> None:
        super().__init__(message)
        self.action = action
        self.message = message

    def finding(self) -> fnd.Finding:
        path = ".l9/ci.json" if self.action == "resolve-consumer-metadata" else "."
        return fnd.Finding("semgrep-l9", f"core/{self.action}", "error", path, 0, self.message)


def _core_reader() -> Any:
    scripts = HERE.parent / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    import docker_sandbox  # noqa: PLC0415  (the one reader of Core's files)

    return docker_sandbox


def core_actions(cache_root: Path, sha: str) -> Path:
    """Core's two governance actions at exactly `sha`, byte for byte, cached per commit.

    The lane runs Core's own resolver rather than re-implementing it, so the
    whole action directory is needed (its bundled defaults, policy, identity
    maps and Gate routing scope sit beside `resolve.py`).
    """
    root = cache_root / "core-actions" / sha
    if (root / GOVERNANCE_ROOT / "resolve.py").is_file() and (
        root / METADATA_ROOT / "metadata.py"
    ).is_file():
        return root
    mirror = cache_root / "l9-ci-core.git"
    if not (mirror / "HEAD").is_file():
        mirror.mkdir(parents=True, exist_ok=True)
        _git(mirror, "init", "-q", "--bare")
    probe = subprocess.run(
        ["git", "-C", str(mirror), "cat-file", "-e", f"{sha}^{{commit}}"],
        capture_output=True,
        check=False,
    )
    if probe.returncode != 0:
        _git(mirror, "fetch", "-q", "--depth=1", _core_reader().CORE_GIT_URL, sha)
    archive = subprocess.run(
        ["git", "-C", str(mirror), "archive", "--format=tar", sha, METADATA_ROOT, GOVERNANCE_ROOT],
        capture_output=True,
        check=True,
    )
    partial = root.with_name(f"{sha}.partial-{os.getpid()}")
    shutil.rmtree(partial, ignore_errors=True)
    partial.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tar:
        extract_tar_inside(tar, partial)
    shutil.rmtree(root, ignore_errors=True)
    os.replace(partial, root)
    return root


def _core_action(script: Path, ctx: Context, work: Path, extra: dict[str, str]) -> dict[str, str]:
    """Run one Core action script the way its composite action does.

    GITHUB_WORKSPACE is the snapshot (so it stages where org-ci stages) and its
    outputs are read from GITHUB_OUTPUT. `-I`: the scanned tree is untrusted and
    must not shadow a module the script imports. A non-zero exit is Core
    refusing this consumer, carried as CoreRefusal with Core's own message.
    """
    output = work / f"{script.parent.name}.github-output"
    output.unlink(missing_ok=True)
    env = {k: v for k in ("PATH", "HOME", "LANG", "TMPDIR") if (v := os.environ.get(k))}
    env.update(GITHUB_WORKSPACE=str(ctx.scan_dir), GITHUB_OUTPUT=str(output), **extra)
    proc = _run([sys.executable, "-I", str(script)], ctx.scan_dir, ctx, env=env)
    if proc.returncode != 0:
        lines = (proc.stderr or proc.stdout or "").strip().splitlines()
        raise CoreRefusal(script.parent.name, lines[-1] if lines else f"exit {proc.returncode}")
    outputs: dict[str, str] = {}
    if output.is_file():
        for line in output.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.partition("=")
            if sep:
                outputs[key] = value
    return outputs


def resolve_core_governance(
    ctx: Context,
    work: Path,
    profile: str,
    core_ref: str = "main",
    event: str = DEFAULT_CORE_EVENT,
) -> CoreGovernance:
    """Resolve Core's governance for this consumer with Core's own actions at `core_ref`.

    Exactly org-ci's two steps: resolve-consumer-metadata reads the consumer's
    `.l9/ci.json`, then resolve-governance takes its `product-kind` and stages
    the execution profile's policy (scoped to the consumer's Constellation
    role) and identity maps under `.l9/runtime/org-governance`. Core never
    reads a consumer's own governance files for this gate.
    """
    sha = _core_reader().core_commit(core_ref)
    actions = core_actions(ctx.loaded.cache_root, sha)
    consumer = _core_action(actions / METADATA_ROOT / "metadata.py", ctx, work, {})
    gov = _core_action(
        actions / GOVERNANCE_ROOT / "resolve.py",
        ctx,
        work,
        {
            "L9_PROFILE": profile,
            "L9_PROVIDER": "semgrep",
            "L9_EVENT_NAME": event,
            "L9_REPOSITORY": ctx.slug,
            # Selects waivers only; org-ci's waiver-pointer check is not part of this lane.
            "L9_REF": ctx.sha,
            "L9_PRODUCT_KIND": consumer.get("product-kind", ""),
        },
    )
    missing = [k for k in ("sdk-policy", "identity-map-directory", "strict") if k not in gov]
    if missing:
        raise ValueError(f"Core resolve-governance emitted no {', '.join(missing)}")
    return CoreGovernance(
        core_sha=sha,
        strict=gov["strict"] == "true",
        required=gov.get("required-provider") == "true",
        policy=Path(gov["sdk-policy"]),
        identity_maps=Path(gov["identity-map-directory"]),
        scope=gov.get("constellation-scope", ""),
        enabled=gov.get("enabled", "true") == "true",
        digest=gov.get("governance-digest", ""),
    )


def extract_tar_inside(tar: tarfile.TarFile, destination: Path) -> None:
    """Extract only members whose names stay inside ``destination``.

    ``filter="data"`` refuses absolute paths, ``..``, links that escape, and
    special files. Semgrep's tarfile rule still flags a bare ``extractall``;
    it accepts the call only when ``members=`` is the set that was checked.
    A member that fails the check refuses the whole archive before any write.
    """
    root = destination.resolve()
    kept: list[tarfile.TarInfo] = []
    for member in tar.getmembers():
        name = member.name
        path = Path(name)
        if path.is_absolute() or ".." in path.parts:
            raise tarfile.TarError(f"refusing tar member outside destination: {name}")
        if not (root / name).resolve().is_relative_to(root):
            raise tarfile.TarError(f"refusing tar member outside destination: {name}")
        kept.append(member)
    tar.extractall(destination, members=kept, filter="data")


def stage_sdk_source(ctx: Context, tool: manifest.Tool) -> Path:
    """The SDK at its pinned commit, extracted at SDK_SOURCE in the snapshot."""
    url = tool.package.removeprefix("git+")
    mirror = ctx.loaded.cache_root / "l9-ci-sdk.git"
    if not (mirror / "HEAD").is_file():
        mirror.mkdir(parents=True, exist_ok=True)
        _git(mirror, "init", "-q", "--bare")
    probe = subprocess.run(
        ["git", "-C", str(mirror), "cat-file", "-e", f"{tool.version}^{{commit}}"],
        capture_output=True,
        check=False,
    )
    if probe.returncode != 0:
        _git(mirror, "fetch", "-q", "--depth=1", url, tool.version)
    target = ctx.scan_dir / SDK_SOURCE
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    archive = subprocess.run(
        ["git", "-C", str(mirror), "archive", "--format=tar", tool.version],
        capture_output=True,
        check=True,
    )
    with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tar:
        extract_tar_inside(tar, target)
    return target


def sdk_python(binary: Path) -> str:
    """The interpreter of the pinned l9-ci tool environment (its entry point's shebang)."""
    first = binary.read_text(encoding="utf-8", errors="replace").splitlines()[:1]
    if first and first[0].startswith("#!") and Path(first[0][2:].strip()).is_file():
        return first[0][2:].strip()
    sibling = binary.parent / "python"
    if sibling.is_file():
        return str(sibling)
    raise OSError(f"cannot find the Python behind {binary}")


def _lane_semgrep_l9(
    ctx: Context, lane: manifest.Lane, binary: Path, files: list[str]
) -> list[fnd.Finding]:
    """Core's SDK Semgrep gate on the whole snapshot, as org-ci runs it.

    Same SDK commit, semgrep version, rule composition, staged Core governance
    (profile strictness, requiredness, policy, identity map) and gate. The
    verdict is `gate evaluate`'s exit (0 pass, 1 fail, 6 incomplete); `semgrep
    run` exits 0 even when semgrep wrote no report, so it never stands for a pass.
    """
    provider = str(lane.extra.get("provider") or "semgrep")
    semgrep = ctx.loaded.resolve(provider)
    if semgrep is None:
        version = ctx.loaded.tools[provider].version
        ctx.notices.append(f"semgrep-l9: SKIP — {provider} {version} not installed")
        return []
    languages = sdk_languages(files)
    profile = str(lane.extra.get("core_profile") or "pr_fast")
    core_ref = str(lane.extra.get("core_ref") or "main")
    event = str(lane.extra.get("core_event") or DEFAULT_CORE_EVENT)
    work = ctx.cache / "semgrep-l9"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    try:
        gov = resolve_core_governance(ctx, work, profile, core_ref, event)
    except CoreRefusal as refusal:
        # Core fails the job before Semgrep runs; so does the lane.
        return [refusal.finding()]
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        ctx.notices.append(f"semgrep-l9: cannot stage Core's gate — {exc}")
        return []
    ctx.facts["core_sha"] = gov.core_sha
    ctx.facts["constellation_scope"] = gov.scope
    if not gov.enabled:
        ctx.notices.append(f"semgrep-l9: SKIP — Core resolves semgrep disabled for {profile}")
        return []
    try:
        source = stage_sdk_source(ctx, ctx.loaded.tools[lane.tool])
        python = sdk_python(binary)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        ctx.notices.append(f"semgrep-l9: cannot stage Core's gate — {exc}")
        return []
    env = dict(os.environ)
    env["PATH"] = provider_path(work, semgrep, env)
    cli = [python, "-c", SDK_BOOTSTRAP, str(source)]
    try:
        return _sdk_gate(ctx, cli, languages, gov, work, env)
    finally:
        shutil.rmtree(work / "semgrep-shim", ignore_errors=True)  # proxy values off disk


def _sdk_gate(
    ctx: Context,
    cli: list[str],
    languages: Sequence[str],
    gov: CoreGovernance,
    work: Path,
    env: dict[str, str],
) -> list[fnd.Finding]:
    out: list[fnd.Finding] = []
    for language in languages:
        bundle = work / f"{language}.finding-bundle.json"
        gate_out = work / f"{language}.gate-result.json"
        run_argv = [*cli, "semgrep", "run", "--language", language, "--root", "."]
        run_argv += ["--output", str(bundle), "--snapshot-id", ctx.sha, "--revision", ctx.sha]
        run_argv += ["--policy", str(gov.policy)]
        run_argv += ["--identity-map", str(gov.identity_maps / f"{language}.yaml")]
        run_argv += ["--strict"] if gov.strict else []
        run_argv += ["--required"] if gov.required else []
        proc = _run(run_argv, ctx.scan_dir, ctx, env=env)
        if not bundle.is_file():
            tail = (proc.stderr or proc.stdout or "").strip().splitlines()[-1:] or ["no output"]
            reason = tail[0][:240]
            ctx.notices.append(f"semgrep-l9 ({language}): the SDK wrote no bundle — {reason}")
            continue
        gate_argv = [*cli, "gate", "evaluate", "--bundle", str(bundle), "--output", str(gate_out)]
        gate_argv.append("--strict-unresolved" if gov.strict else "--no-strict-unresolved")
        verdict = GATE_EXIT.get(_run(gate_argv, ctx.scan_dir, ctx, env=env).returncode)
        data = json.loads(bundle.read_text(encoding="utf-8"))
        out.extend(sdk_disabled_findings(data))
        if verdict == "pass":
            continue
        if verdict == "fail" and gate_out.is_file():
            gate = json.loads(gate_out.read_text(encoding="utf-8"))
            out.extend(sdk_blocking_findings(gate, data))
            continue
        reason = _provider_failure(bundle)
        ctx.notices.append(f"semgrep-l9 ({language}): gate {verdict or 'error'} — {reason}")
    return out


def _lane_semgrep_pro(
    ctx: Context, lane: manifest.Lane, binary: Path, files: list[str]
) -> list[fnd.Finding]:
    import capability_exec as cx  # noqa: PLC0415

    sarif = ctx.cache / "semgrep-pro.sarif"
    sarif.unlink(missing_ok=True)
    plan = cx.plan(
        str(lane.extra.get("capability") or "semgrep-pro"),
        {"output": str(sarif), "baseline": ctx.base, "repo": ctx.slug},
        str(ctx.scan_dir),
        cx.load_registry(),
    )
    result = cx.execute(plan)
    if result.status == "unbound":
        ctx.notices.append(
            "semgrep-pro: SKIP — SEMGREP_APP_TOKEN not bound (set the Infisical identity)"
        )
        return []
    if result.status != "ok" or not sarif.is_file():
        ctx.notices.append(f"semgrep-pro: {result.status}")
        return []
    return fnd.parse_sarif(
        json.loads(sarif.read_text(encoding="utf-8") or "{}"), "semgrep-pro", ctx.scan_dir, files
    )


def _lane_osv(
    ctx: Context, lane: manifest.Lane, binary: Path, files: list[str]
) -> list[fnd.Finding]:
    out: list[fnd.Finding] = []
    for rel in files:
        head = _osv_scan(ctx, binary, ctx.scan_dir / rel)
        with tempfile.TemporaryDirectory() as tmp:
            base_file = Path(tmp) / Path(rel).name
            shown = subprocess.run(
                ["git", "-C", str(ctx.scan_dir), "show", f"{ctx.base}:{rel}"],
                capture_output=True,
                check=False,
            )
            base = set()
            if shown.returncode == 0:
                base_file.write_bytes(shown.stdout)
                base = _osv_scan(ctx, binary, base_file)
        for _, package, vuln in sorted(head - base):
            out.append(
                fnd.Finding(
                    "osv-scanner", vuln, "error", rel, 1, f"{package} is affected by {vuln}"
                )
            )
    return out


def _osv_scan(ctx: Context, binary: Path, path: Path) -> set[tuple[str, str, str]]:
    proc = _run(
        [str(binary), "scan", "source", "-L", str(path), "--format", "json"], ctx.scan_dir, ctx
    )
    try:
        return fnd.osv_vulnerabilities(json.loads(proc.stdout or "{}"))
    except json.JSONDecodeError:
        ctx.notices.append(f"osv-scanner: unreadable output for {path.name}")
        return set()


LANES: dict[str, LaneFn] = {
    "ruff": _lane_ruff,
    "shellcheck": _lane_shellcheck,
    "actionlint": _lane_actionlint,
    "zizmor": _lane_zizmor,
    "yamllint": _lane_yamllint,
    "biome": _lane_biome,
    "codeql": _lane_codeql,
    "semgrep-l9": _lane_semgrep_l9,
    "semgrep-pro": _lane_semgrep_pro,
    "osv-scanner": _lane_osv,
}
#: Lanes whose result already depends on the whole tree, not just matched files.
WHOLE_TREE = frozenset({"codeql", "semgrep-l9", "semgrep-pro"})


def _mapped_rules(ctx: Context, lane: manifest.Lane) -> frozenset[str]:
    rel = lane.extra.get("identity_map")
    if not rel:
        return frozenset()
    import yaml  # noqa: PLC0415

    try:
        data = yaml.safe_load((ctx.scan_dir / str(rel)).read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return frozenset()
    return frozenset((data.get("rules") or {}).keys())


def _runner_digest() -> str:
    """The runner's own code: a change to how findings are judged voids receipts."""
    digest = hashlib.sha256(RUNNER_VERSION.encode())
    for path in (
        Path(__file__).resolve(),
        HERE / "findings.py",
        HERE / "fixtures.py",
        HERE / "manifest.py",
        YAMLLINT_CONFIG,
    ):
        digest.update(path.read_bytes())
    # The expect-fail fixture manifest decides what blocks on fixture paths.
    if fixture_contract.MANIFEST.is_file():
        digest.update(fixture_contract.MANIFEST.read_bytes())
    return digest.hexdigest()


def lane_digest(
    lane: manifest.Lane, tool: manifest.Tool, provider: manifest.Tool | None = None
) -> str:
    """Receipt key: runner code, lane config, and every tool version the lane runs."""
    payload = json.dumps(
        {
            "runner": _runner_digest(),
            "lane": lane.__dict__,
            "tool": tool.version,
            "provider": provider.version if provider else None,
        },
        sort_keys=True,
        default=str,
    )
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


def _lane_digest(loaded: manifest.Manifest, lane: manifest.Lane) -> str:
    provider = loaded.tools.get(str(lane.extra.get("provider") or ""))
    return lane_digest(lane, loaded.tools[lane.tool], provider)


#: Lanes whose tool subtracts the merge-base itself: semgrep-pro passes
#: ``--baseline-commit`` (capability-exec.json), osv-scanner diffs the base lockfile.
NATIVE_BASELINE = frozenset({"semgrep-pro", "osv-scanner"})
#: Scopes whose CI check judges beyond the changed lines; the merge-base re-scan
#: decides which of their findings the change introduced.
BASE_SCAN_SCOPES = frozenset({"changed-files", "whole-tree"})


class BaselineUnavailable(Exception):
    """The merge-base could not be scanned; the lane's verdict is incomplete."""


def needs_base_scan(lane: manifest.Lane) -> bool:
    return lane.name not in NATIVE_BASELINE and lane.extra.get("scope") in BASE_SCAN_SCOPES


def scan_base(
    ctx: Context, lane: manifest.Lane, binary: Path, files: list[str]
) -> list[fnd.Finding]:
    """The same lane on the merge-base snapshot; raises when it did not finish."""
    if ctx.base_dir is None:
        raise BaselineUnavailable("no merge-base snapshot")
    base_dir = ctx.base_dir
    if lane.extra.get("scope") == "whole-tree":
        base_files = list(files)  # whole tree: the files only pick the languages
    else:
        mapped = (ctx.renames.get(rel, rel) for rel in files)
        base_files = [rel for rel in mapped if (base_dir / rel).is_file()]
        if not base_files:
            return []  # every changed file is new at the base: nothing pre-exists
    base_ctx = replace(ctx, scan_dir=base_dir, sha=ctx.base, notices=[], facts={})
    try:
        found = LANES[lane.name](base_ctx, lane, binary, base_files)
    except subprocess.TimeoutExpired as exc:
        raise BaselineUnavailable(f"{lane.name}: merge-base scan timed out") from exc
    except (OSError, ValueError) as exc:
        raise BaselineUnavailable(f"{lane.name}: merge-base scan {type(exc).__name__}") from exc
    if base_ctx.notices:
        raise BaselineUnavailable("merge-base scan: " + "; ".join(base_ctx.notices))
    return found


def classify(
    ctx: Context,
    lane: manifest.Lane,
    binary: Path,
    files: list[str],
    found: list[fnd.Finding],
    scoped: list[fnd.Finding],
) -> tuple[str, list[fnd.Finding], list[fnd.Finding]]:
    """``(baseline, new, pre_existing)`` for one lane's head findings.

    ``changed-lines`` lanes: the merge-base line diff is the baseline (a finding
    off every changed line is pre-existing). ``native``: the tool already
    subtracted the merge-base. ``merge-base``: the lane re-ran on the base
    snapshot and findings were matched by fingerprint. Raises
    :class:`BaselineUnavailable` when that re-scan could not finish.
    """
    if lane.name in NATIVE_BASELINE:
        return "native", scoped, []
    if not needs_base_scan(lane):
        return "changed-lines", scoped, [f for f in found if f not in scoped]
    if not scoped:
        return "merge-base", [], []
    base = scan_base(ctx, lane, binary, files)
    assert ctx.base_dir is not None  # scan_base raised otherwise
    new, pre = fnd.split_new(scoped, ctx.scan_dir, base, ctx.base_dir, ctx.renames)
    return "merge-base", new, pre


def apply_fixtures(
    ctx: Context,
    lane: manifest.Lane,
    files: Sequence[str],
    found: Sequence[fnd.Finding],
    fresh: Sequence[fnd.Finding],
) -> tuple[list[fnd.Finding], list[fnd.Finding], list[fnd.Finding]]:
    """Apply the declared expect-fail fixture contract (``fixtures.py``).

    Returns (findings to classify as before, expected fixture findings, missing
    expectations as blocking findings). A malformed manifest blocks the lane:
    it is never read as "no fixtures".
    """
    try:
        repo = fixture_contract.load().for_repo(ctx.slug)
    except fixture_contract.FixtureManifestError as exc:
        broken = fnd.Finding(
            lane.name,
            "ci-parity/fixture-manifest-invalid",
            "error",
            "ops/ci_parity/expect_fail_fixtures.json",
            1,
            str(exc)[:300],
        )
        return [*fresh, broken], [], []
    if repo is None:
        return list(fresh), [], []
    # The paths this lane actually covered: the whole snapshot for a
    # whole-tree lane, otherwise the changed files it matched.
    if lane.extra.get("scope") == "whole-tree":
        scanned = [
            path
            for path in repo.expected_paths(lane.name)
            if lane.matches(path) and (ctx.scan_dir / path).is_file()
        ]
    else:
        scanned = list(files)
    verdict = fixture_contract.evaluate(repo, lane.name, fresh, scanned, observed=found)
    missing = [
        fnd.Finding(
            lane.name,
            fixture_contract.MISSING_RULE,
            "error",
            path,
            1,
            f"declared expect-fail rule {rule} did not fire on this fixture",
        )
        for path, rule in verdict.missing
    ]
    return list(verdict.kept), list(verdict.expected), missing


def run_lane(ctx: Context, lane: manifest.Lane, sem: WeightedSemaphore) -> dict[str, Any]:
    tool = ctx.loaded.tools[lane.tool]
    files = [f for f in ctx.changed if lane.matches(f)]
    record: dict[str, Any] = {
        "lane": lane.name,
        "tool": lane.tool,
        "version": tool.version,
        "digest": _lane_digest(ctx.loaded, lane),
        "sha": ctx.sha,
        "base": ctx.base,
        "status": "pass",
        "blocking": [],
        "advisory": [],
        "expected": [],
        "new": 0,
        "preexisting": 0,
        "preexisting_blocking": [],
        "baseline": "",
        "incomplete": False,
        "notice": "",
    }
    binary = ctx.loaded.resolve(lane.tool)
    if binary is None:
        record.update(
            status="skip",
            notice=f"{lane.tool} {tool.version} not installed (ops/ci_parity/install.py)",
        )
        return record
    # Same predicate as Org CI: no root config means the check is not applicable
    # and must not run Biome's defaults against the changed files.
    required = [str(name) for name in (lane.extra.get("requires_any_file") or [])]
    if required and not any((ctx.scan_dir / name).is_file() for name in required):
        listed = " or ".join(required)
        record.update(
            status="skip",
            notice=(
                f"{lane.name}: not applicable — no {listed} at the scanned root; "
                "Org CI does not run this check"
            ),
        )
        return record
    ctx = replace(ctx, notices=[], facts={})  # per lane: lanes run concurrently
    weight = sem.acquire(lane.weight)
    started = time.monotonic()
    try:
        found = LANES[lane.name](ctx, lane, binary, files)
    except subprocess.TimeoutExpired:
        found = []
        ctx.notices.append(f"{lane.name}: timed out")
    except (OSError, ValueError) as exc:
        found = []
        ctx.notices.append(f"{lane.name}: {type(exc).__name__}")
    head_notices = list(ctx.notices)
    try:
        scoped = _scope(ctx, lane, files, found)
        try:
            baseline, new, pre = classify(ctx, lane, binary, files, found, scoped)
        except BaselineUnavailable as exc:
            # Unknown never passes: every scoped finding stays new, and the
            # lane is incomplete even when none of them blocks.
            baseline, new, pre = "unavailable", scoped, []
            ctx.notices.append(f"{lane.name}: baseline unavailable — {exc}")
    finally:
        sem.release(weight)
    record["elapsed_ms"] = int((time.monotonic() - started) * 1000)
    mapped = _mapped_rules(ctx, lane)
    # The expect-fail fixture contract judges what the change introduced:
    # fixtures run on the merge-base-classified new findings (#1090 + PARITY-DIFF).
    new, expected, missing = apply_fixtures(ctx, lane, files, found, new)
    for finding in new:
        bucket = "blocking" if fnd.blocks(finding, lane.block, mapped) else "advisory"
        record[bucket].append(finding.as_dict())
    record["expected"] = [finding.as_dict() for finding in expected]
    record["blocking"].extend(finding.as_dict() for finding in missing)
    record["preexisting_blocking"] = [f.as_dict() for f in pre if fnd.blocks(f, lane.block, mapped)]
    record.update(new=len(new), preexisting=len(pre), baseline=baseline)
    record.update(ctx.facts)
    lane_notices = ctx.notices
    if lane_notices:
        record["notice"] = "; ".join(lane_notices)
        if any("SKIP" in n for n in head_notices):
            record["status"] = "skip"
        else:
            record["status"] = "error"
            record["incomplete"] = True
    if record["blocking"]:
        record["status"] = "fail"
    return record


def _scope(
    ctx: Context, lane: manifest.Lane, files: list[str], found: list[fnd.Finding]
) -> list[fnd.Finding]:
    """The findings a lane's CI check judges: whole tree, changed files, or changed lines."""
    scope = lane.extra.get("scope")
    if lane.name == "osv-scanner" or scope == "whole-tree":
        return list(found)
    if scope == "changed-files":
        return [f for f in found if f.path in files]
    return fnd.new_findings(found, ctx.ranges)


def applicable(
    ctx: Context, tiers: Sequence[str], only: Sequence[str] | None = None
) -> list[manifest.Lane]:
    return [
        lane
        for lane in ctx.loaded.lanes.values()
        if lane.tier in tiers
        and (only is None or lane.name in only)
        and any(lane.matches(f) for f in ctx.changed)
    ]


def run_lanes(ctx: Context, lanes: Sequence[manifest.Lane]) -> list[dict[str, Any]]:
    if not lanes:
        return []
    sem = WeightedSemaphore(os.cpu_count() or 2)
    with ThreadPoolExecutor(max_workers=len(lanes)) as pool:
        return list(pool.map(lambda lane: run_lane(ctx, lane, sem), lanes))


# --- snapshot clone, receipts, in-flight ------------------------------------


def _has_commit(clone: Path, sha: str) -> bool:
    probe = subprocess.run(
        ["git", "-C", str(clone), "cat-file", "-e", f"{sha}^{{commit}}"],
        capture_output=True,
        check=False,
    )
    return probe.returncode == 0


def ensure_snapshot(workspace: Path, cache: Path, sha: str, name: str = "clone") -> Path:
    clone = cache / name
    if not (clone / ".git").exists():
        if clone.exists():
            shutil.rmtree(clone)
        subprocess.run(
            ["git", "clone", "-q", "--shared", "--no-checkout", str(workspace), str(clone)],
            check=True,
            capture_output=True,
        )
    if not _has_commit(clone, sha):
        # A shallow workspace cannot be shared: git ignores --shared/--local for
        # a shallow source, so the clone is a copy frozen at creation, with no
        # alternates. Every later commit was then "not a tree" (checkout exit
        # 128) on every run — hosted checkouts are shallow. Fetch it in, from
        # the workspace being scanned: the clone is cached per repository, so
        # its `origin` is whichever workspace created it, and another worktree
        # or clone's commits are not there.
        _git(clone, "fetch", "-q", "--no-tags", str(workspace), sha)
    _git(clone, "-c", "advice.detachedHead=false", "checkout", "-q", "--detach", "--force", sha)
    _git(clone, "clean", "-q", "-f", "-d", "-x")
    return clone


def receipt_dir(cache: Path, sha: str, base: str) -> Path:
    return cache / "receipts" / f"{sha[:12]}__{base[:12]}"


_CORE_SHAS: dict[str, str] = {}


def current_core_sha(ref: str) -> str | None:
    """Core's commit for `ref` now (once per process), or None when unreadable."""
    if ref not in _CORE_SHAS:
        try:
            _CORE_SHAS[ref] = _core_reader().core_commit(ref)
        except (OSError, RuntimeError):
            return None
    return _CORE_SHAS[ref]


def receipt_reusable(loaded: manifest.Manifest, lane: manifest.Lane, data: dict[str, Any]) -> bool:
    """A receipt stands only for the same inputs and only for a real verdict.

    `skip` and `error` are not verdicts: a tool installed since, or a transient
    failure, must get a fresh run instead of silently passing the gate. A lane
    that applies Core's live governance also needs the same Core commit.
    """
    if data.get("digest") != _lane_digest(loaded, lane) or data.get("status") in ("skip", "error"):
        return False
    if data.get("incomplete"):
        return False
    core_ref = lane.extra.get("core_ref")
    if core_ref:
        current = current_core_sha(str(core_ref))
        return current is not None and data.get("core_sha") == current
    return True


def read_receipts(cache: Path, ctx: Context) -> dict[str, dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    directory = receipt_dir(cache, ctx.sha, ctx.base)
    for lane in ctx.loaded.lanes.values():
        path = directory / f"{lane.name}.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if receipt_reusable(ctx.loaded, lane, data):
            found[lane.name] = data
    return found


def write_receipts(cache: Path, ctx: Context, records: Sequence[dict[str, Any]]) -> None:
    directory = receipt_dir(cache, ctx.sha, ctx.base)
    directory.mkdir(parents=True, exist_ok=True)
    for record in records:
        tmp = directory / f".{record['lane']}.tmp"
        tmp.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        tmp.replace(directory / f"{record['lane']}.json")
    receipts = sorted((cache / "receipts").iterdir(), key=lambda p: p.stat().st_mtime, reverse=True)
    for stale in receipts[KEEP_RECEIPTS:]:
        if stale.is_dir() and stale.parent == cache / "receipts":
            shutil.rmtree(stale, ignore_errors=True)


def _inflight_path(cache: Path) -> Path:
    return cache / "inflight.json"


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except (OSError, ValueError):
        return False
    return True


def read_inflight(cache: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(_inflight_path(cache).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) and _alive(int(data.get("pid") or 0)) else None


def cancel_older(cache: Path, sha: str, grace: float | None = None) -> None:
    """Latest-wins: a newer commit's run cancels an older commit's run.

    The older run and every scanner group it recorded get SIGTERM, then SIGKILL
    after `grace`. The run's own handler normally takes its scanners down; the
    recorded groups cover a run that cannot (SIGKILLed, or wedged).
    """
    current = read_inflight(cache)
    if not current or current.get("sha") == sha:
        return
    try:
        pid = int(current["pid"])
        pgid = current.get("pgid")
        run_target = ("pg", int(pgid)) if pgid else ("pid", pid)
    except (ValueError, KeyError, TypeError):
        # A malformed record: nothing to cancel. The clone lock still
        # serializes us behind anything that survives.
        return
    owned = [pg for pg, owner in recorded_groups(cache).items() if owner == pid]
    terminate([run_target, *(("pg", pg) for pg in owned)], grace)
    for pg in owned:
        (_scanners_dir(cache) / str(pg)).unlink(missing_ok=True)


class clone_lock:
    """flock on the snapshot clone; waits up to `wait` seconds."""

    def __init__(self, cache: Path, wait: float) -> None:
        self.path = cache / "clone.lock"
        self.wait = wait
        self.handle: Any = None

    def __enter__(self) -> clone_lock:
        self.handle = self.path.open("w")
        deadline = time.monotonic() + self.wait
        while True:
            try:
                fcntl.flock(self.handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return self
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    self.handle.close()
                    raise TimeoutError("ci-parity: snapshot clone busy") from None
                time.sleep(0.5)

    def __exit__(self, *_exc: object) -> None:
        fcntl.flock(self.handle, fcntl.LOCK_UN)
        self.handle.close()


# --- modes -------------------------------------------------------------------


def build_context(
    loaded: manifest.Manifest, workspace: Path, sha_ref: str, base: str | None, *, nice: bool
) -> Context | None:
    sha = _git(workspace, "rev-parse", sha_ref)
    merge_base = resolve_base(workspace, sha, base)
    if merge_base is None:
        return None
    changed = [
        line
        for line in _git(
            workspace, "diff", "--name-only", "--diff-filter=ACMR", merge_base, sha
        ).splitlines()
        if line
    ]
    slug = repo_slug(workspace)
    cache = cache_dir(loaded, slug)
    return Context(
        loaded=loaded,
        workspace=workspace,
        slug=slug,
        cache=cache,
        scan_dir=cache / "clone",
        sha=sha,
        base=merge_base,
        changed=changed,
        ranges=fnd.changed_ranges(workspace, merge_base, sha),
        nice=nice,
        timeout=LANE_TIMEOUT,
        renames=fnd.parse_renames(
            _git(workspace, "diff", "--name-status", "-M", "--diff-filter=R", merge_base, sha)
        ),
    )


def scan_commit(
    ctx: Context, wait: float, only: Sequence[str] | None = None
) -> list[dict[str, Any]]:
    """Run every applicable lane (or only the named ones) not already receipted."""
    lanes = applicable(ctx, ("fast", "heavy"), only)
    with clone_lock(ctx.cache, wait):
        have = read_receipts(ctx.cache, ctx)
        missing = [lane for lane in lanes if lane.name not in have]
        if missing:
            ensure_snapshot(ctx.workspace, ctx.cache, ctx.sha)
            if any(needs_base_scan(lane) for lane in missing):
                try:
                    base_dir = ensure_snapshot(ctx.workspace, ctx.cache, ctx.base, "clone-base")
                    ctx = replace(ctx, base_dir=base_dir)
                except (subprocess.CalledProcessError, OSError):
                    pass  # base_dir stays None: those lanes report baseline unavailable
            records = run_lanes(ctx, missing)
            write_receipts(ctx.cache, ctx, records)
            have.update({r["lane"]: r for r in records})
    return [have[lane.name] for lane in lanes if lane.name in have]


def summarize(ctx: Context, records: Sequence[dict[str, Any]], *, label: str) -> tuple[str, int]:
    blocking = [f for r in records for f in r.get("blocking", [])]
    advisory = [f for r in records for f in r.get("advisory", [])]
    expected = [f for r in records for f in r.get("expected", [])]
    skipped = [r for r in records if r.get("status") == "skip"]
    incomplete = [r for r in records if is_incomplete(r)]
    new = sum(int(r.get("new") or 0) for r in records)
    pre = sum(int(r.get("preexisting") or 0) for r in records)
    lines = [
        f"ci-parity {label} {ctx.sha[:8]} base {ctx.base[:8]}: lanes={len(records)} "
        f"blocking={len(blocking)} advisory={len(advisory)} skipped={len(skipped)} "
        f"incomplete={len(incomplete)} new={new} preexisting={pre}"
        + (f" expected={len(expected)}" if expected else "")
    ]
    # Declared expect-fail fixture findings (fixtures.py): proof the witness
    # still fires; they do not block.
    for item in expected:
        lines.append("  expect " + fnd.Finding.from_dict(item).render())
    # Every BLOCK line is printed (#950): a truncated list hid 53 of 93
    # findings with no sign they existed. Advisory notes stay capped, but the
    # hidden count is named.
    for item in blocking:
        lines.append("  BLOCK " + fnd.Finding.from_dict(item).render())
    for item in advisory[:ADVISORY_PRINT_CAP]:
        lines.append("  note  " + fnd.Finding.from_dict(item).render())
    if len(advisory) > ADVISORY_PRINT_CAP:
        lines.append(
            f"  ...   {len(advisory) - ADVISORY_PRINT_CAP} more advisory note(s) not shown"
        )
    # Pre-existing findings never block, and are never silently dropped either:
    # each lane names its count, and every one that would block is listed.
    for record in records:
        held = record.get("preexisting_blocking") or []
        if record.get("preexisting"):
            lines.append(
                f"  WARN  {record['lane']}: {record['preexisting']} pre-existing finding(s) "
                f"(present at merge-base {ctx.base[:8]}; baseline {record.get('baseline')}), "
                f"{len(held)} of them would block if new — not blocking"
            )
        for item in held:
            lines.append("  WARN  pre-existing " + fnd.Finding.from_dict(item).render())
    for record in skipped:
        lines.append(
            f"  skip  {record.get('notice') or record['lane'] + ': ' + str(record.get('status'))}"
        )
    for record in incomplete:
        lines.append(f"  INCOMPLETE {record.get('notice') or record['lane'] + ': did not finish'}")
    return "\n".join(lines), len(blocking)


def is_incomplete(record: dict[str, Any]) -> bool:
    """A lane that did not reach a verdict (``error``, or an unavailable baseline)."""
    return bool(record.get("incomplete")) or record.get("status") == "error"


def mode_file(loaded: manifest.Manifest, paths: Sequence[str]) -> int:
    by_repo: dict[Path, list[str]] = {}
    for raw in paths:
        path = Path(raw).resolve()
        if not path.is_file():
            continue
        try:
            repo = toplevel(path)
        except subprocess.CalledProcessError:
            continue
        by_repo.setdefault(repo, []).append(path.relative_to(repo).as_posix())
    output: list[str] = []
    for repo, rels in by_repo.items():
        ranges = (
            fnd.changed_ranges(repo, "HEAD", None)
            if _git(repo, "rev-parse", "--verify", "-q", "HEAD", check=False)
            else {r: [fnd.WHOLE_FILE] for r in rels}
        )
        ctx = Context(
            loaded=loaded,
            workspace=repo,
            slug=repo_slug(repo),
            cache=cache_dir(loaded, repo_slug(repo)),
            scan_dir=repo,
            sha="worktree",
            base="HEAD",
            changed=rels,
            ranges={r: ranges.get(r, []) for r in rels},
            nice=False,
            timeout=FILE_MODE_TIMEOUT,
        )
        records = run_lanes(ctx, applicable(ctx, ("fast",)))
        findings = [f for r in records for f in r.get("blocking", []) + r.get("advisory", [])]
        for item in findings[:20]:
            output.append(fnd.Finding.from_dict(item).render())
    if output:
        print("ci-parity (edited lines):\n  " + "\n  ".join(output))
    return 0


def mode_commit(
    loaded: manifest.Manifest, workspace: Path, sha_ref: str, base: str | None, background: bool
) -> int:
    if background:
        log = cache_dir(loaded, repo_slug(workspace)) / "commit.log"
        argv = [
            sys.executable,
            str(Path(__file__).resolve()),
            "--commit",
            sha_ref,
            "--workspace",
            str(workspace),
        ]
        if base:
            argv += ["--base", base]
        with log.open("ab") as handle:
            subprocess.Popen(
                argv, stdout=handle, stderr=handle, stdin=subprocess.DEVNULL, start_new_session=True
            )
        return 0
    ctx = build_context(loaded, workspace, sha_ref, base, nice=True)
    if ctx is None:
        print(
            f"ci-parity commit {sha_ref}: cannot-evaluate — merge-base unresolved "
            "(shallow history or missing base; no parent-commit fallback)"
        )
        return 0
    if not applicable(ctx, ("fast", "heavy")):
        return 0
    with cleanup_on_signal(ctx.cache):
        return _commit_run(ctx)


def _commit_run(ctx: Context) -> int:
    reap_orphans(ctx.cache)
    cancel_older(ctx.cache, ctx.sha)
    # The group is recorded only when this run leads it (a background run is a
    # session leader): a foreground run shares its caller's group, which a
    # newer run must never signal.
    leader = os.getpgid(0) == os.getpid()
    _inflight_path(ctx.cache).write_text(
        json.dumps(
            {
                "sha": ctx.sha,
                "pid": os.getpid(),
                "pgid": os.getpid() if leader else None,
                "started": time.time(),
            }
        ),
        encoding="utf-8",
    )
    try:
        records = scan_commit(ctx, wait=LANE_TIMEOUT)
    finally:
        current = read_inflight(ctx.cache)
        if current and current.get("pid") == os.getpid():
            _inflight_path(ctx.cache).unlink(missing_ok=True)
    text, _ = summarize(ctx, records, label="commit")
    print(text)
    return 0


def mode_gate(
    loaded: manifest.Manifest,
    workspace: Path,
    sha_ref: str,
    base: str | None,
    only: Sequence[str] | None = None,
) -> int:
    ctx = build_context(loaded, workspace, sha_ref, base, nice=True)
    if ctx is None:
        print(
            f"ci-parity gate {sha_ref}: BLOCK cannot-evaluate — merge-base unresolved "
            "(shallow history or missing base; no parent-commit fallback); "
            "unknown never passes"
        )
        return EXIT_INCOMPLETE
    if not applicable(ctx, ("fast", "heavy"), only):
        print(f"ci-parity gate {ctx.sha[:8]}: no lane applies to this change")
        return 0
    wait = float(os.environ.get("L9_CI_PARITY_WAIT") or DEFAULT_WAIT)
    try:
        with cleanup_on_signal(ctx.cache):
            reap_orphans(ctx.cache)
            records = scan_commit(ctx, wait=wait, only=only)
    except TimeoutError:
        print(
            f"ci-parity gate {ctx.sha[:8]}: BLOCK incomplete — scan still running after "
            f"{int(wait)}s (L9_CI_PARITY_WAIT); unknown never passes"
        )
        return EXIT_INCOMPLETE
    text, blocking = summarize(ctx, records, label="gate")
    print(text)
    if blocking:
        return EXIT_BLOCK
    return EXIT_INCOMPLETE if any(is_incomplete(r) for r in records) else 0


def mode_status(loaded: manifest.Manifest, workspace: Path) -> int:
    cache = cache_dir(loaded, repo_slug(workspace))
    inflight = read_inflight(cache)
    running = str(inflight.get("sha", ""))[:8] if inflight else "none"
    print(f"ci-parity: repo={repo_slug(workspace)} inflight={running}")
    for directory in sorted(
        (cache / "receipts").glob("*"), key=lambda p: p.stat().st_mtime, reverse=True
    ):
        verdicts = []
        for path in sorted(directory.glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            verdicts.append(f"{data['lane']}={data['status']}")
        print(f"  {directory.name}: {' '.join(verdicts)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--file", nargs="+")
    mode.add_argument("--commit")
    mode.add_argument("--gate")
    mode.add_argument("--status", action="store_true")
    parser.add_argument("--workspace", type=Path)
    parser.add_argument("--base")
    parser.add_argument("--background", action="store_true")
    parser.add_argument(
        "--lanes",
        help="--gate only: comma-separated lane names to run (default: every applicable lane)",
    )
    args = parser.parse_args(argv)
    if manifest.disabled():
        print("ci-parity: disabled (L9_CI_PARITY=0)")
        return 0
    loaded = manifest.load()
    if args.file:
        return mode_file(loaded, args.file)
    workspace = toplevel((args.workspace or Path.cwd()).resolve())
    if args.status:
        return mode_status(loaded, workspace)
    if args.commit:
        return mode_commit(loaded, workspace, args.commit, args.base, args.background)
    only = None
    if args.lanes:
        only = [name.strip() for name in args.lanes.split(",") if name.strip()]
        unknown = sorted(set(only) - set(loaded.lanes))
        if unknown:
            parser.error(f"--lanes: unknown lane(s) {', '.join(unknown)}")
    return mode_gate(loaded, workspace, args.gate, args.base, only)


if __name__ == "__main__":
    raise SystemExit(main())
