from datetime import datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.limiter import limiter
from app.models.weather import WeatherQuery
from app.schemas.weather import WeatherRequest, WeatherResponse
from app.services.weather_api import WeatherAPIService

router = APIRouter(prefix="/weather", tags=["Weather"])
weather_service = WeatherAPIService()

@router.get("", response_model=WeatherResponse)
@limiter.limit(f"{settings.RATE_LIMIT_PER_MINUTE}/minute")
async def get_weather(
    request: Request,
    city: Annotated[str, Query(min_length=2, max_length=100, description="City name")],
    unit: Annotated[str, Query(description="Unit of measurement: C or F")] = "C",
    db: Annotated[AsyncSession, Depends(get_db)] = None,
):
    request_data = WeatherRequest(city_name=city, unit=unit)
    
    time_threshold = datetime.utcnow() - timedelta(minutes=5)

    query = (
        select(WeatherQuery)
        .where(
            WeatherQuery.city_name == request_data.city_name,
            WeatherQuery.unit == request_data.unit,
            WeatherQuery.timestamp >= time_threshold
        )
        .order_by(desc(WeatherQuery.timestamp))
        .limit(1)
    )
    
    result = await db.execute(query)
    cached_query = result.scalar_one_or_none()

    if cached_query:
        return WeatherResponse(
            id=cached_query.id,
            city_name=cached_query.city_name,
            temperature=cached_query.temperature,
            description=cached_query.description,
            timestamp=cached_query.timestamp,
            is_cached=True,
            unit=cached_query.unit
        )

    api_data = await weather_service.fetch_weather(
        city_name=request_data.city_name, 
        unit=request_data.unit
    )

    new_query = WeatherQuery(
        city_name=request_data.city_name,
        temperature=api_data["temperature"],
        description=api_data["description"],
        timestamp=datetime.utcnow(),
        is_cached=False,
        unit=request_data.unit
    )
    
    db.add(new_query)
    await db.commit()
    await db.refresh(new_query)

    return new_query