"""Acceptance probes for snapshot publication, staleness, export parity, the server
and secret hygiene (ACCEPTANCE.md: stale cache, brief parity, secrets, dashboard
outage, refresh, atomic publication, history)."""

from __future__ import annotations

import json
import re
import threading
import urllib.error
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from ops.command_center import collect, export_brief, server
from ops.command_center import snapshot as store
from ops.command_center.github_source import Response

REPO = Path(__file__).resolve().parents[3]
NOW = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)
TOKEN_PATTERNS = re.compile(
    r"(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|Bearer\s+[A-Za-z0-9._-]{20,})"
)


def fake_github(fail: bool = False) -> Any:
    run = {
        "id": 1,
        "run_attempt": 1,
        "name": "CI",
        "path": ".github/workflows/ci.yml",
        "event": "push",
        "status": "completed",
        "conclusion": "success",
        "head_sha": "a" * 40,
        "created_at": "2026-12-15T12:00:00Z",
        "run_started_at": "2026-12-15T12:00:00Z",
        "updated_at": "2026-12-15T12:05:00Z",
        "html_url": "https://github.com/o/r/actions/runs/1",
        "pull_requests": [],
    }
    routes = {
        "rate_limit": {"resources": {"core": {"limit": 5000, "remaining": 4999, "reset": 1}}},
        "repos/o/r": {
            "default_branch": "main",
            "full_name": "o/r",
            "html_url": "https://github.com/o/r",
        },
        "repos/o/r/pulls": [],
        "repos/o/r/commits": [],
        "repos/o/r/releases": [],
        "repos/o/r/actions/runs": {"workflow_runs": [run], "total_count": 1},
        "repos/o/r/actions/runs/1/attempts/1/jobs": {"jobs": []},
    }

    def fetch(path: str, headers: dict[str, str]) -> Response:
        if fail:
            raise RuntimeError("network down")
        base = path.split("?")[0].replace("repos/Quantum-L9/r", "repos/o/r")
        if base in routes:
            return Response(200, routes[base], {"x-accepted-github-permissions": "contents=read"})
        return Response(403, {"message": "Resource not accessible by integration"}, {})

    return fetch


def refresh(root: Path, now: datetime = NOW, fail: bool = False) -> dict[str, Any]:
    return collect.refresh(
        "today",
        repos=["o/r"],
        job_budget=5,
        fetch=fake_github(fail),
        now=now,
        root=root,
        log=lambda _line: None,
    )


def test_publish_validates_and_advances_pointer(tmp_path: Path) -> None:
    snap = refresh(tmp_path)
    loaded = store.load_current("today", tmp_path)
    assert loaded is not None and loaded["digest"] == snap["digest"]
    assert store.compute_digest(loaded) == snap["digest"]
    assert set(loaded["views"]) == {
        "executive",
        "ci",
        "agents",
        "strategy",
        "infrastructure",
        "semantics",
    }


def test_failed_refresh_retains_last_good_stale(tmp_path: Path) -> None:
    good = refresh(tmp_path)
    with pytest.raises(RuntimeError):
        refresh(tmp_path, now=NOW + timedelta(hours=1), fail=True)
    kept = store.load_current("today", tmp_path)
    assert kept is not None and kept["digest"] == good["digest"]
    fresh = store.freshness(kept, tmp_path, now=NOW + timedelta(hours=1))
    assert fresh["stale"] is True
    assert any("refresh failed" in reason for reason in fresh["reasons"])
    old = store.freshness(kept, tmp_path, now=NOW + timedelta(days=3))
    assert any("h old" in reason for reason in old["reasons"])
    status = json.loads((tmp_path / "refresh-status.json").read_text(encoding="utf-8"))
    assert status["today"]["outcome"] == "failed"


def test_corrupt_or_incomplete_write_never_replaces_valid_evidence(tmp_path: Path) -> None:
    good = refresh(tmp_path)
    bad = dict(good)
    bad["views"] = {
        **good["views"],
        "ci": [
            dict(
                good["views"]["ci"][0],
                state="available",
                coverage={"scope_declared": 2, "scope_observed": 1, "complete": False},
            )
        ],
    }
    bad = store.seal(bad)
    with pytest.raises(store.SnapshotError):
        store.publish(bad, tmp_path)
    tampered = dict(good, generated_at="2026-12-16T13:00:00Z")
    tampered["fleet"] = {**good["fleet"], "in_scope": ["o/other"]}  # digest no longer matches
    with pytest.raises(store.SnapshotError):
        store.publish(tampered, tmp_path)
    assert store.load_current("today", tmp_path)["digest"] == good["digest"]
    # A truncated snapshot file on disk is refused, not served.
    pointer = json.loads((tmp_path / "current-today.json").read_text(encoding="utf-8"))
    target = tmp_path / pointer["snapshot"]
    target.write_text(target.read_text(encoding="utf-8")[:200], encoding="utf-8")
    assert store.load_current("today", tmp_path) is None
    assert not list(tmp_path.glob("**/.*.tmp"))


