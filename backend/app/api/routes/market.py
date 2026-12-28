from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Path, Query

from app.core.errors import NotFoundError
from app.providers import get_provider
from app.schemas.api import CompanyOut, HistoryOut, PeerComparison, StatementsOut
from app.schemas.market import (
    DataMeta,
    EarningsEvent,
    IndexQuote,
    NewsItem,
    Quote,
    SectorPerformance,
    SymbolMatch,
)
from app.services import market

router = APIRouter(tags=["Markets and companies"])
TickerPath = Annotated[str, Path(pattern=r"^[A-Za-z0-9][A-Za-z0-9.\-]{0,14}$")]


@router.get("/market/meta")
def meta() -> DataMeta:
    return market.data_meta()


@router.get("/market/indices")
def indices() -> list[IndexQuote]:
    return get_provider().indices()


@router.get("/market/movers")
def movers() -> dict[str, list[Quote]]:
    return get_provider().movers()


@router.get("/market/sectors")
def sectors() -> list[SectorPerformance]:
    return get_provider().sectors()


@router.get("/market/news")
def news(ticker: Annotated[str | None, Query(pattern=r"^[A-Za-z0-9.\-]{1,15}$")] = None) -> list[NewsItem]:
    return get_provider().news(ticker)


@router.get("/market/earnings")
def earnings() -> list[EarningsEvent]:
    return get_provider().earnings()


@router.get("/market/search")
def search(q: Annotated[str, Query(min_length=1, max_length=60)]) -> list[SymbolMatch]:
    return get_provider().search(q)


@router.get("/companies/{ticker}")
def company(ticker: TickerPath) -> CompanyOut:
    return market.company(ticker)


@router.get("/companies/{ticker}/history")
def history(ticker: TickerPath, range: Literal["1M", "3M", "6M", "1Y", "3Y", "MAX"] = "1Y") -> HistoryOut:
    return market.history(ticker, range)


@router.get("/companies/{ticker}/close")
def close_on(ticker: TickerPath, on: date) -> dict:
    """Closing price on a date, or on the last session before it. Used to prefill trades."""
    found = market.close_on(ticker, on)
    if not found:
        raise NotFoundError("No price is available on or before this date.")
    return {"ticker": ticker.upper(), "date": found[0], "close": found[1]}


@router.get("/companies/{ticker}/statements")
def statements(ticker: TickerPath, frequency: Literal["annual", "quarterly"] = "annual") -> StatementsOut:
    return market.statements(ticker, frequency)


@router.get("/companies/{ticker}/peers")
def peers(ticker: TickerPath) -> PeerComparison:
    return market.peers(ticker)
