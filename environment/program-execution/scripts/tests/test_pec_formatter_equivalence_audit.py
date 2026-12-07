"""Auditor tests for lane P-FMTEQ (by the campaign auditor; builders never edit this file).

Spec: docs/campaigns/pec-hardening-2026-12/lanes/P-FMTEQ.md. `formatter_equivalence` passes
only when each path's head bytes are the pinned formatter's output on its base bytes; it
fails closed when the formatter is unpinned, unavailable or off its pin, or a path is outside
the write scope; and the pipe and inline-code refusal of validation commands is unchanged.
These pin the edges: a version that merely contains the pin, a head file reached through a
symlinked directory, paths that escape the scope, and a declaration that carries a command.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from typing import Any

PE_ROOT = Path(__file__).resolve().parents[2]
if str(PE_ROOT) not in sys.path:
    sys.path.append(str(PE_ROOT))

from peer_execution import validation_methods as vm  # noqa: E402
from peer_execution.validation_command import (  # noqa: E402
    ValidationCommandError,
    validate_validation_command,
)

PIN = "1.2.3"


def _formatter(version_line: str) -> str:
    """A deterministic stand-in: strips trailing whitespace, ends with one newline."""
    return textwrap.dedent(
        f"""\
        #!{sys.executable}
        import sys
        if "--version" in sys.argv:
            print({version_line!r})
            sys.exit(0)
        data = sys.stdin.buffer.read().decode("utf-8")
        lines = [line.rstrip() for line in data.splitlines()]
        sys.stdout.buffer.write(("\\n".join(lines).rstrip("\\n") + "\\n").encode("utf-8"))
        """
    )


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


class _Case(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.repo = self.root / "repo"
        (self.repo / "src").mkdir(parents=True)
        _git(self.repo, "init", "-q", "-b", "main")
        _git(self.repo, "config", "user.email", "t@example.invalid")
        _git(self.repo, "config", "user.name", "T")
        (self.repo / "src" / "a.py").write_text("x = 1   \ny = 2\t\n\n\n", encoding="utf-8")
        (self.repo / "src" / "b.py").write_text("z = 3\n", encoding="utf-8")
        _git(self.repo, "add", "-A")
        _git(self.repo, "commit", "-q", "-m", "base")
        self.base = _git(self.repo, "rev-parse", "HEAD")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def binary(self, version_line: str = f"fakefmt {PIN}", name: str = "fakefmt") -> Path:
        path = self.root / name
        path.write_text(_formatter(version_line), encoding="utf-8")
        path.chmod(0o755)
        return path

    def verify(
        self,
        paths: tuple[str, ...] = ("src/a.py",),
        *,
        binary: Path | None = None,
        writable: tuple[str, ...] = ("src/**",),
    ) -> dict[str, Any]:
        tool = vm.PinnedTool(version=PIN, binary=binary or self.binary())
        return vm.verify_formatter_equivalence(
            repo=self.repo,
            base_sha=self.base,
            worktree=self.repo,
            formatter="ruff",
            paths=list(paths),
            writable_paths=list(writable),
            resolve_pin=lambda pin: tool if pin == "ruff" else None,
        )

    def format_only(self) -> None:
        (self.repo / "src" / "a.py").write_text("x = 1\ny = 2\n", encoding="utf-8")


class OffPinVersionFailsClosed(_Case):
    """Spec 2: fail closed when the formatter's version differs from its pin."""

    def test_a_version_that_only_contains_the_pin_is_off_pin(self) -> None:
        self.format_only()
        for reported in (f"fakefmt {PIN}0", f"fakefmt 1{PIN}", f"fakefmt {PIN}-rc1"):
            with self.subTest(reported=reported):
                result = self.verify(binary=self.binary(reported, name="off"))
                self.assertEqual(result["code"], "FORMATTER_VERSION_MISMATCH", result)

    def test_the_exact_pin_passes(self) -> None:
        """The other direction."""
        self.format_only()
        self.assertEqual(self.verify()["status"], "PASS")


