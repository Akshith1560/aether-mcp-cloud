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
from pydantic import AnyUrl, BaseModel

from aether_mcp.security.cimd import fetch_client_metadata, is_cimd_client_id
from aether_mcp.storage.grants import Grants


class Pending(BaseModel):
    client_id: str
    params: AuthorizationParams


class StoredGrant(BaseModel):
    client_id: str
    scopes: list[str]
    resource: str
    expires_at: int
    family: str
    deadline: int


class Provider(
    OAuthAuthorizationServerProvider[AuthorizationCode, RefreshToken, AccessToken]
):
    def __init__(
        self,
        store: Grants,
        origin: str,
        scopes: list[str],
        callbacks: frozenset[str],
        *,
        enable_legacy_dcr: bool = True,
        cimd_allowed_hosts: frozenset[str] = frozenset(),
    ):
        self.store = store
        self.origin = origin
        self.issuer = origin + "/oauth"
        self.resource = origin + "/mcp"
        self.scopes = scopes
        self.callbacks = callbacks
        self.enable_legacy_dcr = enable_legacy_dcr
        self.cimd_allowed_hosts = cimd_allowed_hosts

    async def register_client(self, client_info: Client) -> None:
        if not self.enable_legacy_dcr:
            raise RegistrationError(
                "invalid_client_metadata",
                "Dynamic Client Registration is disabled; use a Client ID Metadata Document.",
            )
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
        if raw:
            return Client.model_validate_json(raw)
        if not is_cimd_client_id(client_id):
            return None
        cached = await self.store.get("cimd", client_id)
        if cached:
            return Client.model_validate_json(cached)
        try:
            meta = await fetch_client_metadata(client_id, self.cimd_allowed_hosts)
        except (ValueError, TypeError):
            return None
        eligible = [u for u in meta.redirect_uris if u in self.callbacks]
        if not eligible:
            return None
        client = Client(
            client_id=meta.client_id,
            client_name=meta.client_name,
            redirect_uris=[AnyUrl(u) for u in eligible],
            token_endpoint_auth_method="none",
            grant_types=["authorization_code", "refresh_token"],
            response_types=["code"],
        )
        await self.store.put(
            "cimd", client_id, client.model_dump_json(), meta.ttl_seconds
        )
        return client

    async def authorize(self, client: Client, params: AuthorizationParams) -> str:
        if params.resource not in (None, self.resource):
            raise AuthorizeError("invalid_target")
        client_uris = {str(u) for u in (client.redirect_uris or [])}
        if (
            str(params.redirect_uri) not in self.callbacks
            or str(params.redirect_uri) not in client_uris
        ):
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
                callback, error="access_denied", state=params.state, iss=self.issuer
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
        return construct_redirect_uri(
            callback, code=code, state=params.state, iss=self.issuer
        )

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
        family = secrets.token_urlsafe(32)
        deadline = int(time.time()) + 86400
        await self.store.put("family", family, client.client_id, 86400)
        return await self._issue(
            client.client_id, authorization_code.scopes, family, deadline
        )

    async def _issue(
        self, client_id: str, scopes: list[str], family: str, deadline: int
    ) -> OAuthToken:
        if not set(scopes) <= set(self.scopes):
            raise TokenError("invalid_scope")
        now = int(time.time())
        remaining = deadline - now
        if remaining <= 0:
            raise TokenError("invalid_grant")
        lifetime = min(900, remaining)
        access = secrets.token_urlsafe(32)
        refresh = secrets.token_urlsafe(48)
        for kind, secret, ttl in [
            ("access", access, lifetime),
            ("refresh", refresh, remaining),
        ]:
            record = StoredGrant(
                family=family,
                deadline=deadline,
                scopes=scopes,
                client_id=client_id,
                resource=self.resource,
                expires_at=now + ttl,
            )
            await self.store.put(kind, secret, record.model_dump_json(), ttl)
        # Retain the mapping until expiry so a second redemption revokes
        # every descendant, even if another replica processed the first.
        await self.store.put("ticket", refresh, "unused", remaining)
        return OAuthToken(
            access_token=access,
            refresh_token=refresh,
            expires_in=lifetime,
            scope=" ".join(scopes),
        )

    async def _lookup(self, kind: str, token: str) -> StoredGrant | None:
        raw = await self.store.get(kind, token)
        if not raw:
            return None
        grant = StoredGrant.model_validate_json(raw)
        if (
            grant.resource != self.resource
            or grant.expires_at <= time.time()
            or not set(grant.scopes) <= set(self.scopes)
            or await self.store.get("family", grant.family) != grant.client_id
        ):
            return None
        return grant

    async def load_access_token(self, token: str) -> AccessToken | None:
        grant = await self._lookup("access", token)
        if not grant:
            return None
        return AccessToken(
            token=token,
            client_id=grant.client_id,
            scopes=grant.scopes,
            resource=grant.resource,
            expires_at=grant.expires_at,
        )

    async def load_refresh_token(
        self, client: Client, refresh_token: str
    ) -> RefreshToken | None:
        grant = await self._lookup("refresh", refresh_token)
        if not grant or client.client_id != grant.client_id:
            return None
        return RefreshToken(
            token=refresh_token,
            client_id=grant.client_id,
            scopes=grant.scopes,
            resource=grant.resource,
            expires_at=grant.expires_at,
        )

    async def exchange_refresh_token(
        self, client: Client, refresh_token: RefreshToken, scopes: list[str]
    ) -> OAuthToken:
        grant = await self._lookup("refresh", refresh_token.token)
        if (
            not grant
            or grant.client_id != client.client_id
            or not set(scopes) <= set(grant.scopes)
        ):
            raise TokenError("invalid_grant")
        if not await self.store.get("ticket", refresh_token.token, consume=True):
            await self.store.get("family", grant.family, consume=True)
            raise TokenError("invalid_grant")
        return await self._issue(client.client_id, scopes, grant.family, grant.deadline)

    async def revoke_token(self, token: AccessToken | RefreshToken) -> None:
        grant = await self._lookup(
            "access" if isinstance(token, AccessToken) else "refresh", token.token
        )
        if grant and grant.client_id == token.client_id:
            await self.store.get("family", grant.family, consume=True)
