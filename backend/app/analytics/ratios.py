"""Company metrics from reported statements. Missing inputs give no value and a stated reason."""

from collections.abc import Callable
from datetime import date

from pydantic import BaseModel

from app.schemas.market import CompanyProfile, StatementPeriod, Statements


class MetricInput(BaseModel):
    label: str
    value: float | None
    unit: str
    period: str


class Metric(BaseModel):
    key: str
    label: str
    group: str
    kind: str  # "reported" (taken from a statement) or "calculated"
    unit: str  # usd, usd_per_share, percent, multiple
    value: float | None
    period: str
    formula: str
    explanation: str
    reason: str | None = None  # why value is missing
    inputs: list[MetricInput] = []


EXPLANATIONS = {
    "market_cap": "What the stock market says the whole company is worth: price times shares.",
    "revenue": "Money earned from customers before any costs are taken off.",
    "net_income": "Profit left for shareholders after every cost, interest and tax.",
    "ebitda": "Operating profit before depreciation. A rough view of cash earning power that ignores "
    "the cost of replacing equipment.",
    "eps": "Net income for each share. It lets you compare profit with the share price.",
    "free_cash_flow": "Cash from operations after capital spending: what is available for dividends, "
    "buybacks, debt or acquisitions.",
    "revenue_growth": "How much revenue changed against the same period a year earlier.",
    "gross_margin": "Share of revenue left after the direct cost of what was sold.",
    "operating_margin": "Share of revenue left after running the business, before interest and tax.",
    "net_margin": "Share of revenue that ends up as profit for shareholders.",
    "fcf_margin": "Share of revenue that turns into free cash.",
    "roe": "Profit earned on shareholders' money. Heavy borrowing can push it up without a better business.",
    "roa": "Profit earned on everything the company owns, however it was paid for.",
    "debt_to_equity": "Borrowings for each dollar of shareholders' money. Normal levels differ by industry.",
    "current_ratio": "Short-term assets for each dollar due within a year. Below 1 can mean tight liquidity.",
    "interest_cover": "How many times operating profit covers the interest bill.",
    "pe": "Dollars paid for one dollar of yearly profit. High values usually mean growth is expected.",
    "pb": "Price against the accounting value of shareholders' equity.",
    "ps": "Price against yearly revenue. Useful when a company has no profit.",
    "ev_ebitda": "Value of the business including net debt, against EBITDA. Easier to compare across "
    "companies with different borrowing.",
    "dividend_yield": "Dividends over the last twelve months as a share of the current price.",
}


def _sum(periods: list[StatementPeriod], field: str) -> float | None:
    values = [getattr(p, field) for p in periods]
    return None if not values or any(v is None for v in values) else sum(values)


def latest_twelve_months(statements: Statements) -> tuple[list[StatementPeriod], list[StatementPeriod], str]:
    """Latest four quarters and the four before; falls back to fiscal years without quarterly data."""
    q = statements.quarterly
    if len(q) >= 4 and (q[-1].period_end - q[-4].period_end).days < 300:
        prior = q[-8:-4] if len(q) >= 8 else []
        return q[-4:], prior, f"12 months to {q[-1].period_end:%d %b %Y}"
    a = statements.annual
    if a:
        return a[-1:], a[-2:-1], a[-1].label
    return [], [], "no reported period"


