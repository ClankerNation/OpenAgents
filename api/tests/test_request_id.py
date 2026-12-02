"""Tests for the X-Request-ID middleware (issue #178).

Covers: every response carries an X-Request-ID header, a valid
client-provided ID is preserved, invalid client IDs are replaced with a
generated UUID, log output includes the request ID, and IDs are unique
across requests.
"""

import logging
import uuid

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from api.main import app
from api.middleware.request_id import REQUEST_ID_HEADER, RequestIDMiddleware

client = TestClient(app, raise_server_exceptions=False)


def test_response_has_request_id_header():
    response = client.get("/health")
    assert response.status_code == 200
    request_id = response.headers.get(REQUEST_ID_HEADER)
    assert request_id, "X-Request-ID header missing from response"


def test_generated_request_id_is_uuid():
    response = client.get("/health")
    request_id = response.headers[REQUEST_ID_HEADER]
    # Must parse as a UUID (generated IDs are uuid4 strings).
    assert uuid.UUID(request_id).version == 4


def test_client_provided_request_id_preserved():
    client_id = "trace-abc-123"
    response = client.get("/health", headers={REQUEST_ID_HEADER: client_id})
    assert response.status_code == 200
    assert response.headers[REQUEST_ID_HEADER] == client_id


def test_invalid_client_request_id_replaced():
    # IDs with whitespace / control characters are not valid tracing IDs.
    response = client.get("/health", headers={REQUEST_ID_HEADER: "bad id\nwith newline"})
    assert response.status_code == 200
    request_id = response.headers[REQUEST_ID_HEADER]
    assert request_id != "bad id\nwith newline"
    uuid.UUID(request_id)  # replacement must be a generated UUID

    # Over-long IDs are also replaced.
    response = client.get("/health", headers={REQUEST_ID_HEADER: "x" * 200})
    assert response.headers[REQUEST_ID_HEADER] != "x" * 200
    uuid.UUID(response.headers[REQUEST_ID_HEADER])


def test_request_ids_unique_across_requests():
    ids = {client.get("/health").headers[REQUEST_ID_HEADER] for _ in range(20)}
    assert len(ids) == 20


def test_request_id_on_error_response():
    response = client.get("/agents/does-not-exist")
    assert response.status_code == 404
    assert response.headers.get(REQUEST_ID_HEADER), (
        "X-Request-ID header missing from error response"
    )
    uuid.UUID(response.headers[REQUEST_ID_HEADER])


def test_log_output_includes_request_id(caplog):
    client_id = "trace-log-check-42"
    with caplog.at_level(logging.INFO, logger="openagents.api.request_id"):
        response = client.get("/health", headers={REQUEST_ID_HEADER: client_id})
    assert response.status_code == 200
    assert client_id in caplog.text
    assert "request_id=" in caplog.text


def test_request_id_available_on_request_state():
    probe = FastAPI()
    probe.add_middleware(RequestIDMiddleware)

    @probe.get("/echo-id")
    async def echo_id(request: Request):
        return {"request_id": request.state.request_id}

    probe_client = TestClient(probe, raise_server_exceptions=False)
    response = probe_client.get("/echo-id", headers={REQUEST_ID_HEADER: "state-check-1"})
    assert response.status_code == 200
    assert response.json()["request_id"] == "state-check-1"
    assert response.headers[REQUEST_ID_HEADER] == "state-check-1"
