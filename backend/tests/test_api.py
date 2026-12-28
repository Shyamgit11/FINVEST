import pytest

from tests.conftest import register

V = "/api/v1"


@pytest.fixture
def portfolio(client, auth):
    return client.get(f"{V}/portfolios", headers=auth).json()[0]["id"]


def trade(**changes):
    body = {
        "ticker": "HLDN.SIM",
        "kind": "BUY",
        "trade_date": "2025-03-03",
        "quantity": 10,
        "price": 200,
        "fees": 2,
    }
    return {**body, **changes}


def test_status_reports_modes_without_keys(client):
    body = client.get(f"{V}/status").json()
    assert body["data"]["mode"] == "demo" and body["ai"]["mode"] == "demo"
    assert client.get(f"{V}/health").json() == {"status": "ok"}


def test_transaction_lifecycle(client, auth, portfolio):
    url = f"{V}/portfolios/{portfolio}/transactions"
    r = client.post(url, json=trade(), headers=auth)
    assert r.status_code == 201
    sell = client.post(
        url, json=trade(kind="SELL", trade_date="2025-06-02", quantity=4, price=250), headers=auth
    )
    assert sell.status_code == 201
    summary = client.get(f"{V}/portfolios/{portfolio}", headers=auth).json()
    holding = summary["holdings"][0]
    assert holding["quantity"] == 6
    assert summary["realised"] == pytest.approx(4 * 250 - 2 - 4 * 200.2)
    assert summary["value"] == pytest.approx(6 * holding["price"])
    assert summary["total_return"] == pytest.approx(summary["realised"] + summary["unrealised"])
    # Deleting the purchase would leave a sale of shares never held.
    blocked = client.delete(f"{url}/{r.json()['id']}", headers=auth)
    assert blocked.status_code == 409 and blocked.json()["error"]["code"] == "invalid_ledger"
    assert client.delete(f"{url}/{sell.json()['id']}", headers=auth).status_code == 204
    assert client.delete(f"{url}/{r.json()['id']}", headers=auth).status_code == 204


@pytest.mark.parametrize(
    ("change", "status"),
    [
        ({"quantity": 0}, 422),
        ({"price": -1}, 422),
        ({"trade_date": "2999-01-01"}, 422),
        ({"kind": "SHORT"}, 422),
        ({"ticker": "../etc"}, 422),
        ({"ticker": "AAPL"}, 404),
        ({"kind": "SELL"}, 409),
        ({"quantity": "NaN"}, 422),
    ],
)
def test_bad_transactions(client, auth, portfolio, change, status):
    r = client.post(f"{V}/portfolios/{portfolio}/transactions", json=trade(**change), headers=auth)
    assert r.status_code == status, r.text
    assert r.json()["error"]["message"]


def test_users_cannot_reach_each_other(client, guest):
    ids = {
        "portfolios": client.get(f"{V}/portfolios", headers=guest).json()[0]["id"],
        "documents": client.get(f"{V}/documents", headers=guest).json()[0]["id"],
        "screens": client.get(f"{V}/screens", headers=guest).json()[0]["id"],
        "reports": client.post(f"{V}/reports", json={"ticker": "HLDN.SIM"}, headers=guest).json()["id"],
    }
    answer = client.post(f"{V}/ai/ask", json={"question": "Analyse Haldenmoor"}, headers=guest).json()
    ids["ai/conversations"] = answer["conversation"]["id"]
    other = register(client, "eve@example.com")
    for path, id_ in ids.items():
        assert client.delete(f"{V}/{path}/{id_}", headers=other).status_code == 404, path
    for path in (f"portfolios/{ids['portfolios']}", f"portfolios/{ids['portfolios']}/risk",
                 f"portfolios/{ids['portfolios']}/transactions", f"reports/{ids['reports']}",
                 f"ai/conversations/{ids['ai/conversations']}"):  # fmt: skip
        assert client.get(f"{V}/{path}", headers=other).status_code == 404, path
    body = {"question": "What about supply risk?", "document_ids": [ids["documents"]]}
    assert client.post(f"{V}/ai/ask", json=body, headers=other).status_code == 404
    assert client.get(f"{V}/documents/search?q=supply risk foundries", headers=other).json() == []


def test_performance_and_risk(client, guest):
    pid = client.get(f"{V}/portfolios", headers=guest).json()[0]["id"]
    perf = client.get(f"{V}/portfolios/{pid}/performance", headers=guest).json()
    summary = client.get(f"{V}/portfolios/{pid}", headers=guest).json()
    assert perf["series"][-1]["value"] == pytest.approx(summary["value"], abs=0.01)
    assert perf["stats"]["volatility"] > 0
    # Gain measured from the ledger equals final value minus net contributions.
    last = perf["series"][-1]
    assert last["value"] - last["invested"] == pytest.approx(summary["total_return"], abs=0.1)

    r = client.get(f"{V}/portfolios/{pid}/risk?confidence=0.99&lookback=504", headers=guest).json()
    assert r["available"] and r["assumptions"]["observations"] == 504
    assert sum(c["risk_share"] for c in r["contributions"]) == pytest.approx(1)
    assert sum(c["weight"] for c in r["contributions"]) == pytest.approx(1)
    assert r["var"]["cvar_historical"]["pct"] >= r["var"]["historical"]["pct"] > 0
    matrix = r["correlation"]["matrix"]
    assert all(matrix[i][i] == 1 for i in range(len(matrix)))
    assert sum(b["count"] for b in r["distribution"]) == 504
    assert client.get(f"{V}/portfolios/{pid}/risk?confidence=2", headers=guest).status_code == 422


