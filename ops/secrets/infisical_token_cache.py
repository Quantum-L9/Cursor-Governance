"""One Infisical login shared by this user's short-lived processes (OIC-G1).

Commands and hooks are separate processes, so a token held in process memory is a
login per command, and enough logins in a bad minute lock the machine identity. The
Linux kernel keyring is memory the processes of one user share: it is never on disk,
no other user can read it, and the kernel drops the key when its timeout passes.

Only the short-lived access token is held: never a secret value and never the client
secret. The key is named by a digest of host, client id and client secret, so a rotated
secret can never find an old token.

Everything here is best effort. On a platform without the keyring, or where the syscall
is refused, :func:`load` finds nothing and :func:`store` keeps nothing, so the caller logs
in exactly as it did before. Nothing here prints, logs or raises.
"""

from __future__ import annotations

import ctypes
import hashlib
import json
import platform
import sys
import time

#: Seconds taken off the lifetime Infisical returned, so a token never expires in use.
EXPIRY_MARGIN_S = 120
#: However long Infisical says a token lives, it is reused for at most this long.
MAX_REUSE_S = 3600

#: (add_key, keyctl) syscall numbers; glibc has no wrapper for either.
_SYSCALLS = {"x86_64": (248, 250), "aarch64": (217, 219)}
_PROCESS_KEYRING = -2
_USER_KEYRING = -4
_KEYCTL_LINK = 8
_KEYCTL_UNLINK = 9
_KEYCTL_SEARCH = 10
_KEYCTL_READ = 11
_KEYCTL_SET_TIMEOUT = 15
_KEY_TYPE = b"user"
_MAX_PAYLOAD = 32767

#: Tokens :func:`load` handed to this process, and the key each came from, so a rejected
#: token can be dropped by a caller that knows only the token.
_SERVED: dict[str, bytes] = {}


def _key_name(host: str, client_id: str, client_secret: str) -> bytes:
    identity = json.dumps([host, client_id, client_secret]).encode("utf-8")
    return b"l9-infisical-ua:" + hashlib.sha256(identity).hexdigest().encode("ascii")


class _Keyring:
    """The two keyring syscalls, on this user's keyring."""

    def __init__(self) -> None:
        self._add_key, self._keyctl = _SYSCALLS[platform.machine()]
        self._syscall = ctypes.CDLL(None, use_errno=True).syscall
        self._syscall.restype = ctypes.c_long
        # A key in the user keyring is readable by its possessor. A process whose session
        # keyring does not link the user keyring possesses it only through this link, which
        # lives and dies with the process.
        self._control(_KEYCTL_LINK, _USER_KEYRING, _PROCESS_KEYRING)

    def _control(self, operation: int, *args: object) -> int:
        words = [ctypes.c_long(a) if isinstance(a, int) else a for a in args]
        return int(self._syscall(ctypes.c_long(self._keyctl), ctypes.c_long(operation), *words))

    def find(self, name: bytes) -> int:
        """The key's serial, or -1 when it is absent or expired."""
        return self._control(
            _KEYCTL_SEARCH,
            _USER_KEYRING,
            ctypes.c_char_p(_KEY_TYPE),
            ctypes.c_char_p(name),
            0,
        )

    def read(self, serial: int) -> bytes | None:
        buffer = ctypes.create_string_buffer(_MAX_PAYLOAD)
        size = self._control(_KEYCTL_READ, serial, buffer, _MAX_PAYLOAD)
        return buffer.raw[:size] if 0 < size <= _MAX_PAYLOAD else None

    def add(self, name: bytes, payload: bytes, timeout_s: int) -> bool:
        serial = int(
            self._syscall(
                ctypes.c_long(self._add_key),
                ctypes.c_char_p(_KEY_TYPE),
                ctypes.c_char_p(name),
                ctypes.c_char_p(payload),
                ctypes.c_size_t(len(payload)),
                ctypes.c_long(_USER_KEYRING),
            )
        )
        if serial < 0:
            return False
        if self._control(_KEYCTL_SET_TIMEOUT, serial, timeout_s) != 0:
            self.drop(serial)  # a key the kernel will not expire is not kept
            return False
        return True

    def drop(self, serial: int) -> None:
        self._control(_KEYCTL_UNLINK, serial, _USER_KEYRING)


def _keyring() -> _Keyring | None:
    if not sys.platform.startswith("linux") or platform.machine() not in _SYSCALLS:
        return None
    if ctypes.sizeof(ctypes.c_void_p) != 8:
        return None  # a 32-bit process has other syscall numbers
    try:
        return _Keyring()
    except (AttributeError, OSError):
        return None


def _token_in(payload: bytes | None) -> str | None:
    """The unexpired token in a key's payload. The kernel's timeout is not the only check."""
    try:
        record = json.loads(payload or b"")
        token, expires_at = str(record["token"]), float(record["expires_at"])
    except (KeyError, TypeError, ValueError):
        return None
    return token if token and time.time() < expires_at else None


def load(host: str, client_id: str, client_secret: str) -> str | None:
    """The token an earlier process of this user logged in for, while it is still valid."""
    ring = _keyring()
    if ring is None:
        return None
    name = _key_name(host, client_id, client_secret)
    serial = ring.find(name)
    token = _token_in(ring.read(serial)) if serial > 0 else None
    if token:
        _SERVED[token] = name
    return token


def store(host: str, client_id: str, client_secret: str, token: str, lifetime_s: int) -> bool:
    """Keep ``token`` for later processes. False when it was not kept.

    ``lifetime_s`` is what Infisical returned for this token; unknown (0) keeps nothing.
    """
    keep_s = min(int(lifetime_s) - EXPIRY_MARGIN_S, MAX_REUSE_S)
    if not token or keep_s <= 0:
        return False
    ring = _keyring()
    if ring is None:
        return False
    payload = json.dumps({"token": token, "expires_at": time.time() + keep_s}).encode("utf-8")
    if len(payload) > _MAX_PAYLOAD:
        return False
    return ring.add(_key_name(host, client_id, client_secret), payload, keep_s)


def forget(token: str) -> None:
    """Drop a reused token Infisical rejected, unless a newer one already replaced it."""
    name = _SERVED.pop(token, None)
    ring = _keyring() if name is not None else None
    if ring is None or name is None:
        return
    serial = ring.find(name)
    if serial > 0 and _token_in(ring.read(serial)) in (token, None):
        ring.drop(serial)


__all__ = ["EXPIRY_MARGIN_S", "MAX_REUSE_S", "forget", "load", "store"]
