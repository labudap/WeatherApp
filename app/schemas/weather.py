from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class WeatherRequest(BaseModel):
    city_name: str = Field(..., min_length=2, max_length=100, examples=["Moscow"])
    unit: str | None = Field(
        "C",
        description="Unit of measurement: 'C' (Celsius) or 'F' (Fahrenheit)",
        examples=["C"],
    )

    @field_validator("city_name")
    @classmethod
    def clean_and_validate_city(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("The city name cannot consist only of spaces.")

        cleaned_value = value.strip().title()
        return cleaned_value

    @field_validator("unit")
    @classmethod
    def validate_unit(cls, value: str) -> str:
        upper_value = value.upper()
        if upper_value not in ["C", "F"]:
            raise ValueError("The unit of measurement must be 'C' (Celsius) or 'F' (Fahrenheit).")
        return upper_value


class WeatherResponse(BaseModel):
    id: int
    city_name: str
    temperature: float
    description: str
    timestamp: datetime
    is_cached: bool
    unit: str

    model_config = {
        "from_attributes": True,
    }


class WeatherDetails(BaseModel):
    temperature: float
    description: str
    unit: str

    @property
    def summary(self) -> str:
        return f"{self.temperature}°{self.unit}, {self.description}"


class WeatherHistoryEntry(BaseModel):
    city_name: str
    weather_details: WeatherDetails
    query_timestamp: datetime
    is_cached: bool


class WeatherHistoryListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    total_pages: int
    items: list[WeatherHistoryEntry]
