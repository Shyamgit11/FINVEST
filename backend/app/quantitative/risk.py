"""Return and risk statistics. Pure functions over daily simple returns; no I/O.

Conventions, used everywhere and documented in docs/CALCULATIONS.md:
* daily simple returns from closing prices, 252 observations a year;
* sample standard deviation (n - 1);
* the annual risk-free rate is converted to a daily rate geometrically;
* VaR and CVaR are positive numbers: the share of value lost over one day.
"""

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

TRADING_DAYS = 252
MIN_OBSERVATIONS = 30


class InsufficientDataError(ValueError):
    pass


def _require(values, minimum: int = 2) -> np.ndarray:
    array = np.asarray(values, dtype=float)
    if array.size < minimum:
        raise InsufficientDataError(f"At least {minimum} observations are needed; {array.size} available.")
    if not np.isfinite(array).all():
        raise ValueError("Returns contain missing or infinite values.")
    return array


def daily_rate(annual: float) -> float:
    return (1 + annual) ** (1 / TRADING_DAYS) - 1


def simple_returns(prices: pd.Series | pd.DataFrame):
    return prices.pct_change(fill_method=None).iloc[1:]


def daily_volatility(returns) -> float:
    return float(np.std(_require(returns), ddof=1))


def annualised_volatility(returns) -> float:
    return daily_volatility(returns) * math.sqrt(TRADING_DAYS)


def annualised_return(returns) -> float:
    """Geometric mean return, compounded to one year."""
    r = _require(returns, 1)
    growth = float(np.prod(1 + r))
    return -1.0 if growth <= 0 else growth ** (TRADING_DAYS / r.size) - 1


def sharpe_ratio(returns, risk_free: float) -> float | None:
    """Annualised mean excess return divided by the volatility of excess returns."""
    excess = _require(returns) - daily_rate(risk_free)
    deviation = np.std(excess, ddof=1)
    return None if deviation < 1e-12 else float(excess.mean() / deviation * math.sqrt(TRADING_DAYS))


def sortino_ratio(returns, risk_free: float) -> float | None:
    """Like Sharpe, with downside deviation: root mean square of shortfalls over all observations."""
    excess = _require(returns) - daily_rate(risk_free)
    downside = math.sqrt(float(np.mean(np.minimum(excess, 0) ** 2)))
    return None if downside < 1e-12 else float(excess.mean() / downside * math.sqrt(TRADING_DAYS))


def drawdown_series(returns: pd.Series) -> pd.Series:
    """Percentage below the running peak. The starting value counts as the first peak."""
    wealth = (1 + returns).cumprod()
    peak = wealth.cummax().clip(lower=1.0)
    return wealth / peak - 1


@dataclass(frozen=True)
class Drawdown:
    depth: float  # zero or negative
    peak: object | None
    trough: object | None
    recovered: object | None


def max_drawdown(returns: pd.Series) -> Drawdown:
    series = drawdown_series(returns)
    if series.empty or series.min() >= 0:
        return Drawdown(0.0, None, None, None)
    trough = series.idxmin()
    before = series[:trough]
    at_peak = before[before >= 0]
    peak = at_peak.index[-1] if len(at_peak) else None  # None: the peak was the starting value
    after = series[trough:]
    recovered = after[after >= 0]
    return Drawdown(float(series.min()), peak, trough, recovered.index[0] if len(recovered) else None)


def beta(returns: pd.Series, benchmark: pd.Series) -> float | None:
    """Sample covariance with the benchmark over benchmark variance, on dates both share."""
    joined = pd.concat([returns, benchmark], axis=1, join="inner").dropna()
    if len(joined) < 2:
        return None
    a, b = joined.iloc[:, 0].to_numpy(), joined.iloc[:, 1].to_numpy()
    variance = np.var(b, ddof=1)
    return None if variance < 1e-18 else float(np.cov(a, b, ddof=1)[0, 1] / variance)


def historical_var(returns, confidence: float) -> float:
    """Empirical loss quantile (linear interpolation), floored at zero."""
    return max(0.0, -float(np.quantile(_require(returns, MIN_OBSERVATIONS), 1 - confidence)))


def historical_cvar(returns, confidence: float) -> float:
    """Average loss on the days at or beyond the historical VaR quantile."""
    r = _require(returns, MIN_OBSERVATIONS)
    return max(0.0, -float(r[r <= np.quantile(r, 1 - confidence)].mean()))


def parametric_var(returns, confidence: float) -> float:
    r = _require(returns, MIN_OBSERVATIONS)
    return max(0.0, -float(r.mean() + stats.norm.ppf(1 - confidence) * r.std(ddof=1)))


def parametric_cvar(returns, confidence: float) -> float:
    r = _require(returns, MIN_OBSERVATIONS)
    z = stats.norm.ppf(1 - confidence)
    return max(0.0, -float(r.mean() - r.std(ddof=1) * stats.norm.pdf(z) / (1 - confidence)))


def cornish_fisher_var(returns, confidence: float) -> float:
    """Normal VaR adjusted for the sample's skewness and excess kurtosis."""
    r = _require(returns, MIN_OBSERVATIONS)
    z = stats.norm.ppf(1 - confidence)
    s, k = float(stats.skew(r)), float(stats.kurtosis(r))
    adjusted = z + (z**2 - 1) * s / 6 + (z**3 - 3 * z) * k / 24 - (2 * z**3 - 5 * z) * s**2 / 36
    return max(0.0, -float(r.mean() + adjusted * r.std(ddof=1)))


@dataclass(frozen=True)
class VarBacktest:
    observations: int
    breaches: int
    expected: float
    p_value: float
    consistent: bool  # at the 5% significance level


def backtest_var(returns, confidence: float, window: int = 126) -> VarBacktest | None:
    """Rolling out-of-sample test: each day's loss against VaR from the prior window only.

    Uses Kupiec's proportion-of-failures likelihood ratio (chi-squared, one degree of freedom).
    """
    r = _require(returns)
    n = r.size - window
    if n < 60:
        return None
    breaches = sum(r[i] < np.quantile(r[i - window : i], 1 - confidence) for i in range(window, r.size))
    p = 1 - confidence
    rate = breaches / n

    def log_likelihood(q: float) -> float:
        total = 0.0
        if breaches:
            total += breaches * math.log(q)
        if n - breaches:
            total += (n - breaches) * math.log(1 - q)
        return total

    ratio = max(0.0, -2 * (log_likelihood(p) - log_likelihood(rate)))
    p_value = float(stats.chi2.sf(ratio, 1))
    return VarBacktest(n, int(breaches), n * p, p_value, p_value >= 0.05)


def rolling_volatility(returns: pd.Series, window: int = 30) -> pd.Series:
    return returns.rolling(window).std(ddof=1).dropna() * math.sqrt(TRADING_DAYS)


def risk_contributions(returns: pd.DataFrame, weights: pd.Series) -> pd.Series:
    """Euler decomposition: each holding's share of portfolio variance. Sums to one."""
    w = weights.reindex(returns.columns).to_numpy(dtype=float)
    covariance = np.atleast_2d(np.cov(returns.to_numpy(), rowvar=False, ddof=1))
    marginal = covariance @ w
    variance = float(w @ marginal)
    share = w * marginal / variance if variance > 1e-18 else np.zeros_like(w)
    return pd.Series(share, index=returns.columns)


def cagr(start_value: float, end_value: float, days: int) -> float | None:
    """Compound annual growth over calendar days. Undefined under a year: extrapolation misleads."""
    if days < 365 or start_value <= 0 or end_value < 0:
        return None
    return (end_value / start_value) ** (365.25 / days) - 1
