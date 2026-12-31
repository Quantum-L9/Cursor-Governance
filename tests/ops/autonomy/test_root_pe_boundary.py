"""Ratchet: root governance never gains a new dependency on Program Execution (PE).

CANONICAL_LAW makes the dependency one-way: PE consumes root, root never needs PE. The
older import-line test in test_autonomy_contracts_validate.py cannot see a path string, a
``spec_from_file_location`` load, a subprocess, a make fragment, config or CI. This one can.

Every reference from a tracked file outside ``environment/program-execution/`` must be
covered by ``root_pe_boundary_allowlist.json``. Counts there are maxima: they may fall, and
a reference above them fails. Entries that match less than they allow are only reported,
so parallel lanes that remove references need not all edit that file.

What counts as a reference: text naming a PE path or package, a PE module or make target,
PE's runtime state or worker environment, or the ``/lcto-pec`` mode. Python is read through
its syntax tree, with constant strings folded, so a path joined from parts is seen whole;
comments and docstrings are not code. Other files are read by line, whole-line comments
dropped, continued lines joined and simple shell and make variables expanded.

Limits: a path assembled from values this file cannot fold (function arguments, another
module's constants, file contents) is seen only where the constant is defined.
"""

from __future__ import annotations

import ast
import json
import re
import subprocess
import warnings
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from typing import Any, NamedTuple

import pytest

REPO = Path(__file__).resolve().parents[3]
ALLOWLIST = Path(__file__).with_name("root_pe_boundary_allowlist.json")
PE_TREE = "environment/program-execution/"
CLASSES = {"required", "optional-registered", "historical-or-test", "stale", "invalid"}
CUT_SET_ITEMS = {*range(1, 11), "none"}
#: References classed ``required`` when the ratchet was set. Lower it as lanes cut; never raise it.
REQUIRED_CEILING = 275

#: This guard's own files name what they look for.
SELF = {
    "tests/ops/autonomy/test_root_pe_boundary.py",
    "tests/ops/autonomy/root_pe_boundary_allowlist.json",
}
DOC_TREES = ("docs/", "reports/")
SHELL_SUFFIXES = {".sh", ".bash", ".ps1"}
CONFIG_SUFFIXES = {".yaml", ".yml", ".json", ".toml", ".cfg", ".ini", ".js", ".service"}
CONFIG_NAMES = {".gitignore", ".dockerignore", "CODEOWNERS"}

_MARKER = re.compile(
    r"(?:(?:program|peer)[-_]execution"
    r"|(?<![A-Za-z0-9_-])(?:run_campaign|campaign_(?:host|publish|authority)"
    r"|worker_effect_hook|pe_worker|pec[-_](?:container|fill|publish|retry))(?![A-Za-z0-9_])"
    r"|(?<![A-Za-z0-9_-])campaign\.mk"
    r"|lcto[-_]pec"
    r"|\.l9/programs(?![A-Za-z0-9_-])"
    r"|runtime/state\.sqlite"
    r"|L9_(?:PEC?|PROGRAM)_[A-Z_]+)"
)
_BEFORE, _AFTER = re.compile(r"[\w./*@+-]*\Z"), re.compile(r"[\w./*@+-]*")
_MAKE = re.compile(
    # The option forms are disjoint, so a long option list cannot backtrack.
    r"(?:\bmake|\$[({]MAKE[)}])(?:\s+(?:-[Cf]\s+\S+|-[Cf]\S+|-[^\sCf]\S*|\w+=\S*))*"
    r"\s+(?P<target>campaign(?:-[\w-]+)?|pe-smoke)(?![\w./-])"
    r"|\bmake_target:\s*(?P<listed>campaign)\b"
)
#: The Program Execution controller's own package, by its import name. Too short a word to look
#: for in text, so it counts only where a module is named.
_CONTROLLER = re.compile(r"pec(?:\.\w+)*\Z")
#: Every reference contains one of these; a plain search for them is far cheaper than a regex.
_STEMS = (
    "execution",
    "campaign",
    "pec_",
    "pec-",
    "pe_worker",
    "pe-smoke",
    "effect_hook",
    "lcto",
    ".l9/programs",
    "state.sqlite",
    "L9_P",
)


def _word(word: str) -> re.Pattern[str]:
    return re.compile(rf"(?<![A-Za-z]){word}(?![A-Za-z])")


