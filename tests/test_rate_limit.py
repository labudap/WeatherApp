from unittest.mock import AsyncMock

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests.conftest import count_weather_queries


@pytest.mark.asyncio
async def test_rate_limit_returns_429_and_skips_db_write(
    client: AsyncClient,
    db_session: AsyncSession,
    mock_fetch_weather: AsyncMock,
) -> None:
    first = await client.get("/api/v1/weather", params={"city": "Paris", "unit": "C"})
    second = await client.get("/api/v1/weather", params={"city": "London", "unit": "C"})
    third = await client.get("/api/v1/weather", params={"city": "Rome", "unit": "C"})
    blocked = await client.get("/api/v1/weather", params={"city": "Madrid", "unit": "C"})

    assert first.status_code == 200
    assert second.status_code == 200
    assert third.status_code == 200
    assert blocked.status_code == 429

    assert mock_fetch_weather.await_count == 3
    assert await count_weather_queries(db_session) == 3
