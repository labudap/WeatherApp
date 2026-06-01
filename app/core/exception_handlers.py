from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.exceptions import CityNotFoundError, ExternalWeatherAPIError
from app.core.logging_conf import log_error


def _log_application_error(request: Request, exc: Exception, **extra: object) -> None:
    log_error(
        "application_error",
        error_type=type(exc).__name__,
        method=request.method,
        path=request.url.path,
        error_message=str(exc),
        **extra,
    )


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(CityNotFoundError)
    async def city_not_found_handler(request: Request, exc: CityNotFoundError) -> JSONResponse:
        _log_application_error(request, exc, city=exc.city_name, message=exc.message)
        return JSONResponse(
            status_code=404,
            content={
                "error": "City Not Found",
                "message": exc.message,
                "city": exc.city_name,
            },
        )

    @app.exception_handler(ExternalWeatherAPIError)
    async def external_weather_api_error_handler(
        request: Request, exc: ExternalWeatherAPIError
    ) -> JSONResponse:
        _log_application_error(request, exc, message=exc.message)
        return JSONResponse(
            status_code=502,
            content={
                "error": "External Weather API Error",
                "message": exc.message,
            },
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        _log_application_error(
            request,
            exc,
            status_code=exc.status_code,
            detail=exc.detail,
        )
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        _log_application_error(request, exc, errors=exc.errors())
        return JSONResponse(status_code=422, content={"detail": exc.errors()})

    @app.exception_handler(RateLimitExceeded)
    async def rate_limit_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
        _log_application_error(request, exc, status_code=429)
        return _rate_limit_exceeded_handler(request, exc)

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        _log_application_error(request, exc)
        return JSONResponse(
            status_code=500,
            content={
                "error": "Internal Server Error",
                "message": "An unexpected error occurred.",
            },
        )
