"""Demo market: a deterministic simulator with internally consistent accounts and prices.

* Statements roll forward one quarter at a time, so balance sheets balance and the cash flow
  statement explains the change in cash.
* Prices follow a factor model: company trend + beta x market + sector + company-specific noise.
  Shocks are Student-t with a slowly varying market volatility, which gives fat tails and
  volatility clustering for the risk module to find.
* Random numbers are drawn row by row from fixed seeds. Extending the simulation by a day never
  rewrites an earlier day, so stored transactions stay consistent with past prices.
"""

import math
import threading
import zlib
from datetime import UTC, date, datetime, time, timedelta

import numpy as np
import pandas as pd

from app.core.config import get_settings
from app.core.errors import NotFoundError
from app.providers.demo_universe import BY_TICKER, COMPANIES, INDEX_BY_TICKER, INDICES, DemoCompany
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

SOURCE = "FINVEST demo simulator (fictional company)"
PRICE_START = date(2021, 1, 4)
FIRST_QUARTER = (2020, 1)
MILLION = 1_000_000
TAX_RATE = 0.21
T_DF = 5
T_SCALE = math.sqrt((T_DF - 2) / T_DF)  # rescales Student-t draws to unit variance
SEASONALITY = {
    "Consumer Discretionary": (0.90, 0.97, 0.98, 1.15),
    "Consumer Staples": (0.98, 0.99, 1.00, 1.03),
    "Utilities": (1.08, 0.93, 0.95, 1.04),
}


def _seed(name: str) -> int:
    return zlib.crc32(f"finvest-demo-v1:{name}".encode())


def _quarter_end(year: int, quarter: int) -> date:
    month = quarter * 3
    first_of_next = date(year + (month == 12), month % 12 + 1, 1)
    return first_of_next - timedelta(days=1)


def _report_lag(ticker: str) -> int:
    return 24 + _seed(ticker) % 19  # days between quarter end and results, 24 to 42


def _next_weekday(day: date) -> date:
    return day + timedelta(days={5: 2, 6: 1}.get(day.weekday(), 0))


