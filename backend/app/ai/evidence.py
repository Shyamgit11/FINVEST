"""Evidence book: the only facts the analyst may cite.

The backend looks up figures and passages first and gives each one an id. The model writes prose
around those ids; it is never asked to recall a number.
"""

from app.analytics.ratios import EXPLANATIONS, Metric, compute_metrics
from app.providers import get_provider
from app.schemas.analysis import Evidence
from app.schemas.market import StatementPeriod

PREFIX = {"fact": "F", "calculation": "C", "document": "D", "definition": "G"}
CURRENCY_SYMBOLS = {"USD": "$", "EUR": "€", "GBP": "£", "INR": "₹"}


def format_value(value: float | None, unit: str | None, currency: str = "USD") -> str:
    if value is None:
        return "not available"
    symbol = CURRENCY_SYMBOLS.get(currency, f"{currency} ")
    sign = "-" if value < 0 else ""
    size = abs(value)
    if unit == "percent":
        return f"{value * 100:.1f}%"
    if unit == "points":
        return f"{value * 100:+.1f} percentage points"
    if unit == "multiple":
        return f"{value:.1f}x"
    if unit == "usd_per_share":
        return f"{sign}{symbol}{size:,.2f}"
    if unit == "usd":
        for scale, suffix in ((1e12, "tn"), (1e9, "bn"), (1e6, "m")):
            if size >= scale:
                return f"{sign}{symbol}{size / scale:,.{1 if scale == 1e6 else 2}f}{suffix}"
        return f"{sign}{symbol}{size:,.0f}"
    return f"{value:,.2f}"


class EvidenceBook:
    def __init__(self) -> None:
        self.items: list[Evidence] = []
        self._by_id: dict[str, Evidence] = {}
        self._by_key: dict[tuple[str, str], Evidence] = {}
        self._counts = dict.fromkeys(PREFIX, 0)
        self.names: dict[str, str] = {}
        self.sectors: dict[str, str | None] = {}

    def add(self, kind: str, key: str | None = None, **fields) -> Evidence:
        self._counts[kind] += 1
        item = Evidence(id=f"{PREFIX[kind]}{self._counts[kind]}", kind=kind, **fields)
        self.items.append(item)
        self._by_id[item.id] = item
        if key:
            self._by_key[(item.ticker or "", key)] = item
        return item

    def get(self, evidence_id: str) -> Evidence | None:
        return self._by_id.get(evidence_id)

    def find(self, ticker: str, key: str) -> Evidence | None:
        item = self._by_key.get((ticker, key))
        return item if item and item.value is not None else None

    def of_kind(self, kind: str) -> list[Evidence]:
        return [i for i in self.items if i.kind == kind]


def _add_metric(book: EvidenceBook, ticker: str, currency: str, source: str, metric: Metric) -> None:
    unit = metric.unit
    missing = f"not available ({metric.reason})" if metric.value is None else None
    book.add(
        "fact" if metric.kind == "reported" else "calculation",
        key=metric.key,
        label=metric.label,
        value=metric.value,
        unit=unit,
        display=missing or format_value(metric.value, unit, currency),
        period=metric.period,
        source=source if metric.kind == "reported" else "Calculated by FINVEST from reported figures",
        formula=metric.formula,
        ticker=ticker,
    )


def _add_quarter(
    book: EvidenceBook, ticker: str, latest: StatementPeriod, prior: StatementPeriod | None
) -> None:
    rows = (
        ("revenue", "Revenue"),
        ("gross_profit", "Gross profit"),
        ("operating_income", "Operating income"),
        ("net_income", "Net income"),
        ("free_cash_flow", "Free cash flow"),
    )
    for tag, period in (("q", latest), ("q_prior", prior)):
        if period is None:
            continue
        for field, label in rows:
            value = getattr(period, field)
            book.add(
                "fact",
                key=f"{tag}_{field}",
                label=f"{label}, {period.label}",
                value=value,
                unit="usd",
                display=format_value(value, "usd", period.currency),
                period=period.label
                + (f", reported {period.reported_on:%d %b %Y}" if period.reported_on else ""),
                source=period.source,
                ticker=ticker,
            )

    def calculated(key: str, label: str, value: float | None, unit: str, formula: str) -> None:
        if value is not None:
            book.add(
                "calculation", key=key, label=label, value=value, unit=unit, display=format_value(value, unit),
                period=latest.label, source="Calculated by FINVEST from reported figures", formula=formula,
                ticker=ticker,
            )  # fmt: skip

    def ratio(period: StatementPeriod | None, field: str) -> float | None:
        if period is None or not period.revenue or getattr(period, field) is None:
            return None
        return getattr(period, field) / period.revenue

    for field, label in rows[1:4]:
        now, before = ratio(latest, field), ratio(prior, field)
        name = {
            "gross_profit": "Gross margin",
            "operating_income": "Operating margin",
            "net_income": "Net margin",
        }[field]
        calculated(f"q_{field}_margin", f"{name}, {latest.label}", now, "percent", f"{label} / revenue")
        if now is not None and before is not None:
            calculated(
                f"q_{field}_margin_change",
                f"Change in {name.lower()} from {prior.label} to {latest.label}",
                now - before,
                "points",
                "Margin now - margin a year earlier",
            )
    for field, label in (rows[0], rows[3]):
        a, b = getattr(latest, field), getattr(prior, field) if prior else None
        if a is not None and b is not None and b > 0:
            calculated(
                f"q_{field}_growth",
                f"{label} change, {latest.label} against {prior.label}",
                a / b - 1,
                "percent",
                "This quarter / same quarter a year earlier - 1",
            )


