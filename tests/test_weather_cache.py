from datetime import datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.weather import WeatherQuery
from tests.conftest import count_weather_queries


@pytest.mark.asyncio
async def test_fresh_fetch_calls_external_api_and_persists_row(
    client: AsyncClient,
    db_session: AsyncSession,
    mock_fetch_weather: AsyncMock,
) -> None:
    response = await client.get("/api/v1/weather", params={"city": "Paris", "unit": "C"})

    assert response.status_code == 200
    body = response.json()
    assert body["is_cached"] is False
    assert body["temperature"] == 22.5
    assert body["description"] == "Sunny"
    assert body["city_name"] == "Paris"

    mock_fetch_weather.assert_awaited_once_with(city_name="Paris", unit="C")
    assert await count_weather_queries(db_session) == 1


@pytest.mark.asyncio
async def test_cache_hit_reuses_weather_without_external_api(
    client: AsyncClient,
    db_session: AsyncSession,
    mock_fetch_weather: AsyncMock,
) -> None:
    first = await client.get("/api/v1/weather", params={"city": "Paris", "unit": "C"})
    second = await client.get("/api/v1/weather", params={"city": "Paris", "unit": "C"})

    assert first.status_code == 200
    assert second.status_code == 200

    first_body = first.json()
    second_body = second.json()

    assert first_body["is_cached"] is False
    assert second_body["is_cached"] is True
    assert second_body["id"] != first_body["id"]
    assert second_body["temperature"] == first_body["temperature"]
    assert second_body["description"] == first_body["description"]

    mock_fetch_weather.assert_awaited_once()
    assert await count_weather_queries(db_session) == 2


@pytest.mark.asyncio
async def test_cache_miss_after_five_minutes_fetches_again(
    client: AsyncClient,
    db_session: AsyncSession,
    mock_fetch_weather: AsyncMock,
) -> None:
    db_session.add(
        WeatherQuery(
            city_name="Berlin",
            temperature=8.0,
            description="Fog",
            timestamp=datetime.utcnow() - timedelta(minutes=6),
            is_cached=False,
            unit="C",
        )
    )
    await db_session.commit()

    response = await client.get("/api/v1/weather", params={"city": "Berlin", "unit": "C"})

    assert response.status_code == 200
    body = response.json()
    assert body["is_cached"] is False
    assert body["temperature"] == 22.5
    mock_fetch_weather.assert_awaited_once_with(city_name="Berlin", unit="C")
    assert await count_weather_queries(db_session) == 2
