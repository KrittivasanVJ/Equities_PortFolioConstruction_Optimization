# Equities_PortFolioConstruction_Optimization

Portfolio construction for the final project of **INFO 7374 Trading Systems Engineering**: three portfolio
methods from the project guideline, implemented with their closed-form solutions in Jupyter notebooks and offered in
a Streamlit app where users add or remove tickers, choose the dates and switch between the portfolios.

| Portfolio | Problem | Closed-form solution |
|---|---|---|
| Global minimum-variance (GMVP) | min w'Σw subject to 1'w = 1 | w = Σ⁻¹1 / (1'Σ⁻¹1) |
| Mean-variance | max w'μ − (λ/2) w'Σw subject to 1'w = 1 | w = (1/λ) Σ⁻¹(μ − γ1), γ = (A − λ)/C |
| Minimum-norm (factor-mimicking) | min w'w subject to B w = e_k | w = B'(BB')⁻¹ e_k |

Σ and μ are the covariance matrix and mean vector of daily simple returns, 1 is a vector of ones,
A = 1'Σ⁻¹μ and C = 1'Σ⁻¹1. B holds the Fama-French factor loadings (factors × stocks) and e_k selects the target
factor. Short selling is allowed everywhere; only the constraints above apply.

![Weights tab of the minimum-norm portfolio](docs/screenshots/minimum_norm_weights.png)

## Contents

* [How the guideline maps to the notebooks and the app](#how-the-guideline-maps-to-the-notebooks-and-the-app)
* [Project structure](#project-structure)
* [Setup](#setup)
* [Running the notebooks, the tests and the app](#running-the-notebooks-the-tests-and-the-app)
* [Data](#data)
* [Main findings](#main-findings)
* [Notes on the guideline's notation](#notes-on-the-guidelines-notation)
* [Limitations](#limitations)
* [Team workflow](#team-workflow)
* [Deployment (Streamlit Community Cloud)](#deployment-streamlit-community-cloud)
* [Screenshots](#screenshots)

## How the guideline maps to the notebooks and the app

| Guideline item | Notebook | App |
|---|---|---|
| Data: tickers and dates chosen by the user, adjusted closes, daily returns | `01_data` | sidebar (tickers, dates), banner and **Data** tab |
| Global minimum-variance portfolio | `02_gmvp` | portfolio **GMVP**: **Weights**, **Risk and return**, **Charts** (risk contributions, volatility comparison) |
| Mean-variance portfolio (risk aversion λ) | `03_mean_variance` | portfolio **Mean-variance**: λ slider, or a target return or target risk; frontier and weights against λ |
| Minimum-norm factor-mimicking portfolio | `04_minimum_norm` | portfolio **Minimum-norm**: FF5 or FF3, target factor, intercept; weightage table with cash, loadings, exposures |
| Out-of-sample check of the three methods (extension) | `05_backtest` | **Backtest** tab: rolling backtest of the chosen portfolio against its benchmark |

Every notebook explains the mathematics in Markdown before the code, validates each method with `assert` statements
and runs top to bottom. Notebooks 02 to 05 are self-contained; the app uses the same functions from the
`src/portfolio/` library, which the tests keep identical to the notebooks.

## Project structure

```
notebooks/            01_data ... 05_backtest: the reference explanations (executed, with outputs)
src/portfolio/        the library the app imports: data, factors, gmvp, mean_variance, min_norm, metrics, backtest
src/portfolio_lib.py  compatibility layer used only by notebook 01
app/                  Streamlit app: app.py (entry point), inputs.py, views.py, messages.py, requirements.txt
tests/                pytest suite; fixtures/ (frozen prices) and golden/ (values exported from the notebooks)
scripts/              export_golden.py (regenerates tests/golden/), check_fresh_clone.py (deployment check)
data/                 Fama-French factor files, seed_prices.csv; local price caches (not committed)
docs/screenshots/     screenshots of the app used in this README
requirements.txt      all dependencies (notebooks, tests and app), pinned
```

## Setup

The project was developed and tested with **Python 3.13.7** on Windows; the instructions also work on macOS and
Linux (only the venv activation command differs).

```bash
python -m venv .venv
# Windows:            .venv\Scripts\activate
# macOS / Linux:      source .venv/bin/activate
pip install -r requirements.txt
python -m ipykernel install --user --name info7374 --display-name "Python (info7374)"
```

The last line registers the virtual environment as the Jupyter kernel `info7374`, which the notebooks use.

## Running the notebooks, the tests and the app

**Notebooks.** Each notebook runs top to bottom without errors:

```bash
jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.kernel_name=info7374 notebooks/02_gmvp.ipynb
```

(On a machine with several Python installations, run this with the venv activated so that `jupyter` is the venv's.)
The notebooks cache prices in `data/prices.csv`, which is not committed: on a fresh clone the first run downloads
them from Yahoo, and recent adjusted prices can differ slightly from the ones in the committed outputs. To reproduce
the committed numbers for the default tickers exactly, copy `data/seed_prices.csv` to `data/prices.csv` first (the
golden test values were produced from the same prices); the scenario cells in Part C download any extra tickers.

**Tests.** The suite runs offline (downloads are disabled) and never writes to `data/`:

```bash
pytest
```

It checks the library against values exported from the notebooks (`tests/golden/`), every error and warning
message of the app, the app itself (with Streamlit's `AppTest`) and the deployment files.

**App.**

```bash
streamlit run app/app.py
```

The app opens with the eight default tickers (AAPL, MSFT, JPM, XOM, JNJ, PG, KO, NVDA) from 2021-01-01 to
2025-12-31. Tickers and dates are applied with **Compute**; the portfolio and its settings apply immediately. The
**Backtest** tab runs only when you press **Run backtest**.

## Data

* **Prices**: adjusted closing prices from Yahoo Finance via the `yfinance` package (split- and dividend-adjusted);
  daily simple returns. Everything is computed on daily data and annualised only for display (mean × 252,
  volatility × √252).
* **Caches** (both ignored by git):
  * `data/prices.csv`: the notebooks' cache;
  * `data/app_prices.csv`: the app's own cache, so the app never changes the notebooks' data. On first use it is
    seeded from `data/prices.csv` if present, otherwise from the committed `data/seed_prices.csv`.
* **Seed file** `data/seed_prices.csv`: adjusted closes of the eight default tickers from 2021-01-04 to 2025-12-31,
  committed so that a fresh clone (or a deployed copy) shows the defaults without any download. It is identical to
  the test fixture `tests/fixtures/prices_default.csv` (a test checks this).
* **Fama-French factors**: `data/F-F_Research_Data_Factors_daily.csv` (3 factors) and
  `data/F-F_Research_Data_5_Factors_2x3_daily.csv` (5 factors), daily, in percent (converted to decimals when
  loaded), both ending 2026-08-31. They come from the
  [Kenneth R. French Data Library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html) and
  were provided for the course. The 3-factor file states "This file was created by using the 202608 CRSP database"
  and "Copyright 2026 Eugene F. Fama and Kenneth R. French"; the 5-factor file was provided without its header
  lines. The files are never edited, and the two models are never mixed.

## Main findings

All numbers are for the eight default tickers **in the 2021–2025 sample**; they come from the notebooks' printed
output and the golden values in `tests/golden/`. In-sample means estimated and evaluated on the same data;
out-of-sample means the rolling backtest of notebook 05 (weights from the previous 252 trading days, held for 21
days, 48 rebalances, test period 2022-01-04 to 2025-12-31, no costs).

* **GMVP.** In-sample volatility **12.13%** a year, against 15.70% for equal weight and 15.83% for the calmest
  single stock (KO): 23.4% lower than KO. The weights concentrate in the calm stocks (JNJ 29.8%, KO 25.1%, PG 16.2%)
  with one small short (AAPL −3.2%). Out-of-sample the low risk held up (volatility **12.55%**, maximum drawdown
  −14.3%), but the return was modest: 6.62% a year, and 1 grew to 1.26 against 2.03 for equal weight.
* **Mean-variance.** At λ = 5 the in-sample portfolio has an expected return of **50.28%** at 29.47% volatility, and
  the maximum-Sharpe (tangency) portfolio at λ ≈ 9.67 reaches a Sharpe ratio of **1.78** (return 32.9%,
  volatility 18.4%). Out-of-sample the same rule (λ = 5) earned 0.40% a year arithmetically (−16.54% geometric) at
  **60.5%** volatility, with a maximum drawdown of −74.2%, an average gross exposure of 6.75 and an average turnover
  of 3.39 per rebalance: the expected returns estimated from one year of data did not persist, and the leverage
  amplified the error.
* **Minimum-norm (HML, FF5).** In-sample the portfolio has exactly the target exposures (1 to HML, 0 to the other
  factors), a tracking error of **19.62%** and a correlation of 0.608 with HML; its weighted intercept is −18.79% a
  year, mostly from the NVDA short. Out-of-sample the tracking error rose to **25.28%** and the correlation fell to
  0.453; the portfolio's excess return was −16.83% a year against +3.83% for HML, a gap of −20.66 points. Most of
  the gap (−16.18% a year, 78% of it) is stock-specific; the factor part of the return was −0.64% a year instead of
  the factor's +3.83%.

In short: the GMVP's risk reduction is robust out of sample; the mean-variance and minimum-norm portfolios are
optimal for the sample they are estimated on, but sensitive to estimation error once held out of sample.

## Notes on the guideline's notation

While implementing the formulas we found three places where the guideline's notation seems to contain small slips;
the notebooks explain each one in detail.

* **γ in the mean-variance solution** (notebook 03, A3). The printed formula
  γ = ((1/λ)·1'Σ⁻¹μ − 1) / (1'Σ⁻¹1) appears to miss a factor 1/λ in the denominator. The derivation gives
  γ = (A − λ)/C; with the printed version the weights sum to 1 only at λ = 1, which is easy to miss when testing
  with λ = 1.
* **The minimum-norm constraint and solution** (notebook 04). The printed problem uses the constraint B'w = e_k
  and the solution w = B'(B'B)⁻¹e_k, which mix two orientations of B, so the matrix dimensions do not match. With B
  stored factors × stocks (the lecture's convention, used here) the consistent pair is B w = e_k and
  w = B'(BB')⁻¹e_k; with B stored stocks × factors it is B'w = e_k and w = B(B'B)⁻¹e_k. Both describe the same
  portfolio.
* **"1" in the formulas** is described as the identity matrix; in these formulas it is a vector of ones.

## Limitations

* **In-sample estimates.** The Weights, Risk and return and Charts tabs estimate and evaluate on the same data, so
  they show what was achievable with hindsight; the Backtest tab shows what a rule estimated from past data only
  would have earned.
* **Hindsight in the ticker list.** The default tickers are large companies chosen today, knowing how they did;
  even the out-of-sample results flatter the methods (survivorship and selection bias).
* **Costs and financing.** No transaction costs unless set in the Backtest tab; shorting is free and margin is
  ignored.
* **Estimation error.** Expected returns from a few years of daily data are very imprecise; mean-variance weights
  inherit this directly, and minimum-norm weights depend on the estimated loadings.
* **Data.** Adjusted prices are re-based when dividends and splits occur, so share counts for past dates are
  approximate; the factor data ends 2026-08-31, so the minimum-norm portfolio needs dates up to then.

## Team workflow

* Work on a personal branch (for example `name/dev_branch`) and merge into `main` through a pull request that
  another team member reviews.
* Before opening a pull request, run `pytest`; all tests must pass.
* After changing a function in a notebook: re-execute the notebook, run `scripts/export_golden.py` to regenerate the
  golden values, update the matching function in `src/portfolio/`, and run `pytest` (the parity tests compare the
  library with the notebooks). Existing golden values should not change unless the change is intended.
* App code contains no portfolio calculations: anything new goes into `src/portfolio/` with a test. The app and the
  tests import the library as `portfolio` (with `src/` on the path) and never import `portfolio_lib`.
* Do not commit `data/prices.csv` or `data/app_prices.csv` (they are local caches) or the `.venv/` folder.

## Screenshots

**GMVP**: weights and share allocation; risk contributions and the volatility comparison; backtest against equal
weight.

![GMVP weights](docs/screenshots/gmvp_weights.png)
![GMVP charts](docs/screenshots/gmvp_charts.png)
![GMVP backtest](docs/screenshots/gmvp_backtest.png)

**Mean-variance**: efficient frontier and weights against λ; backtest with predicted against realised return and
volatility.

![Mean-variance weights](docs/screenshots/mean_variance_weights.png)
![Mean-variance charts](docs/screenshots/mean_variance_charts.png)
![Mean-variance backtest](docs/screenshots/mean_variance_backtest.png)

**Minimum-norm**: weightage table with cash; loadings, exposures and growth of 1 against the factor; backtest with
tracking and the split of the return gap.

![Minimum-norm charts](docs/screenshots/minimum_norm_charts.png)
![Minimum-norm backtest](docs/screenshots/minimum_norm_backtest.png)

**Data** tab: coverage of each ticker before alignment, correlations and the factor data used.

![Data tab](docs/screenshots/data.png)
