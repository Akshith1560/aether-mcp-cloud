import pytest
from test_tools import setup_registry

from aether_mcp.tools.expression import Expression, evaluate
from aether_mcp.tools.workspace import Workspace, register_workspace


@pytest.mark.asyncio
async def test_workspace() -> None:
    registry, header, _ = setup_registry("read,write")
    state = Workspace("demo", None)
    register_workspace(registry, state)
    fields: dict[str, object] = {"asset": "demo", "preset": "vertical"}
    assert (await registry.run("media_job_submit", fields, header))["ok"]
    job = state.jobs.get_nowait()
    data = await registry.run("media_job_status", {"job_id": job}, header)
    assert data["ok"]
    await state.put("kv:note", "hello")
    assert await state.keys() == ["note"]
    assert await state.get("kv:note") == "hello"


@pytest.mark.asyncio
async def test_arithmetic() -> None:
    assert await evaluate(Expression(expression="4*(2+3)")) == 20
    with pytest.raises(ValueError):
        await evaluate(Expression(expression="open('file')"))
