"""Auditor test (scu-2026-12 lane M, PEC-13 / PR #1565): a foreign donor never contributes.

PEC-13 lets the invoking workspace (``L9_PE_MODE_WORKSPACE``) donate the target's
unpublished HEAD, and relies on ``fetch_donor_head`` to refuse any candidate whose
origin is not the target repository. ``donor_matches_repository`` matched by
substring, so a donor whose origin merely contains ``<owner>/<name>`` (a fork named
``<name>-fork``, a longer name, or another owner's nested path) was accepted.
The origin must name exactly the target repository.
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]


def _load():
    spec = importlib.util.spec_from_file_location(
        "run_campaign_foreign_donor_audit", SCRIPTS / "run_campaign.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


rc = _load()
_ENV = {
    **os.environ,
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "audit",
    "GIT_AUTHOR_EMAIL": "audit@example.invalid",
    "GIT_COMMITTER_NAME": "audit",
    "GIT_COMMITTER_EMAIL": "audit@example.invalid",
}


def _git(*args: str, cwd: Path) -> str:
    return subprocess.run(
        ["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True, env=_ENV
    ).stdout.strip()


def _donor_with_origin(temp: Path, origin: Path, url: str, name: str) -> Path:
    donor = temp / name
    subprocess.run(["git", "clone", "-q", str(origin), str(donor)], check=True, env=_ENV)
    _git("remote", "set-url", "origin", url, cwd=donor)
    (donor / "x.txt").write_text(name, encoding="utf-8")
    _git("add", "x.txt", cwd=donor)
    _git("commit", "-qm", name, cwd=donor)
    return donor


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/Org/repo-fork.git",
        "https://github.com/Org/repository.git",
        "https://github.com/Evil/Org/repo.git",
    ],
)
def test_a_lookalike_origin_does_not_donate(url: str) -> None:
    with tempfile.TemporaryDirectory() as raw:
        temp = Path(raw)
        origin = temp / "origin"
        origin.mkdir()
        _git("init", "-q", "-b", "main", cwd=origin)
        (origin / "a.txt").write_text("a", encoding="utf-8")
        _git("add", "a.txt", cwd=origin)
        _git("commit", "-qm", "a", cwd=origin)
        dest = temp / "dest"
        subprocess.run(["git", "clone", "-q", str(origin), str(dest)], check=True, env=_ENV)
        donor = _donor_with_origin(temp, origin, url, "foreign")
        assert not rc.donor_matches_repository(donor, "Org/repo"), url
        assert rc.fetch_donor_head(dest, donor, "Org/repo") == "", url


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/Org/repo.git",
        "https://github.com/Org/repo",
        "https://github.com/org/REPO.git",
        "git@github.com:Org/repo.git",
    ],
)
def test_the_target_repository_still_matches(url: str) -> None:
    with tempfile.TemporaryDirectory() as raw:
        temp = Path(raw)
        origin = temp / "origin"
        origin.mkdir()
        _git("init", "-q", "-b", "main", cwd=origin)
        (origin / "a.txt").write_text("a", encoding="utf-8")
        _git("add", "a.txt", cwd=origin)
        _git("commit", "-qm", "a", cwd=origin)
        donor = _donor_with_origin(temp, origin, url, "target")
        assert rc.donor_matches_repository(donor, "Org/repo"), url
