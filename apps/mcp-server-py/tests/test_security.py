import hashlib
import secrets
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from aether_mcp.config import Settings
from aether_mcp.security.auth import authorize
from aether_mcp.security.rate_limit import Window
from aether_mcp.security.ssrf import public_addresses


def test_auth() -> None:
    token = secrets.token_urlsafe(32)
    settings = Settings(
        key_hash=hashlib.sha256(token.encode()).hexdigest(), scopes="read"
    )
    authorize("Bearer " + token, "read", settings)
    with pytest.raises(PermissionError):
        authorize("Bearer " + token, "admin", settings)
    with pytest.raises(PermissionError):
        authorize("Bearer " + secrets.token_urlsafe(), "read", settings)
    with pytest.raises(ValidationError):
        Settings(key_hash="", scopes="all")


def test_window() -> None:
    now = 0
    window = Window(2, lambda: now)
    assert window.allow()
    now = 59
    assert window.allow()
    assert not window.allow()
    now = 60
    assert window.allow()
    assert not window.allow()


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc",
        "http://127.0.0.1",
        "http://169.254.169.254",
        "https://[::1]",
        "https://[fd00::1]",
        "http://10.0.0.1",
        "http://user@example.org",
    ],
)
def test_restricted(url: str) -> None:
    with pytest.raises(ValueError):
        public_addresses(url)


def test_mixed_dns() -> None:
    records = [(0, 0, 0, "", ("8.8.8.8", 443))]
    with patch("socket.getaddrinfo", return_value=records):
        assert public_addresses("https://example.org") == {"8.8.8.8"}
        records.append((0, 0, 0, "", ("192.168.1.1", 443)))
        with pytest.raises(ValueError):
            public_addresses("https://example.org")
