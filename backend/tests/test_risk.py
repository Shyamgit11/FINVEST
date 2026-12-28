"""Risk statistics checked against hand-worked numbers and closed-form results."""

import math

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from app.quantitative import risk


def series(values, start="2024-01-01"):
    return pd.Series(values, index=pd.bdate_range(start, periods=len(values)), dtype=float)


def test_simple_returns():
    result = risk.simple_returns(series([100, 110, 99]))
    assert result.tolist() == pytest.approx([0.10, -0.10])


def test_volatility_uses_sample_deviation():
    # Mean 0.02; squared deviations 0.0001 + 0 + 0.0001 = 0.0002; divided by n - 1 = 2.
    assert risk.daily_volatility([0.01, 0.02, 0.03]) == pytest.approx(0.01)
    assert risk.annualised_volatility([0.01, 0.02, 0.03]) == pytest.approx(0.01 * math.sqrt(252))


def test_daily_rate_compounds_back_to_annual():
    assert (1 + risk.daily_rate(0.05)) ** 252 == pytest.approx(1.05)


def test_annualised_return_is_geometric():
    returns = [0.001] * 252
    assert risk.annualised_return(returns) == pytest.approx(1.001**252 - 1)
    assert risk.annualised_return([-1.0, 0.5]) == -1.0


def test_sharpe_by_hand():
    returns = [0.02, 0.00, 0.01, -0.01]  # mean 0.005, sample variance 0.0005 / 3
    expected = 0.005 / math.sqrt(0.0005 / 3) * math.sqrt(252)
    assert risk.sharpe_ratio(returns, 0.0) == pytest.approx(expected)
    assert risk.sharpe_ratio(returns, 0.05) < expected


def test_sortino_counts_all_observations_in_downside():
    returns = [0.02, 0.00, 0.01, -0.01]  # downside deviation sqrt(0.0001 / 4) = 0.005
    assert risk.sortino_ratio(returns, 0.0) == pytest.approx(0.005 / 0.005 * math.sqrt(252))


def test_ratios_are_undefined_without_variation():
    assert risk.sharpe_ratio([0.01] * 40, 0.0) is None
    assert risk.sortino_ratio([0.01] * 40, 0.0) is None


def test_max_drawdown_dates():
    # Wealth 1.10, 0.88, 0.968, 1.21: falls 20% from the first day and then recovers.
    returns = series([0.10, -0.20, 0.10, 0.25])
    d = risk.max_drawdown(returns)
    assert d.depth == pytest.approx(-0.20)
    assert (d.peak, d.trough, d.recovered) == (returns.index[0], returns.index[1], returns.index[3])


def test_drawdown_from_the_starting_value():
    d = risk.max_drawdown(series([-0.10, 0.05]))
    assert d.depth == pytest.approx(-0.10)
    assert d.peak is None and d.recovered is None


def test_no_drawdown():
    assert risk.max_drawdown(series([0.01, 0.02])).depth == 0


def test_beta():
    market = series([0.01, -0.02, 0.03, 0.005])
    assert risk.beta(2 * market + 0.001, market) == pytest.approx(2.0)
    assert risk.beta(market, series([0.0] * 4)) is None


def test_beta_uses_shared_dates_only():
    market = series([0.01, -0.02, 0.03, 0.005])
    asset = (1.5 * market).iloc[1:]
    assert risk.beta(asset, market) == pytest.approx(1.5)


def test_historical_var_and_cvar():
    returns = np.arange(-50, 51) / 1000  # 101 equally spaced points: the 5% quantile is exactly -0.045
    assert risk.historical_var(returns, 0.95) == pytest.approx(0.045)
    assert risk.historical_cvar(returns, 0.95) == pytest.approx(np.mean([50, 49, 48, 47, 46, 45]) / 1000)


def test_parametric_var_matches_the_normal_distribution():
    rng = np.random.default_rng(1)
    r = rng.normal(0.0005, 0.01, 200_000)
    assert risk.parametric_var(r, 0.99) == pytest.approx(-(0.0005 + stats.norm.ppf(0.01) * 0.01), abs=2e-4)
    # On truly normal data every method should agree.
    assert risk.historical_var(r, 0.99) == pytest.approx(risk.parametric_var(r, 0.99), abs=3e-4)
    assert risk.cornish_fisher_var(r, 0.99) == pytest.approx(risk.parametric_var(r, 0.99), abs=3e-4)
    assert risk.historical_cvar(r, 0.99) == pytest.approx(risk.parametric_cvar(r, 0.99), abs=4e-4)


@pytest.mark.parametrize("confidence", [0.90, 0.95, 0.99])
def test_cvar_is_never_below_var(confidence):
    r = np.random.default_rng(7).standard_t(4, 500) * 0.01
    assert risk.historical_cvar(r, confidence) >= risk.historical_var(r, confidence)
    assert risk.parametric_cvar(r, confidence) >= risk.parametric_var(r, confidence)


def test_var_is_floored_at_zero():
    assert risk.historical_var([0.01] * 50, 0.95) == 0


def test_short_or_broken_input_is_refused():
    with pytest.raises(risk.InsufficientDataError):
        risk.historical_var([0.01] * 10, 0.95)
    with pytest.raises(ValueError, match="missing"):
        risk.annualised_volatility([0.01, float("nan"), 0.02])


def test_backtest_accepts_a_calibrated_model_and_rejects_a_broken_one():
    rng = np.random.default_rng(3)
    calm = rng.normal(0, 0.01, 1000)
    assert risk.backtest_var(calm, 0.95).consistent
    # Volatility that keeps growing makes VaR from the past window too small.
    growing = rng.normal(0, 1, 1000) * np.geomspace(0.002, 0.2, 1000)
    result = risk.backtest_var(growing, 0.95)
    assert result.breaches > result.expected
    assert not result.consistent
    assert risk.backtest_var(calm[:150], 0.95) is None


def test_kupiec_statistic():
    # No breach in 100 days at 95%: LR = -2 * 100 * ln(0.95).
    r = np.concatenate([np.linspace(-0.05, 0.05, 126), np.full(100, 0.001)])
    result = risk.backtest_var(r, 0.95)
    assert result.breaches == 0
    assert result.p_value == pytest.approx(stats.chi2.sf(-200 * math.log(0.95), 1))


def test_risk_contributions_sum_to_one():
    rng = np.random.default_rng(5)
    returns = pd.DataFrame(rng.normal(0, [0.01, 0.02, 0.015], (300, 3)), columns=list("ABC"))
    shares = risk.risk_contributions(returns, pd.Series({"A": 0.5, "B": 0.3, "C": 0.2}))
    assert shares.sum() == pytest.approx(1)
    assert risk.risk_contributions(returns[["A"]], pd.Series({"A": 1.0}))["A"] == pytest.approx(1)


def test_cagr():
    assert risk.cagr(100, 121, 730) == pytest.approx(1.21 ** (365.25 / 730) - 1)
    assert risk.cagr(100, 110, 200) is None  # under a year
