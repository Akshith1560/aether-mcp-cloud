from uuid import UUID, uuid4

from aether_mcp.config import Scope, Settings
from aether_mcp.security.auth import authorize
from aether_mcp.security.rate_limit import Window
from aether_mcp.storage.audit import Audit


class RateLimited(Exception):
    pass


class Gate:
    """Share one gate across requests for the configured key in this process."""

    def __init__(self, settings: Settings, audit: Audit):
        self.settings = settings
        self.audit = audit
        self.window = Window(settings.rate_limit)

    def check(self, header: str, required: Scope) -> UUID:
        request_id = uuid4()
        try:
            authorize(header, required, self.settings)
        except PermissionError:
            self.audit.record(request_id, required, "denied")
            raise
        if not self.window.allow():
            self.audit.record(request_id, required, "rate_limited")
            raise RateLimited("Request limit reached")
        self.audit.record(request_id, required, "allowed")
        return request_id
