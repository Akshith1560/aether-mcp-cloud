"""Canonical connector response-contract validation with synthetic fixtures.

Every case exercises pure contract functions against in-memory payloads. No live
network calls are made.
"""

import pytest

from aether_mcp.tools.response_contracts import (
    ConnectorError,
    ErrorCode,
    reject_partial_failure,
    require_object,
    require_records,
)


def test_connector_error_carries_code() -> None:
    exc = ConnectorError("SCHEMA_MISMATCH")
    assert exc.code == "SCHEMA_MISMATCH"
    assert str(exc) == "SCHEMA_MISMATCH"


@pytest.mark.parametrize(
    "code", ["SCHEMA_MISMATCH", "IDENTIFIER_MISSING", "AUTHORIZATION_DENIED"]
)
def test_connector_error_codes_are_valid(code: ErrorCode) -> None:
    assert ConnectorError(code).code == code


def test_require_object_accepts_valid_object() -> None:
    assert require_object({"id": 1, "name": "a"}) == {"id": 1, "name": "a"}


def test_require_object_enforces_required_fields() -> None:
    assert require_object({"id": 1}, required=("id",)) == {"id": 1}
    with pytest.raises(ConnectorError) as exc:
        require_object({"name": "a"}, required=("id",))
    assert exc.value.code == "SCHEMA_MISMATCH"


@pytest.mark.parametrize(
    "payload",
    [
        None,
        "string",
        ["list"],
        42,
        {"id": 1, 2: "non-string key"},
    ],
)
def test_require_object_rejects_non_object(payload: object) -> None:
    with pytest.raises(ConnectorError) as exc:
        require_object(payload)
    assert exc.value.code == "SCHEMA_MISMATCH"


def test_require_object_rejects_invalid_identifier() -> None:
    with pytest.raises(ConnectorError) as exc:
        require_object({"id": ""}, identifier="id")
    assert exc.value.code == "IDENTIFIER_MISSING"


def test_require_records_accepts_unique_records() -> None:
    records = require_records([{"id": 1}, {"id": 2}], identifier="id")
    assert records == [{"id": 1}, {"id": 2}]


def test_require_records_allows_empty_when_permitted() -> None:
    assert require_records([], identifier="id", allow_empty=True) == []


@pytest.mark.parametrize(
    "payload, code",
    [
        ("not a list", "SCHEMA_MISMATCH"),
        ({"id": 1}, "SCHEMA_MISMATCH"),
        ([{"name": "a"}], "IDENTIFIER_MISSING"),
        ([{"id": ""}], "IDENTIFIER_MISSING"),
        ([{"id": 1}, {"id": 1}], "IDENTIFIER_AMBIGUOUS"),
        ([{"id": True}], "IDENTIFIER_MISSING"),
    ],
)
def test_require_records_rejects_invalid_lists(
    payload: object, code: ErrorCode
) -> None:
    with pytest.raises(ConnectorError) as exc:
        require_records(payload, identifier="id")
    assert exc.value.code == code


def test_require_records_rejects_empty_without_allow_empty() -> None:
    with pytest.raises(ConnectorError) as exc:
        require_records([], identifier="id")
    assert exc.value.code == "SCHEMA_MISMATCH"


def test_reject_partial_failure_allows_clean_payload() -> None:
    reject_partial_failure({"data": {"id": 1}})
    reject_partial_failure({"errors": []})
    reject_partial_failure([1, 2, 3])


@pytest.mark.parametrize(
    "payload, code",
    [
        ({"errors": "not a list"}, "SCHEMA_MISMATCH"),
        ({"errors": [{"message": "boom"}]}, "TRANSIENT_FAILURE"),
    ],
)
def test_reject_partial_failure_rejects_errors(
    payload: object, code: ErrorCode
) -> None:
    with pytest.raises(ConnectorError) as exc:
        reject_partial_failure(payload)
    assert exc.value.code == code