#: Words that must all be in a file for it to hold a reference split into parts.
_SPLIT = [
    (_word("(?:program|peer)"), _word("execution")),
    (_word("(?:make|MAKE)"), _word("(?:campaign|pe-smoke)")),
    (_word("pec"), _word("(?:container|fill|publish|retry)")),
    (_word("runtime"), re.compile(r"state\.sqlite")),
    (re.compile(r"\.l9"), _word("programs")),
    (_word("import(?:_module)?"), re.compile(r"(?<![\w.])pec(?![\w-])")),
]

UNKNOWN = "\x00"
_LOADERS = {
    "spec_from_file_location",
    "import_module",
    "__import__",
    "run_path",
    "run_module",
    "SourceFileLoader",
}
_PROCESS = {
    "run",
    "Popen",
    "call",
    "check_call",
    "check_output",
    "system",
    "popen",
    "execv",
    "execvp",
    "create_subprocess_exec",
    "create_subprocess_shell",
}
_HASHES = {"sha256", "sha1", "md5", "blake2b", "file_digest"}


class Ref(NamedTuple):
    file: str
    kind: str
    text: str
    line: int


def _matches(text: str) -> list[tuple[str, bool]]:
    """(stable text, is a make invocation) for each reference in ``text``."""
    if not any(stem in text for stem in _STEMS):
        return []
    found: list[tuple[str, bool]] = []
    end = 0
    for match in _MARKER.finditer(text):
        if match.start() < end:
            continue  # inside the word already taken
        # The whole path-like word around the marker: stable where a line number is not.
        start = max(end, match.start() - 300)
        before = _BEFORE.search(text[start : match.start()])
        after = _AFTER.match(text, match.end())
        end = after.end() if after else match.end()
        found.append(((before[0] if before else "") + text[match.start() : end], False))
    for match in _MAKE.finditer(text):
        found.append((f"make {match['target'] or match['listed']}", True))
    return found


# --- Python ---------------------------------------------------------------------------


def _call_name(node: ast.Call) -> str:
    func = node.func
    return func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")


def _call_kind(node: ast.Call) -> str | None:
    name = _call_name(node)
    owner = getattr(node.func, "value", None)
    if name in _LOADERS or (isinstance(owner, ast.Attribute) and owner.attr == "path"):
        return "module-load"
    if name in _PROCESS:
        return "process"
    return "hashed-input" if name in _HASHES else None