def add_company(
    book: EvidenceBook, ticker: str, medians: dict[str, float | None] | None, scope: str = ""
) -> None:
    provider = get_provider()
    profile = provider.profile(ticker)
    statements = provider.statements(ticker)
    close = provider.history(ticker)["close"]
    ticker = profile.ticker
    book.names[ticker], book.sectors[ticker] = profile.name, profile.sector
    price_date = close.index[-1].date()
    book.add(
        "fact",
        key="price",
        label="Share price",
        value=float(close.iloc[-1]),
        unit="usd_per_share",
        display=format_value(float(close.iloc[-1]), "usd_per_share", profile.currency),
        period=f"close {price_date:%d %b %Y}",
        source=profile.source,
        ticker=ticker,
    )
    metrics = compute_metrics(profile, statements, float(close.iloc[-1]), price_date)
    for metric in metrics.values():
        _add_metric(book, ticker, profile.currency, profile.source, metric)
    quarters = statements.quarterly
    if quarters:
        latest = quarters[-1]
        prior = next((q for q in quarters if abs((latest.period_end - q.period_end).days - 365) < 20), None)
        _add_quarter(book, ticker, latest, prior)
    for key, value in (medians or {}).items():
        if value is None or key not in metrics:
            continue
        book.add(
            "calculation",
            key=f"median_{key}",
            label=f"Median {metrics[key].label.lower()}: {scope}",
            value=value,
            unit=metrics[key].unit,
            display=format_value(value, metrics[key].unit),
            source="Calculated by FINVEST across covered companies",
            formula="Median of available values",
            ticker=ticker,
        )


RATIO_WORDS = {
    "pe": ("p/e", "price to earnings", "price-to-earnings", "pe ratio"),
    "pb": ("p/b", "price to book", "price-to-book"),
    "ps": ("p/s", "price to sales", "price-to-sales"),
    "ev_ebitda": ("ev/ebitda", "ev to ebitda", "enterprise value"),
    "roe": ("roe", "return on equity"),
    "roa": ("roa", "return on assets"),
    "debt_to_equity": ("debt to equity", "debt-to-equity", "d/e", "leverage"),
    "current_ratio": ("current ratio", "liquidity ratio"),
    "interest_cover": ("interest cover",),
    "operating_margin": ("operating margin",),
    "net_margin": ("net margin", "net profit margin"),
    "gross_margin": ("gross margin",),
    "free_cash_flow": ("free cash flow", "fcf"),
    "ebitda": ("ebitda",),
    "eps": ("eps", "earnings per share"),
    "dividend_yield": ("dividend yield",),
}


def add_definitions(book: EvidenceBook, question: str) -> None:
    text = f" {question.lower()} "
    wanted = [k for k, words in RATIO_WORDS.items() if any(w in text for w in words)]
    if not wanted and "ratio" in text and any(w in text for w in ("explain", "what", "mean")):
        wanted = ["pe", "pb", "roe", "debt_to_equity", "operating_margin", "current_ratio"]
    for key in wanted[:6]:
        label = RATIO_WORDS[key][-1 if key in ("pe", "pb", "ps") else 0]
        names = {"pe": "Price to earnings (P/E)", "pb": "Price to book (P/B)", "ps": "Price to sales (P/S)",
                 "ev_ebitda": "EV to EBITDA", "roe": "Return on equity (ROE)", "roa": "Return on assets (ROA)",
                 "eps": "Earnings per share (EPS)", "ebitda": "EBITDA"}  # fmt: skip
        book.add(
            "definition",
            key=f"definition_{key}",
            label=names.get(key, label.capitalize()),
            display=EXPLANATIONS[key],
            source="FINVEST ratio guide",
        )
