"""Expiring OAuth records. Keys contain digests, never bearer credentials."""

import hashlib
import time

from redis.asyncio import Redis


class Grants:
    def __init__(self, namespace: str, redis: Redis | None = None):
        self.namespace = namespace
        self.redis = redis
        self.local: dict[str, tuple[float, str]] = {}

    def key(self, kind: str, identifier: str) -> str:
        return (
            f"aether:oauth:{kind}:"
            + hashlib.sha256((self.namespace + "\0" + identifier).encode()).hexdigest()
        )

    async def put(self, kind: str, identifier: str, payload: str, ttl: int) -> None:
        key = self.key(kind, identifier)
        if self.redis is not None:
            await self.redis.set(key, payload, ex=ttl)
            return
        now = time.monotonic()
        if len(self.local) >= 4096:
            self.local = {k: v for k, v in self.local.items() if v[0] > now}
            if len(self.local) >= 4096:
                raise RuntimeError("OAuth storage full")
        self.local[key] = (now + ttl, payload)

    async def get(
        self, kind: str, identifier: str, *, consume: bool = False
    ) -> str | None:
        key = self.key(kind, identifier)
        if self.redis is not None:
            raw = await self.redis.getdel(key) if consume else await self.redis.get(key)
            if raw is None:
                return None
            return raw.decode() if isinstance(raw, bytes) else str(raw)
        entry = self.local.pop(key, None) if consume else self.local.get(key)
        if entry is None or entry[0] <= time.monotonic():
            return None
        return entry[1]
