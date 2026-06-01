from datetime import datetime

import pytest
from fastapi import HTTPException
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.endpoints import _history_filters
from app.models.weather import WeatherQuery


async def _seed_history(session: AsyncSession, rows: list[WeatherQuery]) -> None:
    session.add_all(rows)
    await session.commit()


@pytest.mark.asyncio
async def test_history_filters_rejects_inverted_date_range() -> None:
    with pytest.raises(HTTPException) as exc_info:
        _history_filters(
            city=None,
            date_from=datetime(2025, 6, 2, 12, 0, 0),
            date_to=datetime(2025, 6, 1, 12, 0, 0),
        )

    assert exc_info.value.status_code == 422


@pytest.mark.asyncio
async def test_history_city_filter_is_case_insensitive_substring(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await _seed_history(
        db_session,
        [
            WeatherQuery(
                city_name="Moscow",
                temperature=5.0,
                description="Snow",
                timestamp=datetime(2025, 5, 1, 10, 0, 0),
                is_cached=False,
                unit="C",
            ),
            WeatherQuery(
                city_name="London",
                temperature=15.0,
                description="Rain",
                timestamp=datetime(2025, 5, 2, 10, 0, 0),
                is_cached=True,
                unit="C",
            ),
        ],
    )

    response = await client.get("/api/v1/weather/history", params={"city": "mos"})

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["city_name"] == "Moscow"


@pytest.mark.asyncio
async def test_history_date_range_filter(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await _seed_history(
        db_session,
        [
            WeatherQuery(
                city_name="Paris",
                temperature=20.0,
                description="Clear",
                timestamp=datetime(2025, 5, 1, 12, 0, 0),
                is_cached=False,
                unit="C",
            ),
            WeatherQuery(
                city_name="Paris",
                temperature=21.0,
                description="Clouds",
                timestamp=datetime(2025, 5, 10, 12, 0, 0),
                is_cached=False,
                unit="C",
            ),
        ],
    )

    response = await client.get(
        "/api/v1/weather/history",
        params={
            "date_from": "2025-05-05T00:00:00",
            "date_to": "2025-05-31T23:59:59",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["weather_details"]["description"] == "Clouds"


@pytest.mark.asyncio
async def test_history_pagination_metadata_and_page_slice(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    rows = [
        WeatherQuery(
            city_name=f"City{i}",
            temperature=float(i),
            description="Clear",
            timestamp=datetime(2025, 5, 1, i, 0, 0),
            is_cached=False,
            unit="C",
        )
        for i in range(1, 6)
    ]
    await _seed_history(db_session, rows)

    page_one = await client.get(
        "/api/v1/weather/history",
        params={"page": 1, "page_size": 2},
    )
    page_two = await client.get(
        "/api/v1/weather/history",
        params={"page": 2, "page_size": 2},
    )
    beyond = await client.get(
        "/api/v1/weather/history",
        params={"page": 4, "page_size": 2},
    )

    assert page_one.status_code == 200
    body_one = page_one.json()
    assert body_one["total"] == 5
    assert body_one["total_pages"] == 3
    assert body_one["page"] == 1
    assert body_one["page_size"] == 2
    assert len(body_one["items"]) == 2
    assert body_one["items"][0]["city_name"] == "City5"

    assert page_two.status_code == 200
    assert len(page_two.json()["items"]) == 2

    assert beyond.status_code == 404
