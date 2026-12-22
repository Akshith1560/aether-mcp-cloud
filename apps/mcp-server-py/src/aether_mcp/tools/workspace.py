"""Project-local state and external media worker queue."""

import asyncio
import json
from time import monotonic
from typing import Literal
from uuid import uuid4

from pydantic import Field
from redis.asyncio import Redis

from aether_mcp.tools.registry import Arguments, Registry


class Key(Arguments):
    key: str = Field(pattern=r"^[a-zA-Z0-9._-]{1,128}$")


class Put(Key):
    value: str = Field(max_length=16384)
    ttl_sec: int | None = Field(default=None, ge=1, le=2592000)


class Job(Arguments):
    job_id: str = Field(pattern=r"^[a-f0-9]{32}$")


class Render(Arguments):
    asset: str = Field(pattern=r"^[A-Za-z0-9_-]{1,128}$")
    preset: Literal["vertical", "master", "thumbnail", "cycles"]


class Workspace:
    def __init__(self, project: str, cache: Redis | None):
        self.prefix = "aether:project:" + project.encode().hex() + ":"
        self.cache = cache
        self.local: dict[str, tuple[float, str]] = {}
        self.jobs: asyncio.Queue[str] = asyncio.Queue(maxsize=256)

    async def put(self, key: str, value: str, ttl: int | None = None) -> None:
        if self.cache is not None:
            await self.cache.set(self.prefix + key, value, ex=ttl)
        else:
            if len(self.local) >= 4096:
                now = monotonic()
                self.local = {k: v for k, v in self.local.items() if v[0] > now}
                if len(self.local) >= 4096 and key not in self.local:
                    raise RuntimeError("Capacity reached")
            self.local[key] = (monotonic() + ttl if ttl else float("inf"), value)

    async def get(self, key: str) -> str | None:
        if self.cache is not None:
            raw = await self.cache.get(self.prefix + key)
            if raw is None:
                return None
            return raw.decode() if isinstance(raw, bytes) else str(raw)
        pair = self.local.get(key)
        return pair[1] if pair and pair[0] > monotonic() else None

    async def keys(self) -> list[str]:
        prefix = self.prefix + "kv:"
        if self.cache is None:
            return sorted(
                k[3:]
                for k, v in self.local.items()
                if k.startswith("kv:") and v[0] > monotonic()
            )[:500]
        names: set[str] = set()
        async for raw in self.cache.scan_iter(match=prefix + "*"):
            key = raw.decode() if isinstance(raw, bytes) else str(raw)
            names.add(key[len(prefix) :])
            if len(names) >= 500:
                break
        return sorted(names)

    async def enqueue(self, job: str, record: str) -> None:
        if self.cache is None:
            if self.jobs.full():
                raise RuntimeError("Queue full")
            await self.put("job:" + job, record, 86400)
            self.jobs.put_nowait(job)
        else:
            async with self.cache.pipeline(transaction=True) as pipe:
                pipe.set(self.prefix + "job:" + job, record, ex=86400)
                pipe.rpush(self.prefix + "queue", job)
                await pipe.execute()


def register_workspace(registry: Registry, state: Workspace) -> None:
    async def get(args: Key) -> str | None:
        """Read a project value, or null if absent."""
        return await state.get("kv:" + args.key)

    async def put(args: Put) -> str:
        """Store a project value with optional expiry."""
        await state.put("kv:" + args.key, args.value, args.ttl_sec)
        return args.key

    async def keys(_: Arguments) -> list[str]:
        """List up to 500 project keys without exposing values."""
        return await state.keys()

    async def submit(args: Render) -> dict[str, str]:
        """Queue a preset for an external worker using a managed asset ID."""
        job = uuid4().hex
        record = {"job_id": job, "status": "queued", "progress": 0, **args.model_dump()}
        await state.enqueue(job, json.dumps(record))
        return {"job_id": job, "uri": "cloud://jobs/" + job}

    async def status(args: Job) -> object:
        """Read the status recorded by the render worker."""
        raw = await state.get("job:" + args.job_id)
        if not raw:
            raise ValueError("Unknown job")
        return json.loads(raw)

    async def manifest(args: Render) -> dict[str, str]:
        """Describe the expected input, output and renderer for an asset."""
        engine = "blender" if args.preset == "cycles" else "ffmpeg"
        suffix = ".png" if args.preset in {"cycles", "thumbnail"} else ".mp4"
        return {"engine": engine, "input": args.asset, "output": args.asset + suffix}

    registry.add("cloud_kv_get", "read", Key, get)
    registry.add("cloud_kv_set", "write", Put, put)
    registry.add("cloud_kv_list", "read", Arguments, keys)
    registry.add("media_job_submit", "write", Render, submit)
    registry.add("media_job_status", "read", Job, status)
    registry.add("asset_manifest", "read", Render, manifest)
