"""The web service end to end: sign-in, reviewer links, protection, analysis and auditing.

The service runs on an in-memory SQLite database with a fake price source, so these tests
need neither Postgres nor the network.
"""

from __future__ import annotations

from datetime import timedelta

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from conftest import FakeSource, make_prices
from portfolio_api.main import create_app
from portfolio_api.models import AnalysisRun, AuditEvent, User
from portfolio_api.security import _encode, create_review_token, hash_password
from portfolio_api.settings import Settings

TICKERS = ["AAA", "BBB", "CCC", "DDD", "EEE", "FFF"]
PASSWORD = "correct horse battery"
SECRET = "test-secret-key-that-is-at-least-32-bytes-long"


@pytest.fixture
def source() -> FakeSource:
    return FakeSource(make_prices(TICKERS, start="2021-01-04", periods=1000))


@pytest.fixture
def app(source):
    settings = Settings(database_url="sqlite://", secret_key=SECRET, max_tickers=10)
    application = create_app(settings, price_source=source)
    with application.state.session_factory() as session:
        session.add(
            User(
                email="analyst@team.edu",
                name="Team Analyst",
                role="analyst",
                password_hash=hash_password(PASSWORD),
            )
        )
        session.commit()
    return application


@pytest.fixture
def client(app) -> TestClient:
    return TestClient(app)


@pytest.fixture
def auth(client) -> dict[str, str]:
    response = client.post(
        "/api/auth/sign-in", json={"email": "Analyst@Team.edu ", "password": PASSWORD}
    )
    return {"Authorization": f"Bearer {response.json()['accessToken']}"}


def audit_actions(app) -> list[str]:
    with app.state.session_factory() as session:
        return [e.action for e in session.scalars(select(AuditEvent).order_by(AuditEvent.id))]


REQUEST = {"tickers": TICKERS, "start": "2021-01-04", "end": "2024-10-31", "factorModel": "ff3"}


# --------------------------------------------------------------------------- #
# Health and protection
# --------------------------------------------------------------------------- #
def test_health_is_public(client):
    assert client.get("/api/health").json() == {"status": "ok"}


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/api/meta"),
        ("get", "/api/auth/me"),
        ("post", "/api/analysis"),
        ("get", "/api/analysis/runs"),
    ],
)
def test_every_other_route_requires_sign_in(client, method, path):
    response = getattr(client, method)(path, json=REQUEST) if method == "post" else client.get(path)
    assert response.status_code == 401


def test_meta_gives_the_interface_its_defaults(client, auth):
    meta = client.get("/api/meta", headers=auth).json()
    assert meta["defaultTickers"][0] == "AAPL" and meta["defaultRiskAversion"] == 10.0
    assert [m["id"] for m in meta["factorModels"]] == ["ff3", "ff5"]
    assert meta["factorModels"][0]["dataEnd"] == "2026-08-31"


# --------------------------------------------------------------------------- #
# Signing in
# --------------------------------------------------------------------------- #
def test_wrong_password_is_rejected_and_audited(client, app):
    response = client.post(
        "/api/auth/sign-in", json={"email": "analyst@team.edu", "password": "wrong"}
    )
    assert response.status_code == 401
    assert "sign_in_failed" in audit_actions(app)


def test_sign_in_returns_a_working_session(client, auth, app):
    me = client.get("/api/auth/me", headers=auth).json()
    assert (me["email"], me["role"]) == ("analyst@team.edu", "analyst")
    assert "sign_in" in audit_actions(app)


def test_reviewer_link_opens_a_reviewer_session(client, app):
    token = create_review_token("Prof. Reviewer", "prof@university.edu", SECRET, days=7)
    session = client.post("/api/auth/review", json={"token": token}).json()
    assert session["user"]["role"] == "reviewer" and session["user"]["name"] == "Prof. Reviewer"
    headers = {"Authorization": f"Bearer {session['accessToken']}"}
    assert client.get("/api/meta", headers=headers).status_code == 200
    # Opening the link again reuses the same reviewer account.
    again = client.post("/api/auth/review", json={"token": token}).json()
    assert again["user"]["id"] == session["user"]["id"]
    assert audit_actions(app).count("review_link_used") == 2


