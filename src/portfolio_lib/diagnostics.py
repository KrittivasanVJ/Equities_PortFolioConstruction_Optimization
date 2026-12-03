"""How the engine reports problems: exceptions for fatal ones, notices for the rest.

* ``PortfolioInputError`` is raised when a request cannot be answered (too few days,
  a singular covariance matrix, ...). It subclasses ``ValueError`` so existing code
  that catches ``ValueError`` keeps working.
* ``Notice`` describes something the user should know about but that does not stop
  the calculation (a dropped ticker, a shortened sample, ...). Notices are returned
  as data instead of being raised with ``warnings.warn``: a web server answers many
  requests at once, and ``warnings.catch_warnings`` is not thread-safe.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


class PortfolioInputError(ValueError):
    """The inputs cannot produce a meaningful portfolio; the message says why and how to fix it."""


@dataclass(frozen=True)
class Notice:
    """A non-fatal message for the user.

    Attributes:
        code: stable machine-readable identifier, e.g. ``"tickers_dropped"``.
        message: one plain-language sentence shown in the interface.
        level: ``"info"`` for context, ``"warning"`` for something that changed the result.
    """

    code: str
    message: str
    level: Literal["info", "warning"] = "warning"
