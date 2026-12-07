from __future__ import annotations

import json
import os
import shlex
import shutil
import sys
from pathlib import Path

from peer_execution.imports import load_module
from peer_execution.inference_route import (
    InferenceRouteError,
    credential_bound,
    load_route,
    worker_environment,
)
from peer_execution.provider import (
    CanonicalExecutionRequest,
    CanonicalProviderResult,
    ProviderInvocation,
    ProviderProbe,
)
from peer_execution.runner import dispatch_timeout_evidence
from peer_execution.subprocess_runner import run_argv

#: The PreToolUse hook Program Execution registers in every worker window it
#: launches. PE carries its own enforcement into its own windows; the host-wide
#: Claude wrapper does not reach Program Execution and is not relied on here.
WORKER_EFFECT_HOOK = (
    "environment/program-execution/integrations/autonomy-control-plane/worker_effect_hook.py"
)
#: Records the worker process each launch starts, so the session-debt Stop gate
#: can tell a genuine worker from a copy of its files (A5, #1443).
WORKER_PROCESS = (
    "environment/program-execution/integrations/autonomy-control-plane/worker_process.py"
)

#: The enforcement surface a Claude worker window runs behind. Without all of
#: these the hook has nothing to authorize through, so a window would write
#: with root authority nobody checked.
HOOK_SURFACE_PATHS = (
    WORKER_EFFECT_HOOK,
    "environment/program-execution/integrations/autonomy-control-plane/program_authority.py",
    "autonomy/adapters/tool_hook.py",
    "ops/autonomy/local_execution_gate.py",
)

#: Every tool through which a window can cause an effect. A tool matched here
#: that the root capability map does not know is refused by the hook, never
#: defaulted to a read.
WORKER_EFFECT_MATCHER = "Bash|Edit|Write|MultiEdit|NotebookEdit"
WORKER_EFFECT_HOOK_TIMEOUT_SECONDS = 60

#: A worker window executes one rendered contract; it is not an operator
#: session. Loading the operator's user-level settings gave every window the
#: whole interactive surface -- plugins, MCP servers, session hooks and the
#: full rule corpus -- which measured ~107k tokens of context creation per
#: window against ~8k without it, and is where the host session receipts in a
#: task worktree came from. The window therefore loads the target repository's
#: own settings only, and no MCP server at all. What governs its effects is
#: explicit and travels with it: the tool allowlist rendered from the
#: contract, and the effect hook registered through `--settings`, which hands
#: every allowed effect to the root execution gate.
WORKER_SETTING_SOURCES = "project,local"

#: This provider passes the worker instruction to `claude -p` as one argv
#: string, and Linux caps a single argument at 128 KiB (MAX_ARG_STRLEN). An
#: instruction past this bound is refused before the window is launched rather
#: than failing as E2BIG inside it. The bound is this transport's, not the
#: instruction's: providers that hand over the request as a file have none.
MAX_ARGV_INSTRUCTION_BYTES = 100_000

#: The pre-existing untracked wiring a worker worktree carries. The rendered
#: contract defines these as not changes, but a worker derives its
#: changed_files claim from `git status`, where the links appear as untracked
#: files and get claimed. The worker's process therefore carries a
#: command-scope `core.excludesfile` (GIT_CONFIG_*) naming a file with these
#: entries, written in the worktree's own gitdir — no repository file, no
#: common-config mutation, no other checkout affected.
WORKER_GIT_EXCLUDES_CONTENT = ".cursor-commands\n.cursor/\n.l9/\n"
WORKER_GIT_EXCLUDES_NAME = "worker-git-excludes"
#: G3b (P1-F): the roots that wiring lives under. The excludes file names only the
#: untracked entries under them that exist when the window launches, each anchored to
#: the worktree root -- never a whole root. A blanket `.l9/` hid every file a worker
#: later wrote there from its own `git status`, so its changed-files claim and the
#: target state diverged. (`WORKER_GIT_EXCLUDES_CONTENT` above names the same roots and
#: is kept only as the legacy description; the file is written by
#: `_scoped_wiring_excludes`.) Tracked files are never hidden by an excludes file.
WORKER_WIRING_ROOTS = (".cursor-commands", ".cursor", ".l9")
#: Bound on the wiring entries excluded, so a huge wiring tree cannot stall launch.
MAX_WIRING_EXCLUDES = 4096
#: Task-private scratch, under the provider's runtime root, instead of a shared /tmp.
WORKER_SCRATCH_DIR = "scratch"


