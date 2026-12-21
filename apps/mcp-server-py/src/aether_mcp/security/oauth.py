import re
import secrets
import time

from mcp.server.auth.provider import (
    AccessToken,
    AuthorizationCode,
    AuthorizationParams,
    AuthorizeError,
    OAuthAuthorizationServerProvider,
    RefreshToken,
    RegistrationError,
    TokenError,
    construct_redirect_uri,
)
from mcp.shared.auth import OAuthClientInformationFull as Client
from mcp.shared.auth import OAuthToken
from pydantic import BaseModel

from aether_mcp.storage.grants import Grants


class Pending(BaseModel):
    client_id: str
    params: AuthorizationParams


class Provider(
    OAuthAuthorizationServerProvider[AuthorizationCode, RefreshToken, AccessToken]
):
    def __init__(
        self, store: Grants, origin: str, scopes: list[str], callbacks: frozenset[str]
    ):
        self.store = store
        self.origin = origin
        self.resource = origin + "/mcp"
        self.scopes = scopes
        self.callbacks = callbacks

    async def register_client(self, client_info: Client) -> None:
        if (
            client_info.token_endpoint_auth_method != "none"
            or client_info.client_secret
        ):
            raise RegistrationError(
                "invalid_client_metadata", "Only public PKCE clients are supported"
            )
        if not client_info.redirect_uris or any(
            str(uri) not in self.callbacks for uri in client_info.redirect_uris
        ):
            raise RegistrationError("invalid_redirect_uri", "Use a configured callback")
        await self.store.put(
            "client", client_info.client_id, client_info.model_dump_json(), 30 * 86400
        )

    async def get_client(self, client_id: str) -> Client | None:
        raw = await self.store.get("client", client_id)
        return Client.model_validate_json(raw) if raw else None

    async def authorize(self, client: Client, params: AuthorizationParams) -> str:
        if params.resource not in (None, self.resource):
            raise AuthorizeError("invalid_target")
        if str(params.redirect_uri) not in self.callbacks:
            raise AuthorizeError("access_denied")
        if not re.fullmatch(r"[\w-]{43}", params.code_challenge, re.ASCII):
            raise AuthorizeError("invalid_request")
        params.scopes = params.scopes or ["read"]
        if not set(params.scopes) <= set(self.scopes):
            raise AuthorizeError("invalid_scope")
        nonce = secrets.token_urlsafe(32)
        await self.store.put(
            "pending",
            nonce,
            Pending(client_id=client.client_id, params=params).model_dump_json(),
            300,
        )
        return self.origin + "/oauth/consent?nonce=" + nonce

    async def decide(self, nonce: str, approved: bool) -> str | None:
        raw = await self.store.get("pending", nonce, consume=True)
        if not raw:
            return None
        pending = Pending.model_validate_json(raw)
        params = pending.params
        callback = str(params.redirect_uri)
        if callback not in self.callbacks:
            return None
        if not approved:
            return construct_redirect_uri(
                callback, error="access_denied", state=params.state
            )
        code = secrets.token_urlsafe(32)
        grant = AuthorizationCode(
            code=code,
            client_id=pending.client_id,
            scopes=params.scopes or [],
            expires_at=time.time() + 60,
            code_challenge=params.code_challenge,
            redirect_uri=params.redirect_uri,
            redirect_uri_provided_explicitly=params.redirect_uri_provided_explicitly,
            resource=self.resource,
        )
        await self.store.put(
            "code", code, grant.model_copy(update={"code": ""}).model_dump_json(), 60
        )
        return construct_redirect_uri(callback, code=code, state=params.state)

    async def load_authorization_code(
        self, client: Client, authorization_code: str
    ) -> AuthorizationCode | None:
        raw = await self.store.get("code", authorization_code)
        if not raw:
            return None
        grant = AuthorizationCode.model_validate_json(raw)
        return (
            grant.model_copy(update={"code": authorization_code})
            if grant.client_id == client.client_id
            else None
        )

    async def exchange_authorization_code(
        self, client: Client, authorization_code: AuthorizationCode
    ) -> OAuthToken:
        if (
            authorization_code.client_id != client.client_id
            or authorization_code.expires_at <= time.time()
            or not await self.store.get("code", authorization_code.code, consume=True)
        ):
            raise TokenError("invalid_grant")
        return await self.issue(client.client_id, authorization_code.scopes)

    async def issue(self, client_id: str, scopes: list[str]) -> OAuthToken:
        if not set(scopes) <= set(self.scopes):
            raise TokenError("invalid_scope")
        now = int(time.time())
        access = secrets.token_urlsafe(32)
        refresh = secrets.token_urlsafe(48)
        for kind, secret, ttl in [("access", access, 900), ("refresh", refresh, 86400)]:
            record = AccessToken(
                token="",
                scopes=scopes,
                client_id=client_id,
                resource=self.resource,
                expires_at=now + ttl,
            )
            await self.store.put(kind, secret, record.model_dump_json(), ttl)
        return OAuthToken(
            access_token=access,
            refresh_token=refresh,
            expires_in=900,
            scope=" ".join(scopes),
        )

    async def load_access_token(self, token: str) -> AccessToken | None:
        raw = await self.store.get("access", token)
        if not raw:
            return None
        access = AccessToken.model_validate_json(raw)
        if (
            access.resource != self.resource
            or (access.expires_at or 0) <= time.time()
            or not set(access.scopes) <= set(self.scopes)
        ):
            return None
        return access.model_copy(update={"token": token})

    async def load_refresh_token(
        self, client: Client, refresh_token: str
    ) -> RefreshToken | None:
        raw = await self.store.get("refresh", refresh_token)
        if not raw:
            return None
        saved = RefreshToken.model_validate_json(raw)
        if saved.client_id != client.client_id or saved.resource != self.resource:
            return None
        return saved.model_copy(update={"token": refresh_token})

    async def exchange_refresh_token(
        self, client: Client, refresh_token: RefreshToken, scopes: list[str]
    ) -> OAuthToken:
        if (
            refresh_token.client_id != client.client_id
            or not set(scopes) <= set(refresh_token.scopes)
            or not await self.store.get("refresh", refresh_token.token, consume=True)
        ):
            raise TokenError("invalid_grant")
        return await self.issue(client.client_id, scopes)

    async def revoke_token(self, token: AccessToken | RefreshToken) -> None:
        await self.store.get(
            "access" if isinstance(token, AccessToken) else "refresh",
            token.token,
            consume=True,
        )