class _Python:
    """The references of one module, constant strings and path expressions folded."""

    def __init__(self, rel: str, source: str) -> None:
        self.rel = rel
        self.refs: list[Ref] = []
        tree = ast.parse(source, filename=rel)
        self.names: dict[str, str] = {}
        self._bind(tree)
        self._visit(tree, None)

    def _bind(self, tree: ast.AST) -> None:
        values: dict[str, list[ast.expr]] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        values.setdefault(target.id, []).append(node.value)
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                if node.value is not None:
                    values.setdefault(node.target.id, []).append(node.value)
        # Only plain, single values are constants; `x = x + "a"` must not grow each pass.
        values = {
            name: nodes
            for name, nodes in values.items()
            if not any(isinstance(n, ast.Name) and n.id == name for v in nodes for n in ast.walk(v))
        }
        # A constant may be built from a later-resolved one; a few passes settle the chain.
        for _ in range(4):
            before = dict(self.names)
            for name, nodes in values.items():
                folded = [self._fold(node, []) for node in nodes]
                # A rebound name keeps the value that reaches PE, so rebinding hides nothing.
                self.names[name] = next((f for f in folded if _matches(f)), folded[0])
            if self.names == before:
                return

    def _fold(self, node: ast.AST, unresolved: list[ast.AST]) -> str:
        """The string ``node`` evaluates to, UNKNOWN standing for each part not known here."""

        def fold(part: ast.AST) -> str:
            return self._fold(part, unresolved)

        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value
        if isinstance(node, ast.Name):
            return self.names.get(node.id, UNKNOWN)
        if isinstance(node, ast.JoinedStr):
            return "".join(fold(part) for part in node.values)
        if isinstance(node, ast.FormattedValue):
            return fold(node.value)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            return fold(node.left) + fold(node.right)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            return fold(node.left) + "/" + fold(node.right)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
            right = node.right
            parts = right.elts if isinstance(right, ast.Tuple) else [right]
            return _fill(r"%[sr]", fold(node.left), [fold(part) for part in parts])
        if isinstance(node, ast.Call):
            folded = self._fold_call(node, fold)
            if folded is not None:
                return folded
        unresolved.append(node)
        return UNKNOWN

    @staticmethod
    def _fold_call(node: ast.Call, fold: Callable[[ast.AST], str]) -> str | None:
        name, args = _call_name(node), node.args
        if any(isinstance(arg, ast.Starred) for arg in args):
            return None
        receiver = node.func.value if isinstance(node.func, ast.Attribute) else None
        if name in {"str", "fspath", "Path", "PurePath", "PurePosixPath"} and args:
            return "/".join(fold(arg) for arg in args)
        if name == "joinpath" and receiver is not None:
            return "/".join(fold(part) for part in [receiver, *args])
        if name == "join" and receiver is not None:
            if len(args) == 1 and isinstance(args[0], (ast.List, ast.Tuple)):
                return fold(receiver).join(fold(part) for part in args[0].elts)
            if len(args) > 1:  # os.path.join
                return "/".join(fold(arg) for arg in args)
        if name == "format" and receiver is not None:
            text = _fill(r"\{\d*\}", fold(receiver), [fold(arg) for arg in args])
            for keyword in node.keywords:
                text = text.replace(f"{{{keyword.arg}}}", fold(keyword.value))
            return text
        return None

    def _named(self, node: ast.AST) -> set[str]:
        """References that a constant used in ``node`` already carries whole."""
        names = {part.id for part in ast.walk(node) if isinstance(part, ast.Name)}
        return {text for name in names for text, _ in _matches(self.names.get(name, ""))}

    def _add(self, node: ast.AST, kind: str, text: str) -> None:
        self.refs.append(Ref(self.rel, kind, text, getattr(node, "lineno", 0)))

    def _visit(self, node: ast.AST, context: str | None) -> None:
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            return  # a docstring
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            module = getattr(node, "module", None) or ""
            # `from . import pec` names a sibling, not the controller.
            absolute = not getattr(node, "level", 0)
            if _matches(module) or (absolute and _CONTROLLER.match(module)):
                self._add(node, "import", module)
                return
            controller = isinstance(node, ast.Import)
            for alias in node.names:
                if _matches(alias.name) or (controller and _CONTROLLER.match(alias.name)):
                    self._add(node, "import", alias.name)
            return
        if isinstance(node, (ast.List, ast.Tuple)):
            words = [self._fold(part, []) for part in node.elts]
            if not any(is_make for word in words for _, is_make in _matches(word)):
                for text, is_make in _matches(" ".join(words)):
                    if is_make:
                        self._add(node, "process", text)
        if isinstance(node, ast.Name) and context is None:
            return  # a use of a constant; its definition is what is counted
        if isinstance(node, (ast.Constant, ast.JoinedStr, ast.BinOp, ast.Call, ast.Name)):
            unresolved: list[ast.AST] = []
            found = _matches(self._fold(node, unresolved))
            if found:
                literal = "path-literal" if isinstance(node, ast.Constant) else "path-joined"
                named = self._named(node) if context is None else set()
                for text, is_make in found:
                    if text not in named:
                        self._add(node, "process" if is_make else context or literal, text)
                for part in unresolved:
                    self._visit(part, context)
                return
            if context == "module-load" and isinstance(node, ast.Constant):
                if isinstance(node.value, str) and _CONTROLLER.match(node.value):
                    self._add(node, context, node.value)
        if isinstance(node, ast.Call):
            context = _call_kind(node) or context
        for child in ast.iter_child_nodes(node):
            self._visit(child, context)


def _fill(slot: str, text: str, values: list[str]) -> str:
    """``text`` with each ``slot`` match replaced by the next value."""
    rest = iter(values)
    return re.sub(slot, lambda _: next(rest, UNKNOWN), text)


# --- everything read by line ----------------------------------------------------------

_ASSIGN = re.compile(
    r"^\s*(?:export\s+|local\s+|readonly\s+)*(\w+)\s*(?::|\?)?=\s*[\"']?([^\"'\s;]+)[\"']?\s*;?\s*$"
)
_VARIABLE = re.compile(r"\$(?:\{(\w+)\}|\((\w+)\)|(\w+))")


