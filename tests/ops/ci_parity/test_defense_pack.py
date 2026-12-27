"""defense_pack.py: provision the newest published pack with the LSP's commands.

The LSP owns every trust decision, so it is replaced here by a recorder. These
tests pin the wiring: which release is chosen, the order of the commands, what
is trusted, that a fault never raises, that an operator's
rollback stands, and that both deliveries get the same state root.
"""

from __future__ import annotations

import base64
import json
import subprocess
import sys
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
PKG = REPO_ROOT / "ops" / "ci_parity"
if str(PKG) not in sys.path:
    sys.path.insert(0, str(PKG))

import defense_pack as dp  # noqa: E402
import lsp_plugin  # noqa: E402
import manifest  # noqa: E402
import run  # noqa: E402

PEM = "-----BEGIN PUBLIC KEY-----\nnot-a-real-key\n-----END PUBLIC KEY-----\n"
#: The channel each fake release was published on; ``stable`` when not named.
CHANNEL_OF: dict[str, str] = {}
#: Every (tag, asset) the step downloaded, in order.
DOWNLOADS: list[tuple[str, str]] = []


class FakeLsp:
    """Records the calls the real ``Lsp`` would make to the contracts command."""

    calls: list[str] = []
    active = ""
    packs: set[str] = set()
    refuse = ""

    def __init__(self, client: Path, env: dict[str, str]) -> None:
        self.state_root = Path(env["L9_DEBT_LSP_STATE_ROOT"])

    def active_pack(self) -> str:
        return FakeLsp.active

    def installed(self, pack_id: str) -> bool:
        return pack_id in FakeLsp.packs

    def trust(self, pem: str) -> None:
        assert pem == PEM
        FakeLsp.calls.append("trust")

    def contracts(self, *args: str) -> dict[str, Any]:
        FakeLsp.calls.append(args[0])
        if args[0] == FakeLsp.refuse:
            raise dp.PackUnavailable(f"{args[0]} refused: bad signature")
        if args[0] == "install-pack":
            document = json.loads(Path(args[args.index("--manifest") + 1]).read_text())
            assert Path(args[args.index("--archive") + 1]).is_file()
            FakeLsp.packs.add(document["pack_id"])
        if args[0] == "activate-pack":
            FakeLsp.active = args[args.index("--pack-id") + 1]
        return {}


@pytest.fixture
def loaded(tmp_path: Path) -> manifest.Manifest:
    """The real manifest over a scratch install root holding a stub client."""
    base = replace(manifest.load(), install_root=tmp_path / "root")
    client = tmp_path / "bin" / "l9-debt-lsp-check"
    client.parent.mkdir()
    client.write_text("#!/bin/sh\n")
    client.chmod(0o755)
    base.install_root.mkdir()
    base.state_path.write_text(
        json.dumps({dp.TOOL: {"version": base.tools[dp.TOOL].version, "path": str(client)}})
    )
    return base


@pytest.fixture
def world(
    monkeypatch: pytest.MonkeyPatch, loaded: manifest.Manifest, tmp_path: Path
) -> Callable[..., dict[str, Any]]:
    FakeLsp.calls, FakeLsp.active, FakeLsp.packs, FakeLsp.refuse = [], "", set(), ""
    CHANNEL_OF.clear()
    DOWNLOADS.clear()

    def download(tag: str, asset: str, dest: Path) -> None:
        # A real publication manifest always names its channel
        # (l9-ci-debt-intelligence publication/publisher.py).
        document = {
            "archive_name": "pack.tar.gz",
            "pack_id": f"pack_{tag}",
            "channel": CHANNEL_OF.get(tag, "stable"),
            # A real manifest carries the signer's public key. It is never the
            # trusted one: FakeLsp.trust accepts only the committed PEM.
            "public_key": "key-from-the-release",
        }
        DOWNLOADS.append((tag, asset))
        dest.write_text(json.dumps(document) if asset == dp.MANIFEST_ASSET else "archive")

    monkeypatch.setattr(dp, "Lsp", FakeLsp)
    monkeypatch.setattr(dp, "download", download)
    monkeypatch.setattr(dp, "publisher_key", lambda: PEM)
    env = {"L9_DEBT_LSP_STATE_ROOT": str(tmp_path / "state")}

    def go(tags: list[str], channels: str | None = None, **kwargs: Any) -> dict[str, Any]:
        monkeypatch.setattr(dp, "published_tags", lambda: tags)
        followed = {} if channels is None else {dp.CHANNELS_ENV: channels}
        return dp.ensure(loaded=loaded, env={**env, **followed}, **kwargs)

    return go


