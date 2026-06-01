class BaseAppException(Exception):
    def __init__(self, message: str):
        self.message = message
        super().__init__(self.message)


class CityNotFoundError(BaseAppException):
    def __init__(self, city_name: str):
        self.city_name = city_name
        super().__init__(f"City '{city_name}' not found.")


class ExternalWeatherAPIError(BaseAppException):
    def __init__(self, message: str = "Error when requesting the external weather service."):
        super().__init__(message)