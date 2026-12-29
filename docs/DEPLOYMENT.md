# Deployment

The API and database go to Render, the frontend to Vercel. Deploy the backend first, because the frontend needs its address.

## 1. Backend and database on Render

1. In Render, choose **New > Blueprint** and select this repository. `render.yaml` describes the API and a PostgreSQL database.
2. For `CORS_ORIGINS`, enter your frontend address, for example `https://finvest-ai.vercel.app`. You can correct it later.
3. Deploy. Migrations run on start and enable the `vector` extension.
4. Check `https://YOUR-BACKEND.onrender.com/api/v1/health`. It answers `{"status":"ok"}`.

`SECRET_KEY` is generated for you. Check Render's current limits for free services and databases: free services sleep when idle, so the first request can be slow.

## 2. Frontend on Vercel

1. In `frontend/vercel.json`, replace `YOUR-BACKEND.onrender.com` with your backend's host, then commit and push.
2. In Vercel, import the repository and set **Root Directory** to `frontend`. Vite is detected.
3. Deploy, open the site and choose **Explore with sample data**.

Vercel forwards `/api` to Render. The browser therefore sees one site, which the sign-in cookie needs.

Alternatively, host both under one domain, such as `app.example.com` and `api.example.com`. Then set `VITE_API_URL=https://api.example.com` in Vercel and remove the `/api` rewrite. This does not work across unrelated domains, because the browser will not send the cookie.

## 3. Real data and Claude

Add these in Render under **Environment**:

```
DATA_PROVIDER=alphavantage
ALPHA_VANTAGE_API_KEY=...
AI_PROVIDER=anthropic
ANTHROPIC_API_KEY=...
```

On a public site with a paid key, every visitor's question costs you money. Set a spending limit with the provider, and consider `DEMO_LOGIN_ENABLED=false`. Check that your market data plan allows public display.

## Settings

All settings and defaults are in [.env.example](../.env.example). In production the server refuses to start without a `SECRET_KEY` of at least 32 characters.

`REDIS_URL` is optional with one server process. With several, set it so that rate limits are shared.

## Static demo

The [online demo](https://shyamgit11.github.io/finvest/) has no server. `scripts/record_demo.py` saves the backend's answers for the simulated market, and `frontend/src/demo/server.ts` replays them in the browser. To rebuild it, from the repository root with the backend installed:

```bash
cd frontend && npm run build:demo
cd ../backend && python ../scripts/record_demo.py --out ../frontend/dist/data
```

Then copy `frontend/dist` to the folder `finvest` of the website. For another address, change `--base` in `package.json`.

## Other hosts

`backend/Dockerfile` runs anywhere that takes a container. It listens on `PORT` (default 8000) and needs `DATABASE_URL` for a PostgreSQL server with pgvector available.