def test_newest_tag_follows_semantic_version_order() -> None:
    order = ["0.1.0-exp.2", "0.1.0-exp.10", "0.1.0", "0.2.0-exp.1", "0.10.0"]
    tags = [f"defense-v{v}" for v in order]
    assert sorted(reversed(tags), key=dp.version_key) == tags
    assert dp.newest_tag([*reversed(tags), "v9.0.0", "snapshot-1", "defense-vnext"]) == tags[-1]
    assert dp.newest_tag(["v0.2.0"]) is None


def test_newest_release_is_trusted_installed_activated_then_checked(world, loaded) -> None:
    record = world(["defense-v0.1.0", "defense-v0.2.0"])
    assert FakeLsp.calls == [
        "trust",
        "install-pack",
        "activate-pack",
        "telemetry-policy-apply",
    ]
    assert (record["status"], record["pack_id"]) == ("active", "pack_defense-v0.2.0")
    assert dp.read_record(loaded) == record
    assert "active" in dp.describe(record)
    world(["defense-v0.2.0"])  # same release: nothing is installed or applied again
    assert len(FakeLsp.calls) == 4


def test_an_experimental_release_does_not_reach_a_machine_that_follows_stable(
    world, monkeypatch
) -> None:
    monkeypatch.setattr(dp, "publisher_key", lambda: pytest.fail("key read for nothing"))
    CHANNEL_OF["defense-v0.1.0-exp.1"] = "experimental"
    record = world(["defense-v0.1.0-exp.1"])
    assert record["status"] == "none_on_channel" and FakeLsp.calls == []
    assert record["channels"] == ["stable"] and record["newest_tag"] == "defense-v0.1.0-exp.1"
    assert DOWNLOADS == [("defense-v0.1.0-exp.1", dp.MANIFEST_ASSET)], "no archive is fetched"
    line = dp.describe(record)
    assert "none published on stable" in line and "baseline" in line and "WARN" not in line


def test_the_newest_release_on_a_followed_channel_is_chosen_over_a_newer_one(world) -> None:
    CHANNEL_OF["defense-v0.3.0"] = "experimental"
    CHANNEL_OF["defense-v0.2.0"] = "shadow"
    record = world(["defense-v0.1.0", "defense-v0.2.0", "defense-v0.3.0"])
    assert (record["status"], record["tag"], record["channel"]) == (
        "active",
        "defense-v0.1.0",
        "stable",
    )
    assert FakeLsp.active == "pack_defense-v0.1.0"
    calls = len(FakeLsp.calls)
    world(["defense-v0.1.0", "defense-v0.2.0", "defense-v0.3.0"])  # nothing is installed again
    assert len(FakeLsp.calls) == calls


def test_a_machine_follows_the_channels_it_is_told_to(world) -> None:
    CHANNEL_OF["defense-v0.2.0"] = "experimental"
    assert world(["defense-v0.1.0", "defense-v0.2.0"])["tag"] == "defense-v0.1.0"
    record = world(["defense-v0.1.0", "defense-v0.2.0"], channels="stable, experimental")
    assert (record["tag"], record["channel"]) == ("defense-v0.2.0", "experimental")
    assert FakeLsp.active == "pack_defense-v0.2.0"


