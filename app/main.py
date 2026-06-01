from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.api.endpoints import router as weather_router
from app.core.config import settings
from app.core.exceptions import CityNotFoundError, ExternalWeatherAPIError
from app.core.limiter import limiter
from app.core.logging_conf import log_error, register_logging_middleware, setup_logging
from app.services.health import run_health_checks

setup_logging()

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Test task: Weather tracking service with caching in the database"
)
register_logging_middleware(app)

app.state.limiter = limiter

app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.include_router(weather_router, prefix="/api/v1/weather")

@app.exception_handler(CityNotFoundError)
async def city_not_found_handler(request: Request, exc: CityNotFoundError):
    log_error(
        "application_error",
        error_type="CityNotFoundError",
        path=request.url.path,
        city=exc.city_name,
        message=exc.message,
    )
    return JSONResponse(
        status_code=404,
        content={
            "error": "City Not Found",
            "message": exc.message,
            "city": exc.city_name
        }
    )

@app.exception_handler(ExternalWeatherAPIError)
async def external_weather_api_error_handler(request: Request, exc: ExternalWeatherAPIError):
    log_error(
        "application_error",
        error_type="ExternalWeatherAPIError",
        path=request.url.path,
        message=exc.message,
    )
    return JSONResponse(
        status_code=502,
        content={
            "error": "External Weather API Error",
            "message": exc.message
        }
    )

@app.get("/health")
async def health_check(check_external: bool = False):
    overall_status, checks = await run_health_checks(check_external=check_external)
    status_code = 200 if overall_status == "healthy" else 503

    return JSONResponse(
        status_code=status_code,
        content={
            "status": overall_status,
            "environment": settings.ENVIRONMENT,
            "checks": checks,
        },
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
