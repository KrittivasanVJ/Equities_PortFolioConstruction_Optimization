"""Command-line administration of the web service.

    uv run python -m portfolio_api.cli create-user --username TeamEquities --name "Team Equities"
    uv run python -m portfolio_api.cli review-link --name "Prof. Yizhen Zhao" --email ...
    uv run python -m portfolio_api.cli warm-cache --start 2015-01-01

The settings (database, secret key, frontend address) come from the same ``APP_*`` environment
variables as the web service.
"""

from __future__ import annotations

import argparse
import getpass
import sys

import pandas as pd
from sqlalchemy import select

import portfolio_lib as pl

from .database import create_tables, make_engine, make_session_factory
from .models import User
from .price_store import DatabasePriceStore
from .security import create_review_token, hash_password
from .settings import get_settings

# Stocks pre-loaded by `warm-cache`: the defaults, the Magnificent 7 and large sector leaders.
WARM_TICKERS = sorted(
    {
        *pl.DEFAULT_TICKERS,
        "AAPL",
        "MSFT",
        "NVDA",
        "GOOGL",
        "AMZN",
        "META",
        "TSLA",
        "BRK-B",
        "V",
        "UNH",
        "HD",
        "PFE",
        "MRK",
        "CVX",
        "WMT",
        "COST",
        "DIS",
        "NFLX",
        "INTC",
        "SPY",
    }
)


def _session_factory():
    engine = make_engine(get_settings().database_url)
    create_tables(engine)
    return make_session_factory(engine)


def create_user(args: argparse.Namespace) -> int:
    """Create a team account. The password is typed twice without echo, or read from stdin."""
    if args.password_stdin:
        password = sys.stdin.readline().rstrip("\n")
    else:
        password = getpass.getpass("Password (at least 10 characters): ")
        if getpass.getpass("Repeat the password: ") != password:
            print("The passwords do not match.", file=sys.stderr)
            return 1
    if len(password) < 10 or len(password.encode("utf-8")) > 72:
        print("The password must have 10 to 72 characters.", file=sys.stderr)
        return 1
    email = args.email.strip().lower()
    with _session_factory()() as session:
        if session.scalar(select(User).where(User.email == email)):
            print(f"An account for {email} already exists.", file=sys.stderr)
            return 1
        session.add(
            User(email=email, name=args.name, role=args.role, password_hash=hash_password(password))
        )
        session.commit()
    print(f"Created {args.role} account for {email}.")
    return 0


def review_link(args: argparse.Namespace) -> int:
    """Print a reviewer link. The token sits after '#', which browsers never send to servers."""
    settings = get_settings()
    days = args.days or settings.review_link_days
    token = create_review_token(args.name, args.email or "", settings.secret_key, days)
    print(f"Reviewer link for {args.name} (valid for {days} days):\n")
    print(f"{settings.frontend_url.rstrip('/')}/review#{token}")
    return 0


def warm_cache(args: argparse.Namespace) -> int:
    """Download and store price histories so demonstrations never depend on Yahoo Finance."""
    store = DatabasePriceStore(_session_factory())
    tickers = args.tickers or WARM_TICKERS
    end = args.end or pd.Timestamp.today().strftime("%Y-%m-%d")
    sample = pl.fetch_returns(tickers, args.start, end, store)
    print(f"Stored {len(sample.tickers)} tickers from {args.start} to {end}.")
    for notice in sample.notices:
        print(f"  note: {notice.message}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="portfolio_api.cli",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    commands = parser.add_subparsers(dest="command", required=True)

    user = commands.add_parser("create-user", help="create a team account")
    user.add_argument(
        "--username",
        "--email",
        dest="email",
        metavar="USERNAME",
        required=True,
        help="the sign-in name: a username or an email address (stored in lower case)",
    )
    user.add_argument("--name", required=True)
    user.add_argument("--role", choices=["analyst", "admin"], default="analyst")
    user.add_argument(
        "--password-stdin",
        action="store_true",
        help="read the password from standard input (for scripts)",
    )
    user.set_defaults(handler=create_user)

    link = commands.add_parser("review-link", help="print a reviewer link for the professor or TA")
    link.add_argument("--name", required=True)
    link.add_argument("--email", default="")
    link.add_argument("--days", type=int, default=None)
    link.set_defaults(handler=review_link)

    warm = commands.add_parser("warm-cache", help="pre-load price histories into the database")
    warm.add_argument("--tickers", nargs="*", default=None)
    warm.add_argument("--start", default="2015-01-01")
    warm.add_argument("--end", default=None)
    warm.set_defaults(handler=warm_cache)

    args = parser.parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
