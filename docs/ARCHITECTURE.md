# Architecture

## Layers

| Folder | Responsibility | May depend on |
|---|---|---|
| `backend/app/api` | HTTP: routes, authentication, status codes | services, schemas |
| `backend/app/services` | Use cases: portfolio summary, screener, ask the analyst | everything below |
| `backend/app/repositories` | Portfolio queries, always scoped to the owner | models |
| `backend/app/analytics` | Ledger accounting and company ratios; pure functions | nothing with I/O (evidence code calls it) |
| `backend/app/quantitative` | Risk statistics; pure functions | NumPy, pandas, SciPy |
| `backend/app/ai` | Evidence, engines, verifier, embeddings, retrieval | providers, models |
| `backend/app/providers` | Market data behind one protocol | external APIs or the simulator |
| `backend/app/core` | Settings, security, errors, logging, rate limits | |

The formulas have no database or network access, so they are tested directly with small hand-worked inputs.

`MarketDataProvider` (`providers/base.py`) is the seam for market data. To add a vendor, implement the protocol and register it in `providers/__init__.py`. Nothing else changes.

## Request flow

```mermaid
sequenceDiagram
  participant B as Browser
  participant A as API
  participant S as PortfolioService
  participant P as Provider
  participant Q as Risk engine
  B->>A: GET /portfolios/{id}/risk (bearer token)
  A->>A: rate limit, verify token
  A->>S: risk(id, confidence, lookback)
  S->>S: load the ledger, owner only
  S->>P: daily closes per holding
  S->>Q: weights and returns
  Q-->>S: VaR, CVaR, beta, contributions, backtest
  S-->>B: JSON with source, dates and assumptions
```

## Database

```mermaid
erDiagram
  users ||--o{ portfolios : owns
  users ||--o{ watchlist_items : watches
  users ||--o{ saved_screens : saves
  users ||--o{ documents : uploads
  users ||--o{ conversations : has
  users ||--o{ research_reports : writes
  users ||--o{ refresh_tokens : "signs in with"
  portfolios ||--o{ transactions : records
  documents ||--o{ document_chunks : "is split into"
  conversations ||--o{ messages : contains

  users {
    string id PK
    string email UK
    string password_hash "Argon2id, null for guests"
    bool is_guest
    float risk_free_rate
    int lookback_days
  }
  portfolios {
    string id PK
    string user_id FK
    string name
  }
  transactions {
    string id PK
    string portfolio_id FK
    string ticker
    string kind "BUY, SELL, DIVIDEND"
    date trade_date
    int sequence
    decimal quantity
    decimal price
    decimal fees
  }
  documents {
    string id PK
    string user_id FK
    string title
    string ticker
    int page_count
    string content_sha256
    string embedding_model
  }
  document_chunks {
    int id PK
    string document_id FK
    int page
    text text
    vector embedding "768 dimensions"
  }
  conversations {
    string id PK
    string user_id FK
    string title
  }
  messages {
    int id PK
    string conversation_id FK
    string role
    json analysis "claims, evidence, checks"
  }
  research_reports {
    string id PK
    string user_id FK
    string ticker
    json content "figures as of the day written"
  }
  refresh_tokens {
    string id PK
    string user_id FK
    string family_id
    string token_hash
    datetime revoked_at
  }
  watchlist_items {
    string user_id PK
    string ticker PK
    string note
  }
  saved_screens {
    string id PK
    string user_id FK
    json filters
  }
```

`provider_payloads` stands alone: it stores raw live-provider responses so that a restart does not spend the daily quota.

Holdings are not stored. They are replayed from transactions, so there is one source of truth and an edit can never leave a stale balance. Deleting a user deletes everything they own through foreign keys.

## Security

| Concern | Approach |
|---|---|
| Passwords | Argon2id. Unknown emails take the same time and give the same answer as wrong passwords. |
| Sessions | 15-minute access token kept in memory. Refresh token in an httpOnly, SameSite=Lax cookie, stored only as a hash. |
| Token theft | Refresh tokens rotate. Replaying an old one after 20 seconds ends the whole session. |
| Access control | Every query includes the owner. Another user's id answers 404. A test walks the OpenAPI schema to prove no route is unprotected. |
| Uploads | Type taken from the content, size and page limits, no file kept on disk, only extracted text stored. |
| Prompt injection | Document text is passed as evidence, never as instructions, and the verifier limits what an injected claim could achieve. |
| Rate limits | Per IP for sign-in, per session elsewhere, tighter for AI and uploads. |
| Secrets | Environment variables only. Production refuses to start with the default secret key. |

Behind a proxy, set `FORWARDED_ALLOW_IPS` so that sign-in limits see the real client. With the value `*`, a client can fake its address if the proxy passes on an incoming `X-Forwarded-For`; the included nginx configuration overwrites it.

## Demo mode

The simulator (`providers/demo.py`) draws every random number in date order from fixed seeds. Extending it by a day never changes an earlier day, so recorded trades keep matching past prices. Tickers end in `.SIM` so that they cannot be confused with listed securities.

Guest sign-in creates a private account with its own sample portfolios, removed after 24 hours.