def _logical_lines(text: str) -> list[tuple[int, str]]:
    """(first line number, line), a backslash continuation joined to the line it continues."""
    out: list[tuple[int, str]] = []
    joined = False
    for number, line in enumerate(text.splitlines(), 1):
        if joined:
            out[-1] = (out[-1][0], out[-1][1][:-1] + line)
        else:
            out.append((number, line))
        joined = line.endswith("\\") and not out[-1][1].lstrip().startswith("#")
    return out


def _expanded(lines: Iterable[str]) -> list[str]:
    """Lines with simple variables expanded and adjacent quoted parts joined."""
    values: dict[str, str] = {}

    def expand(match: re.Match[str]) -> str:
        return values.get(match[1] or match[2] or match[3], match[0])

    out = []
    for raw in lines:
        line = _VARIABLE.sub(expand, raw)
        if assigned := _ASSIGN.match(line):
            values[assigned[1]] = assigned[2]
        out.append(re.sub(r"\"\"|''|\"'|'\"", "", line))
    return out


def _file_kind(rel: str, head: str) -> str | None:
    """How ``rel`` is read, or None for a file outside the executable scan."""
    path = Path(rel)
    if rel.startswith(DOC_TREES) or rel in SELF:
        return None
    if path.suffix == ".py":
        return "python"
    if rel.startswith((".github/workflows/", ".github/actions/")):
        return "ci"
    if path.name == ".gitattributes":
        return "generated-input"
    if path.suffix == ".mk" or path.name == "Makefile":
        return "make"
    if path.suffix in SHELL_SUFFIXES or path.name.startswith("Dockerfile"):
        return "shell"
    if path.suffix in CONFIG_SUFFIXES or path.name in CONFIG_NAMES:
        return "config"
    if not path.suffix and head.startswith("#!"):
        return "python" if "python" in head.splitlines()[0] else "shell"
    return None


def scan(root: Path, files: Iterable[str]) -> Iterator[Ref]:
    """Every reference to Program Execution in ``files``, paths relative to ``root``."""
    for rel in files:
        path = root / rel
        if rel.startswith(PE_TREE) or path.is_symlink() or not path.is_file():
            continue
        if _file_kind(rel, "#!") is None:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        kind = _file_kind(rel, text)
        if kind is None or not _is_candidate(text):
            continue
        if kind == "python":
            yield from _Python(rel, text).refs
            continue
        numbered = _logical_lines(text)
        lines = [line for _, line in numbered]
        if kind in {"shell", "make", "ci"}:
            lines = _expanded(lines)
        for (number, _), line in zip(numbered, lines, strict=True):
            if path.suffix != ".json" and line.lstrip().startswith("#"):
                continue
            for found, is_make in _matches(line):
                yield Ref(rel, "process" if is_make else kind, found, number)


def _is_candidate(text: str) -> bool:
    if any(stem in text for stem in _STEMS) and _MARKER.search(text):
        return True
    return any(all(word.search(text) for word in words) for words in _SPLIT)


def tracked_files() -> list[str]:
    listed = subprocess.run(
        ["git", "ls-files", "-z"], cwd=REPO, capture_output=True, text=True, check=True
    )
    return [name for name in listed.stdout.split("\0") if name]


# --- the allowlist --------------------------------------------------------------------


def entry_maximum(entry: dict[str, Any]) -> int:
    return entry["max"] if "max" in entry else sum(entry["refs"].values())


def judge(refs: Iterable[Ref], entries: list[dict[str, Any]]) -> tuple[list[str], list[str]]:
    """(failures, unused allowances). An entry allows exact texts, or a count for its kind."""
    found: dict[tuple[str, str], list[Ref]] = {}
    for ref in refs:
        found.setdefault((ref.file, ref.kind), []).append(ref)
    allowed: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for entry in entries:
        allowed.setdefault((entry["file"], entry["kind"]), []).append(entry)
    failures: list[str] = []
    unused: list[str] = []
    for file, kind in sorted({*found, *allowed}):
        texts: Counter[str] = Counter()
        any_text = 0
        for entry in allowed.get((file, kind), []):
            texts.update(entry.get("refs", {}))
            any_text += entry.get("max", 0)
        for ref in found.get((file, kind), []):
            if texts[ref.text] > 0:
                texts[ref.text] -= 1
            elif any_text > 0:
                any_text -= 1
            else:
                failures.append(
                    f"{file}:{ref.line}: new {kind} reference to Program Execution: {ref.text!r}"
                )
        left = {text: count for text, count in texts.items() if count > 0}
        if any_text:
            left["any text"] = any_text
        if left:
            unused.append(f"{file} [{kind}]: {left}")
    return failures, unused


