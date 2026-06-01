import os
from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["WEATHER_API_KEY"] = "test-key"
os.environ["WEATHER_API_URL"] = "http://weather.test"
os.environ["RATE_LIMIT_PER_MINUTE"] = "3"

from app.api import endpoints as endpoints_module 
from app.core.database import Base, get_db 
from app.core.limiter import limiter 
from app.main import app 
from app.models.weather import WeatherQuery 

test_engine = None
TestSessionLocal = None


def _build_test_engine():
    return create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )


async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
    async with TestSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


@pytest_asyncio.fixture
async def prepared_db() -> AsyncGenerator[None, None]:
    global test_engine, TestSessionLocal

    limiter.reset()
    test_engine = _build_test_engine()
    TestSessionLocal = async_sessionmaker(
        test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    app.dependency_overrides[get_db] = _override_get_db

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    yield

    limiter.reset()
    app.dependency_overrides.clear()
    await test_engine.dispose()
    test_engine = None
    TestSessionLocal = None


@pytest_asyncio.fixture
async def db_session(prepared_db: None) -> AsyncGenerator[AsyncSession, None]:
    async with TestSessionLocal() as session:
        yield session


@pytest_asyncio.fixture
async def client(prepared_db: None) -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
def mock_fetch_weather():
    mock = AsyncMock(
        return_value={"temperature": 22.5, "description": "Sunny"},
    )
    with patch.object(endpoints_module.weather_service, "fetch_weather", mock):
        yield mock


async def count_weather_queries(session: AsyncSession) -> int:
    result = await session.execute(select(func.count()).select_from(WeatherQuery))
    return result.scalar_one()
