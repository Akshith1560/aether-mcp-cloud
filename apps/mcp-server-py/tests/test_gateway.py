import secrets
from collections.abc import Generator
from contextlib import contextmanager
from unittest.mock import MagicMock, patch

import pytest
from test_tools import setup_registry

from aether_mcp.tools.api_gateway import (
    Endpoint,
    Retryable,
    read,
    register_gateway,
    send,
)
from aether_mcp.tools.github_cloud import register_github
from aether_mcp.tools.response_contracts import ConnectorError


@contextmanager
def _stub_send_network(
    status: int = 200, raw: bytes = b'{"result": 1}'
) -> Generator[None, None, None]:
    """Patch every network touch in send so no DNS, socket or TLS call is made."""
    response = MagicMock()
    response.status = status
    response.read.return_value = raw
    conn = MagicMock()
    conn.getresponse.return_value = response
    sock = MagicMock()
    create_conn = MagicMock()
    create_conn.__enter__.return_value = sock
    context = MagicMock()
    context.wrap_socket.return_value = sock

    patchers = [
        patch(
            "aether_mcp.tools.api_gateway.public_addresses", return_value={"1.2.3.4"}
        ),
        patch("aether_mcp.tools.api_gateway.socket.create_connection", create_conn),
        patch(
            "aether_mcp.tools.api_gateway.ssl.create_default_context",
            return_value=context,
        ),
        patch("aether_mcp.tools.api_gateway.HTTPSConnection", return_value=conn),
    ]
    for patcher in patchers:
        patcher.start()
    try:
        yield
    finally:
        for patcher in reversed(patchers):
            patcher.stop()


@pytest.mark.asyncio
async def test_gateway_profiles() -> None:
    registry, header, log = setup_registry()
    secret = secrets.token_urlsafe()
    register_gateway(registry, {"one": Endpoint("https://example.org", secret)})
    args: dict[str, object] = {"profile": "one", "cache_ttl_sec": 60}
    with patch("aether_mcp.tools.api_gateway.send", return_value={"result": 1}) as call:
        for _ in range(2):
            assert (await registry.run("http_request_json", args, header))["ok"]
        assert call.call_count == 1
    assert secret not in log.getvalue()


@pytest.mark.asyncio
async def test_deny_unapproved_destinations() -> None:
    registry, header, _ = setup_registry("write")
    register_github(registry, frozenset({"org/app"}), "", frozenset())
    register_gateway(registry, {})
    args: dict[str, object] = {"repo": "org/app", "workflow": "run.yml", "ref": "main"}
    assert not (await registry.run("github_workflow_dispatch", args, header))["ok"]
    assert not (await registry.run("dispatch_webhook", {}, header))["ok"]


def test_private_addresses_rejected_before_connection() -> None:
    with pytest.raises(ValueError):
        send(Endpoint("https://127.0.0.1/"), "GET")


def test_send_returns_parsed_json_payload() -> None:
    with _stub_send_network(200, b'{"result": 1}'):
        assert send(Endpoint("https://example.org"), "GET") == {"result": 1}


def test_send_204_returns_status_only() -> None:
    with _stub_send_network(204, b""):
        assert send(Endpoint("https://example.org"), "GET") == {"status": 204}


def test_send_429_raises_rate_limited() -> None:
    with _stub_send_network(429, b""), pytest.raises(Retryable) as exc:
        send(Endpoint("https://example.org"), "GET")
    assert exc.value.code == "RATE_LIMITED"


def test_send_500_raises_transient_failure() -> None:
    with _stub_send_network(500, b""), pytest.raises(Retryable) as exc:
        send(Endpoint("https://example.org"), "GET")
    assert exc.value.code == "TRANSIENT_FAILURE"


def test_send_401_raises_authorization_denied() -> None:
    with _stub_send_network(401, b""), pytest.raises(ConnectorError) as exc:
        send(Endpoint("https://example.org"), "GET")
    assert exc.value.code == "AUTHORIZATION_DENIED"


def test_send_invalid_json_raises_schema_mismatch() -> None:
    with (
        _stub_send_network(200, b"{not json"),
        pytest.raises(ConnectorError) as exc,
    ):
        send(Endpoint("https://example.org"), "GET")
    assert exc.value.code == "SCHEMA_MISMATCH"


def test_send_partial_failure_is_rejected() -> None:
    with (
        _stub_send_network(
            200, b'{"data": {"id": 1}, "errors": [{"message": "boom"}]}'
        ),
        pytest.raises(ConnectorError) as exc,
    ):
        send(Endpoint("https://example.org"), "GET")
    assert exc.value.code == "TRANSIENT_FAILURE"


def test_read_retries_then_succeeds() -> None:
    endpoint = Endpoint("https://example.org")
    calls = {"n": 0}

    def flaky(*args: object, **kwargs: object) -> object:
        calls["n"] += 1
        if calls["n"] < 3:
            raise Retryable("TRANSIENT_FAILURE")
        return {"result": 1}

    with patch("aether_mcp.tools.api_gateway.send", side_effect=flaky):
        import asyncio

        assert asyncio.run(read(endpoint, "GET")) == {"result": 1}
    assert calls["n"] == 3
