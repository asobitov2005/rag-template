"""Global exception handlers for the FastAPI app.

Translates internal exceptions raised by services into HTTP responses with
machine-readable error codes so callers (other microservices) can branch on
them rather than parsing tracebacks.
"""

from collections.abc import Awaitable, Callable

import aio_pika.exceptions
import structlog
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.core.exceptions import BadRequestError

logger = structlog.get_logger(__name__)


def _error_response(
    *,
    status_code: int,
    code: str,
    message: str,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message}},
    )


async def _value_error_handler(_: Request, exc: Exception) -> JSONResponse:
    logger.warning("api.error.value_error", error=str(exc))
    return _error_response(
        status_code=status.HTTP_400_BAD_REQUEST,
        code="invalid_request",
        message=str(exc),
    )


async def _broker_error_handler(_: Request, exc: Exception) -> JSONResponse:
    logger.exception("api.error.broker_unavailable")
    return _error_response(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        code="broker_unavailable",
        message="Message broker is currently unreachable.",
    )


async def _unhandled_error_handler(_: Request, exc: Exception) -> JSONResponse:
    logger.exception("api.error.unhandled")
    return _error_response(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        code="internal_error",
        message="An unexpected error occurred.",
    )


Handler = Callable[[Request, Exception], Awaitable[JSONResponse]]


def register_exception_handlers(app: FastAPI) -> None:
    handlers: list[tuple[type[Exception], Handler]] = [
        (BadRequestError, _value_error_handler),
        (aio_pika.exceptions.AMQPError, _broker_error_handler),
        (ConnectionError, _broker_error_handler),
        (Exception, _unhandled_error_handler),
    ]
    for exc_type, handler in handlers:
        app.add_exception_handler(exc_type, handler)
