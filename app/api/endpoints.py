import csv
import io
from datetime import datetime, timedelta
from math import ceil
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import ColumnElement

from app.core.config import settings
from app.core.database import get_db
from app.core.limiter import limiter
from app.models.weather import WeatherQuery
from app.schemas.weather import (
    WeatherDetails,
    WeatherHistoryEntry,
    WeatherHistoryListResponse,
    WeatherRequest,
    WeatherResponse,
)
from app.services.weather_api import WeatherAPIService

router = APIRouter(tags=["Weather"])
weather_service = WeatherAPIService()


def _to_history_entry(row: WeatherQuery) -> WeatherHistoryEntry:
    return WeatherHistoryEntry(
        city_name=row.city_name,
        weather_details=WeatherDetails(
            temperature=row.temperature,
            description=row.description,
            unit=row.unit,
        ),
        query_timestamp=row.timestamp,
        is_cached=row.is_cached,
    )


async def _record_weather_query(
    db: AsyncSession,
    *,
    city_name: str,
    temperature: float,
    description: str,
    unit: str,
    is_cached: bool,
) -> WeatherQuery:
    new_query = WeatherQuery(
        city_name=city_name,
        temperature=temperature,
        description=description,
        timestamp=datetime.utcnow(),
        is_cached=is_cached,
        unit=unit,
    )
    db.add(new_query)
    await db.commit()
    await db.refresh(new_query)
    return new_query


def _history_filters(
    city: str | None,
    date_from: datetime | None,
    date_to: datetime | None,
) -> list[ColumnElement[bool]]:
    if date_from is not None and date_to is not None and date_from > date_to:
        raise HTTPException(
            status_code=422,
            detail="'date_from' must be earlier than or equal to 'date_to'.",
        )

    conditions: list[ColumnElement[bool]] = []
    if city is not None:
        conditions.append(WeatherQuery.city_name.ilike(f"%{city.strip()}%"))
    if date_from is not None:
        conditions.append(WeatherQuery.timestamp >= date_from)
    if date_to is not None:
        conditions.append(WeatherQuery.timestamp <= date_to)
    return conditions


def _format_weather_details(row: WeatherQuery) -> str:
    return f"{row.temperature}°{row.unit}, {row.description}"


async def _fetch_history_rows(
    db: AsyncSession,
    *,
    city: str | None,
    date_from: datetime | None,
    date_to: datetime | None,
    limit: int | None = None,
    offset: int | None = None,
) -> list[WeatherQuery]:
    conditions = _history_filters(city, date_from, date_to)
    query = select(WeatherQuery).order_by(desc(WeatherQuery.timestamp))
    if conditions:
        query = query.where(*conditions)
    if limit is not None:
        query = query.limit(limit)
    if offset is not None:
        query = query.offset(offset)

    result = await db.execute(query)
    return list(result.scalars().all())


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
            WeatherQuery.timestamp >= time_threshold,
        )
        .order_by(desc(WeatherQuery.timestamp))
        .limit(1)
    )

    result = await db.execute(query)
    cached_query = result.scalar_one_or_none()

    if cached_query:
        return await _record_weather_query(
            db,
            city_name=request_data.city_name,
            temperature=cached_query.temperature,
            description=cached_query.description,
            unit=request_data.unit,
            is_cached=True,
        )

    api_data = await weather_service.fetch_weather(
        city_name=request_data.city_name,
        unit=request_data.unit,
    )

    return await _record_weather_query(
        db,
        city_name=request_data.city_name,
        temperature=api_data["temperature"],
        description=api_data["description"],
        unit=request_data.unit,
        is_cached=False,
    )


@router.get("/history", response_model=WeatherHistoryListResponse)
async def get_query_history(
    page: Annotated[int, Query(ge=1, description="Page number")] = 1,
    page_size: Annotated[
        int, Query(ge=1, le=100, description="Records per page")
    ] = 10,
    city: Annotated[
        str | None, Query(min_length=1, description="Filter by city (substring, case-insensitive)")
    ] = None,
    date_from: Annotated[
        datetime | None, Query(description="Filter from timestamp (inclusive)")
    ] = None,
    date_to: Annotated[
        datetime | None, Query(description="Filter to timestamp (inclusive)")
    ] = None,
    db: Annotated[AsyncSession, Depends(get_db)] = None,
):
    offset = (page - 1) * page_size
    conditions = _history_filters(city, date_from, date_to)

    count_stmt = select(func.count()).select_from(WeatherQuery)
    if conditions:
        count_stmt = count_stmt.where(*conditions)

    total_result = await db.execute(count_stmt)
    total = total_result.scalar_one()
    total_pages = ceil(total / page_size) if total else 0

    if page > 1 and total > 0 and offset >= total:
        raise HTTPException(status_code=404, detail="Page not found.")

    rows = await _fetch_history_rows(
        db,
        city=city,
        date_from=date_from,
        date_to=date_to,
        limit=page_size,
        offset=offset,
    )

    return WeatherHistoryListResponse(
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        items=[_to_history_entry(row) for row in rows],
    )


@router.get("/history/export")
async def export_query_history_csv(
    city: Annotated[
        str | None, Query(min_length=1, description="Filter by city (substring, case-insensitive)")
    ] = None,
    date_from: Annotated[
        datetime | None, Query(description="Filter from timestamp (inclusive)")
    ] = None,
    date_to: Annotated[
        datetime | None, Query(description="Filter to timestamp (inclusive)")
    ] = None,
    db: Annotated[AsyncSession, Depends(get_db)] = None,
) -> Response:
    rows = await _fetch_history_rows(db, city=city, date_from=date_from, date_to=date_to)

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["city_name", "weather_details", "query_timestamp", "is_cached"])
    for row in rows:
        writer.writerow(
            [
                row.city_name,
                _format_weather_details(row),
                row.timestamp.isoformat(),
                row.is_cached,
            ]
        )

    return Response(
        content=buffer.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="weather_query_history.csv"'},
    )
