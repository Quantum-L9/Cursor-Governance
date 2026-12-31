#!/usr/bin/env python3
"""Reach an optional consumer's module from root without naming the consumer's files.

Root governance never needs an optional consumer. Where root offers a feature one of them
implements, root names an extension point and asks here. The tracked registry
``environment/contracts/autonomy/MANIFEST.yaml`` names the module in the consumer entry's
``provides`` mapping (extension point -> repository-relative ``.py`` path).

``provider(point)`` returns that module or raises :class:`ProviderUnavailable` with one
readable reason. The manifest is read on every call and is the only source of the path: no
argument, environment variable or workspace can supply one, and a path that leaves the
governance clone is refused. The module is imported under a name derived from the extension
point, so a second request gets the same module, as any Python import does.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import yaml

GOV_ROOT = Path(__file__).resolve().parents[2]
MANIFEST = GOV_ROOT / "environment" / "contracts" / "autonomy" / "MANIFEST.yaml"


class ProviderUnavailable(RuntimeError):
    """No usable module provides the extension point; the message says why."""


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


def _declared(point: str) -> tuple[str, Any]:
    """(consumer id, declared path) of the one consumer that provides ``point``."""
    try:
        manifest = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
        found = [
            (str(entry.get("artifact_id")), entry["provides"][point])
            for entry in manifest["artifacts"]
            if point in (entry.get("provides") or {})
        ]
    except (OSError, UnicodeDecodeError, yaml.YAMLError, KeyError, TypeError, AttributeError) as e:
        detail = " ".join(str(e).split())
        raise ProviderUnavailable(
            f"consumer manifest unreadable: {MANIFEST}: {type(e).__name__}: {detail}"
        ) from e
    if not found:
        raise ProviderUnavailable(f"no registered consumer provides {point!r}")
    if len(found) > 1:
        names = ", ".join(consumer for consumer, _path in found)
        raise ProviderUnavailable(f"more than one consumer provides {point!r}: {names}")
    return found[0]


def provider(point: str) -> ModuleType:
    """The module that provides ``point``; :class:`ProviderUnavailable` when there is none."""
    consumer, declared = _declared(point)
    try:
        path = module_path(GOV_ROOT, declared)
    except ValueError as exc:
        raise ProviderUnavailable(f"consumer {consumer} ({point!r}) {exc}") from exc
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
