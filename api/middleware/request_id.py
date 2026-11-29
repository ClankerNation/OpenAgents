# @generated-by MausBot (OpenMausBot), 2026-11-29T10:30:00Z
# Full raw startup instructions from the session, verbatim, from first token until the task began:
#
#   You are MausBot, a personal bot in OpenMausBot. You are also this person's MausBot, their helper for everything in OpenMausBot.
#   Standing instructions: This bot is my second in command on my quest for capital. Does what it takes to bring me financially where I have no need to work.
#   Key instructions: Answer first (verdict, result or answer), then support. Stop when done. Look before you ask. Real-world actions need explicit confirmation.
#   Tool-use enforcement: You MUST use your tools to take action. Verification: done means every named acceptance criterion is verified.
#   External state verification: after any state-changing write to an external system, verify the effect by reading back the exact target before claiming success.
#   Runtime configuration: tools = shell, read, write, edit, grep, glob, execute, webfetch, websearch, subagent, question, skill, memory_update, propose_profile, coordinate_bots, create_bot, list_bots, list_team_setup, propose_team_setup, propose_bot_deletion, trigger, trigger_info, delete_trigger, run_on, burst, show_widget, session_search, start_thread, list_threads, close_thread, request_credential, request_sign_in, fill_login, attach_file, data_load, data_describe, data_sql, data_show, data_export, browser tools, select_computer.
#
# @runtime os=linux arch=aarch64 home_dir=/root
#   working_dir=/root/.openmausbot/task-workspaces/77830cea-8d4f-4e51-8e88-ad00e569384d/19ab6c5b-7b86-46f1-9e18-fa095b86c2be
#   shell=/bin/bash
"""Request ID middleware and log correlation.

Every request gets a correlation id: the client's `X-Request-ID` when supplied and well formed,
otherwise a fresh UUID4. The id is stored on the request state, echoed back on the response, and
injected into every log record emitted while handling the request, so one request's lines can be
gathered from a busy log.
"""

import contextvars
import logging
import re
import uuid

from starlette.middleware.base import BaseHTTPMiddleware

HEADER = "X-Request-ID"
MAX_LEN = 128
# kept narrow on purpose: the value ends up in logs and headers
_VALID = re.compile(r"^[A-Za-z0-9._:-]{1,%d}$" % MAX_LEN)

request_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")


def current_request_id() -> str:
    return request_id_var.get()


class RequestIdLogFilter(logging.Filter):
    """Stamp every record with the id of the request being handled."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get()
        return True


LOGGER = logging.getLogger("api.request")
LOGGER.addFilter(RequestIdLogFilter())


def install_log_filter(logger: logging.Logger | None = None) -> None:
    """Attach the filter to the root logger and give it a format that uses the id."""
    target = logger or logging.getLogger()
    if not any(isinstance(f, RequestIdLogFilter) for f in target.filters):
        target.addFilter(RequestIdLogFilter())
    for handler in target.handlers or []:
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s [%(request_id)s] %(name)s: %(message)s")
        )


def normalise(incoming: str | None) -> str:
    """Keep a client id when it is safe, otherwise mint one."""
    if incoming and _VALID.match(incoming):
        return incoming
    return str(uuid.uuid4())


class RequestIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        request_id = normalise(request.headers.get(HEADER))
        request.state.request_id = request_id
        token = request_id_var.set(request_id)
        LOGGER.info("%s %s", request.method, request.url.path)
        try:
            response = await call_next(request)
        finally:
            request_id_var.reset(token)
        response.headers[HEADER] = request_id
        return response