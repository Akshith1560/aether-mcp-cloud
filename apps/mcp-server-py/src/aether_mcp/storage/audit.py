"""Emit only fixed decision metadata to a cloud log collector."""

import json
import sys
from datetime import UTC, datetime
from typing import Literal, TextIO
from uuid import UUID

from aether_mcp.config import Scope

Decision = Literal["allowed", "denied", "rate_limited"]


class Audit:
    def __init__(self, stream: TextIO | None = None):
        self.stream = stream if stream is not None else sys.stderr

    def record(self, request_id: UUID, scope: Scope, decision: Decision) -> None:
        if (
            scope not in ("read", "write", "admin")
            or decision not in ("allowed", "denied", "rate_limited")
            or not isinstance(request_id, UUID)
        ):
            raise ValueError("Invalid audit metadata")
        event = {
            "time": datetime.now(UTC).isoformat(),
            "request_id": str(request_id),
            "scope": scope,
            "decision": decision,
        }
        self.stream.write(json.dumps(event) + "\n")
        self.stream.flush()

    def tool_event(
        self,
        request_id: UUID,
        tool: str,
        caller: str,
        arguments: str,
        status: str,
        duration_ms: float,
    ) -> None:
        """Record completion metadata. Fingerprints are process-local keyed digests."""
        event = {
            "time": datetime.now(UTC).isoformat(),
            "request_id": str(request_id),
            "tool": tool,
            "caller": caller,
            "arguments_hash": arguments,
            "status": status,
            "duration_ms": duration_ms,
        }
        self.stream.write(json.dumps(event, allow_nan=False) + "\n")
        self.stream.flush()
