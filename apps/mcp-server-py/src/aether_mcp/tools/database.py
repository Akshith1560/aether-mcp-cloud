"""Read-only SQL for a separate least-privilege reporting pool."""

from typing import Literal

from psycopg import AsyncRawCursor, Error, sql
from psycopg_pool import AsyncConnectionPool
from pydantic import BaseModel, ConfigDict, Field

from aether_mcp.security.sql import Tables, validate
from aether_mcp.storage.memory import Embedding, Match, Memory
from aether_mcp.tools.registry import Arguments, Registry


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


class Vector(Arguments):
    model: str = Field(
        min_length=1, max_length=128, description="Embedding model identifier"
    )
    values: list[float] = Field(
        min_length=1, max_length=16000, description="Finite nonzero embedding vector"
    )

    def embedding(self) -> Embedding:
        return Embedding(self.model, tuple(self.values))


class Note(Arguments):
    key: str = Field(
        min_length=1,
        max_length=256,
        description="Unique key within the server-selected project",
    )
    body: str = Field(min_length=1, max_length=64000, description="Project note text")
    embedding: Vector | None = Field(
        default=None, description="Optional precomputed embedding"
    )


class Search(Arguments):
    query: str = Field(
        min_length=1,
        max_length=2048,
        description="Words to search when no embedding is provided",
    )
    limit: int = Field(default=10, ge=1, le=50, description="Maximum results")
    embedding: Vector | None = Field(
        default=None, description="Optional query embedding for similarity search"
    )


def register_database(
    registry: Registry, *, reports: Reports | None = None, memory: Memory | None = None
) -> None:
    """Expose only the capabilities provisioned by the deployment."""
    if reports is not None:

        async def inspect_schema(_: Arguments) -> Result:
            """Describe the authorized reporting tables, columns and relationships."""
            return await reports.sql_schema_introspect()

        registry.add("sql_schema_introspect", "read", Arguments, inspect_schema)
        registry.add("sql_query_readonly", "read", Query, reports.sql_query_readonly)
    if memory is not None:

        async def store(note: Note) -> dict[str, str]:
            """Insert or replace a project note and its optional embedding."""
            await memory.upsert(
                note.key,
                note.body,
                note.embedding.embedding() if note.embedding else None,
            )
            return {"key": note.key}

        async def search(args: Search) -> list[Match]:
            """Find project notes by full text or vector similarity."""
            return await memory.search(
                args.query,
                limit=args.limit,
                embedding=args.embedding.embedding() if args.embedding else None,
            )

        registry.add("memory_upsert", "write", Note, store)
        registry.add("memory_semantic_search", "read", Search, search)
