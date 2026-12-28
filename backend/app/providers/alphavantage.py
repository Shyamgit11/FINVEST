"""Live data through Alpha Vantage (https://www.alphavantage.co/documentation/).

The free key allows few calls per day, so every raw response is kept in the database and reused
until it expires. The free tier returns the latest 100 daily bars and end-of-day quotes; set
ALPHA_VANTAGE_FULL_HISTORY=true only with a plan that includes outputsize=full.
"""

import csv
import io
import logging
import re
from datetime import UTC, date, datetime, timedelta

import httpx
import pandas as pd

from app.core.config import Settings
from app.core.errors import NotFoundError, UpstreamError
from app.database.session import SessionLocal
from app.models import ProviderPayload
from app.models.entities import utcnow
from app.schemas.market import (
    CompanyProfile,
    DataMeta,
    EarningsEvent,
    IndexQuote,
    NewsItem,
    Quote,
    SectorPerformance,
    StatementPeriod,
    Statements,
    SymbolMatch,
)

logger = logging.getLogger("finvest.alphavantage")
BASE_URL = "https://www.alphavantage.co/query"
SOURCE = "Alpha Vantage"
HOUR, DAY = 3600, 86400
INDEX_PROXIES = (
    ("SPY", "S&P 500 (SPY)", "Exchange-traded fund used as a proxy for the S&P 500"),
    ("QQQ", "Nasdaq-100 (QQQ)", "Exchange-traded fund used as a proxy for the Nasdaq-100"),
)


def to_float(value) -> float | None:
    """Alpha Vantage writes missing numbers as "None", "-" or an empty string."""
    try:
        number = float(str(value).replace("%", "").replace(",", ""))
    except (TypeError, ValueError):
        return None
    return number if number == number and abs(number) != float("inf") else None


def to_date(value) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def add_known(*values: float | None) -> float | None:
    """Sum that is unknown when any part is unknown."""
    return None if any(v is None for v in values) else sum(values)