class TheHeadIsTheWorktreeFile(_Case):
    """Spec 1: the head bytes of the path, not bytes reached through a directory link."""

    def test_a_head_file_under_a_symlinked_directory_is_not_format_equivalent(self) -> None:
        elsewhere = self.root / "elsewhere"
        elsewhere.mkdir()
        (elsewhere / "a.py").write_text("x = 1\ny = 2\n", encoding="utf-8")
        (self.repo / "src" / "a.py").unlink()
        (self.repo / "src" / "b.py").unlink()
        (self.repo / "src").rmdir()
        (self.repo / "src").symlink_to(elsewhere, target_is_directory=True)
        result = self.verify()
        self.assertEqual(result["status"], "FAIL", result)

    def test_a_content_change_is_not_format_only(self) -> None:
        (self.repo / "src" / "a.py").write_text("x = 2\ny = 2\n", encoding="utf-8")
        self.assertEqual(self.verify()["code"], "NOT_FORMAT_EQUIVALENT")

    def test_a_new_file_and_a_deleted_file_are_not_format_only(self) -> None:
        (self.repo / "src" / "c.py").write_text("w = 4\n", encoding="utf-8")
        (self.repo / "src" / "b.py").unlink()
        result = self.verify(("src/c.py", "src/b.py"))
        self.assertEqual(result["status"], "FAIL")
        codes = {item["path"]: item["code"] for item in result["paths"]}
        self.assertEqual(codes, {"src/c.py": "BASE_ABSENT", "src/b.py": "HEAD_ABSENT"})


class ScopeFailsClosed(_Case):
    """Spec 2: a path outside the task's write scope fails the whole method."""

    def test_escaping_paths_are_outside_the_scope(self) -> None:
        self.format_only()
        for path in ("src/../README.md", "/etc/hostname", "../repo/src/a.py", "docs/x.md"):
            with self.subTest(path=path):
                result = self.verify(("src/a.py", path))
                self.assertEqual(result["code"], "PATH_OUTSIDE_WRITE_SCOPE", result)

    def test_scope_is_checked_before_any_formatter_runs(self) -> None:
        marker = self.root / "ran"
        script = self.root / "spy"
        script.write_text(f"#!/bin/sh\ntouch {marker}\necho fakefmt {PIN}\n", encoding="utf-8")
        script.chmod(0o755)
        result = self.verify(("docs/x.md",), binary=script)
        self.assertEqual(result["code"], "PATH_OUTSIDE_WRITE_SCOPE")
        self.assertFalse(marker.exists())


class TheDeclarationCarriesNoCommand(_Case):
    """Spec 3: a declared method, not a command-string escape."""

    def test_a_command_beside_the_declaration_is_never_run(self) -> None:
        self.format_only()
        marker = self.root / "pwned"
        tool = vm.PinnedTool(version=PIN, binary=self.binary())
        result = vm.run_declared_method(
            {
                "id": "fmt",
                "method": "formatter_equivalence",
                "formatter": "ruff",
                "paths": ["src/a.py"],
                "command": f"touch {marker}",
                "command_or_inspection": f"touch {marker}",
            },
            repo=self.repo,
            base_sha=self.base,
            worktree=self.repo,
            writable_paths=["src/**"],
            resolve_pin=lambda pin: tool if pin == "ruff" else None,
        )
        self.assertEqual(result["status"], "PASS", result)
        self.assertFalse(marker.exists())

    def test_the_pipe_and_inline_code_refusals_hold(self) -> None:
        for command in (
            "ruff format - < src/a.py | diff - src/a.py",
            "python3 -c 'print(1)'",
            "sh -c 'ruff format src/a.py'",
        ):
            with self.subTest(command=command), self.assertRaises(ValidationCommandError):
                validate_validation_command(command)


class ThePinsAreTheManifests(unittest.TestCase):
    def test_prettier_has_no_pin_and_is_never_run_unpinned(self) -> None:
        self.assertIsNone(vm.manifest_pin("prettier"))

    def test_ruff_and_biome_are_pinned_from_the_manifest(self) -> None:
        for pin, version in (("ruff", "0.16.1"), ("biome", "2.5.8")):
            with self.subTest(pin=pin):
                tool = vm.manifest_pin(pin)
                self.assertIsNotNone(tool)
                self.assertEqual(tool.version, version)


if __name__ == "__main__":
    unittest.main()
