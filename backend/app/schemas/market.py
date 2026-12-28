"""Market and company data shapes shared by providers, services and the API."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel


class DataMeta(BaseModel):
    """Attached to every market response so the UI can never present data without its origin."""

    mode: Literal["demo", "live"]
    provider: str
    as_of: date | None
    label: str
    note: str


class SymbolMatch(BaseModel):
    ticker: str
    name: str
    sector: str | None = None
    region: str | None = None


class CompanyProfile(BaseModel):
    ticker: str
    name: str
    sector: str | None = None
    industry: str | None = None
    description: str | None = None
    currency: str = "USD"
    exchange: str | None = None
    shares_outstanding: float | None = None
    dividend_per_share: float | None = None  # trailing twelve months
    provider_beta: float | None = None
    source: str
    source_date: date | None = None


class StatementPeriod(BaseModel):
    """One reporting period. None means the source did not report the item; it is never estimated."""

    label: str
    period_end: date
    reported_on: date | None = None
    frequency: Literal["annual", "quarterly"]
    currency: str = "USD"
    source: str
    # Income statement
    revenue: float | None = None
    cost_of_revenue: float | None = None
    gross_profit: float | None = None
    research_development: float | None = None
    selling_general_admin: float | None = None
    depreciation_amortization: float | None = None
    operating_income: float | None = None
    interest_expense: float | None = None
    pretax_income: float | None = None
    income_tax: float | None = None
    net_income: float | None = None
    ebitda: float | None = None
    diluted_shares: float | None = None
    eps: float | None = None
    # Balance sheet
    cash: float | None = None
    receivables: float | None = None
    inventory: float | None = None
    current_assets: float | None = None
    property_plant_equipment: float | None = None
    goodwill_intangibles: float | None = None
    total_assets: float | None = None
    payables: float | None = None
    short_term_debt: float | None = None
    current_liabilities: float | None = None
    long_term_debt: float | None = None
    total_debt: float | None = None
    total_liabilities: float | None = None
    total_equity: float | None = None
    # Cash flow
    operating_cash_flow: float | None = None
    capital_expenditure: float | None = None  # positive number: cash spent
    free_cash_flow: float | None = None
    dividends_paid: float | None = None
    share_repurchases: float | None = None
    net_borrowing: float | None = None
    net_change_in_cash: float | None = None


class Statements(BaseModel):
    ticker: str
    annual: list[StatementPeriod]  # oldest first
    quarterly: list[StatementPeriod]


class NewsItem(BaseModel):
    headline: str
    summary: str
    published_at: datetime
    source: str
    url: str | None = None
    tickers: list[str] = []
    simulated: bool = False


class EarningsEvent(BaseModel):
    ticker: str
    name: str
    report_date: date
    period_end: date | None = None
    eps_estimate: float | None = None
    simulated: bool = False


class Quote(BaseModel):
    ticker: str
    name: str
    price: float
    change: float
    change_pct: float
    volume: float | None = None
    as_of: date


class IndexQuote(Quote):
    description: str
    sparkline: list[float]


class SectorPerformance(BaseModel):
    sector: str
    day_pct: float
    month_pct: float
    ytd_pct: float
    companies: int


class PriceBar(BaseModel):
    date: date
    open: float
    high: float
    low: float
    close: float
    volume: float