class AlphaVantageProvider:
    benchmark = "SPY"
    benchmark_name = "SPY (S&P 500 proxy)"

    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        self._key = settings.alpha_vantage_api_key
        self._full = settings.alpha_vantage_full_history
        self._client = client or httpx.Client(timeout=15)

    # -- transport ----------------------------------------------------------------------------

    def _query(self, ttl: int, **params: str) -> dict:
        key = "av:" + ":".join(f"{k}={v}" for k, v in sorted(params.items()))
        with SessionLocal() as db:
            stored = db.get(ProviderPayload, key)
            if stored and utcnow() - stored.fetched_at < timedelta(seconds=ttl):
                return stored.payload
            try:
                payload = self._fetch(params)
            except UpstreamError:
                if stored:  # an older answer with its own dates beats no answer
                    logger.warning("Serving expired cache entry for %s", params["function"])
                    return stored.payload
                raise
            if stored:
                stored.payload, stored.fetched_at = payload, utcnow()
            else:
                db.merge(ProviderPayload(key=key, payload=payload, fetched_at=utcnow()))
            db.commit()
            return payload

    def _fetch(self, params: dict[str, str]) -> dict:
        try:
            response = self._client.get(BASE_URL, params={**params, "apikey": self._key})
            response.raise_for_status()
            if params["function"] == "EARNINGS_CALENDAR":
                if response.text.lstrip().startswith("{"):
                    payload = response.json()
                else:
                    return {"rows": list(csv.DictReader(io.StringIO(response.text)))}
            else:
                payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            # Never log the exception text: it contains the request URL and therefore the key.
            logger.error("Alpha Vantage %s failed: %s", params["function"], type(exc).__name__)
            raise UpstreamError("The market data provider could not be reached. Try again shortly.") from None
        if "Error Message" in payload:
            raise NotFoundError("The market data provider does not know this symbol.", code="unknown_ticker")
        if "Note" in payload or "Information" in payload:
            raise UpstreamError(
                "The Alpha Vantage request limit was reached, or this data needs a paid plan.",
                code="provider_quota",
            )
        return payload

    # -- contract -----------------------------------------------------------------------------

    def meta(self) -> DataMeta:
        return DataMeta(
            mode="live",
            provider=SOURCE,
            as_of=None,
            label="End-of-day data",
            note="Prices are from the last completed session, not real time. Dates are shown per item.",
        )

    def search(self, query: str) -> list[SymbolMatch]:
        payload = self._query(DAY, function="SYMBOL_SEARCH", keywords=query.strip().lower())
        return [
            SymbolMatch(ticker=m["1. symbol"], name=m["2. name"], region=m.get("4. region"))
            for m in payload.get("bestMatches", [])
            if m.get("3. type") == "Equity"
        ]

    def profile(self, ticker: str) -> CompanyProfile:
        o = self._query(DAY, function="OVERVIEW", symbol=ticker.upper())
        if not o.get("Symbol"):
            raise NotFoundError(
                f"No company profile is available for {ticker.upper()}.", code="unknown_ticker"
            )
        return CompanyProfile(
            ticker=o["Symbol"],
            name=o.get("Name") or o["Symbol"],
            sector=(o.get("Sector") or "").title() or None,
            industry=(o.get("Industry") or "").title() or None,
            description=o.get("Description") or None,
            currency=o.get("Currency") or "USD",
            exchange=o.get("Exchange"),
            shares_outstanding=to_float(o.get("SharesOutstanding")),
            dividend_per_share=to_float(o.get("DividendPerShare")),
            provider_beta=to_float(o.get("Beta")),
            source=f"{SOURCE} OVERVIEW",
            source_date=to_date(o.get("LatestQuarter")),
        )

    def statements(self, ticker: str) -> Statements:
        symbol = ticker.upper()
        parts = [
            self._query(7 * DAY, function=f, symbol=symbol)
            for f in ("INCOME_STATEMENT", "BALANCE_SHEET", "CASH_FLOW")
        ]
        earnings = self._query(7 * DAY, function="EARNINGS", symbol=symbol)
        reported = {e.get("fiscalDateEnding"): e for e in earnings.get("quarterlyEarnings", [])}
        return Statements(
            ticker=symbol,
            annual=self._merge(parts, "annualReports", "annual", reported)[-6:],
            quarterly=self._merge(parts, "quarterlyReports", "quarterly", reported)[-20:],
        )

    @staticmethod
    def _merge(parts: list[dict], section: str, frequency: str, reported: dict) -> list[StatementPeriod]:
        income, balance, cash = (
            {r["fiscalDateEnding"]: r for r in part.get(section, []) if r.get("fiscalDateEnding")}
            for part in parts
        )
        periods = []
        for end in sorted(income):
            i, b, c = income[end], balance.get(end, {}), cash.get(end, {})
            ended = date.fromisoformat(end)
            operating = to_float(i.get("operatingIncome"))
            depreciation = to_float(i.get("depreciationAndAmortization"))
            if depreciation is None:
                depreciation = to_float(c.get("depreciationDepletionAndAmortization"))
            net = to_float(i.get("netIncome"))
            # Diluted share count is not in this feed; the balance sheet count is the closest match.
            shares = to_float(b.get("commonStockSharesOutstanding"))
            operating_cash = to_float(c.get("operatingCashflow"))
            capex = to_float(c.get("capitalExpenditures"))
            short_debt = to_float(b.get("shortTermDebt"))
            long_debt = to_float(b.get("longTermDebt"))
            total_debt = to_float(b.get("shortLongTermDebtTotal"))
            label = f"FY{ended.year}" if frequency == "annual" else f"{ended.strftime('%b %Y')} quarter"
            periods.append(
                StatementPeriod(
                    label=label,
                    period_end=ended,
                    reported_on=to_date(reported.get(end, {}).get("reportedDate")),
                    frequency=frequency,
                    currency=i.get("reportedCurrency") or "USD",
                    source=f"{SOURCE} fundamentals",
                    revenue=to_float(i.get("totalRevenue")),
                    cost_of_revenue=to_float(i.get("costOfRevenue")),
                    gross_profit=to_float(i.get("grossProfit")),
                    research_development=to_float(i.get("researchAndDevelopment")),
                    selling_general_admin=to_float(i.get("sellingGeneralAndAdministrative")),
                    depreciation_amortization=depreciation,
                    operating_income=operating,
                    interest_expense=to_float(i.get("interestExpense")),
                    pretax_income=to_float(i.get("incomeBeforeTax")),
                    income_tax=to_float(i.get("incomeTaxExpense")),
                    net_income=net,
                    ebitda=to_float(i.get("ebitda")),
                    diluted_shares=shares,
                    eps=net / shares if net is not None and shares else None,
                    cash=to_float(b.get("cashAndCashEquivalentsAtCarryingValue")),
                    receivables=to_float(b.get("currentNetReceivables")),
                    inventory=to_float(b.get("inventory")),
                    current_assets=to_float(b.get("totalCurrentAssets")),
                    property_plant_equipment=to_float(b.get("propertyPlantEquipment")),
                    goodwill_intangibles=to_float(b.get("intangibleAssets")),
                    total_assets=to_float(b.get("totalAssets")),
                    payables=to_float(b.get("currentAccountsPayable")),
                    short_term_debt=short_debt,
                    current_liabilities=to_float(b.get("totalCurrentLiabilities")),
                    long_term_debt=long_debt,
                    total_debt=total_debt if total_debt is not None else add_known(short_debt, long_debt),
                    total_liabilities=to_float(b.get("totalLiabilities")),
                    total_equity=to_float(b.get("totalShareholderEquity")),
                    operating_cash_flow=operating_cash,
                    capital_expenditure=capex,
                    free_cash_flow=(
                        operating_cash - capex if operating_cash is not None and capex is not None else None
                    ),
                    dividends_paid=to_float(c.get("dividendPayout")),
                    share_repurchases=to_float(c.get("paymentsForRepurchaseOfCommonStock")),
                )
            )
        return periods

    def history(self, ticker: str) -> pd.DataFrame:
        payload = self._query(
            12 * HOUR,
            function="TIME_SERIES_DAILY",
            symbol=ticker.upper(),
            outputsize="full" if self._full else "compact",
        )
        series = payload.get("Time Series (Daily)")
        if not series:
            raise NotFoundError(f"No price history is available for {ticker.upper()}.", code="unknown_ticker")
        frame = pd.DataFrame.from_dict(series, orient="index").astype(float)
        frame.columns = [re.sub(r"^\d+\.\s*", "", c) for c in frame.columns]
        frame.index = pd.to_datetime(frame.index)
        return frame.sort_index()[["open", "high", "low", "close", "volume"]]

    def universe(self) -> list[str]:
        """Companies whose overview has already been downloaded; screening costs no extra calls."""
        prefix = "av:function=OVERVIEW:symbol="
        with SessionLocal() as db:
            keys = db.query(ProviderPayload.key).filter(ProviderPayload.key.startswith(prefix)).all()
        return sorted(k[0].removeprefix(prefix) for k in keys)

    def indices(self) -> list[IndexQuote]:
        result = []
        for ticker, name, description in INDEX_PROXIES:
            close = self.history(ticker)["close"]
            last, previous = float(close.iloc[-1]), float(close.iloc[-2])
            result.append(
                IndexQuote(
                    ticker=ticker,
                    name=name,
                    description=description,
                    price=last,
                    change=last - previous,
                    change_pct=last / previous - 1,
                    as_of=close.index[-1].date(),
                    sparkline=close.iloc[-60:].tolist(),
                )
            )
        return result

    def movers(self) -> dict[str, list[Quote]]:
        payload = self._query(HOUR, function="TOP_GAINERS_LOSERS")
        as_of = to_date(payload.get("last_updated")) or datetime.now(UTC).date()

        def parse(rows: list[dict]) -> list[Quote]:
            quotes = []
            for r in rows[:5]:
                price = to_float(r.get("price"))
                change = to_float(r.get("change_amount"))
                pct = to_float(r.get("change_percentage"))
                if None in (price, change, pct):
                    continue
                quotes.append(
                    Quote(
                        ticker=r["ticker"],
                        name=r["ticker"],
                        price=price,
                        change=change,
                        change_pct=pct / 100,
                        volume=to_float(r.get("volume")),
                        as_of=as_of,
                    )
                )
            return quotes

        return {
            "gainers": parse(payload.get("top_gainers", [])),
            "losers": parse(payload.get("top_losers", [])),
            "active": parse(payload.get("most_actively_traded", [])),
        }

    def sectors(self) -> list[SectorPerformance]:
        return []  # not offered by this provider; the UI explains the gap

    def news(self, ticker: str | None = None) -> list[NewsItem]:
        params = {"function": "NEWS_SENTIMENT", "limit": "50"}
        if ticker:
            params["tickers"] = ticker.upper()
        payload = self._query(HOUR, **params)
        items = []
        for row in payload.get("feed", [])[:20]:
            url = row.get("url", "")
            items.append(
                NewsItem(
                    headline=row.get("title", ""),
                    summary=row.get("summary", "")[:280],
                    published_at=datetime.strptime(row["time_published"], "%Y%m%dT%H%M%S").replace(
                        tzinfo=UTC
                    ),
                    source=row.get("source", "Unknown"),
                    url=url if url.startswith(("https://", "http://")) else None,
                    tickers=[t["ticker"] for t in row.get("ticker_sentiment", [])][:5],
                )
            )
        return items

    def earnings(self) -> list[EarningsEvent]:
        payload = self._query(DAY, function="EARNINGS_CALENDAR", horizon="3month")
        tracked = set(self.universe())
        events = [
            EarningsEvent(
                ticker=r["symbol"],
                name=r["name"],
                report_date=date.fromisoformat(r["reportDate"]),
                period_end=to_date(r.get("fiscalDateEnding")),
                eps_estimate=to_float(r.get("estimate")),
            )
            for r in payload.get("rows", [])
            if r.get("reportDate")
        ]
        events.sort(key=lambda e: (e.ticker not in tracked, e.report_date))
        return events[:40]
