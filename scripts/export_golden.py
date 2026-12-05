"""Export golden values for the parity tests by running the NOTEBOOKS' own code (not the library).

For each of notebooks 02 to 05 the script executes the notebook's code cells in order, up to the start of Part C
(Part C downloads extra tickers), in a fresh namespace:
  * the price cache is a temporary copy of tests/fixtures/prices_default.csv (CACHE_PATH is redirected right after
    the notebook's imports cell); the Fama-French files are the committed originals in data/, read only;
  * yfinance.download is replaced by a function that raises, so the run is provably offline;
  * plots are not drawn (Agg backend, plt.show closes figures), display() and printing are silenced.
The values are then read from the notebook's namespace and written to tests/golden/*.json. Numbers are never typed
by hand. A few golden values are also compared with the outputs saved in the executed notebooks.

Run from anywhere:  .venv/Scripts/python.exe scripts/export_golden.py
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import time
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import nbformat  # noqa: E402
import numpy as np  # noqa: E402
import yfinance  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "prices_default.csv"
GOLDEN = ROOT / "tests" / "golden"
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _no_network(*args, **kwargs):
    raise RuntimeError("export_golden.py runs offline: yfinance.download is disabled")


def run_until_part_c(nb_name, cache_copy):
    """Execute the notebook's code cells up to Part C; return its namespace."""
    nb = nbformat.read(ROOT / "notebooks" / f"{nb_name}.ipynb", as_version=4)
    stop = next(i for i, c in enumerate(nb.cells) if c.cell_type == "markdown" and '<a id="part-c"></a>' in c.source)
    ns = {"__name__": f"golden_{nb_name}"}
    redirected = False
    with contextlib.redirect_stdout(io.StringIO()), warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for i, cell in enumerate(nb.cells[:stop]):
            if cell.cell_type != "code":
                continue
            exec(compile(cell.source, f"<{nb_name} cell {i}>", "exec"), ns)
            if not redirected and "CACHE_PATH" in ns:                 # right after the imports cell
                ns["CACHE_PATH"] = cache_copy
                ns["display"] = lambda *a, **k: None
                redirected = True
            plt.close("all")
    assert redirected, f"{nb_name}: imports cell defining CACHE_PATH not found"
    return ns


def arr(x):
    return [float(v) for v in np.asarray(x, dtype=float).ravel()]


def frontier_branch(ns, m):
    """Annualised (volatility, return) of 03's frontier at daily returns m, using the notebook's var_frontier."""
    return {"volatility": arr(np.sqrt(ns["var_frontier"](m) * 252)), "expected return": arr(m * 252)}