def compute_metrics(
    profile: CompanyProfile, statements: Statements, price: float, price_date: date
) -> dict[str, Metric]:
    current, prior, period = latest_twelve_months(statements)
    last = current[-1] if current else None
    year_ago = prior[-1] if prior else None
    at_close = f"close {price_date:%d %b %Y}"
    at_balance = f"at {last.period_end:%d %b %Y}" if last else "no reported period"
    metrics: dict[str, Metric] = {}

    def item(label: str, value: float | None, unit: str = "usd", when: str = period) -> MetricInput:
        return MetricInput(label=label, value=value, unit=unit, period=when)

    def put(
        key: str,
        label: str,
        group: str,
        unit: str,
        formula: str,
        inputs: list[MetricInput],
        compute: Callable[..., float],
        guard: Callable[..., str | None] = lambda *_: None,
        kind: str = "calculated",
        when: str = period,
    ) -> None:
        missing = [i.label for i in inputs if i.value is None]
        values = [i.value for i in inputs]
        reason = f"Not reported: {', '.join(missing).lower()}." if missing else guard(*values)
        metrics[key] = Metric(
            key=key, label=label, group=group, kind=kind, unit=unit, formula=formula, inputs=inputs,
            period=when, explanation=EXPLANATIONS[key], reason=reason,
            value=None if reason else compute(*values),
        )  # fmt: skip

    def reported(key: str, label: str, unit: str = "usd") -> float | None:
        value = _sum(current, key)
        text = (
            "Sum of the last four reported quarters" if len(current) == 4 else "Latest reported fiscal year"
        )
        put(key, label, "Results", unit, text, [item(label, value, unit)], lambda v: v, kind="reported")
        return value

    revenue = reported("revenue", "Revenue")
    net_income = reported("net_income", "Net income")
    ebitda = reported("ebitda", "EBITDA")
    eps = reported("eps", "Earnings per share", "usd_per_share")
    fcf = reported("free_cash_flow", "Free cash flow")
    gross = _sum(current, "gross_profit")
    operating = _sum(current, "operating_income")
    interest = _sum(current, "interest_expense")

    def balance(field: str, period_: StatementPeriod | None = last) -> float | None:
        return getattr(period_, field) if period_ else None

    equity, assets, debt = balance("total_equity"), balance("total_assets"), balance("total_debt")
    shares = profile.shares_outstanding
    cap = price * shares if shares else None

    def needs_positive(name: str, position: int = 1):
        return lambda *v: None if v[position] > 0 else f"Not meaningful: {name} is zero or negative."

    put(
        "revenue_growth", "Revenue growth", "Growth", "percent",
        "Revenue / revenue of the same period a year earlier - 1",
        [item("Revenue", revenue), item("Prior-year revenue", _sum(prior, "revenue"), when="prior year")],
        lambda a, b: a / b - 1, needs_positive("prior-year revenue"),
    )  # fmt: skip
    for key, label, value, name in (
        ("gross_margin", "Gross margin", gross, "Gross profit"),
        ("operating_margin", "Operating margin", operating, "Operating income"),
        ("net_margin", "Net profit margin", net_income, "Net income"),
        ("fcf_margin", "Free cash flow margin", fcf, "Free cash flow"),
    ):
        put(
            key, label, "Profitability", "percent", f"{name} / revenue",
            [item(name, value), item("Revenue", revenue)], lambda a, b: a / b, needs_positive("revenue"),
        )  # fmt: skip

    for key, label, end, start, name in (
        ("roe", "Return on equity", equity, balance("total_equity", year_ago), "equity"),
        ("roa", "Return on assets", assets, balance("total_assets", year_ago), "assets"),
    ):
        put(
            key, label, "Profitability", "percent", f"Net income / average of opening and closing {name}",
            [
                item("Net income", net_income),
                item(f"Closing {name}", end, when=at_balance),
                item(f"Opening {name}", start, when="one year earlier"),
            ],
            lambda n, a, b: n / ((a + b) / 2),
            lambda n, a, b, name=name: (
                None if a > 0 and b > 0 else f"Not meaningful: {name} is zero or negative."
            ),
        )  # fmt: skip

    put(
        "debt_to_equity", "Debt to equity", "Balance sheet", "multiple", "Total debt / shareholders' equity",
        [item("Total debt", debt, when=at_balance), item("Equity", equity, when=at_balance)],
        lambda a, b: a / b, needs_positive("equity"), when=at_balance,
    )  # fmt: skip
    put(
        "current_ratio", "Current ratio", "Balance sheet", "multiple", "Current assets / current liabilities",
        [
            item("Current assets", balance("current_assets"), when=at_balance),
            item("Current liabilities", balance("current_liabilities"), when=at_balance),
        ],
        lambda a, b: a / b, needs_positive("current liabilities"), when=at_balance,
    )  # fmt: skip
    put(
        "interest_cover", "Interest cover", "Balance sheet", "multiple", "Operating income / interest expense",
        [item("Operating income", operating), item("Interest expense", interest)],
        lambda a, b: a / b, needs_positive("interest expense"),
    )  # fmt: skip

    put(
        "market_cap", "Market capitalisation", "Valuation", "usd", "Share price x shares outstanding",
        [item("Share price", price, "usd_per_share", at_close), item("Shares", shares, "count", at_balance)],
        lambda a, b: a * b, when=at_close,
    )  # fmt: skip
    put(
        "pe", "Price to earnings", "Valuation", "multiple", "Share price / earnings per share",
        [item("Share price", price, "usd_per_share", at_close), item("EPS", eps, "usd_per_share")],
        lambda a, b: a / b, needs_positive("profit"),
    )  # fmt: skip
    for key, label, name, value, when in (
        ("pb", "Price to book", "Equity", equity, at_balance),
        ("ps", "Price to sales", "Revenue", revenue, period),
    ):
        put(
            key, label, "Valuation", "multiple", f"Market capitalisation / {name.lower()}",
            [item("Market capitalisation", cap, when=at_close), item(name, value, when=when)],
            lambda a, b: a / b, needs_positive(name.lower()),
        )  # fmt: skip
    put(
        "ev_ebitda", "EV to EBITDA", "Valuation", "multiple",
        "(Market capitalisation + total debt - cash) / EBITDA",
        [
            item("Market capitalisation", cap, when=at_close),
            item("Total debt", debt, when=at_balance),
            item("Cash", balance("cash"), when=at_balance),
            item("EBITDA", ebitda),
        ],
        lambda m, d, c, e: (m + d - c) / e, needs_positive("EBITDA", 3),
    )  # fmt: skip
    put(
        "dividend_yield", "Dividend yield", "Valuation", "percent", "Dividends per share (12 months) / price",
        [
            item("Dividends per share", profile.dividend_per_share, "usd_per_share"),
            item("Share price", price, "usd_per_share", at_close),
        ],
        lambda a, b: a / b, needs_positive("price"),
    )  # fmt: skip
    return metrics
