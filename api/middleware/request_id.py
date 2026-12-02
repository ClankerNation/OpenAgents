"""Request ID middleware for the OpenAgents API.

Assigns a unique request ID to every incoming request, echoes it back
via the ``X-Request-ID`` response header, and includes it in log
messages so logs for a single request can be correlated.

A client-provided ``X-Request-ID`` header is preserved (for distributed
tracing) when it is present and valid; otherwise a fresh UUID is
generated. An ID is valid when it is 1-128 characters long and contains
only letters, digits, ``-``, ``_``, ``:`` and ``.``.
"""

import logging
import re
import time
import uuid

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

logger = logging.getLogger("openagents.api.request_id")

REQUEST_ID_HEADER = "X-Request-ID"

_MAX_ID_LENGTH = 128
_VALID_ID_RE = re.compile(r"^[A-Za-z0-9\-_:.]+$")


def _is_valid_request_id(value: str) -> bool:
    return bool(value) and len(value) <= _MAX_ID_LENGTH and bool(_VALID_ID_RE.match(value))


def _resolve_request_id(request: Request) -> str:
    client_id = request.headers.get(REQUEST_ID_HEADER)
    if client_id is not None:
        if _is_valid_request_id(client_id):
            return client_id
        logger.warning(
            "Ignoring invalid client-provided %s header value; generating a new request ID",
            REQUEST_ID_HEADER,
        )
    return str(uuid.uuid4())


class RequestIDMiddleware(BaseHTTPMiddleware):
    """Assign a request ID, log the request with it, and set the response header."""

    async def dispatch(self, request: Request, call_next):
        request_id = _resolve_request_id(request)
        request.state.request_id = request_id

        start = time.monotonic()
        logger.info(
            "request started request_id=%s method=%s path=%s",
            request_id,
            request.method,
            request.url.path,
        )
        try:
            response = await call_next(request)
        except Exception:
            logger.exception(
                "request failed request_id=%s method=%s path=%s",
                request_id,
                request.method,
                request.url.path,
            )
            response = JSONResponse(
                status_code=500,
                content={"detail": "Internal Server Error"},
            )
        duration_ms = (time.monotonic() - start) * 1000
        logger.info(
            "request completed request_id=%s method=%s path=%s status_code=%s duration_ms=%.1f",
            request_id,
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
        )
        response.headers[REQUEST_ID_HEADER] = request_id
        return response
