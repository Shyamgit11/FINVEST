"""Company and market read models built on top of the configured provider."""

import logging
import statistics
from datetime import date

import pandas as pd

from app.analytics.ratios import Metric, compute_metrics
from app.core.errors import AppError, UpstreamError
from app.providers import get_provider
from app.schemas.api import (
    RANGE_FIELDS,
    CompanyOut,
    HistoryOut,
    PeerComparison,
    ScreenRequest,
    ScreenResult,
    Snapshot,
    StatementsOut,
)
from app.schemas.market import DataMeta, PriceBar, Quote
from app.utils.cache import cached

logger = logging.getLogger("finvest.market")
RANGES = {"1M": 21, "3M": 63, "6M": 126, "1Y": 252, "3Y": 756, "MAX": None}
PEER_METRICS = ("pe", "pb", "ps", "ev_ebitda", "roe", "operating_margin", "net_margin", "revenue_growth",
                "debt_to_equity", "dividend_yield")  # fmt: skip


def data_meta() -> DataMeta:
    return get_provider().meta()


def quote_from_history(ticker: str, name: str, frame: pd.DataFrame) -> Quote:
    close = frame["close"]
    if len(close) < 2:
        raise UpstreamError(f"Not enough price history for {ticker}.")
    last, previous = float(close.iloc[-1]), float(close.iloc[-2])
    return Quote(
        ticker=ticker,
        name=name,
        price=last,
        change=last - previous,
        change_pct=last / previous - 1,
        volume=float(frame["volume"].iloc[-1]),
        as_of=close.index[-1].date(),
    )


def company_metrics(ticker: str) -> dict[str, Metric]:
    provider = get_provider()
    close = provider.history(ticker)["close"]
    return compute_metrics(
        provider.profile(ticker), provider.statements(ticker), float(close.iloc[-1]), close.index[-1].date()
    )


def company(ticker: str) -> CompanyOut:
    provider = get_provider()
    profile = provider.profile(ticker)
    frame = provider.history(ticker)
    year = frame.iloc[-252:]
    return CompanyOut(
        meta=provider.meta(),
        profile=profile,
        quote=quote_from_history(profile.ticker, profile.name, frame),
        high_52w=float(year["high"].max()),
        low_52w=float(year["low"].min()),
        metrics=company_metrics(ticker),
    )


def history(ticker: str, range_: str) -> HistoryOut:
    frame = get_provider().history(ticker)
    count = RANGES[range_]
    if count:
        frame = frame.iloc[-count:]
    bars = [
        PriceBar(date=stamp.date(), open=o, high=h, low=low, close=c, volume=v)
        for stamp, o, h, low, c, v in frame.itertuples(name=None)
    ]
    return HistoryOut(meta=data_meta(), ticker=ticker.upper(), bars=bars)


def close_on(ticker: str, day: date) -> tuple[date, float] | None:
    """Closing price on a date, or on the last session before it."""
    close = get_provider().history(ticker)["close"]
    known = close[close.index <= pd.Timestamp(day)]
    return (known.index[-1].date(), float(known.iloc[-1])) if len(known) else None


def statements(ticker: str, frequency: str) -> StatementsOut:
    provider = get_provider()
    data = provider.statements(ticker)
    periods = data.annual if frequency == "annual" else data.quarterly
    profile = provider.profile(ticker)
    return StatementsOut(
        meta=provider.meta(),
        ticker=data.ticker,
        name=profile.name,
        frequency=frequency,
        periods=periods[-6:] if frequency == "annual" else periods[-12:],
    )


def _snapshot(ticker: str) -> Snapshot:
    provider = get_provider()
    profile = provider.profile(ticker)
    quote = quote_from_history(ticker, profile.name, provider.history(ticker))
    metrics = company_metrics(ticker)
    fields = set(Snapshot.model_fields) & set(metrics)
    return Snapshot(
        ticker=ticker,
        name=profile.name,
        sector=profile.sector,
        industry=profile.industry,
        price=quote.price,
        change_pct=quote.change_pct,
        **{f: metrics[f].value for f in fields},
    )


def snapshots() -> list[Snapshot]:
    """Metrics for the whole covered universe, computed once per market date."""
    provider = get_provider()
    tickers = provider.universe()

    def produce() -> list[dict]:
        rows = []
        for ticker in tickers:
            try:
                rows.append(_snapshot(ticker).model_dump())
            except AppError as exc:  # one company without data must not empty the screener
                logger.warning("Skipping %s in the universe: %s", ticker, exc.code)
        return rows

    meta = provider.meta()
    key = f"snapshots:{meta.provider}:{meta.as_of}:{len(tickers)}:{tickers[-1] if tickers else ''}"
    return [Snapshot(**row) for row in cached(key, 1800, produce)]


def screen(request: ScreenRequest) -> ScreenResult:
    universe = snapshots()
    f = request.filters
    needle = f.search.strip().lower()

    def matches(row: Snapshot) -> bool:
        if needle and needle not in f"{row.ticker} {row.name} {row.industry}".lower():
            return False
        if f.sectors and row.sector not in f.sectors:
            return False
        for name in RANGE_FIELDS:
            bounds, value = getattr(f, name), getattr(row, name)
            if bounds.min is None and bounds.max is None:
                continue
            if value is None:  # an unknown value cannot satisfy a condition
                return False
            if bounds.min is not None and value < bounds.min:
                return False
            if bounds.max is not None and value > bounds.max:
                return False
        return True

    rows = [r for r in universe if matches(r)]
    known = [r for r in rows if getattr(r, request.sort) is not None]
    unknown = [r for r in rows if getattr(r, request.sort) is None]
    known.sort(key=lambda r: getattr(r, request.sort), reverse=request.descending)
    meta = data_meta()
    note = (
        f"Covers all {len(universe)} fictional companies in the demo market."
        if meta.mode == "demo"
        else "Covers companies you have already opened. Open a company once to add it to the screener."
    )
    return ScreenResult(
        meta=meta,
        total=len(rows),
        universe_size=len(universe),
        sectors=sorted({r.sector for r in universe if r.sector}),
        rows=known + unknown,  # missing values always sort last
        coverage_note=note,
    )


def peers(ticker: str) -> PeerComparison:
    ticker = ticker.upper()
    rows = snapshots()
    own = next((r for r in rows if r.ticker == ticker), None) or _snapshot(ticker)
    same = [r for r in rows if r.sector == own.sector and r.ticker != ticker]
    scope = f"{own.sector} companies"
    if len(same) < 2:
        same = [r for r in rows if r.ticker != ticker]
        scope = "All covered companies (too few in the same sector)"
    group = [own, *same]

    def median(field: str) -> float | None:
        values = [getattr(r, field) for r in group if getattr(r, field) is not None]
        return statistics.median(values) if len(values) >= 3 else None

    shown = [own, *sorted(same, key=lambda r: -(r.market_cap or 0))[:8]]
    return PeerComparison(
        meta=data_meta(), scope=scope, peers=shown, medians={m: median(m) for m in PEER_METRICS}
    )
