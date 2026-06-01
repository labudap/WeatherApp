import time

import httpx

from app.core.config import settings
from app.core.exceptions import CityNotFoundError, ExternalWeatherAPIError
from app.core.logging_conf import log_error, log_kv


class WeatherAPIService:
    def __init__(self):
        self.api_key = settings.WEATHER_API_KEY
        self.base_url = settings.WEATHER_API_URL

    async def fetch_weather(self, city_name: str, unit: str = "C") -> dict:
        units_format = "metric" if unit.upper() == "C" else "imperial"

        params = {
            "q": city_name,
            "appid": self.api_key,
            "units": units_format,
            "lang": "en"
        }

        async with httpx.AsyncClient() as client:
            start_time = time.perf_counter()
            try:
                response = await client.get(self.base_url, params=params, timeout=10.0)
                latency_ms = round((time.perf_counter() - start_time) * 1000, 2)

                log_kv(
                    "external_api_call",
                    provider="openweathermap",
                    city=city_name,
                    unit=unit,
                    status_code=response.status_code,
                    latency_ms=latency_ms,
                )

                if response.status_code == 404:
                    log_error(
                        "external_api_error",
                        provider="openweathermap",
                        city=city_name,
                        error_type="CityNotFoundError",
                        status_code=response.status_code,
                        latency_ms=latency_ms,
                    )
                    raise CityNotFoundError(city_name=city_name)

                response.raise_for_status()

            except httpx.HTTPStatusError as e:
                latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
                log_error(
                    "external_api_error",
                    provider="openweathermap",
                    city=city_name,
                    error_type="HTTPStatusError",
                    status_code=e.response.status_code,
                    latency_ms=latency_ms,
                )
                raise ExternalWeatherAPIError(
                    message=(
                        "The external weather service returned an error: "
                        f"{e.response.status_code}"
                    )
                ) from e
            except httpx.RequestError as e:
                latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
                log_error(
                    "external_api_error",
                    provider="openweathermap",
                    city=city_name,
                    error_type="RequestError",
                    error_message=str(e),
                    latency_ms=latency_ms,
                )
                raise ExternalWeatherAPIError(
                    message="Unable to connect to the external weather service (network error)."
                ) from e

        data = response.json()

        try:
            return {
                "temperature": float(data["main"]["temp"]),
                "description": data["weather"][0]["description"].capitalize()
            }
        except (KeyError, IndexError, ValueError) as e:
            log_error(
                "external_api_error",
                provider="openweathermap",
                city=city_name,
                error_type="ParseError",
                error_message=str(e),
            )
            raise ExternalWeatherAPIError(
                message="Error when parsing the data from the external weather service."
            ) from e