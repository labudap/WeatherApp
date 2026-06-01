# Weather Query API

FastAPI service for weather lookups with PostgreSQL-backed query history, caching, and rate limiting.

## Submission

Submit the GitHub repository link. For review, use the **`main`** branch (merge `develop` into `main` before the final push so `main` contains the full solution). Day-to-day development is done on **`develop`**.

## API endpoints

- **`GET /api/v1/weather`** — current weather for a city (`city`, `unit=C|F`). Uses a 5-minute cache per city/unit; each request is stored in the database. Rate-limited (see `RATE_LIMIT_PER_MINUTE`).
- **`GET /api/v1/weather/history`** — paginated query history (`page`, `page_size`, optional filters `city`, `date_from`, `date_to`).
- **`GET /api/v1/weather/history/export`** — CSV export of history with the same filters as `/history`.
- **`GET /health`** — service health (database; optional `check_external=true` for OpenWeatherMap).

Interactive docs: `/docs`.

## Environment variables

Copy `.env.sample` to `.env` and set values as needed:

- **`PROJECT_NAME`** — application title (default: `Weather Query API`).
- **`ENVIRONMENT`** — runtime label, e.g. `local` or `docker`.
- **`DATABASE_URL`** — async PostgreSQL URL (`postgresql+asyncpg://...`). For Docker Compose, `docker-compose.yml` overrides this for the app service.
- **`WEATHER_API_KEY`** — OpenWeatherMap API key (required).
- **`WEATHER_API_URL`** — OpenWeatherMap current weather endpoint (default: `https://api.openweathermap.org/data/2.5/weather`).
- **`RATE_LIMIT_PER_MINUTE`** — max requests per minute for `GET /api/v1/weather` (default: `30`).

## Docker Compose quickstart

### Prerequisites

- Docker and Docker Compose v2
- An OpenWeatherMap API key

### 1. Configure environment

Copy the sample env file and set your API key:

```bash
cp .env.sample .env
```

Edit `.env` and replace `WEATHER_API_KEY` with your key.  
`docker-compose.yml` overrides `DATABASE_URL` for the app container (`postgresql+asyncpg://weather:weather@db:5432/weather`); other variables are taken from `.env`.

### 2. Start the stack

```bash
docker compose up --build
```

This starts:

- **PostgreSQL** (`db`) on the internal Docker network
- **App** (`app`) on http://localhost:8000

On startup, `docker-compose.yml` runs Alembic migrations, then Uvicorn.

### 3. Verify

- API docs: http://localhost:8000/docs
- Health check: http://localhost:8000/health
- Example weather request:

```bash
curl "http://localhost:8000/api/v1/weather?city=London&unit=C"
```

### Useful commands

```bash
# Run in the background
docker compose up --build -d

# View logs
docker compose logs -f app

# Stop and remove containers (keeps the DB volume)
docker compose down

# Stop and remove containers plus the database volume
docker compose down -v
```

## Local development (without Docker)

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.sample .env
# Edit .env (DATABASE_URL must point to your PostgreSQL instance)
alembic upgrade head
uvicorn app.main:app --reload
pytest tests/ -v
```

