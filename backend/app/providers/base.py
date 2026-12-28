"""The contract every market data source implements. Services depend on this, never on a vendor."""

from typing import Protocol

import pandas as pd

from app.schemas.market import (
    CompanyProfile,
    DataMeta,
    EarningsEvent,
    IndexQuote,
    NewsItem,
    Quote,
    SectorPerformance,
    Statements,
    SymbolMatch,
)


class MarketDataProvider(Protocol):
    benchmark: str
    """Ticker accepted by history() that portfolios are compared with."""
    benchmark_name: str

    def meta(self) -> DataMeta: ...
    def search(self, query: str) -> list[SymbolMatch]: ...
    def profile(self, ticker: str) -> CompanyProfile: ...
    def statements(self, ticker: str) -> Statements: ...

    def history(self, ticker: str) -> pd.DataFrame:
        """Daily bars, ascending DatetimeIndex, columns open/high/low/close/volume."""

    def universe(self) -> list[str]:
        """Tickers the screener and peer comparison can cover without extra vendor calls."""

    def indices(self) -> list[IndexQuote]: ...
    def movers(self) -> dict[str, list[Quote]]: ...
    def sectors(self) -> list[SectorPerformance]: ...
    def news(self, ticker: str | None = None) -> list[NewsItem]: ...
    def earnings(self) -> list[EarningsEvent]: ...
