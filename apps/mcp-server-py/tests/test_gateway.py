import secrets
from unittest.mock import patch

import pytest
from test_tools import setup_registry

from aether_mcp.tools.api_gateway import Endpoint, register_gateway, send
from aether_mcp.tools.github_cloud import register_github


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