def test_history_retained_for_comparison_and_pruned(tmp_path: Path) -> None:
    refresh(tmp_path, now=NOW - timedelta(days=8))
    refresh(tmp_path, now=NOW - timedelta(days=1, hours=1))
    latest = refresh(tmp_path, now=NOW)
    assert len(store.history("today", tmp_path)) == 3
    assert latest["comparison"]["previous_day"]["state"] == "available"
    assert latest["comparison"]["previous_week"]["state"] == "available"
    assert "ci.attempts.total" in latest["comparison"]["previous_day"]["metrics"]
    removed = store.prune(tmp_path, NOW, keep_days=5)
    assert len(removed) == 1 and len(store.history("today", tmp_path)) == 2


def test_fleet_registry_failure_carries_stale_scope(tmp_path: Path) -> None:
    def reader_ok(owner: str, path: str) -> Any:
        class File:
            sha = "f" * 40
            transport = "rest"
            text = (
                "repositories:\n"
                "- coordinate: {provider: github, organization: Quantum-L9, repository: r}\n"
                "  lifecycle: current\n"
            )

        return File()

    def reader_down(owner: str, path: str) -> Any:
        raise OSError("gateway 403")

    kwargs: dict[str, Any] = {
        "job_budget": 0,
        "fetch": fake_github(),
        "root": tmp_path,
        "log": lambda _l: None,
    }
    collect.refresh("today", fleet_reader=reader_ok, now=NOW, **kwargs)
    from ops.command_center import fleet

    original = fleet.OWNER
    snap = collect.refresh(
        "today", fleet_reader=reader_down, now=NOW + timedelta(hours=1), **kwargs
    )
    assert original == fleet.OWNER
    assert snap["fleet"]["state"] == "stale"
    assert "registry unreadable" in snap["fleet"]["reason"]
    tile = next(o for o in snap["views"]["executive"] if o["metric_id"] == "exec.repositories")
    assert tile["state"] == "stale"


