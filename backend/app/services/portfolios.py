"""Portfolio use cases: ledger changes, valuation, performance and risk."""

import logging

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.analytics.portfolio import (
    LedgerError,
    Performance,
    Position,
    Trade,
    build_positions,
    money_weighted_return,
    performance,
)
from app.core.errors import AppError, ConflictError, NotFoundError
from app.models import Portfolio, Transaction, User
from app.providers import get_provider
from app.quantitative import risk
from app.repositories.portfolios import PortfolioRepository
from app.schemas.api import (
    HoldingOut,
    PerformanceOut,
    PortfolioIn,
    PortfolioOut,
    PortfolioSummary,
    TransactionIn,
)

logger = logging.getLogger("finvest.portfolio")


def to_trades(transactions: list[Transaction]) -> list[Trade]:
    ordered = sorted(transactions, key=lambda t: (t.trade_date, t.sequence))
    return [
        Trade(t.ticker, t.kind, t.trade_date, float(t.quantity), float(t.price), float(t.fees))
        for t in ordered
    ]


class PortfolioService:
    def __init__(self, db: Session, user: User) -> None:
        self.db, self.user = db, user
        self.repo = PortfolioRepository(db, user.id)

    # -- changes --------------------------------------------------------------------------------

    def create(self, body: PortfolioIn) -> Portfolio:
        if len(self.repo.list_all()) >= 20:
            raise ConflictError("You can keep up to 20 portfolios.")
        if self.repo.name_taken(body.name):
            raise ConflictError("You already have a portfolio with this name.")
        portfolio = self.repo.add(body.name, body.description)
        self.db.commit()
        return portfolio

    def update(self, portfolio_id: str, body: PortfolioIn) -> Portfolio:
        portfolio = self.repo.get(portfolio_id)
        if self.repo.name_taken(body.name, exclude_id=portfolio_id):
            raise ConflictError("You already have a portfolio with this name.")
        portfolio.name, portfolio.description = body.name, body.description
        self.db.commit()
        return portfolio

    def delete(self, portfolio_id: str) -> None:
        self.db.delete(self.repo.get(portfolio_id))
        self.db.commit()

    def add_transaction(self, portfolio_id: str, body: TransactionIn) -> Transaction:
        portfolio = self.repo.get(portfolio_id)
        if len(portfolio.transactions) >= 2000:
            raise ConflictError("A portfolio can hold up to 2,000 transactions.")
        get_provider().history(body.ticker)  # refuses tickers that could never be valued
        transaction = Transaction(
            **body.model_dump(), portfolio_id=portfolio.id, sequence=self.repo.next_sequence(portfolio.id)
        )
        self._check_ledger([*portfolio.transactions, transaction])
        self.db.add(transaction)
        self.db.commit()
        return transaction

    def delete_transaction(self, portfolio_id: str, transaction_id: str) -> None:
        portfolio = self.repo.get(portfolio_id)
        transaction = next((t for t in portfolio.transactions if t.id == transaction_id), None)
        if not transaction:
            raise NotFoundError("Transaction not found.")
        self._check_ledger([t for t in portfolio.transactions if t.id != transaction_id])
        self.db.delete(transaction)
        self.db.commit()

    @staticmethod
    def _check_ledger(transactions: list[Transaction]) -> None:
        try:
            build_positions(to_trades(transactions))
        except LedgerError as exc:
            raise ConflictError(str(exc), code="invalid_ledger") from exc

    # -- reads ----------------------------------------------------------------------------------

    @staticmethod
    def _histories(tickers: list[str]) -> tuple[dict[str, pd.DataFrame], list[str]]:
        frames, warnings = {}, []
        for ticker in tickers:
            try:
                frames[ticker] = get_provider().history(ticker)
            except AppError as exc:
                warnings.append(f"{ticker} has no price right now and is left out of totals. {exc.message}")
        return frames, warnings

    def summary(self, portfolio_id: str) -> PortfolioSummary:
        portfolio = self.repo.get(portfolio_id)
        provider = get_provider()
        positions = build_positions(to_trades(portfolio.transactions))
        frames, warnings = self._histories(list(positions))

        def describe(p: Position) -> HoldingOut:
            name, sector = p.ticker, "Unclassified"
            try:
                profile = provider.profile(p.ticker)
                name, sector = profile.name, profile.sector or sector
            except AppError as exc:
                logger.warning("No profile for %s: %s", p.ticker, exc.code)
            frame = frames.get(p.ticker)
            held = p.quantity > 0
            price = previous = None
            if frame is not None and len(frame) > 1:
                price, previous = float(frame["close"].iloc[-1]), float(frame["close"].iloc[-2])
            value = p.quantity * price if price is not None else None
            return HoldingOut(
                ticker=p.ticker,
                name=name,
                sector=sector,
                quantity=p.quantity,
                average_cost=p.average_cost,
                cost_basis=p.cost,
                price=price,
                value=value,
                day_change=p.quantity * (price - previous) if price is not None else None,
                day_change_pct=price / previous - 1 if price is not None else None,
                unrealised=value - p.cost if held and value is not None else None,
                unrealised_pct=value / p.cost - 1 if held and value is not None and p.cost > 0 else None,
                realised=p.realised,
                dividends=p.dividends,
                weight=None,
                contribution=None,
            )

        rows = [describe(p) for p in positions.values()]
        holdings = [r for r in rows if r.quantity > 0]
        closed = [r for r in rows if r.quantity <= 0]
        priced = [h for h in holdings if h.value is not None]
        value = sum(h.value for h in priced)
        cost = sum(h.cost_basis for h in priced)
        for h in priced:
            h.weight = h.value / value if value else None
            # Share of the open positions' percentage gain that this holding explains.
            h.contribution = h.unrealised / cost if cost else None
        holdings.sort(key=lambda h: -(h.value or 0))

        sectors: dict[str, float] = {}
        for h in priced:
            sectors[h.sector] = sectors.get(h.sector, 0) + h.value
        day_change = sum(h.day_change for h in priced)
        opening = value - day_change
        unrealised = value - cost
        realised = sum(p.realised for p in positions.values())
        dividends = sum(p.dividends for p in positions.values())
        invested = sum(p.invested for p in positions.values())
        total = unrealised + realised + dividends
        return PortfolioSummary(
            meta=provider.meta(),
            portfolio=PortfolioOut.model_validate(portfolio),
            value=value,
            cost_basis=cost,
            day_change=day_change,
            day_change_pct=day_change / opening if opening > 0 else None,
            unrealised=unrealised,
            unrealised_pct=unrealised / cost if cost else None,
            realised=realised,
            dividends=dividends,
            fees=sum(p.fees for p in positions.values()),
            total_return=total,
            total_return_pct=total / invested if invested else None,
            holdings=holdings,
            closed=closed,
            allocation=[
                {"name": h.ticker, "value": h.value, "weight": h.weight} for h in holdings if h.value
            ],
            sectors=[
                {"name": s, "value": v, "weight": v / value}
                for s, v in sorted(sectors.items(), key=lambda kv: -kv[1])
            ],
            warnings=warnings,
        )

    def _performance(self, portfolio: Portfolio) -> tuple[Performance, list[Trade]]:
        trades = to_trades(portfolio.transactions)
        frames, warnings = self._histories(sorted({t.ticker for t in trades}))
        closes = pd.DataFrame({t: f["close"] for t, f in frames.items()})
        result = performance(trades, closes)
        result.warnings.extend(warnings)
        return result, trades

    def performance(self, portfolio_id: str) -> PerformanceOut:
        provider = get_provider()
        perf, trades = self._performance(self.repo.get(portfolio_id))
        if perf.value.empty:
            return PerformanceOut(
                meta=provider.meta(), benchmark=provider.benchmark_name, series=[], monthly=[], stats={},
                benchmark_stats={}, start=None, end=None, warnings=perf.warnings,
            )  # fmt: skip
        index = perf.value.index
        market = provider.history(provider.benchmark)["close"]
        # The day before the start is needed for the benchmark's first daily return.
        market_returns = market.pct_change(fill_method=None).reindex(index).fillna(0.0)
        market_growth = (1 + market_returns).cumprod()
        growth = perf.growth
        drawdown = risk.drawdown_series(perf.returns)
        series = [
            {
                "date": d.date(),
                "value": round(v, 2),
                "invested": round(i, 2),
                "return": g - 1,
                "benchmark": b - 1,
                "drawdown": dd,
            }
            for d, v, i, g, b, dd in zip(
                index, perf.value, perf.invested, growth, market_growth, drawdown, strict=True
            )
        ]
        monthly = [
            {"month": f"{period}", "portfolio": float(a), "benchmark": float(b)}
            for (period, a), b in zip(
                (1 + perf.returns).groupby(index.to_period("M")).prod().sub(1).items(),
                (1 + market_returns).groupby(index.to_period("M")).prod().sub(1),
                strict=True,
            )
        ]
        days = (index[-1] - index[0]).days
        rf = self.user.risk_free_rate

        def describe(returns: pd.Series) -> dict[str, float | None]:
            total = float((1 + returns).prod() - 1)
            enough = len(returns) >= risk.MIN_OBSERVATIONS
            return {
                "total_return": total,
                "cagr": risk.cagr(1.0, 1 + total, days),
                "volatility": risk.annualised_volatility(returns) if enough else None,
                "sharpe": risk.sharpe_ratio(returns, rf) if enough else None,
                "max_drawdown": risk.max_drawdown(returns).depth,
            }

        stats = describe(perf.returns)
        benchmark_stats = describe(market_returns)
        stats["excess_return"] = stats["total_return"] - benchmark_stats["total_return"]
        stats["money_weighted_return"] = money_weighted_return(
            trades, float(perf.value.iloc[-1]), index[-1].date()
        )
        return PerformanceOut(
            meta=provider.meta(),
            benchmark=provider.benchmark_name,
            series=series,
            monthly=monthly,
            stats=stats,
            benchmark_stats=benchmark_stats,
            start=index[0].date(),
            end=index[-1].date(),
            warnings=perf.warnings,
        )

    def compare(self) -> dict:
        """Growth of every portfolio, each from its own first transaction."""
        rows = []
        for portfolio in self.repo.list_all():
            perf, _ = self._performance(portfolio)
            if perf.value.empty:
                continue
            returns = perf.returns
            enough = len(returns) >= risk.MIN_OBSERVATIONS
            total = float(perf.growth.iloc[-1] - 1)
            days = (returns.index[-1] - returns.index[0]).days
            rows.append(
                {
                    "id": portfolio.id,
                    "name": portfolio.name,
                    "value": float(perf.value.iloc[-1]),
                    "start": returns.index[0].date(),
                    "total_return": total,
                    "cagr": risk.cagr(1, 1 + total, days),
                    "volatility": risk.annualised_volatility(returns) if enough else None,
                    "sharpe": risk.sharpe_ratio(returns, self.user.risk_free_rate) if enough else None,
                    "max_drawdown": risk.max_drawdown(returns).depth,
                    "series": [
                        {"date": d.date(), "return": g - 1}
                        for d, g in list(perf.growth.items())[:: max(1, len(returns) // 250)]
                    ],
                }
            )
        return {"meta": get_provider().meta(), "portfolios": rows}

    def risk(self, portfolio_id: str, confidence: float, lookback: int, risk_free: float) -> dict:
        """Risk of today's holdings: current weights applied to past returns of each asset."""
        portfolio = self.repo.get(portfolio_id)
        provider = get_provider()
        positions = {
            t: p for t, p in build_positions(to_trades(portfolio.transactions)).items() if p.quantity > 0
        }
        frames, warnings = self._histories(sorted(positions))
        base = {
            "meta": provider.meta(),
            "portfolio": PortfolioOut.model_validate(portfolio),
            "warnings": warnings,
        }
        if not frames:
            return {**base, "available": False, "reason": "Add a holding to measure its risk."}
        closes = pd.DataFrame({t: f["close"] for t, f in frames.items()})
        returns = risk.simple_returns(closes).dropna().iloc[-lookback:]
        if len(returns) < risk.MIN_OBSERVATIONS:
            return {
                **base,
                "available": False,
                "reason": f"At least {risk.MIN_OBSERVATIONS} shared daily returns are needed.",
            }
        if len(returns) < lookback:
            warnings.append(f"Only {len(returns)} of the requested {lookback} daily returns are available.")
        values = pd.Series({t: positions[t].quantity * float(closes[t].dropna().iloc[-1]) for t in frames})
        total = float(values.sum())
        weights = values / total
        portfolio_returns = pd.Series(returns.to_numpy() @ weights[returns.columns].to_numpy(), returns.index)
        benchmark = provider.history(provider.benchmark)["close"].pct_change(fill_method=None)
        benchmark = benchmark.reindex(returns.index)
        drawdown = risk.max_drawdown(portfolio_returns)
        portfolio_beta = risk.beta(portfolio_returns, benchmark)
        contributions = risk.risk_contributions(returns, weights)
        market = benchmark.dropna()

        def level(function) -> dict[str, float]:
            loss = function(portfolio_returns, confidence)
            return {"pct": loss, "amount": loss * total}

        counts, edges = np.histogram(portfolio_returns, bins=41)
        backtest = risk.backtest_var(portfolio_returns, confidence)

        def day(stamp) -> str | None:
            return stamp.date().isoformat() if stamp is not None else None

        rolling = risk.rolling_volatility(portfolio_returns)
        rolling_market = risk.rolling_volatility(market).reindex(rolling.index)
        return {
            **base,
            "available": True,
            "value": total,
            "benchmark": provider.benchmark_name,
            "metrics": {
                "daily_std": risk.daily_volatility(portfolio_returns),
                "volatility": risk.annualised_volatility(portfolio_returns),
                "annual_return": risk.annualised_return(portfolio_returns),
                "sharpe": risk.sharpe_ratio(portfolio_returns, risk_free),
                "sortino": risk.sortino_ratio(portfolio_returns, risk_free),
                "beta": portfolio_beta,
                "max_drawdown": drawdown.depth,
            },
            "benchmark_metrics": {
                "daily_std": risk.daily_volatility(market),
                "volatility": risk.annualised_volatility(market),
                "annual_return": risk.annualised_return(market),
                "sharpe": risk.sharpe_ratio(market, risk_free),
                "sortino": risk.sortino_ratio(market, risk_free),
                "beta": 1.0,
                "max_drawdown": risk.max_drawdown(market).depth,
            },
            "drawdown_dates": {
                "peak": day(drawdown.peak),
                "trough": day(drawdown.trough),
                "recovered": day(drawdown.recovered),
            },
            "var": {
                "confidence": confidence,
                "historical": level(risk.historical_var),
                "parametric": level(risk.parametric_var),
                "cornish_fisher": level(risk.cornish_fisher_var),
                "cvar_historical": level(risk.historical_cvar),
                "cvar_parametric": level(risk.parametric_cvar),
            },
            "backtest": backtest.__dict__ if backtest else None,
            "stress": [
                {"shock": s, "pct": s * portfolio_beta, "amount": s * portfolio_beta * total}
                for s in (-0.05, -0.10, -0.20, -0.30)
            ]
            if portfolio_beta is not None
            else [],
            "contributions": sorted(
                (
                    {
                        "ticker": t,
                        "weight": float(weights[t]),
                        "risk_share": float(contributions[t]),
                        "volatility": risk.annualised_volatility(returns[t]),
                        "beta": risk.beta(returns[t], benchmark),
                    }
                    for t in returns.columns
                ),
                key=lambda r: -r["risk_share"],
            ),
            "correlation": {
                "tickers": list(returns.columns),
                "matrix": [
                    [None if pd.isna(v) else round(float(v), 4) for v in row]
                    for row in returns.corr().to_numpy()
                ],
            },
            "distribution": [
                {"from": float(a), "to": float(b), "count": int(n)}
                for a, b, n in zip(edges[:-1], edges[1:], counts, strict=True)
            ],
            "drawdowns": [
                {"date": d.date(), "value": float(v)}
                for d, v in risk.drawdown_series(portfolio_returns).items()
            ],
            "rolling_volatility": [
                {"date": d.date(), "portfolio": float(v), "benchmark": None if pd.isna(m) else float(m)}
                for (d, v), m in zip(rolling.items(), rolling_market, strict=True)
            ],
            "assumptions": {
                "risk_free_rate": risk_free,
                "observations": len(returns),
                "start": returns.index[0].date(),
                "end": returns.index[-1].date(),
                "frequency": "Daily closes, 252 trading days a year",
                "returns": "Simple returns; annualised return is geometric",
                "weights": "Today's weights held constant across the window (rebalanced daily)",
                "horizon": "VaR and CVaR cover one trading day",
            },
        }
