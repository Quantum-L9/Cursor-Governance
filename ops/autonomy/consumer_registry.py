#!/usr/bin/env python3
"""Reach an optional consumer's modules and generators without naming its files.

Root governance never needs an optional consumer. Where root offers a feature one of them
implements, root names an extension point and asks here. The tracked registry
``environment/contracts/autonomy/MANIFEST.yaml`` names the module in the consumer entry's
``provides`` mapping (extension point -> repository-relative ``.py`` path).

``provider(point)`` returns that module or raises :class:`ProviderUnavailable` with one
readable reason. The manifest is read on every call and is the only source of the path: no
argument, environment variable or workspace can supply one, and a path that leaves the
governance clone is refused. The module is imported under a name derived from the extension
point, so a second request gets the same module, as any Python import does.
``provider_path(point)`` answers with the file alone, for a caller that only reads it.

``generation()`` returns the consumer's ``generates`` declaration: the commands that rewrite
its derived files, in order, the file each writes, and their validators. It is None only when
no registered consumer declares one. A declaration that is present but malformed, or that
names a missing script, raises :class:`DeclarationError`: broken is never read as absent.

Run as a script it prints that declaration as JSON (``null`` when there is none), for a
caller whose own interpreter may lack PyYAML; a broken one prints the reason and exits 1.
"""

from __future__ import annotations

import dataclasses
import importlib.util
import json
import sys
from pathlib import Path, PurePosixPath
from types import ModuleType
from typing import Any

import yaml

GOV_ROOT = Path(__file__).resolve().parents[2]
MANIFEST = GOV_ROOT / "environment" / "contracts" / "autonomy" / "MANIFEST.yaml"


class ProviderUnavailable(RuntimeError):
    """No usable module provides the extension point; the message says why."""


class DeclarationError(ProviderUnavailable):
    """The manifest or a declaration in it is present but cannot be used."""


@dataclasses.dataclass(frozen=True)
class Step:
    """One generator run: ``python -B <command>`` from the repository root."""

    command: tuple[str, ...]
    output: str
    only_if_output_exists: bool


@dataclasses.dataclass(frozen=True)
class Generation:
    """The derived files one consumer owns, and how they are rewritten and checked."""

    name: str
    steps: tuple[Step, ...]
    validators: tuple[tuple[str, ...], ...]


def module_path(root: Path, declared: Any) -> Path:
    """The file a ``provides`` value names under ``root``; ValueError with the reason if refused."""
    if not isinstance(declared, str) or not declared.strip():
        raise ValueError(f"names no module path: {declared!r}")
    root = root.resolve()
    path = (root / declared).resolve()
    if Path(declared).is_absolute() or not path.is_relative_to(root):
        raise ValueError(f"names a path outside the governance clone: {declared}")
    if path.suffix != ".py" or not path.is_file():
        raise ValueError(f"names a missing module file: {declared}")
    return path


def parse_generation(root: Path, value: Any) -> Generation:
    """A ``generates`` value as data; ValueError with the reason when it cannot be used."""

    def text(where: str, item: Any) -> str:
        if not isinstance(item, str) or not item.strip():
            raise ValueError(f"generates.{where} must be a non-empty string: {item!r}")
        return item

    def keys(where: str, item: Any, wanted: set[str]) -> dict[str, Any]:
        if not isinstance(item, dict) or set(item) != wanted:
            raise ValueError(f"generates{where} must have exactly the keys {sorted(wanted)}")
        return item

    def items(where: str, item: Any) -> list[Any]:
        if not isinstance(item, list) or not item:
            raise ValueError(f"generates.{where} must be a non-empty list")
        return item

    def command(where: str, item: Any) -> tuple[str, ...]:
        argv = tuple(text(where, token) for token in items(where, item))
        try:
            module_path(root, argv[0])
        except ValueError as exc:
            raise ValueError(f"generates.{where} {exc}") from exc
        return argv

    value = keys("", value, {"name", "steps", "validators"})
    steps = []
    for index, item in enumerate(items("steps", value["steps"])):
        where = f"steps[{index}]"
        step = keys(f".{where}", item, {"command", "output", "only_if_output_exists"})
        output = text(f"{where}.output", step["output"])
        path = PurePosixPath(output)
        if path.is_absolute() or ".." in path.parts or str(path) != output:
            raise ValueError(f"generates.{where}.output is not a repository path: {output}")
        if not isinstance(step["only_if_output_exists"], bool):
            raise ValueError(f"generates.{where}.only_if_output_exists must be true or false")
        steps.append(
            Step(
                command(f"{where}.command", step["command"]), output, step["only_if_output_exists"]
            )
        )
    if len({step.output for step in steps}) != len(steps):
        raise ValueError("generates.steps name one output twice")
    validators = tuple(
        command(f"validators[{index}]", item)
        for index, item in enumerate(items("validators", value["validators"]))
    )
    return Generation(text("name", value["name"]), tuple(steps), validators)