def test_export_digest_equals_ui_digest(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    snap = refresh(tmp_path)
    monkeypatch.setenv("L9_COMMAND_CENTER_STATE", str(tmp_path))
    loaded = export_brief.load("today")
    assert loaded is not None
    exported = export_brief.export_json(*loaded)
    status, api = server.api_payload("today")
    assert status == 200
    assert exported["digest"] == api["snapshot"]["digest"] == snap["digest"]
    markdown = export_brief.export_markdown(*loaded)
    assert snap["digest"] in markdown
    assert "UNKNOWN" in markdown  # unavailable values render as Unknown, never 0


def test_no_token_in_outputs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GH_TOKEN", "ghp_" + "x" * 36)
    snap = refresh(tmp_path)
    monkeypatch.setenv("L9_COMMAND_CENTER_STATE", str(tmp_path))
    loaded = export_brief.load("today")
    assert loaded is not None
    texts = [p.read_text(encoding="utf-8") for p in tmp_path.rglob("*.json")]
    texts += [json.dumps(export_brief.export_json(*loaded)), export_brief.export_markdown(*loaded)]
    texts += [
        p.read_text(encoding="utf-8") for p in (REPO / "ops" / "command_center" / "web").iterdir()
    ]
    for text in texts:
        assert not TOKEN_PATTERNS.search(text)
        assert "x" * 36 not in text
    assert snap["digest"].startswith("sha256:")


def test_no_ci_dependency() -> None:
    workflows = REPO / ".github" / "workflows"
    for path in workflows.glob("*.y*ml"):
        text = path.read_text(encoding="utf-8")
        assert "command_center" not in text and "cc-refresh" not in text, path.name


def _serve() -> tuple[Any, str]:
    httpd = server.make_server(0)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, f"http://127.0.0.1:{httpd.server_address[1]}"


def test_server_get_only_localhost_and_unknown_without_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("L9_COMMAND_CENTER_STATE", str(tmp_path))
    httpd, base = _serve()
    try:
        assert httpd.server_address[0] == "127.0.0.1"
        with pytest.raises(urllib.error.HTTPError) as missing:
            urllib.request.urlopen(f"{base}/api/snapshot?window=today")  # noqa: S310
        assert missing.value.code == 404
        assert json.loads(missing.value.read())["state"] == "unavailable"
        request = urllib.request.Request(f"{base}/api/snapshot", data=b"{}", method="POST")
        with pytest.raises(urllib.error.HTTPError) as refused:
            urllib.request.urlopen(request)  # noqa: S310
        assert refused.value.code == 405
        with urllib.request.urlopen(f"{base}/") as page:  # noqa: S310
            assert "default-src 'none'" in page.headers["Content-Security-Policy"]
            body = page.read().decode("utf-8")
        for view in (
            "Executive",
            "CI Intelligence",
            "Agents",
            "Strategy",
            "Infrastructure",
            "Semantics",
        ):
            assert view in body
        refresh(tmp_path)
        with urllib.request.urlopen(f"{base}/api/snapshot?window=today") as api:  # noqa: S310
            assert json.loads(api.read())["snapshot"]["schema"] == store.SCHEMA_ID
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_server_refuses_foreign_host_header(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """DNS rebinding: a request naming a foreign Host is refused before any route."""
    monkeypatch.setenv("L9_COMMAND_CENTER_STATE", str(tmp_path))
    httpd, base = _serve()
    port = httpd.server_address[1]
    try:
        for path in ("/api/windows", "/api/snapshot?window=today", "/"):
            for host in (f"evil.example:{port}", "evil.example", f"127.0.0.1.evil.example:{port}"):
                request = urllib.request.Request(f"{base}{path}", headers={"Host": host})
                with pytest.raises(urllib.error.HTTPError) as refused:
                    urllib.request.urlopen(request)  # noqa: S310
                assert refused.value.code == 421, (path, host)
        request = urllib.request.Request(
            f"{base}/api/windows", data=b"{}", method="POST", headers={"Host": "evil.example"}
        )
        with pytest.raises(urllib.error.HTTPError) as refused_post:
            urllib.request.urlopen(request)  # noqa: S310
        assert refused_post.value.code == 421
        for host in (f"127.0.0.1:{port}", f"localhost:{port}", f"LOCALHOST:{port}"):
            request = urllib.request.Request(f"{base}/api/windows", headers={"Host": host})
            with urllib.request.urlopen(request) as ok:  # noqa: S310
                assert ok.status == 200
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_web_renders_text_only() -> None:
    app = (REPO / "ops" / "command_center" / "web" / "app.js").read_text(encoding="utf-8")
    assert "innerHTML" not in app and "insertAdjacentHTML" not in app and "eval(" not in app
    html = (REPO / "ops" / "command_center" / "web" / "index.html").read_text(encoding="utf-8")
    assert "http://" not in html.replace("http://www.w3.org", "") and "cdn" not in html.lower()


def test_transport_down_keeps_last_good_instead_of_publishing_unknowns(tmp_path: Path) -> None:
    good = refresh(tmp_path)

    def gh_missing(path: str, headers: dict[str, str]) -> Response:
        return Response(0, None, {"x-l9-transport-error": "FileNotFoundError"})

    with pytest.raises(collect.RefreshFailed):
        collect.refresh(
            "today",
            repos=["o/r"],
            job_budget=0,
            fetch=gh_missing,
            now=NOW + timedelta(hours=2),
            root=tmp_path,
            log=lambda _line: None,
        )
    kept = store.load_current("today", tmp_path)
    assert kept is not None and kept["digest"] == good["digest"]
    assert store.freshness(kept, tmp_path, now=NOW + timedelta(hours=2))["stale"] is True


# --- Audit CC-04..CC-06 regressions (PR #2160 review, head 0d7913d4) -------------------


def test_cc04_generated_at_tamper_is_detected(tmp_path: Path) -> None:
    good = refresh(tmp_path)
    pointer_path = tmp_path / "current-today.json"
    pointer = json.loads(pointer_path.read_text(encoding="utf-8"))
    target = tmp_path / pointer["snapshot"]
    forged = dict(good, generated_at="2099-01-01T00:00:00Z")  # would look fresh forever
    assert store.compute_digest(forged) == good["digest"]  # content identity unchanged...
    with pytest.raises(store.SnapshotError, match="integrity"):
        store.validate(forged)  # ...but the envelope no longer verifies
    target.write_text(json.dumps(forged), encoding="utf-8")
    assert store.load_current("today", tmp_path) is None
    # A pointer that disagrees with the snapshot it names is refused too.
    target.write_text(json.dumps(good), encoding="utf-8")
    pointer_path.write_text(
        json.dumps({**pointer, "generated_at": "2099-01-01T00:00:00Z"}), encoding="utf-8"
    )
    assert store.load_current("today", tmp_path) is None


def test_cc05_comparison_refuses_unequal_populations(tmp_path: Path) -> None:
    def fetch_with(readable: set[str]) -> Any:
        base = fake_github()

        def fetch(path: str, headers: dict[str, str]) -> Response:
            repo = "/".join(path.split("?")[0].split("/")[1:3]) if path.startswith("repos/") else ""
            if repo and repo not in readable:
                return Response(403, {"message": "Resource not accessible by integration"}, {})
            return base(path.replace("repos/o/s", "repos/o/r"), headers)

        return fetch

    def run_at(now: datetime, readable: set[str]) -> dict[str, Any]:
        return collect.refresh(
            "today",
            repos=["o/r", "o/s"],
            job_budget=0,
            fetch=fetch_with(readable),
            now=now,
            root=tmp_path,
            log=lambda _line: None,
        )

    run_at(NOW - timedelta(days=1, hours=1), {"o/r"})
    same = run_at(NOW, {"o/r"})
    day = same["comparison"]["previous_day"]
    assert day["population"]["same"] is True
    assert day["metrics"]["ci.attempts.total"]["comparable"] is True
    grown = run_at(NOW + timedelta(days=1, hours=2), {"o/r", "o/s"})
    day = grown["comparison"]["previous_day"]
    assert day["population"]["same"] is False and day["population"]["only_now"] == ["o/s"]
    metric = day["metrics"]["ci.attempts.total"]
    assert metric["comparable"] is False
    assert "observed repository population differs" in metric["reasons"]
    assert metric["earlier"]["coverage"]["scope_observed"] == 1


def test_cc06_window_switch_drops_superseded_responses() -> None:
    app = (REPO / "ops" / "command_center" / "web" / "app.js").read_text(encoding="utf-8")
    body = app[app.index("async function load()") : app.index("function selectView")]
    assert "inflight.abort()" in body and "signal: controller.signal" in body
    assert "controller !== inflight || requested !== current.window" in body
    assert body.index("requested !== current.window") < body.index("current.payload = payload")


def test_window_and_pointer_cannot_escape_the_store(tmp_path: Path) -> None:
    """CodeQL py/path-injection on #2160: no caller string reaches a file path."""
    refresh(tmp_path)
    outside = tmp_path.parent / f"{tmp_path.name}-outside.json"
    for hostile in ("../x", "today/../../etc", "current-today", "", "TODAY"):
        assert store.load_current(hostile, tmp_path) is None
        assert store.history(hostile, tmp_path) == []
    pointer_path = tmp_path / "current-today.json"
    pointer = json.loads(pointer_path.read_text(encoding="utf-8"))
    good = json.loads((tmp_path / pointer["snapshot"]).read_text(encoding="utf-8"))
    outside.write_text(json.dumps(good), encoding="utf-8")
    pointer_path.write_text(
        json.dumps({**pointer, "snapshot": f"../{outside.name}"}), encoding="utf-8"
    )
    assert store.load_current("today", tmp_path) is None


def _get(base: str, path: str, headers: dict[str, str] | None = None) -> int:
    request = urllib.request.Request(base + path, headers=headers or {})
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status
    except urllib.error.HTTPError as exc:
        return exc.code


def test_non_loopback_bind_requires_token() -> None:
    with pytest.raises(ValueError, match="requires an auth token"):
        server.make_server(0, host="0.0.0.0")


def test_hosted_dashboard_requires_token_for_every_route() -> None:
    import base64

    token = "t" * 40
    httpd = server.make_server(0, token=token, public_hosts=("cc.example.test",))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    try:
        for path in ("/", "/app.js", "/api/windows", "/api/snapshot?window=1h"):
            assert _get(base, path) == 401
            assert _get(base, path, {"Authorization": "Bearer wrong"}) == 401
        assert _get(base, "/api/windows", {"Authorization": f"Bearer {token}"}) == 200
        basic = base64.b64encode(f"operator:{token}".encode()).decode()
        assert _get(base, "/api/windows", {"Authorization": f"Basic {basic}"}) == 200
        public = {"Host": "cc.example.test", "Authorization": f"Bearer {token}"}
        assert _get(base, "/api/windows", public) == 200
        foreign = {"Host": "evil.example.test", "Authorization": f"Bearer {token}"}
        assert _get(base, "/api/windows", foreign) == 421
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_dashboard_reloads_and_renders_comparisons_without_collecting() -> None:
    app = (REPO / "ops" / "command_center" / "web" / "app.js").read_text(encoding="utf-8")
    assert "setInterval" in app and "comparisonLines" in app
    assert "/api/snapshot" in app and "cc-refresh" not in app
