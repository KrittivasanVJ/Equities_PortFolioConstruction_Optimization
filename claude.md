# Portfolio Construction Project (INFO7374)

## Goal
Implement three portfolio construction methods in Jupyter notebooks, using
closed-form analytical solutions. A Streamlit app is built on top of the same
code: the reusable logic lives in the `src/portfolio/` package.

## Layout
- `notebooks/` 01 to 05: the reference explanations. Notebooks 02 to 05 are
  self-contained (they copy their functions verbatim and do not import any
  project module); notebook 01 imports `src/portfolio_lib.py`.
- `src/portfolio/`: the library the app imports (data, factors, gmvp,
  mean_variance, min_norm, metrics, backtest). Its functions are copies of
  the notebooks' latest versions, with notebook settings turned into
  arguments. Pure: no printing, plotting or Streamlit.
- `src/portfolio_lib.py`: compatibility layer for notebook 01 only.
- `tests/`: pytest suite (`tests/fixtures/` frozen prices, `tests/golden/`
  values exported from the notebooks). Runs offline; never writes to `data/`.
- `scripts/export_golden.py`: regenerates `tests/golden/` by executing the
  notebooks' own code on the fixtures. `scripts/check_fresh_clone.py`: runs the
  app from a temporary copy of the files a commit would contain (deployment check).
- `README.md`: project overview, setup, findings (numbers from the golden files
  or notebook outputs only) and the Streamlit Community Cloud deployment steps.
- `app/`: the Streamlit app (`streamlit run app/app.py`): `app.py` entry
  point, `inputs.py` sidebar and validation, `views.py` tables and charts,
  `messages.py` plain-language versions of the library's errors and warnings
  (every mapped fragment is triggered from the library in `tests/test_app.py`,
  the backtest ones in `tests/test_backtest_tab.py`).
  Tabs: Weights, Risk and return, Charts, Data, Backtest; the last three are drawn
  only while open (`st.tabs(..., on_change="rerun")`). The Backtest tab runs only
  on its button; GMVP and mean-variance backtests use the stock returns alone
  (`stock_backtest`), only minimum-norm uses the factor data (`min_norm_backtest`,
  on log returns). Sidebar (demo simplifications): mean-variance has only the
  lambda slider (log scale, default 5) and the risk-free rate; minimum-norm has
  no model, intercept or target choice, the target is `inputs.MN_TARGET = "HML"`
  shown as a label. The library keeps `lambda_for_target_return`,
  `lambda_for_target_vol` and every factor target, with their tests. Library results and finished
  Vega-Lite chart specs are cached with `st.cache_data` under a small data key
  (tickers, dates, cache file and its mtime) plus the relevant settings; marks
  that follow a setting (the chosen point, the lambda marker) are named
  datasets filled in at draw time, so changing lambda never rebuilds a chart.
- `docs/screenshots/`: app screenshots for the README.
- App price cache: `data/app_prices.csv` (gitignored), so the app never
  re-bases the notebooks' `data/prices.csv`. Seeded on first use from
  `data/prices.csv` if present, otherwise from the committed
  `data/seed_prices.csv` (identical to `tests/fixtures/prices_default.csv`,
  checked by a test). `PORTFOLIO_APP_CACHE` overrides the path (the tests use it).
- `requirements.txt`: versions pinned with `==` to the tested venv.
  `app/requirements.txt`: the app's packages only (used by Community Cloud), same
  pins; a test checks it covers every third-party import of `app/` and
  `src/portfolio/`.

## Library and app rules
- App code contains no portfolio math: it imports everything from
  `src/portfolio` and only handles inputs, layout and display.
- Import the library as `portfolio` with `src/` on `sys.path` (as notebook 01
  does), in the tests and in the app; never as `src.portfolio`.
- The app and the tests never import `portfolio_lib` (it exists only for
  notebook 01; the one exception is the import-name test).
- The notebooks stay self-contained. The parity tests (`pytest`) keep them in
  sync with the library: after changing a notebook's functions, rerun
  `scripts/export_golden.py` and `pytest`, and update `src/portfolio/` to match.

## Conventions (follow in every notebook)
- Data: adjusted close prices from yfinance. Daily simple returns (GMVP,
  mean-variance); daily log returns for minimum-norm (see below).
- Cache downloaded prices to `data/prices.csv`; load from cache if present.
- Default tickers: AAPL, MSFT, JPM, XOM, JNJ, PG, KO, NVDA
- Default date range: 2021-01-01 to 2025-12-31
- Compute everything on daily data; annualize only for display
  (mean × 252, volatility × sqrt(252)).
- Short selling is allowed: weights are unconstrained except where a
  formula says otherwise. Negative weights are expected, not bugs.
- Use np.linalg.solve, never np.linalg.inv.
- "1" in formulas is a vector of ones, not the identity matrix.

## Minimum-norm conventions (notebook 04 is the reference)
- Log returns ln(P_t/P_{t-1}) of adjusted closes; the first day is dropped (not
  filled with 0).
- Each stock's raw log return (not an excess return) is regressed with an
  intercept (`np.linalg.lstsq`) on the five FF5 factors Mkt-RF, SMB, HML, RMW,
  CMA, in decimals (file / 100). FF5 only: no FF3, no model or intercept option
  in any caller (`estimate_loadings` keeps `add_intercept=True` as copied).
- RF is not a regressor and is not subtracted: RF is constant over long stretches
  (recorded to 0.01%), so its loadings would not be identified (04 A9). RF is
  used only for the cash remainder: portfolio return w'r + (1 - sum(w)) RF,
  in-sample and in the backtest (whose minimum-norm Sharpe subtracts RF like
  GMVP's; the factor benchmark stays an excess return).
- B is 5 x M (factors x stocks); w = B'(BB')^-1 e_k via np.linalg.solve; only
  B w = e_k (no budget, no Sigma). At least 5 stocks; "RF" as a target is an
  error; `estimate_loadings` checks the regressors' rank.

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