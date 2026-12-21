"""Read-only SQL for a separate least-privilege reporting pool."""

from typing import Literal

from psycopg import AsyncRawCursor, Error, sql
from psycopg_pool import AsyncConnectionPool
from pydantic import BaseModel, ConfigDict, Field

from aether_mcp.security.sql import Tables, validate


class Query(BaseModel):
    model_config = ConfigDict(
        strict=True, extra="forbid", hide_input_in_errors=True, allow_inf_nan=False
    )
    statement: str = Field(
        min_length=1,
        max_length=16384,
        description="One SELECT or EXPLAIN SELECT with schema-qualified tables and $1-style parameters",
    )
    parameters: list[str | int | float | bool | None] = Field(
        default_factory=list,
        max_length=64,
        description="Positional values bound by the PostgreSQL driver",
    )
    limit: int = Field(default=100, ge=1, le=500, description="Maximum returned rows")
    timeout_ms: int = Field(
        default=5000, ge=1, le=5000, description="Statement timeout in milliseconds"
    )


class Result(BaseModel):
    columns: list[str]
    rows: list[tuple[object, ...]]
    truncated: bool


class ReadFailed(RuntimeError):
    pass


class Reports:
    scope: Literal["read"] = "read"

    def __init__(self, pool: AsyncConnectionPool, tables: Tables):
        self.pool = pool
        self.tables = tables

    async def sql_query_readonly(self, query: Query) -> Result:
        """Run a validated read against the configured reporting database."""
        explain = validate(query.statement, self.tables, len(query.parameters))
        # Bind values separately. Only validated syntax enters this template.
        statement: sql.SQL | sql.Composed = sql.SQL(query.statement)
        if not explain:
            statement = sql.SQL("SELECT * FROM ({}\n) AS report LIMIT {}").format(
                statement, sql.Literal(query.limit + 1)
            )
        try:
            async with (
                self.pool.connection() as conn,
                conn.transaction(force_rollback=True),
            ):
                await conn.execute("SET TRANSACTION READ ONLY")
                await conn.execute("SET LOCAL search_path=pg_catalog")
                await conn.execute("SET LOCAL standard_conforming_strings=on")
                await conn.execute(
                    sql.SQL("SET LOCAL statement_timeout={}").format(
                        sql.Literal(query.timeout_ms)
                    )
                )
                async with AsyncRawCursor(conn) as cur:
                    await cur.execute(statement, query.parameters)
                    rows = await cur.fetchmany(query.limit + 1)
                    return Result(
                        columns=[col.name for col in cur.description or []],
                        rows=rows[: query.limit],
                        truncated=len(rows) > query.limit,
                    )
        except Error:
            raise ReadFailed("Database read failed or timed out") from None

    async def sql_schema_introspect(self) -> Result:
        """List columns, index names and permitted foreign key targets."""
        pairs = sorted(self.tables)
        try:
            async with (
                self.pool.connection() as conn,
                conn.transaction(force_rollback=True),
            ):
                await conn.execute("SET TRANSACTION READ ONLY")
                await conn.execute("SET LOCAL search_path=pg_catalog")
                await conn.execute("SET LOCAL statement_timeout='5s'")
                cursor = await conn.execute(
                    """
                WITH allowed AS (
                    SELECT c.oid, n.nspname, c.relname
                    FROM unnest(%s::text[], %s::text[]) AS t(ns, rel)
                    JOIN pg_namespace n ON n.nspname = t.ns
                    JOIN pg_class c ON c.relnamespace = n.oid AND c.relname=t.rel
                    WHERE c.relkind IN ('r','p','v','m')
                      AND has_schema_privilege(n.oid,'USAGE')
                      AND has_table_privilege(c.oid,'SELECT')
                )
                SELECT a.nspname AS schema_name, a.relname AS table_name,
                       att.attname AS column_name,format_type(att.atttypid,att.atttypmod) AS data_type,
                       ARRAY(SELECT i.relname FROM pg_index x JOIN pg_class i ON i.oid=x.indexrelid
                             WHERE x.indrelid=a.oid AND att.attnum=ANY(x.indkey)
                             ORDER BY i.relname) AS indexes,
                       ARRAY(SELECT format('%%I.%%I.%%I',b.nspname,b.relname,r.attname)
                             FROM pg_constraint k
                             JOIN allowed b ON b.oid=k.confrelid
                             JOIN pg_attribute r ON r.attrelid=b.oid AND r.attnum=k.confkey[array_position(k.conkey,att.attnum)]
                             WHERE k.contype='f' AND k.conrelid=a.oid
                             ORDER BY k.conname) AS references_to
                FROM allowed a JOIN pg_attribute att ON att.attrelid=a.oid
                WHERE att.attnum>0 AND NOT att.attisdropped
                ORDER BY a.nspname,a.relname,att.attnum LIMIT 501
                """,
                    ([p[0] for p in pairs], [p[1] for p in pairs]),
                )
                rows = await cursor.fetchall()
                return Result(
                    columns=[c.name for c in cursor.description or []],
                    rows=rows[:500],
                    truncated=len(rows) > 500,
                )
        except Error:
            raise ReadFailed("Schema inspection failed or timed out") from None
