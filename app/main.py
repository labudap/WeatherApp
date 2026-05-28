from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.exceptions import CityNotFoundError, ExternalWeatherAPIError

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Test task: Weather tracking service with caching in the database"
)

@app.exception_handler(CityNotFoundError)
async def city_not_found_handler(request: Request, exc: CityNotFoundError):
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
    return JSONResponse(
        status_code=502,
        content={
            "error": "External Weather API Error",
            "message": exc.message
        }
    )

@app.get("/health")
async def health_check():
    return {"status": "healthy", "environment": settings.ENVIRONMENT}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
