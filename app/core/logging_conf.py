import logging
import time
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response

logger = logging.getLogger("weather_app")


def setup_logging(level: int = logging.INFO) -> None:
    logging.basicConfig(
        level=level,
        format="%(message)s",
        force=True,
    )


def _format_value(value: object) -> str:
    if value is None:
        return "null"
    text = str(value)
    if any(char in text for char in (' ', '=', '"')):
        return f'"{text.replace(chr(34), chr(92) + chr(34))}"'
    return text


def log_kv(event: str, *, level: int = logging.INFO, **fields: object) -> None:
    parts = [f"event={event}"] + [
        f"{key}={_format_value(value)}" for key, value in fields.items()
    ]
    logger.log(level, " ".join(parts))


def log_error(event: str, **fields: object) -> None:
    log_kv(event, level=logging.ERROR, **fields)


def register_logging_middleware(app: FastAPI) -> None:
    @app.middleware("http")
    async def logging_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        start_time = time.perf_counter()
        method = request.method
        path = request.url.path
        client_ip = request.client.host if request.client else "unknown"

        log_kv(
            "request_start",
            method=method,
            path=path,
            client_ip=client_ip,
        )

        try:
            response = await call_next(request)
        except Exception as exc:
            duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
            log_error(
                "request_error",
                method=method,
                path=path,
                client_ip=client_ip,
                error_type=type(exc).__name__,
                error_message=str(exc),
                duration_ms=duration_ms,
            )
            raise

        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
        log_kv(
            "request_end",
            method=method,
            path=path,
            client_ip=client_ip,
            status_code=response.status_code,
            duration_ms=duration_ms,
        )
        return response
