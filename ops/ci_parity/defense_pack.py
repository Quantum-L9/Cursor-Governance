#!/usr/bin/env python3
"""Install and activate the newest published L9 defense pack for the CI Debt LSP.

Wiring only. Every trust decision is made by the LSP's own
``l9-debt-lsp-contracts`` (``install-pack``, ``activate-pack``,
``active-pack``); this module finds the release, hands the publisher's public
key to the LSP's trust registry, and calls those commands.

1. The newest ``defense-v*`` tag of ``Quantum-L9/l9-ci-debt-intelligence``
   (public) by semantic version, on a channel this machine follows, over plain
   git and release-asset HTTPS. The channel is the one the publisher wrote in
   the release's ``publication-manifest.json`` (``experimental``, ``shadow`` or
   ``stable``). A machine follows ``stable``; hosted Claude Code follows all
   three, so a new pack is proven there before it reaches any other machine.
   ``L9_DEFENSE_PACK_CHANNELS`` (comma separated) overrides both. The GitHub API is
   not used: a hosted session's API access is limited to the repositories
   attached to it, and this one usually is not.
2. The publisher's public key, ``defense-pack-publisher.pem`` beside this file.
   It is not a secret: what matters is that nobody changes it unreviewed, so it
   is committed rather than read from the vault, where a refused login left the
   machine without a pack. The key a release carries is never the trusted one.
3. ``install-pack``, ``activate-pack``, then ``active-pack`` as the check.
4. The organization's telemetry policy, while that pack is the active one
   (``lsp_telemetry.py``): what the pack prevents is reported back.

Fail-open: with no published pack, or on any failure, the LSP keeps the pack it
had (or its packaged SDK baseline rules) and one line says so. A release this
module already activated is not activated again, so an operator's
``rollback-pack`` stands until a newer release is published.
A failed attempt is retried after five minutes, and at every SessionStart.

    defense_pack.py ensure [--if-stale]   provision now; prints one line
    defense_pack.py start                 print the last result, refresh detached
                                          (a failed attempt is always retried)
    defense_pack.py deliver               send the LSP's queued events now
        --linger   and again an interval later, while there are new ones
        --at-end   all of them, and count what is left in the session's record

State root: ``L9_DEBT_LSP_STATE_ROOT`` when set, otherwise the LSP's own
default. The native plugin and the edit-time lane get the same one.
"""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
GOV = HERE.parents[1]
for _path in (HERE, GOV / "ops" / "secrets"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import lsp_telemetry  # noqa: E402
import manifest  # noqa: E402

TOOL = "l9-debt-lsp-check"
CONTRACTS = "l9-debt-lsp-contracts"
STATE_ROOT_ENV = "L9_DEBT_LSP_STATE_ROOT"
PUBLISHER_KEY = HERE / "defense-pack-publisher.pem"
ISSUER = "Quantum-L9/l9-ci-debt-intelligence"
REPO_URL = f"https://github.com/{ISSUER}"
MANIFEST_ASSET = "publication-manifest.json"
RECORD = "defense-pack.json"
STALE_AFTER = 6 * 3600
#: An ``unavailable`` result is a fault, not a finding about the publisher: it
#: is retried this soon. Long enough that a lasting fault costs one detached
#: lookup per interval, not one per edit.
RETRY_UNAVAILABLE_AFTER = 300
TIMEOUT = 60
CHANNELS_ENV = "L9_DEFENSE_PACK_CHANNELS"
#: The publisher's channels (l9-ci-debt-intelligence publish-defense-pack.yml).
CHANNELS = ("experimental", "shadow", "stable")
DEFAULT_CHANNELS = ("stable",)
#: Hosted Claude Code (founder decision, 2026-12-23). Its containers are
#: discarded after a session, and a pack's rules show a note without blocking.
HOSTED_CHANNELS = CHANNELS
#: Releases read, newest first, before giving up on finding one on a followed
#: channel. Bounds the manifest downloads of one refresh.
MAX_CANDIDATES = 5
_TAG = re.compile(
    r"defense-v(?P<core>\d+\.\d+\.\d+)(?:-(?P<pre>[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
)


class PackUnavailable(RuntimeError):
    """The newest pack could not be provisioned; the message carries no secret."""


# --- release discovery --------------------------------------------------------


def version_key(tag: str) -> tuple[Any, ...] | None:
    """Semantic-version order of a ``defense-v*`` tag; None for any other tag."""
    match = _TAG.fullmatch(tag)
    if match is None:
        return None
    core = tuple(int(part) for part in match["core"].split("."))
    if match["pre"] is None:
        return (core, 1, ())
    pre = tuple(
        (0, int(part), "") if part.isdigit() else (1, 0, part) for part in match["pre"].split(".")
    )
    return (core, 0, pre)


def newest_first(tags: list[str]) -> list[str]:
    known = [tag for tag in tags if version_key(tag) is not None]
    return sorted(known, key=lambda tag: version_key(tag) or (), reverse=True)


def newest_tag(tags: list[str]) -> str | None:
    ordered = newest_first(tags)
    return ordered[0] if ordered else None


def accepted_channels(env: Mapping[str, str]) -> tuple[str, ...]:
    """The channels this machine follows; an unknown name is a fault, not a wildcard."""
    raw = env.get(CHANNELS_ENV, "")
    names = tuple(dict.fromkeys(part.strip() for part in raw.split(",") if part.strip()))
    if not names:
        hosted = env.get("CLAUDE_CODE_REMOTE") == "true"
        return HOSTED_CHANNELS if hosted else DEFAULT_CHANNELS
    unknown = sorted(name for name in names if name not in CHANNELS)
    if unknown:
        raise PackUnavailable(f"{CHANNELS_ENV} names an unknown channel: {', '.join(unknown)}")
    return names


def published_tags() -> list[str]:
    try:
        proc = subprocess.run(
            ["git", "ls-remote", "--tags", "--refs", REPO_URL, "defense-v*"],
            capture_output=True,
            text=True,
            timeout=TIMEOUT,
            check=False,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise PackUnavailable(f"release lookup failed ({type(exc).__name__})") from exc
    if proc.returncode != 0:
        raise PackUnavailable(f"release lookup failed (git exit {proc.returncode})")
    return [line.rsplit("refs/tags/", 1)[-1] for line in proc.stdout.splitlines() if line.strip()]


def download(tag: str, asset: str, dest: Path) -> None:
    url = f"{REPO_URL}/releases/download/{tag}/{asset}"
    argv = ["curl", "-fsSL", "--retry", "2", "--max-time", str(TIMEOUT), "-o", str(dest), url]
    try:
        proc = subprocess.run(argv, capture_output=True, timeout=TIMEOUT * 4, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        raise PackUnavailable(f"{tag}: {asset} download failed ({type(exc).__name__})") from exc
    if proc.returncode != 0:
        raise PackUnavailable(f"{tag}: {asset} download failed (curl exit {proc.returncode})")


# --- the LSP's own commands ---------------------------------------------------


def _last_line(text: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return lines[-1][:240] if lines else "no output"


def _json_command(argv: list[str], what: str, stdin: str | None = None) -> dict[str, Any]:
    try:
        proc = subprocess.run(
            argv, input=stdin, capture_output=True, text=True, timeout=TIMEOUT, check=False
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise PackUnavailable(f"{what} failed ({type(exc).__name__})") from exc
    if proc.returncode != 0:
        raise PackUnavailable(f"{what} refused: {_last_line(proc.stderr)}")
    try:
        data = json.loads(proc.stdout)
    except ValueError as exc:
        raise PackUnavailable(f"{what} returned no JSON") from exc
    if not isinstance(data, dict):
        raise PackUnavailable(f"{what} returned no JSON object")
    return data


class Lsp:
    """The installed LSP: its contracts command bound to one state root."""

    def __init__(self, client: Path, env: Mapping[str, str]) -> None:
        self.bin = client.resolve().parent
        override = env.get(STATE_ROOT_ENV)
        self.state_root = (
            Path(override).expanduser().resolve()
            if override
            else Path(str(self._helper("root")["state_root"]))
        )

    def _helper(self, what: str, stdin: str | None = None) -> dict[str, Any]:
        argv = [str(self.bin / "python"), "-I", str(HERE / "defense_pack_trust.py"), what]
        return _json_command(argv, f"LSP {what} lookup", stdin)

    def contracts(self, *args: str) -> dict[str, Any]:
        argv = [str(self.bin / CONTRACTS), "--state-root", str(self.state_root), *args]
        return _json_command(argv, args[0])

    def active_pack(self) -> str:
        return str(self.contracts("active-pack").get("pack_id") or "")

    def installed(self, pack_id: str) -> bool:
        try:
            self.contracts("verify-installed-pack", "--pack-id", pack_id)
        except PackUnavailable:
            return False
        return True

    def trust(self, pem: str) -> None:
        """Make ``pem`` this publisher's one trusted key; keep other issuers'."""
        key = self._helper("key", pem)
        path = self.state_root / "trust" / "trusted-keys.json"
        others: list[Any] = []
        if path.is_file():
            try:
                document = json.loads(path.read_text(encoding="utf-8"))
                others = [k for k in document["keys"] if k.get("issuer") != ISSUER]
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
                raise PackUnavailable(f"existing {path.name} is unreadable; left as is") from exc
        entry = {
            "key_id": key["key_id"],
            "algorithm": "Ed25519",
            "public_key": key["public_key"],
            "enabled": True,
            "usages": ["defense-pack-verification"],
            "issuer": ISSUER,
            "limitations": [],
        }
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        _write_json(
            path, {"schema_version": "l9.trusted-key-registry/v1", "keys": [*others, entry]}
        )


def publisher_key() -> str:
    try:
        return PUBLISHER_KEY.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise PackUnavailable(f"{PUBLISHER_KEY.name} is unreadable") from exc


# --- the step -----------------------------------------------------------------


def _write_json(path: Path, data: dict[str, Any]) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)


def read_record(loaded: manifest.Manifest) -> dict[str, Any]:
    try:
        data = json.loads((loaded.install_root / RECORD).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def stale(record: Mapping[str, Any], env: Mapping[str, str] | None = None) -> bool:
    """Too old, or about another state root than the one this environment names.

    A failed attempt (``unavailable``) goes stale after RETRY_UNAVAILABLE_AFTER.
    """
    override = (os.environ if env is None else env).get(STATE_ROOT_ENV)
    if override and record.get("state_root") != str(Path(override).expanduser().resolve()):
        return True
    checked = record.get("checked_at")
    fresh_for = RETRY_UNAVAILABLE_AFTER if record.get("status") == "unavailable" else STALE_AFTER
    return not isinstance(checked, int | float) or not 0 <= time.time() - checked < fresh_for


def lsp_env(loaded: manifest.Manifest, env: Mapping[str, str] | None = None) -> dict[str, str]:
    """The state root every delivery of the LSP must share, as environment."""
    root = (os.environ if env is None else env).get(STATE_ROOT_ENV) or read_record(loaded).get(
        "state_root"
    )
    return {STATE_ROOT_ENV: str(root)} if root else {}


def _provision(lsp: Lsp, previous: Mapping[str, Any], env: Mapping[str, str]) -> dict[str, Any]:
    tags = newest_first(published_tags())
    active = lsp.active_pack()
    if not tags:
        return {"status": "none_published", "active_pack": active}
    channels = accepted_channels(env)
    same_root = previous.get("state_root") == str(lsp.state_root)
    done = str(previous.get("pack_id") or "")
    with tempfile.TemporaryDirectory(prefix="l9-defense-pack-") as tmp:
        for index, tag in enumerate(tags[:MAX_CANDIDATES]):
            followed = previous.get("channel") in channels
            if (
                same_root
                and previous.get("tag") == tag
                and followed
                and done
                and lsp.installed(done)
            ):
                status = "active" if active == done else "held"
                return {
                    "status": status,
                    "tag": tag,
                    "pack_id": done,
                    "channel": previous["channel"],
                    "active_pack": active,
                }
            published = Path(tmp) / str(index) / MANIFEST_ASSET
            published.parent.mkdir()
            download(tag, MANIFEST_ASSET, published)
            try:
                document = json.loads(published.read_text(encoding="utf-8"))
                name, pack_id = str(document["archive_name"]), str(document["pack_id"])
                channel = document.get("channel")
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
                raise PackUnavailable(f"{tag}: {MANIFEST_ASSET} is malformed") from exc
            if channel not in channels:
                # Another channel's release, or one that names no channel: not
                # for this machine. An older release may be.
                continue
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]*\.tar\.gz", name):
                raise PackUnavailable(f"{tag}: refusing archive name in {MANIFEST_ASSET}")
            archive = published.parent / name
            download(tag, name, archive)
            lsp.trust(publisher_key())
            lsp.contracts("install-pack", "--manifest", str(published), "--archive", str(archive))
            lsp.contracts("activate-pack", "--pack-id", pack_id)
            active = lsp.active_pack()
            if active != pack_id:
                raise PackUnavailable(f"{tag}: active-pack does not report the activated pack")
            return {
                "status": "active",
                "tag": tag,
                "pack_id": pack_id,
                "channel": channel,
                "active_pack": active,
                # A pack was just installed, perhaps into an emptied state
                # root: what was applied for the previous one no longer counts.
                "telemetry": None,
            }
    return {
        "status": "none_on_channel",
        "channels": list(channels),
        "newest_tag": tags[0],
        "active_pack": active,
    }


def _reconcile_telemetry(lsp: Lsp, record: dict[str, Any]) -> None:
    """Consent follows the pack; a fault here never changes the pack's result."""
    try:
        applied = lsp_telemetry.reconcile(lsp, record)
    except (PackUnavailable, OSError, ValueError) as exc:
        reason = str(exc) if isinstance(exc, PackUnavailable) else type(exc).__name__
        record["telemetry_fault"] = reason
        return
    if applied is not None:
        record["telemetry"] = applied


def ensure(
    *,
    if_stale: bool = False,
    loaded: manifest.Manifest | None = None,
    env: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Provision the newest pack; returns the record. Never raises for a pack fault."""
    source = dict(os.environ if env is None else env)
    loaded = loaded or manifest.load()
    client = loaded.resolve(TOOL)
    if client is None:
        return {"status": "unavailable", "reason": f"{TOOL} not installed"}
    with (loaded.install_root / ".defense-pack.lock").open("w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        previous = read_record(loaded)
        if if_stale and not stale(previous, source):
            return previous
        record: dict[str, Any] = {
            k: previous[k]
            for k in ("state_root", "tag", "pack_id", "channel", "telemetry")
            if k in previous
        }
        try:
            lsp = Lsp(client, source)
            if record.get("state_root") != str(lsp.state_root):
                record = {"state_root": str(lsp.state_root)}
            record.update(_provision(lsp, previous, source))
            _reconcile_telemetry(lsp, record)
        except (PackUnavailable, OSError) as exc:
            reason = str(exc) if isinstance(exc, PackUnavailable) else type(exc).__name__
            record.update(status="unavailable", reason=reason)
        record["checked_at"] = int(time.time())
        _write_json(loaded.install_root / RECORD, record)
    return record


def _describe_telemetry(record: Mapping[str, Any]) -> str:
    if record.get("telemetry_fault"):
        return f"; WARN telemetry policy not applied: {record['telemetry_fault']}"
    return "; what it flags is reported to CI intelligence" if lsp_telemetry.granted(record) else ""


def describe(record: Mapping[str, Any]) -> str:
    status = record.get("status")
    pack = f"{record.get('tag')} ({str(record.get('pack_id'))[:17]})"
    if status == "active":
        return f"defense-pack: {pack} active" + _describe_telemetry(record)
    if status == "held":
        return f"defense-pack: {pack} was deactivated on this machine; left as is"
    if status == "none_published":
        kept = record.get("active_pack")
        return "defense-pack: none published yet; " + (
            f"{str(kept)[:17]} stays active" if kept else "the LSP runs its SDK baseline rules only"
        )
    if status == "none_on_channel":
        kept = record.get("active_pack")
        followed = ", ".join(str(name) for name in record.get("channels") or [])
        return (
            f"defense-pack: none published on {followed} "
            f"(newest release {record.get('newest_tag')} is on another channel); "
            + (
                f"{str(kept)[:17]} stays active"
                if kept
                else "the LSP runs its SDK baseline rules only"
            )
        )
    if status == "unavailable":
        return f"defense-pack: WARN not provisioned: {record.get('reason')}; continuing without it"
    return "defense-pack: not checked yet"


def _detach(loaded: manifest.Manifest, log_name: str, *args: str) -> None:
    """Run one of this file's commands detached, so no session or edit waits on it."""
    if loaded.resolve(TOOL) is None:
        return
    with (loaded.install_root / log_name).open("w") as log:
        subprocess.Popen(
            [sys.executable, str(HERE / "defense_pack.py"), *args],
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=log,
            start_new_session=True,
        )


def start(loaded: manifest.Manifest, *, force: bool = False) -> None:
    """Refresh the pack in a detached worker; ``force`` skips the freshness check."""
    _detach(loaded, "defense-pack.log", "ensure", *(() if force else ("--if-stale",)))


def start_delivery(loaded: manifest.Manifest) -> None:
    """Send the LSP's queued events in a detached worker, when it is time to look."""
    with contextlib.suppress(OSError):
        if lsp_telemetry.due(loaded, read_record(loaded)):
            _detach(loaded, "lsp-telemetry.log", "deliver", "--linger")


def deliver(
    loaded: manifest.Manifest, how: Callable[..., dict[str, Any]] = lsp_telemetry.deliver
) -> dict[str, Any]:
    """Send the LSP's queued events (one batch by default); returns the record."""
    record = read_record(loaded)
    client, root = loaded.resolve(TOOL), record.get("state_root")
    if client is None or not root or not lsp_telemetry.granted(record):
        return {"status": "off"}
    lsp = Lsp(client, {STATE_ROOT_ENV: str(root)})
    return how(lsp, loaded)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("ensure").add_argument("--if-stale", action="store_true")
    commands.add_parser("start")
    sending = commands.add_parser("deliver").add_mutually_exclusive_group()
    sending.add_argument("--linger", action="store_true")
    sending.add_argument("--at-end", action="store_true")
    args = parser.parse_args(argv)
    if manifest.disabled():
        return 0
    loaded = manifest.load()
    if args.command == "ensure":
        print(describe(ensure(if_stale=args.if_stale, loaded=loaded)))
        return 0
    if args.command == "deliver":
        how = lsp_telemetry.deliver
        if args.linger or args.at_end:
            how = lsp_telemetry.linger if args.linger else lsp_telemetry.finish
        sent = deliver(loaded, how)
        print(f"lsp-telemetry: {lsp_telemetry.loss(sent) or sent['status']}")
        return 0
    record = read_record(loaded)
    # SessionStart is the first step that runs with the session's secrets, so a
    # failed attempt is retried here whatever its age: the Setup script's
    # attempt is made before the Infisical machine identity exists.
    failed = record.get("status") == "unavailable"
    print(describe(record) + ("; retrying in the background" if failed else ""))
    if failed or stale(record):
        start(loaded, force=failed)
    fault = lsp_telemetry.describe(lsp_telemetry.read_record(loaded))
    if fault and lsp_telemetry.granted(record):
        print(fault)
    start_delivery(loaded)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
