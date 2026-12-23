#!/usr/bin/env python3
"""Type-check the repository, or the files one change touches, and count the errors.

``mypy .`` stops at the first two files that map to one module name (this tree has
several ``tests``, ``adapters`` and ``scripts.self_test``) and checks nothing. This
puts files whose names collide into separate mypy runs, by mypy's own naming rule,
and adds the results up. Configuration stays in ``pyproject.toml`` ``[tool.mypy]``.

    run_mypy_tree.py             every tracked Python file
    run_mypy_tree.py --changed   the ones HEAD changes against its first parent

Exit status: 0 no errors, 1 type errors, 2 a run that checked nothing. Every group
must report how many files it checked, so a run that stopped is never read as clean.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
import time
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from mypy.find_sources import InvalidSourceList, SourceFinder
from mypy.fscache import FileSystemCache
from mypy.options import Options

FOUND = re.compile(r"^Found (\d+) errors? in \d+ files? \(checked (\d+) source files?\)$")
CLEAN = re.compile(r"^Success: no issues found in (\d+) source files?$")
#: Silent imports: an error counts once, in the group that names its file, and never
#: against a change that only imports that file.
FLAGS = (
    "--explicit-package-bases",
    "--show-error-codes",
    "--ignore-missing-imports",
    "--follow-imports=silent",
)


def git(*arguments: str) -> list[str]:
    done = subprocess.run(["git", *arguments], check=True, capture_output=True, text=True)
    return [name for name in done.stdout.split("\0") if name]


def python_files(changed: bool) -> list[str]:
    """Tracked ``.py`` files that ``[tool.mypy] exclude`` keeps (it filters only the
    files mypy discovers itself, not the ones named to it)."""
    if changed:
        names = git("diff", "--name-only", "-z", "--diff-filter=d", "HEAD^1", "HEAD", "--", "*.py")
    else:
        names = git("ls-files", "-z", "--", "*.py")
    settings = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))["tool"]["mypy"]
    excluded = [re.compile(pattern) for pattern in settings["exclude"]]
    return [n for n in names if not any(p.search(n) for p in excluded) and Path(n).is_file()]


def groups(names: list[str]) -> list[list[str]]:
    """*names* split so that no group holds one module name twice.

    A file mypy can give no module name (a package directory that is no identifier, like
    ``foo-bar/__init__.py``) stops the run it is in, so those share one last group.
    """
    options = Options()
    options.namespace_packages = options.explicit_package_bases = True
    options.mypy_path = [os.getcwd()]
    finder = SourceFinder(FileSystemCache(), options)
    found: list[dict[str, str]] = []
    refused: list[str] = []
    for name in names:
        try:
            module, _ = finder.crawl_up(name)
        except InvalidSourceList:
            refused.append(name)
            continue
        free = next((group for group in found if module not in group), None)
        if free is None:
            found.append(free := {})
        free[module] = name
    return [*(list(group.values()) for group in found), *([refused] if refused else [])]


def check(names: list[str]) -> tuple[int, int, str]:
    """(errors, files checked, output) of one mypy run; checked is 0 when it stopped."""
    with tempfile.TemporaryDirectory(prefix="mypy-tree-") as cache:
        done = subprocess.run(
            [sys.executable, "-m", "mypy", *FLAGS, f"--cache-dir={cache}", *names],
            capture_output=True,
            text=True,
        )
    last = (done.stdout.strip().splitlines() or [""])[-1]
    if match := FOUND.match(last):
        return int(match[1]), int(match[2]), done.stdout
    if done.returncode == 0 and (match := CLEAN.match(last)):
        return 0, int(match[1]), done.stdout
    return 0, 0, done.stdout + done.stderr


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--changed", action="store_true")
    changed = parser.parse_args(argv).changed
    start = time.monotonic()
    names = python_files(changed)
    batches = groups(names)
    with ThreadPoolExecutor(os.cpu_count() or 1) as pool:
        results = list(pool.map(check, batches))
    for _, _, output in results:
        print(output, end="")
    errors = sum(result[0] for result in results)
    stopped = sum(len(b) for b, r in zip(batches, results, strict=True) if r[1] < len(b))
    line = (
        f"mypy: {errors} error(s) in {len(names)} "
        f"{'changed' if changed else 'tracked'} file(s), {time.monotonic() - start:.0f} s"
    )
    if stopped:
        line += f"; NOT CHECKED: {stopped} file(s), a run stopped before them"
    level = "warning" if errors or stopped else "notice"
    print(f"::{level} title=mypy (advisory)::{line}" if os.getenv("GITHUB_ACTIONS") else line)
    if summary := os.getenv("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write(f"{line}\n")
    return 2 if stopped else 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
