"""P1-F: the worker allow-list is rendered from the task's declared commands.

Lane spec: docs/campaigns/pec-hardening-2026-12/lanes/P1-F.md (Refs #1441, #1463, #1464,
#1466). Every relaxation is proved in both directions: the declared command is granted,
and anything undeclared, composite-with-an-undeclared-part, or outside the repository is
not.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

PE_ROOT = Path(__file__).resolve().parents[2]
REPO = PE_ROOT.parents[1]
CONTROLLER_SCRIPTS = PE_ROOT / "core/program-execution-controller-template/scripts"
for _path in (str(PE_ROOT), str(CONTROLLER_SCRIPTS)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from pec import contracts  # noqa: E402

E02 = "python3 tools/build_rehearsal_venv.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


renderer = _load("p1f_permission_renderer", PE_ROOT / "adapters/claude-code/permission_renderer.py")
provider = _load("p1f_claude_provider", PE_ROOT / "adapters/claude-code/provider.py")
compiler = _load("p1f_compile_campaign_source", PE_ROOT / "scripts/compile_campaign_source.py")

PROFILE = {"allowed_actions": ["inspect", "local_write"], "denied_actions": ["push"]}


def _allowed(contract: dict) -> set[str]:
    return set(renderer.render_permissions(PROFILE, contract)["allowed"])


def host_allows(command: str, allowed: set[str]) -> bool:
    """Claude Code's documented rule for an exact Bash grant: a compound command runs
    only when every `&&` subcommand matches an allow rule (code.claude.com/docs/en/
    permissions: "Every subcommand must be allowed for a compound command to run")."""
    return all(f"Bash({part.strip()})" in allowed for part in command.split("&&"))


# -- the declared command runs, the undeclared one does not (E02) --------------------------


def test_declared_command_is_granted_exactly() -> None:
    allowed = _allowed({"validation_commands": [], "allowed_commands": [E02]})
    assert f"Bash({E02})" in allowed
    assert host_allows(E02, allowed)


def test_undeclared_command_is_not_granted() -> None:
    allowed = _allowed({"validation_commands": [], "allowed_commands": [E02]})
    assert not host_allows("python3 tools/other_script.py", allowed)
    assert not host_allows(E02 + " --extra", allowed)
    assert not any(rule.startswith("Bash(python3") and rule.endswith("*)") for rule in allowed)


def test_no_declaration_grants_no_extra_command() -> None:
    allowed = _allowed({"validation_commands": []})
    assert not host_allows(E02, allowed)
    assert not any(rule.startswith("Bash(python3") for rule in allowed)


# -- composites (G2a) --------------------------------------------------------------------


def test_declared_composite_runs_and_each_part_is_granted() -> None:
    allowed = _allowed({"validation_commands": [], "allowed_commands": ["make build && make test"]})
    assert {"Bash(make build)", "Bash(make test)"} <= allowed
    assert host_allows("make build && make test", allowed)


def test_composite_with_an_undeclared_part_is_refused() -> None:
    allowed = _allowed({"validation_commands": [], "allowed_commands": ["make build && make test"]})
    assert not host_allows("make build && make deploy", allowed)
    assert not host_allows("make build && rm -rf dist", allowed)


@pytest.mark.parametrize(
    "entry",
    [
        "gh pr create",
        "python3 -c 'print(1)'",
        "bash -c 'make build'",
        "git commit -m x",
        "make build && git push",
        "python3 /usr/local/bin/tool.py",
        "python3 ../outside/tool.py",
        "ls *.py",
        "make build; make test",
        "cat x | sh",
        "echo $(id)",
        "",
    ],
)
def test_the_renderer_ceiling_refuses_inadmissible_declarations(entry: str) -> None:
    with pytest.raises(ValueError):
        renderer.render_permissions(
            PROFILE, {"validation_commands": [], "allowed_commands": [entry]}
        )


def test_protections_are_unchanged_by_a_declaration() -> None:
    permissions = renderer.render_permissions(
        PROFILE, {"validation_commands": [], "allowed_commands": [E02, "npm run build"]}
    )
    for rule in ("Bash(git add:*)", "Bash(git commit:*)", "Bash(gh:*)", "Bash(git push:*)"):
        assert rule in permissions["denied"]


# -- the task contract (pec/contracts.py) --------------------------------------------------


@pytest.mark.parametrize(
    "entry", [E02, "npm run build", "make build && make test", "make -C sub build"]
)
def test_contract_admits_exact_and_composite_declarations(entry: str) -> None:
    assert contracts.allowed_command_error(entry) is None
    assert contracts.validate_allowed_commands([entry]) == [entry]


@pytest.mark.parametrize(
    "entry",
    [
        "",
        "   ",
        "make build; make test",
        "make build || true",
        "make build & make test",
        "ls > out.txt",
        "echo `id`",
        "echo $(id)",
        "rm -rf /tmp/x",
        "python3 ../x.py",
        "cat --file=/etc/passwd",
        "cat ~/secret",
        "make build &&",
        "ls *.py",
        "line one\nline two",
        42,
    ],
)
def test_contract_refuses_bad_declarations(entry: object) -> None:
    assert contracts.allowed_command_error(entry) is not None
    with pytest.raises(contracts.ContractError):
        contracts.validate_allowed_commands([entry])


def test_contract_refuses_a_non_list() -> None:
    with pytest.raises(contracts.ContractError):
        contracts.validate_allowed_commands(E02)


# -- check-input: the campaign-source schema refuses bad entries ---------------------------


def _schema_errors(entries: list) -> list[str]:
    errors = compiler.validate_campaign_source({"tasks": [{"allowed_commands": entries}]})
    return [error for error in errors if error.startswith("tasks.0.allowed_commands")]


def test_check_input_admits_declarations() -> None:
    assert _schema_errors([E02, "npm run build", "make build && make test"]) == []


@pytest.mark.parametrize(
    "entry",
    [
        "",
        "make build; make test",
        "cat x | sh",
        "echo $(id)",
        "ls > out.txt",
        "rm -rf /tmp/x",
        "python3 ../x.py",
        "cat ~/x",
        "make build &&",
    ],
)
def test_check_input_refuses_bad_entries(entry: str) -> None:
    assert _schema_errors([entry]), entry


# -- G2b: a rebuild writes only inside the task's write scope ------------------------------


def test_rebuild_outputs_are_attributed_by_the_write_scope() -> None:
    """The existing mediation: a changed path is the task's only when its write scope
    admits it. A declared rebuild writing dist/ is in scope for a task owning dist/; the
    same output outside the scope is refused."""
    assert contracts.path_allowed("dist/app.js", ["dist/"])
    assert not contracts.path_allowed("build/app.js", ["dist/"])
    assert not contracts.path_allowed("dist/app.js", ["src/"])


# -- scratch -------------------------------------------------------------------------------


def test_worker_scratch_is_task_private_and_granted(tmp_path: Path) -> None:
    first = provider.worker_scratch_directory(tmp_path, "TASK-001", "exec-1")
    second = provider.worker_scratch_directory(tmp_path, "TASK-002", "exec-1")
    assert first.is_dir() and second.is_dir() and first != second
    assert first.is_relative_to(tmp_path / "scratch")
    weird = provider.worker_scratch_directory(tmp_path, "../../etc", "a/b")
    assert weird.resolve().is_relative_to((tmp_path / "scratch").resolve())
    permissions = renderer.render_permissions(PROFILE, {"validation_commands": []}, scratch=first)
    root = first.resolve().as_posix()
    assert f"Read(/{root}/**)" in permissions["allowed"]
    assert f"Edit(/{root}/**)" in permissions["allowed"]
    assert f"Read(/{root}/**)".startswith("Read(//")


# -- G3b: the worker's git excludes hide only the wiring present at launch -----------------


def _git(repo: Path, *args: str, env: dict[str, str] | None = None) -> str:
    out = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
        env={**os.environ, **(env or {})},
    )
    return out.stdout


def test_wiring_is_hidden_but_target_files_under_its_roots_stay_visible(tmp_path: Path) -> None:
    worktree = tmp_path / "task-wt"
    worktree.mkdir()
    _git(worktree, "init", "-q")
    _git(worktree, "config", "user.email", "t@example.invalid")
    _git(worktree, "config", "user.name", "t")
    (worktree / ".l9").mkdir()
    (worktree / ".l9" / "tracked.json").write_text("{}\n", encoding="utf-8")
    _git(worktree, "add", ".l9/tracked.json")
    _git(worktree, "commit", "-q", "-m", "tracked state")
    # Wiring present at launch.
    (worktree / ".l9" / "wiring.json").write_text("{}\n", encoding="utf-8")
    (worktree / ".cursor").mkdir()
    (worktree / ".cursor" / "rules.mdc").write_text("x\n", encoding="utf-8")
    (worktree / ".cursor-commands").symlink_to(tmp_path)
    binding = provider.ClaudeCodeProvider._worker_git_excludes(worktree)
    assert binding is not None
    path, env = binding
    content = path.read_text(encoding="utf-8")
    assert ".l9/\n" not in content.splitlines(keepends=True)
    assert "/.l9/wiring.json\n" in content
    # The worker then writes target files under the roots the old exclude covered.
    (worktree / ".l9" / "target-output.json").write_text("{}\n", encoding="utf-8")
    (worktree / ".cursor" / "new-rule.mdc").write_text("y\n", encoding="utf-8")
    (worktree / ".l9" / "tracked.json").write_text('{"changed": true}\n', encoding="utf-8")
    status = _git(worktree, "status", "--porcelain", "--untracked-files=all", env=env)
    assert "?? .l9/target-output.json" in status
    assert "?? .cursor/new-rule.mdc" in status
    assert " M .l9/tracked.json" in status
    assert "wiring.json" not in status
    assert "rules.mdc" not in status
    assert ".cursor-commands" not in status


def test_unlistable_wiring_hides_nothing(tmp_path: Path) -> None:
    plain = tmp_path / "not-a-repo"
    plain.mkdir()
    assert provider._scoped_wiring_excludes(plain) == ""


def test_spec_file_is_committed_verbatim() -> None:
    spec = REPO / "docs/campaigns/pec-hardening-2026-12/lanes/P1-F.md"
    text = spec.read_text(encoding="utf-8")
    assert text.startswith(
        "## SPEC\nSpec file: `docs/campaigns/pec-hardening-2026-12/lanes/P1-F.md`"
    )
    assert json.dumps("allowed_commands")[1:-1] in text


# -- the declaration travels: compiled task card, and both contract schemas ----------------


def test_compiler_carries_allowed_commands_into_the_task_card(tmp_path: Path) -> None:
    import yaml

    fixture = PE_ROOT / "campaigns/bounded-replanning-v1/CAMPAIGN_SOURCE.yaml"
    source = yaml.safe_load(fixture.read_text(encoding="utf-8"))
    for index, task in enumerate(source.get("tasks") or [], start=1):
        if not task.get("paths") and not task.get("outputs"):
            task["paths"] = [f"docs/program-execution/notes/task-{index:03d}.md"]
    source["tasks"][0]["allowed_commands"] = [E02, "make build && make test"]
    source_path = tmp_path / "CAMPAIGN_SOURCE.yaml"
    source_path.write_text(yaml.safe_dump(source, sort_keys=False), encoding="utf-8")
    target = tmp_path / "blueprint"
    # Inert fixture receipt, the same shape test_compile_campaign_source.py uses.
    proof = tmp_path / "stack-proof.json"
    proof.write_text(
        json.dumps(
            {
                "schema": "l9.program-execution.stack-proof.v1",
                "campaign_id": source["program"]["id"],
                "status": "pass",
                "tools": [],
                "fetched_at": "2026-08-16T00:00:00Z",
                "validator": {"ok": True, "errors": []},
            }
        )
        + "\n",
        encoding="utf-8",
    )
    compiler.compile_source(source_path, target, stack_proof=proof)
    carried = [
        path
        for path in target.rglob("*")
        if path.is_file() and E02 in path.read_text(encoding="utf-8", errors="replace")
    ]
    assert carried, "the compiled blueprint does not carry the declared command"
    for path in carried:
        assert "make build && make test" in path.read_text(encoding="utf-8")


@pytest.mark.parametrize("name", ["source-contract.schema.json", "task-contract.schema.json"])
def test_contract_schemas_admit_the_field_with_the_check_input_grammar(name: str) -> None:
    from jsonschema import Draft202012Validator

    schema = json.loads((CONTROLLER_SCRIPTS.parent / "schemas" / name).read_text(encoding="utf-8"))
    field = Draft202012Validator(schema["properties"]["allowed_commands"])
    assert field.is_valid([E02, "make build && make test"])
    for bad in ([""], ["make a; make b"], ["rm -rf /tmp/x"], ["python3 ../x.py"], [E02, E02]):
        assert not field.is_valid(bad), bad
    campaign = json.loads(
        (PE_ROOT / "core/shared/schemas/campaign-source.schema.json").read_text(encoding="utf-8")
    )
    assert (
        schema["properties"]["allowed_commands"]["items"]
        == campaign["properties"]["tasks"]["items"]["properties"]["allowed_commands"]["items"]
    )


# -- review finding (Codex, #1502): the command ceiling applies at intake -----------------

CEILING_CASES = [
    "python3 -c pass",
    "python -e x",
    "node -e x",
    "bash -c true",
    "sh -c 'make'",
    "git commit -m x",
    "git -C sub push",
    "env A=1 gh pr list",
    "gh api user",
    "git status",
    "git -C sub log",
    "env A=1 make build",
    E02,
    "npm run build",
]


@pytest.mark.parametrize("component", CEILING_CASES)
def test_intake_ceiling_agrees_with_the_render_ceiling(component: str) -> None:
    """contracts.py mirrors peer_execution.validation_command: a declaration the renderer
    would refuse is refused at intake, and one it would grant is admitted there."""
    from peer_execution.validation_command import validation_command_error

    rendered_refuses = validation_command_error(component) is not None
    intake_refuses = contracts.allowed_command_error(component) is not None
    assert intake_refuses == rendered_refuses, component


def test_a_composite_with_one_inadmissible_component_is_refused_at_intake() -> None:
    assert contracts.allowed_command_error("make build && git commit -m x") is not None
    assert contracts.allowed_command_error("make build && make test") is None


ASSIGNMENT_CASES = [
    ("make build PREFIX=build/out", True),
    ("BUILD_DIR=build/out make build", True),
    ("make install DESTDIR=/etc", False),
    ("FOO=/etc/passwd make build", False),
    ("make build PREFIX=../outside", False),
    ("make build --prefix=/usr/local", False),
]


@pytest.mark.parametrize(("entry", "admitted"), ASSIGNMENT_CASES)
def test_assignment_values_are_held_to_the_repository_path_rule(entry: str, admitted: bool) -> None:
    """A path handed over in an assignment's value is checked like any other path,
    at intake and at render alike; one that stays in the repository is still admitted."""
    assert (contracts.allowed_command_error(entry) is None) is admitted
    if admitted:
        assert renderer.declared_command_grants(entry) == [f"Bash({entry})"]
    else:
        with pytest.raises(ValueError):
            renderer.declared_command_grants(entry)


# -- the shared worker command ceiling reads commands the way the shell does ------------------

CEILING_REFUSED = [
    # inline code through combined or long options
    "bash -lc 'make build'",
    "sh -ec 'make build'",
    "python3 -Ic 'print(1)'",
    "python3.12 -c 'print(1)'",
    "python3 -W error -c 'print(1)'",
    "node --eval 'x'",
    "node --eval=x",
    "node -p 'x'",
    "node -pe 'x'",
    "perl -E 'say 1'",
    "perl -lne 'print'",
    "ruby -we 'p 1'",
    # a git or gh write behind a wrapper
    "nice git push",
    "nice -n 5 git push",
    "timeout 5 git push",
    "timeout -s KILL 5 git push",
    "xargs git push",
    "exec git push",
    "command gh api",
    "env FOO=1 git push",
    "env -S 'git push'",
    "eval pytest",
    "sudo make build",
    # command execution through git configuration or options
    "git -c core.fsmonitor=./evil status",
    "git -ccore.fsmonitor=./evil status",
    "git --config-env=core.pager=X log",
    "git --exec-path=./bin status",
    "git diff --ext-diff",
    "git diff --output=out.txt",
]

CEILING_ADMITTED = [
    "pytest -q",
    "python3 tools/build_rehearsal_venv.py",
    "python3 -m pytest -q tests/rehearsal",
    "python3 -W error -m pytest -q",
    "npm run build",
    "make build",
    "node scripts/build.js",
    "perl scripts/check.pl",
    "timeout 600 pytest -q",
    "nice -n 5 make build",
    "env FOO=1 make test",
    "git status",
    "git log -c",
    "git diff --stat",
    "git -C sub status",
]


@pytest.mark.parametrize("component", CEILING_REFUSED)
def test_the_ceiling_refuses_disguised_inline_code_wrapped_writes_and_git_config(
    component: str,
) -> None:
    """Each gate refuses it: the shared ceiling, intake, and the worker allow-list."""
    from peer_execution.validation_command import validation_command_error

    assert validation_command_error(component) is not None, component
    assert contracts.allowed_command_error(component) is not None, component
    with pytest.raises(ValueError):
        renderer.declared_command_grants(component)


@pytest.mark.parametrize("component", CEILING_ADMITTED)
def test_the_ceiling_still_admits_ordinary_commands(component: str) -> None:
    from peer_execution.validation_command import validation_command_error

    assert validation_command_error(component) is None, component
    assert contracts.allowed_command_error(component) is None, component
    assert renderer.declared_command_grants(component) == [f"Bash({component})"]


def test_check_input_refuses_a_wrapped_git_write() -> None:
    errors = _schema_errors(["nice git push", "make -C/etc build"])
    assert len(errors) == 2, errors


GLUED_ADMITTED = ["make -C build", "make -Cbuild all", "make -j4 build", "cc -Iinclude -o out x.c"]


@pytest.mark.parametrize("entry", GLUED_ADMITTED)
def test_a_repository_path_glued_to_a_short_option_is_admitted(entry: str) -> None:
    assert contracts.allowed_command_error(entry) is None, entry
    assert renderer.declared_command_grants(entry) == [f"Bash({entry})"]


def test_the_controller_carries_the_ceiling_byte_for_byte() -> None:
    """The template cannot import peer_execution, so it ships the module itself."""
    shared = PE_ROOT / "peer_execution/validation_command.py"
    vendored = CONTROLLER_SCRIPTS / "pec/validation_ceiling.py"
    assert vendored.read_bytes() == shared.read_bytes()


# -- declared commands: an allow-list of executables, not a list of known launchers ---------

LAUNCHER_REFUSED = [
    "watch git push",
    "flock lockfile git push",
    "ionice git push",
    "taskset 1 git push",
    "chrt 1 git push",
    "unbuffer git push",
    "parallel git push ::: origin",
    "script -c 'make build'",
    "npm exec git",
    "make build SHELL=bash",
    "./tools/run.sh git push",
    # a leading assignment does not hide the executable from the ceiling
    "FOO=1 git push",
    "X=1 gh api",
    "A=1 B=2 bash -c x",
    # read-only git takes an allow-list of options: none hands git a program
    "git grep -Ohook foo",
    "git grep --open-files-in-pager=hook foo",
    "git -p log",
    "git --paginate log",
    "git log --textconv",
    "git log -p",
    "git show --ext-diff HEAD",
]

LAUNCHER_ADMITTED = [
    "python3 -m pytest -q tests",
    "python3 -B tools/build_rehearsal_venv.py",
    ".venv/bin/python -m pytest -q",
    "bash scripts/build.sh",
    "BUILD_DIR=build/out make build",
    "git merge-base --is-ancestor main HEAD",
    "git status --porcelain",
    "git grep -n -w needle",
    "git log --oneline -5",
    "git diff --check",
    "git log --diff-filter=A --name-only",
]


@pytest.mark.parametrize("entry", LAUNCHER_REFUSED)
def test_an_unlisted_launcher_or_a_program_handed_to_git_is_refused(entry: str) -> None:
    from peer_execution.validation_command import declared_command_error

    assert declared_command_error(entry) is not None, entry
    assert contracts.allowed_command_error(entry) is not None, entry
    with pytest.raises(ValueError):
        renderer.declared_command_grants(entry)
    assert _schema_errors([entry]), entry


@pytest.mark.parametrize("entry", LAUNCHER_ADMITTED)
def test_listed_executables_and_read_only_git_stay_declarable(entry: str) -> None:
    from peer_execution.validation_command import declared_command_error

    assert declared_command_error(entry) is None, entry
    assert contracts.allowed_command_error(entry) is None, entry
    assert renderer.declared_command_grants(entry) == [f"Bash({entry})"]
    assert _schema_errors([entry]) == [], entry


VALIDATION_UNCHANGED = [
    "uv run pytest -q tests/unit",
    "bash ops/scripts/run_pr_precommit.sh",
    "npm test",
    "ls -1 a b",
]


@pytest.mark.parametrize("command", VALIDATION_UNCHANGED)
def test_the_declared_allow_list_does_not_narrow_validation_commands(command: str) -> None:
    """The executable allow-list is the declared-command layer; validation commands
    the repository already uses keep passing the shared ceiling."""
    from peer_execution.validation_command import validation_command_error

    assert validation_command_error(command) is None, command


# -- P1-F2: make's inline makefile and shell are refused by the renderer as by intake ------

MAKE_REFUSED = [
    "make --eval='x: ; git push'",
    "make -E 'x: ; git push'",
    "make --eval=x",
    "make -E x",
    "make --ev=x",  # GNU make accepts a unique abbreviation of a long option
    "make build --eval=x",  # make reads options after targets
    "make -sE x",
    "make -C sub -E x",
    "make SHELL=./tools/sh build",
    "SHELL=./tools/sh make build",
    "env MAKEFLAGS=--eval=x make",
    "make build MAKEFLAGS=-Ex",
    # every make assignment operator, and a reserved name that begins with a dot;
    # values that neither the path rule nor the command-word rule would catch
    "make build SHELL:=mysh",
    "make build SHELL::=mysh",
    "make build SHELL:::=mysh",
    "make build SHELL+=mysh",
    "make build SHELL?=mysh",
    "make build MAKEFLAGS+=--eval=x",
    "make build .SHELLFLAGS=-ec",
    "make build .SHELLFLAGS:=-ec",
]

MAKE_GRANTED = [
    "make build",
    "make test",
    "make -C build",
    "make -j4 build",
    "make -f Makefile.ci test",
    "make -s build",
    "make -e build",
    "make build PREFIX=build/out",
    "make build PREFIX:=build/out",
    "make build CFLAGS+=-O2",
    "make build VERBOSE=1",
]


@pytest.mark.parametrize("entry", MAKE_REFUSED)
def test_make_inline_makefile_or_shell_is_refused_by_renderer_and_intake(entry: str) -> None:
    """One verdict, from `declared_command_error`: the renderer must not grant what
    intake refuses, whichever way make is handed a makefile or a shell to run."""
    from peer_execution.validation_command import declared_command_error

    assert declared_command_error(entry) is not None, entry
    with pytest.raises(ValueError):
        renderer.declared_command_grants(entry)
    assert contracts.allowed_command_error(entry) is not None, entry


@pytest.mark.parametrize("entry", MAKE_GRANTED)
def test_plain_make_targets_are_still_granted_by_renderer_and_intake(entry: str) -> None:
    from peer_execution.validation_command import declared_command_error

    assert declared_command_error(entry) is None, entry
    assert renderer.declared_command_grants(entry) == [f"Bash({entry})"]
    assert contracts.allowed_command_error(entry) is None, entry


# -- P1-F2: a make definition is read by its operator, whatever the whitespace --------------

_MAKE_OPERATORS = ("=", ":=", "::=", ":::=", "+=", "?=", "!=")
_MAKE_RESERVED = (
    "SHELL",
    ".SHELLFLAGS",
    "MAKEFLAGS",
    "MFLAGS",
    "GNUMAKEFLAGS",
    "MAKE",
    "MAKESHELL",
)


def _spaced_definitions(
    names: tuple[str, ...],
    seed: int,
    count: int,
    operators: tuple[str, ...] = _MAKE_OPERATORS,
    value: str = "value",
) -> list[str]:
    """Definitions with random whitespace before the name and around the operator.

    Seeded, so a failure names a reproducible spelling.
    """
    import random

    rng = random.Random(seed)
    blanks = ("", " ", "  ", "\t", " \t", "\v", "\f", " \f\v")
    spellings = []
    for _ in range(count):
        name = rng.choice(names)
        operator = rng.choice(operators)
        spellings.append(
            f"{rng.choice(blanks)}{name}{rng.choice(blanks)}{operator}{rng.choice(blanks)}{value}"
        )
    return spellings


@pytest.mark.parametrize("definition", _spaced_definitions(_MAKE_RESERVED, seed=1575, count=40))
def test_a_reserved_make_definition_is_refused_whatever_its_whitespace(definition: str) -> None:
    from peer_execution.validation_command import declared_command_error

    entry = shlex.join(["make", "build", definition])
    assert declared_command_error(entry) is not None, entry
    assert contracts.allowed_command_error(entry) is not None, entry


@pytest.mark.parametrize(
    "definition",
    _spaced_definitions(
        ("PREFIX", "CFLAGS", "X", "VERBOSE"),
        seed=1575,
        count=20,
        # `!=` runs its right-hand side through the shell whatever the name (F2),
        # so it is never an ordinary definition.
        operators=tuple(op for op in _MAKE_OPERATORS if op != "!="),
        # A bare word is judged as a program (F5); a relative path is data.
        value="build/out",
    ),
)
def test_an_ordinary_make_definition_stays_declarable_whatever_its_whitespace(
    definition: str,
) -> None:
    from peer_execution.validation_command import declared_command_error

    entry = shlex.join(["make", "build", definition])
    assert declared_command_error(entry) is None, entry


# -- P1-F2 F2: a `!=` definition makes make run a shell command, whatever the name ---------


def _shell_definitions(seed: int, count: int) -> list[str]:
    """`NAME != command` with random names and whitespace around the operator."""
    import random

    rng = random.Random(seed)
    blanks = ("", " ", "  ", "\t", "\v", "\f")
    names = ("X", "OUT", "VERSION", "build_id", "Q")
    commands = ("touch pwned", "git push", "date", "ls")
    return [
        f"{rng.choice(blanks)}{rng.choice(names)}{rng.choice(blanks)}!="
        f"{rng.choice(blanks)}{rng.choice(commands)}"
        for _ in range(count)
    ]


@pytest.mark.parametrize("definition", _shell_definitions(seed=1575, count=20))
def test_a_shell_assignment_is_refused_for_any_variable_name(definition: str) -> None:
    from peer_execution.validation_command import declared_command_error

    entry = shlex.join(["make", definition, "build"])
    assert declared_command_error(entry) is not None, entry
    with pytest.raises(ValueError):
        renderer.declared_command_grants(entry)


@pytest.mark.parametrize(
    "entry",
    ["make build VERBOSE=1", "make build CC:=gcc", "make -C docs html", "make -j4 test"],
)
def test_ordinary_definitions_and_options_survive_the_shell_assignment_rule(entry: str) -> None:
    from peer_execution.validation_command import declared_command_error

    assert declared_command_error(entry) is None, entry
    assert renderer.declared_command_grants(entry) == [f"Bash({entry})"]


def test_bang_equals_inside_a_value_is_not_a_shell_assignment() -> None:
    """`MSG=out/a!=b` defines MSG with a plain `=`; the `!=` is part of its value."""
    from peer_execution.validation_command import declared_command_error

    assert declared_command_error("make build 'MSG=out/a!=b'") is None


# -- P1-F2 F3: make expands a definition's value, so a `$` in it is refused -----------------

_DOLLAR = "$"

MAKE_EXPANDING_DEFINITIONS = [
    f"make build 'X:={_DOLLAR}{{shell touch marker}}'",
    f"make build 'X={_DOLLAR}{{shell touch marker}}'",
    f"make build 'X={_DOLLAR}(shell touch marker)'",
    f"make build 'X+={_DOLLAR}(MAKE)'",
    f"make build 'X={_DOLLAR}x'",
    f"make build 'X={_DOLLAR}@'",
    # `$$` is a literal `$` to make, but the stored text reaches a recipe's shell:
    # refused (decision recorded in docs/campaigns/pec-hardening-2026-12/lanes/P1-F2.md).
    f"make build 'CFLAGS={_DOLLAR}{_DOLLAR}(touch marker)'",
    f"make build 'X=a{_DOLLAR}{_DOLLAR}b'",
    f"X='{_DOLLAR}{{shell touch marker}}' make build",
]

MAKE_LITERAL_DEFINITIONS = [
    "make build VERBOSE=1",
    "make build CC:=gcc",
    "make build PREFIX:=build/out",
    "make build CFLAGS+=-O2",
    "make build 'MSG=out/a!=b'",
]


@pytest.mark.parametrize("entry", MAKE_EXPANDING_DEFINITIONS)
def test_a_make_definition_with_a_dollar_in_its_value_is_refused(entry: str) -> None:
    from peer_execution.validation_command import declared_command_error

    assert declared_command_error(entry) is not None, entry
    with pytest.raises(ValueError):
        renderer.declared_command_grants(entry)


@pytest.mark.parametrize("entry", MAKE_LITERAL_DEFINITIONS)
def test_a_make_definition_without_a_dollar_stays_declarable(entry: str) -> None:
    from peer_execution.validation_command import declared_command_error

    assert declared_command_error(entry) is None, entry


# -- P1-F2 F4: a definition's value reaches the recipe shell, so shell control is refused ----

RECIPE_CONTROL_VALUES = [
    "CC=touch marker;",
    "CC=cc | sh",
    "CC=cc & sh",
    "LDFLAGS=-lm > marker",
    "CFLAGS=-O2 < marker",
    "X=a\nb",
    "X=`id`",
    # a bare parenthesis is reachable: a recipe line that is only `$(X)` starts with
    # the value, where `(touch marker)` is a subshell (decision recorded in the spec)
    "X=(touch marker)",
    "CFLAGS=-O2 )",
]

RECIPE_LITERAL_VALUES = [
    "PREFIX=build/out",
    "CC=gcc",
    "CFLAGS=-O2 -Wall",
    'CFLAGS=-DX="(a)"',
    "CFLAGS=-DX='(a)'",
    'CFLAGS=-DMSG="a b"',
]


@pytest.mark.parametrize("definition", RECIPE_CONTROL_VALUES)
def test_shell_control_in_a_make_definition_is_refused(definition: str) -> None:
    from peer_execution.validation_command import declared_command_error

    entry = shlex.join(["make", "-s", "build", definition])
    assert declared_command_error(entry) is not None, entry


@pytest.mark.parametrize("definition", RECIPE_LITERAL_VALUES)
def test_quotes_and_quoted_parentheses_in_a_make_definition_stay_declarable(
    definition: str,
) -> None:
    from peer_execution.validation_command import declared_command_error

    entry = shlex.join(["make", "-s", "build", definition])
    assert declared_command_error(entry) is None, entry


# -- P1-F2 F5: a definition value used as a recipe's command is held to the ceiling ---------

VALUE_PROGRAMS_REFUSED = [
    "CC=sh -c 'touch marker'",
    "CC=env touch marker",
    "CC=python3 -c 1",
    "CC=touch marker",
    "CC=./evil",
    "CC=sh",
    "CC=git",
    # a bare word is judged as a declared command: `demo` is not declarable
    "CC=demo",
    # a flag list may not carry a program, an interpreter or a ./ or / path
    "CFLAGS=-O2 sh",
    "CFLAGS=-O2 python3",
    "CFLAGS=-O2 ./evil",
    "LDFLAGS=-lm /usr/bin/x",
]

VALUE_DATA_GRANTED = [
    "CC=gcc",
    "CC=gcc -std=c11",
    "CC=clang",
    "VERBOSE=1",
    "PREFIX=build/out",
    "CFLAGS=-O2 -Wall",
    'CFLAGS=-DMSG="a b"',
    "CFLAGS=-O2 -Iinclude",
]


@pytest.mark.parametrize("definition", VALUE_PROGRAMS_REFUSED)
def test_a_definition_value_naming_a_refused_program_is_refused(definition: str) -> None:
    """`$(CC) ...` in a recipe runs the value as its command."""
    from peer_execution.validation_command import declared_command_error

    entry = shlex.join(["make", "build", definition])
    assert declared_command_error(entry) is not None, entry
    with pytest.raises(ValueError):
        renderer.declared_command_grants(entry)


@pytest.mark.parametrize("definition", VALUE_DATA_GRANTED)
def test_declarable_programs_flags_and_data_values_stay_granted(definition: str) -> None:
    from peer_execution.validation_command import declared_command_error

    entry = shlex.join(["make", "build", definition])
    assert declared_command_error(entry) is None, entry
    assert renderer.declared_command_grants(entry) == [f"Bash({entry})"]
