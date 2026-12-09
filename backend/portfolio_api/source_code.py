"""The engine's own source code, for the interface's "Show the code" windows.

Each topic names the functions that compute one step of the analysis. Their source is read
from this running server with ``inspect``, so a window always shows the exact code that
produced the numbers next to it. (Some are private helpers; they are only read, never called.)
"""

from __future__ import annotations

import inspect
import textwrap
from collections.abc import Callable
from functools import cache

from portfolio_lib import estimation, factors, portfolios, returns

from . import analysis
from .schemas import CodeBlockOut, CodeOut

TOPICS: dict[str, tuple[Callable, ...]] = {
    "pipeline": (analysis.run_analysis,),
    "returns": (returns._align_and_convert,),
    "moments": (estimation.estimate_moments,),
    "factors": (factors.estimate_factor_loadings, factors.log_returns, factors._ols),
    "gmvp": (portfolios.gmvp_solution,),
    "mean-variance": (portfolios.mean_variance_family, portfolios.MeanVarianceFamily.weights),
    "min-norm": (portfolios.min_norm_solution,),
    "checks": (analysis._gmvp_checks, analysis._mean_variance_checks, analysis._min_norm_checks),
}


def _repository_path(module: str) -> str:
    """Where a module lives in the repository, e.g. ``src/portfolio_lib/portfolios.py``."""
    folder = "src" if module.startswith("portfolio_lib") else "backend"
    return f"{folder}/{module.replace('.', '/')}.py"


@cache
def code_for(topic: str) -> CodeOut:
    """The source of every function of ``topic``, with its file and first line number."""
    blocks = []
    for function in TOPICS[topic]:
        lines, first_line = inspect.getsourcelines(function)
        blocks.append(
            CodeBlockOut(
                name=function.__qualname__,
                file=_repository_path(function.__module__),
                start_line=first_line,
                source=textwrap.dedent("".join(lines)),
            )
        )
    return CodeOut(topic=topic, blocks=blocks)
