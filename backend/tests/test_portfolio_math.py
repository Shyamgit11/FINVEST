from datetime import date

import pandas as pd
import pytest

from app.analytics.portfolio import LedgerError, Trade, build_positions, money_weighted_return, performance

D = [date(2024, 1, d) for d in (1, 2, 3, 4, 5)]


def closes(**columns):
    return pd.DataFrame(columns, index=pd.to_datetime(D), dtype=float)


def test_average_cost_with_fees():
    positions = build_positions(
        [
            Trade("A", "BUY", D[0], 10, 100, 5),  # cost 1005
            Trade("A", "BUY", D[1], 10, 120, 5),  # cost 1205, average 110.5
            Trade("A", "SELL", D[2], 5, 130, 3),  # proceeds 647, cost 552.5
        ]
    )
    p = positions["A"]
    assert p.quantity == 15
    assert p.average_cost == pytest.approx(110.5)
    assert p.realised == pytest.approx(94.5)
    assert p.cost == pytest.approx(1657.5)
    assert p.fees == 13
    assert p.invested == pytest.approx(2210)


def test_profit_reconciles_with_cash():
    """Realised + unrealised profit equals everything received minus everything paid."""
    trades = [
        Trade("A", "BUY", D[0], 7, 33.33, 1.5),
        Trade("A", "SELL", D[1], 3, 41.07, 0.7),
        Trade("A", "BUY", D[2], 2, 38.2, 0.4),
        Trade("A", "DIVIDEND", D[3], 6, 0.5, 0.1),
        Trade("A", "SELL", D[4], 1, 29.9, 0.2),
    ]
    p = build_positions(trades)["A"]
    price = 35.0
    cash = sum(-(t.gross + t.fees) if t.kind == "BUY" else t.gross - t.fees for t in trades)
    assert p.realised + p.dividends + p.quantity * price - p.cost == pytest.approx(cash + p.quantity * price)


def test_cannot_sell_more_than_held_on_the_day():
    with pytest.raises(LedgerError, match="only 0 held"):
        build_positions([Trade("A", "SELL", D[0], 1, 10), Trade("A", "BUY", D[1], 5, 10)])


def test_selling_everything_resets_cost():
    trades = [Trade("A", "BUY", D[0], 5, 10), Trade("A", "SELL", D[1], 5, 12), Trade("A", "BUY", D[2], 1, 20)]
    p = build_positions(trades)["A"]
    assert (p.average_cost, p.realised) == (20, 10)


def test_time_weighted_return_ignores_deposits():
    prices = closes(A=[100, 110, 110, 121, 121])
    one = performance([Trade("A", "BUY", D[0], 1, 100)], prices)
    two = performance([Trade("A", "BUY", D[0], 1, 100), Trade("A", "BUY", D[2], 50, 110)], prices)
    assert one.growth.iloc[-1] == pytest.approx(1.21)
    assert two.growth.iloc[-1] == pytest.approx(1.21)
    assert two.value.iloc[-1] == pytest.approx(51 * 121)
    assert two.invested.iloc[-1] == pytest.approx(100 + 50 * 110)


def test_return_includes_sales_fees_and_dividends():
    trades = [
        Trade("A", "BUY", D[0], 10, 100, 10),
        Trade("A", "DIVIDEND", D[1], 10, 1),
        Trade("A", "SELL", D[2], 10, 105, 5),
    ]
    p = performance(trades, closes(A=[100, 100, 105, 90, 80]))
    r = p.returns.tolist()
    assert r[0] == pytest.approx(1000 / 1010 - 1)
    assert r[1] == pytest.approx(0.01)
    assert r[2] == pytest.approx((1050 - 5) / 1000 - 1)
    assert r[3:] == [0, 0]  # nothing held, so later prices do not matter


def test_two_assets_are_weighted_by_value():
    trades = [Trade("A", "BUY", D[0], 1, 100), Trade("B", "BUY", D[0], 3, 100)]
    p = performance(trades, closes(A=[100, 120, 120, 120, 120], B=[100, 100, 100, 100, 100]))
    assert p.returns.iloc[1] == pytest.approx(0.25 * 0.20)


def test_history_that_starts_late_is_reported():
    p = performance([Trade("A", "BUY", date(2023, 6, 1), 2, 50)], closes(A=[100, 110, 110, 110, 110]))
    assert p.growth.iloc[-1] == pytest.approx(1.10)  # measured from the first known price
    assert "Price history starts" in p.warnings[0]


def test_weekend_trades_count_from_the_next_session():
    prices = pd.DataFrame({"A": [100.0, 102.0]}, index=pd.to_datetime(["2024-01-05", "2024-01-08"]))
    trades = [Trade("A", "BUY", date(2024, 1, 5), 1, 100), Trade("A", "BUY", date(2024, 1, 6), 1, 100)]
    assert performance(trades, prices).value.tolist() == [100, 204]


def test_empty_ledger():
    assert performance([], closes(A=[1] * 5)).value.empty


def test_money_weighted_return():
    trades = [Trade("A", "BUY", date(2023, 1, 1), 1, 100)]
    assert money_weighted_return(trades, 110, date(2024, 1, 1)) == pytest.approx(0.10, abs=1e-3)
    assert money_weighted_return(trades, 110, date(2023, 2, 1)) is None
