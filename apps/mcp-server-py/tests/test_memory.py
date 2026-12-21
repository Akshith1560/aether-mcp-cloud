import os
from uuid import uuid4

import pytest
from psycopg_pool import AsyncConnectionPool

from aether_mcp.storage.memory import Embedding, Memory
from aether_mcp.storage.postgres import migrate


@pytest.mark.parametrize("values", [(), (0.0, 0.0), (float("nan"),), (float("inf"),)])
def test_invalid_vector(values: tuple[float, ...]) -> None:
    with pytest.raises(ValueError):
        Embedding("test", values).serialize()


@pytest.mark.asyncio
async def test_notes() -> None:
    if not os.getenv("TEST_DATABASE_URL"):
        pytest.skip("Disposable PostgreSQL required")
    async with AsyncConnectionPool(os.environ["TEST_DATABASE_URL"], open=False) as pool:
        await migrate(pool)
        store = Memory(pool, str(uuid4()))
        await store.upsert("a", "blue rain")
        await Memory(pool, str(uuid4())).upsert("b", "blue rain")
        assert [m.key for m in await store.search("rain")] == ["a"]
        await store.upsert("a", "red sun")
        assert not await store.search("rain")
        with pytest.raises(ValueError):
            await store.search("sun", limit=51)


@pytest.mark.asyncio
async def test_vectors() -> None:
    if not os.getenv("TEST_DATABASE_URL") or not os.getenv("TEST_PGVECTOR"):
        pytest.skip("Requires disposable PostgreSQL with pgvector installed")
    async with AsyncConnectionPool(os.environ["TEST_DATABASE_URL"], open=False) as pool:
        async with pool.connection() as conn:
            await conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        await migrate(pool)
        await migrate(pool)
        store = Memory(pool, str(uuid4()))
        v = Embedding("one", (1.0, 0.0))
        await store.upsert("a", "blue", v)
        await store.upsert("b", "red", Embedding("one", (0.0, 1.0)))
        await store.upsert("c", "yellow", Embedding("two", v.values))
        await store.upsert("d", "green", Embedding("one", (1.0, 0.0, 0.0)))
        await Memory(pool, str(uuid4())).upsert("e", "blue", v)
        hits = await store.search("color", embedding=v)
        assert [m.key for m in hits] == ["a", "b"]
        assert hits[0].score == pytest.approx(1.0)
        await store.upsert("a", "purple")
        assert [m.key for m in await store.search("color", embedding=v)] == ["b"]