def _declarations(key: str) -> list[tuple[str, Any]]:
    """(consumer id, value) of every manifest entry that has ``key``."""
    try:
        manifest = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
        return [
            (str(entry["artifact_id"]), entry[key])
            for entry in manifest["artifacts"]
            if key in entry
        ]
    except (OSError, UnicodeDecodeError, yaml.YAMLError, KeyError, TypeError) as e:
        detail = " ".join(str(e).split())
        raise DeclarationError(
            f"consumer manifest unreadable: {MANIFEST}: {type(e).__name__}: {detail}"
        ) from e


def registered(consumer: str) -> bool:
    """Whether the manifest has an entry for ``consumer``."""
    return any(name == consumer for name, _value in _declarations("artifact_id"))


def generation() -> Generation | None:
    """The registered consumer's generators; None only when no consumer declares any."""
    found = _declarations("generates")
    if not found:
        return None
    if len(found) > 1:
        names = ", ".join(consumer for consumer, _value in found)
        raise DeclarationError(f"more than one consumer declares generates: {names}")
    consumer, value = found[0]
    try:
        return parse_generation(GOV_ROOT, value)
    except ValueError as exc:
        raise DeclarationError(f"consumer {consumer}: {exc}") from exc


def _declared(point: str) -> tuple[str, Any]:
    """(consumer id, declared path) of the one consumer that provides ``point``."""
    found = []
    for consumer, provides in _declarations("provides"):
        if not isinstance(provides, dict):
            raise DeclarationError(f"consumer {consumer}: provides is not a mapping")
        if point in provides:
            found.append((consumer, provides[point]))
    if not found:
        raise ProviderUnavailable(f"no registered consumer provides {point!r}")
    if len(found) > 1:
        names = ", ".join(consumer for consumer, _path in found)
        raise ProviderUnavailable(f"more than one consumer provides {point!r}: {names}")
    return found[0]


def _resolve(point: str) -> tuple[str, Any, Path]:
    consumer, declared = _declared(point)
    try:
        return consumer, declared, module_path(GOV_ROOT, declared)
    except ValueError as exc:
        raise ProviderUnavailable(f"consumer {consumer} ({point!r}) {exc}") from exc


def provider_path(point: str) -> Path:
    """The file that provides ``point``, not loaded; :class:`ProviderUnavailable` if none."""
    return _resolve(point)[2]


def provider(point: str) -> ModuleType:
    """The module that provides ``point``; :class:`ProviderUnavailable` when there is none."""
    consumer, declared, path = _resolve(point)
    name = f"l9_consumer_{point.replace('-', '_')}"
    loaded = sys.modules.get(name)
    if loaded is not None and loaded.__file__ == str(path):
        return loaded
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None  # a .py file always has a loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses resolve their module through sys.modules
    try:
        spec.loader.exec_module(module)
    except Exception as exc:
        sys.modules.pop(name, None)
        detail = " ".join(str(exc).split())
        raise ProviderUnavailable(
            f"consumer {consumer} ({point!r}) failed to load {declared}: "
            f"{type(exc).__name__}: {detail}"
        ) from exc
    return module


def main() -> int:
    try:
        found = generation()
    except DeclarationError as exc:
        print(exc, file=sys.stderr)
        return 1
    print(json.dumps(dataclasses.asdict(found) if found else None))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