def _gitignore_literal(path: str) -> str:
    """``path`` as a gitignore line that matches exactly that path from the root."""
    escaped = "".join("\\" + ch if ch in "*?[]\\!#" else ch for ch in path)
    if escaped.endswith(" "):
        escaped = escaped[:-1] + "\\ "
    return "/" + escaped


def _scoped_wiring_excludes(worktree: Path) -> str:
    """The excludes file content: the untracked wiring present now, path by path."""
    try:
        listed = run_argv(
            ["git", "-C", str(worktree), "ls-files", "--others", "-z", "--", *WORKER_WIRING_ROOTS],
            cwd=worktree,
            timeout_seconds=10,
            environment={},
        )
    except (OSError, ValueError):
        return ""
    if listed.exit_code != 0:
        # Unknown wiring: hide nothing rather than hide target files. The worker then
        # claims the wiring, which the Controller's scope gate refuses visibly.
        return ""
    entries = sorted(entry for entry in (listed.stdout or "").split("\0") if entry)
    return "".join(_gitignore_literal(entry) + "\n" for entry in entries[:MAX_WIRING_EXCLUDES])


def worker_scratch_directory(runtime_root: Path, task_id: str, execution_id: str) -> Path:
    """A task-private scratch directory under the provider's runtime root."""
    safe = [
        "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in part).strip(".") or "_"
        for part in (task_id, execution_id)
    ]
    path = runtime_root / WORKER_SCRATCH_DIR / safe[0] / safe[1]
    path.mkdir(parents=True, exist_ok=True)
    return path


#: Authority fields the live hook needs, and nothing else. The sidecar carries
#: more (campaign/graph/action ids, capabilities, the peer binding); exporting
#: those into a worker's environment would widen what a compromised worker can
#: read without widening anything it can do. The hook owns the mapping because
#: it is the reader; the provider exports exactly what the hook will check.
_AUTHORITY_ENVIRONMENT: dict[str, str] = dict(
    load_module(
        Path(__file__).resolve().parents[2]
        / "integrations/autonomy-control-plane/worker_effect_hook.py",
        "pes_claude_worker_effect_hook",
    ).AUTHORITY_ENVIRONMENT
)