ADVICE = (
    "Root governance must not depend on Program Execution (CANONICAL_LAW: PE consumes root, "
    "never the reverse). Instead: put PE-specific code and tests under "
    "environment/program-execution/ and let it call root, or have PE register itself as an "
    "optional consumer in environment/contracts/autonomy/MANIFEST.yaml. If the text is not a "
    "dependency (a test, a history note, a false match), add it to "
    "tests/ops/autonomy/root_pe_boundary_allowlist.json with its class and reason."
)


def _entries() -> list[dict[str, Any]]:
    return json.loads(ALLOWLIST.read_text(encoding="utf-8"))["entries"]


# --- tests: the repository ------------------------------------------------------------


def test_root_gains_no_new_reference_to_program_execution() -> None:
    failures, unused = judge(scan(REPO, tracked_files()), _entries())
    if unused:
        warnings.warn(
            "root_pe_boundary_allowlist.json allows references that are gone; the closing "
            "lane prunes them:\n  " + "\n  ".join(unused),
            stacklevel=1,
        )
    assert not failures, "\n".join([*failures, ADVICE])


def test_every_allowlist_entry_is_classified_and_bounded() -> None:
    seen = set()
    for entry in _entries():
        where = f"{entry['file']} [{entry['kind']}]"
        assert entry["class"] in CLASSES, where
        assert entry["cut_set_item"] in CUT_SET_ITEMS, where
        assert entry["reason"].strip() and "\n" not in entry["reason"], where
        assert ("refs" in entry) != ("max" in entry), f"{where}: exactly one of refs, max"
        assert entry_maximum(entry) > 0, where
        if entry["class"] == "required":
            assert "refs" in entry, f"{where}: a required entry names its exact texts"
        for text in entry.get("refs", {"": 1}):
            key = (entry["file"], entry["kind"], text)
            assert key not in seen, f"{where}: {text!r} listed twice"
            seen.add(key)


def test_required_references_only_fall() -> None:
    required = sum(entry_maximum(e) for e in _entries() if e["class"] == "required")
    assert required <= REQUIRED_CEILING, (
        f"{required} required references are allowed, above the ceiling of {REQUIRED_CEILING}. "
        + ADVICE
    )


# --- tests: planted references --------------------------------------------------------

