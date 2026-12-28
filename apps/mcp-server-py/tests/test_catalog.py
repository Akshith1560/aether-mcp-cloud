import pytest
from test_tools import setup_registry

from aether_mcp.catalog import PROMPTS, Catalog
from aether_mcp.security.oauth_app import provider_for


@pytest.mark.asyncio
async def test_catalog() -> None:
    registry, _, _ = setup_registry()
    provider = provider_for(
        registry.gate.settings,
        "https://cloud.example.org",
        ["http://127.0.0.1:8080/callback"],
    )
    catalog = Catalog(registry.gate, provider, None)
    config = await catalog.resource("cloud://config")
    assert isinstance(config, dict)
    assert "server_health" in config["tools"]
    assert "sql_query_readonly" not in config["tools"]
    assert len(PROMPTS) == 4
    with pytest.raises(ValueError):
        await catalog.resource("cloud://audit/recent")
