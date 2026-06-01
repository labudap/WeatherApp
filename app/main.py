from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.api.endpoints import router as weather_router
from app.core.config import settings
from app.core.exception_handlers import register_exception_handlers
from app.core.limiter import limiter
from app.core.logging_conf import register_logging_middleware, setup_logging
from app.services.health import run_health_checks

setup_logging()

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Test task: Weather tracking service with caching in the database",
)
register_logging_middleware(app)
register_exception_handlers(app)

app.state.limiter = limiter

app.include_router(weather_router, prefix="/api/v1/weather")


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
