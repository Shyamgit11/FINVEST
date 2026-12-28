"""Portfolio accounting from a transaction ledger. Pure functions; no database access.

* Average-cost method. Purchase fees raise cost; sale fees reduce proceeds.
* Time-weighted return treats purchases as made at the start of the day and sales at the end:
  r = (closing value + sale proceeds + dividends) / (previous value + purchase cost) - 1.
"""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date

import numpy as np
import pandas as pd

EPSILON = 1e-9


class LedgerError(ValueError):
    pass


@dataclass(frozen=True)
class Trade:
    ticker: str
    kind: str  # BUY, SELL or DIVIDEND (quantity x price = cash received)
    trade_date: date
    quantity: float
    price: float
    fees: float = 0.0

    @property
    def gross(self) -> float:
        return self.quantity * self.price


@dataclass
class Position:
    ticker: str
    quantity: float = 0.0
    cost: float = 0.0  # cost of the shares still held, fees included
    realised: float = 0.0
    dividends: float = 0.0
    fees: float = 0.0
    invested: float = 0.0  # everything ever paid for purchases

    @property
    def average_cost(self) -> float:
        return self.cost / self.quantity if self.quantity > EPSILON else 0.0


def build_positions(trades: Iterable[Trade]) -> dict[str, Position]:
    """Replay trades in order. Raises LedgerError when a sale exceeds the shares held that day."""
    positions: dict[str, Position] = {}
    for t in trades:
        p = positions.setdefault(t.ticker, Position(t.ticker))
        p.fees += t.fees
        if t.kind == "BUY":
            p.quantity += t.quantity
            p.cost += t.gross + t.fees
            p.invested += t.gross + t.fees
        elif t.kind == "SELL":
            if t.quantity > p.quantity + EPSILON:
                raise LedgerError(
                    f"Cannot sell {t.quantity:g} {t.ticker} on {t.trade_date:%d %b %Y}: "
                    f"only {p.quantity:g} held on that date."
                )
            cost_sold = p.average_cost * t.quantity
            p.realised += t.gross - t.fees - cost_sold
            p.quantity -= t.quantity
            p.cost -= cost_sold
            if p.quantity <= EPSILON:
                p.quantity = p.cost = 0.0
        elif t.kind == "DIVIDEND":
            p.dividends += t.gross - t.fees
        else:
            raise LedgerError(f"Unknown transaction type {t.kind}.")
    return positions


@dataclass
class Performance:
    value: pd.Series
    returns: pd.Series  # daily time-weighted returns
    invested: pd.Series  # cumulative net contributions
    warnings: list[str] = field(default_factory=list)

    @property
    def growth(self) -> pd.Series:
        return (1 + self.returns).cumprod()


def performance(trades: list[Trade], closes: pd.DataFrame) -> Performance:
    """Daily value and time-weighted returns. closes: one column per ticker, ascending dates."""
    empty = pd.Series(dtype=float)
    if not trades or closes.empty:
        return Performance(empty, empty, empty)
    warnings = []
    closes = closes.ffill()
    index = closes.index
    first = pd.Timestamp(min(t.trade_date for t in trades))

    # Assets listed at different times: start where every asset held at the start has a price.
    known_from = {c: closes[c].first_valid_index() for c in closes}
    start = max(first, index[0])
    if first < index[0]:
        warnings.append(
            f"Price history starts on {index[0]:%d %b %Y}, after the first transaction. "
            "Performance is measured from that date."
        )
    index = index[index >= start]
    if index.empty:
        return Performance(empty, empty, empty, warnings)

    n = len(index)
    buys, sells = np.zeros(n), np.zeros(n)
    opening_cost = 0.0
    quantity_change: dict[str, np.ndarray] = defaultdict(lambda: np.zeros(n))
    opening: dict[str, float] = defaultdict(float)
    for t in trades:
        if t.ticker not in closes or known_from[t.ticker] is None:
            continue
        # Trades dated on a closed market count from the next session (or the last one available).
        at = min(int(index.searchsorted(pd.Timestamp(t.trade_date))), n - 1)
        before_history = pd.Timestamp(t.trade_date) < start
        sign = {"BUY": 1, "SELL": -1}.get(t.kind, 0)
        cash = t.gross + t.fees if t.kind == "BUY" else t.gross - t.fees
        if before_history:
            opening[t.ticker] += sign * t.quantity
            opening_cost += cash if t.kind == "BUY" else -cash
            continue
        quantity_change[t.ticker][at] += sign * t.quantity
        if t.kind == "BUY":
            buys[at] += cash
        else:
            sells[at] += cash

    value = np.zeros(n)
    opening_value = 0.0
    for ticker in set(quantity_change) | set(opening):
        prices = closes[ticker].reindex(index).bfill().to_numpy()
        held = opening[ticker] + np.cumsum(quantity_change[ticker])
        value += held * prices
        opening_value += opening[ticker] * prices[0]

    previous = np.concatenate([[opening_value], value[:-1]])
    base = previous + buys
    active = base > EPSILON
    returns = np.zeros(n)
    returns[active] = (value[active] + sells[active]) / base[active] - 1
    return Performance(
        value=pd.Series(value, index=index),
        returns=pd.Series(returns, index=index),
        invested=pd.Series(opening_cost + np.cumsum(buys - sells), index=index),
        warnings=warnings,
    )


def money_weighted_return(trades: list[Trade], end_value: float, end: date) -> float | None:
    """Annualised internal rate of return (XIRR), solved by bisection.

    Returns None under 90 days, where annualising says little, or when no single rate fits.
    """
    if not trades or (end - trades[0].trade_date).days < 90:
        return None
    start = trades[0].trade_date
    flows = [
        ((t.trade_date - start).days / 365.25, -(t.gross + t.fees) if t.kind == "BUY" else t.gross - t.fees)
        for t in trades
    ]
    flows.append(((end - start).days / 365.25, end_value))

    def npv(rate: float) -> float:
        return sum(cash / (1 + rate) ** years for years, cash in flows)

    low, high = -0.9999, 100.0
    if npv(low) * npv(high) > 0:
        return None
    for _ in range(200):
        mid = (low + high) / 2
        if npv(low) * npv(mid) <= 0:
            high = mid
        else:
            low = mid
    return (low + high) / 2
