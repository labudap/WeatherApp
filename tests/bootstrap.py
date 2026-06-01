import os

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["WEATHER_API_KEY"] = "test-key"
os.environ["WEATHER_API_URL"] = "http://weather.test"
os.environ["RATE_LIMIT_PER_MINUTE"] = "3"

CONFIGURED = True
