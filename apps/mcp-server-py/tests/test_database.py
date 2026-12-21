import os
from uuid import uuid4

import pytest
from psycopg import sql
from psycopg_pool import AsyncConnectionPool
from pydantic import ValidationError

from aether_mcp.security.sql import InvalidQuery, validate
from aether_mcp.tools.database import Query, ReadFailed, Reports

tables = frozenset({("reports", "items")})


@pytest.mark.parametrize(
    "statement",
    [
        "DELETE FROM reports.items",
        "UPDATE reports.items SET id=0",
        "SELECT 1; SELECT 2",
        "CREATE TABLE x(id int)",
        "WITH t AS (DELETE FROM reports.items RETURNING *) SELECT * FROM t",
        "SELECT * INTO x FROM reports.items",
        "SELECT * FROM reports.items FOR UPDATE",
        "EXPLAIN ANALYZE SELECT 1",
        "EXPLAIN DELETE FROM reports.items",
        "SELECT * FROM pg_catalog.pg_class",
        "SELECT * FROM items",
        "SELECT * FROM reports.items WHERE EXISTS (SELECT * FROM private.keys)",
        "SELECT pg_sleep(1)",
        "SELECT public.count(*) FROM reports.items",
        "SELECT 1::integer",
        "SELECT $2",
        "SELECT",
        "SELECT 1\x00",
    ],
)
def test_validate_rejects(statement: str) -> None:
    with pytest.raises(InvalidQuery):
        validate(statement, tables, 0)


def test_accepted_shapes() -> None:
    assert validate("EXPLAIN SELECT * FROM reports.items", tables, 0)
    assert not validate(
        "SELECT id,count(*) FROM reports.items WHERE id>$1 GROUP BY id ORDER BY id",
        tables,
        1,
    )
    with pytest.raises(ValidationError):
        Query(statement="SELECT 1", limit=501)
    with pytest.raises(ValidationError):
        Query(statement="SELECT 1", timeout_ms=5001)


@pytest.mark.asyncio
async def test_live_reporting() -> None:
    if not os.getenv("TEST_DATABASE_URL"):
        pytest.skip("Disposable PostgreSQL required")
    name = "report_" + uuid4().hex
    async with AsyncConnectionPool(
        os.environ["TEST_DATABASE_URL"], open=False, min_size=1, max_size=1
    ) as pool:
        async with pool.connection() as conn:
            await conn.execute(
                sql.SQL("""CREATE VIEW public.{} AS SELECT n AS id,
               current_setting('transaction_read_only') AS mode,
               current_setting('statement_timeout') AS timeout
               FROM generate_series(1,510) AS n""").format(sql.Identifier(name))
            )
        reports = Reports(pool, frozenset({("public", name)}))
        try:
            query = f"SELECT * FROM public.{name} WHERE id > $1 ORDER BY id"
            result = await reports.sql_query_readonly(
                Query(statement=query, parameters=[4], limit=500)
            )
            assert result.columns == ["id", "mode", "timeout"]
            assert len(result.rows) == 500 and result.truncated
            assert result.rows[0] == (5, "on", "5s")
            plan = await reports.sql_query_readonly(
                Query(statement="EXPLAIN " + query, parameters=[4])
            )
            assert plan.columns == ["QUERY PLAN"]
            value = "quoted ' text; still data"
            bound = await reports.sql_query_readonly(
                Query(statement="SELECT $1", parameters=[value])
            )
            assert bound.rows == [(value,)]
            with pytest.raises(ReadFailed, match="Database read failed"):
                await reports.sql_query_readonly(Query(statement="SELECT 1/0"))
            async with pool.connection() as conn:
                assert await (
                    await conn.execute("SHOW transaction_read_only")
                ).fetchone() == ("off",)
        finally:
            async with pool.connection() as conn:
                await conn.execute(
                    sql.SQL("DROP VIEW {}").format(sql.Identifier("public", name))
                )


@pytest.mark.asyncio
async def test_schema_limits() -> None:
    if not os.getenv("TEST_DATABASE_URL"):
        pytest.skip("Disposable PostgreSQL required")
    # Build a disposable schema with two related tables.
    name = "catalog_" + uuid4().hex
    ns = sql.Identifier(name)
    async with AsyncConnectionPool(os.environ["TEST_DATABASE_URL"], open=False) as pool:
        async with pool.connection() as conn:
            await conn.execute(sql.SQL("CREATE SCHEMA {}").format(ns))
            await conn.execute(
                sql.SQL("CREATE TABLE {}.parent(id int PRIMARY KEY)").format(ns)
            )
            await conn.execute(
                sql.SQL(
                    "CREATE TABLE {}.child(parent_id int REFERENCES {}.parent)"
                ).format(ns, ns)
            )
        try:
            hidden = await Reports(
                pool, frozenset({(name, "child")})
            ).sql_schema_introspect()
            assert hidden.rows == [(name, "child", "parent_id", "integer", [], [])]
            visible = await Reports(
                pool, frozenset({(name, "child"), (name, "parent")})
            ).sql_schema_introspect()
            assert visible.rows[0][-1] == [f"{name}.parent.id"]
            assert visible.rows[1][-2] == ["parent_pkey"]
        finally:
            async with pool.connection() as conn:
                await conn.execute(sql.SQL("DROP TABLE {}.child").format(ns))
                await conn.execute(sql.SQL("DROP TABLE {}.parent").format(ns))
                await conn.execute(sql.SQL("DROP SCHEMA {}").format(ns))
