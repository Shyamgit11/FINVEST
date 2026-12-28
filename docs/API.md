# API guide

Base path `/api/v1`. The interactive reference at `/api/docs` is generated from the code and lists every field.

## Authentication

`POST /auth/register`, `/auth/login` and `/auth/demo` return an access token and set the refresh cookie. Send the token as `Authorization: Bearer <token>`. When it expires, call `POST /auth/refresh`.

```bash
TOKEN=$(curl -s -X POST localhost:8000/api/v1/auth/demo | python -c "import sys, json; print(json.load(sys.stdin)['access_token'])")
curl -s localhost:8000/api/v1/portfolios -H "Authorization: Bearer $TOKEN"
```

Only `/health`, `/status` and `/auth/*` are open.

## Endpoints

| Method and path | Purpose |
|---|---|
| `GET /status` | Active integrations and data mode |
| `GET, PATCH, DELETE /auth/me`, `POST /auth/password`, `POST /auth/logout` | Account |
| `GET /market/indices`, `/movers`, `/sectors`, `/news`, `/earnings`, `/search?q=` | Markets |
| `GET /companies/{ticker}` | Profile, quote and metrics with formulas |
| `GET /companies/{ticker}/history?range=1Y` | Daily bars |
| `GET /companies/{ticker}/statements?frequency=annual` | Reported accounts |
| `GET /companies/{ticker}/peers` | Peers and medians |
| `GET, POST /portfolios`; `GET, PUT, DELETE /portfolios/{id}` | Portfolios |
| `GET, POST /portfolios/{id}/transactions`; `DELETE .../{transaction_id}` | Ledger |
| `GET /portfolios/{id}/performance`, `/portfolios/compare` | Returns |
| `GET /portfolios/{id}/risk?confidence=0.95&lookback=252&risk_free=0.04` | Risk |
| `POST /screener`; `GET, POST /screens`; `DELETE /screens/{id}` | Screener |
| `GET /watchlist`; `PUT, DELETE /watchlist/{ticker}` | Watchlist |
| `GET, POST /documents`; `GET /documents/search?q=`; `DELETE /documents/{id}` | Documents |
| `POST /ai/ask`; `GET /ai/conversations`; `GET, DELETE /ai/conversations/{id}` | Analyst |
| `GET, POST /reports`; `GET, DELETE /reports/{id}`; `GET /reports/{id}/markdown` | Research notes |

## Data origin

Company and portfolio responses carry a `meta` object with the mode (`demo` or `live`), provider, date and a plain-language note.

## Errors

```json
{ "error": { "code": "invalid_ledger", "message": "Cannot sell 999 WNDL.SIM on 28 Dec 2026: only 10 held on that date." } }
```

| Status | Meaning |
|---|---|
| 401 | Sign in again |
| 404 | Missing, or belongs to someone else |
| 409 | Conflicts with existing data |
| 422 | Invalid input; `details` lists the fields |
| 429 | Too many requests |
| 502 | An external provider failed or its quota is used up |

Every response has an `X-Request-ID` that matches the server log.
