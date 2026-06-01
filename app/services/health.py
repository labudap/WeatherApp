import time

import httpx
from sqlalchemy import text

from app.core.config import settings
from app.core.database import engine
from app.core.logging_conf import log_error, log_kv

EXTERNAL_API_HEALTH_TIMEOUT = 2.0
HEALTH_CHECK_CITY = "London"


async def check_database() -> dict:
    start_time = time.perf_counter()
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
        latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
        return {"status": "healthy", "latency_ms": latency_ms}
    except Exception as exc:
        latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
        log_error(
            "health_check_failed",
            component="database",
            error_type=type(exc).__name__,
            error_message=str(exc),
            latency_ms=latency_ms,
        )
        return {
            "status": "unhealthy",
            "latency_ms": latency_ms,
            "error": str(exc),
        }


async def check_external_api() -> dict:
    start_time = time.perf_counter()
    params = {
        "q": HEALTH_CHECK_CITY,
        "appid": settings.WEATHER_API_KEY,
        "units": "metric",
    }

    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                settings.WEATHER_API_URL,
                params=params,
                timeout=EXTERNAL_API_HEALTH_TIMEOUT,
            )
        latency_ms = round((time.perf_counter() - start_time) * 1000, 2)

        if response.status_code >= 500:
            log_error(
                "health_check_failed",
                component="external_api",
                status_code=response.status_code,
                latency_ms=latency_ms,
            )
            return {
                "status": "unhealthy",
                "latency_ms": latency_ms,
                "status_code": response.status_code,
            }

        log_kv(
            "health_check_external_api",
            status_code=response.status_code,
            latency_ms=latency_ms,
        )
        return {
            "status": "healthy",
            "latency_ms": latency_ms,
            "status_code": response.status_code,
        }
    except Exception as exc:
        latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
        log_error(
            "health_check_failed",
            component="external_api",
            error_type=type(exc).__name__,
            error_message=str(exc),
            latency_ms=latency_ms,
        )
        return {
            "status": "unhealthy",
            "latency_ms": latency_ms,
            "error": str(exc),
        }


async def run_health_checks(*, check_external: bool = False) -> tuple[str, dict]:
    checks = {
        "database": await check_database(),
    }

    if check_external:
        checks["external_api"] = await check_external_api()
    else:
        checks["external_api"] = {"status": "skipped"}

    is_healthy = checks["database"]["status"] == "healthy" and (
        not check_external or checks["external_api"]["status"] == "healthy"
    )
    overall_status = "healthy" if is_healthy else "unhealthy"

    return overall_status, checks
