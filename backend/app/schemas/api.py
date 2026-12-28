"""Request and response bodies specific to the HTTP API."""

import re
from datetime import UTC, date, datetime
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.analytics.ratios import Metric
from app.schemas.market import CompanyProfile, DataMeta, PriceBar, Quote, StatementPeriod


def _ticker(value: str) -> str:
    value = value.strip().upper()
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9.\-]{0,14}", value):
        raise ValueError("Use 1 to 15 letters, digits, dots or hyphens.")
    return value


def _text(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("This field cannot be empty.")
    return value


Ticker = Annotated[str, AfterValidator(_ticker)]
Name = Annotated[str, Field(max_length=80), AfterValidator(_text)]


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# -- accounts --------------------------------------------------------------------------------------


class Password(BaseModel):
    @staticmethod
    def check(value: str) -> str:
        if len(value) < 10:
            raise ValueError("Use at least 10 characters.")
        if len(set(value)) < 5:
            raise ValueError("Use a less repetitive password.")
        return value


StrongPassword = Annotated[str, Field(max_length=128), AfterValidator(Password.check)]


class RegisterRequest(BaseModel):
    email: EmailStr
    password: StrongPassword
    display_name: Name


class LoginRequest(BaseModel):
    email: EmailStr
    password: Annotated[str, Field(max_length=128)]


class UserOut(ORMModel):
    id: str
    email: str
    display_name: str
    is_guest: bool
    risk_free_rate: float
    lookback_days: int


class SessionOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105
    expires_in: int
    user: UserOut


class UserUpdate(BaseModel):
    display_name: Name | None = None
    risk_free_rate: float | None = Field(None, ge=0, le=0.25)
    lookback_days: Literal[126, 252, 504, 756] | None = None


class PasswordChange(BaseModel):
    current_password: Annotated[str, Field(max_length=128)]
    new_password: StrongPassword


# -- companies -------------------------------------------------------------------------------------


class Snapshot(BaseModel):
    """One screener row. None means the metric is missing or not meaningful, never zero."""

    ticker: str
    name: str
    sector: str | None
    industry: str | None
    price: float
    change_pct: float
    market_cap: float | None
    pe: float | None
    pb: float | None
    ps: float | None
    ev_ebitda: float | None
    revenue_growth: float | None
    roe: float | None
    debt_to_equity: float | None
    operating_margin: float | None
    net_margin: float | None
    dividend_yield: float | None


class CompanyOut(BaseModel):
    meta: DataMeta
    profile: CompanyProfile
    quote: Quote
    high_52w: float
    low_52w: float
    metrics: dict[str, Metric]


class HistoryOut(BaseModel):
    meta: DataMeta
    ticker: str
    bars: list[PriceBar]


class StatementsOut(BaseModel):
    meta: DataMeta
    ticker: str
    name: str
    frequency: str
    periods: list[StatementPeriod]


class PeerComparison(BaseModel):
    meta: DataMeta
    scope: str
    peers: list[Snapshot]
    medians: dict[str, float | None]


# -- portfolios ------------------------------------------------------------------------------------


class PortfolioIn(BaseModel):
    name: Name
    description: str = Field("", max_length=280)


class PortfolioOut(ORMModel):
    id: str
    name: str
    description: str
    created_at: datetime


class TransactionIn(BaseModel):
    ticker: Ticker
    kind: Literal["BUY", "SELL", "DIVIDEND"]
    trade_date: date
    quantity: float = Field(gt=0, le=1e9)
    price: float = Field(gt=0, le=1e7)
    fees: float = Field(0, ge=0, le=1e6)

    @field_validator("trade_date")
    @classmethod
    def in_range(cls, value: date) -> date:
        if value > datetime.now(UTC).date():
            raise ValueError("The trade date cannot be in the future.")
        if value.year < 1990:
            raise ValueError("The trade date is too far in the past.")
        return value


class TransactionOut(ORMModel):
    id: str
    ticker: str
    kind: str
    trade_date: date
    quantity: float
    price: float
    fees: float


class HoldingOut(BaseModel):
    ticker: str
    name: str
    sector: str
    quantity: float
    average_cost: float
    cost_basis: float
    price: float | None
    value: float | None
    day_change: float | None
    day_change_pct: float | None
    unrealised: float | None
    unrealised_pct: float | None
    realised: float
    dividends: float
    weight: float | None
    contribution: float | None


class PortfolioSummary(BaseModel):
    meta: DataMeta
    portfolio: PortfolioOut
    value: float
    cost_basis: float
    day_change: float
    day_change_pct: float | None
    unrealised: float
    unrealised_pct: float | None
    realised: float
    dividends: float
    fees: float
    total_return: float
    total_return_pct: float | None
    holdings: list[HoldingOut]
    closed: list[HoldingOut]
    allocation: list[dict[str, Any]]
    sectors: list[dict[str, Any]]
    warnings: list[str]


class PerformanceOut(BaseModel):
    meta: DataMeta
    benchmark: str
    series: list[dict[str, Any]]
    monthly: list[dict[str, Any]]
    stats: dict[str, float | None]
    benchmark_stats: dict[str, float | None]
    start: date | None
    end: date | None
    warnings: list[str]


# -- screener --------------------------------------------------------------------------------------

RANGE_FIELDS = (
    "market_cap", "pe", "revenue_growth", "roe", "debt_to_equity", "net_margin", "operating_margin",
    "dividend_yield",
)  # fmt: skip


class Range(BaseModel):
    min: float | None = None
    max: float | None = None

    @model_validator(mode="after")
    def ordered(self):
        if self.min is not None and self.max is not None and self.min > self.max:
            raise ValueError("The minimum is larger than the maximum.")
        return self


class ScreenFilters(BaseModel):
    model_config = ConfigDict(extra="forbid")
    search: str = Field("", max_length=60)
    sectors: list[Annotated[str, Field(max_length=60)]] = Field([], max_length=30)
    market_cap: Range = Range()
    pe: Range = Range()
    revenue_growth: Range = Range()
    roe: Range = Range()
    debt_to_equity: Range = Range()
    net_margin: Range = Range()
    operating_margin: Range = Range()
    dividend_yield: Range = Range()


class ScreenRequest(BaseModel):
    filters: ScreenFilters = ScreenFilters()
    sort: Literal[
        "ticker", "name", "sector", "price", "change_pct", "market_cap", "pe", "revenue_growth", "roe",
        "debt_to_equity", "net_margin", "operating_margin", "dividend_yield",
    ] = "market_cap"  # fmt: skip
    descending: bool = True


class ScreenResult(BaseModel):
    meta: DataMeta
    total: int
    universe_size: int
    sectors: list[str]
    rows: list[Snapshot]
    coverage_note: str


class SavedScreenIn(BaseModel):
    name: Name
    filters: ScreenFilters


class SavedScreenOut(ORMModel):
    id: str
    name: str
    filters: ScreenFilters
    created_at: datetime


# -- watchlist, documents, AI ------------------------------------------------------------------------


class WatchlistIn(BaseModel):
    note: str = Field("", max_length=280)


class WatchlistRow(BaseModel):
    ticker: str
    name: str
    note: str
    quote: Quote | None
    snapshot: Snapshot | None
    sparkline: list[float]


DocumentKind = Literal[
    "Annual report", "Quarterly report", "Financial statements", "Earnings call transcript",
    "Investor presentation",
]  # fmt: skip


class DocumentOut(ORMModel):
    id: str
    title: str
    kind: str
    ticker: str | None
    page_count: int
    embedding_model: str
    is_sample: bool
    created_at: datetime
    chunk_count: int = 0


class PassageOut(BaseModel):
    document_id: str
    document_title: str
    page: int
    text: str
    score: float


class AskRequest(BaseModel):
    question: Annotated[str, Field(max_length=1500), AfterValidator(_text)]
    conversation_id: str | None = None
    tickers: list[Ticker] = Field([], max_length=3)
    document_ids: list[str] = Field([], max_length=5)


class ReportRequest(BaseModel):
    ticker: Ticker
