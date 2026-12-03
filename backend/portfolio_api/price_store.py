"""The engine's ``PriceStore`` backed by the ``prices`` table.

Cached prices protect the application from Yahoo Finance rate limits: once a ticker's history
is stored, repeated analyses never touch the network.

Each read and each replace runs in its own short transaction. A successful download is
therefore kept even if the analysis that triggered it fails later (for example because the
chosen period is too short).
"""

from __future__ import annotations

import logging
from collections.abc import Sequence

import numpy as np
import pandas as pd
from sqlalchemy import delete, insert, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from .models import PriceRecord

log = logging.getLogger(__name__)


class DatabasePriceStore:
    """Adjusted close prices in the database, one row per ticker and day."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def read(self, tickers: Sequence[str]) -> pd.DataFrame:
        if not tickers:
            return pd.DataFrame()
        query = select(PriceRecord.ticker, PriceRecord.date, PriceRecord.adj_close).where(
            PriceRecord.ticker.in_(list(tickers))
        )
        with self._session_factory() as session:
            rows = session.execute(query).all()
        if not rows:
            return pd.DataFrame()
        long = pd.DataFrame(rows, columns=["ticker", "date", "adj_close"])
        wide = long.pivot(index="date", columns="ticker", values="adj_close")
        wide.index = pd.DatetimeIndex(wide.index, name="Date")
        wide.columns.name = None
        return wide[[t for t in tickers if t in wide.columns]].sort_index()

    def replace(self, prices: pd.DataFrame) -> None:
        tickers = list(prices.columns)
        records = [
            {"ticker": ticker, "date": day.date(), "adj_close": float(value)}
            for ticker in tickers
            for day, value in prices[ticker].items()
            if np.isfinite(value)
        ]
        with self._session_factory() as session:
            try:
                # Replace each ticker's WHOLE history (never splice two adjustment bases).
                session.execute(delete(PriceRecord).where(PriceRecord.ticker.in_(tickers)))
                if records:
                    session.execute(insert(PriceRecord), records)
                session.commit()
            except IntegrityError:
                # Another request stored the same ticker at the same moment. Its data is just as
                # fresh, and this request already holds the prices in memory, so nothing is lost.
                session.rollback()
                log.info("Concurrent price refresh for %s; kept the other request's rows.", tickers)
