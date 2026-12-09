"""VAULT-ACCESS (FACTORY-RELIABILITY-01): list, for-host, bound HTTP, refusal evidence.

Every test that touches a value uses a CANARY and asserts it never reaches
stdout, stderr, argv, the environment or a file.
"""

from __future__ import annotations

import io
import os
import subprocess
import sys
import urllib.error
from email.message import Message
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
SECRETS_DIR = REPO_ROOT / "ops" / "secrets"
if str(SECRETS_DIR) not in sys.path:
    sys.path.insert(0, str(SECRETS_DIR))

import capability_bind as cb  # noqa: E402
import provider_error  # noqa: E402
import vault_http  # noqa: E402

#: Not shaped like any real provider token, so secret scanners stay quiet; long
#: enough that the opaque-run redaction would also catch it.
CANARY = "CANARY-VALUE-MUST-NEVER-APPEAR-0123456789"

#: Assembled at run time so the literal is not a scanner hit.
JWT_SHAPED = ".".join(["eyJ" + "hdHlwIjoiZXhhbXBsZSJ9", "eyJ" + "zdWIiOiJ0ZXN0In0", "c2ln"])

IDENTITY_ENV = {
    "L9_INFISICAL_CLIENT_ID": "client-id-not-secret",
    "L9_INFISICAL_CLIENT_SECRET": "CANARY_BOOTSTRAP_SECRET_VALUE",
}


@pytest.fixture(autouse=True)
def _clear_bind_cache() -> None:
    cb.reset_cache()
    yield
    cb.reset_cache()


def _run(*args: str, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if not k.startswith("L9_INFISICAL_")}
    env.update(extra_env or {})
    return subprocess.run(  # noqa: S603
        [sys.executable, *args],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
        timeout=60,
        env=env,
    )


# ---------------------------------------------------------------------------
# C — capability_bind.py --list / --for-host
# ---------------------------------------------------------------------------


def test_list_prints_authorized_names_and_never_a_value() -> None:
    result = _run(
        str(SECRETS_DIR / "capability_bind.py"),
        "--list",
        extra_env={"GITHUB_TOKEN": CANARY, "SEMGREP_APP_TOKEN": CANARY},
    )
    assert result.returncode == 0, result.stderr
    assert CANARY not in result.stdout + result.stderr
    names = result.stdout.split()
    assert "GITHUB_TOKEN" in names
    assert "SEMGREP_APP_TOKEN" in names
    assert names == sorted(names)
    for refused in cb.REFUSED_NAMES:
        assert refused not in names, f"{refused} must never be listed as bindable"


def test_for_host_names_the_registered_credential_and_never_its_value() -> None:
    result = _run(
        str(SECRETS_DIR / "capability_bind.py"),
        "--for-host",
        "api.github.com",
        extra_env={"GITHUB_TOKEN": CANARY},
    )
    assert CANARY not in result.stdout + result.stderr
    assert result.returncode == 0, result.stdout + result.stderr
    assert "api.github.com GITHUB_TOKEN: bound source=env" in result.stdout


def test_for_host_unknown_host_is_refused_without_echoing_the_argument() -> None:
    result = _run(str(SECRETS_DIR / "capability_bind.py"), "--for-host", "evil.example.invalid")
    assert result.returncode == 2
    assert "evil.example.invalid" not in result.stdout + result.stderr
    assert "<host-not-registered>" in result.stdout


def test_hosts_for_name_mapping_covers_every_registry() -> None:
    hosts = cb.names_for_host("api.github.com")
    assert "GITHUB_TOKEN" in hosts
    assert "CONTEXT7_API_KEY" in cb.names_for_host("mcp.context7.com")
    assert "SONAR_TOKEN" in cb.names_for_host("sonarcloud.io")
    assert cb.names_for_host("evil.example.invalid") == ()
    # case-insensitive, no scheme accepted as a host
    assert cb.names_for_host("API.GITHUB.COM") == cb.names_for_host("api.github.com")
    assert cb.names_for_host("https://api.github.com") == ()


