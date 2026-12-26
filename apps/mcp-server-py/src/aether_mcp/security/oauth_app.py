"""Single-owner authorization server. Only explicitly configured callbacks are eligible."""

import hashlib
import hmac
import html
import json
import re
from urllib.parse import parse_qs, urlsplit

from mcp.server.auth.routes import create_auth_routes, create_protected_resource_routes
from mcp.server.auth.settings import ClientRegistrationOptions, RevocationOptions
from pydantic import AnyHttpUrl
from redis.asyncio import Redis
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from starlette.routing import BaseRoute, Route
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from aether_mcp.config import Settings
from aether_mcp.security.oauth import Pending, Provider
from aether_mcp.storage.grants import Grants


def provider_for(
    settings: Settings, origin: str, callbacks: list[str], cache: Redis | None = None
) -> Provider:
    root = AnyHttpUrl(origin)
    if (
        root.scheme != "https"
        or root.path not in (None, "/")
        or root.query is not None
        or root.fragment is not None
        or root.username is not None
        or root.password is not None
    ):
        raise ValueError("OAuth requires an HTTPS origin")
    allowed = set()
    for value in callbacks:
        uri = AnyHttpUrl(value)
        if (
            (uri.scheme != "https" and uri.host not in {"127.0.0.1", "[::1]"})
            or uri.fragment is not None
            or uri.query is not None
            or uri.username is not None
            or uri.password is not None
        ):
            raise ValueError("Invalid OAuth callback")
        allowed.add(str(uri))
    if not allowed or (settings.redis_url is not None and cache is None):
        raise ValueError("Configure callbacks and the requested storage")
    base = str(root).rstrip("/")
    store = Grants(
        base + "|" + settings.key_hash + "|" + ",".join(sorted(allowed)), cache
    )
    cimd_hosts = frozenset(
        h.strip().lower() for h in settings.cimd_allowed_hosts.split(",") if h.strip()
    )
    return Provider(
        store,
        base,
        settings.scopes.split(","),
        frozenset(allowed),
        enable_legacy_dcr=settings.enable_legacy_dcr,
        cimd_allowed_hosts=cimd_hosts,
    )


class Limits:
    """Bound request bodies before parsing, including chunked forms."""

    def __init__(self, app: ASGIApp, resource: str):
        self.app = app
        self.resource = resource

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        body = bytearray()
        while True:
            msg = await receive()
            if msg["type"] == "http.disconnect":
                return
            body.extend(msg.get("body", b""))
            if len(body) > 16384:
                return await Response(status_code=413)(scope, receive, send)
            if not msg.get("more_body"):
                break
        if scope["path"].endswith("/token"):
            if (
                Request(scope).headers.get("content-type", "").split(";")[0].lower()
                != "application/x-www-form-urlencoded"
            ):
                return await JSONResponse({"error": "invalid_request"}, 400)(
                    scope, receive, send
                )
            form = parse_qs(body.decode("utf8", "replace"), keep_blank_values=True)
            verifier = form.get("code_verifier", [""])[0]
            if form.get("resource", [self.resource]) != [self.resource]:
                return await JSONResponse({"error": "invalid_target"}, 400)(
                    scope, receive, send
                )
            if any(len(v) > 1 for v in form.values()) or (
                form.get("grant_type") == ["authorization_code"]
                and not re.fullmatch(r"[A-Za-z0-9._~-]{43,128}", verifier)
            ):
                return await JSONResponse({"error": "invalid_request"}, 400)(
                    scope, receive, send
                )

        sent = False

        async def replay() -> dict[str, object]:
            nonlocal sent
            if sent:
                return dict(await receive())
            sent = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, replay, send)


class _AugmentedMetadata:
    """Advertise MCP 2026-07-28 CIMD and RFC 9207 iss support on AS discovery responses."""

    def __init__(self, inner: ASGIApp) -> None:
        self.inner = inner

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] != "GET":
            await self.inner(scope, receive, send)
            return
        status_code = 200
        raw_headers: list[tuple[bytes, bytes]] = []
        chunks: list[bytes] = []

        async def capture(message: Message) -> None:
            nonlocal status_code, raw_headers
            if message["type"] == "http.response.start":
                status_code = int(message["status"])
                raw_headers = list(message.get("headers", []))
            elif message["type"] == "http.response.body":
                chunks.append(bytes(message.get("body", b"")))

        await self.inner(scope, receive, capture)
        body = b"".join(chunks)
        if status_code == 200:
            try:
                payload = json.loads(body.decode("utf-8"))
                if isinstance(payload, dict):
                    payload["client_id_metadata_document_supported"] = True
                    payload["authorization_response_iss_parameter_supported"] = True
                    body = json.dumps(payload).encode("utf-8")
                    raw_headers = [
                        (k, v) for k, v in raw_headers if k.lower() != b"content-length"
                    ]
                    raw_headers.append(
                        (b"content-length", str(len(body)).encode("ascii"))
                    )
            except (UnicodeDecodeError, json.JSONDecodeError):
                pass
        await send(
            {
                "type": "http.response.start",
                "status": status_code,
                "headers": raw_headers,
            }
        )
        await send({"type": "http.response.body", "body": body, "more_body": False})


