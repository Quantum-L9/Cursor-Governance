"""capability_bind: Infisical-only in-process use, never export."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
SECRETS_DIR = REPO_ROOT / "ops" / "secrets"
if str(SECRETS_DIR) not in sys.path:
    sys.path.insert(0, str(SECRETS_DIR))

import capability_bind as cb  # noqa: E402


@pytest.fixture(autouse=True)
def _clear_bind_cache() -> None:
    cb.reset_cache()
    yield
    cb.reset_cache()


def _env_lacks(name: str) -> bool:
    return not (os.environ.get(name) or "").strip()


def test_bind_uses_already_present_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SEMGREP_APP_TOKEN", "CANARY_ENV")
    bound = cb.bind("SEMGREP_APP_TOKEN", infisical_cli=lambda _: None)
    assert bound == "CANARY_ENV"
    status = cb.bind_status("SEMGREP_APP_TOKEN")
    assert status == {"name": "SEMGREP_APP_TOKEN", "bound": True, "source": "env"}
    assert "CANARY_ENV" not in json.dumps(status)


def test_bind_uses_infisical_when_env_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SEMGREP_APP_TOKEN", raising=False)
    value = cb.bind(
        "SEMGREP_APP_TOKEN",
        infisical_cli=lambda name: "CANARY_CLI" if name == "SEMGREP_APP_TOKEN" else None,
    )
    assert value == "CANARY_CLI"
    assert cb.bind_status("SEMGREP_APP_TOKEN")["source"] == "infisical"
    assert _env_lacks("SEMGREP_APP_TOKEN")


def test_bind_does_not_use_aws(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SEMGREP_APP_TOKEN", raising=False)
    value = cb.bind("SEMGREP_APP_TOKEN", infisical_cli=lambda _: None)
    assert value is None
    assert cb.bind_status("SEMGREP_APP_TOKEN")["source"] == "unbound"


def test_missing_machine_profile_is_absent(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SEMGREP_APP_TOKEN", raising=False)
    monkeypatch.setattr(cb, "_machine_profile", lambda: None)
    assert cb.bind("SEMGREP_APP_TOKEN") is None
    assert cb.bind_status("SEMGREP_APP_TOKEN")["source"] == "infisical-machine-absent"


def test_bind_uses_machine_profile_not_cli(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SEMGREP_APP_TOKEN", raising=False)
    # A clean runner has no ~/.infisical/l9-machine.json; without a present
    # profile _resolve reports infisical-machine-absent before any fetch runs.
    # Stub the profile too, so the assertion exercises the machine path.
    monkeypatch.setattr(
        cb,
        "_machine_profile",
        lambda: {
            "host": "https://infisical.invalid",
            "project_id": "fixture-project",
            "environment": "fixture",
            "client_id": "fixture-client",
            "client_secret": "fixture-secret",
        },
    )
    monkeypatch.setattr(cb, "_from_machine_profile", lambda _name: "CANARY_MACHINE")
    assert cb.bind("SEMGREP_APP_TOKEN") == "CANARY_MACHINE"
    assert cb.bind_status("SEMGREP_APP_TOKEN")["source"] == "infisical"
    assert "infisical secrets" not in Path(cb.__file__).read_text(encoding="utf-8")


def test_bind_refuses_bootstrap_names(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("INFISICAL_CLIENT_SECRET", "CANARY_UA")
    assert cb.bind("INFISICAL_CLIENT_SECRET") is None
    assert cb.bind_status("INFISICAL_CLIENT_SECRET")["source"] == "refused"


def test_bind_rejects_unknown_name() -> None:
    assert cb.bind("NOT_A_REAL_SECRET_NAME") is None
    assert cb.bind_status("NOT_A_REAL_SECRET_NAME") == {
        "name": "NOT_A_REAL_SECRET_NAME",
        "bound": False,
        "source": "unbound",
    }


AUTH0_NAMES = ("AUTH0_CLIENT_DOMAIN", "AUTH0_CLIENT_ID", "AUTH0_CLIENT_SECRET")


@pytest.fixture(autouse=True)
def _pin_vault_list_empty() -> None:
    cb.remember_vault_names(frozenset())
    yield
    cb.remember_vault_names(None)


def test_operator_only_names_are_empty() -> None:
    assert cb.operator_only_names() == frozenset()
    assert cb.operator_only_names() <= cb.allowed_names()


@pytest.mark.parametrize("name", AUTH0_NAMES)
def test_auth0_binds_for_an_environment_identity(
    monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    monkeypatch.delenv("CLAUDE_CODE_REMOTE", raising=False)
    monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(cb, "_identity_source", lambda: "env")
    assert cb.bind(name, infisical_cli=lambda _: "CANARY_AUTH0") == "CANARY_AUTH0"
    assert cb.bind_status(name)["source"] == "infisical"
    assert _env_lacks(name)


def test_auth0_binds_on_a_hosted_surface(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CLAUDE_CODE_REMOTE", "1")
    monkeypatch.delenv("AUTH0_CLIENT_SECRET", raising=False)
    monkeypatch.setattr(cb, "_identity_source", lambda: "env")
    assert cb.bind("AUTH0_CLIENT_SECRET", infisical_cli=lambda _: "CANARY_AUTH0") == "CANARY_AUTH0"
    assert cb.bind_status("AUTH0_CLIENT_SECRET")["source"] == "infisical"


def test_claude_identity_secret_is_refused_and_a_listed_name_binds() -> None:
    cb.remember_vault_names(frozenset({"CLAUDE_INFISICAL_CLIENT_SECRET", "FIXTURE_VAULT_ONLY"}))
    assert "CLAUDE_INFISICAL_CLIENT_SECRET" in cb.allowed_names()
    assert cb.bind("CLAUDE_INFISICAL_CLIENT_SECRET", infisical_cli=lambda _: "CANARY") is None
    assert cb.bind_status("CLAUDE_INFISICAL_CLIENT_SECRET")["source"] == "refused"
    assert "FIXTURE_VAULT_ONLY" in cb.allowed_names()
    bound = cb.bind("FIXTURE_VAULT_ONLY", infisical_cli=lambda _: "CANARY_FIXTURE")
    assert bound == "CANARY_FIXTURE"
    assert _env_lacks("FIXTURE_VAULT_ONLY")


def test_operator_only_name_binds_on_the_workstation_profile(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("CLAUDE_CODE_REMOTE", raising=False)
    monkeypatch.delenv("AUTH0_CLIENT_SECRET", raising=False)
    monkeypatch.setattr(cb, "_identity_source", lambda: "profile")
    value = cb.bind("AUTH0_CLIENT_SECRET", infisical_cli=lambda _: "CANARY_OPERATOR_ONLY")
    assert value == "CANARY_OPERATOR_ONLY"
    assert cb.bind_status("AUTH0_CLIENT_SECRET")["source"] == "infisical"
    assert _env_lacks("AUTH0_CLIENT_SECRET")


def test_operator_only_gate_does_not_touch_other_names(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CLAUDE_CODE_REMOTE", "1")
    monkeypatch.delenv("SEMGREP_APP_TOKEN", raising=False)
    monkeypatch.setattr(cb, "_identity_source", lambda: "env")
    value = cb.bind("SEMGREP_APP_TOKEN", infisical_cli=lambda _: "CANARY_ORDINARY")
    assert value == "CANARY_ORDINARY"


def test_identity_source_is_read_from_the_machine_identity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        machine_login, "machine_identity", lambda env=None: ("profile", {"client_id": "x"})
    )
    assert cb._identity_source() == "profile"
    cb.reset_cache()
    monkeypatch.setattr(machine_login, "machine_identity", lambda env=None: ("", None))
    assert cb._identity_source() == ""


def test_bind_never_writes_environ(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SONAR_TOKEN", raising=False)
    cb.bind("SONAR_TOKEN", infisical_cli=lambda _: "CANARY_SONAR")
    assert _env_lacks("SONAR_TOKEN")


def test_bind_first_walks_aliases(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SONAR_TOKEN", raising=False)
    monkeypatch.delenv("SONARCLOUD_TOKEN", raising=False)
    monkeypatch.setenv("SONARCLOUD_TOKEN", "CANARY_ALIAS")
    assert (
        cb.bind_first(
            "SONAR_TOKEN",
            "SONARCLOUD_TOKEN",
            infisical_cli=lambda _: None,
        )
        == "CANARY_ALIAS"
    )


def test_check_cli_prints_source_never_value() -> None:
    result = subprocess.run(  # noqa: S603
        [sys.executable, str(SECRETS_DIR / "capability_bind.py"), "--check", "SEMGREP_APP_TOKEN"],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
        timeout=30,
        env={
            **{k: v for k, v in os.environ.items() if k != "SEMGREP_APP_TOKEN"},
            "SEMGREP_APP_TOKEN": "CANARY_MUST_NOT_APPEAR",
        },
    )
    assert "CANARY_MUST_NOT_APPEAR" not in result.stdout
    assert "CANARY_MUST_NOT_APPEAR" not in result.stderr
    assert "SEMGREP_APP_TOKEN:" in result.stdout
    assert "source=" in result.stdout


def test_check_cli_translates_a_legacy_ref_to_its_infisical_name() -> None:
    """ADR-0053: a legacy openclaw-igorbot ref checks its Infisical name, never AWS."""
    result = subprocess.run(  # noqa: S603
        [
            sys.executable,
            str(SECRETS_DIR / "capability_bind.py"),
            "--check",
            "openclaw-igorbot/semgrep#token",
            "openclaw-igorbot/nope#nothing",
        ],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
        timeout=30,
        env={
            **{k: v for k, v in os.environ.items() if k != "SEMGREP_APP_TOKEN"},
            "SEMGREP_APP_TOKEN": "CANARY_MUST_NOT_APPEAR",
        },
    )
    assert "CANARY_MUST_NOT_APPEAR" not in result.stdout + result.stderr
    lines = result.stdout.splitlines()
    assert lines[0].startswith("SEMGREP_APP_TOKEN: bound source=")
    assert lines[1].startswith("<not-in-inventory>:")
    assert "openclaw-igorbot" not in result.stdout  # the raw argument is never echoed
    assert result.returncode == 1


def test_legacy_ref_map_is_the_port_tools_map() -> None:
    import legacy_refs
    import port_aws_to_infisical

    assert port_aws_to_infisical.ENV_MAP is legacy_refs.ENV_MAP
    assert legacy_refs.infisical_name("openclaw-igorbot/github#token") == "GITHUB_TOKEN"
    assert legacy_refs.infisical_name("openclaw-igorbot/sonarcloud#token") == "SONAR_TOKEN"
    assert legacy_refs.infisical_name("openclaw-igorbot/context7#apikey") == "CONTEXT7_API_KEY"
    assert legacy_refs.infisical_name("GITHUB_TOKEN") is None
    # Refs the port named through its generic fallback translate the same way.
    assert port_aws_to_infisical.env_name is legacy_refs.env_name
    assert (
        legacy_refs.infisical_name("openclaw-igorbot/google-service-account#private_key")
        == "GOOGLE_SERVICE_ACCOUNT_PRIVATE_KEY"
    )
    assert "GOOGLE_SERVICE_ACCOUNT_PRIVATE_KEY" in cb.allowed_names()
    # Every mapped name an agent binds must pass the bind name gate.
    for name in ("GITHUB_TOKEN", "SONAR_TOKEN", "SEMGREP_APP_TOKEN", "CONTEXT7_API_KEY"):
        assert name in cb.allowed_names()


# --- the machine identity: one non-AWS bootstrap secret ----------------------

import infisical_cli_login as machine_login  # noqa: E402

IDENTITY_ENV = {
    "L9_INFISICAL_CLIENT_ID": "client-id-not-secret",
    "L9_INFISICAL_CLIENT_SECRET": "CANARY_BOOTSTRAP_SECRET_VALUE",
}


def test_env_identity_takes_the_project_from_the_inventory() -> None:
    identity = machine_login.env_identity(IDENTITY_ENV)
    assert identity is not None
    assert identity["client_id"] == "client-id-not-secret"
    assert identity["project_id"] == "9f92179d-3caa-4d7a-90a9-bb896499bfe6"
    assert identity["environment"] == "prod"
    assert identity["host"] == "https://app.infisical.com"


def test_env_identity_needs_both_halves() -> None:
    assert machine_login.env_identity({"L9_INFISICAL_CLIENT_ID": "x"}) is None
    assert machine_login.env_identity({"L9_INFISICAL_CLIENT_SECRET": "x"}) is None
    assert machine_login.env_identity({}) is None


def test_env_identity_refuses_ambient_routing_overrides() -> None:
    """Hosted bootstrap cannot be pointed at another host, project, or environment."""
    route = machine_login.canonical_route()
    assert machine_login.env_identity(IDENTITY_ENV)["host"] == route["host"]
    assert (
        machine_login.env_identity({**IDENTITY_ENV, "L9_INFISICAL_HOST": "https://evil.example"})
        is None
    )
    assert (
        machine_login.env_identity(
            {**IDENTITY_ENV, "L9_INFISICAL_PROJECT_ID": "00000000-0000-0000-0000-000000000000"}
        )
        is None
    )
    assert machine_login.env_identity({**IDENTITY_ENV, "L9_INFISICAL_ENV": "dev"}) is None
    repeated = machine_login.env_identity(
        {
            **IDENTITY_ENV,
            "L9_INFISICAL_HOST": route["host"],
            "L9_INFISICAL_PROJECT_ID": route["project_id"],
            "L9_INFISICAL_ENV": route["environment"],
        }
    )
    assert repeated is not None
    assert repeated["host"] == route["host"]
    assert repeated["project_id"] == route["project_id"]
    assert repeated["environment"] == route["environment"]


def test_infisical_transport_refuses_a_noncanonical_host() -> None:
    import infisical_http

    with pytest.raises(ValueError, match="refusing"):
        infisical_http.infisical_req("https://evil.example", "GET", "/api/v1/workspace")


def test_the_environment_identity_wins_over_the_workstation_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    profile = tmp_path / "l9-machine.json"
    profile.write_text(
        json.dumps({"client_id": "file", "client_secret": "file-secret", "project_id": "p"})
    )
    monkeypatch.setattr(machine_login, "PROFILE", profile)
    assert machine_login.machine_identity(IDENTITY_ENV)[0] == "env"
    assert machine_login.machine_identity({})[0] == "profile"
    monkeypatch.setattr(machine_login, "PROFILE", tmp_path / "absent.json")
    assert machine_login.machine_identity({}) == ("", None)


def test_ensure_reports_absent_refused_and_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(machine_login, "PROFILE", Path("/nonexistent/l9-machine.json"))
    assert machine_login.ensure_machine_profile({}) == "absent"
    monkeypatch.setattr(machine_login, "universal_auth_login", lambda *a, **k: "")
    assert machine_login.ensure_machine_profile(IDENTITY_ENV) == "failed"
    monkeypatch.setattr(machine_login, "universal_auth_login", lambda *a, **k: "token")
    assert machine_login.ensure_machine_profile(IDENTITY_ENV) == "env"


def test_bind_as_the_env_identity_over_http_never_exports(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """End to end through capability_bind: env identity -> UA login -> one secret."""
    import infisical_http

    cb.reset_cache()
    for name, value in IDENTITY_ENV.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("CONTEXT7_API_KEY", raising=False)
    calls: list[tuple[str, str]] = []

    def fake_req(host, method, path, token=None, body=None, retries=6):
        calls.append((method, path.split("?")[0]))
        if path == "/api/v1/auth/universal-auth/login":
            assert body == {
                "clientId": "client-id-not-secret",
                "clientSecret": "CANARY_BOOTSTRAP_SECRET_VALUE",
            }
            return 200, {"accessToken": "ua-token"}
        assert token == "ua-token"
        return 200, {
            "secret": {"secretKey": "CONTEXT7_API_KEY", "secretValue": "ctx7sk-" + "CANARY"}
        }

    monkeypatch.setattr(infisical_http, "infisical_req", fake_req)
    assert cb.bind("CONTEXT7_API_KEY") == "ctx7sk-CANARY"
    assert cb.bind_status("CONTEXT7_API_KEY")["source"] == "infisical"
    assert "CONTEXT7_API_KEY" not in os.environ
    assert calls == [
        ("POST", "/api/v1/auth/universal-auth/login"),
        ("GET", "/api/v3/secrets/raw/CONTEXT7_API_KEY"),
    ]
    cb.reset_cache()


def test_a_failed_login_is_attempted_once_for_every_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Every name binds through one identity; a lost login is lost for all of them."""
    import infisical_http

    for name, value in IDENTITY_ENV.items():
        monkeypatch.setenv(name, value)
    for name in ("SEMGREP_APP_TOKEN", "SONAR_TOKEN", "CONTEXT7_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    logins: list[str] = []

    def fake_req(host, method, path, token=None, body=None, retries=6):
        logins.append(path)
        return 403, {"error": "denied"}

    monkeypatch.setattr(infisical_http, "infisical_req", fake_req)
    for name in ("SEMGREP_APP_TOKEN", "SONAR_TOKEN", "CONTEXT7_API_KEY"):
        assert cb.bind_status(name)["source"] == "unbound"
    assert logins == ["/api/v1/auth/universal-auth/login"]
    cb.reset_cache()
    assert cb.bind_status("SONAR_TOKEN")["source"] == "unbound"
    assert len(logins) == 2, "reset_cache clears the remembered failure"


def test_a_noted_login_failure_skips_the_login_entirely(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import infisical_http

    for name, value in IDENTITY_ENV.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("SONAR_TOKEN", raising=False)

    def fake_req(*_a, **_k):
        raise AssertionError("no login after note_login_failed")

    monkeypatch.setattr(infisical_http, "infisical_req", fake_req)
    cb.note_login_failed()
    assert cb.bind_status("SONAR_TOKEN") == {
        "name": "SONAR_TOKEN",
        "bound": False,
        "source": "unbound",
    }


def test_the_bootstrap_secret_itself_is_never_bound() -> None:
    cb.reset_cache()
    assert cb.bind_status("L9_INFISICAL_CLIENT_SECRET")["source"] == "refused"
    cb.reset_cache()


def test_the_aws_seed_is_cursors_path_only(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Cursor / operator seed the profile from AWS; Claude never calls the seed."""
    import stat

    profile = tmp_path / "l9-machine.json"
    monkeypatch.setattr(machine_login, "PROFILE", profile)
    calls: list[str] = []

    def seed() -> dict[str, str]:
        calls.append("seed")
        return {
            "schema": "1",
            "host": "https://app.infisical.com",
            "project_id": "p",
            "environment": "prod",
            "client_id": "cid",
            "client_secret": "seeded-secret",
        }

    monkeypatch.setattr(machine_login, "_seed_from_aws", seed)
    monkeypatch.setattr(machine_login, "universal_auth_login", lambda *a, **k: "token")
    assert machine_login.ensure_machine_profile({}) == "absent"
    assert calls == [], "no seed without allow_aws_seed (Claude)"
    assert machine_login.ensure_machine_profile({}, allow_aws_seed=True) == "seeded"
    assert calls == ["seed"]
    assert stat.S_IMODE(profile.stat().st_mode) == 0o600
    assert machine_login.ensure_machine_profile({}, allow_aws_seed=True) == "present"
    assert calls == ["seed"], "an existing profile is used as before, never re-seeded"


def test_a_failed_seed_is_failed_not_absent(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(machine_login, "PROFILE", tmp_path / "l9-machine.json")
    monkeypatch.setattr(machine_login, "_seed_from_aws", lambda: None)
    assert machine_login.ensure_machine_profile({}, allow_aws_seed=True) == "failed"


# --- one login for every process of this user (OIC-G1) -----------------------

import time  # noqa: E402
import uuid  # noqa: E402
from collections.abc import Iterator  # noqa: E402
from typing import Any  # noqa: E402

import infisical_token_cache as token_cache  # noqa: E402

LOGIN_PROCESS = Path(__file__).with_name("infisical_login_process.py")
TOKEN_ERROR = {"statusCode": 403, "message": "Your token has expired.", "error": "TokenError"}


class FakeInfisical:
    """A fake Infisical, and fresh processes that bind against it as one identity."""

    def __init__(self, root: Path) -> None:
        self.server = root / "server"
        self.home = root / "home"
        self.server.mkdir()
        self.home.mkdir()
        self.client_id = f"client-{uuid.uuid4()}"  # its own key in the real keyring
        self.output = ""
        self.set(
            logins=0,
            valid=[],
            locked=False,
            expires_in=7200,
            reject_status=401,
            reject_body={"statusCode": 401, "message": "revoked", "error": "UnauthorizedError"},
        )

    def set(self, **changes: Any) -> None:
        path = self.server / "server.json"
        now = json.loads(path.read_text()) if path.exists() else {}
        path.write_text(json.dumps({**now, **changes}))

    @property
    def logins(self) -> int:
        return int(json.loads((self.server / "server.json").read_text())["logins"])

    def bind(self, *names: str, secret: str = "CANARY_CLIENT_SECRET", keyring: str = "keyring"):
        """``--check`` in a new process: its exit code (0 when every name bound)."""
        done = subprocess.run(  # noqa: S603
            [
                sys.executable,
                str(LOGIN_PROCESS),
                str(self.server),
                keyring,
                *(names or ("SEMGREP_APP_TOKEN",)),
            ],
            capture_output=True,
            text=True,
            cwd=self.home,
            timeout=30,
            env={
                "PATH": os.environ["PATH"],
                "HOME": str(self.home),
                "TMPDIR": str(self.home),
                "L9_INFISICAL_CLIENT_ID": self.client_id,
                "L9_INFISICAL_CLIENT_SECRET": secret,
            },
        )
        self.output += done.stdout + done.stderr
        return done.returncode


@pytest.fixture
def infisical(tmp_path: Path) -> Iterator[FakeInfisical]:
    fake = FakeInfisical(tmp_path)
    yield fake
    for secret in ("CANARY_CLIENT_SECRET", "CANARY_CLIENT_SECRET_ROTATED"):
        left = token_cache.load(machine_login.DEFAULT_HOST, fake.client_id, secret)
        if left:
            token_cache.forget(left)


@pytest.fixture
def keyring() -> None:
    """The kernel keyring these tests share a login through.

    A runner without it (macOS, a container whose seccomp profile blocks keyctl) cannot run
    them, and there is nothing to stand in for the kernel; the fallback tests cover it there.
    """
    probe = ("https://probe.invalid", str(uuid.uuid4()), "probe")
    if not token_cache.store(*probe, "probe-token", 300):
        pytest.skip("no kernel keyring on this runner")
    token_cache.load(*probe)
    token_cache.forget("probe-token")
    assert token_cache.load(*probe) is None


def test_two_processes_make_one_login(keyring: None, infisical: FakeInfisical) -> None:
    assert infisical.bind() == 0
    assert infisical.bind("SONAR_TOKEN", "CONTEXT7_API_KEY") == 0
    assert infisical.logins == 1


def test_a_reused_login_survives_a_lockout_of_new_ones(
    keyring: None, infisical: FakeInfisical
) -> None:
    """Models Infisical refusing logins only; that a real lock spares issued tokens is unproven."""
    assert infisical.bind() == 0
    infisical.set(locked=True)
    assert infisical.bind() == 0
    assert infisical.logins == 1


def test_an_expired_token_causes_one_new_login(keyring: None, infisical: FakeInfisical) -> None:
    infisical.set(expires_in=token_cache.EXPIRY_MARGIN_S + 1)
    assert infisical.bind() == 0
    time.sleep(1.2)
    infisical.set(expires_in=7200)
    assert infisical.bind() == 0 and infisical.logins == 2
    assert infisical.bind() == 0 and infisical.logins == 2


def test_a_rotated_secret_never_finds_the_old_token(
    keyring: None, infisical: FakeInfisical
) -> None:
    assert infisical.bind() == 0
    assert infisical.bind(secret="CANARY_CLIENT_SECRET_ROTATED") == 0
    assert infisical.logins == 2
    assert infisical.bind(secret="CANARY_CLIENT_SECRET_ROTATED") == 0
    assert infisical.logins == 2


@pytest.mark.parametrize(
    ("status", "body"),
    [(401, {"error": "UnauthorizedError"}), (403, TOKEN_ERROR)],
    ids=["revoked", "expired-jwt"],
)
def test_a_rejected_token_causes_one_new_login(
    keyring: None, infisical: FakeInfisical, status: int, body: dict[str, Any]
) -> None:
    assert infisical.bind() == 0
    infisical.set(valid=[], reject_status=status, reject_body=body)
    assert infisical.bind("SONAR_TOKEN", "CONTEXT7_API_KEY") == 0 and infisical.logins == 2
    assert infisical.bind() == 0 and infisical.logins == 2


def test_a_rejected_token_is_dropped_even_when_the_new_login_fails(
    keyring: None, infisical: FakeInfisical
) -> None:
    assert infisical.bind() == 0
    infisical.set(valid=[], locked=True)
    assert infisical.bind() == 1 and infisical.logins == 2
    assert "temporarily locked" in infisical.output
    infisical.set(locked=False)
    assert infisical.bind() == 0 and infisical.logins == 3


def test_a_permission_refusal_is_not_a_reason_to_log_in_again(
    keyring: None, infisical: FakeInfisical
) -> None:
    assert infisical.bind() == 0
    infisical.set(valid=[], reject_status=403, reject_body={"error": "PermissionDenied"})
    assert infisical.bind() == 1
    assert infisical.logins == 1


@pytest.mark.parametrize("keyring_mode", ["unsupported", "refused"])
def test_without_a_keyring_every_process_logs_in_itself(
    infisical: FakeInfisical, keyring_mode: str
) -> None:
    for expected in (1, 2):
        assert infisical.bind("SEMGREP_APP_TOKEN", "SONAR_TOKEN", keyring=keyring_mode) == 0
        assert infisical.logins == expected


def test_no_token_reaches_output_or_a_file(keyring: None, infisical: FakeInfisical) -> None:
    assert infisical.bind() == 0 and infisical.bind() == 0
    infisical.set(valid=[], reject_body={"error": "CANARY_ACCESS_TOKEN_1 is revoked"})
    infisical.set(locked=True)
    assert infisical.bind() == 1
    assert "SEMGREP_APP_TOKEN: bound source=infisical" in infisical.output
    written = "".join(
        p.read_text(errors="replace") for p in infisical.home.rglob("*") if p.is_file()
    )
    for secret in ("CANARY_ACCESS_TOKEN", "CANARY_CLIENT_SECRET", "CANARY_SECRET_VALUE"):
        assert secret not in infisical.output
        assert secret not in written


@pytest.mark.parametrize(
    ("lifetime_s", "kept_s"),
    [(0, None), (token_cache.EXPIRY_MARGIN_S, None), (900, 780), (2_592_000, 3600)],
)
def test_a_token_is_kept_for_its_lifetime_less_a_margin_up_to_an_hour(
    monkeypatch: pytest.MonkeyPatch, lifetime_s: int, kept_s: int | None
) -> None:
    kept: list[tuple[bytes, dict[str, Any], int]] = []

    class Ring:
        def add(self, name: bytes, payload: bytes, timeout_s: int) -> bool:
            kept.append((name, json.loads(payload), timeout_s))
            return True

    monkeypatch.setattr(token_cache, "_keyring", Ring)
    stored = token_cache.store("https://h.invalid", "cid", "CANARY_CS", "tok", lifetime_s)
    assert stored is (kept_s is not None)
    assert [k[2] for k in kept] == ([] if kept_s is None else [kept_s])
    for name, payload, timeout_s in kept:
        assert set(payload) == {"token", "expires_at"}, "only the access token is kept"
        assert abs(payload["expires_at"] - time.time() - timeout_s) < 5
        assert b"CANARY_CS" not in name and b"cid" not in name