class DemoProvider:
    benchmark = "FVX500.SIM"
    benchmark_name = "FVX 500 (simulated)"

    def __init__(self, as_of: date | None = None) -> None:
        self._fixed_as_of = as_of
        self._lock = threading.RLock()
        self._built_for: date | None = None
        self._prices: dict[str, pd.DataFrame] = {}
        self._statements: dict[str, Statements] = {}

    # -- simulation -------------------------------------------------------------------------

    def _today(self) -> date:
        return self._fixed_as_of or datetime.now(UTC).date()

    def _ensure_built(self) -> None:
        today = self._today()
        if self._built_for == today:
            return
        with self._lock:
            if self._built_for == today:
                return
            statements = {c.ticker: self._simulate_statements(c, today) for c in COMPANIES}
            prices = self._simulate_prices(statements, today)
            self._statements, self._prices, self._built_for = statements, prices, today

    @staticmethod
    def _simulate_statements(c: DemoCompany, today: date) -> Statements:
        rng = np.random.default_rng(_seed(c.ticker))
        lag = timedelta(days=_report_lag(c.ticker))
        season = SEASONALITY.get(c.sector, (0.98, 0.99, 1.00, 1.03))

        def money(value: float) -> float:
            return round(value, 1) * MILLION

        revenue0 = c.revenue * MILLION
        depreciation_rate = 1 / (c.asset_life * 4)
        ppe = money(c.revenue * c.capex / depreciation_rate)
        debt = money(c.revenue * 4 * c.debt_to_revenue)
        cash = money(c.revenue * (1.1 if c.gross_margin > c.rnd + c.sga + 0.05 else 3.0))
        receivables = money(c.revenue * 0.55)
        inventory = money(c.revenue * (1 - c.gross_margin) * c.inventory_days / 91)
        payables = money(c.revenue * (1 - c.gross_margin) * 0.45)
        goodwill = money(c.revenue * 1.1)
        other_liabilities = money(c.revenue * 0.6)
        equity = cash + receivables + inventory + ppe + goodwill - payables - debt - other_liabilities
        shares = round(c.revenue / 9 + 40, 1) * MILLION

        quarters: list[StatementPeriod] = []
        year, quarter = FIRST_QUARTER
        index = 0
        while (end := _quarter_end(year, quarter)) + lag <= today:
            z = rng.standard_normal(4)
            years = index / 4
            # Growth fades slowly towards 4% so that long horizons stay plausible.
            growth_years = (1 - math.exp(-0.12 * years)) / 0.12
            log_revenue = growth_years * math.log1p(c.growth) + (years - growth_years) * math.log1p(0.04)
            revenue = money(revenue0 / MILLION * math.exp(log_revenue + 0.018 * z[0]) * season[quarter - 1])
            drift = c.margin_drift * min(years, 6)
            gross_margin = min(max(c.gross_margin + drift + 0.007 * z[1], 0.02), 0.92)
            cost = money(revenue / MILLION * (1 - gross_margin))
            gross = revenue - cost
            scale = 1 - 0.05 * min(years, 6) * (c.growth > 0.15)  # operating leverage for fast growers
            rnd = money(revenue / MILLION * c.rnd * scale * (1 + 0.03 * z[2]))
            sga = money(revenue / MILLION * c.sga * scale * (1 + 0.03 * z[3]))
            depreciation = money(ppe / MILLION * depreciation_rate)
            operating = gross - rnd - sga - depreciation
            interest = money(debt / MILLION * (0.045 + 0.004 * min(c.debt_to_revenue, 4)) / 4)
            pretax = operating - interest
            tax = money(max(pretax, 0) / MILLION * TAX_RATE)
            net = pretax - tax
            stock_comp = money(revenue / MILLION * (0.03 if c.rnd > 0.1 else 0.006))

            new_receivables = money(revenue / MILLION * 0.55)
            new_inventory = money(cost / MILLION * c.inventory_days / 91)
            new_payables = money(cost / MILLION * 0.45)
            working_capital = (
                (new_receivables - receivables) + (new_inventory - inventory) - (new_payables - payables)
            )
            operating_cash = net + depreciation + stock_comp - working_capital
            capex = money(revenue / MILLION * c.capex)
            dividends = money(max(net, 0) / MILLION * c.payout)
            repurchases = money(max(net, 0) / MILLION * c.buyback)
            borrowing = money((revenue * 4 * c.debt_to_revenue - debt) / MILLION * 0.10)
            projected = cash + operating_cash - capex - dividends - repurchases + borrowing
            minimum_cash = 0.35 * revenue
            if projected < minimum_cash:
                borrowing += money((minimum_cash - projected) / MILLION)
            change = operating_cash - capex - dividends - repurchases + borrowing

            cash += change
            debt += borrowing
            ppe += capex - depreciation
            equity += net + stock_comp - dividends - repurchases
            receivables, inventory, payables = new_receivables, new_inventory, new_payables
            shares *= 1 - 0.006 * c.buyback + (0.002 if c.rnd > 0.1 else 0)
            short_debt = money(debt / MILLION * 0.12)
            current_liabilities = payables + short_debt + other_liabilities * 0.5

            quarters.append(
                StatementPeriod(
                    label=f"Q{quarter} {year}",
                    period_end=end,
                    reported_on=_next_weekday(end + lag),
                    frequency="quarterly",
                    source=SOURCE,
                    revenue=revenue,
                    cost_of_revenue=cost,
                    gross_profit=gross,
                    research_development=rnd,
                    selling_general_admin=sga,
                    depreciation_amortization=depreciation,
                    operating_income=operating,
                    interest_expense=interest,
                    pretax_income=pretax,
                    income_tax=tax,
                    net_income=net,
                    ebitda=operating + depreciation,
                    diluted_shares=shares,
                    eps=net / shares,
                    cash=cash,
                    receivables=receivables,
                    inventory=inventory,
                    current_assets=cash + receivables + inventory,
                    property_plant_equipment=ppe,
                    goodwill_intangibles=goodwill,
                    total_assets=cash + receivables + inventory + ppe + goodwill,
                    payables=payables,
                    short_term_debt=short_debt,
                    current_liabilities=current_liabilities,
                    long_term_debt=debt - short_debt,
                    total_debt=debt,
                    total_liabilities=payables + debt + other_liabilities,
                    total_equity=equity,
                    operating_cash_flow=operating_cash,
                    capital_expenditure=capex,
                    free_cash_flow=operating_cash - capex,
                    dividends_paid=dividends,
                    share_repurchases=repurchases,
                    net_borrowing=borrowing,
                    net_change_in_cash=change,
                )
            )
            index += 1
            year, quarter = (year + 1, 1) if quarter == 4 else (year, quarter + 1)
        return Statements(ticker=c.ticker, annual=annualise(quarters), quarterly=quarters)

    @staticmethod
    def _simulate_prices(statements: dict[str, Statements], today: date) -> dict[str, pd.DataFrame]:
        dates = pd.bdate_range(PRICE_START, today - timedelta(days=1))
        n = len(dates)
        years = np.arange(n) / 252

        def shocks(name: str, width: int = 1) -> np.ndarray:
            return np.random.default_rng(_seed(name)).standard_t(T_DF, size=(n, width)) * T_SCALE

        def accumulate(steps: np.ndarray, half_life_years: float) -> np.ndarray:
            """Random walk with weak mean reversion: keeps multi-year valuations in a sane range."""
            decay = 0.5 ** (1 / (half_life_years * 252))
            out = np.empty_like(steps)
            level = 0.0
            for i, step in enumerate(steps):
                level = level * decay + step
                out[i] = level
            return out

        market_z = shocks("market")[:, 0]
        vol_z = np.random.default_rng(_seed("volatility")).standard_normal(n)
        volatility = np.empty(n)
        state = 0.0
        for i in range(n):
            state = 0.985 * state + 0.07 * vol_z[i] - 0.05 * (market_z[i - 1] if i else 0)
            volatility[i] = 0.0085 * math.exp(min(max(state, -0.9), 1.3))
        market = accumulate(volatility * market_z, 4)
        sectors = {
            s: accumulate(0.005 * shocks(f"sector:{s}")[:, 0], 2) for s in {c.sector for c in COMPANIES}
        }

        def bars(name: str, close: np.ndarray, base_volume: float) -> pd.DataFrame:
            z = np.random.default_rng(_seed(f"bars:{name}")).standard_normal((n, 4))
            previous = np.concatenate([[close[0]], close[:-1]])
            open_ = previous * np.exp(0.003 * z[:, 0])
            high = np.maximum(open_, close) * np.exp(0.005 * np.abs(z[:, 1]))
            low = np.minimum(open_, close) * np.exp(-0.005 * np.abs(z[:, 2]))
            move = np.abs(np.log(close / previous))
            volume = base_volume * np.exp(0.25 * z[:, 3]) * (1 + 12 * move)
            frame = pd.DataFrame(
                {"open": open_, "high": high, "low": low, "close": close}, index=dates
            ).round(2)
            frame["volume"] = volume.round(0)
            return frame

        prices: dict[str, pd.DataFrame] = {}
        for c in COMPANIES:
            quarters = statements[c.ticker].quarterly
            # Calibrated on a fixed window (2020 to 2024) so that history never changes later.
            first, later = quarters[:4], quarters[16:20]
            shares = first[-1].diluted_shares
            earnings0 = sum(q.net_income for q in first)
            earnings1 = sum(q.net_income for q in later)
            if earnings0 > 0:
                base = c.multiple * earnings0 / shares
                trend = min(max((earnings1 / earnings0) ** 0.25 - 1, -0.04), 0.24) if earnings1 > 0 else -0.04
            else:
                base = c.multiple * sum(q.revenue for q in first) / shares
                trend = 0.6 * c.growth
            noise = accumulate(c.idio_vol / math.sqrt(252) * shocks(f"idio:{c.ticker}")[:, 0], 2)
            fade = (1 - np.exp(-0.12 * years)) / 0.12
            log_price = fade * math.log1p(trend) + (years - fade) * math.log1p(0.05)
            close = base * np.exp(log_price + c.beta * market + sectors[c.sector] + noise)
            prices[c.ticker] = bars(c.ticker, close, shares * 0.004)
        for i in INDICES:
            noise = accumulate(i.idio_vol / math.sqrt(252) * shocks(f"index:{i.ticker}")[:, 0], 3)
            close = i.level * np.exp(years * math.log1p(i.drift) + i.beta * market + noise)
            prices[i.ticker] = bars(i.ticker, close, 2.5e9)
        return prices

    # -- provider contract --------------------------------------------------------------------

    def meta(self) -> DataMeta:
        self._ensure_built()
        return DataMeta(
            mode="demo",
            provider="FINVEST demo simulator",
            as_of=self._prices[self.benchmark].index[-1].date(),
            label="Simulated data",
            note="Fictional companies with simulated prices and accounts. Not market data.",
        )

    @staticmethod
    def _company(ticker: str) -> DemoCompany:
        company = BY_TICKER.get(ticker.upper())
        if not company:
            raise NotFoundError(
                f"No company with ticker {ticker.upper()} in the demo universe.", code="unknown_ticker"
            )
        return company

    def search(self, query: str) -> list[SymbolMatch]:
        q = query.strip().lower()
        ranked = sorted(
            (c for c in COMPANIES if q in c.ticker.lower() or q in c.name.lower() or q in c.industry.lower()),
            key=lambda c: (not c.ticker.lower().startswith(q), not c.name.lower().startswith(q), c.name),
        )
        return [
            SymbolMatch(ticker=c.ticker, name=c.name, sector=c.sector, region="Fictional")
            for c in ranked[:10]
        ]

    def profile(self, ticker: str) -> CompanyProfile:
        c = self._company(ticker)
        self._ensure_built()
        quarters = self._statements[c.ticker].quarterly
        last = quarters[-1]
        dividends = sum(q.dividends_paid / q.diluted_shares for q in quarters[-4:])
        return CompanyProfile(
            ticker=c.ticker,
            name=c.name,
            sector=c.sector,
            industry=c.industry,
            description=f"{c.description} This company is fictional.",
            exchange="Simulated exchange",
            shares_outstanding=last.diluted_shares,
            dividend_per_share=dividends,
            source=SOURCE,
            source_date=last.reported_on,
        )

    def statements(self, ticker: str) -> Statements:
        c = self._company(ticker)
        self._ensure_built()
        return self._statements[c.ticker]

    def history(self, ticker: str) -> pd.DataFrame:
        self._ensure_built()
        ticker = ticker.upper()
        if ticker not in self._prices:
            self._company(ticker)
        return self._prices[ticker]

    def universe(self) -> list[str]:
        return [c.ticker for c in COMPANIES]

    def _quote(self, ticker: str, name: str) -> Quote:
        frame = self.history(ticker)
        last, previous = frame["close"].iloc[-1], frame["close"].iloc[-2]
        return Quote(
            ticker=ticker,
            name=name,
            price=last,
            change=last - previous,
            change_pct=last / previous - 1,
            volume=frame["volume"].iloc[-1],
            as_of=frame.index[-1].date(),
        )

    def indices(self) -> list[IndexQuote]:
        return [
            IndexQuote(
                **self._quote(i.ticker, i.name).model_dump(),
                description=i.description,
                sparkline=self.history(i.ticker)["close"].iloc[-60:].tolist(),
            )
            for i in INDICES
        ]

    def movers(self) -> dict[str, list[Quote]]:
        quotes = sorted((self._quote(c.ticker, c.name) for c in COMPANIES), key=lambda q: q.change_pct)
        by_volume = sorted(quotes, key=lambda q: -(q.volume or 0) * q.price)
        return {"gainers": quotes[::-1][:5], "losers": quotes[:5], "active": by_volume[:5]}

    def sectors(self) -> list[SectorPerformance]:
        self._ensure_built()
        result = []
        for sector in sorted({c.sector for c in COMPANIES}):
            members = [self._prices[c.ticker]["close"] for c in COMPANIES if c.sector == sector]
            year_start = pd.Timestamp(members[0].index[-1].year, 1, 1)

            def average(change, members=members) -> float:
                return float(np.mean([change(close) for close in members]))

            result.append(
                SectorPerformance(
                    sector=sector,
                    day_pct=average(lambda s: s.iloc[-1] / s.iloc[-2] - 1),
                    month_pct=average(lambda s: s.iloc[-1] / s.iloc[-22] - 1),
                    ytd_pct=average(lambda s, start=year_start: s.iloc[-1] / s[s.index < start].iloc[-1] - 1),
                    companies=len(members),
                )
            )
        return sorted(result, key=lambda s: -s.day_pct)

    def news(self, ticker: str | None = None) -> list[NewsItem]:
        """Headlines derived from simulated events, so they always agree with the charts."""
        companies = [self._company(ticker)] if ticker else list(COMPANIES)
        self._ensure_built()
        items: list[NewsItem] = []

        def add(day: date, hour: int, headline: str, summary: str, symbol: str) -> None:
            items.append(
                NewsItem(
                    headline=headline,
                    summary=summary,
                    published_at=datetime.combine(day, time(hour, 5), UTC),
                    source="Demo generator",
                    tickers=[symbol],
                    simulated=True,
                )
            )

        for c in companies:
            quarters = self._statements[c.ticker].quarterly
            for i in range(len(quarters) - (4 if ticker else 1), len(quarters)):
                q, prior = quarters[i], quarters[i - 4]
                if q.reported_on > self._today():
                    continue
                growth = q.revenue / prior.revenue - 1
                verb = "rises" if growth >= 0 else "falls"
                result = "profit" if q.net_income >= 0 else "loss"
                add(
                    q.reported_on,
                    12,
                    f"{c.name} {q.label} revenue {verb} {abs(growth):.1%} from a year earlier",
                    f"Revenue was ${q.revenue / 1e6:,.0f}m with a net {result} of "
                    f"${abs(q.net_income) / 1e6:,.0f}m. Operating margin was "
                    f"{q.operating_income / q.revenue:.1%}, compared with "
                    f"{prior.operating_income / prior.revenue:.1%} a year earlier.",
                    c.ticker,
                )
            close = self._prices[c.ticker]["close"]
            moves = close.pct_change().iloc[-(120 if ticker else 8) :]
            threshold = 2.0 * close.pct_change().iloc[-252:].std()
            for stamp, move in moves[moves.abs() > threshold].items():
                add(
                    stamp.date(),
                    21,
                    f"{c.name} shares close {'up' if move > 0 else 'down'} {abs(move):.1%}",
                    f"The simulated price ended at ${close[stamp]:,.2f}, a daily move of more than twice its "
                    "one-year standard deviation.",
                    c.ticker,
                )
        items.sort(key=lambda i: i.published_at, reverse=True)
        return items[:20]

    def earnings(self) -> list[EarningsEvent]:
        self._ensure_built()
        events = []
        for c in COMPANIES:
            last = self._statements[c.ticker].quarterly[-1].period_end
            quarter = last.month // 3
            end = _quarter_end(last.year + (quarter == 4), quarter % 4 + 1)
            events.append(
                EarningsEvent(
                    ticker=c.ticker,
                    name=c.name,
                    period_end=end,
                    report_date=_next_weekday(end + timedelta(days=_report_lag(c.ticker))),
                    simulated=True,
                )
            )
        return sorted(events, key=lambda e: e.report_date)

    @staticmethod
    def index_name(ticker: str) -> str | None:
        index = INDEX_BY_TICKER.get(ticker)
        return index.name if index else None


FLOW_FIELDS = (
    "revenue", "cost_of_revenue", "gross_profit", "research_development", "selling_general_admin",
    "depreciation_amortization", "operating_income", "interest_expense", "pretax_income", "income_tax",
    "net_income", "ebitda", "operating_cash_flow", "capital_expenditure", "free_cash_flow",
    "dividends_paid", "share_repurchases", "net_borrowing", "net_change_in_cash",
)  # fmt: skip


def annualise(quarters: list[StatementPeriod]) -> list[StatementPeriod]:
    """Fiscal years from four quarters: flows are summed, balances taken from the last quarter."""
    years = []
    for start in range(0, len(quarters) - 3, 4):
        group = quarters[start : start + 4]
        last = group[-1]
        flows = {f: sum(getattr(q, f) for q in group) for f in FLOW_FIELDS}
        shares = sum(q.diluted_shares for q in group) / 4
        years.append(
            last.model_copy(
                update={
                    **flows,
                    "label": f"FY{last.period_end.year}",
                    "frequency": "annual",
                    "diluted_shares": shares,
                    "eps": flows["net_income"] / shares,
                }
            )
        )
    return years


def build_demo_provider() -> DemoProvider:
    return DemoProvider(get_settings().demo_as_of)