@pytest.mark.parametrize(
    ("env", "followed"),
    [
        ({}, ("stable",)),
        ({"CLAUDE_CODE_REMOTE": "false"}, ("stable",)),
        ({"CLAUDE_CODE_REMOTE": "true"}, ("experimental", "shadow", "stable")),
        ({"CLAUDE_CODE_REMOTE": "true", dp.CHANNELS_ENV: "stable"}, ("stable",)),
    ],
    ids=["another machine", "not hosted", "hosted Claude Code", "hosted, told otherwise"],
)
def test_only_hosted_claude_code_takes_experimental_packs_unasked(
    env: dict[str, str], followed: tuple[str, ...]
) -> None:
    assert dp.accepted_channels(env) == followed


def test_an_unknown_channel_name_is_a_fault_not_a_wildcard(world) -> None:
    record = world(["defense-v0.1.0"], channels="stable,nightly")
    assert record["status"] == "unavailable" and FakeLsp.calls == []
    assert "unknown channel: nightly" in dp.describe(record)


def test_a_release_that_names_no_channel_is_not_installed(world, monkeypatch) -> None:
    def download(tag: str, asset: str, dest: Path) -> None:
        dest.write_text(json.dumps({"archive_name": "pack.tar.gz", "pack_id": "pack_x"}))

    monkeypatch.setattr(dp, "download", download)
    record = world(["defense-v0.1.0"])
    assert record["status"] == "none_on_channel" and FakeLsp.calls == []


def test_the_search_for_a_followed_channel_is_bounded(world) -> None:
    tags = [f"defense-v0.{minor}.0" for minor in range(dp.MAX_CANDIDATES + 3)]
    for tag in tags:
        CHANNEL_OF[tag] = "experimental"
    record = world(tags)
    assert record["status"] == "none_on_channel"
    assert len(DOWNLOADS) == dp.MAX_CANDIDATES


def test_no_published_pack_is_stated_and_needs_no_key(world, monkeypatch) -> None:
    monkeypatch.setattr(dp, "publisher_key", lambda: pytest.fail("key read for nothing"))
    record = world([])
    assert record["status"] == "none_published" and FakeLsp.calls == []
    line = dp.describe(record)
    assert "none published yet" in line and "baseline" in line and "WARN" not in line


def test_operator_rollback_stands_until_a_newer_release(world) -> None:
    world(["defense-v0.1.0"])
    FakeLsp.active = "pack_older"
    assert world(["defense-v0.1.0"])["status"] == "held"
    assert FakeLsp.active == "pack_older"
    assert world(["defense-v0.1.0", "defense-v0.2.0"])["status"] == "active"


def test_a_wiped_state_root_is_provisioned_again(world) -> None:
    world(["defense-v0.1.0"])
    FakeLsp.active, FakeLsp.packs = "", set()
    assert world(["defense-v0.1.0"])["status"] == "active"
    assert FakeLsp.active == "pack_defense-v0.1.0"


@pytest.mark.parametrize("step", ["install-pack", "activate-pack"])
def test_a_refused_pack_keeps_the_old_one_and_is_retried(world, step: str) -> None:
    world(["defense-v0.1.0"])
    FakeLsp.refuse = step
    record = world(["defense-v0.2.0"])
    assert record["status"] == "unavailable"
    assert FakeLsp.active == "pack_defense-v0.1.0"
    assert "bad signature" in dp.describe(record)
    FakeLsp.refuse = ""
    assert world(["defense-v0.2.0"])["pack_id"] == "pack_defense-v0.2.0"


def test_if_stale_skips_a_fresh_result(world, loaded) -> None:
    first = world([])
    assert world(["defense-v0.1.0"], if_stale=True) == first
    moved = {**first, "state_root": "/elsewhere"}
    assert dp.stale(moved, {dp.STATE_ROOT_ENV: first["state_root"]})
    assert not dp.stale(moved, {})
    dp._write_json(loaded.install_root / dp.RECORD, {**first, "checked_at": 0})
    assert world(["defense-v0.1.0"], if_stale=True)["status"] == "active"


