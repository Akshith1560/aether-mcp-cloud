"""Shared tool validation, authorization, result serialization and audit policy."""

import hmac
import re
import secrets
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from time import perf_counter
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, ValidationError
from pydantic_core import to_jsonable_python

from aether_mcp.config import Scope
from aether_mcp.security.gate import Gate, RateLimited
from aether_mcp.security.oauth import Provider
from aether_mcp.tools.response_contracts import ConnectorError


class Arguments(BaseModel):
    model_config = ConfigDict(
        extra="forbid", strict=True, hide_input_in_errors=True, allow_inf_nan=False
    )


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    scope: Scope
    schema: type[BaseModel]
    call: Callable[[object], Awaitable[object]]


class Registry:
    def __init__(self, gate: Gate, oauth: Provider | None = None):
        self.gate = gate
        self.oauth = oauth
        self.tools: dict[str, Tool] = {}
        self._audit_key = secrets.token_bytes(32)

    def add[T: BaseModel](
        self,
        name: str,
        scope: Scope,
        schema: type[T],
        handler: Callable[[T], Awaitable[object]],
    ) -> None:
        if (
            name in self.tools
            or not re.fullmatch("[a-z][a-z0-9_]{0,63}", name)
            or not handler.__doc__
            or scope not in ("read", "write", "admin")
        ):
            raise ValueError("Invalid or duplicate tool")

        async def invoke(raw: object) -> object:
            return await handler(schema.model_validate(raw, strict=True))

        self.tools[name] = Tool(name, handler.__doc__.strip(), scope, schema, invoke)

    def _digest(self, value: str) -> str:
        return hmac.new(self._audit_key, value.encode(), "sha256").hexdigest()

    async def run(
        self, name: str, arguments: dict[str, object], header: str
    ) -> dict[str, object]:
        """Dispatch only registered operations. Raw inputs and exceptions never enter logs."""
        from json import dumps

        started = perf_counter()
        request_id = uuid4()
        tool = self.tools.get(name)
        outcome = "unknown_tool"
        data: object = None
        fingerprint = ""
        if tool is not None:
            outcome = "unavailable"
            try:
                await self.gate.check_request(
                    request_id, header, tool.scope, oauth=self.oauth
                )
            except PermissionError:
                outcome = "AUTHORIZATION_DENIED"
            except RateLimited:
                outcome = "RATE_LIMITED"
            except Exception:  # noqa: BLE001 - boundary must never disclose provider errors
                outcome = "TRANSIENT_FAILURE"
            else:
                try:
                    fingerprint = self._digest(
                        dumps(arguments, sort_keys=True, allow_nan=False)
                    )
                    data = to_jsonable_python(await tool.call(arguments))
                    outcome = "ok"
                except (ValidationError, ValueError):
                    outcome = "invalid_arguments"
                except ConnectorError as exc:
                    # Connector failures classify into stable, non-sensitive outcomes.
                    outcome = exc.code
                except Exception:  # noqa: BLE001 - boundary must never disclose provider errors
                    outcome = "failed"
        duration = round((perf_counter() - started) * 1000, 3)
        meta = {"request_id": str(request_id), "duration_ms": duration}
        self.gate.audit.tool_event(
            request_id,
            tool.name if tool else "unknown",
            self._digest(header),
            fingerprint,
            outcome,
            duration,
        )
        if outcome != "ok":
            return {"ok": False, "error": outcome, "meta": meta}
        return {"ok": True, "data": data, "meta": meta}
