"""Turn the library's ValueError messages and warnings into plain sentences for the app.

Each rule is (fragment, explanation). The fragment is a piece of the library's own message; the first rule whose
fragment occurs in the message wins, so more specific fragments come first. tests/test_app.py triggers every
fragment from the library, so a reworded library message cannot silently stop matching. An unknown message is
shown as the library's own text.
"""
from __future__ import annotations

import re

# ---------------------------------------------------------------- errors (ValueError)
ERROR_RULES = [
    ("at least as many stocks",
     "The minimum-norm portfolio needs at least as many stocks as factors: {detail}. Add stocks."),
    ("outside the factor data",
     "The Fama-French factor data covers {detail}. For the minimum-norm portfolio, choose dates inside that range."),
    ("B B' is",
     "The selected stocks' factor loadings are linearly dependent, so the target exposures cannot be met. Remove "
     "duplicate or very similar stocks."),
    ("RF is the risk-free rate, not a factor",
     "RF is the risk-free rate, not a factor: the target must be one of Mkt-RF, SMB, HML, RMW or CMA."),
    ("Unknown target factor", "The chosen target factor is not one of the five Fama-French factors."),
    ("the loadings are not identified",
     "The factor regressions cannot be estimated on these dates: the factors are linearly dependent over the "
     "period, so the stocks' loadings are not identified. Choose a longer period."),
    ("is not above the GMVP's",
     "That target return is not reachable: it must be above the minimum-variance portfolio's expected return "
     "({detail}). Choose a higher target."),
    ("is below the GMVP's",
     "That target risk is not reachable: it must be above the minimum-variance portfolio's volatility ({detail}). "
     "Choose a higher target."),
    ("lam must be", "The risk aversion must be a number greater than zero."),
    ("must be before", "The start date must be before the end date."),
    ("is in the future", "The start date is in the future."),
    ("No tickers supplied", "Add at least two tickers."),
    ("At least 2 tickers with data are needed",
     "At least two tickers with price data are needed; only {detail} returned data. Add more tickers."),
    ("trading days of returns remain",
     "The period is too short: you have {days} trading days of returns after aligning the stocks, at least "
     "{minimum} are needed. Choose an earlier start date or remove stocks with a short history."),
    ("is not greater than the number of tickers",
     "There must be more trading days than tickers, otherwise the covariance matrix cannot be inverted: you have "
     "{days} trading days of returns for {tickers} tickers. Use a longer period or fewer tickers."),
    ("No cached prices for", "Prices for some tickers are not available yet; press Compute to load them."),
    ("No common cached price", "No common price is available on or before the end date for the allocation."),
    # generic: last, because other messages (e.g. the too-few-days one) also contain the word
    ("singular",
     "The covariance matrix is singular: some selected stocks move (almost) identically, for example a duplicate "
     "listing. Remove one of them or use a longer period."),
]

# ---------------------------------------------------------------- warnings
WARNING_RULES = [
    ("No price data returned for",
     "No price data for {detail} (invalid ticker, delisted, or no data in the period); dropped."),
    ("No prices for", "No prices for {detail} in the chosen period; dropped."),
    ("have shorter price history",
     "The sample starts later than requested because some tickers have a shorter price history: {detail}."),
    ("stock-return dates have no factor data",
     "Some trading days have no Fama-French factor data and were left out of the factor regressions."),
    ("ill-conditioned",
     "The covariance matrix is ill-conditioned: the weights are very sensitive to small changes in the data."),
    ("round to 0 whole shares", lambda f: _below_one_share(f["tickers"])),
    ("is unreadable", "The price cache could not be read and was ignored; prices will be downloaded again."),
]

ERROR_FRAGMENTS = [f for f, _ in ERROR_RULES]
WARNING_FRAGMENTS = [f for f, _ in WARNING_RULES]

# ---------------------------------------------------------------- backtest errors (phase 4; checked before ERROR_RULES)
# None of these fragments occurs in another library message; tests/test_backtest_tab.py triggers each of them.
BACKTEST_ERROR_RULES = [
    ("No test days",
     "The backtest needs more return days than the training window: you have {days} return days and a training "
     "window of {train} days. Shorten the training window or choose an earlier start date."),
    ("is below MIN_TRADING_DAYS", "The training window must be at least {minimum} days; you chose {train}."),
    ("hold_days must be at least 1", "The holding period must be at least one day."),
    ("Training window has",
     "Each training window has {days} days for {stocks} stocks, but it needs at least {minimum} days and more "
     "days than stocks. Use a longer training window or fewer stocks."),
]
BACKTEST_ERROR_FRAGMENTS = [f for f, _ in BACKTEST_ERROR_RULES]


