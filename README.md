# Equities · Portfolio Construction

INFO 7374 Trading System Engineering — Equities team final project.

A web platform that builds, explains and verifies the three portfolios of the project
guideline for any list of stocks and any period:

| Portfolio | Question it answers | Uses |
|---|---|---|
| **Minimum-Norm** | The smallest portfolio exposed to exactly one Fama-French factor and to no other | factor loadings B |
| **Global Minimum-Variance (GMVP)** | The fully invested portfolio with the least risk | covariance Σ |
| **Mean-Variance Optimal** | The best trade-off between return and risk for a risk aversion λ | μ and Σ |

The interface walks through six steps — stocks, period, data, estimates, portfolio, comparison.
Each step says what is computed and why. Every formula is shown, every term has a hover
definition, every chart has a table view, and the server verifies each portfolio against its
defining property (weights sum to 1, first-order condition, exact factor exposures, …).

## Architecture

```
 Browser                       AWS EC2                              AWS RDS
┌────────────────────┐ HTTPS  ┌──────────────────────────────┐     ┌──────────────────────┐
│ React + TypeScript │──────▶ │ Caddy (TLS) → FastAPI        │───▶ │ PostgreSQL           │
│ (Netlify)          │  JSON  │   portfolio_api  (web layer) │     │ users · price cache  │
└────────────────────┘        │   portfolio_lib  (engine)    │     │ analysis runs · audit│
                              └───────┬──────────────┬───────┘     └──────────────────────┘
                                      │              │
                               Yahoo Finance   Fama-French files
                               (prices, cached) (data/factors)
```

* **Engine** (`src/portfolio_lib`) — data, estimation, factor regressions, the three closed-form
  portfolios, risk metrics. Used by the notebooks and the web service alike, so every formula
  exists once.
* **API** (`backend/portfolio_api`) — authentication (team accounts, reviewer links), one
  analysis endpoint that returns every portfolio for every λ and factor, the Postgres price cache,
  the audit trail.
* **Interface** (`frontend`) — the guided workflow. No chart library: all charts are plain SVG.

## Repository layout

```
src/portfolio_lib/       engine: prices, returns, estimation, factors, portfolios, metrics, frontier
backend/portfolio_api/   FastAPI service: settings, models, security, routers, CLI
frontend/src/            React app: api/, auth/, analysis/, components/, charts/, steps/, content/
tests/                   pytest suite for the engine and the API (no network, no database server)
notebooks/               research notebooks: 01 data, 02 GMVP, 03 mean-variance
data/factors/            Kenneth French daily factor files (3-factor and 5-factor)
deploy/                  Docker Compose and Caddy configuration for AWS
Dockerfile               the API image        netlify.toml   the interface build
```

## Run it locally

Requirements: Python 3.11+ with [uv](https://docs.astral.sh/uv/), Node 22. PostgreSQL is
optional: without `APP_DATABASE_URL` the API uses a local SQLite file.

```bash
# 1. API (http://127.0.0.1:8000, interactive docs at /docs)
uv sync
cp .env.example .env        # set APP_SECRET_KEY; point APP_DATABASE_URL at Postgres if you have it
uv run uvicorn portfolio_api.main:create_app --factory --reload

# 2. A team account
uv run python -m portfolio_api.cli create-user --email you@northeastern.edu --name "Your Name"

# 3. Interface (http://localhost:5173), in a second terminal
cd frontend && npm ci && npm run dev
```

## Reviewer access (professor and TA)

```bash
uv run python -m portfolio_api.cli review-link --name "Course Reviewer" --days 30
```

This prints `https://<site>/review#<token>`. Opening it signs the reviewer in with the
`reviewer` role, with no password, and lands on step 1 with the default stocks loaded. The
token sits after `#`, so browsers never send it to a server or write it to logs. Links expire,
and changing `APP_SECRET_KEY` revokes all of them. Every use is recorded in the audit trail.

## Tests and checks

```bash
uv run pytest                                  # engine and API: 79 tests
uv run ruff check src backend tests            # lint (formatting: uv run ruff format)
cd frontend && npm run typecheck && npm test && npm run build
```

The tests cover each closed form against a numerical optimiser, the optimality conditions, the
guideline corrections below, the data pipeline's guards and caching, the factor regressions,
sign-in, reviewer links and access control.

## Deploy

**API on AWS**

1. Create an RDS PostgreSQL 16 database (db.t4g.micro is enough). Keep it private: its security
   group admits only the EC2 instance.
2. Launch an EC2 instance (t4g.small) with Docker. Its security group opens 80 and 443 (and 22
   for your own address).
3. Point a DNS record such as `api.your-domain` at the instance's Elastic IP.
4. On the instance: `cd deploy && cp .env.example .env`, fill in the values, then
   `docker compose up -d --build`. Caddy obtains the HTTPS certificate automatically.
5. Create accounts and pre-load prices:
   `docker compose exec api python -m portfolio_api.cli create-user --email … --name …` and
   `docker compose exec api python -m portfolio_api.cli warm-cache`.

**Interface on Netlify**

1. Create a site from this repository; `netlify.toml` sets the build (base `frontend`).
2. Set the environment variable `VITE_API_URL=https://api.your-domain`, then deploy.
3. Add the site's address to `APP_CORS_ORIGINS` and `APP_FRONTEND_URL` in `deploy/.env` and
   restart the API (`docker compose up -d`).

Set an AWS budget alert, and stop the instance and the database after grading.

## Data

* **Prices**: adjusted daily closes from Yahoo Finance (yfinance), stored in the `prices` table.
  A ticker's whole history is replaced on refresh, never spliced, because adjusted prices are
  re-based after every dividend. Yahoo often rate-limits cloud servers, so run `warm-cache`
  before a demonstration.
* **Factors**: the Fama-French daily files in `data/factors` (values in percent, converted to
  decimals), covering 1926 / 1963 to 31 Aug 2026. Later periods use the overlapping days for the
  factor loadings, with a notice.

## Corrections to the project guideline

1. **Minimum-Norm**: the solution is w = B(BᵀB)⁻¹e_k. The printed Bᵀ(BᵀB)⁻¹e_k does not conform
   for an N×K matrix B. B — not defined in the guideline — is the matrix of Fama-French loadings
   from Lecture 2 ("Application to Portfolio Construction").
2. **Mean-Variance**: γ = (A − λ)/C with A = 1ᵀΣ⁻¹μ and C = 1ᵀΣ⁻¹1. The printed
   γ = ((1/λ)A − 1)/C makes the weights sum to 1 only when λ = 1.
3. "1" in the formulas is the **vector of ones**, not the identity matrix.

Each correction has a test in `tests/test_portfolios.py`, and the interface explains them where
the formulas are shown.

## Conventions

Daily simple returns of adjusted prices; estimates are daily and annualised only for display
(× 252, × √252). Short selling is allowed. Linear systems are solved with `np.linalg.solve`; no
inverse is formed. No portfolio-optimisation library is used — scipy only cross-checks the closed
forms in the tests.