def test_empty_portfolio(client, auth, portfolio):
    assert client.get(f"{V}/portfolios/{portfolio}", headers=auth).json()["value"] == 0
    assert client.get(f"{V}/portfolios/{portfolio}/performance", headers=auth).json()["series"] == []
    assert client.get(f"{V}/portfolios/{portfolio}/risk", headers=auth).json()["available"] is False


def test_portfolio_names(client, auth, portfolio):
    assert client.post(f"{V}/portfolios", json={"name": "my PORTFOLIO"}, headers=auth).status_code == 409
    assert client.post(f"{V}/portfolios", json={"name": " "}, headers=auth).status_code == 422
    r = client.post(f"{V}/portfolios", json={"name": "Second"}, headers=auth)
    assert r.status_code == 201
    renamed = client.put(f"{V}/portfolios/{r.json()['id']}", json={"name": "Renamed"}, headers=auth)
    assert renamed.json()["name"] == "Renamed"


def test_screener_filters_and_sorting(client, auth):
    def run(filters=None, **rest):
        r = client.post(f"{V}/screener", json={"filters": filters or {}, **rest}, headers=auth)
        assert r.status_code == 200, r.text
        return r.json()

    everything = run()
    assert everything["total"] == everything["universe_size"] == 24
    rows = run({"roe": {"min": 0.15}, "sectors": ["Technology"]}, sort="roe")["rows"]
    assert rows and all(x["roe"] >= 0.15 and x["sector"] == "Technology" for x in rows)
    assert [x["roe"] for x in rows] == sorted((x["roe"] for x in rows), reverse=True)
    # A loss-making company has no P/E: it cannot pass a P/E filter and sorts last either way.
    assert all(x["pe"] is not None for x in run({"pe": {"max": 1000}})["rows"])
    assert run(sort="pe", descending=False)["rows"][-1]["pe"] is None
    assert run(sort="pe", descending=True)["rows"][-1]["pe"] is None
    assert [x["ticker"] for x in run({"search": "haldenmoor"})["rows"]] == ["HLDN.SIM"]
    bad = client.post(f"{V}/screener", json={"filters": {"pe": {"min": 5, "max": 1}}}, headers=auth)
    assert bad.status_code == 422


def test_saved_screens(client, auth):
    body = {"name": "Value", "filters": {"pe": {"max": 15}}}
    r = client.post(f"{V}/screens", json=body, headers=auth)
    assert r.status_code == 201 and r.json()["filters"]["pe"]["max"] == 15
    assert client.post(f"{V}/screens", json=body, headers=auth).status_code == 409
    assert client.delete(f"{V}/screens/{r.json()['id']}", headers=auth).status_code == 204


def test_watchlist(client, auth):
    assert client.put(f"{V}/watchlist/hldn.sim", json={"note": "x"}, headers=auth).status_code == 204
    assert client.put(f"{V}/watchlist/NOPE", json={}, headers=auth).status_code == 404
    rows = client.get(f"{V}/watchlist", headers=auth).json()
    assert rows[0]["ticker"] == "HLDN.SIM" and rows[0]["quote"]["price"] > 0
    client.delete(f"{V}/watchlist/HLDN.SIM", headers=auth)
    assert client.get(f"{V}/watchlist", headers=auth).json() == []


def test_company_pages(client, auth):
    c = client.get(f"{V}/companies/hldn.sim", headers=auth).json()
    assert c["meta"]["mode"] == "demo" and c["metrics"]["pe"]["value"] > 0
    assert len(client.get(f"{V}/companies/HLDN.SIM/history?range=1M", headers=auth).json()["bars"]) == 21
    s = client.get(f"{V}/companies/HLDN.SIM/statements?frequency=quarterly", headers=auth).json()
    assert len(s["periods"]) == 12 and s["periods"][-1]["reported_on"]
    peers = client.get(f"{V}/companies/HLDN.SIM/peers", headers=auth).json()
    assert peers["peers"][0]["ticker"] == "HLDN.SIM" and peers["medians"]["pe"]
    weekend = client.get(f"{V}/companies/HLDN.SIM/close?on=2025-06-01", headers=auth).json()
    assert weekend["date"] == "2025-05-30"


def test_markets(client, auth):
    for path in ("indices", "sectors", "news", "earnings"):
        assert len(client.get(f"{V}/market/{path}", headers=auth).json()) > 2, path
    movers = client.get(f"{V}/market/movers", headers=auth).json()
    assert movers["gainers"][0]["change_pct"] >= movers["losers"][0]["change_pct"]
    assert client.get(f"{V}/market/search?q=payment", headers=auth).json()[0]["ticker"] == "FNRD.SIM"


def test_settings_change_risk_assumptions(client, guest):
    client.patch(f"{V}/auth/me", json={"risk_free_rate": 0.01, "lookback_days": 126}, headers=guest)
    pid = client.get(f"{V}/portfolios", headers=guest).json()[0]["id"]
    a = client.get(f"{V}/portfolios/{pid}/risk", headers=guest).json()["assumptions"]
    assert a["risk_free_rate"] == 0.01 and a["observations"] == 126
    assert client.patch(f"{V}/auth/me", json={"risk_free_rate": 5}, headers=guest).status_code == 422