def authorization_app(provider: Provider, settings: Settings) -> ASGIApp:
    issuer = AnyHttpUrl(provider.origin + "/oauth")
    routes: list[BaseRoute] = []
    for route in create_auth_routes(
        provider,
        issuer,
        client_registration_options=ClientRegistrationOptions(
            enabled=settings.enable_legacy_dcr,
            valid_scopes=provider.scopes,
            default_scopes=provider.scopes[:1],
        ),
        revocation_options=RevocationOptions(enabled=True),
    ):
        target_app: ASGIApp = (
            _AugmentedMetadata(route.app)
            if route.path.startswith("/.well-known/oauth-authorization-server")
            else route.app
        )
        if route.path.startswith("/.well-known"):
            routes.append(Route(route.path, target_app, methods=route.methods))
        routes.append(
            Route(
                route.path + "/oauth"
                if route.path.startswith("/.well-known")
                else "/oauth" + route.path,
                target_app,
                methods=route.methods,
            )
        )
    for route in create_protected_resource_routes(
        AnyHttpUrl(provider.resource), [issuer], provider.scopes, settings.name
    ):
        routes.append(route)
        if route.path != "/.well-known/oauth-protected-resource":
            routes.append(
                Route(
                    "/.well-known/oauth-protected-resource",
                    route.app,
                    methods=route.methods,
                )
            )

    async def consent(request: Request) -> Response:
        nonce = request.query_params.get("nonce", "")
        if not re.fullmatch("[A-Za-z0-9_-]{43}", nonce):
            return Response(status_code=400)
        headers = {
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
        }
        if request.method == "GET":
            raw = await provider.store.get("pending", nonce)
            if not raw:
                return Response(status_code=410)
            pending = Pending.model_validate_json(raw)
            uri = urlsplit(str(pending.params.redirect_uri))
            headers["Content-Security-Policy"] += f" {uri.scheme}://{uri.netloc}"
            target = html.escape(str(pending.params.redirect_uri))
            scopes = html.escape(", ".join(pending.params.scopes or []))
            return HTMLResponse(
                f"""<!doctype html><html lang="en"><meta name="viewport" content="width=device-width, initial-scale=1">
            <title>Approve client access</title><main><h1>Approve client access</h1>
            <p>Client ID <code>{html.escape(pending.client_id)}</code></p>
            <p>Client Host <strong>{html.escape(urlsplit(pending.client_id).hostname or "pre-registered")}</strong></p>
            <p>Callback Host <strong>{html.escape(uri.hostname or "")}</strong> (<code>{target}</code>)</p>
            <p>Permissions <strong>{scopes}</strong></p>
            <p>Approve only a connection you started. Enter the server owner's key to approve.</p>
            <form method="post"><label>Owner key <input name="key" type="password" autocomplete="off"></label>
            <button name="decision" value="deny">Deny</button><button name="decision" value="approve">Approve</button></form></main></html>""",
                headers=headers,
            )
        if (
            request.headers.get("origin") != provider.origin
            or request.headers.get("content-type", "").split(";")[0]
            != "application/x-www-form-urlencoded"
        ):
            return Response(status_code=403)
        form = await request.form()
        approved = form.get("decision") == "approve"
        key = form.get("key")
        if approved and (
            not isinstance(key, str)
            or not key
            or not hmac.compare_digest(
                hashlib.sha256(key.encode()).hexdigest(), settings.key_hash
            )
        ):
            return Response(status_code=403)
        redirect = await provider.decide(nonce, approved)
        if not redirect:
            return Response(status_code=410)
        return RedirectResponse(
            redirect,
            status_code=303,
            headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"},
        )

    routes.append(Route("/oauth/consent", consent, methods=["GET", "POST"]))
    return Limits(Starlette(routes=routes), provider.resource)
