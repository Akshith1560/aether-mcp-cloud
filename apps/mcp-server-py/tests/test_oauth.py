import asyncio
import secrets
from base64 import urlsafe_b64encode
from hashlib import sha256
from io import StringIO
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from aether_mcp.config import Settings
from aether_mcp.security.gate import Gate
from aether_mcp.security.oauth_app import authorization_app, provider_for
from aether_mcp.storage.audit import Audit

origin = "https://cloud.example.org"
callback = "http://127.0.0.1:8080/callback"


@pytest.mark.asyncio
async def test_authorization_flow() -> None:
    owner = secrets.token_urlsafe(32)
    settings = Settings(
        key_hash=sha256(owner.encode()).hexdigest(),
        scopes="read,write",
        redis_url=None,
        database_url=None,
    )
    provider = provider_for(settings, origin, [callback])
    gate = Gate(settings, Audit(StringIO()))
    async with httpx.AsyncClient(
        base_url=origin,
        transport=httpx.ASGITransport(app=authorization_app(provider, settings)),
    ) as c:
        metadata = (await c.get("/.well-known/oauth-authorization-server/oauth")).json()
        assert metadata["token_endpoint"] == origin + "/oauth/token"
        assert metadata["client_id_metadata_document_supported"] is True
        assert metadata["authorization_response_iss_parameter_supported"] is True
        assert (await c.get("/.well-known/oauth-protected-resource/mcp")).json()[
            "resource"
        ] == origin + "/mcp"
        details = {
            "redirect_uris": [callback],
            "token_endpoint_auth_method": "none",
            "scope": "read",
            "grant_types": ["authorization_code", "refresh_token"],
        }
        assert (
            await c.post(
                "/oauth/register",
                json={**details, "redirect_uris": ["https://other.example.org/"]},
            )
        ).status_code == 400
        registration = await c.post("/oauth/register", json=details)
        assert registration.status_code == 201, registration.text
        client = registration.json()["client_id"]
        verifier = secrets.token_urlsafe(48)
        challenge = (
            urlsafe_b64encode(sha256(verifier.encode()).digest()).decode().rstrip("=")
        )
        params = {
            "client_id": client,
            "response_type": "code",
            "scope": "read",
            "code_challenge_method": "S256",
            "code_challenge": challenge,
            "state": "xyz",
            "redirect_uri": callback,
            "resource": origin + "/mcp",
        }
        denied_request = await c.get("/oauth/authorize", params=params)
        denied = await c.post(
            denied_request.headers["location"],
            data={"decision": "deny"},
            headers={"Origin": origin},
        )
        assert parse_qs(urlsplit(denied.headers["location"]).query) == {
            "state": ["xyz"],
            "error": ["access_denied"],
            "iss": [origin + "/oauth"],
        }
        auth = await c.get("/oauth/authorize", params=params)
        consent = auth.headers["location"]
        assert consent.startswith(origin + "/oauth/consent?")
        assert callback in (await c.get(consent)).text
        data = {"decision": "approve", "key": owner}
        assert (await c.post(consent, data=data)).status_code == 403
        headers = {"Origin": origin}
        assert (
            await c.post(consent, data={"decision": "approve"}, headers=headers)
        ).status_code == 403
        approval = await c.post(consent, data=data, headers=headers)
        assert approval.status_code == 303
        assert (await c.post(consent, data=data, headers=headers)).status_code == 410
        result = parse_qs(urlsplit(approval.headers["location"]).query)
        assert result["state"] == ["xyz"]
        assert result["iss"] == [origin + "/oauth"]
        exchange = {
            "client_id": client,
            "redirect_uri": callback,
            "code_verifier": verifier,
            "grant_type": "authorization_code",
            "code": result["code"][0],
        }

        async def post(fields: dict[str, str]) -> httpx.Response:
            return await c.post("/oauth/token", data=fields)

        assert (
            await post({**exchange, "resource": origin + "/other"})
        ).status_code == 400
        assert (
            await post({**exchange, "code_verifier": secrets.token_urlsafe(48)})
        ).status_code == 400
        replies = await asyncio.gather(post(exchange), post(exchange))
        assert sorted(r.status_code for r in replies) == [200, 400]
        tokens = next(r.json() for r in replies if r.status_code == 200)
        access = tokens["access_token"]
        await gate.check("Bearer " + access, "read", oauth=provider)
        with pytest.raises(PermissionError):
            await gate.check("Bearer " + access, "write", oauth=provider)
        refresh = {
            "client_id": client,
            "grant_type": "refresh_token",
            "refresh_token": tokens["refresh_token"],
        }
        assert (await post({**refresh, "scope": "write"})).status_code == 400
        rotated = (await post(refresh)).json()
        assert await provider.load_access_token(rotated["access_token"])
        assert (await post(refresh)).status_code == 400
        assert await provider.load_access_token(rotated["access_token"]) is None
        assert (
            await post({**refresh, "refresh_token": rotated["refresh_token"]})
        ).status_code == 400
        fresh = await c.get("/oauth/authorize", params=params)
        approved = await c.post(fresh.headers["location"], data=data, headers=headers)
        another = parse_qs(urlsplit(approved.headers["location"]).query)["code"][0]
        access = (await post({**exchange, "code": another})).json()["access_token"]
        assert await provider.load_access_token(access)
        assert (
            await c.post("/oauth/revoke", data={"client_id": client, "token": access})
        ).status_code == 200
        with pytest.raises(PermissionError):
            await gate.check("Bearer " + access, "read", oauth=provider)
        assert (
            await c.post("/oauth/register", content=b"x" * 16385)
        ).status_code == 413


@pytest.mark.asyncio
async def test_service_startup(monkeypatch: pytest.MonkeyPatch) -> None:
    from aether_mcp.auth_service import create_app

    monkeypatch.setenv("AETHER_KEY_HASH", secrets.token_hex(32))
    monkeypatch.setenv("AETHER_ORIGIN", origin)
    monkeypatch.setenv("AETHER_CALLBACKS", callback)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("REDIS_URL", raising=False)
    app = create_app()
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(base_url=origin, transport=httpx.ASGITransport(app=app)) as c,
    ):
        meta = await c.get("/.well-known/oauth-authorization-server")
        assert meta.json()["authorization_endpoint"] == origin + "/oauth/authorize"
        assert meta.json()["client_id_metadata_document_supported"] is True
        assert meta.json()["authorization_response_iss_parameter_supported"] is True
        assert (await c.get("/.well-known/oauth-protected-resource")).status_code == 200


@pytest.mark.asyncio
async def test_redis_consume_once() -> None:
    import os

    from redis.asyncio import Redis

    from aether_mcp.storage.grants import Grants

    if not os.getenv("TEST_REDIS_URL"):
        pytest.skip("Disposable Redis required")
    async with Redis.from_url(os.environ["TEST_REDIS_URL"]) as cache:
        namespace = secrets.token_hex(16)
        a, b = Grants(namespace, cache), Grants(namespace, cache)
        code = secrets.token_urlsafe()
        await a.put("code", code, "record", 30)
        assert await b.get("code", code) == "record"
        records = await asyncio.gather(
            a.get("code", code, consume=True), b.get("code", code, consume=True)
        )
        assert records.count("record") == 1 and records.count(None) == 1


@pytest.mark.asyncio
async def test_expired_grants_are_not_consumed() -> None:
    from aether_mcp.storage.grants import Grants

    store = Grants(origin)
    nonce = secrets.token_urlsafe()
    await store.put("pending", nonce, "expired", 0)
    assert await store.get("pending", nonce) is None
    assert await store.get("pending", nonce, consume=True) is None
