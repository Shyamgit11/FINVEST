"""Live adapter against recorded response shapes. No network access."""

import httpx
import pytest
import respx

from app.core.config import Settings
from app.core.errors import NotFoundError, UpstreamError
from app.models import ProviderPayload
from app.providers.alphavantage import BASE_URL, AlphaVantageProvider, to_float

INCOME = {"fiscalDateEnding": "2025-12-31", "reportedCurrency": "USD", "totalRevenue": "1000",
          "operatingIncome": "200", "netIncome": "150", "ebitda": "None"}  # fmt: skip
BALANCE = {"fiscalDateEnding": "2025-12-31", "totalShareholderEquity": "500", "shortTermDebt": "10",
           "longTermDebt": "None", "commonStockSharesOutstanding": "100"}  # fmt: skip
CASH = {"fiscalDateEnding": "2025-12-31", "operatingCashflow": "180", "capitalExpenditures": "30"}


@pytest.fixture
def provider(db):
    yield AlphaVantageProvider(Settings(data_provider="alphavantage", alpha_vantage_api_key="test-key"))
    db.query(ProviderPayload).delete()
    db.commit()


def respond(mapping):
    def handler(request):
        return httpx.Response(200, json=mapping[request.url.params["function"]])

    return respx.get(url__startswith=BASE_URL).mock(side_effect=handler)


def test_missing_values_are_none():
    assert to_float("None") is None and to_float("-") is None and to_float("") is None
    assert to_float("1.5%") == 1.5 and to_float("nan") is None


@respx.mock
def test_history_is_sorted_and_cached(provider):
    bar = {"1. open": "1", "2. high": "3", "3. low": "1", "4. close": "2", "5. volume": "10"}
    route = respond({"TIME_SERIES_DAILY": {"Time Series (Daily)": {"2026-01-03": bar, "2026-01-02": bar}}})
    frame = provider.history("ibm")
    assert [str(d.date()) for d in frame.index] == ["2026-01-02", "2026-01-03"]
    assert frame["close"].tolist() == [2, 2]
    provider.history("IBM")
    assert route.call_count == 1


@respx.mock
def test_statements_never_fill_gaps(provider):
    respond(
        {
            "INCOME_STATEMENT": {"annualReports": [INCOME], "quarterlyReports": []},
            "BALANCE_SHEET": {"annualReports": [BALANCE], "quarterlyReports": []},
            "CASH_FLOW": {"annualReports": [CASH], "quarterlyReports": []},
            "EARNINGS": {
                "quarterlyEarnings": [{"fiscalDateEnding": "2025-12-31", "reportedDate": "2026-01-28"}]
            },
        }
    )
    year = provider.statements("IBM").annual[0]
    assert year.revenue == 1000 and year.free_cash_flow == 150 and year.eps == 1.5
    assert year.ebitda is None
    assert year.total_debt is None  # one part is unknown, so the sum is unknown
    assert str(year.reported_on) == "2026-01-28"


@respx.mock
def test_quota_message_becomes_a_clear_error_and_is_not_cached(provider, db):
    respond({"OVERVIEW": {"Information": "rate limit for key test-key"}})
    with pytest.raises(UpstreamError) as error:
        provider.profile("IBM")
    assert error.value.code == "provider_quota" and "test-key" not in error.value.message
    assert db.query(ProviderPayload).count() == 0


@respx.mock
def test_expired_cache_is_used_when_the_provider_fails(provider, db):
    respond({"OVERVIEW": {"Symbol": "IBM", "Name": "IBM"}})
    provider.profile("IBM")
    row = db.query(ProviderPayload).one()
    row.fetched_at = row.fetched_at.replace(year=2020)
    db.commit()
    respx.get(url__startswith=BASE_URL).mock(side_effect=httpx.ConnectError("https://x?apikey=test-key"))
    assert provider.profile("IBM").name == "IBM"
    with pytest.raises(UpstreamError) as error:
        provider.profile("MSFT")
    assert "test-key" not in str(error.value) and error.value.__suppress_context__


@respx.mock
def test_unknown_symbol(provider):
    respond({"OVERVIEW": {}})
    with pytest.raises(NotFoundError):
        provider.profile("NOPE")
