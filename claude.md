# Portfolio Construction Project (INFO7374)

## Goal
Implement three portfolio construction methods in Jupyter notebooks, using
closed-form analytical solutions. A Streamlit app will be built later on top
of the same code, so keep reusable logic in `src/portfolio_lib.py`.

## Conventions (follow in every notebook)
- Data: adjusted close prices from yfinance. Daily simple returns.
- Cache downloaded prices to `data/prices.csv`; load from cache if present.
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

## Do not
- Do not use PyPortfolioOpt, riskfolio, or other portfolio libraries for
  the main implementations. scipy.optimize is allowed only for
  cross-checking closed-form results.
- Do not add machine learning.