def main():
    os.chdir(ROOT)                                    # the notebooks resolve data/ relative to the working directory
    t0 = time.time()
    data_before = {p.name: sha(p) for p in (ROOT / "data").glob("*.csv")}
    yfinance.download = _no_network
    plt.show = lambda *a, **k: plt.close("all")
    GOLDEN.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        out = {}
        for nb_name in ["02_gmvp", "03_mean_variance", "04_minimum_norm", "05_backtest"]:
            cache_copy = Path(tmp) / f"prices_{nb_name}.csv"
            shutil.copy(FIXTURE, cache_copy)
            fixture_hash = sha(cache_copy)
            ns = run_until_part_c(nb_name, cache_copy)
            assert sha(cache_copy) == fixture_hash, f"{nb_name} wrote to the price cache"
            out[nb_name] = ns
            print(f"{nb_name}: executed up to Part C ({time.time() - t0:.0f} s so far)")

    g = out["02_gmvp"]
    gmvp = {"source": "notebooks/02_gmvp.ipynb (executed up to Part C on tests/fixtures/prices_default.csv)",
            "tickers": g["TICKERS"], "start": g["START"], "end": g["END"], "rf": g["RF"], "names": g["names"],
            "mu": arr(g["mu"]), "Sigma": arr(g["Sigma"]),
            # 02's official weights come from the hand elimination in A7/A8; gmvp_weights (np.linalg.solve) is
            # notebook 02's w_check. They agree to ~1e-16; the library function is compared with the latter.
            "weights": arr(g["w"]), "weights_gmvp_function": arr(g["w_check"]),
            "stats": {row: {k: float(v) for k, v in g["stats"].loc[row].items()} for row in g["stats"].index},
            "risk_contrib_equal_weight": arr(g["rc_ew"]), "risk_contrib_gmvp": arr(g["rc_gm"]),
            # phase 3 (app charts and Data tab): 02's vol_ann (A1), R (A2) and the first three rows of A12's table
            "vol_ann": arr(g["vol_ann"]), "correlation": arr(g["R"]),
            "volatility_comparison": {lbl: float(g["comp"].loc[lbl, "annualised volatility"])
                                      for lbl in list(g["comp"].index)[:3]}}

    m = out["03_mean_variance"]
    mv = {"source": "notebooks/03_mean_variance.ipynb (executed up to Part C on the fixture)",
          "names": m["names"], "lam": m["LAM"], "rf": m["RF"], "A": m["A_"], "C": m["C_"],
          "weights_lam": arr(m["w_mv"]), "have_tangency": bool(m["have_tangency"]),
          "lam_tan": float(m["lam_tan"]), "weights_tangency": arr(m["w_tan"]),
          "target_return": m["TARGET_RETURN"], "lam_for_target_return": float(m["lam_ret"]),
          "target_vol": m["TARGET_VOL"], "lam_for_target_vol": float(m["lam_vol"]),
          # phase 3: A5's lambda grid and weights path; A6's frame and frontier. The branch points apply the
          # notebook's own var_frontier to the m grids that A6's plot_frontier draws (300 points per branch).
          "B_const": float(m["B_"]), "D_const": float(m["D_"]), "lambdas": arr(m["LAMBDAS"]),
          "weights_path": [arr(row) for row in m["W_grid"]], "x_max": float(m["x_max"]),
          "m_hi": float(m["m_hi"]), "m_lo": float(m["m_lo"]),
          "frontier_upper": frontier_branch(m, np.linspace(m["A_"] / m["C_"], m["m_hi"], 300)),
          "frontier_lower": frontier_branch(m, np.linspace(m["m_lo"], m["A_"] / m["C_"], 300))}

    n = out["04_minimum_norm"]
    wt = n["weightage"]
    min_norm = {"source": "notebooks/04_minimum_norm.ipynb (executed up to Part C on the fixture)",
                # notebook 04's method: raw log returns on the five FF5 factors with an intercept (RF not a regressor)
                "names": n["names"], "factors": n["fnames"], "target": n["TARGET_FACTOR"],
                "B": [arr(row) for row in n["Bm"]], "alpha": arr(n["alpha"]),
                "r2": arr(n["r2"]), "weights_by_factor": {f: arr(n["W_all"][f]) for f in n["fnames"]},
                "weights_target": arr(n["w_mn"]), "cash": float(n["cash"]), "capital": n["CAPITAL"],
                # 04 A7: in-sample tracking of the target factor (te is the daily std; annualised as in the notebook)
                "tracking_error_in_sample": float(n["te"]) * float(np.sqrt(252)),
                "tracking_corr_in_sample": float(n["corr_p"]),
                # phase 3: 04 A7's intercept decomposition and the final values of its growth-of-1 lines
                "intercept_annual": float(n["alpha_p"]) * 252,
                "intercept_contributions": {k: float(v) for k, v in n["contrib"].items()},
                # 04 A7's growth lines: exp(cumsum) for the portfolio's weighted log returns, (1+f) for the factor
                "growth_final": {"portfolio": float(np.exp(n["rp"].cumsum()).iloc[-1]),
                                 "factor": float((1 + n["fk"]).cumprod().iloc[-1]),
                                 "portfolio minus intercept": float(np.exp((n["rp"] - n["alpha_p"]).cumsum()).iloc[-1])},
                "weightage": {"index": list(wt.index), "weight": arr(wt.iloc[:, 0]), "dollars": arr(wt.iloc[:, 1]),
                              "position": list(wt["position"]), "dollars_column": wt.columns[1]}}

    b = out["05_backtest"]
    res = b["res_tab"]
    backtest = {"source": "notebooks/05_backtest.ipynb (executed up to Part C on the fixture)",
                "settings": {k: b[k] for k in ["TICKERS", "START", "END", "TRAIN_DAYS", "HOLD_DAYS", "LAM",
                                                "TARGET_FACTOR", "COST_BPS"]},
                "n_rebalances": len(b["recs"]), "first_test_day": str(b["net"].index[0].date()),
                "summary": {row: {c: (res.loc[row, c] if isinstance(res.loc[row, c], str) else float(res.loc[row, c]))
                                  for c in res.columns} for row in res.index},
                "tracking_error": float(b["te_oos"]), "tracking_corr": float(b["corr_oos"]),
                # phase 4 (the app's Backtest tab): 05 A4, A5, A6 and A9, read from the notebook's namespace
                "test_starts": [str(r["test_start"].date()) for r in b["recs"]],
                "gmvp_predicted_vol": arr(b["pred_g"]), "gmvp_realised_vol": arr(b["real_g"]),
                "mv_predicted_return": arr(b["pred_mv_r"]), "mv_realised_return": arr(b["real_mv_r"]),
                "mv_predicted_vol": arr(b["pred_mv_v"]), "mv_realised_vol": arr(b["real_mv_v"]),
                "tracking_error_in_sample": float(b["te_in"]), "tracking_corr_in_sample": float(b["corr_in"]),
                "realised_exposures": {f: float(v) for f, v in b["expo_tab"]["realised (out-of-sample)"].items()},
                "return_portfolio": float(b["ann_p"]), "return_factor": float(b["ann_f"]),
                "cash_part": float(b["cash_ann"]),
                "factor_part": {f: float(v) for f, v in b["by_factor"].items()},
                "stock_specific_part": {k: float(v) for k, v in b["by_stock"].items()},
                "final_value_of_1": {k: float(v) for k, v in b["fin"].items()}}

    for name, obj in [("gmvp", gmvp), ("mv", mv), ("min_norm", min_norm), ("backtest", backtest)]:
        (GOLDEN / f"{name}.json").write_text(json.dumps(obj, indent=1), encoding="utf-8")

    # Cross-check against the outputs saved in the committed (executed) notebooks.
    def saved_text(nb_name):
        nb = nbformat.read(ROOT / "notebooks" / f"{nb_name}.ipynb", as_version=4)
        return "\n".join(o.get("text", "") for c in nb.cells if c.cell_type == "code" for o in c.outputs)
    checks = {
        "02 official weights": ("02_gmvp", "w is still exactly the official A8 weights: "
                                + ", ".join(f"{nm} {x:+.2%}" for nm, x in zip(g["names"], g["w"]))),
        "03 official weights": ("03_mean_variance", f"w_mv is still exactly the official weights (LAM = {m['LAM']:g}): "
                                + ", ".join(f"{nm} {x:+.2%}" for nm, x in zip(m["names"], m["w_mv"]))),
        "04 official weights": ("04_minimum_norm", f"w_mn is still exactly the official {n['TARGET_FACTOR']}-mimicking weights: "
                                + ", ".join(f"{nm} {x:+.2%}" for nm, x in zip(n["names"], n["w_mn"]))),
        "05 tracking": ("05_backtest", f"minimum-norm vs {b['TARGET_FACTOR']}: tracking error {b['te_oos']:.2%}, "
                        f"correlation {b['corr_oos']:.3f} (out-of-sample)"),
    }
    for label, (nb_name, line) in checks.items():
        assert line in saved_text(nb_name), f"{label}: golden value does not match the saved notebook output"
        print(f"cross-check ok: {label}")

    assert {p.name: sha(p) for p in (ROOT / "data").glob("*.csv")} == data_before, "data/ was modified"
    print(f"golden files written to {GOLDEN.relative_to(ROOT)} in {time.time() - t0:.0f} s; data/ untouched")


if __name__ == "__main__":
    sys.exit(main())