@pytest.mark.parametrize("kind", ["expired", "forged", "access-token"])
def test_bad_reviewer_links_are_rejected(client, kind):
    if kind == "expired":
        token = _encode({"name": "X", "email": ""}, "review", timedelta(seconds=-1), SECRET)
    elif kind == "forged":
        token = create_review_token("X", "", "another-secret-that-is-also-32-bytes-long", days=7)
    else:  # a session token must not work as a reviewer link
        token = _encode({"sub": "1", "role": "admin"}, "access", timedelta(hours=1), SECRET)
    assert client.post("/api/auth/review", json={"token": token}).status_code == 401


# --------------------------------------------------------------------------- #
# Analysis
# --------------------------------------------------------------------------- #
def test_analysis_returns_all_three_portfolios_with_passing_checks(client, auth, app):
    response = client.post("/api/analysis", json=REQUEST, headers=auth)
    assert response.status_code == 200, response.text
    body = response.json()
    n, k = len(TICKERS), 3

    assert body["sample"]["tickers"] == TICKERS and body["notices"] == []
    assert len(body["estimates"]["covarianceDaily"]) == n
    assert np.array(body["factors"]["loadings"]).shape == (n, k)

    gmvp = body["gmvp"]
    assert np.isclose(sum(gmvp["weights"]), 1.0)
    assert all(check["passed"] for check in gmvp["checks"])

    mv = body["meanVariance"]
    assert len(mv["points"]) == 81
    assert mv["points"][mv["defaultIndex"]]["riskAversion"] == pytest.approx(10.0)
    assert all(c["passed"] for p in mv["points"] for c in p["checks"])
    assert {"A", "C", "tilt"} <= set(mv)

    assert [p["factor"] for p in body["minNorm"]] == ["Mkt-RF", "SMB", "HML"]
    for portfolio in body["minNorm"]:
        assert np.allclose(portfolio["exposures"], np.eye(k)[portfolio["factorIndex"]], atol=1e-9)
        assert all(c["passed"] for c in portfolio["checks"])

    assert len(body["randomPortfolios"]) == 600
    assert body["runId"] is not None
    with app.state.session_factory() as session:
        assert session.scalar(select(AnalysisRun.tickers)) == TICKERS


def test_prices_are_cached_in_the_database(client, auth, source):
    client.post("/api/analysis", json=REQUEST, headers=auth)
    client.post("/api/analysis", json={**REQUEST, "start": "2022-01-03"}, headers=auth)
    assert len(source.calls) == 1


def test_runs_are_listed_newest_first(client, auth):
    client.post("/api/analysis", json=REQUEST, headers=auth)
    client.post("/api/analysis", json={**REQUEST, "factorModel": "ff5"}, headers=auth)
    runs = client.get("/api/analysis/runs", headers=auth).json()
    assert [r["factorModel"] for r in runs] == ["ff5", "ff3"]


def test_an_invalid_ticker_is_dropped_with_a_notice(client, auth):
    body = client.post(
        "/api/analysis", json={**REQUEST, "tickers": [*TICKERS, "ZZZZ123"]}, headers=auth
    ).json()
    assert body["sample"]["dropped"] == ["ZZZZ123"]
    assert [n["code"] for n in body["notices"]] == ["tickers_dropped"]


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"start": "2024-09-02"}, "at least 60"),
        ({"tickers": ["AAA"]}, "At least 2 tickers"),
        ({"tickers": ["NOT A TICKER"]}, "ticker symbols"),
        ({"tickers": [f"T{i}" for i in range(11)]}, "at most 10"),
        ({"factorModel": "ff4"}, "ff3"),
    ],
)
def test_unusable_requests_explain_what_to_change(client, auth, change, message):
    response = client.post("/api/analysis", json={**REQUEST, **change}, headers=auth)
    assert response.status_code == 422
    assert message in response.text
