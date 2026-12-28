from datetime import date

import pytest

from app.analytics.ratios import compute_metrics
from app.schemas.market import CompanyProfile, StatementPeriod, Statements

QUARTERS = [date(2024, 3, 31), date(2024, 6, 30), date(2024, 9, 30), date(2024, 12, 31),
            date(2025, 3, 31), date(2025, 6, 30), date(2025, 9, 30), date(2025, 12, 31)]  # fmt: skip


def period(i, **changes):
    later = i >= 4
    values = {
        "revenue": 250 if later else 200, "gross_profit": 100, "operating_income": 50, "net_income": 25 if later else 20,
        "ebitda": 60, "eps": 0.25, "interest_expense": 5, "free_cash_flow": 30, "total_equity": 500 if later else 300,
        "total_assets": 1000 if later else 600, "total_debt": 250, "cash": 50, "current_assets": 300, "current_liabilities": 200,
    }  # fmt: skip
    values.update(changes)
    return StatementPeriod(
        label=f"Q{i}", period_end=QUARTERS[i], frequency="quarterly", source="test", **values
    )


def metrics(price=10.0, shares=100, dividend=0.5, **changes):
    profile = CompanyProfile(
        ticker="T", name="Test", source="test", shares_outstanding=shares, dividend_per_share=dividend
    )
    quarters = [period(i, **(changes if i == 7 else {})) for i in range(8)]
    return compute_metrics(
        profile, Statements(ticker="T", annual=[], quarterly=quarters), price, date(2026, 1, 5)
    )


def test_values_by_hand():
    m = {k: v.value for k, v in metrics().items()}
    assert m["revenue"] == 1000
    assert m["net_income"] == 100
    assert m["market_cap"] == 1000
    assert m["revenue_growth"] == pytest.approx(0.25)
    assert m["gross_margin"] == pytest.approx(0.4)
    assert m["operating_margin"] == pytest.approx(0.2)
    assert m["net_margin"] == pytest.approx(0.1)
    assert m["roe"] == pytest.approx(100 / 400)  # average of 300 and 500
    assert m["roa"] == pytest.approx(100 / 800)
    assert m["debt_to_equity"] == pytest.approx(0.5)
    assert m["current_ratio"] == pytest.approx(1.5)
    assert m["interest_cover"] == pytest.approx(10)
    assert m["pe"] == pytest.approx(10)
    assert m["pb"] == pytest.approx(2)
    assert m["ps"] == pytest.approx(1)
    assert m["ev_ebitda"] == pytest.approx((1000 + 250 - 50) / 240)
    assert m["dividend_yield"] == pytest.approx(0.05)


def test_missing_input_gives_no_value_and_a_reason():
    m = metrics(ebitda=None, total_equity=None)
    assert m["ebitda"].value is None and "Not reported" in m["ebitda"].reason
    assert m["ev_ebitda"].value is None and "ebitda" in m["ev_ebitda"].reason
    assert m["roe"].value is None and m["pb"].value is None
    assert m["revenue"].value == 1000  # other metrics are unaffected


def test_losses_make_pe_not_meaningful():
    m = metrics(eps=-5, net_income=-500)
    assert m["pe"].value is None and "Not meaningful" in m["pe"].reason
    assert m["net_margin"].value < 0


def test_negative_equity():
    m = metrics(total_equity=-10)
    for key in ("debt_to_equity", "pb", "roe"):
        assert m[key].value is None and "Not meaningful" in m[key].reason


def test_every_metric_states_formula_period_and_inputs():
    for m in metrics().values():
        assert m.formula and m.period and m.explanation and m.inputs


def test_annual_fallback():
    profile = CompanyProfile(ticker="T", name="T", source="t", shares_outstanding=10)
    years = [period(3), period(7)]
    result = compute_metrics(profile, Statements(ticker="T", annual=years, quarterly=[]), 1, date(2026, 1, 1))
    assert result["revenue"].value == 250