class ClaudeCodeProvider:
    provider_id = "claude-code-direct"

    def __init__(self, runtime_root: str | Path, repository_root: str | Path) -> None:
        self.runtime_root = Path(runtime_root).resolve()
        self.repository_root = Path(repository_root).resolve()

    def probe(self, context) -> ProviderProbe:
        executable = shutil.which("claude")
        required = [
            self.repository_root / "autonomy/adapters/claude_code/adapter.py",
            self.repository_root / "autonomy/adapters/conformance.py",
            *(self.repository_root / relative for relative in HOOK_SURFACE_PATHS),
        ]
        missing = [str(path) for path in required if not path.is_file()]
        metadata = self._provider_metadata()
        route_blocked = self._route_blocked_reason()
        if route_blocked is not None:
            return ProviderProbe(
                status="BLOCKED",
                blocked_reason=route_blocked,
                evidence=(
                    {"type": "executable", "path": executable},
                    {"type": "inference_route", "bound": False},
                    {"type": "provider_metadata", **metadata},
                ),
                observed_capabilities=("inspect", "local_write", "artifact_production"),
            )
        if executable is None:
            return ProviderProbe(
                status="BLOCKED",
                blocked_reason="claude executable is absent",
                evidence=(
                    {"type": "executable", "path": None},
                    {"type": "path_probe", "missing": missing},
                    {"type": "provider_metadata", **metadata},
                ),
                observed_capabilities=("inspect", "local_write", "artifact_production"),
            )
        return ProviderProbe(
            status="PASS" if not missing else "BLOCKED",
            blocked_reason=(
                None if not missing else "root-autonomy Claude Code provider is unavailable"
            ),
            evidence=(
                {"type": "executable", "path": executable},
                {"type": "path_probe", "missing": missing},
                {"type": "provider_metadata", **metadata},
            ),
            observed_capabilities=("inspect", "local_write", "artifact_production"),
        )

    def _route_blocked_reason(self) -> str | None:
        """Why the host's inference route cannot serve a worker, or None."""
        try:
            route = load_route(self.provider_id)
        except InferenceRouteError as exc:
            return f"inference route is invalid: {exc}"
        if route is not None and not credential_bound(route):
            return f"inference route credential {route.credential_name} is not bound"
        return None

    def _provider_metadata(self) -> dict[str, object]:
        try:
            route = load_route(self.provider_id)
        except InferenceRouteError:
            route = None
        env = {**os.environ, **(route.env if route is not None else {})}
        model = env.get("ANTHROPIC_MODEL") or env.get("CLAUDE_MODEL")
        metadata: dict[str, object] = {
            "provider_surface": "claude-code-cli",
            "backend_mode": (
                "custom_anthropic_compatible"
                if env.get("ANTHROPIC_BASE_URL")
                else "anthropic_default"
            ),
            "model_hint": model,
        }
        if route is not None:
            metadata.update(route.metadata())
        return metadata

    def _authority_environment(self, request: CanonicalExecutionRequest) -> dict[str, str]:
        """Task-scoped root authority for the worker window, or fail closed.

        A window that requests mutation without carrying root authority has no
        way to authorize its own effects, and the campaign would only discover
        that after the writes existed.
        """
        authority = request.autonomy_authority
        mutating = bool(set(request.requested_capabilities) & {"local_write", "destructive_change"})
        if authority is None:
            if mutating:
                raise ValueError(
                    "MUTATING_WINDOW_WITHOUT_ROOT_AUTHORITY: "
                    f"{request.task_id} carries no autonomy authority"
                )
            return {}
        environment: dict[str, str] = {}
        for name, field in _AUTHORITY_ENVIRONMENT.items():
            value = authority.get(field)
            if value is None or not str(value).strip():
                # The digest and attempt number are what let the hook resolve
                # this window's environment back to the persisted grant
                # receipt; without them the environment is not a lookup key
                # for recorded authority, it is a bare claim.
                raise ValueError(f"ROOT_AUTHORITY_INCOMPLETE: missing {field!r}")
            environment[name] = str(value)
        parent = authority.get("program_parent") or {}
        for name, field in (
            ("L9_PROGRAM_LEASE_ID", "lease_id"),
            ("L9_PROGRAM_WORKTREE", "worktree"),
        ):
            value = parent.get(field)
            if value is not None and str(value).strip():
                environment[name] = str(value)
        return environment

    def _worker_recorder(self, request: CanonicalExecutionRequest):  # noqa: ANN202
        """Record the worker process this launch starts against its attempt.

        The record is what lets the session-debt Stop gate defer only inside a
        process this controller started (``worker_process.launched_ancestor``).
        A launch whose process cannot be recorded is refused: the worker would
        run, but nothing could tell it apart from a session forging its files.
        """
        # Controller-side code: loaded from this provider's own checkout, not from
        # the repository the worker runs against.
        own_root = Path(__file__).resolve().parents[4]
        process = load_module(own_root / WORKER_PROCESS, "pes_claude_worker_process")
        authority = dict(request.autonomy_authority or {})

        def record(pid: int) -> None:
            process.record_worker_process(authority, pid)

        return record

    def _worker_settings(self) -> str:
        """Session settings that put the effect hook in front of every effect.

        Passed inline so the registration cannot be edited on disk between
        render and launch. The hook runs on this interpreter: it is the one
        that can import the root autonomy runtime the authorizer asks.
        """
        hook = self.repository_root / WORKER_EFFECT_HOOK
        command = f"{shlex.quote(sys.executable)} {shlex.quote(str(hook))}"
        return json.dumps(
            {
                "hooks": {
                    "PreToolUse": [
                        {
                            "matcher": WORKER_EFFECT_MATCHER,
                            "hooks": [
                                {
                                    "type": "command",
                                    "command": command,
                                    "timeout": WORKER_EFFECT_HOOK_TIMEOUT_SECONDS,
                                }
                            ],
                        }
                    ]
                }
            },
            sort_keys=True,
            separators=(",", ":"),
        )

    @staticmethod
    def _instruction_argument(request: CanonicalExecutionRequest) -> str:
        """The worker instruction as one argv string, or a refusal."""
        size = len(request.worker_instruction.encode("utf-8"))
        if size > MAX_ARGV_INSTRUCTION_BYTES:
            raise ValueError(
                f"WORKER_INSTRUCTION_TOO_LARGE: {size} bytes exceeds the "
                f"{MAX_ARGV_INSTRUCTION_BYTES}-byte argv bound of the Claude CLI transport"
            )
        return request.worker_instruction

    @staticmethod
    def _worker_git_excludes(worktree: Path) -> tuple[Path, dict[str, str]] | None:
        """Write a worker-scoped git excludes file and return its env binding.

        Returns ``(path, env)`` where ``env`` injects ``core.excludesfile``
        through GIT_CONFIG_* command scope, so only this worker's own git
        processes (and nothing the runner or the Controller observes) see the
        wiring excluded. ``None`` when the worktree's gitdir cannot be
        resolved — the window still runs, without the excludes.
        """
        try:
            resolved = run_argv(
                [
                    "git",
                    "-C",
                    str(worktree),
                    "rev-parse",
                    "--path-format=absolute",
                    "--git-path",
                    ".",
                ],
                cwd=worktree,
                timeout_seconds=10,
                environment={},
            )
        except (OSError, ValueError):
            return None
        text = (resolved.stdout or "").strip()
        if not text or resolved.exit_code != 0:
            return None
        try:
            # `--path-format=absolute` names the gitdir outright; a git that
            # predates it yields a cwd-relative path, which must resolve
            # against the worktree — never the provider's own cwd.
            raw = Path(text)
            gitdir = raw.resolve() if raw.is_absolute() else (worktree / raw).resolve()
            if not gitdir.is_dir():
                return None
            target = gitdir / WORKER_GIT_EXCLUDES_NAME
            target.write_text(_scoped_wiring_excludes(worktree), encoding="utf-8")
        except OSError:
            return None
        return (
            target,
            {
                "GIT_CONFIG_COUNT": "1",
                "GIT_CONFIG_KEY_0": "core.excludesfile",
                "GIT_CONFIG_VALUE_0": str(target),
            },
        )

    def _worker_scratch(self, request: CanonicalExecutionRequest) -> Path:
        """This window's task-private scratch directory, created.

        A window that carries root authority gets the directory the effect
        hook admits writes into: derived by `program_authority` from the
        recorded workspace, task and attempt alone, so the two cannot disagree.
        A window without authority runs no effect hook, and keeps its scratch
        under the provider's runtime root.
        """
        authority = request.autonomy_authority
        if authority is None:
            return worker_scratch_directory(
                self.runtime_root, request.task_id, request.execution_id
            )
        program_authority = load_module(
            Path(__file__).resolve().parents[2]
            / "integrations/autonomy-control-plane/program_authority.py",
            "pes_claude_program_authority",
        )
        try:
            path = program_authority.worker_scratch_path(
                str(authority["workspace"]),
                str(authority["task_id"]),
                int(str(authority["attempt_number"])),
            )
        except (KeyError, ValueError) as exc:
            raise ValueError(f"ROOT_AUTHORITY_INCOMPLETE: cannot derive scratch: {exc}") from exc
        path.mkdir(parents=True, exist_ok=True)
        return path

    def invoke(self, request: CanonicalExecutionRequest) -> ProviderInvocation:
        permission_profile = dict(request.permission_profile)
        renderer = load_module(
            Path(__file__).with_name("permission_renderer.py"),
            "pes_claude_permission_renderer",
        )
        scratch = self._worker_scratch(request)
        permissions = renderer.render_permissions(
            permission_profile,
            request.rendered_contract,
            scratch=scratch,
        )
        argv = [
            "claude",
            "-p",
            self._instruction_argument(request),
            "--output-format",
            "json",
            "--allowedTools",
            ",".join(permissions["allowed"]),
            "--disallowedTools",
            ",".join(permissions["denied"]),
            "--setting-sources",
            WORKER_SETTING_SOURCES,
            "--strict-mcp-config",
        ]
        if "max_turns" in request.inference_budget:
            argv += ["--max-turns", str(int(request.inference_budget["max_turns"]))]
        authority_environment = self._authority_environment(request)
        if authority_environment:
            argv.extend(["--settings", self._worker_settings()])
        route = load_route(self.provider_id)
        environment = {
            # Host-local backend (ADR-0020); its credential lives only in this
            # dict and the worker it is handed to. Unbound raises, never falls back.
            **(worker_environment(route) if route is not None else {}),
            "L9_AUTONOMY_REQUIRED": "1",
            "L9_PE_WORKER": "1",
            "L9_PROGRAM_LOCK_DIGEST": request.program_lock_digest,
            # The task-private scratch directory, in place of a shared /tmp (P1-F).
            "TMPDIR": str(scratch),
            "TMP": str(scratch),
            "TEMP": str(scratch),
            "L9_PE_SCRATCH": str(scratch),
            **authority_environment,
        }
        excludes = self._worker_git_excludes(Path(request.worktree_ref).resolve())
        if excludes is not None:
            environment.update(excludes[1])
        # The interpreter the controller validates with (pec.exec_env, PEC-7); the route,
        # lock, authority and excludes variables above always win over it.
        environment = {
            **worker_exec_environment(Path(request.worktree_ref).resolve()),
            **environment,
        }
        result = run_argv(
            argv,
            cwd=Path(request.worktree_ref).resolve(),
            timeout_seconds=int(request.timeout_budget["dispatch_seconds"]),
            environment=environment,
            on_start=self._worker_recorder(request) if authority_environment else None,
        )
        excerpts = load_module(
            Path(__file__).with_name("excerpts.py"),
            "pes_claude_excerpts",
        )
        parser = load_module(
            Path(__file__).with_name("stream_parser.py"),
            "pes_claude_stream_parser",
        )
        parse_error: str | None = None
        try:
            host = parser.parse_claude_json(result.stdout)
        except (TypeError, ValueError) as exc:
            host = {"is_error": True}
            parse_error = type(exc).__name__
        payload = host.get("result_payload")
        if not isinstance(payload, dict):
            payload = {}
        status = "PASS" if result.exit_code == 0 and not host.get("is_error") else "FAIL"
        # The dispatch cap killed the worker. Its truncated or empty stdout is a
        # consequence of the kill, not a host that wrote bad JSON: reporting it
        # as MALFORMED_HOST_OUTPUT / HOST_EXECUTION_FAILED hid the real cause.
        timeout_evidence = (
            dispatch_timeout_evidence(
                int(request.timeout_budget["dispatch_seconds"]), result.duration_seconds
            )
            if result.timed_out
            else None
        )
        if timeout_evidence is not None:
            status = "FAIL"
        usage = host.get("usage") if isinstance(host.get("usage"), dict) else {}
        denials = host.get("permission_denials")
        denial_tools = (
            [
                item.get("tool_name")
                for item in denials
                if isinstance(item, dict) and item.get("tool_name")
            ]
            if isinstance(denials, list)
            else []
        )
        host_errors = host.get("errors") if isinstance(host.get("errors"), list) else None
        stdout_text = excerpts.allowlisted_excerpt(result.stdout)
        stderr_text = excerpts.allowlisted_excerpt(result.stderr)
        diagnostics = {
            "type": "claude_code_execution",
            "stdout_digest": result.stdout_digest,
            "stderr_digest": result.stderr_digest,
            "num_turns": host.get("num_turns"),
            "is_error": host.get("is_error"),
            "subtype": host.get("subtype"),
            "stop_reason": host.get("stop_reason"),
            "terminal_reason": host.get("terminal_reason"),
            "host_errors": host_errors,
            "permission_denial_tools": denial_tools,
            "result_type": type(host.get("result")).__name__,
            "payload_keys": sorted(payload.keys()),
            "changed_files_type": type(payload.get("changed_files")).__name__,
            "stdout_excerpt": stdout_text,
            "stderr_excerpt": stderr_text,
        }
        transport_evidence = dict(result.to_evidence())
        fail_error: dict[str, object] = {
            "type": "claude_code_error",
            "exit_code": result.exit_code,
            "stderr_digest": result.stderr_digest,
            "stdout_digest": result.stdout_digest,
            "parse_error": parse_error,
            "subtype": host.get("subtype"),
            "host_errors": host_errors,
            "stdout_excerpt": stdout_text,
            "stderr_excerpt": stderr_text,
        }
        if timeout_evidence is not None:
            diagnostics["dispatch_timeout"] = timeout_evidence
            fail_error["dispatch_timeout"] = timeout_evidence
            fail_error["message"] = timeout_evidence["message"]
        if status == "FAIL":
            # Allowlisted diagnostics only — no arbitrary CLI/JSON dumps.
            # Digests stay; structured host fields above carry triage.
            diagnostics["stdout_text"] = stdout_text
            diagnostics["stderr_text"] = stderr_text
            fail_error["stdout_text"] = stdout_text
            fail_error["stderr_text"] = stderr_text
            transport_evidence["stdout_text"] = stdout_text
            transport_evidence["stderr_text"] = stderr_text
        provider_result = CanonicalProviderResult(
            execution_id=request.execution_id,
            status=status,
            structured_payload=payload,
            raw_output_digest=result.stdout_digest,
            provider_metadata=self._provider_metadata(),
            usage=usage,
            session_or_run_id=(
                str(host.get("session_id")) if host.get("session_id") is not None else None
            ),
            observed_capabilities=("inspect", "local_write", "artifact_production"),
            errors=() if status == "PASS" else (fail_error,),
            transport_evidence_refs=(transport_evidence,),
        )
        adapter_error_code = None
        if timeout_evidence is not None:
            # A literal, so the failure-mapping conformance scan sees it.
            adapter_error_code = "DISPATCH_TIMEOUT"
        elif status != "PASS":
            adapter_error_code = "MALFORMED_HOST_OUTPUT" if parse_error else "HOST_EXECUTION_FAILED"
        return ProviderInvocation(
            status=status,
            adapter_error_code=adapter_error_code,
            evidence=(diagnostics,),
            result=provider_result,
        )

    def poll(self, request, state) -> ProviderInvocation:
        return ProviderInvocation(
            status="BLOCKED",
            state=state,
            evidence=({"type": "poll_not_applicable", "execution_id": request.execution_id},),
        )

    def cancel(self, request, state) -> ProviderInvocation:
        return ProviderInvocation(
            status="UNSUPPORTED",
            state=state,
            evidence=({"type": "cancellation_unsupported", "execution_id": request.execution_id},),
        )


