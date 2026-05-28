import httpx

from app.core.config import settings
from app.core.exceptions import CityNotFoundError, ExternalWeatherAPIError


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
            try:
                response = await client.get(self.base_url, params=params, timeout=10.0)
                
                if response.status_code == 404:
                    raise CityNotFoundError(city_name=city_name)
                
                response.raise_for_status()
                
            except httpx.HTTPStatusError as e:
                raise ExternalWeatherAPIError(
                    message=(
                        "The external weather service returned an error: "
                        f"{e.response.status_code}"
                    )
                ) from e
            except httpx.RequestError as e:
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
            raise ExternalWeatherAPIError(
                message="Error when parsing the data from the external weather service."
            ) from e