def _fields(fragment, msg):
    """The specific values (numbers, dates, tickers) taken from the library message for the explanation.

    Returns a dict of format fields, or None if the message no longer has the expected shape (the caller then
    shows the library's own message, so no value is ever lost).
    """
    if fragment == "at least as many stocks":
        m = re.search(r"(\d+) factors but only (\d+) stocks", msg)
        return m and {"detail": f"there are {m.group(1)} factors but only {m.group(2)} stocks have data"}
    if fragment == "outside the factor data":
        m = re.search(r"factor data \((\S+) to (\S+)\)", msg)
        return m and {"detail": f"{m.group(1)} to {m.group(2)}"}
    if fragment in ("is not above the GMVP's", "is below the GMVP's"):
        m = re.search(r"GMVP's (\S+?%)", msg)
        return m and {"detail": m.group(1)}
    if fragment == "At least 2 tickers with data are needed":
        m = re.search(r"got (\[.*?\])", msg)
        return m and {"detail": m.group(1)}
    if fragment == "trading days of returns remain":
        m = re.search(r"Only (\d+) trading days of returns remain.*?at least (\d+) are required", msg)
        return m and {"days": m.group(1), "minimum": m.group(2)}
    if fragment == "is not greater than the number of tickers":
        m = re.search(r"(\d+) trading days is not greater than the number of tickers \((\d+)\)", msg)
        return m and {"days": m.group(1), "tickers": m.group(2)}
    if fragment == "round to 0 whole shares":
        m = re.search(r"\[(.*?)\]", msg)
        tickers = [x.strip().strip("'\"") for x in m.group(1).split(",")] if m else []
        return {"tickers": tickers} if tickers and all(tickers) else None
    if fragment in ("No price data returned for", "No prices for", "have shorter price history"):
        m = re.findall(r"\[(.*?)\]", msg)
        return {"detail": ", ".join(x.replace("'", "") for x in m)} if m else None
    if fragment == "No test days":
        m = re.search(r"No test days: (\d+) days of returns but a training window of (\d+) days", msg)
        return m and {"days": m.group(1), "train": m.group(2)}
    if fragment == "is below MIN_TRADING_DAYS":
        m = re.search(r"train_days = (\d+) is below MIN_TRADING_DAYS = (\d+)", msg)
        return m and {"train": m.group(1), "minimum": m.group(2)}
    if fragment == "Training window has":
        m = re.search(r"Training window has (\d+) days for (\d+) stocks; need at least (\d+) days", msg)
        return m and {"days": m.group(1), "stocks": m.group(2), "minimum": m.group(3)}
    return None


def takes_values(text):
    """True if a rule's explanation is filled in with values taken from the library message."""
    return callable(text) or "{" in text


def _below_one_share(tickers):
    if len(tickers) == 1:
        return f"At this capital, the target position in {tickers[0]} is smaller than one share, so it is not held."
    names = ", ".join(tickers[:-1]) + " and " + tickers[-1]
    return f"At this capital, the target positions in {names} are each smaller than one share, so they are not held."


def _explain(rules, msg):
    for fragment, text in rules:
        if fragment in msg:
            if not takes_values(text):
                return text
            fields = _fields(fragment, msg)
            if not fields:                                       # unexpected shape: the library's own message
                return msg
            return text(fields) if callable(text) else text.format(**fields)
    return msg


def explain_error(exc_or_msg):
    """Plain-language version of a library ValueError (or its message)."""
    msg = str(exc_or_msg)
    if matching_fragment(msg, BACKTEST_ERROR_RULES):
        return _explain(BACKTEST_ERROR_RULES, msg)
    return _explain(ERROR_RULES, msg)


def explain_warning(msg):
    """Plain-language version of a library warning message."""
    return _explain(WARNING_RULES, str(msg))


def download_failed(exc):
    """Message for an unexpected (non-ValueError) failure while loading data, typically a network problem."""
    return (f"The data could not be loaded ({type(exc).__name__}: {exc}). Check the internet connection, or choose "
            f"tickers and dates that are already cached.")


def matching_fragment(msg, rules):
    """The fragment of `rules` that matches `msg` (None if no rule matches); used by the tests."""
    return next((f for f, _ in rules if f in str(msg)), None)
