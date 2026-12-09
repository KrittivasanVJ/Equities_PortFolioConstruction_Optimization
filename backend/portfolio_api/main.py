"""The application factory.

Run locally (from the project root):

    uv run uvicorn portfolio_api.main:create_app --factory --app-dir backend --reload
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

import portfolio_lib as pl
from portfolio_lib import PortfolioInputError, PriceSource

from .database import create_tables, make_engine, make_session_factory
from .routers import analysis, auth, source, system
from .settings import Settings, get_settings

log = logging.getLogger(__name__)


def create_app(
    settings: Settings | None = None, price_source: PriceSource | None = None
) -> FastAPI:
    """Build the FastAPI application.

    Args:
        settings: configuration; read from the environment if omitted.
        price_source: where missing prices are downloaded from (tests inject a fake one).
    """
    settings = settings or get_settings()
    engine = make_engine(settings.database_url)
    create_tables(engine)

    app = FastAPI(
        title="Equities Portfolio Construction API",
        version="0.1.0",
        description="Minimum-Norm, Global Minimum-Variance and Mean-Variance portfolios.",
    )
    app.state.settings = settings
    app.state.session_factory = make_session_factory(engine)
    app.state.price_source = price_source or pl.download_adjusted_close

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.exception_handler(PortfolioInputError)
    def _input_error(_: Request, exc: PortfolioInputError) -> JSONResponse:
        # The inputs cannot give a meaningful answer; the message tells the user how to fix them.
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, content={"detail": str(exc)}
        )

    @app.exception_handler(Exception)
    def _unexpected_error(_: Request, exc: Exception) -> JSONResponse:
        log.exception("Unhandled error", exc_info=exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Something went wrong on the server. Please try again."},
        )

    app.include_router(system.router)
    app.include_router(auth.router)
    app.include_router(analysis.router)
    app.include_router(source.router)
    return app