# ---------------------------------------------------------------------------
# Refusal evidence — the provider's redacted error body is kept
# ---------------------------------------------------------------------------


def test_redaction_keeps_the_message_and_drops_secret_material() -> None:
    body = (
        '{"message":"Token expired","reqId":"r-1",'
        f'"echo":"{CANARY}","auth":"Bearer abc.def.ghi",'
        f'"jwt":"{JWT_SHAPED}"}}'
    )
    shown = provider_error.redact(body, secrets=(CANARY,))
    assert "Token expired" in shown
    assert "reqId" in shown
    assert CANARY not in shown
    assert "abc.def.ghi" not in shown
    assert JWT_SHAPED.split(".")[0] not in shown
    assert len(provider_error.redact("x" * 5000)) <= provider_error.MAX_CHARS
    assert provider_error.redact("") == ""
    assert "\x1b" not in provider_error.redact("a\x1b[31mb\nc")


def test_a_refused_login_keeps_the_redacted_provider_body(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import infisical_http

    for name, value in IDENTITY_ENV.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("SONAR_TOKEN", raising=False)

    def fake_req(host, method, path, token=None, body=None, retries=6):
        return 401, {
            "error": '{"message":"Invalid credentials for identity",'
            '"echo":"CANARY_BOOTSTRAP_SECRET_VALUE"}'
        }

    monkeypatch.setattr(infisical_http, "infisical_req", fake_req)
    status = cb.bind_status("SONAR_TOKEN")
    assert status["bound"] is False
    assert status["source"] == "unbound"
    assert "Invalid credentials for identity" in status["detail"]
    assert "401" in status["detail"]
    assert "CANARY_BOOTSTRAP_SECRET_VALUE" not in status["detail"]
    refusal = infisical_http.last_login_refusal()
    assert refusal is not None and refusal["status"] == 401
    assert "CANARY_BOOTSTRAP_SECRET_VALUE" not in refusal["error"]


def test_a_refused_secret_fetch_keeps_the_redacted_provider_body(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import infisical_http

    for name, value in IDENTITY_ENV.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("SONAR_TOKEN", raising=False)

    def fake_req(host, method, path, token=None, body=None, retries=6):
        if path == "/api/v1/auth/universal-auth/login":
            return 200, {"accessToken": "ua-token-CANARY"}
        return 403, {"error": '{"message":"Identity lacks permission on /","reqId":"r-9"}'}

    monkeypatch.setattr(infisical_http, "infisical_req", fake_req)
    status = cb.bind_status("SONAR_TOKEN")
    assert status["bound"] is False
    assert "403" in status["detail"]
    assert "Identity lacks permission" in status["detail"]
    assert "ua-token-CANARY" not in status["detail"]


def test_check_cli_refuses_a_name_outside_the_inventory_without_detail() -> None:
    """A name outside the inventory is refused with no provider call and no detail."""
    result = _run(str(SECRETS_DIR / "capability_bind.py"), "--check", "NOT_A_REAL_NAME_XYZ")
    assert result.returncode == 1
    assert "<not-in-inventory>: unbound source=unbound" in result.stdout


def test_session_start_identity_carries_the_provider_refusal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import infisical_http
    import session_start_secrets as sss

    def fake_req(host, method, path, token=None, body=None, retries=6):
        return 401, {"error": '{"message":"Invalid client secret"}'}

    monkeypatch.setattr(infisical_http, "infisical_req", fake_req)
    infisical_http.universal_auth_login("https://app.infisical.com", "id", "CANARY_S")
    identity = sss.identity_status("failed", "env")
    assert identity["code"] == sss.IDENTITY_REFUSED
    assert identity["provider"]["status"] == 401
    assert "Invalid client secret" in identity["provider"]["error"]
    assert "CANARY_S" not in str(identity)


def test_a_successful_login_clears_the_previous_refusal(monkeypatch: pytest.MonkeyPatch) -> None:
    import infisical_http

    answers = iter([(401, {"error": "nope"}), (200, {"accessToken": "t"})])
    monkeypatch.setattr(infisical_http, "infisical_req", lambda *a, **k: next(answers))
    assert infisical_http.universal_auth_login("https://app.infisical.com", "i", "s") == ""
    assert infisical_http.last_login_refusal() is not None
    assert infisical_http.universal_auth_login("https://app.infisical.com", "i", "s") == "t"
    assert infisical_http.last_login_refusal() is None


# ---------------------------------------------------------------------------
# C — vault_http.py: bound HTTP, the secret never leaves the request header
# ---------------------------------------------------------------------------


class _Captured:
    def __init__(self, status: int = 200, body: bytes = b'{"ok":true}') -> None:
        self.status = status
        self.body = body
        self.requests: list = []

    def __call__(self, req, *, host: str, timeout: float):
        self.requests.append((req, host))
        if self.status >= 400:
            raise urllib.error.HTTPError(
                req.full_url, self.status, "refused", Message(), io.BytesIO(self.body)
            )
        return self.status, self.body


def _files_containing(root: Path, needle: str) -> list[Path]:
    hits = []
    for path in root.rglob("*"):
        if path.is_file():
            try:
                if needle.encode() in path.read_bytes():
                    hits.append(path)
            except OSError:
                continue
    return hits


def test_vault_http_never_writes_the_secret_to_stdout_stderr_argv_or_a_file(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    monkeypatch.setenv("GITHUB_TOKEN", CANARY)
    sent = _Captured(body=b'{"login":"octocat"}')
    monkeypatch.setattr(vault_http, "_send", sent)
    argv = ["--host", "api.github.com", "--path", "/user"]
    monkeypatch.setattr(sys, "argv", ["vault_http.py", *argv])

    code = vault_http.main(argv)

    out, err = capsys.readouterr()
    assert code == 0, err
    assert '"login":"octocat"' in out
    assert CANARY not in out
    assert CANARY not in err
    assert all(CANARY not in a for a in sys.argv)
    assert _files_containing(tmp_path, CANARY) == []
    # The secret was used — in the request header to the registered host only.
    ((req, host),) = sent.requests
    assert host == "api.github.com"
    assert req.full_url == "https://api.github.com/user"
    assert req.get_header("Authorization") == f"Bearer {CANARY}"
    assert req.get_method() == "GET"


def test_vault_http_withholds_a_response_that_echoes_the_secret(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", CANARY)
    monkeypatch.setattr(vault_http, "_send", _Captured(body=f'{{"t":"{CANARY}"}}'.encode()))
    code = vault_http.main(["--host", "api.github.com", "--path", "/user"])
    out, err = capsys.readouterr()
    assert code == vault_http.EXIT_WITHHELD
    assert CANARY not in out + err
    assert "withheld" in err


def test_vault_http_refusal_keeps_the_redacted_provider_body(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", CANARY)
    body = f'{{"message":"Bad credentials","echo":"{CANARY}"}}'.encode()
    monkeypatch.setattr(vault_http, "_send", _Captured(status=403, body=body))
    code = vault_http.main(["--host", "api.github.com", "--path", "/user"])
    out, err = capsys.readouterr()
    assert code == vault_http.EXIT_REFUSED
    assert "http 403" in err
    assert "Bad credentials" in err
    assert CANARY not in out + err


@pytest.mark.parametrize(
    "path",
    [
        "//evil.example/x",
        "/x/../../y",
        "@evil.example/",
        "https://evil.example/",
        "/x\r\nHost: evil",
        "/x#frag",
        "relative",
        "/a b",
    ],
)
def test_vault_http_refuses_a_path_that_could_redirect_the_credential(
    path: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", CANARY)
    sent = _Captured()
    monkeypatch.setattr(vault_http, "_send", sent)
    code = vault_http.main(["--host", "api.github.com", "--path", path])
    out, err = capsys.readouterr()
    assert code == vault_http.EXIT_USAGE
    assert sent.requests == []
    assert CANARY not in out + err


def test_vault_http_refuses_an_unregistered_host_and_a_foreign_secret(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", CANARY)
    monkeypatch.setenv("SONAR_TOKEN", CANARY + "S")
    sent = _Captured()
    monkeypatch.setattr(vault_http, "_send", sent)
    assert vault_http.main(["--host", "evil.example.invalid", "--path", "/"]) == (
        vault_http.EXIT_USAGE
    )
    # A secret registered for another host is never sent here.
    assert (
        vault_http.main(["--host", "api.github.com", "--path", "/user", "--secret", "SONAR_TOKEN"])
        == vault_http.EXIT_USAGE
    )
    # The bootstrap identity secret is never bindable, whatever the registry says.
    assert (
        vault_http.main(
            [
                "--host",
                "api.github.com",
                "--path",
                "/user",
                "--secret",
                "L9_INFISICAL_CLIENT_SECRET",
            ]
        )
        == vault_http.EXIT_USAGE
    )
    assert sent.requests == []
    out, err = capsys.readouterr()
    assert CANARY not in out + err
    assert "evil.example.invalid" not in out + err


def test_vault_http_refuses_a_write_method(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Binding is not authorization: a read registration cannot be talked into a write."""
    monkeypatch.setenv("GITHUB_TOKEN", CANARY)
    sent = _Captured()
    monkeypatch.setattr(vault_http, "_send", sent)
    code = vault_http.main(
        ["--host", "api.github.com", "--path", "/repos/o/r/issues", "--method", "POST"]
    )
    assert code == vault_http.EXIT_USAGE
    assert sent.requests == []


def test_vault_http_unbound_name_reports_source_and_sends_nothing(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for name in ("GITHUB_TOKEN", "GH_TOKEN", *IDENTITY_ENV):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(cb, "_machine_profile", lambda *a, **k: None)
    sent = _Captured()
    monkeypatch.setattr(vault_http, "_send", sent)
    code = vault_http.main(["--host", "api.github.com", "--path", "/user"])
    _out, err = capsys.readouterr()
    assert code == vault_http.EXIT_UNBOUND
    assert sent.requests == []
    assert "source=infisical-machine-absent" in err


def test_vault_http_cli_subprocess_never_prints_the_secret() -> None:
    """End to end in a child: an echo-free refusal path, canary in the environment."""
    result = _run(
        str(SECRETS_DIR / "vault_http.py"),
        "--host",
        "api.github.com",
        "--path",
        "//evil.example/",
        extra_env={"GITHUB_TOKEN": CANARY},
    )
    assert result.returncode == vault_http.EXIT_USAGE
    assert CANARY not in result.stdout + result.stderr


def test_vault_http_registry_names_only_inventory_names_and_read_methods() -> None:
    registry = vault_http.load_registry()
    allowed = cb.allowed_names(env={})
    for host, entry in registry.items():
        assert host == host.lower()
        assert set(entry["methods"]) <= {"GET", "HEAD"}, host
        for name in entry["secrets"]:
            assert name in allowed, f"{host}: {name} not an inventory name"
            assert name not in cb.REFUSED_NAMES
        assert "{value}" in entry["format"]


# ---------------------------------------------------------------------------
# D — the existing gates still hold with the new tools present
# ---------------------------------------------------------------------------


def test_new_tools_do_not_reach_for_raw_secrets() -> None:
    import validate_capability_contract as vcc

    for rel in ("ops/secrets/vault_http.py", "ops/secrets/provider_error.py"):
        text = (REPO_ROOT / rel).read_text(encoding="utf-8")
        for rule, pattern, _detail in vcc.CODE_PATTERNS:
            assert not pattern.search(text), f"{rel} trips {rule}"


def test_raw_export_is_still_denied_on_a_model_surface() -> None:
    result = subprocess.run(  # noqa: S603
        [
            "bash",
            str(SECRETS_DIR / "bootstrap_agent_env.sh"),
            "--surface",
            "claude-code",
            "--export",
            "GITHUB_TOKEN",
        ],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
        timeout=120,
        env={**os.environ, "GITHUB_TOKEN": CANARY},
    )
    assert result.returncode == 3, result.stderr
    assert "DENIED: raw secret export is prohibited" in result.stderr
    assert CANARY not in result.stdout + result.stderr