def test_a_failed_attempt_is_retried_soon_not_cached_for_hours(world, loaded) -> None:
    # Hosted Setup runs before the session's Infisical identity exists: the
    # key is unbound then and bound a few minutes later.
    FakeLsp.refuse = "install-pack"
    failed = world(["defense-v0.1.0"])
    assert failed["status"] == "unavailable"
    FakeLsp.refuse = ""
    now = failed["checked_at"]
    assert not dp.stale({**failed, "checked_at": now - dp.RETRY_UNAVAILABLE_AFTER + 30})
    assert dp.stale({**failed, "checked_at": now - dp.RETRY_UNAVAILABLE_AFTER - 1})
    # A healthy result keeps the long interval.
    assert not dp.stale({**failed, "status": "active", "checked_at": now - 3600})
    assert world(["defense-v0.1.0"], if_stale=True) == failed
    dp._write_json(
        loaded.install_root / dp.RECORD,
        {**failed, "checked_at": now - dp.RETRY_UNAVAILABLE_AFTER - 1},
    )
    assert world(["defense-v0.1.0"], if_stale=True)["status"] == "active"


@pytest.mark.parametrize(("status", "forced"), [("unavailable", [True]), ("none_published", [])])
def test_session_start_retries_a_failed_attempt_whatever_its_age(
    loaded, monkeypatch, capsys, status: str, forced: list[bool]
) -> None:
    record = {"status": status, "reason": "KEY not bound", "checked_at": int(dp.time.time())}
    dp._write_json(loaded.install_root / dp.RECORD, record)
    started: list[bool] = []
    monkeypatch.delenv(dp.STATE_ROOT_ENV, raising=False)
    monkeypatch.delenv("L9_CI_PARITY", raising=False)
    monkeypatch.setattr(dp.manifest, "load", lambda: loaded)
    monkeypatch.setattr(dp, "start", lambda _loaded, *, force=False: started.append(force))
    monkeypatch.setattr(dp, "start_delivery", lambda _loaded: None)
    assert dp.main(["start"]) == 0
    assert started == forced
    assert ("retrying in the background" in capsys.readouterr().out) is bool(forced)


def test_a_forced_refresh_does_not_ask_whether_the_result_is_stale(loaded, monkeypatch) -> None:
    seen: list[tuple[str, ...]] = []
    monkeypatch.setattr(dp, "_detach", lambda _loaded, _log, *args: seen.append(args))
    dp.start(loaded)
    dp.start(loaded, force=True)
    assert seen == [("ensure", "--if-stale"), ("ensure",)]


def test_the_key_in_the_release_manifest_is_never_the_trusted_key(world) -> None:
    assert world(["defense-v0.1.0"])["status"] == "active"
    assert FakeLsp.calls.count("trust") == 1  # FakeLsp.trust saw the committed PEM
    assert (
        "public_key"
        not in (dp.HERE / "defense_pack.py")
        .read_text()
        .split("def _provision")[1]
        .split("def _reconcile_telemetry")[0]
    )


def test_archive_name_cannot_leave_the_download_directory(world, monkeypatch) -> None:
    def download(tag: str, asset: str, dest: Path) -> None:
        document = {"archive_name": "../evil.tar.gz", "pack_id": "p", "channel": "stable"}
        dest.write_text(json.dumps(document))

    monkeypatch.setattr(dp, "download", download)
    record = world(["defense-v0.1.0"])
    assert record["status"] == "unavailable" and "archive name" in record["reason"]
    assert FakeLsp.calls == []


def test_missing_lsp_is_reported_not_raised(loaded) -> None:
    loaded.state_path.write_text("{}")
    assert dp.ensure(loaded=loaded, env={})["status"] == "unavailable"