PROVIDER_CLASS = ClaudeCodeProvider


# --- PEC-7: the worker resolves the interpreter the controller validates with --------------
# Kept at the end of the module so the change stays clear of the other lanes' hunks above.

#: The one execution-environment resolution the PE controller validates with.
EXEC_ENV_MODULE = (
    Path(__file__).resolve().parents[2]
    / "core/program-execution-controller-template/scripts/pec/exec_env.py"
)
#: The PEC context signal: the validation interpreter the container exports
#: (environment/program-execution/container/inner.sh, `export L9_PE_PYTHON`).
PEC_PYTHON_ENV = "L9_PE_PYTHON"


def worker_exec_environment(worktree: Path) -> dict[str, str]:
    """The interpreter variables pec.exec_env resolves for *worktree*, as overrides.

    The controller re-runs every validation command through
    ``pec.exec_env.resolve_exec_env`` (one resolution for both sides, per that module's
    contract). The worker must see the same interpreter, or its own ``python -m pytest``
    resolves another environment and the controller's ``worker_validation_claim`` fails the
    batch. Only PATH and VIRTUAL_ENV, plus PYTHONPATH when the resolution sets it, and only
    where they differ from the inherited environment: with nothing different, the worker
    environment is exactly what it was. A resolution that cannot be made leaves the inherited
    values; the controller reports that failure on its own side.

    Outside a PEC context nothing is resolved at all, so an ordinary host's worker
    environment is byte-identical to before: the signal is ``L9_PE_PYTHON``, which the PEC
    container exports before the campaign (``container/inner.sh``) and which
    ``pec.exec_env`` itself treats as the campaign's interpreter (``_ENV_OVERRIDE``).
    """
    if not os.environ.get(PEC_PYTHON_ENV, "").strip():
        return {}
    exec_env = load_module(EXEC_ENV_MODULE, "pes_claude_pec_exec_env")
    try:
        resolved = exec_env.resolve_exec_env(worktree).env
    except exec_env.ExecEnvError:
        return {}
    keys = ["PATH", "VIRTUAL_ENV"]
    if resolved.get("PYTHONPATH"):
        keys.append("PYTHONPATH")
    overrides = {
        key: resolved[key]
        for key in keys
        if key in resolved and resolved[key] != os.environ.get(key)
    }
    # The resolution strips the variables that steer Python's imports from what it
    # inherited (pec.exec_env._IMPORT_PATH_INJECTORS); the worker must not get them back
    # from the environment it is merged onto. The runner can only add over os.environ, so
    # an inherited one the resolution did not set is blanked: Python treats an empty
    # PYTHONPATH / PYTHONHOME / PYTHONSTARTUP / PYTHONUSERBASE exactly as an unset one.
    for name in getattr(exec_env, "_IMPORT_PATH_INJECTORS", ("PYTHONPATH",)):
        if os.environ.get(name) and not resolved.get(name):
            overrides[name] = ""
    return overrides
