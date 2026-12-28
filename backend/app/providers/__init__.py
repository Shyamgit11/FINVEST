from functools import lru_cache

from app.core.config import get_settings
from app.providers.base import MarketDataProvider


@lru_cache
def get_provider() -> MarketDataProvider:
    settings = get_settings()
    if settings.data_provider == "alphavantage":
        from app.providers.alphavantage import AlphaVantageProvider

        return AlphaVantageProvider(settings)
    from app.providers.demo import DemoProvider

    return DemoProvider(settings.demo_as_of)
