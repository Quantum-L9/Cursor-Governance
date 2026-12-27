"""The hosted Command Center client: one host, one header, and no invented health."""

from __future__ import annotations

import io
import json
import subprocess
import urllib.error
import urllib.request
from email.message import Message
from pathlib import Path
from typing import Any

import pytest

from ops import command_center_client as client

TOKEN = "t" * 24


class Service:
    """Stands in for ``safe_https.exchange`` and records what was sent."""

    def __init__(self, status: int, body: bytes) -> None:
        self.status, self.body = status, body
        self.requests: list[urllib.request.Request] = []
        self.options: dict[str, Any] = {}

    def __call__(self, request: urllib.request.Request, **options: Any) -> Any:
        self.requests.append(request)
        self.options = options
        if self.status == 0:
            raise urllib.error.URLError("no route to host")
        if self.status >= 400:
            raise urllib.error.HTTPError(
                request.full_url, self.status, "", Message(), io.BytesIO(self.body)
            )
        from safe_https import HttpsResponse

        return HttpsResponse(self.status, Message(), self.body)


@pytest.fixture
def serve(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    token = tmp_path / "token"
    token.write_text(TOKEN + "\n", encoding="utf-8")
    monkeypatch.setenv(client.TOKEN_FILE_ENV, str(token))

    def install(status: int, body: Any) -> Service:
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        service = Service(status, raw)
        monkeypatch.setattr(client, "exchange", service)
        return service

    return install


def test_the_token_goes_in_one_header_to_one_host(serve: Any) -> None:
    service = serve(200, {"available": True, "digest": "sha256:x"})
    assert client.read({"view": "ci", "include_detail": False})["digest"] == "sha256:x"
    request = service.requests[0]
    assert request.full_url == (
        "https://command-center.quantumaipartners.com/api/v1/read?view=ci&include_detail=false"
    )
    assert request.get_method() == "GET"
    assert request.get_header("Authorization") == f"Bearer {TOKEN}"
    assert TOKEN not in request.full_url
    assert service.options["allowed_https_hosts"] == frozenset({client.HOST})
    assert service.options["timeout"] == client.TIMEOUT_SECONDS


@pytest.mark.parametrize(
    ("status", "body"),
    [(0, b""), (401, b"{}"), (302, b""), (502, b"<html>"), (200, b"<html>"), (200, b"[]")],
)
def test_a_service_that_cannot_be_read_is_unknown_not_healthy(
    serve: Any, status: int, body: bytes
) -> None:
    serve(status, body)
    for result in (client.status({}), client.read({"view": "ci"})):
        assert result["available"] is False
        assert "unknown, not healthy" in result["reason"]
        assert TOKEN not in json.dumps(result)


def test_a_missing_token_is_reported_and_nothing_is_sent(
    serve: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    service = serve(200, {"available": True})
    monkeypatch.setenv(client.TOKEN_FILE_ENV, str(tmp_path / "absent"))
    assert client.status({})["available"] is False
    monkeypatch.delenv(client.TOKEN_FILE_ENV)
    import capability_bind

    monkeypatch.setattr(capability_bind, "bind", lambda _name: None)
    assert "is not bound" in client.status({})["reason"]
    assert service.requests == []


def test_refused_arguments_keep_the_service_message(serve: Any) -> None:
    serve(400, {"error": "no observation x in view ci"})
    with pytest.raises(client.RequestRefused, match="no observation x in view ci"):
        client.read({"view": "ci", "metric": "x"})


def test_export_returns_the_hand_off_or_says_there_is_none(serve: Any) -> None:
    serve(200, b"# L9 Command Center export\n")
    assert client.export("today", "md").startswith("# L9 Command Center export")
    serve(404, {"state": "unavailable", "reason": "no valid snapshot published"})
    with pytest.raises(client.Unavailable, match="no valid snapshot"):
        client.export("7d", "md")


def test_the_command_line_exits_non_zero_when_evidence_is_unavailable(
    serve: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    serve(200, {"available": True, "digest": "sha256:x"})
    assert client.main(["status"]) == 0
    assert json.loads(capsys.readouterr().out)["digest"] == "sha256:x"
    serve(502, b"")
    assert client.main(["read", "--view", "ci"]) == 1
    assert client.main(["export"]) == 1
    output = capsys.readouterr()
    assert TOKEN not in output.out + output.err


@pytest.mark.parametrize("view", ["actions", "work", "health", "a-view-added-later"])
def test_the_service_decides_which_views_and_windows_exist(
    serve: Any, view: str, capsys: pytest.CaptureFixture[str]
) -> None:
    service = serve(200, {"available": True, "digest": "sha256:x"})
    assert client.main(["read", "--view", view, "--metric", "infra.traces"]) == 0
    assert json.loads(capsys.readouterr().out)["digest"] == "sha256:x"
    # No window is sent, so the answer is the service's live one.
    assert service.requests[0].full_url.endswith(f"/api/v1/read?view={view}&metric=infra.traces")
    client.main(["status"])
    assert "window" not in service.requests[1].full_url


def test_make_passes_a_window_only_when_the_caller_names_one() -> None:
    root = Path(client.__file__).resolve().parents[1]

    def command(*words: str) -> str:
        done = subprocess.run(
            ["make", "-n", "-C", str(root), *words], capture_output=True, text=True, check=True
        )
        return done.stdout

    assert "--window" not in command("cc-read", "VIEW=health") + command("cc-status")
    assert '--window "7d"' in command("cc-read", "VIEW=executive", "WINDOW=7d")
    assert '--window "today"' in command("cc-export")
