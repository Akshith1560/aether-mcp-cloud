import hashlib
import hmac

from aether_mcp.config import Scope, Settings


def authorize(header: str, required: Scope, settings: Settings) -> None:
    scheme, _, token = header.partition(" ")
    digest = hashlib.sha256(token.encode()).hexdigest()
    if (
        scheme.lower() != "bearer"
        or not token
        or not hmac.compare_digest(digest, settings.key_hash)
    ):
        raise PermissionError("Invalid credentials")
    if required not in settings.scopes.split(","):
        raise PermissionError("Missing scope")
