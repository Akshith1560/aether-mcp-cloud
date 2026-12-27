"""Small, explicit contracts for untrusted connector responses."""

from typing import Literal

ErrorCode = Literal[
    "SCHEMA_MISMATCH",
    "IDENTIFIER_MISSING",
    "IDENTIFIER_AMBIGUOUS",
    "AUTHORIZATION_DENIED",
    "RATE_LIMITED",
    "TRANSIENT_FAILURE",
]


class ConnectorError(RuntimeError):
    """A safe connector failure with a stable, non-sensitive classification."""

    def __init__(self, code: ErrorCode):
        self.code = code
        super().__init__(code)


def require_object(
    payload: object, *, required: tuple[str, ...] = (), identifier: str | None = None
) -> dict[str, object]:
    """Require an object and its contract fields without echoing upstream values."""
    if not isinstance(payload, dict) or any(
        not isinstance(key, str) for key in payload
    ):
        raise ConnectorError("SCHEMA_MISMATCH")
    if identifier is not None and not _valid_identifier(payload.get(identifier)):
        raise ConnectorError("IDENTIFIER_MISSING")
    if any(key not in payload for key in required):
        raise ConnectorError("SCHEMA_MISMATCH")
    return payload


def require_records(
    payload: object, *, identifier: str, allow_empty: bool = False
) -> list[dict[str, object]]:
    """Require a homogeneous record list with unique, non-empty identifiers."""
    if not isinstance(payload, list) or any(
        not isinstance(item, dict) for item in payload
    ):
        raise ConnectorError("SCHEMA_MISMATCH")
    if not payload and not allow_empty:
        raise ConnectorError("SCHEMA_MISMATCH")

    records = payload
    seen: set[str | int] = set()
    for record in records:
        value = record.get(identifier)
        if not _valid_identifier(value):
            raise ConnectorError("IDENTIFIER_MISSING")
        if value in seen:
            raise ConnectorError("IDENTIFIER_AMBIGUOUS")
        seen.add(value)
    return records


def reject_partial_failure(payload: object) -> None:
    """Reject GraphQL-style partial success instead of returning incomplete data."""
    if isinstance(payload, dict) and "errors" in payload:
        errors = payload["errors"]
        if not isinstance(errors, list):
            raise ConnectorError("SCHEMA_MISMATCH")
        if errors:
            raise ConnectorError("TRANSIENT_FAILURE")


def _valid_identifier(value: object) -> bool:
    return (isinstance(value, str) and bool(value.strip())) or (
        isinstance(value, int) and not isinstance(value, bool)
    )
