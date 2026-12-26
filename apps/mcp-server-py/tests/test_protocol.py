import asyncio
import hashlib
import secrets
import socket

import httpx2
import pytest
import uvicorn
from mcp.client import ClientSession
from mcp.client.streamable_http import streamable_http_client

from aether_mcp.main import create_app


@pytest.mark.asyncio
@pytest.mark.parametrize("stateless", ["true", "false"])
async def test_mcp(monkeypatch: pytest.MonkeyPatch, stateless: str) -> None:
    token = secrets.token_urlsafe()
    for key in [
        "DATABASE_URL",
        "REDIS_URL",
        "AETHER_REPORT_DATABASE_URL",
        "AETHER_ENDPOINTS",
        "AETHER_GITHUB_REPOS",
        "AETHER_PLUGINS",
    ]:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("AETHER_KEY_HASH", hashlib.sha256(token.encode()).hexdigest())
    monkeypatch.setenv("AETHER_ORIGIN", "https://test.example.org")
    monkeypatch.setenv("AETHER_STATELESS", stateless)
    monkeypatch.setenv("AETHER_SCOPES", "read")
    monkeypatch.setenv("AETHER_CALLBACKS", "http://127.0.0.1:8421/callback")
    server = uvicorn.Server(
        uvicorn.Config(create_app(), access_log=False, log_level="error", ws="none")
    )
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        task = asyncio.create_task(server.serve(sockets=[sock]))
        try:
            async with asyncio.timeout(20):
                while not server.started:
                    if task.done():
                        await task
                    await asyncio.sleep(0.01)
                async with httpx2.AsyncClient(
                    headers={"Host": "test.example.org"}, trust_env=False
                ) as client:
                    assert (await client.get(url + "/healthz")).status_code == 200
                    assert (await client.get(url + "/readyz")).status_code == 204
                    assert (await client.post(url + "/mcp", json={})).status_code == 401
                    client.headers["Authorization"] = "Bearer " + token
                    assert (
                        await client.post(
                            url + "/mcp",
                            headers={"Origin": "https://other.example.org"},
                            json={},
                        )
                    ).status_code == 403
                    async with (
                        streamable_http_client(
                            url + "/mcp", http_client=client
                        ) as streams,
                        ClientSession(*streams) as session,
                    ):
                        await session.initialize()
                        tools = await session.list_tools()
                        assert "server_health" in {t.name for t in tools.tools}
                        events: list[float] = []

                        async def record(
                            progress: float, total: float | None, message: str | None
                        ) -> None:
                            events.append(progress)

                        result = await session.call_tool(
                            "evaluate_safe_expression",
                            {"expression": "7*6"},
                            progress_callback=record,
                        )
                        assert events == [0, 1]
                        assert result.structured_content["data"] == 42
                        assert (
                            await session.call_tool(
                                "cloud_kv_set", {"key": "demo", "value": "v"}
                            )
                        ).is_error
                        assert (await session.list_resources()).resources
                        assert (
                            await session.list_resource_templates()
                        ).resource_templates
                        assert (await session.read_resource("cloud://config")).contents
                        assert (await session.list_prompts()).prompts
                        assert (await session.get_prompt("db_explorer")).messages
        finally:
            server.should_exit = True
            await task


@pytest.mark.asyncio
async def test_stdio() -> None:
    import sys

    from mcp.client.stdio import StdioServerParameters, stdio_client

    token = secrets.token_urlsafe()
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "aether_mcp", "--transport", "stdio"],
        env={
            "PYTHONPATH": "src",
            "AETHER_MCP_TOKEN": token,
            "AETHER_KEY_HASH": hashlib.sha256(token.encode()).hexdigest(),
            "AETHER_ORIGIN": "https://test.example.org",
            "AETHER_CALLBACKS": "http://127.0.0.1:8421/callback",
        },
    )
    async with (
        asyncio.timeout(30),
        stdio_client(params) as streams,
        ClientSession(*streams) as session,
    ):
        await session.initialize()
        assert (await session.list_tools()).tools
        result = await session.call_tool(
            "evaluate_safe_expression", {"expression": "6*7"}
        )
        assert result.structured_content["data"] == 42
