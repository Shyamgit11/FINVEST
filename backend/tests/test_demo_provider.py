from datetime import date

import numpy as np
import pytest

from app.providers.demo import DemoProvider
from app.providers.demo_universe import COMPANIES


@pytest.fixture(scope="module")
def provider():
    return DemoProvider(date(2026, 6, 30))


@pytest.mark.parametrize("ticker", [c.ticker for c in COMPANIES])
def test_accounts_are_internally_consistent(provider, ticker):
    s = provider.statements(ticker)
    previous_cash = None
    for q in s.quarterly:
        assert q.total_assets == pytest.approx(q.total_liabilities + q.total_equity, abs=1)
        assert q.gross_profit == pytest.approx(q.revenue - q.cost_of_revenue, abs=1)
        assert q.net_income == pytest.approx(q.pretax_income - q.income_tax, abs=1)
        flows = q.operating_cash_flow - q.capital_expenditure - q.dividends_paid - q.share_repurchases
        assert q.net_change_in_cash == pytest.approx(flows + q.net_borrowing, abs=1)
        if previous_cash is not None:
            assert q.cash - previous_cash == pytest.approx(q.net_change_in_cash, abs=1)
        assert q.cash > 0 and q.total_equity > 0
        previous_cash = q.cash
    for year in s.annual:
        parts = [q for q in s.quarterly if q.period_end.year == year.period_end.year]
        assert len(parts) == 4
        assert year.revenue == pytest.approx(sum(q.revenue for q in parts))
        assert year.total_assets == parts[-1].total_assets


def test_extending_the_simulation_never_rewrites_history(provider):
    earlier = DemoProvider(date(2025, 2, 3))
    for ticker in ("HLDN.SIM", "KRTH.SIM", "FVX500.SIM"):
        old, new = earlier.history(ticker), provider.history(ticker)
        assert np.array_equal(old.to_numpy(), new.loc[old.index].to_numpy())


def test_bars_are_well_formed(provider):
    for ticker in provider.universe():
        f = provider.history(ticker)
        assert (f["high"] >= f[["open", "close"]].max(axis=1)).all()
        assert (f["low"] <= f[["open", "close"]].min(axis=1)).all()
        assert (f["low"] > 0).all()
        assert f.index[-1].date() < date(2026, 6, 30)  # never shows an unfinished day


def test_everything_is_labelled_as_simulated(provider):
    assert provider.meta().mode == "demo" and "Simulated" in provider.meta().label
    assert all(t.endswith(".SIM") for t in provider.universe())
    assert all(n.simulated and n.url is None for n in provider.news())
    assert "fictional" in provider.profile("HLDN.SIM").description.lower()


def test_results_are_not_shown_before_their_release_date(provider):
    for ticker in provider.universe():
        assert provider.statements(ticker).quarterly[-1].reported_on <= date(2026, 7, 2)
