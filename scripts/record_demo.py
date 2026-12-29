"""Record the API's answers for the static online demo.

    cd backend && python ../scripts/record_demo.py --out ../frontend/dist/data

Runs the real backend in process on the simulated market and a temporary database, then saves its JSON.
frontend/src/demo/server.ts replays the files. See docs/DEPLOYMENT.md.
"""

import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

BACKEND = Path(__file__).resolve().parent.parent / "backend"
STARTERS = ["Analyse Haldenmoor’s financial health", "Compare HLDN.SIM and QVRA.SIM", "What are Karthane’s financial risks?",
            "What does the annual report say about supply risk?", "Explain what P/E and return on equity mean"]  # fmt: skip
FOR_COMPANY = ["Analyse this company’s financial health", "Explain the latest quarterly results",
               "What are the main financial risks?", "Explain the change in profitability"]  # fmt: skip
SORT = {"filters": {"search": "", "sectors": []}, "sort": "market_cap", "descending": True}
DEPTH = 3


def slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9.]+", "_", text).strip("_")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    out = parser.parse_args().out.resolve()
    out.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as folder:
        os.environ |= {"DATABASE_URL": f"sqlite:///{folder}/demo.db", "DATA_PROVIDER": "demo", "AI_PROVIDER": "demo",
                       "EMBEDDING_PROVIDER": "local", "LOG_LEVEL": "WARNING"}  # fmt: skip
        os.chdir(BACKEND)
        sys.path.insert(0, str(BACKEND))
        from alembic.config import Config

        from alembic import command

        command.upgrade(Config("alembic.ini"), "head")
        from fastapi.testclient import TestClient

        from app.core import rate_limit
        from main import app

        # One caller sends hundreds of requests, so the limiter always counts zero.
        rate_limit.get_cache = lambda: SimpleNamespace(increment=lambda *_: 0)
        with TestClient(app, base_url="https://testserver") as client:
            record(client, out)
        from app.database.session import engine

        engine.dispose()
    size = sum(f.stat().st_size for f in out.iterdir())
    print(f"{len(list(out.iterdir()))} files, {size / 1e6:.1f} MB in {out}")


def record(client, out: Path) -> None:
    def call(method: str, path: str, body: dict | None = None):
        response = client.request(method, f"/api/v1{path}", json=body, headers=headers)
        response.raise_for_status()
        return response

    def write(name: str, data) -> None:
        (out / f"{slug(name)}.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))

    def keep(path: str):
        data = call("GET", path).json()
        write(path, data)
        return data

    headers: dict[str, str] = {}
    session = call("POST", "/auth/demo").json()
    headers["Authorization"] = f"Bearer {session['access_token']}"
    write("session", {**session, "access_token": "demo"})

    for path in ("/status", "/market/indices", "/market/movers", "/market/sectors", "/market/news", "/market/earnings",
                 "/portfolios/compare", "/screens", "/watchlist", "/documents"):  # fmt: skip
        keep(path)

    screen = call("POST", "/screener", SORT).json()
    write("screener", screen)
    tickers = [row["ticker"] for row in screen["rows"]]
    matches = {m["ticker"]: m for t in tickers for m in call("GET", f"/market/search?q={t}").json()}
    write("symbols", list(matches.values()))

    for index in call("GET", "/market/indices").json():
        keep(f"/companies/{index['ticker']}/history?range=MAX")
    for ticker in tickers:
        for path in ("", "/peers", "/history?range=MAX", "/statements?frequency=annual", "/statements?frequency=quarterly"):
            keep(f"/companies/{ticker}{path}")
        keep(f"/market/news?ticker={ticker}")

    for portfolio in keep("/portfolios"):
        base = f"/portfolios/{portfolio['id']}"
        for path in ("", "/transactions", "/performance"):
            keep(base + path)
        for confidence in ("0.9", "0.95", "0.99"):
            for lookback in (126, 252, 504, 756):
                keep(f"{base}/risk?confidence={confidence}&lookback={lookback}")
            keep(f"{base}/risk?confidence={confidence}")

    # Questions are keyed by their text and the companies in view, which is what decides the answer.
    answers: dict[str, dict] = {}

    def ask(question: str, focus: list[str], conversation: str | None, context: list[str], depth: int) -> None:
        key = f"{question}|{','.join(sorted(focus or context))}"
        if key in answers:
            return
        body = {"question": question, "conversation_id": conversation, "tickers": focus, "document_ids": []}
        reply = call("POST", "/ai/ask", body).json()
        analysis = answers[key] = reply["answer"]["analysis"]
        if depth:
            for follow_up in analysis["follow_ups"]:
                # Its own copy of the conversation, so that no other follow-up is in the history.
                fresh = call("POST", "/ai/ask", body).json()
                ask(follow_up, focus, fresh["conversation"]["id"], analysis["tickers"], depth - 1)

    for question in STARTERS:
        ask(question, [], None, [], DEPTH)
    for ticker in tickers:
        for question in FOR_COMPANY:
            ask(question, [ticker], None, [], DEPTH)
    for i, analysis in enumerate(answers.values()):
        write(f"answer-{i}", analysis)
    write("answers", {key: i for i, key in enumerate(answers)})

    write("reports", call("GET", "/reports").json())
    for ticker in tickers:
        report = call("POST", "/reports", {"ticker": ticker}).json()
        write(f"report-{ticker}", report | {"markdown": call("GET", f"/reports/{report['id']}/markdown").text})


if __name__ == "__main__":
    main()
