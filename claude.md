# Portfolio Construction Project (INFO7374)

## Goal
Implement three portfolio construction methods using closed-form analytical
solutions, in Jupyter notebooks and in the web application built on the same
code: a FastAPI back end (`backend/portfolio_api`) and a React front end
(`frontend/`). Keep all reusable logic in the `src/portfolio_lib/` package.

## Conventions (follow in every notebook and in the application)
- Data: adjusted close prices from yfinance. Daily simple returns for μ and Σ;
  raw daily log returns ln(1 + r), with an intercept and RF not subtracted, for
  the factor regressions (the professor's answers, recorded in notebook 04).
- Factor model: FF5 only. B is K × N (factors × stocks), as the professor writes
  it; Minimum-Norm: min wᵀw s.t. Bw = e_k, so w = Bᵀ(BBᵀ)⁻¹e_k.
- Cache downloaded prices: notebooks use `data/prices.csv`; the web service
  uses the Postgres `prices` table. Load from the cache if present.
- Default tickers: AAPL, MSFT, JPM, XOM, JNJ, PG, KO, NVDA
- Default date range: 2021-01-01 to 2025-12-31
- Compute everything on daily data; annualize only for display
  (mean × 252, volatility × sqrt(252)).
- Short selling is allowed: weights are unconstrained except where a
  formula says otherwise. Negative weights are expected, not bugs.
- Use np.linalg.solve, never np.linalg.inv.
- "1" in formulas is a vector of ones, not the identity matrix.

## Notebook standards
- Each notebook must run top to bottom with no errors
  (verify with: jupyter nbconvert --to notebook --execute <file>).
- Markdown cells explain the math before the code that implements it.
- Every method has validation cells using assert statements.
- Plots have titles, axis labels, and legends.

## Application standards
- Before committing: `uv run pytest`, `uv run ruff check src backend tests`,
  and in `frontend/`: `npm run typecheck && npm test && npm run build`.
- The API's JSON is camelCase; its types are mirrored in
  `frontend/src/api/types.ts`. Change both together.
- Interface: square corners everywhere, one type family (IBM Plex Sans; IBM
  Plex Mono only for source code), ink, white and greys with one blue accent, in
  a light and a dark theme (all colours are tokens in `styles/tokens.css`).
  Weights: blue long, red short. Returns: green gain, red loss. Green also marks
  passed checks. Source code in the code windows uses a full syntax palette
  (One Light / One Dark). All explanatory text lives in `frontend/src/content/`.
- The Architecture page shows real code, copied by
  `frontend/src/content/architecture/sources.test.ts`. That test fails when a shown function
  changes: refresh with `npx vitest run -u src/content/architecture` and update the
  explanation in `blocks.ts` if the function's behaviour changed.

## Do not
- Do not use PyPortfolioOpt, riskfolio, or other portfolio libraries for
  the main implementations. scipy.optimize is allowed only for
  cross-checking closed-form results.
- Do not add machine learning.