def test_the_committed_key_is_one_public_key_and_needs_no_vault(monkeypatch) -> None:
    """A public key needs review, not secrecy: a refused vault login must not cost the pack."""
    monkeypatch.setitem(sys.modules, "capability_bind", None)  # importing it now raises
    head, body, tail = dp.publisher_key().strip().split("\n")
    assert (head, tail) == ("-----BEGIN PUBLIC KEY-----", "-----END PUBLIC KEY-----")
    der = base64.b64decode(body, validate=True)
    # SubjectPublicKeyInfo of an Ed25519 key: this prefix, then its 32 bytes.
    assert der[:12] == bytes.fromhex("302a300506032b6570032100") and len(der) == 44


def test_a_missing_key_file_is_a_fault_that_names_it(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(dp, "PUBLISHER_KEY", tmp_path / "gone.pem")
    with pytest.raises(dp.PackUnavailable, match="gone.pem is unreadable"):
        dp.publisher_key()


def test_trust_replaces_this_publisher_and_keeps_other_issuers(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(
        dp.Lsp, "_helper", lambda self, what, stdin=None: {"key_id": "new", "public_key": "k"}
    )
    lsp = dp.Lsp(tmp_path / "client", {dp.STATE_ROOT_ENV: str(tmp_path / "state")})
    path = tmp_path / "state" / "trust" / "trusted-keys.json"
    path.parent.mkdir(parents=True)
    keys = [{"key_id": "old", "issuer": dp.ISSUER}, {"key_id": "other", "issuer": "someone"}]
    path.write_text(json.dumps({"keys": keys}))
    lsp.trust(PEM)
    assert [k["key_id"] for k in json.loads(path.read_text())["keys"]] == ["other", "new"]
    path.write_text("not json")
    with pytest.raises(dp.PackUnavailable):
        lsp.trust(PEM)
    assert path.read_text() == "not json"  # an unreadable registry is never overwritten


def test_lane_passes_the_state_root_and_refreshes_only_when_stale(
    loaded, tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.delenv(dp.STATE_ROOT_ENV, raising=False)
    seen: list[dict[str, str]] = []
    started: list[int] = []

    def fake_run(argv: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        seen.append(kwargs["env"])
        return subprocess.CompletedProcess(argv, 0, '{"files": []}', "")

    monkeypatch.setattr(run.subprocess, "run", fake_run)
    monkeypatch.setattr(dp, "start", lambda _loaded: started.append(1))
    ctx = run.Context(loaded=loaded, scan_dir=tmp_path, slug="o/r", changed=["a.py"], ranges={})
    lane = loaded.lanes["l9-debt-lsp"]
    run._lane_l9_debt_lsp(ctx, lane, tmp_path / "client", ["a.py"])
    assert dp.STATE_ROOT_ENV not in seen[-1] and started == [1]
    dp._write_json(
        loaded.install_root / dp.RECORD, {"state_root": "/s", "checked_at": int(dp.time.time())}
    )
    run._lane_l9_debt_lsp(ctx, lane, tmp_path / "client", ["a.py"])
    assert seen[-1][dp.STATE_ROOT_ENV] == "/s" and started == [1]


def test_plugin_env_carries_only_the_state_root(tmp_path: Path) -> None:
    spec = lsp_plugin.load_spec()
    (name,) = spec["plugins"]
    env = {dp.STATE_ROOT_ENV: "/s"}
    files = lsp_plugin.render_files(spec, {name: tmp_path / "server"}, {name: "1"}, env)
    server = json.loads(files[f"plugins/{name}/.lsp.json"])[spec["plugins"][name]["server"]]
    assert server["env"] == env


def test_session_start_runs_the_step_fail_open() -> None:
    hooks = REPO_ROOT / "environment" / "agents" / "adapters" / "claude-code" / "hooks"
    (line,) = [
        text
        for text in (hooks / "session_deps_cloud.sh").read_text().splitlines()
        if "defense_pack.py" in text
    ]
    assert line.rstrip().endswith("start 2>/dev/null || true")
