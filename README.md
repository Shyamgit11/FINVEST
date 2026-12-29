# FINVEST AI

**[Try the live demo](https://shyamgit11.github.io/finvest/)** (recorded data, read-only)

Turning financial data into intelligent decisions.

FINVEST AI is a research and portfolio analytics platform. It reads company accounts, tracks portfolios, measures risk, and answers questions with an AI analyst whose every figure is checked against a source before you see it.

It runs with no paid keys. Demo mode simulates a market of 24 fictional companies, labelled as simulated on every page.

![Overview dashboard](docs/screenshots/overview.png)

> FINVEST AI supports research. It does not give investment advice.

## What makes it different

**The AI cannot quietly invent numbers.** The backend collects the evidence first and gives each item an id. The model writes around those ids and returns structured claims. A verifier then compares each number and citation with the evidence. Claims that fail stay visible but are marked "not verified", with the reason. See [the AI pipeline](docs/AI_PIPELINE.md).

**The risk module tests itself.** Value at Risk is computed three ways and backtested out of sample with Kupiec's test. The page says plainly when the model does not fit. See [the calculations](docs/CALCULATIONS.md).

**Missing means missing.** A figure that was not reported has no value and a stated reason. A loss-making company shows "n/m" for P/E, and never passes a P/E filter.

**The demo market is consistent.** Balance sheets balance, cash flows explain cash, prices follow a factor model with fat tails, and headlines are derived from simulated events.

## Features

| Page | What it does |
|---|---|
| Overview | Portfolio value, returns against a benchmark, allocation, sectors, watchlist, news, risk summary |
| Markets | Indices, movers, sectors, news, upcoming results; company pages with price charts, margins and peer comparison |
| Portfolio | Transactions with fees, realised and unrealised gains, time- and money-weighted returns, comparison |
| AI Analyst | Sourced answers, follow-up questions, company comparison, questions about your documents |
| Stock Screener | Eight range filters, sectors, search, sorting, saved filters |
| Financial Statements | Income, balance sheet and cash flow; amounts, common size or growth; CSV download |
| Risk Analytics | Volatility, Sharpe, Sortino, drawdown, beta, correlation, VaR, CVaR, risk contribution, backtest |
| Research Reports | Research notes saved with their figures; document upload and search |
| Watchlist, Settings | Notes per company; risk assumptions, connections, account |

Press `Ctrl K` anywhere and type a ticker with a code, such as `HLDN FS`, to jump to its statements.

| | |
|---|---|
| ![AI analyst](docs/screenshots/analyst.png) | ![Company page](docs/screenshots/company.png) |
| ![Research note](docs/screenshots/report.png) | ![Risk analytics](docs/screenshots/risk-analytics.png) |

## Run it

The [live demo](https://shyamgit11.github.io/finvest/) replays recorded answers in the browser and saves nothing. For the full app, run FINVEST AI on your own computer. The `localhost` addresses below work only there, and only while the app is running.

First get the code:

```bash
git clone https://github.com/Shyamgit11/FINVEST.git
cd FINVEST
```

### With Docker

```bash
docker compose up --build
```

Keep that window open. Once the containers have started, go to `http://localhost:8080` and choose **Explore with sample data**.

### Without Docker

You need Python 3.12 or newer and Node 22 or newer. SQLite is used when no database is configured.

```bash
# Terminal 1
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
alembic upgrade head
uvicorn main:app --reload

# Terminal 2
cd frontend
npm install
npm run dev
```

Keep both terminals open, then go to `http://localhost:5173`. The interactive API reference is at `http://localhost:8000/api/docs`.

## Connect real services

Copy `.env.example` to `.env`, fill in what you need and restart the backend.

| Service | Settings | Notes |
|---|---|---|
| Market data | `DATA_PROVIDER=alphavantage`, `ALPHA_VANTAGE_API_KEY` | A free key gives the last 100 daily prices per company and few calls a day. Responses are stored to save calls. |
| AI analyst | `AI_PROVIDER=anthropic`, `ANTHROPIC_API_KEY` | Uses Claude. Without it, a rule-based analyst answers and says so. |
| Document search | `EMBEDDING_PROVIDER=openai`, `OPENAI_API_KEY` | Without it, search matches wording rather than meaning. |

Keys are read by the backend only and never reach the browser.

## Tests

```bash
cd backend && pytest          # add TEST_DATABASE_URL=postgresql://... to run on PostgreSQL
cd frontend && npm test && npm run lint && npm run build
python scripts/walkthrough.py # drives a real browser through the running app
```

The backend suite covers the risk and portfolio formulas against hand-worked values, statement identities for every simulated company, authentication and token theft, access between users, the AI verifier, mocked Claude and Alpha Vantage responses, and document handling. CI runs it on SQLite and PostgreSQL, then starts the Docker stack and runs the browser walkthrough.

## How it is built

| Layer | Technology |
|---|---|
| Frontend | React 19, TypeScript, Vite, Tailwind CSS, components in the shadcn/ui pattern, Recharts, Lightweight Charts |
| Backend | Python, FastAPI, Pydantic, SQLAlchemy, Alembic |
| Data | PostgreSQL with pgvector, Redis (optional), pandas, NumPy, SciPy, scikit-learn |
| AI | Claude with structured outputs, retrieval over uploaded documents |
| Delivery | Docker, GitHub Actions, Render, Vercel |

Exact versions are in `backend/requirements.txt` and `frontend/package-lock.json`.

```mermaid
flowchart LR
  UI[React app] -->|REST, JWT| API[FastAPI routes]
  API --> S[Services]
  S --> Q[Quantitative and analytics]
  S --> AI[Evidence, engine, verifier]
  S --> R[Repositories]
  S --> P{Data provider}
  P --> D[Demo simulator]
  P --> AV[Alpha Vantage]
  AI --> E{Analyst engine}
  E --> RB[Rule-based]
  E --> C[Claude]
  R --> DB[(PostgreSQL + pgvector)]
  AI --> DB
  S --> RC[(Redis)]
```

More detail:

- [Architecture and database schema](docs/ARCHITECTURE.md)
- [AI and document pipeline](docs/AI_PIPELINE.md)
- [Financial calculations](docs/CALCULATIONS.md)
- [API guide](docs/API.md)
- [Deployment](docs/DEPLOYMENT.md)

## Known limits

- The Alpha Vantage and OpenAI adapters are tested against recorded response shapes, not in CI against the live services.
- Prices are end of day. There is no intraday data.
- All holdings are assumed to share one currency, and stock splits are not adjusted for automatically.
- The verifier checks numbers and citations. It cannot judge whether an interpretation is sound.
- Scanned PDFs need text recognition before upload.