PLANTED = {
    "import": ("ops/a.py", "from peer_execution.autonomy import campaign_host\n", "import"),
    "controller import": ("ops/a.py", "from pec import controller\n", "import"),
    "controller module import": ("ops/a.py", "import sys, pec.common\n", "import"),
    "controller load": (
        "ops/a.py",
        'import importlib\nimportlib.import_module("pec.common")\n',
        "module-load",
    ),
    "path literal": (
        "ops/a.py",
        'RUNNER = "environment/program-execution/scripts/x.py"\n',
        "path-literal",
    ),
    "path from parts": (
        "ops/a.py",
        'from pathlib import Path\nP = Path("environment") / ("program" + "-execution") / "x"\n',
        "path-joined",
    ),
    "path from named parts": (
        "ops/a.py",
        'A = "program"\nB = f"{A}-execution"\nP = "/".join(["environment", B, "x.py"])\n',
        "path-joined",
    ),
    "path from os.path.join and format": (
        "ops/a.py",
        'import os\nP = os.path.join("environment", "{}-execution".format("program"))\n',
        "path-joined",
    ),
    "file load": (
        "ops/a.py",
        "import importlib.util\n"
        'importlib.util.spec_from_file_location("m", R / "environment/program-execution/m.py")\n',
        "module-load",
    ),
    "subprocess": (
        "ops/a.py",
        "import subprocess\n"
        'subprocess.run(["python3", "environment/program-execution/scripts/x.py"])\n',
        "process",
    ),
    "make in a subprocess": (
        "ops/a.py",
        'import subprocess\nsubprocess.run(["make", "-C", root, "campaign"])\n',
        "process",
    ),
    "hashed input": (
        "ops/a.py",
        "import hashlib\n"
        'hashlib.sha256((ROOT / "environment/program-execution/x.py").read_bytes())\n',
        "hashed-input",
    ),
    "runtime state": (
        "ops/a.py",
        'from pathlib import Path\nDB = Path("runtime") / "state.sqlite"\n',
        "path-joined",
    ),
    "shell path from parts": (
        "ops/a.sh",
        'half="program"\npython3 "environment/$half""-execution/scripts/x.py"\n',
        "shell",
    ),
    "make call in shell": ("ops/a.sh", 'make -C "$GOV" campaign plan.md\n', "process"),
    "make call continued in shell": (
        "ops/a.sh",
        'make -C "$GOV" \\\n  --no-print-directory \\\n  campaign plan.md\n',
        "process",
    ),
    "make call continued in a workflow": (
        ".github/workflows/a.yml",
        '- run: |\n    make -C "$GOV" \\\n      campaign\n',
        "process",
    ),
    "path split over a continued line": (
        "ops/a.sh",
        "python3 environment/program\\\n-execution/scripts/x.py\n",
        "shell",
    ),
    "make recipe": ("ops/make/a.mk", "P := peer\nx:\n\tpython3 $(P)_execution/x.py\n", "make"),
    "sub-make": ("Repo.mk", "x:\n\t$(MAKE) --no-print-directory campaign\n", "process"),
    "yaml config": ("ops/config/a.yaml", "paths:\n  - environment/program-execution/x\n", "config"),
    "json config": ("ops/config/a.json", '{"suite": "environment/program-execution"}\n', "config"),
    "toml config": ("pyproject.toml", 'paths = ["environment/program-execution"]\n', "config"),
    "ci listing": (
        ".github/workflows/a.yml",
        "- run: python3 environment/program-execution/scripts/x.py\n",
        "ci",
    ),
    "generated input": (
        ".gitattributes",
        "environment/program-execution/MANIFEST.json merge=l9-generated\n",
        "generated-input",
    ),
}


def _plant(root: Path, rel: str, text: str) -> list[Ref]:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return list(scan(root, [rel]))


@pytest.mark.parametrize("case", PLANTED)
def test_a_planted_reference_fails_and_is_named(tmp_path: Path, case: str) -> None:
    rel, text, kind = PLANTED[case]
    refs = _plant(tmp_path, rel, text)
    failures, _ = judge(refs, [])
    assert kind in {ref.kind for ref in refs}, refs
    assert failures and all(line.startswith(f"{rel}:") for line in failures)
    assert any(repr(ref.text) in line for ref in refs for line in failures)


@pytest.mark.parametrize(
    ("rel", "text"),
    [
        ("ops/a.py", '"""See environment/program-execution/README.md."""\n# program-execution\n'),
        ("ops/a.sh", "# environment/program-execution is not used here\necho campaign\n"),
        ("ops/a.py", 'spec_container = "program"\nother = "execution"\n'),
        (
            "ops/a.py",
            "from . import pec\nfrom .pec import x\nimport pecan\nfrom specs import pec\n",
        ),
        ("ops/a.sh", 'make -C "$GOV" \\\n  test PLAN="campaign"\n'),
        ("ops/a.md", "environment/program-execution/\n"),
        ("docs/a.py", 'P = "environment/program-execution"\n'),
        ("environment/program-execution/a.py", "import peer_execution\n"),
    ],
)
def test_prose_documents_and_program_execution_itself_are_not_references(
    tmp_path: Path, rel: str, text: str
) -> None:
    assert _plant(tmp_path, rel, text) == []


def test_a_count_may_fall_but_not_rise_and_a_swap_is_new(tmp_path: Path) -> None:
    entry = {
        "file": "ops/a.py",
        "kind": "path-literal",
        "refs": {"environment/program-execution/x.py": 1},
    }
    line = 'A = "environment/program-execution/x.py"\n'
    assert judge(_plant(tmp_path, "ops/a.py", line), [entry]) == ([], [])
    failures, _ = judge(_plant(tmp_path, "ops/a.py", line + line.replace("A", "B")), [entry])
    assert len(failures) == 1
    failures, unused = judge(_plant(tmp_path, "ops/a.py", line.replace("/x", "/y")), [entry])
    assert len(failures) == 1 and len(unused) == 1
    failures, unused = judge(_plant(tmp_path, "ops/a.py", "A = 1\n"), [entry])
    assert failures == [] and "environment/program-execution/x.py" in unused[0]
